"""What a reserve plan stands on: the reserve fund on the last day of a
closed month, what the homes were last billed, and the sections of the
documents its inputs name (docs/specs/f1-reserve-fund-planner.md).

Nothing here changes a row or reads a clock. The figures of the fund are
those of `ledger/statements.py`, called as they are. `worked_out` is the
one way from what a person typed to a plan: the reading that works one out
and the command that saves one both call it, so they refuse alike and give
the same plan.
"""

import datetime
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any, cast
from uuid import UUID

from django.db import connection
from django.db.models import Sum

from agents import papers
from documents.models import Document
from ledger import chart
from ledger.api import MAX_SAFE_CENTS, largest_magnitude
from ledger.models import BudgetLine, Fund, Period
from ledger.statements import balance_sheet, income_statement
from reserves import projection
from reserves.projection import Bill, Inputs, Plan, Refused, Start, YearRow

_RESERVE = "reserve"
_CODE = {account.role: account.code for account in chart.ACCOUNTS}


class StartError(Exception):
    """The books do not hold together: a start that does not add up is
    never sent."""


def first_day_of(month: str) -> datetime.date:
    """The first day of a month written YYYY-MM."""
    return datetime.date(int(month[:4]), int(month[5:7]), 1)


def month_of(day: datetime.date) -> str:
    return day.isoformat()[:7]


# --- The month --------------------------------------------------------------------


def has_ledger(association_id: UUID) -> bool:
    return Fund.objects.filter(association_id=association_id).exists()


def closed_periods(association_id: UUID) -> list[Period]:
    """The closed months, the newest first."""
    return list(
        Period.objects.filter(association_id=association_id, status="closed").order_by(
            "-first_day"
        )
    )


def closed_period(association_id: UUID, month: str) -> Period:
    """The month a plan starts from. Raises `Refused` for one the books do
    not hold and for one that is open."""
    period = Period.objects.filter(
        association_id=association_id, first_day=first_day_of(month)
    ).first()
    if period is None:
        raise Refused("no_period")
    if period.status != "closed":
        raise Refused("period_open")
    return period


# --- The reserve fund ---------------------------------------------------------------


def _reserve_fund(statement: dict[str, Any] | None) -> dict[str, Any]:
    if statement is None:
        raise StartError("the ledger holds no such month")
    for fund in statement["funds"]:
        if fund["code"] == _RESERVE:
            return cast(dict[str, Any], fund)
    raise StartError("the ledger holds no reserve fund")


def _amount(accounts: Iterable[dict[str, Any]], role: str, figure: str) -> int:
    """A figure of the account with that role; 0 where the statement has no
    such account."""
    return sum(
        account[figure] for account in accounts if account["code"] == _CODE[role]
    )


@dataclass(frozen=True)
class YearSoFar:
    """What the books hold of a fiscal year, through one month."""

    first_month: str
    last_month: str
    billed_cents: int
    interest_cents: int
    spent_cents: int


def _year_so_far(association_id: UUID, first_day: datetime.date) -> YearSoFar:
    statement = income_statement(association_id, first_day)
    fund = _reserve_fund(statement)
    assert statement is not None
    revenue = fund["revenue_accounts"]
    return YearSoFar(
        first_month=statement["fiscal_year"]["first_month"],
        last_month=statement["fiscal_year"]["last_month"],
        billed_cents=_amount(revenue, "reserve_assessment_revenue", "ytd_actual_cents"),
        interest_cents=_amount(revenue, "reserve_interest_income", "ytd_actual_cents"),
        spent_cents=fund["expenses"]["ytd_actual_cents"],
    )


def _fund_balance(association_id: UUID, first_day: datetime.date) -> int:
    fund = _reserve_fund(balance_sheet(association_id, first_day))
    return int(fund["fund_balance"]["end_cents"])


# --- What the homes were last billed ----------------------------------------------------

# The label of the latest bill, how many homes the association has, and the
# homes billed alike for that label, in one statement. The latest bill is
# the one with the latest due day on or before the day asked. Of two labels
# that share the day it is the one that covers fewer months, a month before
# a quarter before a year, and of two alike the later. A home counts as
# billed only where its own bill for that label is due by the day.
_BILLS_SQL = """
WITH latest AS (
  SELECT c.period_label
  FROM owner_charge c
  WHERE c.association_id = %(association)s AND c.kind = 'assessment'
    AND c.due_date <= %(day)s
  ORDER BY c.due_date DESC,
           CASE WHEN c.period_label ~ '-Q' THEN 3
                WHEN char_length(c.period_label) = 4 THEN 12
                ELSE 1 END,
           c.period_label COLLATE "C" DESC
  LIMIT 1
),
billed AS (
  SELECT c.amount_cents, c.reserve_cents, count(*) AS homes
  FROM owner_charge c
  JOIN latest ON latest.period_label = c.period_label
  WHERE c.association_id = %(association)s AND c.kind = 'assessment'
    AND c.due_date <= %(day)s
  GROUP BY c.amount_cents, c.reserve_cents
)
SELECT (SELECT count(*) FROM unit WHERE association_id = %(association)s),
       (SELECT period_label FROM latest),
       billed.homes, billed.amount_cents, billed.reserve_cents
FROM (SELECT 1) one
LEFT JOIN billed ON true
ORDER BY billed.amount_cents, billed.reserve_cents
"""


def bills_a_year(label: str) -> int:
    """How many bills of this label's form a year has: `2025-12`, `2025-Q4`
    or `2025`."""
    if "Q" in label:
        return 4
    return 12 if "-" in label else 1


@dataclass(frozen=True)
class LatestBill:
    homes: int
    label: str | None
    # Null where the books hold no bill and where not every home was billed.
    bills: list[Bill] | None


def latest_bill(association_id: UUID, day: datetime.date) -> LatestBill:
    with connection.cursor() as cursor:
        cursor.execute(_BILLS_SQL, {"association": association_id, "day": day})
        rows = cursor.fetchall()
    homes, label = rows[0][:2]
    if label is None:
        return LatestBill(homes, None, None)
    bills: list[Bill] = [
        {"homes": count, "assessment_cents": billed, "reserve_cents": reserve}
        for _, _, count, billed, reserve in rows
    ]
    # A home is billed once for a label, so the bills can be counted.
    every_home = sum(bill["homes"] for bill in bills) == homes
    return LatestBill(homes, label, bills if every_home else None)


# --- The start ----------------------------------------------------------------------


def start_of(association_id: UUID, period: Period) -> Start:
    """The reserve fund on the last day of this closed month, in three
    statements."""
    fund = _reserve_fund(balance_sheet(association_id, period.first_day))
    cash = _amount(fund["assets"], "reserve_cash", "amount_cents")
    owed_by_operating = _amount(fund["assets"], "due_from_operating", "amount_cents")
    owed_to_vendors = _amount(fund["liabilities"], "reserve_payable", "amount_cents")
    balance = fund["fund_balance"]["end_cents"]
    if cash + owed_by_operating - owed_to_vendors != balance:
        raise StartError("the parts of the reserve fund do not add up to its balance")
    so_far = _year_so_far(association_id, period.first_day)
    month = month_of(period.first_day)
    billed = latest_bill(association_id, period.last_day)
    return {
        "period": month,
        "as_of": period.last_day.isoformat(),
        "months_left": projection.month_number(so_far.last_month)
        - projection.month_number(month),
        "cash_cents": cash,
        "owed_by_operating_cents": owed_by_operating,
        "owed_to_vendors_cents": owed_to_vendors,
        "balance_cents": balance,
        "year_first_month": so_far.first_month,
        "year_billed_cents": so_far.billed_cents,
        "year_interest_cents": so_far.interest_cents,
        "year_spent_cents": so_far.spent_cents,
        "homes": billed.homes,
        "latest_bill": billed.label,
        "bills_a_year": None if billed.label is None else bills_a_year(billed.label),
        "bills": billed.bills,
    }


def budget_of(association_id: UUID, row: YearRow) -> dict[str, Any] | None:
    """What the budget of the fiscal year of a plan's first row has for
    reserves, or None where none was adopted. It is handed to the form and
    no plan stores it."""
    # The rest of a year ends with that year's last month, as a whole year
    # does.
    last = projection.month_number(row["last_month"])
    first_month = projection.month_label(last - projection.MONTHS_IN_YEAR + 1)
    cents = BudgetLine.objects.filter(
        association_id=association_id,
        first_month=first_day_of(first_month),
        account__role="reserve_assessment_revenue",
    ).aggregate(cents=Sum("amount_cents"))["cents"]
    if cents is None:
        return None
    return {"first_month": first_month, "contribution_cents": int(cents)}


# --- The sections the inputs name -------------------------------------------------------

Pair = tuple[UUID, str]


def named_sections(inputs: Inputs) -> list[tuple[str, Pair]]:
    """Each section the inputs name, with the part of the form that names
    it, in the form's order."""
    named = [
        (f"components.{place}", component)
        for place, component in enumerate(inputs["components"])
    ]
    pairs = [
        (about, (UUID(item["document_id"]), item["section_number"]))
        for about, item in named
        if item["document_id"] is not None and item["section_number"] is not None
    ]
    special = inputs["special_assessment"]
    if (
        special is not None
        and special["document_id"] is not None
        and special["section_number"] is not None
    ):
        pairs.append(
            (
                "special_assessment",
                (UUID(special["document_id"]), special["section_number"]),
            )
        )
    return pairs


def _documents(ids: Iterable[UUID]) -> dict[UUID, tuple[UUID, str]]:
    """The association and the kind of each of these documents that the
    company has."""
    return {
        document_id: (association_id, kind)
        for document_id, association_id, kind in Document.objects.filter(
            pk__in=set(ids)
        ).values_list("id", "association_id", "kind")
    }


def names_only_own_documents(inputs: Inputs) -> bool:
    """Whether each document the inputs name is one of the company's. The
    command asks the same of its references, before its handler runs."""
    ids = {document_id for _, (document_id, _) in named_sections(inputs)}
    return not ids or len(_documents(ids)) == len(ids)


def _check_sources(association_id: UUID, inputs: Inputs) -> None:
    named = named_sections(inputs)
    if not named:
        return
    found = papers.sections(pair for _, pair in named)
    documents = _documents(document_id for _, (document_id, _) in named)
    for about, pair in named:
        document = documents.get(pair[0])
        if pair not in found or document is None or document[0] != association_id:
            raise Refused("unknown_source", about)
    for about, pair in named:
        if found[pair].replaced:
            raise Refused("replaced_source", about)


def sources_of(inputs: Inputs) -> list[dict[str, Any]]:
    """The sections the inputs name as the documents hold them today, each
    once, in the order first named."""
    pairs = list(dict.fromkeys(pair for _, pair in named_sections(inputs)))
    if not pairs:
        return []
    found = papers.sections(pairs)
    documents = _documents(document_id for document_id, _ in pairs)
    return [
        {
            "document_id": pair[0],
            "section_number": pair[1],
            "kind": documents[pair[0]][1],
            "title": found[pair].title,
            "heading": found[pair].heading,
            "body": found[pair].body,
            "replaced": found[pair].replaced,
        }
        for pair in pairs
    ]


# --- The plan -----------------------------------------------------------------------


@dataclass(frozen=True)
class WorkedOut:
    period: Period
    plan: Plan


def worked_out(association_id: UUID, month: str, inputs: Inputs) -> WorkedOut:
    """The plan from this closed month and these inputs. Raises `Refused`
    for the first of the spec's refusals that applies, in its order."""
    if not has_ledger(association_id):
        raise Refused("not_set_up")
    period = closed_period(association_id, month)
    start = start_of(association_id, period)
    projection.check(inputs, start)
    _check_sources(association_id, inputs)
    plan = projection.work_out(inputs, start)
    if largest_magnitude(plan) > MAX_SAFE_CENTS:
        raise Refused("figure_too_large")
    return WorkedOut(period, plan)


# --- What happened since ----------------------------------------------------------------


def since(association_id: UUID, plan: Plan) -> dict[str, Any]:
    """The ledger's figures for each year of the plan whose last month is
    closed, beside the plan as it is, with two statements for each year.
    Where the plan's first year is the rest of one, what the start already
    held of that year is taken off, so that both cover the same months."""
    closed = {month_of(period.first_day) for period in closed_periods(association_id)}
    through = max(closed)
    start = plan["start"]
    years = []
    for place, row in enumerate(plan["as_it_is"]["years"]):
        if row["last_month"] not in closed:
            continue
        last_day = first_day_of(row["last_month"])
        so_far = _year_so_far(association_id, last_day)
        closing = _fund_balance(association_id, last_day)
        begun = place == 0 and start["months_left"] > 0
        years.append(
            {
                "year": row["year"],
                "came_in_cents": so_far.billed_cents
                - (start["year_billed_cents"] if begun else 0),
                "interest_cents": so_far.interest_cents
                - (start["year_interest_cents"] if begun else 0),
                "spent_cents": so_far.spent_cents
                - (start["year_spent_cents"] if begun else 0),
                "closing_cents": closing,
                "closing_less_plan_cents": closing - row["closing_cents"],
            }
        )
    return {
        "closed_through": through,
        "balance_cents": _fund_balance(association_id, first_day_of(through)),
        "years": years,
    }
