"""Where the assessments go: what an owner reads of an association's money
as a whole (docs/specs/m3-4-where-the-assessments-go.md). The fiscal years
that have an adopted budget, one year's budget line by line beside the
year before's, what the books hold through that year's latest closed
month, and what was billed to the owner's own homes for that year.

Every figure here is one the product already holds: the sum of a budget's
stored lines for an account over its twelve months, the income statement's
own year-to-date figure, or a sum or a difference of those. Nothing is
divided and nothing is rounded.

Nothing here changes a row, asks who is signed in or decides who may read.
The endpoint asks first whether the person owns a home of the association
today, and hands in those homes, each with its owner's first day, and the
database's date. No clock of the server is read.

The reading sends a number of statements that does not grow with the
accounts, the budgets' lines, the homes or the charges: one for the years,
one for the latest closed month, one for every line of both budgets, one
for the income statement where a month is closed, and one for the charges
of every home.
"""

import datetime
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from django.db import connection

from ledger.models import Budget, Period
from ledger.statements import FISCAL_YEAR_MONTHS, income_statement

# The one kind of charge an owner is billed, as `owner_charge` names it.
ASSESSMENT = "assessment"
# The four figures of a line and of a total, in the order they are sent.
FIGURES = ("budget_cents", "previous_budget_cents", "change_cents", "so_far_cents")


class NoBudgetOfThatYear(Exception):
    """The fiscal year asked for has no adopted budget."""


@dataclass(frozen=True)
class Home:
    """A home of the association that the reader owns today."""

    unit_id: UUID
    label: str
    # The first day of the reader's unbroken ownership of it, as
    # `portal.ownership.units_owned_today` gives it.
    owned_since: datetime.date


def month_label(day: datetime.date) -> str:
    """A month written YYYY-MM, as the statements' readings write one."""
    return day.isoformat()[:7]


def months_after(first_day: datetime.date, months: int) -> datetime.date:
    """The first day of the month `months` after the month that starts on
    `first_day`; before it where `months` is below zero."""
    count = first_day.year * 12 + (first_day.month - 1) + months
    return datetime.date(count // 12, count % 12 + 1, 1)


def budget_years(association_id: UUID) -> dict[datetime.date, datetime.date]:
    """Every fiscal year of the association that has a budget, oldest
    first: the first day of its first month, with the day its budget was
    adopted. Empty for an association with no budget, which one with no
    ledger is. One statement."""
    return dict(
        Budget.objects.filter(association_id=association_id)
        .order_by("first_month")
        .values_list("first_month", "adopted_on")
    )


def year_in_view(
    years: Sequence[datetime.date], today: datetime.date
) -> datetime.date | None:
    """The year shown where none is asked for, of `years`, oldest first:
    the latest whose first month has begun by `today`, and the earliest
    where none has. None where there is no year."""
    if not years:
        return None
    begun = [first_month for first_month in years if first_month <= today]
    return begun[-1] if begun else years[0]


def latest_closed_month(
    association_id: UUID, first_month: datetime.date
) -> tuple[datetime.date, datetime.date] | None:
    """The first and the last day of the latest closed month of the
    association whose first day is in the fiscal year that starts on
    `first_month`; None while no month of that year is closed. It is one
    year's own question: `work.items.book_months` gives the latest closed
    month of all years. One statement."""
    return (
        Period.objects.filter(
            association_id=association_id,
            status="closed",
            first_day__gte=first_month,
            first_day__lt=months_after(first_month, FISCAL_YEAR_MONTHS),
        )
        .order_by("-first_day")
        .values_list("first_day", "last_day")
        .first()
    )


# One row for each revenue and expense account of the association, by fund
# and then by code, which is the income statement's own list and order: a
# fund with no such account is one row with no account, as it is there.
# Beside each account, the sum of its lines in the budget of one fiscal
# year, over the twelve months, and the same of a second year, each zero
# for an account that budget has no line for. `plan` reads the lines by
# their budget, as the income statement reads `annual_budget_cents`. A year
# given as null has no budget: a comparison with a null is not true, and
# its sum is empty.
_LINES_SQL = """
WITH plan AS (
  SELECT bl.account_id,
         SUM(bl.amount_cents) FILTER (
           WHERE b.first_month = %s::date) AS year_cents,
         SUM(bl.amount_cents) FILTER (
           WHERE b.first_month = %s::date) AS previous_cents
  FROM ledger_budget b
  JOIN ledger_budget_line bl ON bl.budget_id = b.id
  WHERE b.association_id = %s
    AND b.first_month IN (%s::date, %s::date)
  GROUP BY bl.account_id
)
SELECT f.code, f.name, a.code, a.name, a.type,
       COALESCE(y.year_cents, 0)::bigint,
       COALESCE(y.previous_cents, 0)::bigint
FROM ledger_fund f
LEFT JOIN ledger_account a
  ON a.fund_id = f.id AND a.type IN ('revenue', 'expense')
LEFT JOIN plan y ON y.account_id = a.id
WHERE f.association_id = %s
ORDER BY f.code, a.code
"""

# One row for each group of equal charges of each home: the assessments of
# the home due from one day to another, both included, on or after its
# owner's first day and on or before the day asked as of, by amount and
# reserve part, with how many they are and the earliest day one is due. The
# homes come as two arrays of one length, a home's id beside its owner's
# first day, so that one statement reads every home.
_CHARGES_SQL = """
SELECT c.unit_id, c.amount_cents, c.reserve_cents, count(*), min(c.due_date)
FROM unnest(%s::uuid[], %s::date[]) AS home (unit_id, owned_since)
JOIN owner_charge c ON c.unit_id = home.unit_id
WHERE c.kind = %s
  AND c.due_date BETWEEN %s::date AND %s::date
  AND c.due_date >= home.owned_since
  AND c.due_date <= %s::date
GROUP BY c.unit_id, c.amount_cents, c.reserve_cents
"""


def _so_far(
    association_id: UUID, through_first_day: datetime.date
) -> dict[tuple[str, str], int]:
    """Each revenue and expense account's year-to-date figure of the income
    statement of the month that starts on `through_first_day`, by the
    fund's code and the account's. The month is one of the fiscal year in
    view, and a budget's year starts in the association's own first month,
    so the statement's year is that year."""
    statement = income_statement(association_id, through_first_day)
    if statement is None:
        # The month was read as closed a statement ago, and a period is
        # never deleted.
        raise LookupError("the closed month has no income statement")
    return {
        (fund["code"], account["code"]): account["ytd_actual_cents"]
        for fund in statement["funds"]
        for account in (*fund["revenue_accounts"], *fund["expense_accounts"])
    }


def _total(
    lines: Sequence[dict[str, Any]], has_previous: bool, has_so_far: bool
) -> dict[str, int | None]:
    """The four figures of a list of lines, each the sum of the lines'
    own. A figure that is null on every line, since the year has no year
    before it or no closed month, is null here, also for a list of no
    line."""
    sent = {
        "budget_cents": True,
        "previous_budget_cents": has_previous,
        "change_cents": has_previous,
        "so_far_cents": has_so_far,
    }
    return {
        name: sum(line[name] for line in lines) if sent[name] else None
        for name in FIGURES
    }


def fund_lines(
    association_id: UUID,
    first_month: datetime.date,
    previous: datetime.date | None,
    through_first_day: datetime.date | None,
) -> list[dict[str, Any]]:
    """Each fund of the association with what comes in, its revenue
    accounts, and what it pays for, its expense accounts, and the total of
    each: for every account its budget of the fiscal year that starts on
    `first_month`, its budget of the year that starts on `previous` and
    the difference, both null where `previous` is None, and what the books
    hold for it through the month that starts on `through_first_day`, null
    where that is None. One statement, and the income statement's one where
    a month is given."""
    with connection.cursor() as cursor:
        cursor.execute(
            _LINES_SQL,
            [
                first_month,
                previous,
                association_id,
                first_month,
                previous,
                association_id,
            ],
        )
        rows = cursor.fetchall()
    so_far = (
        None
        if through_first_day is None
        else _so_far(association_id, through_first_day)
    )
    funds: dict[str, dict[str, Any]] = {}
    for fund_code, fund_name, code, name, account_type, cents, before in rows:
        fund = funds.setdefault(
            fund_code,
            {"code": fund_code, "name": fund_name, "comes_in": [], "pays_for": []},
        )
        if code is None:
            continue
        budget_cents, previous_cents = int(cents), int(before)
        line = {
            "code": code,
            "name": name,
            "budget_cents": budget_cents,
            "previous_budget_cents": None if previous is None else previous_cents,
            "change_cents": (
                None if previous is None else budget_cents - previous_cents
            ),
            "so_far_cents": None if so_far is None else so_far[fund_code, code],
        }
        fund["comes_in" if account_type == "revenue" else "pays_for"].append(line)
    for fund in funds.values():
        for lines in ("comes_in", "pays_for"):
            fund[f"{lines}_total"] = _total(
                fund[lines], previous is not None, so_far is not None
            )
    return list(funds.values())


def groups_in_order(rows: Sequence[tuple[Any, ...]]) -> list[tuple[Any, ...]]:
    """The rows of `_CHARGES_SQL`, in the order the groups are sent: by the
    earliest day a charge of the group is due, then by its amount, then by
    its reserve part. The statement puts its rows in no order, so the order
    is this function's alone, whatever order the rows come in."""
    return sorted(rows, key=lambda row: (row[4], row[1], row[2]))


def home_charges(
    homes: Sequence[Home],
    first_month: datetime.date,
    today: datetime.date,
) -> dict[UUID, list[dict[str, int]]]:
    """What was billed to each of `homes` for the fiscal year that starts
    on `first_month`: its assessments due from the year's first day to its
    last, on or after its owner's first day and on or before `today`, as
    groups of equal amount and reserve part, each with how many it holds,
    in the order of each group's earliest due date, then of its amount,
    then of its reserve part. A charge due before the owner's first day
    was billed to an earlier owner and is in no group. One statement,
    however many homes and charges there are."""
    charges: dict[UUID, list[dict[str, int]]] = {home.unit_id: [] for home in homes}
    if not homes:
        return charges
    last_day = months_after(first_month, FISCAL_YEAR_MONTHS) - datetime.timedelta(
        days=1
    )
    with connection.cursor() as cursor:
        cursor.execute(
            _CHARGES_SQL,
            [
                [home.unit_id for home in homes],
                [home.owned_since for home in homes],
                ASSESSMENT,
                first_month,
                last_day,
                today,
            ],
        )
        rows = cursor.fetchall()
    for unit_id, amount_cents, reserve_cents, count, _ in groups_in_order(rows):
        charges[unit_id].append(
            {
                "amount_cents": int(amount_cents),
                "reserve_cents": int(reserve_cents),
                "count": int(count),
            }
        )
    return charges


def assessments(
    association_id: UUID,
    association_name: str,
    homes: Sequence[Home],
    first_month: datetime.date | None,
    today: datetime.date,
) -> dict[str, Any]:
    """The whole reading for one association, for a reader who owns
    `homes` of it today, in the order they are to be listed: the years
    that have a budget, the year in view, and what was billed to each home
    for it. The year in view is the one that starts on `first_month`, and
    with None the latest that has begun by `today`.

    Raises NoBudgetOfThatYear when `first_month` is given and the
    association has no budget of that year."""
    years = budget_years(association_id)
    body: dict[str, Any] = {
        "association": {"id": association_id, "name": association_name},
        "years": [
            {
                "first_month": month_label(year),
                "last_month": month_label(months_after(year, FISCAL_YEAR_MONTHS - 1)),
            }
            for year in years
        ],
        "year": None,
        "homes": [],
    }
    if first_month is None:
        first_month = year_in_view(list(years), today)
        if first_month is None:
            return body
    elif first_month not in years:
        raise NoBudgetOfThatYear(month_label(first_month))
    before = months_after(first_month, -FISCAL_YEAR_MONTHS)
    previous = before if before in years else None
    through = latest_closed_month(association_id, first_month)
    body["year"] = {
        "first_month": month_label(first_month),
        "last_month": month_label(months_after(first_month, FISCAL_YEAR_MONTHS - 1)),
        "adopted_on": years[first_month],
        "previous": (
            None if previous is None else {"first_month": month_label(previous)}
        ),
        "through": (
            None
            if through is None
            else {
                "label": month_label(through[0]),
                "first_day": through[0],
                "last_day": through[1],
            }
        ),
        "funds": fund_lines(
            association_id,
            first_month,
            previous,
            None if through is None else through[0],
        ),
    }
    charges = home_charges(homes, first_month, today)
    body["homes"] = [
        {
            "unit": {"id": home.unit_id, "label": home.label},
            "owned_since": home.owned_since,
            "charges": charges[home.unit_id],
        }
        for home in homes
    ]
    return body
