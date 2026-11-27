"""Test support for budgets: payload builders, the command as a test calls
it, what is stored, and budgets and lines written by raw SQL around the
command.

Not a test module.
"""

import datetime
from typing import Any
from uuid import UUID

from actions.actor import Actor
from conftest import executed
from ledger.checks import budget_problems
from ledger.models import BudgetLine
from ledger.tests.books import Books, run_sql

BUDGET_TABLES = ("ledger_budget", "ledger_budget_line")

# Twelve unequal amounts for a revenue account and twelve for an expense
# account, so that an amount stored in the wrong month, or under the wrong
# account, shows.
REVENUE_MONTHS = [100_000 + 1_000 * month for month in range(12)]
EXPENSE_MONTHS = [40_000 + 700 * month for month in range(12)]


def months_from(first_month: str) -> list[datetime.date]:
    """The first days of the twelve months from `first_month`, written
    YYYY-MM, worked out here and not by the command."""
    year, month = int(first_month[:4]), int(first_month[5:])
    days = []
    for _ in range(12):
        days.append(datetime.date(year, month, 1))
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return days


def budget_payload(
    books: Books,
    first_month: str = "2026-01",
    adopted_on: Any = None,
    **monthly_cents: Any,
) -> dict[str, Any]:
    """An adopt_budget payload for the books' association: one line per
    account role named, each with the amounts given. With no role named it
    budgets assessments and landscaping, twelve unequal months each. The
    adoption is dated the first day of `first_month` unless the test names
    a day."""
    amounts = monthly_cents or {
        "operating_assessment_revenue": REVENUE_MONTHS,
        "expense_landscaping": EXPENSE_MONTHS,
    }
    return {
        "association_id": str(books.association_id),
        "first_month": first_month,
        "adopted_on": adopted_on or f"{first_month}-01",
        "lines": [
            {"account_id": books.account_id(role), "monthly_cents": cents}
            for role, cents in amounts.items()
        ],
    }


def adopt(
    actor: Actor, books: Books, first_month: str = "2026-01", **monthly_cents: Any
) -> UUID:
    """Run adopt_budget, which must succeed, and return the budget's id."""
    result = executed(
        "adopt_budget", budget_payload(books, first_month, **monthly_cents), actor
    )
    return UUID(result["budget_id"])


def equal_months(cents: int) -> list[int]:
    """The same amount in each of twelve months."""
    return [cents] * 12


# --- What is stored ----------------------------------------------------------


def budget_rows(association_id: UUID | None = None) -> dict[str, list[tuple[Any, ...]]]:
    """Every budget and every budget line, as stored: of one association,
    or of the company that is set."""
    where = "" if association_id is None else " WHERE association_id = %s"
    params = [] if association_id is None else [association_id]
    return {
        table: run_sql(f"SELECT * FROM {table}{where} ORDER BY id", params)
        for table in BUDGET_TABLES
    }


def stored_lines(budget_id: UUID) -> dict[str, list[tuple[datetime.date, int]]]:
    """A budget's lines by account role, each as (month, cents) in month
    order."""
    lines: dict[str, list[tuple[datetime.date, int]]] = {}
    for role, month, cents in (
        BudgetLine.objects.filter(budget_id=budget_id)
        .order_by("account__code", "month")
        .values_list("account__role", "month", "amount_cents")
    ):
        lines.setdefault(role, []).append((month, cents))
    return lines


def no_budget_problems(association_id: UUID) -> None:
    """L8-8: the ledger's own check of an association's budgets reports
    nothing."""
    assert budget_problems(association_id) == []


# --- Budgets written by raw SQL, around the command ---------------------------


def _insert(table: str, row: dict[str, Any], using: str = "default") -> UUID:
    names = ", ".join(row)
    marks = ", ".join(["%s"] * len(row))
    ((row_id,),) = run_sql(
        f"INSERT INTO {table} ({names}) VALUES ({marks}) RETURNING id",
        list(row.values()),
        using,
    )
    assert isinstance(row_id, UUID)
    return row_id


def insert_budget(
    books: Books,
    first_month: str = "2026-01-01",
    /,
    using: str = "default",
    **columns: Any,
) -> UUID:
    """Insert a ledger_budget row by raw SQL, adopted by the system actor on
    its first day unless `columns` says otherwise. `first_month` is a day,
    written YYYY-MM-DD. `columns` overrides any column."""
    return _insert(
        "ledger_budget",
        {
            "company_id": books.company_id,
            "association_id": books.association_id,
            "first_month": first_month,
            "adopted_on": first_month,
            "adopted_by_type": "system",
            "adopted_by_id": None,
            **columns,
        },
        using,
    )


def insert_budget_line(
    books: Books,
    budget_id: UUID,
    first_month: str,
    role: str,
    month: str,
    amount_cents: int = 1_000,
    /,
    using: str = "default",
    **columns: Any,
) -> UUID:
    """Insert a ledger_budget_line row by raw SQL on the account with
    `role`. `first_month` and `month` are days, written YYYY-MM-DD.
    `columns` overrides any column."""
    return _insert(
        "ledger_budget_line",
        {
            "company_id": books.company_id,
            "association_id": books.association_id,
            "budget_id": budget_id,
            "first_month": first_month,
            "account_id": books.accounts[role].id,
            "month": month,
            "amount_cents": amount_cents,
            **columns,
        },
        using,
    )


def raw_budget(
    books: Books,
    first_month: str = "2026-01",
    months: int = 12,
    role: str = "operating_assessment_revenue",
) -> UUID:
    """A budget written by raw SQL as adopt_budget would write it, for one
    account: the budget row and one line of 1,000 cents for each of the
    first `months` months of its year. With twelve it is sound."""
    days = months_from(first_month)
    budget_id = insert_budget(books, days[0].isoformat())
    for day in days[:months]:
        insert_budget_line(books, budget_id, days[0].isoformat(), role, day.isoformat())
    return budget_id
