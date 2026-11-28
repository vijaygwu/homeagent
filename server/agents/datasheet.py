"""The data sheet: the figures of the books and the unit records that the
lender questionnaire agent is given for one home and one closed month.

`data_sheet(association_id, unit_id, period)` is the one function. It
reads; it changes nothing. The agent cannot ask for anything else: a
question about something that is not on the sheet, or in the documents, is
honestly "not found". No person's name is on it.

`D` is the month's last day. A count is written in digits, an amount in
dollars with a point and two decimals and no separator, a date as
YYYY-MM-DD. A figure is the product's own, on a month that is closed: the
caller picks the month, and the books of a closed month cannot move. The
unit records can, which is why the figures that come from them are marked
"to be confirmed", and why a finished answer sheet keeps the values it was
finalized with.

The money figures come from the four statements of `ledger/statements.py`,
so the sheet and a statement of the same month never disagree.
"""

import datetime
from dataclasses import dataclass
from uuid import UUID

from django.db.models import Sum

from ledger.models import Account, OwnerCharge, Period
from ledger.statements import balance_sheet, income_statement, receivables_aging
from tenancy.models import Association, Ownership, Residency, Unit

# The 22 figures, in the order they are given in: the name the agent cites
# a figure by, the text a person reads, word for word, and whether the
# figure is to be confirmed, because the records behind it can lag behind
# life or only show that nothing is recorded.
FIGURES: tuple[tuple[str, str, bool], ...] = (
    ("as_of_date", "Figures as of", False),
    ("association_kind", "Kind of association", False),
    ("units_total", "Homes in the association", False),
    ("units_owner_occupied", "Homes where an owner lives", True),
    ("units_rented", "Homes lived in by someone who is not an owner", True),
    ("units_vacant", "Homes with no one recorded as living there", True),
    ("largest_owner_units", "Most homes owned by one person", True),
    ("operating_cash", "Cash in the operating account", False),
    ("reserve_cash", "Cash in the reserve account", False),
    ("reserve_fund_balance", "Reserve fund balance", False),
    ("owners_owed", "Assessments owed by owners", False),
    ("units_owing", "Homes that owe assessments", False),
    ("units_over_60_days", "Homes more than 60 days behind", False),
    ("owed_over_60_days", "Assessments more than 60 days overdue", False),
    ("budget_annual_assessments", "Assessments in this year's budget", False),
    ("budget_annual_reserve", "Reserve assessments in this year's budget", False),
    (
        "budget_reserve_share_percent",
        "Share of budgeted assessments that goes to reserves, in percent",
        False,
    ),
    ("unit_owed", "Owed by this home", False),
    ("unit_paid_ahead", "Paid ahead by this home", False),
    ("unit_latest_charge", "This home's latest assessment", False),
    ("unit_latest_charge_period", "Period of this home's latest assessment", False),
    (
        "special_charges_12_months",
        "Special assessments charged in the twelve months to that day",
        True,
    ),
)
FIGURE_NAMES = tuple(name for name, _, _ in FIGURES)
FIGURE_TEXTS = {name: text for name, text, _ in FIGURES}
TO_BE_CONFIRMED = frozenset(name for name, _, confirm in FIGURES if confirm)

# The kind of charge that is an assessment. Any other kind is a special
# charge; the database allows no other kind in this version.
ASSESSMENT = "assessment"
# The roles of the accounts the sheet reads by.
OPERATING_CASH = "operating_cash"
RESERVE_CASH = "reserve_cash"
OPERATING_ASSESSMENTS = "operating_assessment_revenue"
RESERVE_ASSESSMENTS = "reserve_assessment_revenue"
RESERVE_FUND = "reserve"


@dataclass(frozen=True)
class Figure:
    """One figure of the data sheet."""

    name: str
    text: str
    value: str
    to_be_confirmed: bool

    def as_dict(self) -> dict[str, str | bool]:
        return {
            "name": self.name,
            "text": self.text,
            "value": self.value,
            "to_be_confirmed": self.to_be_confirmed,
        }


def dollars(cents: int) -> str:
    """An amount of cents as dollars with a point, two decimals and no
    separator: 109000000 is 1090000.00."""
    sign = "-" if cents < 0 else ""
    whole, rest = divmod(abs(cents), 100)
    return f"{sign}{whole}.{rest:02d}"


def hundredths(value: int) -> str:
    """A whole number of hundredths with a point and two decimals: 2500 is
    25.00."""
    return f"{value // 100}.{value % 100:02d}"


def _on_day(
    records: type[Ownership] | type[Residency],
    association_id: UUID,
    day: datetime.date,
) -> dict[UUID, set[UUID]]:
    """By unit of the association: the persons a record gives the unit on
    `day`. A record holds on a day when it starts on or before it and has no
    end or an end after it: a record that ends on the day is over on the
    day, as the owner portal reads it."""
    persons: dict[UUID, set[UUID]] = {}
    for unit_id, person_id, end_date in records.objects.filter(
        unit__association_id=association_id, start_date__lte=day
    ).values_list("unit_id", "person_id", "end_date"):
        if end_date is None or end_date > day:
            persons.setdefault(unit_id, set()).add(person_id)
    return persons


def _twelve_months_to(first_day: datetime.date) -> datetime.date:
    """The first day of the twelve months that end with the month that
    starts on `first_day`."""
    months = first_day.year * 12 + (first_day.month - 1) - 11
    return datetime.date(months // 12, months % 12 + 1, 1)


def data_sheet(association_id: UUID, unit_id: UUID, period: Period) -> list[Figure]:
    """The figures for one home of an association as of the last day of
    `period`, in the sheet's order. The three budget figures are left out
    when the fiscal year of the month has no budget, the share also when
    the budgeted assessments are zero, and the two charge figures when the
    home has no charge due by that day. The company must be set."""
    day = period.last_day
    values: dict[str, str] = {"as_of_date": day.isoformat()}

    # The unit records.
    values["association_kind"] = Association.objects.values_list("kind", flat=True).get(
        pk=association_id
    )
    unit_ids = list(
        Unit.objects.filter(association_id=association_id).values_list("id", flat=True)
    )
    owners = _on_day(Ownership, association_id, day)
    residents = _on_day(Residency, association_id, day)
    occupied = rented = vacant = 0
    for unit in unit_ids:
        living = residents.get(unit, set())
        if not living:
            vacant += 1
        elif living & owners.get(unit, set()):
            occupied += 1
        else:
            rented += 1
    held: dict[UUID, int] = {}
    for persons in owners.values():
        for person in persons:
            held[person] = held.get(person, 0) + 1
    values["units_total"] = str(len(unit_ids))
    values["units_owner_occupied"] = str(occupied)
    values["units_rented"] = str(rented)
    values["units_vacant"] = str(vacant)
    values["largest_owner_units"] = str(max(held.values(), default=0))

    # The books: the balance sheet, the owners' balances by age and the
    # income statement against the budget, of that month.
    codes = dict(
        Account.objects.filter(
            association_id=association_id,
            role__in=(
                OPERATING_CASH,
                RESERVE_CASH,
                OPERATING_ASSESSMENTS,
                RESERVE_ASSESSMENTS,
            ),
        ).values_list("role", "code")
    )
    position = balance_sheet(association_id, period.first_day)
    if position is not None:
        assets = {
            asset["code"]: asset["amount_cents"]
            for fund in position["funds"]
            for asset in fund["assets"]
        }
        for role in (OPERATING_CASH, RESERVE_CASH):
            if codes.get(role) in assets:
                values[role] = dollars(assets[codes[role]])
        for fund in position["funds"]:
            if fund["code"] == RESERVE_FUND:
                values["reserve_fund_balance"] = dollars(
                    fund["fund_balance"]["end_cents"]
                )
    aging = receivables_aging(association_id, period.first_day)
    if aging is not None:
        totals = aging["totals"]
        values["owners_owed"] = dollars(totals["owed_cents"])
        values["units_owing"] = str(aging["units_owing"])
        values["units_over_60_days"] = str(
            sum(
                1
                for item in aging["items"]
                if item["days_61_90_cents"] > 0 or item["days_over_90_cents"] > 0
            )
        )
        values["owed_over_60_days"] = dollars(
            totals["days_61_90_cents"] + totals["days_over_90_cents"]
        )
        mine = next(
            (item for item in aging["items"] if item["unit"]["id"] == unit_id), None
        )
        values["unit_owed"] = dollars(0 if mine is None else mine["owed_cents"])
        values["unit_paid_ahead"] = dollars(
            0 if mine is None else mine["prepaid_cents"]
        )
    income = income_statement(association_id, period.first_day)
    if income is not None and income["budget"] is not None:
        annual = {
            account["code"]: account["annual_budget_cents"]
            for fund in income["funds"]
            for account in fund["revenue_accounts"]
        }
        reserve = annual.get(codes.get(RESERVE_ASSESSMENTS, ""), 0)
        assessments = annual.get(codes.get(OPERATING_ASSESSMENTS, ""), 0) + reserve
        values["budget_annual_assessments"] = dollars(assessments)
        values["budget_annual_reserve"] = dollars(reserve)
        if assessments:
            values["budget_reserve_share_percent"] = hundredths(
                reserve * 10_000 // assessments
            )

    # The home's charge with the latest due date on or before the day, the
    # last created of several due that day.
    latest = (
        OwnerCharge.objects.filter(unit_id=unit_id, due_date__lte=day)
        .order_by("-due_date", "-created_at", "-id")
        .values_list("amount_cents", "period_label")
        .first()
    )
    if latest is not None:
        values["unit_latest_charge"] = dollars(latest[0])
        values["unit_latest_charge_period"] = latest[1]
    # Charges of a kind other than an assessment, due in the twelve months
    # that end on the day. Always zero in this version; it is on the sheet
    # so that the question has an honest, marked answer.
    special = (
        OwnerCharge.objects.filter(
            association_id=association_id,
            due_date__gte=_twelve_months_to(period.first_day),
            due_date__lte=day,
        )
        .exclude(kind=ASSESSMENT)
        .aggregate(total=Sum("amount_cents"))["total"]
    )
    values["special_charges_12_months"] = dollars(special or 0)

    return [
        Figure(name=name, text=text, value=values[name], to_be_confirmed=confirm)
        for name, text, confirm in FIGURES
        if name in values
    ]


def sheet_values(figures: list[Figure]) -> dict[str, Figure]:
    """A data sheet by the names of its figures."""
    return {figure.name: figure for figure in figures}
