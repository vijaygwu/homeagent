"""Rows of the three tables of owners' emails written by raw SQL, around
the commands, for the tests of what the database itself holds
(docs/specs/m4-2-1-owner-emails.md, "Tables" and "Fixture").

Each table has a function that gives a row the database accepts, as a
dictionary of its columns, and one that inserts it. `one_of_each` writes
one row of each of the three for a company: the tests' fixture holds none,
so a test that asks a row of every fenced table gives its company these,
beside the inspections' own `one_of_each`.

A reply and a handling name a staff member. `a_staff_member` of the
inspections' rows gives the company's own, and writes one by raw SQL only
where the company has none.

Not a test module. Every name, address and text here is made up.
"""

import hashlib
import json
from typing import Any
from uuid import UUID, uuid4

from correspondence.tests.support import CORRESPONDENCE_TABLES, run_sql
from inspections.tests.raw_rows import a_staff_member

# The letter a reply's row holds unless a test says otherwise.
LETTER = "Hello,\n\nA made-up answer.\n\nA made-up manager\n"
# The parts a reply's row holds unless a test says otherwise: one answer
# that cites nothing.
PARTS: list[dict[str, Any]] = [
    {"point": None, "answer": "A made-up answer.", "sources": []}
]
# The day a reply's figures are of unless a test says otherwise.
AS_OF = "2025-03-11"


def letter_sha256(letter: str) -> str:
    """The digest a reply's row must hold for its letter: the SHA-256 of
    the letter as UTF-8, in lowercase hexadecimal."""
    return hashlib.sha256(letter.encode("utf-8")).hexdigest()


def insert(table: str, row: dict[str, Any], using: str = "default") -> UUID:
    """Insert one row by raw SQL and return its id."""
    names = ", ".join(row)
    marks = ", ".join(["%s"] * len(row))
    ((row_id,),) = run_sql(
        f"INSERT INTO {table} ({names}) VALUES ({marks}) RETURNING id",
        list(row.values()),
        using,
    )
    assert isinstance(row_id, UUID)
    return row_id


# --- A row the database accepts, table by table -------------------------------


def email_row(company_id: UUID, /, **columns: Any) -> dict[str, Any]:
    """An email taken in by the system, under a source key of its own: no
    two calls give the same key."""
    return {
        "company_id": company_id,
        "source_key": f"raw-owner-mail-{uuid4().hex}",
        "received_date": "2025-03-10",
        "from_address": "A Made-Up Owner <made-up-owner@example.com>",
        "subject": "A question about the rules",
        "body": "Hello,\n\nMay I keep a second cat?\n\nA made-up owner",
        "received_by_type": "system",
        "received_by_id": None,
        **columns,
    }


def reply_row(
    company_id: UUID,
    email_id: UUID,
    association_id: UUID,
    unit_id: UUID | None,
    staff_user_id: UUID,
    /,
    **columns: Any,
) -> dict[str, Any]:
    """A reply of one part that cites nothing, with `LETTER` as its letter.

    The digest is the letter's own, also for a letter `columns` gives,
    unless `columns` give a digest. The parts go in as JSON text.
    """
    row = {
        "company_id": company_id,
        "email_id": email_id,
        "association_id": association_id,
        "unit_id": unit_id,
        "as_of": AS_OF,
        "parts": PARTS,
        "letter": LETTER,
        "staff_user_id": staff_user_id,
        **columns,
    }
    if "letter_sha256" not in row:
        row["letter_sha256"] = letter_sha256(row["letter"])
    if row["parts"] is not None:
        row["parts"] = json.dumps(row["parts"])
    return row


def handling_row(
    company_id: UUID, email_id: UUID, staff_user_id: UUID, /, **columns: Any
) -> dict[str, Any]:
    """An email a person set aside as needing no reply."""
    return {
        "company_id": company_id,
        "email_id": email_id,
        "kind": "set_aside",
        "reply_id": None,
        "reason": "no_reply_needed",
        "note": None,
        "staff_user_id": staff_user_id,
        **columns,
    }


def replied(reply_id: UUID) -> dict[str, Any]:
    """The columns of a handling of the other kind: the email was replied
    to, by that reply."""
    return {"kind": "replied", "reply_id": reply_id, "reason": None}


# --- The same, inserted ---------------------------------------------------------


def insert_email(company_id: UUID, /, using: str = "default", **columns: Any) -> UUID:
    return insert("owner_email", email_row(company_id, **columns), using)


def insert_reply(
    company_id: UUID,
    email_id: UUID,
    association_id: UUID,
    unit_id: UUID | None,
    staff_user_id: UUID,
    /,
    using: str = "default",
    **columns: Any,
) -> UUID:
    return insert(
        "owner_reply",
        reply_row(
            company_id, email_id, association_id, unit_id, staff_user_id, **columns
        ),
        using,
    )


def insert_handling(
    company_id: UUID,
    email_id: UUID,
    staff_user_id: UUID,
    /,
    using: str = "default",
    **columns: Any,
) -> UUID:
    return insert(
        "owner_email_handling",
        handling_row(company_id, email_id, staff_user_id, **columns),
        using,
    )


# --- One row of each ------------------------------------------------------------


def one_of_each(
    company_id: UUID,
    association_id: UUID,
    unit_id: UUID,
    staff_user_id: UUID | None = None,
    using: str = "default",
) -> dict[str, UUID]:
    """One row of each of the three tables for a company, by raw SQL: the
    id of each, by its table, in the order of `CORRESPONDENCE_TABLES`.

    An email, the reply to it, which names the association and the home,
    and the handling that says the email was replied to by that reply. The
    home is a home of the association, which the database holds: a caller
    hands in an association and a home of it. That the sender owns the
    home is the command's alone to hold.

    The staff member the reply and the handling name is the one given, or
    the company's own of the lowest id, and is written here, by raw SQL,
    only where the company has none: for a company of the tests' fixture
    no row is written outside the three tables.
    """
    staff_member = staff_user_id or a_staff_member(company_id, using)
    email = insert_email(company_id, using=using)
    reply = insert_reply(
        company_id, email, association_id, unit_id, staff_member, using=using
    )
    handling = insert_handling(
        company_id, email, staff_member, using=using, **replied(reply)
    )
    made = {
        "owner_email": email,
        "owner_reply": reply,
        "owner_email_handling": handling,
    }
    assert tuple(made) == CORRESPONDENCE_TABLES
    return made
