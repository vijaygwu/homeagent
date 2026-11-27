"""The six checks of `verify_year_end`, one by one, on books built by
commands whose year end is written out by hand.

`test_small_world_year_end` runs the command on a replayed association of
the small world, where all six hold together. Here each is shown to hold
and to fail on its own. The books are `one_year` of
`ledger/tests/year_end.py`; what the oracles would give for them is written
out below by hand. The checks of December's four statements, which need
the second oracle's leaves for a whole association, are stood in for by a
stub: the fifth check's own part, that December ends where the fund balance
accounts stand once the year is closed, is real.
"""

import dataclasses
from typing import Any
from uuid import UUID

import pytest

from actions.actor import Actor
from actions.tests.world import World, build_world
from conftest import TwoCompanies
from ledger.tests.actors import system_actor
from ledger.tests.books import (
    books_of,
    check_constraints_now,
    insert_entry,
    insert_line,
    new_books,
)
from ledger.tests.closing import close
from ledger.tests.reporting import general_entry
from ledger.tests.year_end import (
    ONE_YEAR_CLOSING_LINES,
    close_months,
    close_year,
    insert_year,
    one_year,
    open_year,
)
from world.management.commands import verify_statements as statements_command
from world.management.commands.verify_world import Check
from world.management.commands.verify_year_end import (
    CHECK_NAMES,
    YearEndExpected,
    year_end_checks,
)
from world.oracle_statements import ExpectedStatements
from world.replay import Target

# The balance of every account role of `one_year` as of 2025-12-31, signed
# with a debit positive, worked out by hand from its docstring: 30,000
# received and 900 spent from operating cash, 300 of interest into reserve
# cash, July's 30,000 still owed, three invoices unpaid, and 12,000 of
# reserve share that the operating fund owes the reserve fund.
DECEMBER_BALANCES = {
    "operating_cash": 129_100,
    "assessments_receivable": 30_000,
    "operating_payable": -5_200,
    "prepaid_assessments": 0,
    "due_to_reserve": -12_000,
    "operating_fund_balance": -100_000,
    "operating_assessment_revenue": -48_000,
    "expense_landscaping": 4_000,
    "expense_pool": 900,
    "expense_janitorial": 0,
    "expense_pest_control": 0,
    "expense_plumbing": 1_200,
    "expense_electrical": 0,
    "expense_hvac": 0,
    "expense_general_handyman": 0,
    "expense_tree_service": 0,
    "expense_bank_fees": 0,
    "reserve_cash": 200_300,
    "due_from_operating": 12_000,
    "reserve_payable": -2_500,
    "reserve_fund_balance": -200_000,
    "reserve_assessment_revenue": -12_000,
    "reserve_interest_income": -300,
    "expense_roofing": 2_500,
    "expense_painting": 0,
    "expense_paving": 0,
}
# What the oracles would give for the year end of 2025 of those books.
WANT = YearEndExpected(
    closing_lines={role: cents for _, role, cents in ONE_YEAR_CLOSING_LINES},
    fund_balances={"operating": 141_900, "reserve": 209_800},
    # Not read: `statement_checks` is stubbed in this module.
    december=ExpectedStatements({}, {}, {}, {}, {}, {}),
    december_budget={},
    december_balances=DECEMBER_BALANCES,
)


@pytest.fixture
def world(two_companies: TwoCompanies) -> World:
    """Company A of two_companies with a staff user in every role. The
    company is left set to A."""
    return build_world(two_companies.a)


@pytest.fixture(autouse=True)
def december_statements_are_taken_to_agree(monkeypatch: pytest.MonkeyPatch) -> None:
    """The checks of December's four statements against the second oracle
    are stood in for by one check that holds."""

    def stub(*arguments: Any) -> tuple[list[Check], float]:
        return [Check("stand-in", True, "", "")], 0.0

    monkeypatch.setattr(statements_command, "statement_checks", stub)


def _target(world: World, association_id: UUID) -> Target:
    """The association as `year_end_checks` takes it. The checks read its
    id and nothing else of it."""
    return Target(
        world={},
        company_id=world.company.id,
        association_key="hand-built",
        association_id=str(association_id),
        association={},
        id_map={},
    )


def _held(
    world: World, association_id: UUID, want: YearEndExpected = WANT
) -> dict[str, bool]:
    """Which of the six checks hold, by name, in the order they are made."""
    checks = year_end_checks(_target(world, association_id), 2025, want)
    assert [check.name for check in checks] == list(CHECK_NAMES)
    return {check.name: check.holds for check in checks}


def _all_but(*failed: str) -> dict[str, bool]:
    assert set(failed) <= set(CHECK_NAMES)
    return {name: name not in failed for name in CHECK_NAMES}


def _closed_books(world: World, closer: Actor) -> UUID:
    """The books of `one_year`, with 2026 opened and the twelve months of
    2025 closed by the admin, and the year 2025 closed by `closer`."""
    year = one_year(world)
    open_year(world.admin, year.association_id, "2026-01")
    close_months(world.admin, year.association_id, "2025-01", 12)
    close_year(closer, year.association_id, "2025-01")
    return year.association_id


@pytest.mark.django_db
def test_each_year_end_check_holds_and_fails_on_its_own(world: World) -> None:
    """With the year closed by the system actor and the oracles' figures
    as they are, all six checks hold. One by one: a year closed by a staff
    member fails `year closed`; another line or amount in what the oracle
    gives fails `closing entry`; another fund balance fails `next January`
    and `December statements`; and another balance as of the year's last
    day fails `December balances`."""
    system = system_actor(world.company.id)
    association_id = _closed_books(world, system)
    assert _held(world, association_id) == _all_but()
    assert sum(DECEMBER_BALANCES.values()) == 0 and len(DECEMBER_BALANCES) == 26

    # 1. The year must be closed by the system actor: the same books closed
    # by the admin fail the first check and no other.
    by_staff = _closed_books(world, world.admin)
    assert _held(world, by_staff) == _all_but("year closed")

    # 2. The closing entry's lines are exactly the oracle's, by role: a
    # cent more on one line, a line the entry does not have, and a line of
    # the entry the oracle does not give each fail the second check alone.
    lines = WANT.closing_lines
    for closing_lines in (
        {**lines, "expense_pool": lines["expense_pool"] - 1},
        {**lines, "expense_hvac": -5},
        {role: cents for role, cents in lines.items() if role != "expense_pool"},
        {},
    ):
        want = dataclasses.replace(WANT, closing_lines=closing_lines)
        assert _held(world, association_id, want) == _all_but("closing entry")

    # 4 and 5. The fund balance accounts once the year is closed: a cent
    # off in either fund fails the balance sheet of the next January, and
    # December's, which must end at the same amount.
    for fund in ("operating", "reserve"):
        want = dataclasses.replace(
            WANT,
            fund_balances={**WANT.fund_balances, fund: WANT.fund_balances[fund] + 1},
        )
        assert _held(world, association_id, want) == _all_but(
            "next January", "December statements"
        )
    # 5. A check of December's statements that does not hold fails the
    # fifth check alone.
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(
            statements_command,
            "statement_checks",
            lambda *arguments: ([Check("stand-in", False, "a", "b")], 0.0),
        )
        assert _held(world, association_id) == _all_but("December statements")

    # 6. The balances stored for December: a cent off in one role, and a
    # role too few, each fail the sixth check alone.
    for december_balances in (
        {**DECEMBER_BALANCES, "operating_cash": 129_101},
        {
            role: cents
            for role, cents in DECEMBER_BALANCES.items()
            if role != "expense_paving"
        },
    ):
        want = dataclasses.replace(WANT, december_balances=december_balances)
        assert _held(world, association_id, want) == _all_but("December balances")

    # 3. The ledger's own check of its closed years: a `year_end` entry
    # that closes no year, written by raw SQL and dated in February 2026,
    # where it touches no figure of December or of January, fails the third
    # check alone.
    books = books_of(association_id)
    stray = insert_entry(books, "2026-02-01", 2, kind="year_end")
    insert_line(books, stray, 1, "operating_fund_balance", 5)
    insert_line(books, stray, 2, "operating_fund_balance", -5)
    check_constraints_now()
    assert _held(world, association_id) == _all_but("year-end problems")


@pytest.mark.django_db
def test_year_end_checks_fail_for_books_that_are_not_ready(world: World) -> None:
    """A check whose row, entry, period or stored balances are not there
    fails and raises nothing: with nothing closed, with the months closed
    and the year open, with no next year, and with a year-end entry that
    closes no year."""
    admin = world.admin
    system = system_actor(world.company.id)
    year = one_year(world)
    association_id = year.association_id
    # Nothing is closed and 2026 does not exist: no row, no entry, no
    # period for the next January, and no stored balance of December.
    # December's balance sheet already ends where the year will be carried.
    assert _held(world, association_id) == _all_but(
        "year closed", "closing entry", "next January", "December balances"
    )
    checks = year_end_checks(_target(world, association_id), 2025, WANT)
    found = {check.name: check.found for check in checks}
    assert found["year closed"] == "no closed year"
    assert found["closing entry"] == "no closed year"
    assert found["next January"] == "no period for 2026-01"
    assert found["December balances"] == "no stored balances of 2025-12"

    # With 2026 opened and the twelve months closed, the year is still
    # open: January 2026 shows 2025's result apart from the fund balance
    # accounts, and December's stored balances are there.
    open_year(admin, association_id, "2026-01")
    close_months(admin, association_id, "2025-01", 12)
    assert _held(world, association_id) == _all_but(
        "year closed", "closing entry", "next January"
    )
    # A year the oracle gives nothing to close needs no closing entry, but
    # it still needs its row.
    nothing = dataclasses.replace(WANT, closing_lines={})
    assert not _held(world, association_id, nothing)["closing entry"]

    # Closed by the system actor, all six hold; and a later entry in the
    # new year that names a fund balance account, a prior-period
    # adjustment, moves the fund balance away from what the events give.
    close_year(system, association_id, "2025-01")
    assert _held(world, association_id) == _all_but()
    general_entry(
        admin, year.books, "2026-01-20", "operating_fund_balance", "operating_cash", 7
    )
    assert _held(world, association_id) == _all_but("next January")

    # A year with nothing to close, closed with no entry: the second check
    # holds when the oracle gives no line, and fails when it gives one.
    empty = new_books(admin)
    open_year(admin, empty.association_id, "2026-01")
    close_months(admin, empty.association_id, "2025-01", 12)
    close_year(system, empty.association_id, "2025-01")
    nothing_to_close = dataclasses.replace(
        WANT,
        closing_lines={},
        fund_balances={"operating": 0, "reserve": 0},
        december_balances=dict.fromkeys(DECEMBER_BALANCES, 0),
    )
    assert _held(world, empty.association_id, nothing_to_close) == _all_but()
    one_line = dataclasses.replace(nothing_to_close, closing_lines={"expense_pool": -1})
    assert _held(world, empty.association_id, one_line) == _all_but("closing entry")

    # With December open, its balances are not stored, and the year is not
    # closed.
    other = one_year(world)
    open_year(admin, other.association_id, "2026-01")
    close_months(admin, other.association_id, "2025-01", 11)
    assert _held(world, other.association_id) == _all_but(
        "year closed", "closing entry", "next January", "December balances"
    )
    close(admin, other.association_id, "2025-12")
    close_year(system, other.association_id, "2025-01")
    assert _held(world, other.association_id) == _all_but()


@pytest.mark.parametrize(
    ("entry_date", "kind", "failed"),
    [
        # As the command writes it: all six hold.
        ("2026-01-01", "year_end", ()),
        # A day late. The lines are counted from their day, so the balance
        # sheet of January is as it should be.
        ("2026-01-02", "year_end", ("closing entry", "year-end problems")),
        # The right day, in a general entry: its lines are then January's
        # own, and not the year's that is closed.
        (
            "2026-01-01",
            "general",
            ("closing entry", "year-end problems", "next January"),
        ),
    ],
)
@pytest.mark.django_db
def test_the_closing_entry_is_held_to_its_date_and_its_kind(
    world: World, entry_date: str, kind: str, failed: tuple[str, ...]
) -> None:
    """A year closed by rows written by raw SQL, with the lines the oracle
    gives: the second check holds when the entry is dated the first day of
    the next year and is of the kind `year_end`, and fails for another date
    and for another kind, whatever its lines."""
    year = one_year(world)
    association_id = year.association_id
    open_year(world.admin, association_id, "2026-01")
    close_months(world.admin, association_id, "2025-01", 12)
    books = books_of(association_id)
    entry_id = insert_entry(books, entry_date, len(ONE_YEAR_CLOSING_LINES), kind=kind)
    for number, (_, role, cents) in enumerate(ONE_YEAR_CLOSING_LINES, start=1):
        insert_line(books, entry_id, number, role, cents)
    insert_year(books, "2025-01-01", closing_entry_id=entry_id)
    check_constraints_now()
    assert _held(world, association_id) == _all_but(*failed)
