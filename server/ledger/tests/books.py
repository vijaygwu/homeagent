"""Test support for the ledger: one association's books as the tests address
them, payload builders, and rows written by raw SQL around the commands.

Not a test module.
"""

import secrets
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import ProgrammingError, connections, transaction

from accounts.bootstrap import create_company
from actions.actor import Actor
from conftest import PASSWORD, executed, staff_actor
from ledger.models import Account, JournalEntry, JournalLine, Period
from tenancy.context import set_company

# One payload line as a test writes it: (account role, side, amount in cents).
Row = tuple[str, str, int]


@dataclass(frozen=True)
class Books:
    """One association's ledger. The company must be set to read it."""

    company_id: UUID
    association_id: UUID
    # By role, and by "YYYY-MM".
    accounts: dict[str, Account]
    periods: dict[str, Period]

    def account_id(self, role: str) -> str:
        return str(self.accounts[role].id)

    def lines(self, *rows: Row) -> list[dict[str, Any]]:
        """Payload lines for post_journal_entry."""
        return [
            {"account_id": self.account_id(role), "side": side, "amount_cents": cents}
            for role, side, cents in rows
        ]

    def entry(
        self, *rows: Row, entry_date: str = "2025-03-10", memo: str = "Test entry"
    ) -> dict[str, Any]:
        """A post_journal_entry payload for this association."""
        return {
            "association_id": str(self.association_id),
            "entry_date": entry_date,
            "memo": memo,
            "lines": self.lines(*rows),
        }


# A balanced entry inside the operating fund, and one that touches both funds.
OPERATING_PAIR: tuple[Row, ...] = (
    ("expense_plumbing", "debit", 1_250),
    ("operating_cash", "credit", 1_250),
)
TWO_FUNDS: tuple[Row, ...] = (
    ("expense_landscaping", "debit", 700),
    ("operating_cash", "credit", 700),
    ("reserve_cash", "debit", 300),
    ("reserve_fund_balance", "credit", 300),
)


def books_of(association_id: UUID) -> Books:
    """The books of an association that has a ledger. The company must be set."""
    accounts = {
        account.role: account
        for account in Account.objects.filter(association_id=association_id)
    }
    periods = {
        period.first_day.isoformat()[:7]: period
        for period in Period.objects.filter(association_id=association_id)
    }
    assert len(accounts) == 24 and periods, "the association has no ledger"
    company_id = next(iter(accounts.values())).company_id
    return Books(company_id, association_id, accounts, periods)


def new_association(actor: Actor, name: str | None = None) -> UUID:
    """A new association with no units and no ledger."""
    result = executed(
        "create_association",
        {
            "name": name or f"Ledger Association {uuid4().hex[:8]}",
            "kind": "hoa",
            "state": "TX",
        },
        actor,
    )
    return UUID(result["association_id"])


def set_up_payload(
    association_id: UUID,
    first_period: str = "2025-01",
    operating: int = 0,
    reserve: int = 0,
) -> dict[str, Any]:
    return {
        "association_id": str(association_id),
        "first_period": first_period,
        "opening_operating_cash_cents": operating,
        "opening_reserve_cash_cents": reserve,
    }


def new_books(actor: Actor, operating: int = 0, reserve: int = 0) -> Books:
    """A new association with a ledger for 2025 and nothing else."""
    association_id = new_association(actor)
    executed(
        "set_up_ledger",
        set_up_payload(association_id, "2025-01", operating, reserve),
        actor,
    )
    return books_of(association_id)


def journal(association_id: UUID) -> tuple[list[Any], list[Any]]:
    """Every entry and every line of an association, as stored."""
    return (
        list(
            JournalEntry.objects.filter(association_id=association_id)
            .order_by("id")
            .values_list()
        ),
        list(
            JournalLine.objects.filter(association_id=association_id)
            .order_by("id")
            .values_list()
        ),
    )


def stored_lines(entry_id: UUID) -> list[tuple[int, str, str, int]]:
    """(line number, account role, fund code, signed cents) per line of an
    entry, in line order."""
    return list(
        JournalLine.objects.filter(entry_id=entry_id)
        .order_by("line_number")
        .values_list("line_number", "account__role", "fund__code", "amount_cents")
    )


# --- Rows written by raw SQL, around the commands ---------------------------


def run_sql(
    sql: str, params: list[Any] | None = None, using: str = "default"
) -> list[tuple[Any, ...]]:
    """Run one statement; return its rows, or [] if it returns none."""
    with connections[using].cursor() as cursor:
        cursor.execute(sql, params or [])
        return list(cursor.fetchall()) if cursor.description else []


def close_period(period_id: UUID, using: str = "default") -> None:
    """Close a period the way the tests of this child do: an UPDATE of
    status, which the period trigger allows. The close command is child 4."""
    with connections[using].cursor() as cursor:
        cursor.execute(
            "UPDATE ledger_period SET status = 'closed' WHERE id = %s", [period_id]
        )
        assert cursor.rowcount == 1


def insert_entry(
    books: Books,
    entry_date: str,
    line_count: int,
    using: str = "default",
    **columns: Any,
) -> UUID:
    """Insert a journal_entry row by raw SQL. `columns` overrides any column;
    by default the entry is a general one in the period that holds its date."""
    if "period_id" not in columns:
        columns["period_id"] = books.periods[entry_date[:7]].id
    row: dict[str, Any] = {
        "company_id": books.company_id,
        "association_id": books.association_id,
        "entry_date": entry_date,
        "kind": "general",
        "memo": "Written by raw SQL",
        "line_count": line_count,
        "actor_type": "system",
        "command_name": "raw_sql",
        "request_id": uuid4(),
        **columns,
    }
    names = ", ".join(row)
    marks = ", ".join(["%s"] * len(row))
    ((entry_id,),) = run_sql(
        f"INSERT INTO journal_entry ({names}) VALUES ({marks}) RETURNING id",
        list(row.values()),
        using,
    )
    assert isinstance(entry_id, UUID)
    return entry_id


def insert_line(
    books: Books,
    entry_id: UUID,
    line_number: int,
    role: str,
    amount_cents: int,
    using: str = "default",
    **columns: Any,
) -> None:
    """Insert a journal_line row by raw SQL on the account with `role`,
    carrying that account's fund and sub-ledger kind unless `columns` says
    otherwise."""
    account = books.accounts[role]
    row: dict[str, Any] = {
        "company_id": books.company_id,
        "association_id": books.association_id,
        "entry_id": entry_id,
        "line_number": line_number,
        "account_id": account.id,
        "fund_id": account.fund_id,
        "subledger": account.subledger,
        "amount_cents": amount_cents,
        **columns,
    }
    names = ", ".join(row)
    marks = ", ".join(["%s"] * len(row))
    run_sql(
        f"INSERT INTO journal_line ({names}) VALUES ({marks})",
        list(row.values()),
        using,
    )


def insert_balanced_pair(
    books: Books, entry_id: UUID, first_line_number: int = 1, cents: int = 1_000
) -> None:
    """Two lines inside the operating fund that sum to zero."""
    insert_line(books, entry_id, first_line_number, "expense_plumbing", cents)
    insert_line(books, entry_id, first_line_number + 1, "operating_cash", -cents)


def check_constraints_now(using: str = "default") -> None:
    """Run every deferred constraint now, as COMMIT would, then defer them
    again so that later rows in the same transaction are not checked early."""
    run_sql("SET CONSTRAINTS ALL IMMEDIATE", using=using)
    run_sql("SET CONSTRAINTS ALL DEFERRED", using=using)


@contextmanager
def refused_when_checked(match: str, using: str = "default") -> Iterator[None]:
    """The rows written inside are accepted one by one and refused, with a
    message matching `match`, when the deferred constraints run. Everything
    written inside is rolled back."""
    reached_the_check = False
    with (
        pytest.raises(ProgrammingError, match=match),
        transaction.atomic(using=using),
    ):
        yield
        reached_the_check = True
        run_sql("SET CONSTRAINTS ALL IMMEDIATE", using=using)
    assert reached_the_check, "refused before the deferred constraints ran"


# --- Books that are really committed ----------------------------------------


@dataclass(frozen=True)
class CommittedBooks:
    """A company of its own, committed, with one association and its ledger."""

    company_id: UUID
    admin: Actor
    books: Books


def commit_books(label: str, operating: int = 0, reserve: int = 0) -> CommittedBooks:
    """Create and commit a company with one association and a ledger for
    2025. For the tests that commit: the rows are left behind, as theirs are."""
    email = f"commit-{secrets.token_hex(8)}@example.com"
    with transaction.atomic():
        company_id, admin_id = create_company(f"{label} Management", email, PASSWORD)
        admin = staff_actor(admin_id)
        books = new_books(admin, operating, reserve)
    return CommittedBooks(company_id, admin, books)


def committed_journal_counts(company_id: UUID, association_id: UUID) -> tuple[int, int]:
    """(entries, lines) of an association as a new transaction sees them."""
    with transaction.atomic():
        set_company(company_id)
        return (
            JournalEntry.objects.filter(association_id=association_id).count(),
            JournalLine.objects.filter(association_id=association_id).count(),
        )
