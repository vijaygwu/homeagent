"""Read endpoints for the ledger: an association's periods, and its trial
balance by fund for one month. Nothing here changes a row."""

import datetime
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal
from uuid import UUID

from django.db import connection
from ninja import Query, Router, Schema, Status

from accounts.auth import StaffRequest, StaffSessionAuth
from audit.api import iso_utc
from ledger.models import Period
from ledger.types import Month

router = Router()

# The largest integer a browser reads from JSON exactly: 2^53 - 1. A figure
# above it is not sent.
MAX_SAFE_CENTS = 9_007_199_254_740_991

_NOT_FOUND = {"detail": "not found"}


class DetailOut(Schema):
    detail: str


class PeriodOut(Schema):
    # The month, written YYYY-MM.
    label: str
    first_day: datetime.date
    last_day: datetime.date
    status: Literal["open", "closed"]
    # ISO 8601 in UTC with six microsecond digits; null while open.
    closed_at: str | None


class PeriodList(Schema):
    items: list[PeriodOut]


class TrialBalanceParams(Schema):
    period: Month


class AssociationRef(Schema):
    id: UUID
    name: str


class TrialBalanceAccountOut(Schema):
    code: str
    name: str
    type: Literal["asset", "liability", "equity", "revenue", "expense"]
    # A balance is in exactly one of its debit and credit fields.
    opening_debit_cents: int
    opening_credit_cents: int
    debit_cents: int
    credit_cents: int
    closing_debit_cents: int
    closing_credit_cents: int


class TrialBalanceFundOut(Schema):
    code: str
    name: str
    accounts: list[TrialBalanceAccountOut]
    debit_cents: int
    credit_cents: int
    closing_debit_cents: int
    closing_credit_cents: int


class TrialBalanceOut(Schema):
    association: AssociationRef
    period: PeriodOut
    funds: list[TrialBalanceFundOut]
    closing_debit_cents: int
    closing_credit_cents: int


class FigureTooLarge(Exception):
    """A figure of the response is above what a browser reads exactly."""


def _period_out(
    first_day: datetime.date,
    last_day: datetime.date,
    status: str,
    closed_at: datetime.datetime | None,
) -> dict[str, Any]:
    return {
        "label": first_day.isoformat()[:7],
        "first_day": first_day,
        "last_day": last_day,
        "status": status,
        "closed_at": None if closed_at is None else iso_utc(closed_at),
    }


@router.get(
    "/associations/{association_id}/periods",
    auth=StaffSessionAuth(),
    response={200: PeriodList, 404: DetailOut},
)
def list_periods(request: StaffRequest, association_id: UUID) -> Status[dict[str, Any]]:
    """The periods of an association's ledger, in date order."""
    periods = Period.objects.filter(association_id=association_id).order_by("first_day")
    items = [
        _period_out(period.first_day, period.last_day, period.status, period.closed_at)
        for period in periods
    ]
    # No period: the association is not this company's, or has no ledger.
    if not items:
        return Status(404, _NOT_FOUND)
    return Status(200, {"items": items})


@dataclass(frozen=True)
class TrialBalanceRow:
    """One account of the chart as the statement below returns it, with the
    association and the period repeated on every row."""

    association_id: UUID
    association_name: str
    first_day: datetime.date
    last_day: datetime.date
    status: str
    closed_at: datetime.datetime | None
    fund_code: str
    fund_name: str
    code: str
    name: str
    type: str
    # Signed: the sum of the account's lines dated before the period.
    opening_cents: int
    # The debits and the credits dated in the period, each zero or more.
    debit_cents: int
    credit_cents: int


# One statement gives the period's status and every account's figures, so
# the response is one moment of the database even at READ COMMITTED: a post
# or a close that commits while the response is built is wholly in it or
# wholly out of it. Every account of the chart is a row, with zeros if it
# has no line; no row means no such association, ledger or period.
_TRIAL_BALANCE_SQL = """
SELECT s.id, s.name, p.first_day, p.last_day, p.status, p.closed_at,
       f.code, f.name, a.code, a.name, a.type,
       COALESCE(SUM(l.amount_cents) FILTER (
         WHERE e.entry_date < p.first_day), 0)::bigint,
       COALESCE(SUM(l.amount_cents) FILTER (
         WHERE e.entry_date BETWEEN p.first_day AND p.last_day
           AND l.amount_cents > 0), 0)::bigint,
       COALESCE(-SUM(l.amount_cents) FILTER (
         WHERE e.entry_date BETWEEN p.first_day AND p.last_day
           AND l.amount_cents < 0), 0)::bigint
FROM ledger_period p
JOIN association s ON s.id = p.association_id
JOIN ledger_account a ON a.association_id = p.association_id
JOIN ledger_fund f ON f.id = a.fund_id
LEFT JOIN journal_line l
  ON l.association_id = a.association_id AND l.account_id = a.id
LEFT JOIN journal_entry e ON e.id = l.entry_id
WHERE p.association_id = %s AND p.first_day = %s
GROUP BY s.id, s.name, p.first_day, p.last_day, p.status, p.closed_at,
         f.code, f.name, a.code, a.name, a.type
ORDER BY f.code, a.code
"""


def trial_balance_rows(
    association_id: UUID, first_day: datetime.date
) -> list[TrialBalanceRow]:
    """Run the one statement of the trial balance: a row per account of the
    association's chart for the period that starts on `first_day`, funds in
    code order and accounts in code order."""
    with connection.cursor() as cursor:
        cursor.execute(_TRIAL_BALANCE_SQL, [association_id, first_day])
        return [TrialBalanceRow(*row) for row in cursor.fetchall()]


def _sides(signed_cents: int) -> tuple[int, int]:
    """A signed balance as (debit, credit): one of the two is zero."""
    return (signed_cents, 0) if signed_cents > 0 else (0, -signed_cents)


def build_trial_balance(rows: Sequence[TrialBalanceRow]) -> dict[str, Any]:
    """The response for the rows of one period, which must not be empty.

    The period's status and close time are taken from the rows themselves.
    Raises FigureTooLarge if any figure, a total included, is above
    MAX_SAFE_CENTS.
    """
    head = rows[0]
    funds: dict[str, dict[str, Any]] = {}
    for row in rows:
        fund = funds.setdefault(
            row.fund_code,
            {
                "code": row.fund_code,
                "name": row.fund_name,
                "accounts": [],
                "debit_cents": 0,
                "credit_cents": 0,
                "closing_debit_cents": 0,
                "closing_credit_cents": 0,
            },
        )
        opening_debit, opening_credit = _sides(row.opening_cents)
        closing_debit, closing_credit = _sides(
            row.opening_cents + row.debit_cents - row.credit_cents
        )
        fund["accounts"].append(
            {
                "code": row.code,
                "name": row.name,
                "type": row.type,
                "opening_debit_cents": opening_debit,
                "opening_credit_cents": opening_credit,
                "debit_cents": row.debit_cents,
                "credit_cents": row.credit_cents,
                "closing_debit_cents": closing_debit,
                "closing_credit_cents": closing_credit,
            }
        )
        fund["debit_cents"] += row.debit_cents
        fund["credit_cents"] += row.credit_cents
        fund["closing_debit_cents"] += closing_debit
        fund["closing_credit_cents"] += closing_credit
    body = {
        "association": {"id": head.association_id, "name": head.association_name},
        "period": _period_out(
            head.first_day, head.last_day, head.status, head.closed_at
        ),
        "funds": list(funds.values()),
        "closing_debit_cents": sum(
            fund["closing_debit_cents"] for fund in funds.values()
        ),
        "closing_credit_cents": sum(
            fund["closing_credit_cents"] for fund in funds.values()
        ),
    }
    if _largest_figure(body) > MAX_SAFE_CENTS:
        raise FigureTooLarge
    return body


def _largest_figure(value: Any) -> int:
    """The largest integer anywhere in a response body; zero if it has none."""
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    if isinstance(value, dict):
        return max((_largest_figure(item) for item in value.values()), default=0)
    if isinstance(value, list):
        return max((_largest_figure(item) for item in value), default=0)
    return 0


@router.get(
    "/associations/{association_id}/trial-balance",
    auth=StaffSessionAuth(),
    response={200: TrialBalanceOut, 404: DetailOut, 500: DetailOut},
)
def trial_balance(
    request: StaffRequest, association_id: UUID, params: Query[TrialBalanceParams]
) -> Status[dict[str, Any]]:
    """The trial balance by fund of one association for one month, computed
    from the journal lines for open and closed months alike."""
    year, month = (int(part) for part in params.period.split("-"))
    rows = trial_balance_rows(association_id, datetime.date(year, month, 1))
    # No row: the association is not this company's, it has no ledger, or
    # its ledger has no period for that month.
    if not rows:
        return Status(404, _NOT_FOUND)
    try:
        return Status(200, build_trial_balance(rows))
    except FigureTooLarge:
        return Status(500, {"detail": "figure too large"})
