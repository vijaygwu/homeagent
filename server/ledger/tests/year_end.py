"""Test support for the year end: the two commands as a test calls them,
months closed one after the other, books of one year whose figures the
tests write out by hand, what is stored, and closed years written by raw
SQL around the command.

Not a test module.
"""

import datetime
from dataclasses import dataclass
from typing import Any
from uuid import UUID, uuid4

from actions.actor import Actor
from actions.tests.world import World
from conftest import executed
from ledger.checks import year_end_problems
from ledger.models import FiscalYearClose, JournalEntry, JournalLine, Period
from ledger.tests.books import Books, books_of, new_books, run_sql, set_up_payload
from ledger.tests.closing import close
from ledger.tests.documents import bill, invoice, new_vendor, pay
from ledger.tests.reporting import general_entry

TABLE = "ledger_fiscal_year_close"


def open_payload(association_id: UUID, first_period: str = "2026-01") -> dict[str, Any]:
    return {"association_id": str(association_id), "first_period": first_period}


def close_year_payload(
    association_id: UUID, fiscal_year: str = "2025-01"
) -> dict[str, Any]:
    return {"association_id": str(association_id), "fiscal_year": fiscal_year}


def open_year(
    actor: Actor, association_id: UUID, first_period: str = "2026-01"
) -> dict[str, Any]:
    """Run open_next_year, which must succeed, and return its result."""
    return executed("open_next_year", open_payload(association_id, first_period), actor)


def close_year(
    actor: Actor, association_id: UUID, fiscal_year: str = "2025-01"
) -> dict[str, Any]:
    """Run close_fiscal_year, which must succeed, and return its result."""
    return executed(
        "close_fiscal_year", close_year_payload(association_id, fiscal_year), actor
    )


def months(first: str, count: int) -> list[str]:
    """`count` consecutive months from `first`, each written YYYY-MM, worked
    out here and not by the commands."""
    year, month = int(first[:4]), int(first[5:])
    labels = []
    for _ in range(count):
        labels.append(f"{year:04d}-{month:02d}")
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return labels


def close_months(actor: Actor, association_id: UUID, first: str, count: int) -> None:
    """Close `count` consecutive months from `first`, in order. Each close
    must succeed."""
    for period in months(first, count):
        close(actor, association_id, period)


def periods_of(association_id: UUID) -> list[tuple[str, datetime.date, str]]:
    """Every period of an association in order: (month, last day, status)."""
    return [
        (first_day.isoformat()[:7], last_day, status)
        for first_day, last_day, status in Period.objects.filter(
            association_id=association_id
        )
        .order_by("first_day")
        .values_list("first_day", "last_day", "status")
    ]


def year_rows(association_id: UUID | None = None) -> list[tuple[Any, ...]]:
    """Every closed fiscal year as stored: of one association, or of the
    company that is set."""
    where = "" if association_id is None else " WHERE association_id = %s"
    params = [] if association_id is None else [association_id]
    return run_sql(f"SELECT * FROM {TABLE}{where} ORDER BY id", params)


def year_end_entries(association_id: UUID) -> list[JournalEntry]:
    """The association's entries of the kind `year_end`, oldest date first."""
    return list(
        JournalEntry.objects.filter(
            association_id=association_id, kind="year_end"
        ).order_by("entry_date", "id")
    )


def entry_lines(entry_id: UUID | str) -> list[tuple[str, str, int]]:
    """(account code, account role, signed cents) per line of an entry, in
    line order."""
    return list(
        JournalLine.objects.filter(entry_id=UUID(str(entry_id)))
        .order_by("line_number")
        .values_list("account__code", "account__role", "amount_cents")
    )


def no_year_end_problems(association_id: UUID) -> None:
    """L9-12: the ledger's own check of an association's closed years
    reports nothing."""
    assert year_end_problems(association_id) == []


def books_from(
    actor: Actor, start_month: int, first_period: str, **opening: int
) -> Books:
    """A new association whose fiscal year starts in `start_month`, with a
    ledger whose first month is `first_period`."""
    association_id = UUID(
        executed(
            "create_association",
            {
                "name": f"Year End Association {uuid4().hex[:8]}",
                "kind": "hoa",
                "state": "TX",
                "fiscal_year_start_month": start_month,
            },
            actor,
        )["association_id"]
    )
    executed(
        "set_up_ledger", set_up_payload(association_id, first_period, **opening), actor
    )
    return books_of(association_id)


@dataclass(frozen=True)
class OneYear:
    """Books of 2025 whose year end the tests write out by hand: see
    `one_year`."""

    books: Books
    unit_id: UUID
    landscaper_id: UUID
    roofer_id: UUID

    @property
    def association_id(self) -> UUID:
        return self.books.association_id


# What 2025 of `one_year` earned and spent, by fund, and the lines of the
# entry that closes it, in account code order: (code, role, signed cents).
# Operating: 48,000 of assessments less 4,000 of landscaping, 900 of pool
# and 1,200 of plumbing. Reserve: 12,000 of assessments and 300 of interest
# less 2,500 of roofing.
ONE_YEAR_NET = {"operating": 41_900, "reserve": 9_800}
ONE_YEAR_CLOSING_LINES = [
    ("3000", "operating_fund_balance", -41_900),
    ("3500", "reserve_fund_balance", -9_800),
    ("4000", "operating_assessment_revenue", 48_000),
    ("4500", "reserve_assessment_revenue", 12_000),
    ("4600", "reserve_interest_income", 300),
    ("6100", "expense_landscaping", -4_000),
    ("6110", "expense_pool", -900),
    ("6200", "expense_plumbing", -1_200),
    ("7100", "expense_roofing", -2_500),
]
# The ledger opens with this much in each fund's balance account.
ONE_YEAR_OPENING = {"operating": 100_000, "reserve": 200_000}


def one_year(world: World) -> OneYear:
    """A new association with 100,000 cents of operating cash and 200,000
    of reserve cash on 2025-01-01, one unit, and revenue and expenses in
    both funds through 2025. No month is closed and no month is added.

    The unit is billed 30,000 on January 1 and again on July 1, 6,000 of
    each for the reserve fund, and pays the first on January 10. A
    landscaping invoice of 4,000 is dated March 15 and a roofing invoice of
    2,500, which the reserve fund bears, June 10. A general entry of
    September 12 spends 900 of operating cash on the pool, and one of
    November 20 takes 300 of interest into the reserve cash. A plumbing
    invoice of 1,200 is dated December 31, the year's last day.

    No bill is approved or paid, and the unit owes July's 30,000.
    """
    admin = world.admin
    books = new_books(admin, **ONE_YEAR_OPENING)
    unit_id = world.fresh_unit(books.association_id)
    landscaper_id = world.company.vendor_id
    roofer_id = new_vendor(admin, "roofing")
    bill(admin, unit_id, "2025-01", "2025-01-01", 30_000, 6_000)
    pay(admin, unit_id, "2025-01-10", 30_000)
    invoice(admin, books, landscaper_id, "expense_landscaping", "2025-03-15", 4_000)
    invoice(admin, books, roofer_id, "expense_roofing", "2025-06-10", 2_500)
    bill(admin, unit_id, "2025-07", "2025-07-01", 30_000, 6_000)
    general_entry(admin, books, "2025-09-12", "expense_pool", "operating_cash", 900)
    general_entry(
        admin, books, "2025-11-20", "reserve_cash", "reserve_interest_income", 300
    )
    invoice(admin, books, landscaper_id, "expense_plumbing", "2025-12-31", 1_200)
    return OneYear(books, unit_id, landscaper_id, roofer_id)


def ready_to_close(world: World) -> OneYear:
    """The books of `one_year` with 2026 opened and all twelve months of
    2025 closed: every condition for closing the fiscal year 2025-01 is
    met, and it is not closed."""
    year = one_year(world)
    open_year(world.admin, year.association_id, "2026-01")
    close_months(world.admin, year.association_id, "2025-01", 12)
    return year


# --- Closed years written by raw SQL, around the command ------------------------


def insert_year(
    books: Books,
    first_month: str = "2025-01-01",
    last_day: str | None = None,
    /,
    using: str = "default",
    **columns: Any,
) -> UUID:
    """Insert a ledger_fiscal_year_close row by raw SQL, closed by the
    system actor with no closing entry unless `columns` says otherwise.
    `first_month` is a day, written YYYY-MM-DD; with no `last_day` it is
    the day before the same day one year later. `columns` overrides any
    column."""
    if last_day is None:
        first = datetime.date.fromisoformat(first_month)
        last_day = (
            datetime.date(first.year + 1, first.month, first.day)
            - datetime.timedelta(days=1)
        ).isoformat()
    row: dict[str, Any] = {
        "company_id": books.company_id,
        "association_id": books.association_id,
        "first_month": first_month,
        "last_day": last_day,
        "closing_entry_id": None,
        "closed_by_type": "system",
        "closed_by_id": None,
        **columns,
    }
    names = ", ".join(row)
    marks = ", ".join(["%s"] * len(row))
    ((row_id,),) = run_sql(
        f"INSERT INTO {TABLE} ({names}) VALUES ({marks}) RETURNING id",
        list(row.values()),
        using,
    )
    assert isinstance(row_id, UUID)
    return row_id


def stored_year(row_id: UUID | str) -> FiscalYearClose:
    return FiscalYearClose.objects.get(pk=row_id)
