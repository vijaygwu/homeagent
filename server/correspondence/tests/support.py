"""What the tests of owners' emails share: the tables, a payload of each
of the three commands, an email taken in, and a reply finalized as a
person does it, through the letter's reading.

Not a test module. Every name, address and text here is made up.

The fixture's company (`two_companies` of the shared conftest) gives the
ground most tests stand on: the first association has books and a
declaration whose section 1 is in force and whose section 2 an amendment
has replaced; its one home, `101`, is owned since 2024-01-01 by the
company's first person, whose record holds `CompanyData.owner_email`; the
home was billed 30,000 cents due 2025-01-01 and paid 45,000 cents on
2025-01-10, so it is 15,000 cents ahead.
"""

import datetime
import itertools
from typing import Any
from uuid import UUID

from django.db import connections

from actions.actor import Actor
from conftest import ApiClient, CompanyData, executed, run_command

CORRESPONDENCE_TABLES = ("owner_email", "owner_reply", "owner_email_handling")
# The fourth table of the app, what the Owner reply agent made of an email
# (docs/specs/m4-2-2-owner-reply-agent.md). It stands apart from the three
# a person's work is made of: the tests of the first piece hold those
# three, and `test_draft_tables.py` this one.
DRAFT_TABLE = "owner_reply_draft"
# The tables a reading of this piece must leave as they were, beside the
# four: the log and the stored results of the action layer.
LEFT_ALONE = (*CORRESPONDENCE_TABLES, DRAFT_TABLE, "audit_entry", "command_result")

_numbers = itertools.count(1)


def run_sql(
    sql: str, params: list[Any] | None = None, using: str = "default"
) -> list[tuple[Any, ...]]:
    with connections[using].cursor() as cursor:
        cursor.execute(sql, params or [])
        return list(cursor.fetchall()) if cursor.description else []


def correspondence_rows(using: str = "default") -> dict[str, list[tuple[Any, ...]]]:
    """Every row of the three tables the connection can see."""
    return {
        table: run_sql(f"SELECT * FROM {table} ORDER BY id", using=using)
        for table in CORRESPONDENCE_TABLES
    }


def draft_rows(using: str = "default") -> list[tuple[Any, ...]]:
    """Every row of the drafts' table the connection can see."""
    return run_sql(f"SELECT * FROM {DRAFT_TABLE} ORDER BY id", using=using)


def counts(using: str = "default") -> dict[str, int]:
    """How many rows each table of LEFT_ALONE holds for the connection."""
    return {
        table: run_sql(f"SELECT count(*) FROM {table}", using=using)[0][0]
        for table in LEFT_ALONE
    }


def database_day() -> datetime.date:
    """The database's own date: the day a reply's figures are of."""
    ((today,),) = run_sql("SELECT CURRENT_DATE")
    assert isinstance(today, datetime.date)
    return today


def email_payload(from_address: str, **fields: Any) -> dict[str, Any]:
    """A payload of `receive_owner_email` under a source key of its own."""
    return {
        "source_key": f"test-owner-mail-{next(_numbers)}",
        "received_date": "2025-03-10",
        "from_address": from_address,
        "subject": "A question about the rules",
        "body": "Hello,\n\nMay I keep a second cat?\n\nA made-up owner",
        **fields,
    }


def receive(actor: Actor, from_address: str, **fields: Any) -> UUID:
    """Take an email in, and give its id."""
    return UUID(
        executed("receive_owner_email", email_payload(from_address, **fields), actor)[
            "email_id"
        ]
    )


def section(document_id: UUID | str, number: str) -> dict[str, Any]:
    """A section source."""
    return {"kind": "section", "document_id": str(document_id), "section": number}


def figure(name: str, value: str) -> dict[str, Any]:
    """A figure source, with the value the person read."""
    return {"kind": "figure", "figure": name, "value": value}


def part(
    answer: str, *sources: dict[str, Any], point: str | None = None
) -> dict[str, Any]:
    return {"point": point, "answer": answer, "sources": list(sources)}


def reply_body(
    company: CompanyData,
    parts: list[dict[str, Any]],
    *,
    association_id: UUID | str | None = None,
    unit_id: UUID | str | None = None,
) -> dict[str, Any]:
    """The body of the letter's reading: the payload of
    `finalize_owner_reply` without the email and the digest. The
    association is the fixture's first unless another is named."""
    return {
        "association_id": str(association_id or company.association_ids[0]),
        "unit_id": None if unit_id is None else str(unit_id),
        "parts": parts,
    }


def read_letter(client: ApiClient, email_id: UUID | str, body: dict[str, Any]) -> Any:
    """Ask the letter's reading."""
    return client.post(f"/api/owner-emails/{email_id}/letter", body)


def finalize_payload(
    email_id: UUID | str, body: dict[str, Any], letter_sha256: str
) -> dict[str, Any]:
    return {"email_id": str(email_id), **body, "letter_sha256": letter_sha256}


def finalize(
    client: ApiClient, actor: Actor, email_id: UUID | str, body: dict[str, Any]
) -> dict[str, Any]:
    """Finalize a reply as a person does: read the letter, and hand its
    digest back with the command. Gives the command's result."""
    read = read_letter(client, email_id, body)
    assert read.status_code == 200, read.content
    return executed(
        "finalize_owner_reply",
        finalize_payload(email_id, body, read.json()["letter_sha256"]),
        actor,
    )


def set_aside(
    actor: Actor, email_id: UUID | str, reason: str = "no_reply_needed", **fields: Any
) -> Any:
    """Send `set_owner_email_aside`, and give the call's outcome."""
    return run_command(
        "set_owner_email_aside",
        {"email_id": str(email_id), "reason": reason, **fields},
        actor,
    )
