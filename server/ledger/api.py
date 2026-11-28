"""Read endpoints for the ledger: an association's periods, its trial
balance by fund for one month, its vendor bills with the approval and the
payment of each, its bank accounts, and the reconciliation of one bank
account for one month. Nothing here changes a row."""

import datetime
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal
from uuid import UUID

from django.db import connection
from ninja import Field, Query, Router, Schema, Status
from ninja.errors import ValidationError

from accounts.auth import StaffRequest, StaffSessionAuth
from accounts.models import StaffUser
from audit.api import iso_utc
from ledger.bank import Figures, Unaccounted, figures
from ledger.models import (
    BankAccount,
    BankLine,
    BankReconciliation,
    BankStatement,
    Fund,
    Period,
)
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


def period_out(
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
        period_out(period.first_day, period.last_day, period.status, period.closed_at)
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
        "period": period_out(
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


def bill_status(approved: bool, paid: bool) -> BillStatus:
    """The state of one bill, by the rule above, from whether it has an
    approval and whether it has a payment. The bills of an association and
    the bills of a vendor both give a row its state with this."""
    if paid:
        return "paid"
    if approved:
        return "approved"
    return "open"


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
    return {
        "id": bill_id,
        "vendor": {"id": vendor_id, "name": vendor_name},
        "invoice_number": invoice_number,
        "invoice_date": invoice_date,
        "description": description,
        "amount_cents": amount_cents,
        "fund": fund_code,
        "status": bill_status(approval is not None, payment is not None),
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


# --- The bank --------------------------------------------------------------------


class CodeAndNameOut(Schema):
    code: str
    name: str


class BankAccountOut(Schema):
    id: UUID
    name: str
    opened_on: datetime.date
    # The cash account the bank account stands behind, and that account's fund.
    account: CodeAndNameOut
    fund: CodeAndNameOut


class BankAccountList(Schema):
    items: list[BankAccountOut]


@router.get(
    "/associations/{association_id}/bank-accounts",
    auth=StaffSessionAuth(),
    response={200: BankAccountList, 404: DetailOut},
)
def list_bank_accounts(
    request: StaffRequest, association_id: UUID
) -> Status[dict[str, Any]]:
    """An association's bank accounts, in the order of their cash accounts'
    codes."""
    # No fund: the association is not this company's, or has no ledger.
    if not Fund.objects.filter(association_id=association_id).exists():
        return Status(404, _NOT_FOUND)
    accounts = (
        BankAccount.objects.filter(association_id=association_id)
        .select_related("cash_account__fund")
        .order_by("cash_account__code", "id")
    )
    items = [
        {
            "id": account.id,
            "name": account.name,
            "opened_on": account.opened_on,
            "account": {
                "code": account.cash_account.code,
                "name": account.cash_account.name,
            },
            "fund": {
                "code": account.cash_account.fund.code,
                "name": account.cash_account.fund.name,
            },
        }
        for account in accounts
    ]
    return Status(200, {"items": items})


class ReconciliationParams(Schema):
    period: Month


class BankAccountRef(Schema):
    id: UUID
    name: str


class BankLineOut(Schema):
    line_no: int
    posted_date: datetime.date
    kind: Literal["deposit", "check", "ach", "transfer", "fee", "interest"]
    direction: Literal["in", "out"]
    amount_cents: int
    reference: str
    description: str
    # Whether a journal line is matched to it.
    matched: bool


class BankStatementOut(Schema):
    opening_balance_cents: int
    closing_balance_cents: int
    lines: list[BankLineOut]


class UnaccountedItemOut(Schema):
    entry_date: datetime.date
    memo: str
    # Positive, whichever side the journal line is on.
    amount_cents: int


class UnaccountedOut(Schema):
    total_cents: int
    items: list[UnaccountedItemOut]


class ReconciliationStateOut(Schema):
    # ISO 8601 in UTC with six microsecond digits.
    reconciled_at: str
    by: BillActorOut
    # Whether the four figures stored with it are the four figures now.
    current: bool


class ReconciliationOut(Schema):
    bank_account: BankAccountRef
    association: AssociationRef
    period: PeriodOut
    # Null when the account has no statement for the month.
    statement: BankStatementOut | None
    ledger_balance_cents: int
    deposits_in_transit: UnaccountedOut
    outstanding_payments: UnaccountedOut
    # The statement's closing balance less what rule 9 gives, signed; null
    # when there is no statement.
    difference_cents: int | None
    # The latest reconciliation of the statement, or null.
    reconciliation: ReconciliationStateOut | None


@dataclass(frozen=True)
class StoredReconciliation:
    """The latest reconciliation of a statement, as the response needs it."""

    reconciled_at: datetime.datetime
    by_type: str
    by_id: UUID | None
    by_email: str | None
    # (statement closing, ledger balance, deposits in transit, outstanding
    # payments), as stored.
    figures: tuple[int, int, int, int]


@dataclass(frozen=True)
class ReconciliationView:
    """Everything the reconciliation response is built from."""

    bank_account_id: UUID
    bank_account_name: str
    association_id: UUID
    association_name: str
    first_day: datetime.date
    last_day: datetime.date
    status: str
    closed_at: datetime.datetime | None
    # (opening balance, closing balance) of the month's statement, or None.
    statement: tuple[int, int] | None
    # The statement's lines, each as a BankLineOut.
    lines: Sequence[dict[str, Any]]
    books: Figures
    reconciliation: StoredReconciliation | None


def _unaccounted_out(items: Sequence[Unaccounted]) -> dict[str, Any]:
    return {
        "total_cents": sum(item.amount_cents for item in items),
        "items": [
            {
                "entry_date": item.entry_date,
                "memo": item.memo,
                "amount_cents": item.amount_cents,
            }
            for item in items
        ],
    }


def reconciliation_body(view: ReconciliationView) -> dict[str, Any]:
    """The response for one bank account and one month, with no check of
    its size. A board packet holds it as well, and checks the size of its
    whole content itself."""
    books = view.books
    statement = None
    difference = None
    reconciliation = None
    if view.statement is not None:
        opening, closing = view.statement
        statement = {
            "opening_balance_cents": opening,
            "closing_balance_cents": closing,
            "lines": list(view.lines),
        }
        difference = closing - books.bank_balance_cents
        stored = view.reconciliation
        if stored is not None:
            reconciliation = {
                "reconciled_at": iso_utc(stored.reconciled_at),
                "by": {
                    "type": stored.by_type,
                    "id": stored.by_id,
                    "email": stored.by_email,
                },
                # A late entry can leave the difference at zero and still
                # make this false: it raises the books' balance and what is
                # in transit by the same amount.
                "current": stored.figures
                == (
                    closing,
                    books.ledger_balance_cents,
                    books.deposits_in_transit_cents,
                    books.outstanding_payments_cents,
                ),
            }
    body = {
        "bank_account": {"id": view.bank_account_id, "name": view.bank_account_name},
        "association": {"id": view.association_id, "name": view.association_name},
        "period": period_out(
            view.first_day, view.last_day, view.status, view.closed_at
        ),
        "statement": statement,
        "ledger_balance_cents": books.ledger_balance_cents,
        "deposits_in_transit": _unaccounted_out(books.in_transit),
        "outstanding_payments": _unaccounted_out(books.outstanding),
        "difference_cents": difference,
        "reconciliation": reconciliation,
    }
    return body


def build_reconciliation(view: ReconciliationView) -> dict[str, Any]:
    """The response for one bank account and one month.

    Raises FigureTooLarge if the absolute value of any amount, a total or
    the signed difference included, is above MAX_SAFE_CENTS.
    """
    body = reconciliation_body(view)
    if largest_magnitude(body) > MAX_SAFE_CENTS:
        raise FigureTooLarge
    return body


def largest_magnitude(value: Any) -> int:
    """The largest absolute value of an integer anywhere in a response body;
    zero if it has none. The difference is signed, so the sign is dropped."""
    if isinstance(value, int) and not isinstance(value, bool):
        return abs(value)
    if isinstance(value, dict):
        return max((largest_magnitude(item) for item in value.values()), default=0)
    if isinstance(value, list):
        return max((largest_magnitude(item) for item in value), default=0)
    return 0


def reconciliation_view(account: BankAccount, period: Period) -> ReconciliationView:
    """Everything the reconciliation of one bank account for one month is
    built from: the month's statement and its lines, the books' side as
    `figures` works it out, and the latest reconciliation of the
    statement."""
    statement = BankStatement.objects.filter(
        bank_account_id=account.id, period_id=period.id
    ).first()
    lines: list[dict[str, Any]] = []
    stored = None
    if statement is not None:
        matched = set(
            BankLine.objects.filter(
                statement_id=statement.id, bankmatch__isnull=False
            ).values_list("id", flat=True)
        )
        lines = [
            {
                "line_no": line.line_no,
                "posted_date": line.posted_date,
                "kind": line.kind,
                "direction": line.direction,
                "amount_cents": line.amount_cents,
                "reference": line.reference,
                "description": line.description,
                "matched": line.id in matched,
            }
            for line in BankLine.objects.filter(statement_id=statement.id).order_by(
                "line_no"
            )
        ]
        latest = (
            BankReconciliation.objects.filter(statement_id=statement.id)
            .order_by("-id")
            .first()
        )
        if latest is not None:
            email = None
            if (
                latest.reconciled_by_type == "staff"
                and latest.reconciled_by_id is not None
            ):
                email = (
                    StaffUser.objects.filter(pk=latest.reconciled_by_id)
                    .values_list("email", flat=True)
                    .first()
                )
            stored = StoredReconciliation(
                reconciled_at=latest.created_at,
                by_type=latest.reconciled_by_type,
                by_id=latest.reconciled_by_id,
                by_email=email,
                figures=(
                    latest.statement_closing_cents,
                    latest.ledger_balance_cents,
                    latest.deposits_in_transit_cents,
                    latest.outstanding_payments_cents,
                ),
            )
    return ReconciliationView(
        bank_account_id=account.id,
        bank_account_name=account.name,
        association_id=account.association_id,
        association_name=account.association.name,
        first_day=period.first_day,
        last_day=period.last_day,
        status=period.status,
        closed_at=period.closed_at,
        statement=(
            None
            if statement is None
            else (statement.opening_balance_cents, statement.closing_balance_cents)
        ),
        lines=lines,
        books=figures(account.association_id, account.cash_account_id, period.last_day),
        reconciliation=stored,
    )


@router.get(
    "/bank-accounts/{bank_account_id}/reconciliation",
    auth=StaffSessionAuth(),
    response={200: ReconciliationOut, 404: DetailOut, 500: DetailOut},
)
def reconciliation(
    request: StaffRequest, bank_account_id: UUID, params: Query[ReconciliationParams]
) -> Status[dict[str, Any]]:
    """One bank account against the books for one month: the statement and
    whether each of its lines is matched, the books' balance, what has not
    reached the bank and what has not left it, the difference, and the
    latest reconciliation."""
    account = (
        BankAccount.objects.select_related("association")
        .filter(pk=bank_account_id)
        .first()
    )
    # No account: it is not this company's, or does not exist.
    if account is None:
        return Status(404, _NOT_FOUND)
    year, month = (int(part) for part in params.period.split("-"))
    period = Period.objects.filter(
        association_id=account.association_id,
        first_day=datetime.date(year, month, 1),
    ).first()
    if period is None:
        return Status(404, _NOT_FOUND)

    view = reconciliation_view(account, period)
    try:
        return Status(200, build_reconciliation(view))
    except FigureTooLarge:
        return Status(500, {"detail": "figure too large"})
