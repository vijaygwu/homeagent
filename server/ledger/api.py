"""Read endpoints for the ledger: an association's periods, its trial
balance by fund for one month, its vendor bills with the approval and the
payment of each and what of them waits for a person, its bank accounts, the
reconciliation of one bank account for one month, what its cash accounts
hold on a day, and the lines of one account in one month. Nothing here
changes a row.

The readings of docs/specs/u2-bills-and-trial-balance.md, which are the
bills' summary, the cash and an account's entries, read no `created_at`, no
`posted_at`, no audit entry and no date of today: every figure and every
order comes from the stored days and amounts, so a replayed world reads
the same on any day."""

import datetime
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal
from uuid import UUID

from django.db import connection
from ninja import Field, P, PathEx, Query, Router, Schema, Status
from ninja.errors import ValidationError

from accounts.auth import StaffRequest, StaffSessionAuth
from accounts.models import StaffUser
from actions.registry import IsoDate
from audit.api import actor_labels, iso_utc
from ledger.bank import Figures, Unaccounted, figures
from ledger.cash import CASH_ROLES, balance_and_spare
from ledger.models import (
    Account,
    BankAccount,
    BankLine,
    BankReconciliation,
    BankStatement,
    Fund,
    Period,
)
from ledger.status import (
    BILL_STATUS_JOINS,
    BILL_STATUS_SQL,
    BILL_WAITING_SQL,
    bill_status,
    reconciliation_is_current,
)
from ledger.types import Month
from tenancy.api import decode_cursor, encode_cursor
from vendors import settings as vendor_settings
from vendors import standing
from vendors.standing import StandingFacts

router = Router()

# The largest integer a browser reads from JSON exactly: 2^53 - 1. A figure
# above it is not sent.
MAX_SAFE_CENTS = 9_007_199_254_740_991

_NOT_FOUND = {"detail": "not found"}
_TOO_LARGE = {"detail": "figure too large"}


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


AccountType = Literal["asset", "liability", "equity", "revenue", "expense"]

# The order the groups of a fund stand in.
GROUP_ORDER: tuple[AccountType, ...] = (
    "asset",
    "liability",
    "equity",
    "revenue",
    "expense",
)


class TrialBalanceGroupOut(Schema):
    # The accounts of one type in a fund. Each figure is the sum of that
    # figure over them: a closing figure is the sum of its own column, and
    # the two are not set off against each other.
    type: AccountType
    debit_cents: int
    credit_cents: int
    closing_debit_cents: int
    closing_credit_cents: int


class TrialBalanceFundOut(Schema):
    code: str
    name: str
    accounts: list[TrialBalanceAccountOut]
    # One for each type that has an account in the fund, in GROUP_ORDER.
    groups: list[TrialBalanceGroupOut]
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


# When a line is in a month: its entry is dated from the month's first day
# to its last. A `year_end` entry is no exception. It is written here once,
# for a statement that names the entry `e` and the period `p`: the trial
# balance sums a month's debits and credits by it and an account's entries
# are listed by it, so that the entries of a month add up to the month's
# figures.
LINE_IN_PERIOD_SQL = "e.entry_date BETWEEN p.first_day AND p.last_day"

# One statement gives the period's status and every account's figures, so
# the response is one moment of the database even at READ COMMITTED: a post
# or a close that commits while the response is built is wholly in it or
# wholly out of it. Every account of the chart is a row, with zeros if it
# has no line; no row means no such association, ledger or period.
_TRIAL_BALANCE_SQL = f"""
SELECT s.id, s.name, p.first_day, p.last_day, p.status, p.closed_at,
       f.code, f.name, a.code, a.name, a.type,
       COALESCE(SUM(l.amount_cents) FILTER (
         WHERE e.entry_date < p.first_day), 0)::bigint,
       COALESCE(SUM(l.amount_cents) FILTER (
         WHERE {LINE_IN_PERIOD_SQL}
           AND l.amount_cents > 0), 0)::bigint,
       COALESCE(-SUM(l.amount_cents) FILTER (
         WHERE {LINE_IN_PERIOD_SQL}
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
    for fund in funds.values():
        fund["groups"] = _groups(fund["accounts"])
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


_GROUP_FIGURES = (
    "debit_cents",
    "credit_cents",
    "closing_debit_cents",
    "closing_credit_cents",
)


def _groups(accounts: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """The groups of one fund, made from its accounts as the response
    holds them: one for each type that has an account, in GROUP_ORDER, each
    figure the sum of that figure over the accounts of the type. A group's
    two closing figures are each the sum of their own column: an account can
    stand on its contrary side, and the two are not set off against each
    other."""
    groups = []
    for kind in GROUP_ORDER:
        of_kind = [account for account in accounts if account["type"] == kind]
        if of_kind:
            groups.append(
                {
                    "type": kind,
                    **{
                        figure: sum(account[figure] for account in of_kind)
                        for figure in _GROUP_FIGURES
                    },
                }
            )
    return groups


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
# What an association's list is filtered by: a status, or `waiting`, the
# bills that are open or approved.
BillListStatus = Literal["open", "approved", "paid", "waiting"]


class BillListParams(Schema):
    # Absent means every bill.
    status: BillStatus | None = None
    cursor: str | None = None
    limit: int = Field(50, ge=1, le=200)


class AssociationBillListParams(Schema):
    # The parameters of an association's list, which are its own: a
    # vendor's bills take `BillListParams` and no `waiting`. Absent means
    # every bill.
    status: BillListStatus | None = None
    cursor: str | None = None
    limit: int = Field(50, ge=1, le=200)
    # The day the standing of each bill's vendor is asked for, written
    # YYYY-MM-DD (docs/specs/v2-vendor-records.md). Absent means no
    # standing.
    on: IsoDate | None = None


StandingState = Literal[
    "no_tax_form",
    "insurance_expired",
    "license_expired",
    "insurance_expiring",
    "license_expiring",
    "good",
]


class VendorStandingOut(Schema):
    # A vendor's standing on the day the request handed in, by the one
    # rule of `vendors/standing.py`. It warns and blocks nothing.
    state: StandingState
    # How many days count as soon, for the words of the two states that
    # expire soon.
    soon_days: int


def standing_out(facts: StandingFacts, on: datetime.date) -> dict[str, Any]:
    """A vendor's standing on the day `on`, as a bill's row and the list of
    the vendors give it. The rule and the days that count as soon are read
    from their modules when this is asked, so a change to either reaches
    every reading."""
    return {
        "state": standing.vendor_standing(facts, on),
        "soon_days": vendor_settings.SOON_DAYS,
    }


class BillVendorOut(Schema):
    id: UUID
    name: str
    # Null when the request names no day.
    standing: VendorStandingOut | None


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


class BillAccountOut(Schema):
    code: str
    name: str


class BillOut(Schema):
    id: UUID
    vendor: BillVendorOut
    invoice_number: str
    invoice_date: datetime.date
    description: str
    amount_cents: int
    # The expense account the bill is coded to.
    account: BillAccountOut
    # The fund of the bill's expense account, which is the fund that pays.
    fund: Literal["operating", "reserve"]
    status: BillStatus
    approval: BillApprovalOut | None
    payment: BillPaymentOut | None


class BillPage(Schema):
    items: list[BillOut]
    next_cursor: str | None


# A bill's state is not stored: `ledger/status.py` works it out, for one
# bill with `bill_status` and for a page of them with `BILL_STATUS_SQL`,
# which names the approval `a` and the payment `p` of the statement below,
# and with `BILL_WAITING_SQL` for the bills that are open or approved.

# One statement gives each bill with its approval and its payment, so a row
# of the response is one moment of the database: a bill is never listed as
# open beside an approval that committed while the page was built.
_BILLS_SQL = """
SELECT b.id, b.invoice_number, b.invoice_date, b.description, b.amount_cents,
       v.id, v.name, x.code, x.name, f.code,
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
AFTER_CURSOR_SQL = " AND (b.invoice_date, b.id) < (%s, %s)"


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
        account_code,
        account_name,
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
    status = bill_status(approved=approval is not None, paid=payment is not None)
    return {
        "id": bill_id,
        # The standing is given by the list, once for its page.
        "vendor": {"id": vendor_id, "name": vendor_name, "standing": None},
        "invoice_number": invoice_number,
        "invoice_date": invoice_date,
        "description": description,
        "amount_cents": amount_cents,
        "account": {"code": account_code, "name": account_name},
        "fund": fund_code,
        "status": status,
        "approval": approval,
        "payment": payment,
    }


def _status_condition(status: BillListStatus | None) -> str:
    """The condition an association's list is filtered by, from
    `ledger/status.py`: none for every bill, the fragment of a status, or
    the one for the bills that wait. Both names are read when the list is
    asked for, so a change to the rule reaches the list."""
    if status is None:
        return ""
    if status == "waiting":
        return BILL_WAITING_SQL
    return BILL_STATUS_SQL[status]


@router.get(
    "/associations/{association_id}/bills",
    auth=StaffSessionAuth(),
    response={200: BillPage, 404: DetailOut},
)
def list_bills(
    request: StaffRequest,
    association_id: UUID,
    params: Query[AssociationBillListParams],
) -> Status[dict[str, Any]]:
    """An association's vendor bills, newest invoice date first, each with
    its status, the account it is coded to, its approval and its payment,
    one page at a time. `status=waiting` keeps the bills that are open or
    approved. With `on`, each bill's vendor carries its standing on that
    day, which warns and blocks nothing."""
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
        after = AFTER_CURSOR_SQL
    status = _status_condition(params.status)
    # One row more than asked for: its presence means another page exists.
    sql_params.append(params.limit + 1)
    with connection.cursor() as cursor:
        cursor.execute(_BILLS_SQL.format(status=status, after=after), sql_params)
        rows = cursor.fetchall()
    page = [_bill_out(row) for row in rows[: params.limit]]
    if params.on is not None:
        # The facts of the page's vendors, by one statement more whatever
        # the number of bills or vendors.
        facts = standing.standing_facts(item["vendor"]["id"] for item in page)
        for item in page:
            vendor = item["vendor"]
            vendor["standing"] = standing_out(facts[vendor["id"]], params.on)
    next_cursor = (
        encode_cursor(page[-1]["invoice_date"].isoformat(), page[-1]["id"])
        if len(rows) > params.limit
        else None
    )
    return Status(200, {"items": page, "next_cursor": next_cursor})


class BillCountOut(Schema):
    # How many bills, and what they come to.
    count: int
    amount_cents: int


class BillSummaryOut(Schema):
    # The association's bills that wait for an approval, those that wait
    # for a payment, and the two together.
    open: BillCountOut
    approved: BillCountOut
    waiting: BillCountOut


@dataclass(frozen=True)
class BillSummaryRow:
    """The one row of the statement below."""

    open_count: int
    open_cents: int
    approved_count: int
    approved_cents: int


# One statement counts and sums the association's bills in the two states
# that wait, so the two are one moment of the database. Its two conditions
# are the fragments of `BILL_STATUS_SQL`, each of which begins with AND.
_BILL_SUMMARY_SQL = """
SELECT COUNT(*) FILTER (WHERE TRUE{open}),
       COALESCE(SUM(b.amount_cents) FILTER (WHERE TRUE{open}), 0)::bigint,
       COUNT(*) FILTER (WHERE TRUE{approved}),
       COALESCE(SUM(b.amount_cents) FILTER (WHERE TRUE{approved}), 0)::bigint
FROM vendor_bill b
{joins}
WHERE b.association_id = %s
"""


def bill_summary_row(association_id: UUID) -> BillSummaryRow:
    """Run the one statement of the summary: how many of the association's
    bills are open and how many approved, and what each kind comes to. The
    fragments are read when it is asked for, so a change to the rule
    reaches the summary."""
    sql = _BILL_SUMMARY_SQL.format(
        open=BILL_STATUS_SQL["open"],
        approved=BILL_STATUS_SQL["approved"],
        joins=BILL_STATUS_JOINS,
    )
    with connection.cursor() as cursor:
        cursor.execute(sql, [association_id])
        return BillSummaryRow(*cursor.fetchone())


@router.get(
    "/associations/{association_id}/bills/summary",
    auth=StaffSessionAuth(),
    response={200: BillSummaryOut, 404: DetailOut, 500: DetailOut},
)
def bill_summary(request: StaffRequest, association_id: UUID) -> Status[dict[str, Any]]:
    """How many of an association's bills wait for a person and what they
    come to: those to approve, those to pay, and the two together. The
    figures are of the whole association, whatever a list is filtered by."""
    # No fund: the association is not this company's, or has no ledger.
    if not Fund.objects.filter(association_id=association_id).exists():
        return Status(404, _NOT_FOUND)
    row = bill_summary_row(association_id)
    body = {
        "open": {"count": row.open_count, "amount_cents": row.open_cents},
        "approved": {
            "count": row.approved_count,
            "amount_cents": row.approved_cents,
        },
        "waiting": {
            "count": row.open_count + row.approved_count,
            "amount_cents": row.open_cents + row.approved_cents,
        },
    }
    if largest_magnitude(body) > MAX_SAFE_CENTS:
        return Status(500, _TOO_LARGE)
    return Status(200, body)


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
                "current": reconciliation_is_current(stored.figures, closing, books),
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


# --- What the cash accounts hold on a day -----------------------------------------


class CashParams(Schema):
    # The day asked about, written YYYY-MM-DD. Any day is answered, whether
    # or not the ledger has a month for it.
    on: IsoDate


class CashAccountOut(Schema):
    fund: CodeAndNameOut
    # The fund's cash account.
    account: CodeAndNameOut
    # The bank account that stands behind it, or null where none is opened.
    bank_account: BankAccountRef | None
    # The sum of the cash account's lines dated on or before the day: the
    # balance in the books, signed. It is not the bank's figure.
    balance_cents: int
    # The least of that balance and the balance as of each later day on
    # which the account has a line: the most a payment dated that day may
    # take, signed.
    spare_cents: int


class CashOut(Schema):
    on: datetime.date
    # One for each fund's cash account, funds in code order.
    accounts: list[CashAccountOut]


@router.get(
    "/associations/{association_id}/cash",
    auth=StaffSessionAuth(),
    response={200: CashOut, 404: DetailOut, 500: DetailOut},
)
def cash(
    request: StaffRequest, association_id: UUID, params: Query[CashParams]
) -> Status[dict[str, Any]]:
    """What each fund's cash account of an association holds in the books
    on a day, and the most a payment dated that day may take from it, as
    `ledger.cash.can_spare` would allow. It takes no lock, so the figures
    are those of a moment: the command that pays decides."""
    accounts = list(
        Account.objects.filter(
            association_id=association_id, role__in=CASH_ROLES.values()
        )
        .select_related("fund")
        .order_by("fund__code", "code")
    )
    # No cash account: the association is not this company's, or has no
    # ledger.
    if not accounts:
        return Status(404, _NOT_FOUND)
    banks = {
        bank.cash_account_id: bank
        for bank in BankAccount.objects.filter(
            cash_account_id__in=[account.id for account in accounts]
        )
    }
    items = []
    for account in accounts:
        # One statement reads the journal for each cash account.
        balance_cents, spare_cents = balance_and_spare(account, params.on)
        bank = banks.get(account.id)
        items.append(
            {
                "fund": {"code": account.fund.code, "name": account.fund.name},
                "account": {"code": account.code, "name": account.name},
                "bank_account": (
                    None if bank is None else {"id": bank.id, "name": bank.name}
                ),
                "balance_cents": balance_cents,
                "spare_cents": spare_cents,
            }
        )
    body = {"on": params.on, "accounts": items}
    if largest_magnitude(body) > MAX_SAFE_CENTS:
        return Status(500, _TOO_LARGE)
    return Status(200, body)


# --- The lines of one account in one month ----------------------------------------


class EntryListParams(Schema):
    period: Month
    cursor: str | None = None
    limit: int = Field(50, ge=1, le=200)


class AccountEntryOut(Schema):
    # The line's id.
    id: UUID
    entry_date: datetime.date
    memo: str
    # The label of the line's unit and the name of its vendor: each is set
    # only where the line's account has that subledger.
    unit_label: str | None
    vendor_name: str | None
    # One of the two is zero.
    debit_cents: int
    credit_cents: int
    # What the audit log calls the entry's actor: a staff member's email,
    # an agent's name, `system`.
    posted_by: str


class AccountEntryPage(Schema):
    items: list[AccountEntryOut]
    next_cursor: str | None


@dataclass(frozen=True)
class EntryLineRow:
    """One line of an account as the statement below returns it. `id`,
    `actor_type` and `actor_id` are what `audit.api.actor_labels` reads: the
    line's own id, and the actor of the line's entry."""

    id: UUID
    entry_date: datetime.date
    memo: str
    unit_label: str | None
    vendor_name: str | None
    # Signed: positive is a debit.
    amount_cents: int
    actor_type: str
    actor_id: UUID | None


# One statement finds the account and the month together: no row means no
# such association, ledger, account or month.
_ACCOUNT_AND_PERIOD_SQL = """
SELECT a.id, p.id
FROM ledger_account a
JOIN ledger_period p ON p.association_id = a.association_id
WHERE a.association_id = %s AND a.code = %s AND p.first_day = %s
"""

# One statement reads a page of the account's lines of the month, oldest
# first by the entry's day and then the line's id, which is time-ordered:
# within a day the lines stand in the order they were written. A line is in
# the month by `LINE_IN_PERIOD_SQL`, the rule of the trial balance.
_ENTRY_LINES_SQL = f"""
SELECT l.id, e.entry_date, e.memo, u.label, v.name, l.amount_cents,
       e.actor_type, e.actor_id
FROM journal_line l
JOIN journal_entry e ON e.id = l.entry_id
JOIN ledger_period p ON p.id = %s
LEFT JOIN unit u ON u.id = l.unit_id
LEFT JOIN vendor v ON v.id = l.vendor_id
WHERE l.association_id = %s AND l.account_id = %s
  AND {LINE_IN_PERIOD_SQL}{{after}}
ORDER BY e.entry_date, l.id
LIMIT %s
"""
_AFTER_LINE_SQL = " AND (e.entry_date, l.id) > (%s, %s)"


def entry_line_rows(
    association_id: UUID,
    account_id: UUID,
    period_id: UUID,
    after: tuple[datetime.date, UUID] | None,
    limit: int,
) -> list[EntryLineRow]:
    """Run the one statement of an account's entries: up to `limit` lines
    of the account dated in the period, oldest first by day and then id,
    those after `after` where it is given."""
    params: list[Any] = [period_id, association_id, account_id]
    if after is not None:
        params += list(after)
    params.append(limit)
    sql = _ENTRY_LINES_SQL.format(after="" if after is None else _AFTER_LINE_SQL)
    with connection.cursor() as cursor:
        cursor.execute(sql, params)
        return [EntryLineRow(*row) for row in cursor.fetchall()]


@router.get(
    "/associations/{association_id}/accounts/{code}/entries",
    auth=StaffSessionAuth(),
    response={200: AccountEntryPage, 404: DetailOut, 500: DetailOut},
)
def account_entries(
    request: StaffRequest,
    association_id: UUID,
    code: PathEx[str, P(pattern=r"^[0-9]{4}$")],
    params: Query[EntryListParams],
) -> Status[dict[str, Any]]:
    """The lines of one account of an association's chart in one month,
    oldest first, one page at a time: what stands behind the account's
    debits and credits on the trial balance of that month."""
    year, month = (int(part) for part in params.period.split("-"))
    after = None
    if params.cursor:
        try:
            day, line_id = decode_cursor(params.cursor)
            after = (datetime.date.fromisoformat(day), line_id)
        except ValueError as exc:
            raise ValidationError(
                [{"type": "value_error", "loc": ["query", "cursor"], "msg": str(exc)}]
            ) from exc
    with connection.cursor() as cursor:
        cursor.execute(
            _ACCOUNT_AND_PERIOD_SQL,
            [association_id, code, datetime.date(year, month, 1)],
        )
        found = cursor.fetchone()
    # No row: the association is not this company's, it has no ledger, its
    # chart has no account of that code, or its ledger has no period for
    # that month.
    if found is None:
        return Status(404, _NOT_FOUND)
    account_id, period_id = found
    # One row more than asked for: its presence means another page exists.
    rows = entry_line_rows(
        association_id, account_id, period_id, after, params.limit + 1
    )
    page = rows[: params.limit]
    labels = actor_labels(page)
    items = []
    for row in page:
        debit_cents, credit_cents = _sides(row.amount_cents)
        items.append(
            {
                "id": row.id,
                "entry_date": row.entry_date,
                "memo": row.memo,
                "unit_label": row.unit_label,
                "vendor_name": row.vendor_name,
                "debit_cents": debit_cents,
                "credit_cents": credit_cents,
                "posted_by": labels[row.id],
            }
        )
    if largest_magnitude(items) > MAX_SAFE_CENTS:
        return Status(500, _TOO_LARGE)
    next_cursor = (
        encode_cursor(page[-1].entry_date.isoformat(), page[-1].id)
        if len(rows) > params.limit
        else None
    )
    return Status(200, {"items": items, "next_cursor": next_cursor})
