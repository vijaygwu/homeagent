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
January of the period's year.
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


@dataclass(frozen=True)
class IncomeFigures:
    """The five figures of one account of the income statement, natural:
    positive for revenue earned and for an expense incurred."""

    month_actual_cents: int
    month_budget_cents: int
    ytd_actual_cents: int
    ytd_budget_cents: int
    annual_budget_cents: int


@dataclass(frozen=True)
class Position:
    """The balance sheet's figures as of the month's last day."""

    # The natural balance of each of the ten asset, liability and equity
    # roles.
    balances: dict[str, int]
    # By fund: revenue less expenses before the fiscal year, and from its
    # first day to the month's last.
    prior_years_net: dict[str, int]
    net_income_ytd: dict[str, int]


@dataclass(frozen=True)
class Aged:
    """Amounts by how many days old they are on the month's last day."""

    days_0_30_cents: int
    days_31_60_cents: int
    days_61_90_cents: int
    days_over_90_cents: int


@dataclass(frozen=True)
class UnitAged:
    """What one unit owes, by age, and what it has paid ahead."""

    owed: Aged
    prepaid_cents: int


@dataclass(frozen=True)
class ExpectedStatements:
    """What the four statements of one association should show for a month:
    the leaves, and no total. Whoever compares a statement's totals with
    these sums them."""

    # The five figures of each of the sixteen revenue and expense roles.
    income: dict[str, IncomeFigures]
    position: Position
    # By unit key, for each unit that owes or is in credit.
    receivables: dict[str, UnitAged]
    # By fund and then vendor key, for each vendor with an unpaid invoice
    # of that fund.
    payables: dict[str, dict[str, Aged]]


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


def _receivables(events: list[Json], last_day: date) -> dict[str, UnitAged]:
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
    units: dict[str, UnitAged] = {}
    for unit in sorted({*charges, *paid}):
        money = paid.get(unit, 0)
        owed = [0, 0, 0, 0]
        for due_date, _, amount in sorted(charges.get(unit, [])):
            used = min(money, amount)
            money -= used
            days = (last_day - date.fromisoformat(due_date)).days
            owed[age_column(days)] += amount - used
        if any(owed) or money:
            units[unit] = UnitAged(owed=Aged(*owed), prepaid_cents=money)
    return units


def _payables(events: list[Json], last_day: date) -> dict[str, dict[str, Aged]]:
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
        fund: {vendor: Aged(*amounts) for vendor, amounts in vendors.items()}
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
    What is returned are leaves and no totals: the five figures of each
    revenue and expense role, the balance of each asset, liability and
    equity role with each fund's two results, each unit's and each vendor's
    amounts by age."""
    first_day, last_day = month_span(period)
    mine = [event for event in events if event["association"] == association_key]
    year_start = date(first_day.year, 1, 1)

    month = _activity(mine, first_day.isoformat(), last_day.isoformat())
    year_so_far = _activity(mine, year_start.isoformat(), last_day.isoformat())
    # Everything before the fiscal year. No event is dated before the year
    # 2000, and days compare as text.
    before = _activity(mine, "0000-00-00", _day_before(year_start))
    monthly = budget(world, association_key, first_day.year)
    income = {
        role: IncomeFigures(
            month_actual_cents=month[role],
            month_budget_cents=monthly[role],
            ytd_actual_cents=year_so_far[role],
            # The months from January to the period's, each the same.
            ytd_budget_cents=monthly[role] * first_day.month,
            annual_budget_cents=monthly[role] * 12,
        )
        for role in INCOME_ROLES
    }

    books = expected(world, mine, association_key, last_day).balances
    position = Position(
        balances={
            role: sign * books[role] for role, (_, sign) in POSITION_ROLES.items()
        },
        prior_years_net=_net_by_fund(before),
        net_income_ytd=_net_by_fund(year_so_far),
    )
    return ExpectedStatements(
        income=income,
        position=position,
        receivables=_receivables(mine, last_day),
        payables=_payables(mine, last_day),
    )


def _day_before(day: date) -> str:
    return date.fromordinal(day.toordinal() - 1).isoformat()
