"""The budget of an association of the synthetic world, worked out from
figures world.json already holds. Nothing is generated and nothing is
drawn, so the generator, the world's two files and every pinned hash stay
as they are.

The rule is the table under "The world's budget" in
docs/specs/m1-8-budgets-statements.md. It is written a second time in
`world/oracle_statements.py`, which checks the statements: the adoption
uses this copy and the check that one, so a mistake in either shows.
Neither module imports the other.
"""

from typing import Any

Json = dict[str, Any]

# The nine trades paid from the operating fund and the three paid from the
# reserve fund, each with an expense account of its own.
OPERATING_TRADES = (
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
RESERVE_TRADES = ("roofing", "painting", "paving")
# Twelve months of a rate written in hundredths of a percent a year.
INTEREST_DIVISOR = 12 * 10_000
# The reserve fund plans to spend half of its income, over three trades.
RESERVE_TRADE_DIVISOR = 2 * len(RESERVE_TRADES)


def world_budget(world: Json, association_key: str, year: int) -> dict[str, int]:
    """The monthly cents of the association's budget for `year`, for each
    of sixteen account roles. Every month of the year gets the same amount.

    With `U` the association's number of units, `a` its monthly assessment
    of that year and `r` the reserve share of it: the assessments budgeted
    are what every unit is billed, the operating share and the reserve
    share apart; interest is a month of the bank's rate on the opening
    reserve cash; the bank's fee is the bank's fee; each of the nine
    operating trades gets a ninth of the share of the operating income the
    association plans to spend; and each of the three reserve trades a
    sixth of the reserve income. Every division rounds down.

    The assessment figures are monthly whatever the billing frequency, so
    an association billed quarterly budgets a twelfth of its revenue each
    month and shows a quarter's revenue in the month it bills.

    Raises KeyError when the association or a figure of that year is not
    in the world.
    """
    association = next(
        (entry for entry in world["associations"] if entry["key"] == association_key),
        None,
    )
    if association is None:
        raise KeyError(association_key)
    units = sum(1 for unit in world["units"] if unit["association"] == association_key)
    reserve = association[f"reserve_cents_{year}"]
    operating_income = units * (association[f"assessment_cents_{year}"] - reserve)
    reserve_income = units * reserve
    operating_trade = (
        operating_income * association["operating_spend_percent"] // 100
    ) // len(OPERATING_TRADES)
    reserve_trade = reserve_income // RESERVE_TRADE_DIVISOR
    return {
        "operating_assessment_revenue": operating_income,
        "reserve_assessment_revenue": reserve_income,
        "reserve_interest_income": (
            association["opening_reserve_cash_cents"]
            * association["reserve_interest_bps"]
            // INTEREST_DIVISOR
        ),
        "expense_bank_fees": association["operating_bank_fee_cents"],
        **{f"expense_{trade}": operating_trade for trade in OPERATING_TRADES},
        **{f"expense_{trade}": reserve_trade for trade in RESERVE_TRADES},
    }
