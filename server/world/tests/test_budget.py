"""The world's budget: the rule of "The world's budget" in
docs/specs/m1-8-budgets-statements.md on a hand-written association, and
the two copies of the rule against each other on the generated worlds."""

from typing import Any

import pytest

from world import oracle_statements
from world.budget import OPERATING_TRADES, RESERVE_TRADES, world_budget
from world.tests.conftest import Written

# Two hand-written associations. The first has seven units and figures that
# do not divide evenly, so that every division of the rule rounds down.
WORLD: dict[str, Any] = {
    "associations": [
        {
            "key": "assoc-001",
            "assessment_cents_2025": 10_003,
            "assessment_cents_2026": 10_503,
            "reserve_cents_2025": 2_501,
            "reserve_cents_2026": 2_626,
            "operating_spend_percent": 83,
            "opening_operating_cash_cents": 999_999,
            "opening_reserve_cash_cents": 1_234_567,
            "operating_bank_fee_cents": 1_999,
            "reserve_interest_bps": 123,
        },
        {
            "key": "assoc-002",
            "assessment_cents_2025": 40_000,
            "assessment_cents_2026": 40_000,
            "reserve_cents_2025": 0,
            "reserve_cents_2026": 0,
            "operating_spend_percent": 100,
            "opening_operating_cash_cents": 0,
            "opening_reserve_cash_cents": 0,
            "operating_bank_fee_cents": 0,
            "reserve_interest_bps": 500,
        },
    ],
    "units": [
        *(
            {"key": f"unit-001-{n:04d}", "association": "assoc-001"}
            for n in range(1, 8)
        ),
        *(
            {"key": f"unit-002-{n:04d}", "association": "assoc-002"}
            for n in range(1, 4)
        ),
    ],
}
NINE = (
    "landscaping",
    "pool",
    "janitorial",
    "pest_control",
    "plumbing",
    "electrical",
    "hvac",
    "general_handyman",
    "tree_service",
)
THREE = ("roofing", "painting", "paving")


def test_world_budget_on_a_hand_written_association() -> None:
    """The monthly cents of each of the sixteen roles, worked out by hand
    from the table of the spec for seven units, for both years, with every
    division rounded down; and for a second association, whose units and
    figures are its own."""
    assert (OPERATING_TRADES, RESERVE_TRADES) == (NINE, THREE)
    # 2025. Seven units at 10,003 a month, 2,501 of it for the reserve fund:
    # 7 x 7,502 = 52,514 of operating income and 7 x 2,501 = 17,507 of
    # reserve income. 83 percent of 52,514 is 43,586.62, which is 43,586,
    # and a ninth of that is 4,842.88, which is 4,842. A sixth of 17,507 is
    # 2,917.83, which is 2,917. A month of 1.23 percent a year on 1,234,567
    # is 1,265.43, which is 1,265.
    assert world_budget(WORLD, "assoc-001", 2025) == {
        "operating_assessment_revenue": 52_514,
        "reserve_assessment_revenue": 17_507,
        "reserve_interest_income": 1_265,
        "expense_bank_fees": 1_999,
        **{f"expense_{trade}": 4_842 for trade in NINE},
        **{f"expense_{trade}": 2_917 for trade in THREE},
    }
    # 2026. 10,503 a month, 2,626 of it for the reserve fund: 7 x 7,877 =
    # 55,139 and 7 x 2,626 = 18,382. 83 percent of 55,139 is 45,765, a
    # ninth of which is 5,085; a sixth of 18,382 is 3,063. The bank's terms
    # are those of the association, whatever the year.
    assert world_budget(WORLD, "assoc-001", 2026) == {
        "operating_assessment_revenue": 55_139,
        "reserve_assessment_revenue": 18_382,
        "reserve_interest_income": 1_265,
        "expense_bank_fees": 1_999,
        **{f"expense_{trade}": 5_085 for trade in NINE},
        **{f"expense_{trade}": 3_063 for trade in THREE},
    }
    # The second association: three units at 40,000 with no reserve share,
    # all of it planned to be spent, and no opening reserve cash to earn
    # interest on.
    second = world_budget(WORLD, "assoc-002", 2025)
    assert second == {
        "operating_assessment_revenue": 120_000,
        "reserve_assessment_revenue": 0,
        "reserve_interest_income": 0,
        "expense_bank_fees": 0,
        **{f"expense_{trade}": 13_333 for trade in NINE},
        **{f"expense_{trade}": 0 for trade in THREE},
    }
    assert len(second) == 16


def test_world_budget_needs_the_association_and_the_years_figures() -> None:
    """An association that is not in the world, and a year the world holds
    no assessment figures for, raise KeyError naming what is missing."""
    with pytest.raises(KeyError, match="assoc-003"):
        world_budget(WORLD, "assoc-003", 2025)
    for year in (2024, 2027):
        with pytest.raises(KeyError, match=f"reserve_cents_{year}"):
            world_budget(WORLD, "assoc-001", year)


@pytest.mark.parametrize("scale", ["small", "full"])
def test_the_two_copies_of_the_budget_rule_agree(
    scale: str, small_world: Written, full_world: Written
) -> None:
    """`world.budget.world_budget`, which the adoption uses, and the copy
    of the rule in the second oracle, which checks it, give the same
    sixteen amounts for every association of seed 1 and both years. They
    share no code: a difference here is a mistake in one of them."""
    world = (small_world if scale == "small" else full_world).world
    assert len(world["associations"]) == (3 if scale == "small" else 50)
    for association in world["associations"]:
        for year in (2025, 2026):
            adopted = world_budget(world, association["key"], year)
            checked = oracle_statements.budget(world, association["key"], year)
            assert adopted == checked, (association["key"], year)
            assert len(adopted) == 16
            assert all(type(cents) is int and cents >= 0 for cents in adopted.values())
            # What is planned to be spent is never more than what is
            # planned to come in, fund by fund.
            assert (
                9 * adopted["expense_plumbing"]
                <= adopted["operating_assessment_revenue"]
            )
            assert (
                3 * adopted["expense_roofing"] <= adopted["reserve_assessment_revenue"]
            )
