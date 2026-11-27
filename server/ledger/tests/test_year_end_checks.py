"""`year_end_problems` (L9-12 of docs/specs/m1-9-year-end.md): it reports
nothing for the years the command closes, and it is able to fail, on rows
the database accepts, in each of the six ways a year end can be wrong in
the tables.

A year end is not a month's business, so the close of a month does not run
this check: `test_the_close_runs_the_five_checks` in test_close.py holds
the close to its five.
"""

from uuid import UUID, uuid4

import pytest

from actions.tests.world import World
from ledger.checks import year_end_problems
from ledger.commands import close_period
from ledger.models import FiscalYearClose
from ledger.tests.books import (
    Books,
    books_of,
    check_constraints_now,
    insert_entry,
    insert_line,
    new_books,
)
from ledger.tests.closing import close
from ledger.tests.reporting import general_entry
from ledger.tests.year_end import (
    books_from,
    close_months,
    close_year,
    insert_year,
    open_year,
)


def _two_years(world: World) -> Books:
    """A new association with a ledger for 2025 and 2026, all 24 months
    open, whose operating fund earned 100 cents in March 2025."""
    books = new_books(world.admin)
    open_year(world.admin, books.association_id, "2026-01")
    books = books_of(books.association_id)
    general_entry(
        world.admin,
        books,
        "2025-03-10",
        "operating_cash",
        "operating_assessment_revenue",
        100,
    )
    return books


def _closing_entry(
    books: Books,
    cents: int = 100,
    entry_date: str = "2026-01-01",
    kind: str = "year_end",
) -> UUID:
    """An entry written by raw SQL that closes `cents` of assessment
    revenue into the operating fund's balance, as the command would."""
    entry_id = insert_entry(books, entry_date, 2, kind=kind)
    insert_line(books, entry_id, 1, "operating_fund_balance", -cents)
    insert_line(books, entry_id, 2, "operating_assessment_revenue", cents)
    return entry_id


@pytest.mark.django_db
def test_year_end_problems_reports_nothing_for_sound_years(
    world: World, books: Books
) -> None:
    """The check reports nothing after the fixture, for an association with
    no closed year and for one with no ledger, for two years closed one
    after the other through the command, for a sound year written by raw
    SQL, and for a year with nothing to close."""
    # After the fixture: the second association has its one closed year,
    # and the first has none.
    assert not FiscalYearClose.objects.filter(
        association_id=books.association_id
    ).exists()
    assert (
        FiscalYearClose.objects.filter(
            association_id=world.company.association_ids[1]
        ).count()
        == 1
    )
    for association_id in world.company.association_ids:
        assert year_end_problems(association_id) == []
    assert year_end_problems(uuid4()) == []

    # Two years closed through the command, the second with a loss and with
    # the first one's closing entry behind it.
    mine = _two_years(world)
    association_id = mine.association_id
    assert year_end_problems(association_id) == []
    close_months(world.admin, association_id, "2025-01", 12)
    close_year(world.admin, association_id, "2025-01")
    assert year_end_problems(association_id) == []
    general_entry(world.admin, mine, "2026-05-05", "expense_pool", "operating_cash", 30)
    open_year(world.admin, association_id, "2027-01")
    close_months(world.admin, association_id, "2026-01", 12)
    close_year(world.admin, association_id, "2026-01")
    assert FiscalYearClose.objects.filter(association_id=association_id).count() == 2
    assert year_end_problems(association_id) == []

    # A sound year written by raw SQL, as the command would write it.
    raw = _two_years(world)
    insert_year(raw, "2025-01-01", closing_entry_id=_closing_entry(raw))
    check_constraints_now()
    assert year_end_problems(raw.association_id) == []
    # A year with nothing to close has no closing entry, and a part year in
    # an association whose year starts in July is a year like any other.
    july = books_from(world.admin, 7, "2025-06")
    close(world.admin, july.association_id, "2025-06")
    result = close_year(world.admin, july.association_id, "2024-07")
    assert result["closing_entry_id"] is None
    assert year_end_problems(july.association_id) == []
    # Nothing leaks from one association's check into another's.
    assert year_end_problems(association_id) == []


DAMAGE = (
    "a closing entry of another kind",
    "a closing entry with another date",
    "an entry that closes no year",
    "a line on an asset account",
    "an account left with a balance",
    "the wrong first month",
    "a gap between two years",
)


@pytest.mark.parametrize("damage", DAMAGE)
@pytest.mark.django_db
def test_year_end_problems_reports(world: World, damage: str) -> None:
    """protects=each way a year end can be wrong in the tables is reported;
    fails_when=a wrong row or entry goes unreported;
    no_claim=rows written by raw SQL.
    """
    mine = _two_years(world)
    association_id = mine.association_id
    name = "fiscal year from 2025-01"
    assert year_end_problems(association_id) == []

    if damage == "a closing entry of another kind":
        # The right lines on the right day, in a general entry.
        entry_id = _closing_entry(mine, kind="general")
        insert_year(mine, "2025-01-01", closing_entry_id=entry_id)
        expected = [
            f"{name}: its closing entry {entry_id} is of the kind general, not year_end"
        ]
    elif damage == "a closing entry with another date":
        # The right lines in a year-end entry, a day late.
        entry_id = _closing_entry(mine, entry_date="2026-01-02")
        insert_year(mine, "2025-01-01", closing_entry_id=entry_id)
        expected = [
            (
                f"{name}: its closing entry {entry_id} is dated 2026-01-02, not "
                "2026-01-01, the day after the year's last day"
            )
        ]
    elif damage == "an entry that closes no year":
        # A year-end entry with no row at all, and then one beside a year
        # that another entry closes.
        entry_id = _closing_entry(mine)
        expected = [
            (
                f"year_end entry {entry_id} dated 2026-01-01 is no closed year's "
                "closing entry"
            )
        ]
        assert year_end_problems(association_id) == expected
        stray = insert_entry(mine, "2026-06-30", 2, kind="year_end")
        insert_line(mine, stray, 1, "operating_fund_balance", 5)
        insert_line(mine, stray, 2, "operating_fund_balance", -5)
        insert_year(mine, "2025-01-01", closing_entry_id=entry_id)
        expected = [
            f"year_end entry {stray} dated 2026-06-30 is no closed year's closing entry"
        ]
    elif damage == "a line on an asset account":
        # The closing entry also moves cash against what the operating
        # fund owes: an asset and a liability, in balance.
        entry_id = insert_entry(mine, "2026-01-01", 4, kind="year_end")
        insert_line(mine, entry_id, 1, "operating_cash", 50)
        insert_line(mine, entry_id, 2, "due_to_reserve", -50)
        insert_line(mine, entry_id, 3, "operating_fund_balance", -100)
        insert_line(mine, entry_id, 4, "operating_assessment_revenue", 100)
        insert_year(mine, "2025-01-01", closing_entry_id=entry_id)
        expected = [
            (
                f"line 1 of the year_end entry {entry_id} is on account 1000, which "
                "is of the type asset"
            ),
            (
                f"line 2 of the year_end entry {entry_id} is on account 2900, which "
                "is of the type liability"
            ),
        ]
    elif damage == "an account left with a balance":
        # The closing entry carries 60 of the 100 cents the year earned.
        entry_id = _closing_entry(mine, cents=60)
        insert_year(mine, "2025-01-01", closing_entry_id=entry_id)
        expected = [
            (
                f"{name}: account 4000 is left with -40 cents as of 2025-12-31 once "
                "the closing entry is counted"
            )
        ]
    elif damage == "the wrong first month":
        # A year from February in an association whose year starts in
        # January. It holds January 2026 as well, which earned nothing.
        entry_id = _closing_entry(mine, entry_date="2026-02-01")
        insert_year(mine, "2025-02-01", closing_entry_id=entry_id)
        expected = [
            (
                "fiscal year from 2025-02: its first month is month 2 and the "
                "association's fiscal year starts in month 1"
            )
        ]
    else:
        # 2025 and 2027 are closed, and 2026 between them is not. Nothing
        # was earned or spent after 2025, so 2027 has no closing entry.
        insert_year(mine, "2025-01-01", closing_entry_id=_closing_entry(mine))
        insert_year(mine, "2027-01-01")
        expected = [
            (
                "fiscal year from 2027-01: no closed year ends on 2026-12-31, the "
                "day before it starts"
            )
        ]
    check_constraints_now()
    assert year_end_problems(association_id) == expected

    # A second kind of damage is reported beside the first: a year closed
    # with no closing entry while an account of it still holds a balance.
    if damage == "an account left with a balance":
        general_entry(
            world.admin, mine, "2026-04-04", "expense_pool", "operating_cash", 7
        )
        insert_year(mine, "2026-01-01")
        assert year_end_problems(association_id) == [
            *expected,
            (
                "fiscal year from 2026-01: account 4000 is left with -40 cents as of "
                "2026-12-31 once the closing entry is counted"
            ),
            (
                "fiscal year from 2026-01: account 6110 is left with 7 cents as of "
                "2026-12-31 once the closing entry is counted"
            ),
        ]

    # The close of a month does not run this check: a damaged year end does
    # not stop a month from closing.
    assert "year_end_problems" not in [check.__name__ for check in close_period.CHECKS]
    close(world.admin, association_id, "2025-01")
    # Another association's check says nothing of it.
    assert year_end_problems(new_books(world.admin).association_id) == []
    assert year_end_problems(world.company.association_ids[1]) == []
