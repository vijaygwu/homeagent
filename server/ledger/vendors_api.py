"""Read endpoints for the firm's vendors (docs/specs/m3-3-vendor-page.md):
the company's vendors with what each was billed, one vendor's figures by
association and by month, and one vendor's bills in every association.

Nothing here changes a row. Every figure is worked out from the stored
days and amounts as they are when asked: nothing reads the time a row was
written, the audit log or today's date.
"""

import datetime
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Annotated, Any, Literal
from uuid import UUID

from django.db import connection
from ninja import Field, Query, Router, Schema, Status
from ninja.errors import ValidationError
from pydantic import AfterValidator, StringConstraints
from pydantic_core import PydanticCustomError

from accounts.auth import StaffRequest, StaffSessionAuth
from ledger.api import (
    _AFTER_CURSOR_SQL,
    MAX_SAFE_CENTS,
    AssociationRef,
    BillListParams,
    BillStatus,
    DetailOut,
    FigureTooLarge,
    largest_magnitude,
)
from ledger.status import BILL_STATUS_SQL, bill_status
from tenancy.api import decode_cursor, encode_cursor
from tenancy.models import Vendor

router = Router()

_NOT_FOUND = {"detail": "not found"}
_TOO_LARGE = {"detail": "figure too large"}

# The longest text the list is searched for, after its ends are trimmed.
MAX_SEARCH_LENGTH = 100


def _condition(state: BillStatus) -> str:
    """The condition of one state of a bill, for a FILTER, from the fragment
    the bills endpoint filters by, which begins with AND. A statement that
    uses it names the approval `a` and the payment `p`, as that one does."""
    return f"TRUE{BILL_STATUS_SQL[state]}"


_OPEN, _APPROVED, _PAID = _condition("open"), _condition("approved"), _condition("paid")


def _no_nul(value: str) -> str:
    """The database cannot take a NUL character in a text."""
    if "\x00" in value:
        raise PydanticCustomError("nul_character", "must not hold a NUL character")
    return value


def _bad_cursor(exc: ValueError) -> ValidationError:
    """The 422 of a cursor this module did not make."""
    return ValidationError(
        [{"type": "value_error", "loc": ["query", "cursor"], "msg": str(exc)}]
    )


# --- The list --------------------------------------------------------------------


class VendorListParams(Schema):
    # Only vendors whose name holds it, whatever the letter case. Stripped
    # of surrounding white space, and then 1 to 100 characters.
    q: (
        Annotated[
            str,
            StringConstraints(
                strip_whitespace=True, min_length=1, max_length=MAX_SEARCH_LENGTH
            ),
            AfterValidator(_no_nul),
        ]
        | None
    ) = None
    cursor: str | None = None
    limit: int = Field(50, ge=1, le=200)


class VendorListOut(Schema):
    id: UUID
    name: str
    # One of the twelve trades, as it is stored.
    trade: str
    is_active: bool
    # The vendor's bills in every association of the company: how many, what
    # they come to, what of that is paid, and what is approved or open.
    bill_count: int
    billed_cents: int
    paid_cents: int
    waiting_cents: int


class VendorPage(Schema):
    items: list[VendorListOut]
    next_cursor: str | None


@dataclass(frozen=True)
class VendorListRow:
    """One vendor as the statement below returns it."""

    id: UUID
    name: str
    trade: str
    is_active: bool
    bill_count: int
    billed_cents: int
    paid_cents: int
    waiting_cents: int


# One statement gives a page of vendors with the figures of each, whatever
# the number of vendors or bills. The page is chosen first, by name and then
# id, so that only the bills of its vendors are read. A vendor with no bill
# is one row of nulls, which counts no bill and sums to zero.
_VENDORS_SQL = f"""
SELECT v.id, v.name, v.trade, v.is_active,
       COUNT(b.id),
       COALESCE(SUM(b.amount_cents), 0)::bigint,
       COALESCE(SUM(b.amount_cents) FILTER (WHERE {_PAID}), 0)::bigint,
       COALESCE(SUM(b.amount_cents) FILTER (
         WHERE ({_APPROVED}) OR ({_OPEN})), 0)::bigint
FROM (
  SELECT id, name, trade, is_active
  FROM vendor
  WHERE TRUE{{search}}{{after}}
  ORDER BY name, id
  LIMIT %s
) v
LEFT JOIN vendor_bill b ON b.vendor_id = v.id
LEFT JOIN vendor_bill_approval a ON a.bill_id = b.id
LEFT JOIN vendor_payment p ON p.bill_id = b.id
GROUP BY v.id, v.name, v.trade, v.is_active
ORDER BY v.name, v.id
"""
# The name holds the text, whatever the letter case. The text is looked for
# as it is, with no pattern, so `%`, `_` and `\` are themselves.
_SEARCH_SQL = " AND strpos(lower(name), lower(%s)) > 0"
_AFTER_VENDOR_SQL = " AND (name, id) > (%s, %s)"


def vendor_list_rows(
    search: str | None, after: tuple[str, UUID] | None, limit: int
) -> list[VendorListRow]:
    """Run the one statement of the list: up to `limit` vendors of the
    company by name and then id, those after `after` and whose name holds
    `search` where either is given, each with its figures."""
    params: list[Any] = []
    if search is not None:
        params.append(search)
    if after is not None:
        params += list(after)
    params.append(limit)
    sql = _VENDORS_SQL.format(
        search="" if search is None else _SEARCH_SQL,
        after="" if after is None else _AFTER_VENDOR_SQL,
    )
    with connection.cursor() as cursor:
        cursor.execute(sql, params)
        return [VendorListRow(*row) for row in cursor.fetchall()]


@router.get(
    "/vendors",
    auth=StaffSessionAuth(),
    response={200: VendorPage, 500: DetailOut},
)
def list_vendors(
    request: StaffRequest, params: Query[VendorListParams]
) -> Status[dict[str, Any]]:
    """The company's vendors by name and then id, those with no bill among
    them, each with what it was billed, one page at a time."""
    after = None
    if params.cursor:
        try:
            after = decode_cursor(params.cursor)
            if "\x00" in after[0]:
                # The database cannot take one in a text.
                raise ValueError("cursor holds a NUL character")
        except ValueError as exc:
            raise _bad_cursor(exc) from exc
    # One row more than asked for: its presence means another page exists.
    rows = vendor_list_rows(params.q, after, params.limit + 1)
    page = rows[: params.limit]
    items = [
        {
            "id": row.id,
            "name": row.name,
            "trade": row.trade,
            "is_active": row.is_active,
            "bill_count": row.bill_count,
            "billed_cents": row.billed_cents,
            "paid_cents": row.paid_cents,
            "waiting_cents": row.waiting_cents,
        }
        for row in page
    ]
    if largest_magnitude(items) > MAX_SAFE_CENTS:
        return Status(500, _TOO_LARGE)
    next_cursor = (
        encode_cursor(page[-1].name, page[-1].id) if len(rows) > params.limit else None
    )
    return Status(200, {"items": items, "next_cursor": next_cursor})


# --- One vendor ------------------------------------------------------------------


class VendorTotalsOut(Schema):
    # The eleven figures of one vendor, over its bills in every association.
    bill_count: int
    billed_cents: int
    # Of its bills that have a payment.
    paid_count: int
    paid_cents: int
    # Of its bills that are approved and not paid.
    approved_count: int
    approved_cents: int
    # Of its bills that are neither.
    open_count: int
    open_cents: int
    # Approved and open together.
    waiting_count: int
    waiting_cents: int
    # Over its paid bills, the whole days from the invoice date to the paid
    # date, averaged and rounded to a whole day, a half going up; null when
    # it has no paid bill.
    days_to_pay: int | None


class VendorAssociationOut(Schema):
    association: AssociationRef
    # Five of the figures, over the vendor's bills in this association.
    bill_count: int
    billed_cents: int
    paid_cents: int
    waiting_cents: int
    days_to_pay: int | None


class VendorMonthOut(Schema):
    # Written YYYY-MM.
    month: str
    # The bills whose invoice date is in the month.
    billed_cents: int
    # The payments whose paid date is in the month.
    paid_cents: int


class VendorDetailOut(Schema):
    id: UUID
    name: str
    trade: str
    email: str | None
    phone: str | None
    is_active: bool
    totals: VendorTotalsOut
    # By the association's name and then id.
    by_association: list[VendorAssociationOut]
    # Newest first; a month with no bill dated and no payment dated in it
    # is not listed.
    by_month: list[VendorMonthOut]


@dataclass(frozen=True)
class VendorAssociationRow:
    """One vendor's bills in one association, as the statement below
    returns them."""

    association_id: UUID
    association_name: str
    bill_count: int
    billed_cents: int
    paid_count: int
    paid_cents: int
    approved_count: int
    approved_cents: int
    open_count: int
    open_cents: int
    # Over the paid bills, the whole days from invoice date to paid date,
    # added up.
    paid_days: int


@dataclass(frozen=True)
class VendorMonthRow:
    """One month of one vendor, as the statement below returns it."""

    month: str
    billed_cents: int
    paid_cents: int


@dataclass(frozen=True)
class VendorFigureRows:
    """What one vendor's figures are built from."""

    by_association: Sequence[VendorAssociationRow]
    by_month: Sequence[VendorMonthRow]


# One statement gives every figure of the vendor, a row for each association
# it has a bill in: the totals are sums of these rows, so the totals and the
# table by association are one moment of the database.
_BY_ASSOCIATION_SQL = f"""
SELECT s.id, s.name,
       COUNT(*),
       COALESCE(SUM(b.amount_cents), 0)::bigint,
       COUNT(*) FILTER (WHERE {_PAID}),
       COALESCE(SUM(b.amount_cents) FILTER (WHERE {_PAID}), 0)::bigint,
       COUNT(*) FILTER (WHERE {_APPROVED}),
       COALESCE(SUM(b.amount_cents) FILTER (WHERE {_APPROVED}), 0)::bigint,
       COUNT(*) FILTER (WHERE {_OPEN}),
       COALESCE(SUM(b.amount_cents) FILTER (WHERE {_OPEN}), 0)::bigint,
       COALESCE(SUM(p.paid_date - b.invoice_date) FILTER (
         WHERE {_PAID}), 0)::bigint
FROM vendor_bill b
JOIN association s ON s.id = b.association_id
LEFT JOIN vendor_bill_approval a ON a.bill_id = b.id
LEFT JOIN vendor_payment p ON p.bill_id = b.id
WHERE b.vendor_id = %s
GROUP BY s.id, s.name
ORDER BY s.name, s.id
"""

# A bill counts in the month of its invoice date and its payment in the
# month of its paid date, which may be another. The payments are those of
# the vendor's bills.
_BY_MONTH_SQL = """
SELECT m.month, SUM(m.billed_cents)::bigint, SUM(m.paid_cents)::bigint
FROM (
  SELECT to_char(b.invoice_date, 'YYYY-MM') AS month,
         b.amount_cents AS billed_cents, 0::bigint AS paid_cents
  FROM vendor_bill b
  WHERE b.vendor_id = %s
  UNION ALL
  SELECT to_char(p.paid_date, 'YYYY-MM'), 0::bigint, p.amount_cents
  FROM vendor_payment p
  JOIN vendor_bill b ON b.id = p.bill_id
  WHERE b.vendor_id = %s
) m
GROUP BY m.month
ORDER BY m.month DESC
"""


def vendor_figure_rows(vendor_id: UUID) -> VendorFigureRows:
    """Run the two statements of one vendor's figures: a row for each
    association it has a bill in, by the association's name and then id,
    and a row for each month it has a bill or a payment dated in, newest
    first."""
    with connection.cursor() as cursor:
        cursor.execute(_BY_ASSOCIATION_SQL, [vendor_id])
        by_association = [VendorAssociationRow(*row) for row in cursor.fetchall()]
        cursor.execute(_BY_MONTH_SQL, [vendor_id, vendor_id])
        by_month = [VendorMonthRow(*row) for row in cursor.fetchall()]
    return VendorFigureRows(by_association, by_month)


def days_to_pay(paid_days: int, paid_count: int) -> int | None:
    """The average of the days from invoice to payment over `paid_count`
    paid bills, whose days add up to `paid_days`, rounded to a whole day
    with a half going up. None when there is no paid bill."""
    if paid_count == 0:
        return None
    return (2 * paid_days + paid_count) // (2 * paid_count)


def build_vendor_figures(rows: VendorFigureRows) -> dict[str, Any]:
    """The `totals`, `by_association` and `by_month` of one vendor.

    Every figure of `totals` is a sum over the rows by association, and its
    days to pay are over all the paid bills together: not an average of the
    associations' figures. Raises FigureTooLarge if any figure, a total
    included, is above MAX_SAFE_CENTS.
    """
    by_association = rows.by_association
    paid_count = sum(row.paid_count for row in by_association)
    approved_count = sum(row.approved_count for row in by_association)
    approved_cents = sum(row.approved_cents for row in by_association)
    open_count = sum(row.open_count for row in by_association)
    open_cents = sum(row.open_cents for row in by_association)
    totals = {
        "bill_count": sum(row.bill_count for row in by_association),
        "billed_cents": sum(row.billed_cents for row in by_association),
        "paid_count": paid_count,
        "paid_cents": sum(row.paid_cents for row in by_association),
        "approved_count": approved_count,
        "approved_cents": approved_cents,
        "open_count": open_count,
        "open_cents": open_cents,
        "waiting_count": approved_count + open_count,
        "waiting_cents": approved_cents + open_cents,
        "days_to_pay": days_to_pay(
            sum(row.paid_days for row in by_association), paid_count
        ),
    }
    body = {
        "totals": totals,
        "by_association": [
            {
                "association": {
                    "id": row.association_id,
                    "name": row.association_name,
                },
                "bill_count": row.bill_count,
                "billed_cents": row.billed_cents,
                "paid_cents": row.paid_cents,
                "waiting_cents": row.approved_cents + row.open_cents,
                "days_to_pay": days_to_pay(row.paid_days, row.paid_count),
            }
            for row in by_association
        ],
        "by_month": [
            {
                "month": row.month,
                "billed_cents": row.billed_cents,
                "paid_cents": row.paid_cents,
            }
            for row in rows.by_month
        ],
    }
    if largest_magnitude(body) > MAX_SAFE_CENTS:
        raise FigureTooLarge
    return body


@router.get(
    "/vendors/{vendor_id}",
    auth=StaffSessionAuth(),
    response={200: VendorDetailOut, 404: DetailOut, 500: DetailOut},
)
def vendor_detail(request: StaffRequest, vendor_id: UUID) -> Status[dict[str, Any]]:
    """One vendor of the company: who it is, its eleven figures, five of
    them for each association it has a bill in, and what it was billed and
    paid month by month."""
    vendor = (
        Vendor.objects.filter(pk=vendor_id)
        .values("id", "name", "trade", "email", "phone", "is_active")
        .first()
    )
    # No vendor: it is not this company's, or does not exist.
    if vendor is None:
        return Status(404, _NOT_FOUND)
    try:
        figures = build_vendor_figures(vendor_figure_rows(vendor_id))
    except FigureTooLarge:
        return Status(500, _TOO_LARGE)
    return Status(200, {**vendor, **figures})


# --- One vendor's bills ------------------------------------------------------------


class VendorBillOut(Schema):
    id: UUID
    association: AssociationRef
    invoice_number: str
    invoice_date: datetime.date
    description: str
    amount_cents: int
    # The fund of the bill's expense account, which is the fund that pays.
    fund: Literal["operating", "reserve"]
    status: BillStatus
    # The day the approval counts from, and the day the bill was paid; null
    # where the bill has none.
    approved_on: datetime.date | None
    paid_date: datetime.date | None


class VendorBillPage(Schema):
    items: list[VendorBillOut]
    next_cursor: str | None


# One statement gives each bill with its approval and its payment, as the
# bills endpoint's does, so a row is one moment of the database. It filters
# by the same fragments and pages with the same cursor.
_VENDOR_BILLS_SQL = """
SELECT b.id, s.id, s.name, b.invoice_number, b.invoice_date, b.description,
       b.amount_cents, f.code,
       a.id IS NOT NULL, a.approved_on, p.id IS NOT NULL, p.paid_date
FROM vendor_bill b
JOIN association s ON s.id = b.association_id
JOIN ledger_account x ON x.id = b.expense_account_id
JOIN ledger_fund f ON f.id = x.fund_id
LEFT JOIN vendor_bill_approval a ON a.bill_id = b.id
LEFT JOIN vendor_payment p ON p.bill_id = b.id
WHERE b.vendor_id = %s{status}{after}
ORDER BY b.invoice_date DESC, b.id DESC
LIMIT %s
"""


def _vendor_bill_out(row: Sequence[Any]) -> dict[str, Any]:
    """One row of the statement above as an item of the response."""
    (
        bill_id,
        association_id,
        association_name,
        invoice_number,
        invoice_date,
        description,
        amount_cents,
        fund_code,
        approved,
        approved_on,
        paid,
        paid_date,
    ) = row
    return {
        "id": bill_id,
        "association": {"id": association_id, "name": association_name},
        "invoice_number": invoice_number,
        "invoice_date": invoice_date,
        "description": description,
        "amount_cents": amount_cents,
        "fund": fund_code,
        "status": bill_status(approved, paid),
        "approved_on": approved_on,
        "paid_date": paid_date,
    }


@router.get(
    "/vendors/{vendor_id}/bills",
    auth=StaffSessionAuth(),
    response={200: VendorBillPage, 404: DetailOut},
)
def list_vendor_bills(
    request: StaffRequest, vendor_id: UUID, params: Query[BillListParams]
) -> Status[dict[str, Any]]:
    """One vendor's bills in every association of the company, newest
    invoice date first, each with its association, its fund, its status
    and the days it was approved and paid, one page at a time."""
    # No vendor: it is not this company's, or does not exist.
    if not Vendor.objects.filter(pk=vendor_id).exists():
        return Status(404, _NOT_FOUND)
    sql_params: list[Any] = [vendor_id]
    after = ""
    if params.cursor:
        try:
            invoice_date, bill_id = decode_cursor(params.cursor)
            sql_params += [datetime.date.fromisoformat(invoice_date), bill_id]
        except ValueError as exc:
            raise _bad_cursor(exc) from exc
        after = _AFTER_CURSOR_SQL
    status = "" if params.status is None else BILL_STATUS_SQL[params.status]
    # One row more than asked for: its presence means another page exists.
    sql_params.append(params.limit + 1)
    with connection.cursor() as cursor:
        cursor.execute(_VENDOR_BILLS_SQL.format(status=status, after=after), sql_params)
        rows = cursor.fetchall()
    page = [_vendor_bill_out(row) for row in rows[: params.limit]]
    next_cursor = (
        encode_cursor(page[-1]["invoice_date"].isoformat(), page[-1]["id"])
        if len(rows) > params.limit
        else None
    )
    return Status(200, {"items": page, "next_cursor": next_cursor})
