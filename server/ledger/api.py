"""Read endpoints for the ledger: an association's periods, its trial
balance by fund for one month, and its vendor bills with the approval and
the payment of each. Nothing here changes a row."""

import datetime
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal
from uuid import UUID

from django.db import connection
from ninja import Field, Query, Router, Schema, Status
from ninja.errors import ValidationError

from accounts.auth import StaffRequest, StaffSessionAuth
from audit.api import iso_utc
from ledger.models import Fund, Period
from ledger.types import Month
from tenancy.api import decode_cursor, encode_cursor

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


# --- Bills ---------------------------------------------------------------------

BillStatus = Literal["open", "approved", "paid"]


class BillListParams(Schema):
    # Absent means every bill.
    status: BillStatus | None = None
    cursor: str | None = None
    limit: int = Field(50, ge=1, le=200)


class BillVendorOut(Schema):
    id: UUID
    name: str


class BillActorOut(Schema):
    type: Literal["staff", "agent", "system"]
    # Null for the system actor.
    id: UUID | None
    # The staff member's email; null for an agent and for the system actor.
    email: str | None


class BillApprovalOut(Schema):
    approved_on: datetime.date
    by: BillActorOut


class BillPaymentOut(Schema):
    paid_date: datetime.date
    method: Literal["check", "ach"]
    # Set for a check, null for a bank transfer.
    check_number: int | None
    # Set for a bank transfer, null for a check.
    reference: str | None
    by: BillActorOut


class BillOut(Schema):
    id: UUID
    vendor: BillVendorOut
    invoice_number: str
    invoice_date: datetime.date
    description: str
    amount_cents: int
    # The fund of the bill's expense account, which is the fund that pays.
    fund: Literal["operating", "reserve"]
    status: BillStatus
    approval: BillApprovalOut | None
    payment: BillPaymentOut | None


class BillPage(Schema):
    items: list[BillOut]
    next_cursor: str | None


# A bill's state is not stored: it is paid if a payment exists, approved if
# an approval exists and no payment, and open with neither.
_BILL_STATUS_SQL = {
    "open": " AND a.id IS NULL AND p.id IS NULL",
    "approved": " AND a.id IS NOT NULL AND p.id IS NULL",
    "paid": " AND p.id IS NOT NULL",
}

# One statement gives each bill with its approval and its payment, so a row
# of the response is one moment of the database: a bill is never listed as
# open beside an approval that committed while the page was built.
_BILLS_SQL = """
SELECT b.id, b.invoice_number, b.invoice_date, b.description, b.amount_cents,
       v.id, v.name, f.code,
       a.id, a.approved_on, a.approved_by_type, a.approved_by_id, approver.email,
       p.id, p.paid_date, p.method, p.check_number, p.reference,
       p.paid_by_type, p.paid_by_id, payer.email
FROM vendor_bill b
JOIN vendor v ON v.id = b.vendor_id
JOIN ledger_account x ON x.id = b.expense_account_id
JOIN ledger_fund f ON f.id = x.fund_id
LEFT JOIN vendor_bill_approval a ON a.bill_id = b.id
LEFT JOIN vendor_payment p ON p.bill_id = b.id
LEFT JOIN staff_user approver
  ON a.approved_by_type = 'staff' AND approver.id = a.approved_by_id
LEFT JOIN staff_user payer
  ON p.paid_by_type = 'staff' AND payer.id = p.paid_by_id
WHERE b.association_id = %s{status}{after}
ORDER BY b.invoice_date DESC, b.id DESC
LIMIT %s
"""
_AFTER_CURSOR_SQL = " AND (b.invoice_date, b.id) < (%s, %s)"


def _bill_out(row: Sequence[Any]) -> dict[str, Any]:
    """One row of the statement above as an item of the response."""
    (
        bill_id,
        invoice_number,
        invoice_date,
        description,
        amount_cents,
        vendor_id,
        vendor_name,
        fund_code,
        approval_id,
        approved_on,
        approved_by_type,
        approved_by_id,
        approver_email,
        payment_id,
        paid_date,
        method,
        check_number,
        reference,
        paid_by_type,
        paid_by_id,
        payer_email,
    ) = row
    approval = None
    if approval_id is not None:
        approval = {
            "approved_on": approved_on,
            "by": {
                "type": approved_by_type,
                "id": approved_by_id,
                "email": approver_email,
            },
        }
    payment = None
    if payment_id is not None:
        payment = {
            "paid_date": paid_date,
            "method": method,
            "check_number": check_number,
            "reference": reference,
            "by": {"type": paid_by_type, "id": paid_by_id, "email": payer_email},
        }
    if payment is not None:
        status = "paid"
    elif approval is not None:
        status = "approved"
    else:
        status = "open"
    return {
        "id": bill_id,
        "vendor": {"id": vendor_id, "name": vendor_name},
        "invoice_number": invoice_number,
        "invoice_date": invoice_date,
        "description": description,
        "amount_cents": amount_cents,
        "fund": fund_code,
        "status": status,
        "approval": approval,
        "payment": payment,
    }


@router.get(
    "/associations/{association_id}/bills",
    auth=StaffSessionAuth(),
    response={200: BillPage, 404: DetailOut},
)
def list_bills(
    request: StaffRequest, association_id: UUID, params: Query[BillListParams]
) -> Status[dict[str, Any]]:
    """An association's vendor bills, newest invoice date first, each with
    its status, its approval and its payment, one page at a time."""
    # No fund: the association is not this company's, or has no ledger.
    if not Fund.objects.filter(association_id=association_id).exists():
        return Status(404, _NOT_FOUND)
    sql_params: list[Any] = [association_id]
    after = ""
    if params.cursor:
        try:
            invoice_date, bill_id = decode_cursor(params.cursor)
            sql_params += [datetime.date.fromisoformat(invoice_date), bill_id]
        except ValueError as exc:
            raise ValidationError(
                [{"type": "value_error", "loc": ["query", "cursor"], "msg": str(exc)}]
            ) from exc
        after = _AFTER_CURSOR_SQL
    status = "" if params.status is None else _BILL_STATUS_SQL[params.status]
    # One row more than asked for: its presence means another page exists.
    sql_params.append(params.limit + 1)
    with connection.cursor() as cursor:
        cursor.execute(_BILLS_SQL.format(status=status, after=after), sql_params)
        rows = cursor.fetchall()
    page = [_bill_out(row) for row in rows[: params.limit]]
    next_cursor = (
        encode_cursor(page[-1]["invoice_date"].isoformat(), page[-1]["id"])
        if len(rows) > params.limit
        else None
    )
    return Status(200, {"items": page, "next_cursor": next_cursor})
