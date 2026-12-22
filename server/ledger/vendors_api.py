"""Read endpoints for the firm's vendors (docs/specs/m3-3-vendor-page.md):
the company's vendors with what each was billed, one vendor's figures by
association and by month, and one vendor's bills in every association.

Since docs/specs/v2-vendor-records.md they also give what is on file for
a vendor, its standing on a day the request hands in, and what each
association paid it in a calendar year, held against a reporting
threshold. Since docs/specs/v3-insurance-required.md a vendor's page also
gives what stands on each certificate beside its days, and what the
company requires of every vendor.

Nothing here changes a row. Every figure is worked out from the stored
days and amounts as they are when asked, and a standing from the stored
days and the day a request hands in: nothing reads the time a row was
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
from actions.registry import IsoDate
from ledger.api import (
    AFTER_CURSOR_SQL,
    MAX_SAFE_CENTS,
    AssociationRef,
    BillListParams,
    BillStatus,
    DetailOut,
    FigureTooLarge,
    VendorStandingOut,
    largest_magnitude,
    standing_out,
)
from ledger.status import BILL_STATUS_SQL, bill_status
from tenancy.api import decode_cursor, encode_cursor
from tenancy.models import Vendor
from vendors import settings as vendor_settings
from vendors import standing
from vendors.api import LiabilityRequirementOut
from vendors.models import INSURANCE_KINDS
from vendors.names import same_name
from vendors.standing import CertificateFacts, Requirement, StandingFacts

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
    # The day each vendor's standing is asked for, written YYYY-MM-DD.
    # Absent means no standing.
    on: IsoDate | None = None
    # True keeps the vendors that are not in good standing on that day,
    # active or not, and needs `on`. False is as if it were left out.
    attention: bool = False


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
    # Null when the request names no day.
    standing: VendorStandingOut | None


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
    # The five facts its standing is worked out from. The last name, with
    # a default, so that a row can be built by the eight names above.
    facts: StandingFacts | None = None


# One statement gives a page of vendors with the figures and the facts of
# each, whatever the number of vendors, bills or records. The page is
# chosen first, by name and then id, so that only the bills of its vendors
# are read. A vendor with no bill is one row of nulls, which counts no bill
# and sums to zero. The facts are those of `vendors/standing.py`, joined
# inside the choice of the page, where the vendor is named `v`: so the
# vendors that need attention are kept before the page is cut, and a page
# of them is as long as any other. The statement is put together when it
# is asked for, so that a change to the rule's fragments reaches it.
_VENDORS_SQL = f"""
SELECT v.id, v.name, v.trade, v.is_active,
       COUNT(b.id),
       COALESCE(SUM(b.amount_cents), 0)::bigint,
       COALESCE(SUM(b.amount_cents) FILTER (WHERE {_PAID}), 0)::bigint,
       COALESCE(SUM(b.amount_cents) FILTER (
         WHERE ({_APPROVED}) OR ({_OPEN})), 0)::bigint,
       v.tax_form_on_file, v.insured_through, v.licensed_through,
       v.insurance_missing, v.insurance_below
FROM (
  SELECT v.id, v.name, v.trade, v.is_active, {{facts_columns}}
  FROM vendor v{{facts}}{{asked}}
  WHERE TRUE{{search}}{{after}}{{attention}}
  ORDER BY v.name, v.id
  LIMIT %s
) v
LEFT JOIN vendor_bill b ON b.vendor_id = v.id
LEFT JOIN vendor_bill_approval a ON a.bill_id = b.id
LEFT JOIN vendor_payment p ON p.bill_id = b.id
GROUP BY v.id, v.name, v.trade, v.is_active,
         v.tax_form_on_file, v.insured_through, v.licensed_through,
         v.insurance_missing, v.insurance_below
ORDER BY v.name, v.id
"""
# The name holds the text, whatever the letter case. The text is looked for
# as it is, with no pattern, so `%`, `_` and `\` are themselves.
_SEARCH_SQL = " AND strpos(lower(v.name), lower(%s)) > 0"
_AFTER_VENDOR_SQL = " AND (v.name, v.id) > (%s, %s)"


def vendor_list_rows(
    search: str | None,
    after: tuple[str, UUID] | None,
    limit: int,
    attention_on: datetime.date | None = None,
) -> list[VendorListRow]:
    """Run the one statement of the list: up to `limit` vendors of the
    company by name and then id, those after `after` and whose name holds
    `search` where either is given, each with its figures and its facts.
    With `attention_on`, only those that are not in good standing on that
    day, by the condition `vendors/standing.py` gives."""
    params: list[Any] = []
    if attention_on is not None:
        params.append(attention_on)
    if search is not None:
        params.append(search)
    if after is not None:
        params += list(after)
    params.append(limit)
    sql = _VENDORS_SQL.format(
        facts_columns=standing.FACTS_COLUMNS_SQL,
        facts=standing.FACTS_JOIN_SQL,
        asked="" if attention_on is None else standing.ASKED_JOIN_SQL,
        search="" if search is None else _SEARCH_SQL,
        after="" if after is None else _AFTER_VENDOR_SQL,
        attention=("" if attention_on is None else f" AND {standing.not_good_sql()}"),
    )
    with connection.cursor() as cursor:
        cursor.execute(sql, params)
        # The eight figures, and then the five facts.
        return [
            VendorListRow(
                id=row[0],
                name=row[1],
                trade=row[2],
                is_active=row[3],
                bill_count=row[4],
                billed_cents=row[5],
                paid_cents=row[6],
                waiting_cents=row[7],
                facts=StandingFacts(row[8], row[9], row[10], row[11], row[12]),
            )
            for row in cursor.fetchall()
        ]


@router.get(
    "/vendors",
    auth=StaffSessionAuth(),
    response={200: VendorPage, 500: DetailOut},
)
def list_vendors(
    request: StaffRequest, params: Query[VendorListParams]
) -> Status[dict[str, Any]]:
    """The company's vendors by name and then id, those with no bill among
    them, each with what it was billed, one page at a time. With `on`,
    each with its standing on that day; with `attention=true` as well,
    only those that are not in good standing on it."""
    if params.attention and params.on is None:
        raise ValidationError(
            [
                {
                    "type": "missing",
                    "loc": ["query", "on"],
                    "msg": "attention needs the day the standing is asked for",
                }
            ]
        )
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
    # The function is handed what it needs by place: the day only when the
    # vendors that need attention are asked for.
    rows = vendor_list_rows(
        params.q, after, params.limit + 1, params.on if params.attention else None
    )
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
            "standing": (
                None
                if params.on is None or row.facts is None
                else standing_out(row.facts, params.on)
            ),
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


class VendorDetailParams(Schema):
    # The day the vendor's standing and the state of each record are asked
    # for, written YYYY-MM-DD. Absent means neither.
    on: IsoDate | None = None


class VendorStandingDetailOut(VendorStandingOut):
    # The day the request handed in.
    on: datetime.date
    # The five facts the state follows from.
    tax_form_on_file: bool
    insured_through: datetime.date | None
    licensed_through: datetime.date | None
    # Whether a certificate is required and there is none, and whether an
    # amount on the one that stands is below the one required.
    insurance_missing: bool
    insurance_below: bool


class VendorTaxFormOut(Schema):
    id: UUID
    received_on: datetime.date
    # One of the seven classifications, as it is stored.
    tax_classification: str
    state: Literal["on_file", "replaced"]


RecordState = Literal["in_force", "expiring", "expired", "replaced"]


class VendorInsuranceOut(Schema):
    id: UUID
    kind: Literal["general_liability", "workers_compensation"]
    carrier: str
    policy_number: str
    expires_on: datetime.date
    # What stands on the certificate beside that: the first day of the
    # cover, the two amounts, the name that is insured and who else is.
    # Null, and an empty list, for a certificate recorded without them.
    begins_on: datetime.date | None
    each_occurrence_cents: int | None
    total_cents: int | None
    insured_name: str | None
    also_insured: list[str]
    # Whether the name that is insured is another than the vendor's, by
    # `same_name` of `vendors/names.py`. False where none was recorded.
    name_differs: bool
    # Null when the request names no day.
    state: RecordState | None


class VendorLicenseOut(Schema):
    id: UUID
    license_number: str
    issued_by: str
    expires_on: datetime.date
    # Null when the request names no day.
    state: RecordState | None


class VendorThresholdOut(Schema):
    # A setting of `vendors/settings.py`: the amount, and the name of the
    # instructions it was read in.
    cents: int
    read_in: str


class VendorYearAssociationOut(Schema):
    association: AssociationRef
    # What the association paid the vendor in the year, by the day each
    # payment was made.
    paid_cents: int
    # Whether that is the year's threshold or more: a comparison of two
    # numbers. Null where the year has no threshold.
    reached: bool | None


class VendorYearOut(Schema):
    year: int
    # Null for a year the settings hold no threshold for.
    threshold: VendorThresholdOut | None
    # The associations that paid the vendor in the year, by name and then
    # id. Each is a payer of its own.
    associations: list[VendorYearAssociationOut]
    # The sum of those rows. It carries no verdict.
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
    # Null when the request names no day.
    standing: VendorStandingDetailOut | None
    # The one recorded last first.
    tax_forms: list[VendorTaxFormOut]
    # General liability first, then workers' compensation; in a kind, the
    # row recorded last first.
    insurance: list[VendorInsuranceOut]
    # What the company requires of every vendor now, whatever day is asked
    # about. Null where none was ever set.
    requirement: LiabilityRequirementOut | None
    # By license number, and in a number the row recorded last first.
    licenses: list[VendorLicenseOut]
    # Newest first; a calendar year in which no payment to the vendor is
    # dated is not listed.
    by_year: list[VendorYearOut]


@dataclass(frozen=True)
class VendorAssociationRow:
    """One vendor's bills in one association whose payment is dated in one
    calendar year, as the statement below returns them. The bills of an
    association that have no payment stand together in a row with no
    year."""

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
    # The calendar year of the day of payment; None for the bills that have
    # no payment. The last name, with a default, so that a row can be built
    # by the eleven names above.
    paid_year: int | None = None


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
# it has a bill in and each calendar year a payment of those bills is dated
# in, the bills with no payment in a row with no year. The totals, the
# table by association and the table of a year are sums of these rows, so
# the three are one moment of the database.
_PAID_YEAR = "EXTRACT(YEAR FROM p.paid_date)::int"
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
         WHERE {_PAID}), 0)::bigint,
       {_PAID_YEAR}
FROM vendor_bill b
JOIN association s ON s.id = b.association_id
LEFT JOIN vendor_bill_approval a ON a.bill_id = b.id
LEFT JOIN vendor_payment p ON p.bill_id = b.id
WHERE b.vendor_id = %s
GROUP BY s.id, s.name, {_PAID_YEAR}
ORDER BY s.name, s.id, {_PAID_YEAR}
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
    association it has a bill in and each year a payment of those bills is
    dated in, by the association's name and then id, and a row for each
    month it has a bill or a payment dated in, newest first."""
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


def _by_association(rows: Sequence[VendorAssociationRow]) -> list[VendorAssociationRow]:
    """One row for each association, in the order the associations first
    stand in: each figure is the sum of that figure over the association's
    rows, and the row has no year."""
    merged: dict[UUID, VendorAssociationRow] = {}
    for row in rows:
        so_far = merged.get(row.association_id)
        merged[row.association_id] = VendorAssociationRow(
            association_id=row.association_id,
            association_name=row.association_name,
            bill_count=row.bill_count + (so_far.bill_count if so_far else 0),
            billed_cents=row.billed_cents + (so_far.billed_cents if so_far else 0),
            paid_count=row.paid_count + (so_far.paid_count if so_far else 0),
            paid_cents=row.paid_cents + (so_far.paid_cents if so_far else 0),
            approved_count=row.approved_count
            + (so_far.approved_count if so_far else 0),
            approved_cents=row.approved_cents
            + (so_far.approved_cents if so_far else 0),
            open_count=row.open_count + (so_far.open_count if so_far else 0),
            open_cents=row.open_cents + (so_far.open_cents if so_far else 0),
            paid_days=row.paid_days + (so_far.paid_days if so_far else 0),
        )
    return list(merged.values())


def _by_year(rows: Sequence[VendorAssociationRow]) -> list[dict[str, Any]]:
    """The `by_year` of one vendor, newest first: for each calendar year a
    payment is dated in, what each association paid in it, in the order of
    the rows, held against the year's threshold, and the sum of those
    rows. Each association is a payer of its own, so the threshold is held
    for each and never for the sum. The thresholds are read from their
    module when this is asked."""
    thresholds = vendor_settings.REPORTING_THRESHOLDS
    years: dict[int, list[VendorAssociationRow]] = {}
    for row in rows:
        if row.paid_year is not None:
            years.setdefault(row.paid_year, []).append(row)
    by_year = []
    for year in sorted(years, reverse=True):
        threshold = thresholds.get(year)
        by_year.append(
            {
                "year": year,
                "threshold": (
                    None
                    if threshold is None
                    else {"cents": threshold.cents, "read_in": threshold.read_in}
                ),
                "associations": [
                    {
                        "association": {
                            "id": row.association_id,
                            "name": row.association_name,
                        },
                        "paid_cents": row.paid_cents,
                        "reached": (
                            None
                            if threshold is None
                            else row.paid_cents >= threshold.cents
                        ),
                    }
                    for row in years[year]
                ],
                "paid_cents": sum(row.paid_cents for row in years[year]),
            }
        )
    return by_year


def build_vendor_figures(rows: VendorFigureRows) -> dict[str, Any]:
    """The `totals`, `by_association`, `by_month` and `by_year` of one
    vendor.

    Every figure of `totals` is a sum over the rows by association, and its
    days to pay are over all the paid bills together: not an average of the
    associations' figures. An association's row is the sum of its rows by
    year, and a year's table is the rows of that year: one reading. Raises
    FigureTooLarge if any figure, a total included, is above
    MAX_SAFE_CENTS.
    """
    by_association = _by_association(rows.by_association)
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
        "by_year": _by_year(rows.by_association),
    }
    if largest_magnitude(body) > MAX_SAFE_CENTS:
        raise FigureTooLarge
    return body


@dataclass(frozen=True)
class CertificateRow:
    """One certificate with what stands on it, as the statement below
    returns it. The last five are None where it has no detail."""

    id: UUID
    kind: str
    carrier: str
    policy_number: str
    expires_on: datetime.date
    begins_on: datetime.date | None
    each_occurrence_cents: int | None
    total_cents: int | None
    insured_name: str | None
    also_insured: list[str] | None


@dataclass(frozen=True)
class VendorRecordRows:
    """What is on file for one vendor, as the statement below returns it,
    in no order: its tax forms as (id, received on, classification), its
    certificates and its licenses as (id, license number, issued by,
    expires on); and what the company requires, or None."""

    tax_forms: Sequence[tuple[UUID, datetime.date, str]]
    certificates: Sequence[CertificateRow]
    licenses: Sequence[tuple[UUID, str, str, datetime.date]]
    requirement: Requirement | None


# One statement gives every record of the vendor, whatever their number,
# and what the company requires: the rows of the three tables, one after
# another, a certificate with its detail where it has one, and then the
# requirement that stands. Which row stands, and the order they are shown
# in, is worked out from the ids. The requirement's part holds whether a
# certificate is asked as a text, `true` or `false`, and its two amounts in
# the columns of a certificate's.
_RECORDS_SQL = f"""
SELECT 'tax_form', id, tax_classification, NULL::text, NULL::text, received_on,
       NULL::date, NULL::bigint, NULL::bigint, NULL::text, NULL::text[]
FROM vendor_tax_form
WHERE vendor_id = %s
UNION ALL
SELECT 'insurance', certificate.id, certificate.kind, certificate.carrier,
       certificate.policy_number, certificate.expires_on,
       detail.begins_on, detail.each_occurrence_cents, detail.total_cents,
       detail.insured_name, detail.also_insured
FROM vendor_insurance_certificate certificate
LEFT JOIN vendor_insurance_detail detail ON detail.certificate_id = certificate.id
WHERE certificate.vendor_id = %s
UNION ALL
SELECT 'license', id, license_number, issued_by, NULL::text, expires_on,
       NULL::date, NULL::bigint, NULL::bigint, NULL::text, NULL::text[]
FROM vendor_license
WHERE vendor_id = %s
UNION ALL
SELECT 'requirement', NULL::uuid, required.certificate_required::text,
       NULL::text, NULL::text, NULL::date, NULL::date,
       required.least_each_cents, required.least_total_cents,
       NULL::text, NULL::text[]
FROM ({standing.REQUIREMENT_SQL}) required
"""


def vendor_record_rows(vendor_id: UUID) -> VendorRecordRows:
    """Run the one statement of one vendor's records."""
    tax_forms = []
    certificates = []
    licenses = []
    requirement = None
    with connection.cursor() as cursor:
        cursor.execute(_RECORDS_SQL, [vendor_id, vendor_id, vendor_id])
        for record, row_id, first, second, third, day, *detail in cursor.fetchall():
            if record == "tax_form":
                tax_forms.append((row_id, day, first))
            elif record == "insurance":
                certificates.append(
                    CertificateRow(row_id, first, second, third, day, *detail)
                )
            elif record == "license":
                licenses.append((row_id, first, second, day))
            else:
                _, least_each_cents, least_total_cents, _, _ = detail
                requirement = Requirement(
                    certificate_required=first == "true",
                    least_each_cents=least_each_cents,
                    least_total_cents=least_total_cents,
                )
    return VendorRecordRows(tax_forms, certificates, licenses, requirement)


def build_vendor_records(
    rows: VendorRecordRows, vendor_name: str, on: datetime.date | None
) -> dict[str, Any]:
    """The `standing`, `tax_forms`, `insurance`, `requirement` and
    `licenses` of one vendor, whose name is held against the one each
    certificate gives. Which row stands and each row's state are asked of
    `vendors/standing.py`, and the standing is worked out from these same
    rows. Without `on` the standing is null, and so is the state of a
    certificate and of a license; a tax form's state needs no day."""
    # The row recorded last has the greatest id: newest first, and then by
    # what groups the rows, which keeps the newest first inside a group.
    forms = sorted(rows.tax_forms, key=lambda row: row[0], reverse=True)
    certificates = sorted(rows.certificates, key=lambda row: row.id, reverse=True)
    certificates.sort(key=lambda row: INSURANCE_KINDS.index(row.kind))
    licenses = sorted(rows.licenses, key=lambda row: row[0], reverse=True)
    licenses.sort(key=lambda row: row[1])
    standing_forms = standing.standing_rows((row[0], None) for row in forms)
    standing_cover = standing.standing_rows((row.id, row.kind) for row in certificates)
    standing_licenses = standing.standing_rows((row[0], row[1]) for row in licenses)

    def state(row_id: UUID, stands: bool, expires_on: datetime.date) -> str | None:
        if on is None:
            return None
        return standing.record_state(expires_on, stands, on)

    vendor_standing = None
    if on is not None:
        facts = standing.facts_of_rows(
            len(forms),
            [
                CertificateFacts(
                    id=row.id,
                    kind=row.kind,
                    expires_on=row.expires_on,
                    each_occurrence_cents=row.each_occurrence_cents,
                    total_cents=row.total_cents,
                )
                for row in certificates
            ],
            [(row[0], row[1], row[3]) for row in licenses],
            rows.requirement,
        )
        vendor_standing = {
            **standing_out(facts, on),
            "on": on,
            "tax_form_on_file": facts.tax_form_on_file,
            "insured_through": facts.insured_through,
            "licensed_through": facts.licensed_through,
            "insurance_missing": facts.insurance_missing,
            "insurance_below": facts.insurance_below,
        }
    return {
        "standing": vendor_standing,
        "tax_forms": [
            {
                "id": row_id,
                "received_on": received_on,
                "tax_classification": classification,
                "state": standing.tax_form_state(standing_forms.get(None) == row_id),
            }
            for row_id, received_on, classification in forms
        ],
        "insurance": [
            {
                "id": row.id,
                "kind": row.kind,
                "carrier": row.carrier,
                "policy_number": row.policy_number,
                "expires_on": row.expires_on,
                "begins_on": row.begins_on,
                "each_occurrence_cents": row.each_occurrence_cents,
                "total_cents": row.total_cents,
                "insured_name": row.insured_name,
                "also_insured": row.also_insured or [],
                "name_differs": (
                    row.insured_name is not None
                    and not same_name(row.insured_name, vendor_name)
                ),
                "state": state(
                    row.id, standing_cover.get(row.kind) == row.id, row.expires_on
                ),
            }
            for row in certificates
        ],
        "requirement": (
            None
            if rows.requirement is None
            else {
                "certificate_required": rows.requirement.certificate_required,
                "least_each_cents": rows.requirement.least_each_cents,
                "least_total_cents": rows.requirement.least_total_cents,
            }
        ),
        "licenses": [
            {
                "id": row_id,
                "license_number": number,
                "issued_by": issued_by,
                "expires_on": expires_on,
                "state": state(
                    row_id, standing_licenses.get(number) == row_id, expires_on
                ),
            }
            for row_id, number, issued_by, expires_on in licenses
        ],
    }


@router.get(
    "/vendors/{vendor_id}",
    auth=StaffSessionAuth(),
    response={200: VendorDetailOut, 404: DetailOut, 500: DetailOut},
)
def vendor_detail(
    request: StaffRequest, vendor_id: UUID, params: Query[VendorDetailParams]
) -> Status[dict[str, Any]]:
    """One vendor of the company: who it is, its eleven figures, five of
    them for each association it has a bill in, what it was billed and
    paid month by month, what is on file for it and what the company
    requires, and what each association paid it in each calendar year
    against that year's threshold. With
    `on`, its standing on that day and the state of each certificate and
    license."""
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
    records = build_vendor_records(
        vendor_record_rows(vendor_id), vendor["name"], params.on
    )
    return Status(200, {**vendor, **figures, **records})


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
        after = AFTER_CURSOR_SQL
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
