"""Rows of the tables of owners' emails written by raw SQL, around the
commands, for the tests of what the database itself holds
(docs/specs/m4-2-1-owner-emails.md, "Tables" and "Fixture", and
docs/specs/m4-2-2-owner-reply-agent.md, "Fixture").

Each table has a function that gives a row the database accepts, as a
dictionary of its columns, and one that inserts it. `one_of_each` writes
one row of each of the four for a company: the tests' fixture holds none,
so a test that asks a row of every fenced table gives its company these,
beside the inspections' own `one_of_each`.

A reply and a handling name a staff member, and a draft an agent.
`a_staff_member` and `an_agent` of the inspections' rows give the
company's own, and write one by raw SQL only where the company has none.

Not a test module. Every name, address and text here is made up.
"""

import hashlib
import json
from typing import Any
from uuid import UUID, uuid4

from correspondence.tests.support import CORRESPONDENCE_TABLES, DRAFT_TABLE, run_sql
from inspections.tests.raw_rows import a_staff_member, an_agent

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


# Why a draft's row needs a person unless a test says otherwise: the words
# the runner stores for a reply that held no answer.
DRAFT_REASON = "the reply held no answer"


def draft_row(
    company_id: UUID,
    email_id: UUID,
    agent_id: UUID,
    association_id: UUID,
    /,
    **columns: Any,
) -> dict[str, Any]:
    """What the Owner reply agent made of an email, as a draft that needs
    a person: the reply held no answer, so the row names no proposal and
    no home, and nothing was left out or left open. The stand-in made it,
    which reports no tokens. `unusable` and `left_open` go in as JSON
    text, also where `columns` give them; a `None` for one stays a SQL
    null."""
    row = {
        "company_id": company_id,
        "email_id": email_id,
        "agent_id": agent_id,
        "association_id": association_id,
        "unit_id": None,
        "sections_sent": 0,
        "outcome": "needs_person",
        "disposition": "nothing_to_cite",
        "proposal_id": None,
        "reason": DRAFT_REASON,
        "unusable": [],
        "left_open": [],
        "model": "stand-in",
        "prompt_version": "stand-in",
        "input_tokens": 0,
        "output_tokens": 0,
        "cache_read_tokens": 0,
        "cache_write_tokens": 0,
        **columns,
    }
    for name in ("unusable", "left_open"):
        if row[name] is not None and not isinstance(row[name], str):
            row[name] = json.dumps(row[name])
    return row


def proposed(proposal_id: UUID) -> dict[str, Any]:
    """The columns of a draft of the other outcome: it waits as that
    proposal, and has no reason."""
    return {
        "outcome": "proposed",
        "disposition": "drafted",
        "proposal_id": proposal_id,
        "reason": None,
    }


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


def insert_draft(
    company_id: UUID,
    email_id: UUID,
    agent_id: UUID,
    association_id: UUID,
    /,
    using: str = "default",
    **columns: Any,
) -> UUID:
    return insert(
        DRAFT_TABLE,
        draft_row(company_id, email_id, agent_id, association_id, **columns),
        using,
    )


def the_draft_of(email_id: UUID, using: str = "default") -> UUID:
    """The id of the one draft of an email, as the connection sees it."""
    ((draft_id,),) = run_sql(
        f"SELECT id FROM {DRAFT_TABLE} WHERE email_id = %s", [email_id], using
    )
    assert isinstance(draft_id, UUID)
    return draft_id


# --- One row of each ------------------------------------------------------------


def one_of_each(
    company_id: UUID,
    association_id: UUID,
    unit_id: UUID,
    staff_user_id: UUID | None = None,
    using: str = "default",
) -> dict[str, UUID]:
    """One row of each of the four tables for a company, by raw SQL. It
    gives the id of each of the first piece's three, by its table, in the
    order of `CORRESPONDENCE_TABLES`; the draft is its email's one, which
    `the_draft_of` finds.

    An email, the reply to it, which names the association and the home,
    the handling that says the email was replied to by that reply, and
    what the Owner reply agent made of the email before a person replied:
    a draft of that association that needs a person, which names no
    proposal and no home. The home is a home of the association, which the
    database holds: a caller hands in an association and a home of it.
    That the sender owns the home is the command's alone to hold.

    The staff member the reply and the handling name is the one given, or
    the company's own of the lowest id, and the agent the draft names is
    the company's own of the lowest id. Each is written here, by raw SQL,
    only where the company has none: for a company of the tests' fixture
    no row is written outside the four tables.
    """
    staff_member = staff_user_id or a_staff_member(company_id, using)
    email = insert_email(company_id, using=using)
    reply = insert_reply(
        company_id, email, association_id, unit_id, staff_member, using=using
    )
    handling = insert_handling(
        company_id, email, staff_member, using=using, **replied(reply)
    )
    insert_draft(
        company_id, email, an_agent(company_id, using), association_id, using=using
    )
    made = {
        "owner_email": email,
        "owner_reply": reply,
        "owner_email_handling": handling,
    }
    assert tuple(made) == CORRESPONDENCE_TABLES
    return made
