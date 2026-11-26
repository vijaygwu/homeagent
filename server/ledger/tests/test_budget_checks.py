"""`budget_problems` (L8-8): it reports nothing for the budgets the command
adopts, and it is able to fail, on rows the database accepts.

A budget is not part of the books, so the close of a month does not run
this check: `test_the_close_runs_the_five_checks` in test_close.py holds
the close to its five.
"""

from uuid import UUID, uuid4

import pytest

from actions.tests.world import World
from conftest import executed
from ledger.checks import budget_problems
from ledger.commands import close_period
from ledger.models import Budget
from ledger.tests.books import Books, books_of, new_books, set_up_payload
from ledger.tests.budgeting import (
    adopt,
    insert_budget,
    insert_budget_line,
    months_from,
    raw_budget,
)


@pytest.mark.django_db
def test_budget_problems_reports_nothing_for_sound_budgets(
    world: World, books: Books
) -> None:
    """The check reports nothing after the fixture, for an association with
    no budget and for one with no ledger, for budgets of two years adopted
    through the command, for a sound budget written by raw SQL, and for an
    association whose year starts in July."""
    # After the fixture: the first association has its one budget, and the
    # second has none.
    assert Budget.objects.filter(association_id=books.association_id).count() == 1
    for association_id in world.company.association_ids:
        assert budget_problems(association_id) == []
    assert budget_problems(uuid4()) == []

    mine = new_books(world.admin)
    assert budget_problems(mine.association_id) == []
    adopt(world.admin, mine, "2025-01")
    adopt(world.admin, mine, "2026-01")
    raw_budget(mine, "2027-01")
    assert budget_problems(mine.association_id) == []

    july_id = UUID(
        executed(
            "create_association",
            {
                "name": "July Checks Association",
                "kind": "hoa",
                "state": "TX",
                "fiscal_year_start_month": 7,
            },
            world.admin,
        )["association_id"]
    )
    executed("set_up_ledger", set_up_payload(july_id), world.admin)
    july = books_of(july_id)
    adopt(world.admin, july, "2025-07")
    assert budget_problems(july_id) == []
    # The other association's budgets are still sound: nothing leaks from
    # one association's check into another's.
    assert budget_problems(mine.association_id) == []


DAMAGE = (
    "eleven lines",
    "a line on an asset account",
    "the wrong first month",
    "no line at all",
)


@pytest.mark.parametrize("damage", DAMAGE)
@pytest.mark.django_db
def test_budget_problems_reports_each_kind_of_damage(world: World, damage: str) -> None:
    """Each of four kinds of damage, made by rows the database accepts, is
    reported, in words that name the budget and what is wrong: an account
    with eleven lines, a line on an asset account, a budget whose first
    month is February in an association whose year starts in January, and a
    budget with no line at all."""
    mine = new_books(world.admin)
    association_id = mine.association_id
    # A sound budget beside the damaged one, which must not be reported.
    adopt(world.admin, mine, "2025-01")
    assert budget_problems(association_id) == []

    if damage == "eleven lines":
        raw_budget(mine, "2026-01", months=11, role="expense_pool")
        expected = [
            (
                "budget for the year from 2026-01: account 6110 has 11 of the 12 "
                "lines a budget holds for an account"
            )
        ]
    elif damage == "a line on an asset account":
        budget = raw_budget(mine, "2026-01")
        insert_budget_line(
            mine, budget, "2026-01-01", "operating_cash", "2026-03-01", 500
        )
        # The asset account has one line, not twelve, and it is an account
        # a budget may not name: both are said, each once.
        expected = [
            (
                "budget for the year from 2026-01: account 1000 has 1 of the 12 "
                "lines a budget holds for an account"
            ),
            (
                "budget for the year from 2026-01: account 1000 is of the type "
                "asset, and a budget names only revenue and expense accounts"
            ),
        ]
    elif damage == "the wrong first month":
        raw_budget(mine, "2025-02")
        assert months_from("2025-02")[0].month == 2
        expected = [
            (
                "budget for the year from 2025-02: its first month is month 2 and "
                "the association's fiscal year starts in month 1"
            )
        ]
    else:
        raw_budget(mine, "2026-01", months=0)
        expected = ["budget for the year from 2026-01: it has no line at all"]
    assert budget_problems(association_id) == expected
    if damage == "no line at all":
        # The lines added below end this damage: the budget then has some.
        expected = []

    # A second kind of damage in the same budget is reported beside the
    # first: a full year of lines on a liability account is one line of
    # text for the budget and the account, not twelve, and says nothing of
    # the number of lines, which is right.
    damaged = Budget.objects.filter(association_id=association_id).latest("first_month")
    first_month = damaged.first_month.isoformat()
    for month in months_from(first_month[:7]):
        insert_budget_line(
            mine, damaged.id, first_month, "operating_payable", month.isoformat()
        )
    reported = budget_problems(association_id)
    on_the_liability = [line for line in reported if "account 2000" in line]
    assert on_the_liability == [
        (
            f"budget for the year from {first_month[:7]}: account 2000 is of the "
            "type liability, and a budget names only revenue and expense accounts"
        )
    ]
    assert [line for line in reported if "account 2000" not in line] == expected

    # The close of a month does not run this check: a damaged budget does
    # not stop a month from closing.
    assert "budget_problems" not in [check.__name__ for check in close_period.CHECKS]
    executed(
        "close_period",
        {"association_id": str(association_id), "period": "2025-01"},
        world.admin,
    )
    # Another association's check says nothing of it.
    assert insert_budget(new_books(world.admin), "2026-01-01")
    assert len(budget_problems(association_id)) == len(expected) + 1
