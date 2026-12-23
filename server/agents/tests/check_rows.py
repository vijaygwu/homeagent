"""Rows of the three tables of the invoice agent's track record written by
raw SQL, around the commands, for the tests of what the database itself
holds (docs/specs/a1-agent-track-record.md, "What is stored").

Each table has a function that gives a row the database accepts, as a
dictionary of its columns. `one_of_each` writes one row of each for a
company: the tests' fixture holds none, so a test that asks a row of every
fenced table gives its company these, beside the helpers the earlier pieces
gave those tests.

Not a test module. Everything here is made up.
"""

from typing import Any
from uuid import UUID, uuid4

from correspondence.tests.raw_rows import insert
from inspections.tests.raw_rows import a_staff_member
from ledger.tests.books import run_sql

CHECK_TABLES = ("invoice_check", "invoice_check_ruling", "invoice_mistake")


def _one(sql: str, company_id: UUID, using: str) -> UUID:
    """The id of the company's first row of a statement."""
    found = run_sql(sql, [company_id], using)
    assert found, sql
    row_id = found[0][0]
    assert isinstance(row_id, UUID)
    return row_id


def bill_columns(company_id: UUID, using: str = "default") -> dict[str, Any]:
    """The six parts of a bill, on the company's own expense account, that
    account's association and its vendor."""
    ((account_id, association_id),) = run_sql(
        "SELECT id, association_id FROM ledger_account "
        "WHERE company_id = %s AND type = 'expense' ORDER BY id LIMIT 1",
        [company_id],
        using,
    )
    return {
        "association_id": association_id,
        "vendor_id": _one(
            "SELECT id FROM vendor WHERE company_id = %s ORDER BY id LIMIT 1",
            company_id,
            using,
        ),
        "expense_account_id": account_id,
        "invoice_number": "RAW-1",
        "invoice_date": "2025-03-10",
        "amount_cents": 125_000,
    }


NO_BILL: dict[str, Any] = dict.fromkeys(
    (
        "association_id",
        "vendor_id",
        "expense_account_id",
        "invoice_number",
        "invoice_date",
        "amount_cents",
    )
)


def an_email(company_id: UUID, using: str = "default") -> UUID:
    """An invoice email of its own."""
    return insert(
        "inbound_email",
        {
            "company_id": company_id,
            "source_key": f"raw-check-{uuid4().hex}",
            "received_date": "2025-03-10",
            "from_address": "A Made-Up Vendor <made-up-vendor@example.com>",
            "subject": "A made-up invoice",
            "body": "A made-up invoice for a made-up bill.",
        },
        using,
    )


def coding_row(company_id: UUID, email_id: UUID, /, **columns: Any) -> dict[str, Any]:
    """A coding of an email by the company's agent, which needs a person."""
    return {
        "company_id": company_id,
        "email_id": email_id,
        "agent_id": _one(
            "SELECT id FROM agent WHERE company_id = %s ORDER BY id LIMIT 1",
            company_id,
            columns.pop("using", "default"),
        ),
        "outcome": "needs_person",
        "disposition": "declined",
        "proposal_id": None,
        "reason": "no association is named",
        "model": "stand-in",
        "prompt_version": "stand-in",
        "input_tokens": 0,
        "output_tokens": 0,
        "cache_read_tokens": 0,
        "cache_write_tokens": 0,
        **columns,
    }


def check_row(
    company_id: UUID, email_id: UUID, coding_id: UUID, staff_id: UUID, /, **columns: Any
) -> dict[str, Any]:
    """A check that found the agent right. The parts of the bill are given
    by `bill_columns`, or `NO_BILL` with `not_a_bill` and what it differs
    in."""
    return {
        "company_id": company_id,
        "email_id": email_id,
        "coding_id": coding_id,
        "not_a_bill": False,
        "differs": [],
        "staff_user_id": staff_id,
        **columns,
    }


def ruling_row(
    company_id: UUID, check_id: UUID, staff_id: UUID, /, **columns: Any
) -> dict[str, Any]:
    return {
        "company_id": company_id,
        "check_id": check_id,
        "number": 1,
        "verdict": "agent_right",
        "staff_user_id": staff_id,
        **columns,
    }


def mistake_row(
    company_id: UUID, email_id: UUID, staff_id: UUID, /, **columns: Any
) -> dict[str, Any]:
    return {
        "company_id": company_id,
        "email_id": email_id,
        "fields": ["amount"],
        "note": None,
        "staff_user_id": staff_id,
        **columns,
    }


def one_of_each(company_id: UUID, using: str = "default") -> dict[str, UUID]:
    """A check of an email of its own, a ruling on it and a mistake reported
    for that email, for a company that has a ledger, a vendor and an
    agent, with the email's id beside them. The company must be set."""
    staff_id = a_staff_member(company_id, using)
    email_id = an_email(company_id, using)
    coding_id = insert(
        "invoice_coding", coding_row(company_id, email_id, using=using), using
    )
    check_id = insert(
        "invoice_check",
        check_row(
            company_id,
            email_id,
            coding_id,
            staff_id,
            **bill_columns(company_id, using),
        ),
        using,
    )
    return {
        "inbound_email": email_id,
        "invoice_check": check_id,
        "invoice_check_ruling": insert(
            "invoice_check_ruling", ruling_row(company_id, check_id, staff_id), using
        ),
        "invoice_mistake": insert(
            "invoice_mistake", mistake_row(company_id, email_id, staff_id), using
        ),
    }
