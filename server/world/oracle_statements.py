"""What the four statements of an association should show for a month,
computed from world.json and events.jsonl alone.

This is the second oracle: the independent half of the proof that the
balance sheet, the income statement against the budget and the two aging
statements are right. It imports nothing from the ledger, the action layer,
the database, the replay or `world.budget`, and shares no code with the
statements: a mistake there and the same mistake here would cancel out.
Every figure below is written from "The four statements", "The world's
budget" and "The second oracle and `verify_statements`" in
docs/specs/m1-8-budgets-statements.md, not from the code that computes the
statements.

The budget rule is written out again here, from the table of the spec, and
not taken from `world.budget`: the adoption uses that copy and the check
this one, so a mistake in either shows.

Balances as of the month's last day come from the first oracle,
`world.oracle.expected`, which gives each account signed with a debit
positive. Everything else is worked out here from the events: what a month
and a year so far earned and spent, how old what each unit owes is, and how
old each vendor's unpaid invoices are.

The world's fiscal year starts in January, so the year so far runs from the
January of the period's year. Every year that ended before the month is
taken to be closed, from the calendar alone, as "The second oracle" in
docs/specs/m1-9-year-end.md has it: the world's first year has nothing
before it, and every later year follows a closed one. So each fund's result
of earlier years is zero for every month, and the two fund balance roles,
which come from the first oracle, hold what the closed years earned and
spent.
"""

import calendar
from dataclasses import dataclass
from datetime import date

from world.oracle import Json, expected

# The nine trades paid from the operating fund and the three paid from the
# reserve fund.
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
FUNDS = ("operating", "reserve")

# The sixteen revenue and expense roles, each with its fund.
INCOME_ROLES: dict[str, str] = {
    "operating_assessment_revenue": "operating",
    **{f"expense_{trade}": "operating" for trade in OPERATING_TRADES},
    "expense_bank_fees": "operating",
    "reserve_assessment_revenue": "reserve",
    "reserve_interest_income": "reserve",
    **{f"expense_{trade}": "reserve" for trade in RESERVE_TRADES},
}
REVENUE_ROLES = frozenset(
    {
        "operating_assessment_revenue",
        "reserve_assessment_revenue",
        "reserve_interest_income",
    }
)

# The ten asset, liability and equity roles, each with its fund and with the
# sign that turns the first oracle's balance, a debit positive, into the
# natural one: debits less credits for an asset, credits less debits for a
# liability and a fund balance.
POSITION_ROLES: dict[str, tuple[str, int]] = {
    "operating_cash": ("operating", 1),
    "assessments_receivable": ("operating", 1),
    "operating_payable": ("operating", -1),
    "prepaid_assessments": ("operating", -1),
    "due_to_reserve": ("operating", -1),
    "operating_fund_balance": ("operating", -1),
    "reserve_cash": ("reserve", 1),
    "due_from_operating": ("reserve", 1),
    "reserve_payable": ("reserve", -1),
    "reserve_fund_balance": ("reserve", -1),
}


# The five figures of one role of the income statement, natural, positive
# for revenue earned and for an expense incurred: (month actual, month
# budget, year to date actual, year to date budget, annual budget).
IncomeFigures = tuple[int, int, int, int, int]
# What one unit owes by age, and what it has paid ahead: (0 to 30 days, 31
# to 60 days, 61 to 90 days, over 90 days, prepaid).
UnitFigures = tuple[int, int, int, int, int]
# What one vendor is owed by age: (0 to 30 days, 31 to 60 days, 61 to 90
# days, over 90 days).
VendorFigures = tuple[int, int, int, int]


@dataclass(frozen=True)
class ExpectedStatements:
    """What the four statements of one association should show for a month:
    the leaves, and no total. Every value is a whole number of cents or a
    tuple of them. Whoever compares a statement's totals with these sums
    them."""

    # By role: the five figures of each of the sixteen revenue and expense
    # roles.
    income: dict[str, IncomeFigures]
    # By role: the natural balance as of the month's last day of each of
    # the ten asset, liability and equity roles.
    position: dict[str, int]
    # By fund code: revenue less expenses before the fiscal year that is
    # not yet in a fund balance account, which is zero for every month,
    # since every earlier year is closed; and revenue less expenses from
    # the year's first day to the month's last.
    prior_years_net: dict[str, int]
    net_income_ytd: dict[str, int]
    # By unit key, for each unit that owes or is in credit.
    receivables: dict[str, UnitFigures]
    # By fund code and then vendor key, for each vendor with an unpaid
    # invoice of that fund.
    payables: dict[str, dict[str, VendorFigures]]


def age_column(days: int) -> int:
    """Which of the four columns an age in days falls in: 0 to 30, 31 to
    60, 61 to 90, and over 90."""
    if days <= 30:
        return 0
    if days <= 60:
        return 1
    if days <= 90:
        return 2
    return 3


def month_span(period: str) -> tuple[date, date]:
    """The first and last day of a month written YYYY-MM."""
    year, month = int(period[:4]), int(period[5:])
    return date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1])


def budget(world: Json, association_key: str, year: int) -> dict[str, int]:
    """The monthly cents the world's budget gives each of the sixteen roles
    in `year`. With U the association's units, a its monthly assessment and
    r the reserve share of it: the operating share of every unit's
    assessment; every unit's reserve share; a month of interest on the
    opening reserve cash; the bank's fee; the share of the operating income
    the association plans to spend, spread evenly over the nine operating
    trades; and half of the reserve income, spread evenly over the three
    reserve trades. Every division rounds down."""
    association = next(
        entry for entry in world["associations"] if entry["key"] == association_key
    )
    units = sum(1 for unit in world["units"] if unit["association"] == association_key)
    assessment = association[f"assessment_cents_{year}"]
    reserve = association[f"reserve_cents_{year}"]
    operating_income = units * (assessment - reserve)
    reserve_income = units * reserve
    per_operating_trade = (
        operating_income * association["operating_spend_percent"] // 100
    ) // 9
    per_reserve_trade = reserve_income // 6
    return {
        "operating_assessment_revenue": operating_income,
        "reserve_assessment_revenue": reserve_income,
        "reserve_interest_income": (
            association["opening_reserve_cash_cents"]
            * association["reserve_interest_bps"]
            // 120000
        ),
        "expense_bank_fees": association["operating_bank_fee_cents"],
        **{f"expense_{trade}": per_operating_trade for trade in OPERATING_TRADES},
        **{f"expense_{trade}": per_reserve_trade for trade in RESERVE_TRADES},
    }


def _activity(events: list[Json], first: str, last: str) -> dict[str, int]:
    """What each of the sixteen roles earned or incurred over the events
    dated from `first` to `last`, both included, natural. Days are written
    YYYY-MM-DD, so they compare as text."""
    totals = dict.fromkeys(INCOME_ROLES, 0)
    for event in events:
        if not first <= event["date"] <= last:
            continue
        kind = event["type"]
        if kind == "assessment_due":
            reserve = event["reserve_cents"]
            totals["operating_assessment_revenue"] += event["amount_cents"] - reserve
            totals["reserve_assessment_revenue"] += reserve
        elif kind == "vendor_invoice_received":
            totals[f"expense_{event['trade']}"] += event["amount_cents"]
        elif kind == "bank_transaction":
            if event["kind"] == "fee":
                totals["expense_bank_fees"] += event["amount_cents"]
            elif event["kind"] == "interest":
                totals["reserve_interest_income"] += event["amount_cents"]
    return totals


def _net_by_fund(activity: dict[str, int]) -> dict[str, int]:
    """Revenue less expenses of each fund."""
    net = dict.fromkeys(FUNDS, 0)
    for role, cents in activity.items():
        net[INCOME_ROLES[role]] += cents if role in REVENUE_ROLES else -cents
    return net


def _receivables(events: list[Json], last_day: date) -> dict[str, UnitFigures]:
    """For each unit that owes or is in credit on `last_day`: its charges
    dated by that day are taken oldest first, and the total of its payments
    dated by that day is used against them in that order. What is left of a
    charge is open, at the age of its due date; money left over is prepaid."""
    last = last_day.isoformat()
    charges: dict[str, list[tuple[str, int, int]]] = {}
    paid: dict[str, int] = {}
    for event in events:
        if event["date"] > last:
            continue
        if event["type"] == "assessment_due":
            charges.setdefault(event["unit"], []).append(
                (event["due_date"], event["seq"], event["amount_cents"])
            )
        elif event["type"] == "payment_received":
            paid[event["unit"]] = paid.get(event["unit"], 0) + event["amount_cents"]
    units: dict[str, UnitFigures] = {}
    for unit in sorted({*charges, *paid}):
        money = paid.get(unit, 0)
        owed = [0, 0, 0, 0]
        for due_date, _, amount in sorted(charges.get(unit, [])):
            used = min(money, amount)
            money -= used
            days = (last_day - date.fromisoformat(due_date)).days
            owed[age_column(days)] += amount - used
        if any(owed) or money:
            units[unit] = (owed[0], owed[1], owed[2], owed[3], money)
    return units


def _payables(
    events: list[Json], last_day: date
) -> dict[str, dict[str, VendorFigures]]:
    """For each fund and vendor: the vendor's invoices of that fund dated
    by `last_day` that have no payment dated by that day, at the age of the
    invoice's date."""
    last = last_day.isoformat()
    paid = {
        (event["vendor"], event["invoice_number"])
        for event in events
        if event["type"] == "vendor_payment_issued" and event["date"] <= last
    }
    owed: dict[str, dict[str, list[int]]] = {fund: {} for fund in FUNDS}
    for event in events:
        if event["type"] != "vendor_invoice_received" or event["date"] > last:
            continue
        if (event["vendor"], event["invoice_number"]) in paid:
            continue
        days = (last_day - date.fromisoformat(event["date"])).days
        amounts = owed[event["fund"]].setdefault(event["vendor"], [0, 0, 0, 0])
        amounts[age_column(days)] += event["amount_cents"]
    return {
        fund: {
            vendor: (amounts[0], amounts[1], amounts[2], amounts[3])
            for vendor, amounts in vendors.items()
        }
        for fund, vendors in owed.items()
    }


def expected_statements(
    world: Json, events: list[Json], association_key: str, period: str
) -> ExpectedStatements:
    """What the four statements of the association should show for the
    month `period`, written YYYY-MM, once every one of its events dated by
    the month's last day has been recorded, its bank statements taken in,
    the fees and interest on them recorded, and the world's budget for the
    period's year adopted. Events of other associations are passed over.

    The events are a list, because they are read for more than one date.
    What is returned are leaves and no totals, in one frozen dataclass of
    six dictionaries: the five figures of each revenue and expense role,
    the balance of each asset, liability and equity role, each fund's two
    results, each unit's amounts by age with what it has paid ahead, and
    each vendor's amounts by age under its fund."""
    first_day, last_day = month_span(period)
    mine = [event for event in events if event["association"] == association_key]
    year_start = date(first_day.year, 1, 1)

    month = _activity(mine, first_day.isoformat(), last_day.isoformat())
    year_so_far = _activity(mine, year_start.isoformat(), last_day.isoformat())
    monthly = budget(world, association_key, first_day.year)
    income: dict[str, IncomeFigures] = {
        role: (
            month[role],
            monthly[role],
            year_so_far[role],
            # The months from January to the period's, each the same.
            monthly[role] * first_day.month,
            monthly[role] * 12,
        )
        for role in INCOME_ROLES
    }

    books = expected(world, mine, association_key, last_day).balances
    return ExpectedStatements(
        income=income,
        position={
            role: sign * books[role] for role, (_, sign) in POSITION_ROLES.items()
        },
        # Every year before this one is closed: its result is in the fund
        # balance roles above, which the first oracle gives, and not here.
        prior_years_net=dict.fromkeys(FUNDS, 0),
        net_income_ytd=_net_by_fund(year_so_far),
        receivables=_receivables(mine, last_day),
        payables=_payables(mine, last_day),
    )
