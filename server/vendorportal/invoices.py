"""The one reading of a vendor's own invoices: where each of its bills
stands with this management company, and three sums.

Every statement here runs inside the company's fence and names the vendor
it is handed, which the endpoint takes from the session and from nothing a
request says. A bill's state has one rule, `ledger/status.py`, and this
file reaches its joins, its fragments and `bill_status` on that module when
a reading is asked, and has no condition of its own; the days to pay are
`days_to_pay` of `ledger/vendors_api.py`, reached the same way.

The reading reads no `created_at`, no audit entry and no date of today, and
writes nothing. It sends two statements, whatever the page's length: one
for the sums and one for the page.

A page is ordered by the invoice's day and then by its number, by code
point, each the later first. The two name one bill of a vendor, so the
cursor holds them and no id of a row: an id carries the moment its row was
written.
"""

import base64
import binascii
import datetime
import json
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal
from uuid import UUID

from django.db import connection

from ledger import status as bill_rule
from ledger import vendors_api

# What a vendor is told of a bill's state: `received` for the rule's `open`.
InvoiceStatus = Literal["received", "approved", "paid"]
# What a page may be asked for: the bills that wait, those that are paid,
# or, with neither, all.
InvoiceFilter = Literal["waiting", "paid"]

_STATUS_WORD: dict[str, InvoiceStatus] = {
    "open": "received",
    "approved": "approved",
    "paid": "paid",
}

# The longest invoice number a bill can hold: the ledger's check on
# `vendor_bill.invoice_number`.
MAX_INVOICE_NUMBER_LENGTH = 100
# The database stores no text with this character.
NUL = "\x00"


# --- Cursors -------------------------------------------------------------------


def encode_cursor(*parts: str | int) -> str:
    """The unpadded base64url of the compact JSON array of `parts`: the
    place of the last row of a page in its list's order."""
    raw = json.dumps(list(parts), separators=(",", ":"))
    return base64.urlsafe_b64encode(raw.encode()).rstrip(b"=").decode()


def decode_cursor(cursor: str, kinds: Sequence[type]) -> list[Any]:
    """Reverse encode_cursor for an array whose items have the types
    `kinds`. Raises ValueError for anything it did not make."""
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        value = json.loads(base64.b64decode(padded, altchars=b"-_", validate=True))
    except (binascii.Error, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("cursor does not decode") from exc
    if (
        not isinstance(value, list)
        or len(value) != len(kinds)
        # A bool is an int to isinstance, and is no part of a cursor.
        or any(
            isinstance(item, bool) or not isinstance(item, kind)
            for item, kind in zip(value, kinds, strict=True)
        )
    ):
        raise ValueError("cursor is not one this list made")
    return value


@dataclass(frozen=True)
class Place:
    """Where a page ended: the last bill's invoice day and number."""

    invoice_date: datetime.date
    invoice_number: str


def cursor_of(place: Place) -> str:
    """The cursor that names a place. It holds a day and an invoice number
    and no id."""
    return encode_cursor(place.invoice_date.isoformat(), place.invoice_number)


def place_of(cursor: str) -> Place:
    """The place a cursor of this list names. Raises ValueError for anything
    the list did not make, and for a number the database could not take: one
    that holds a NUL character, one that does not encode as UTF-8, and one
    longer than an invoice number can be."""
    day, number = decode_cursor(cursor, (str, str))
    if NUL in number:
        raise ValueError("cursor holds a NUL character")
    try:
        number.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise ValueError("cursor does not encode") from exc
    if len(number) > MAX_INVOICE_NUMBER_LENGTH:
        raise ValueError("cursor is not one this list made")
    return Place(datetime.date.fromisoformat(day), number)


# --- The two statements ----------------------------------------------------------

_AFTER_SQL = (
    ' AND (b.invoice_date, b.invoice_number COLLATE "C") < (%s, %s COLLATE "C")'
)


def _filter_sql(status: InvoiceFilter | None) -> str:
    """The condition of a page's choice, from the rule's own fragments:
    the bills that wait, the bills the rule calls paid, or none for all."""
    if status == "waiting":
        return bill_rule.BILL_WAITING_SQL
    if status == "paid":
        return bill_rule.BILL_STATUS_SQL["paid"]
    return ""


def _items_sql(status: InvoiceFilter | None, after: bool) -> str:
    """The statement of a page: each bill of the vendor with its
    association's name, its approval and its payment, so a row is one moment
    of the database. Built when it is asked, from the rule's joins and
    fragments as they are then."""
    return f"""
SELECT s.name, b.invoice_number, b.invoice_date, b.amount_cents,
       a.id IS NOT NULL, a.approved_on, p.id IS NOT NULL,
       p.paid_date, p.method, p.check_number, p.reference
FROM vendor_bill b
JOIN association s ON s.id = b.association_id
{bill_rule.BILL_STATUS_JOINS}
WHERE b.vendor_id = %s{_filter_sql(status)}{_AFTER_SQL if after else ""}
ORDER BY b.invoice_date DESC, b.invoice_number COLLATE "C" DESC
LIMIT %s
"""


def _summary_sql() -> str:
    """The statement of the three sums: every bill of the vendor, counted
    and summed by the rule's own fragments, and the days from invoice to
    payment of the paid ones, added up."""

    def state(name: str) -> str:
        return f"TRUE{bill_rule.BILL_STATUS_SQL[name]}"

    return f"""
SELECT COUNT(*) FILTER (WHERE {state("open")}),
       COALESCE(SUM(b.amount_cents) FILTER (WHERE {state("open")}), 0)::bigint,
       COUNT(*) FILTER (WHERE {state("approved")}),
       COALESCE(SUM(b.amount_cents) FILTER (WHERE {state("approved")}), 0)::bigint,
       COUNT(*) FILTER (WHERE {state("paid")}),
       COALESCE(SUM(b.amount_cents) FILTER (WHERE {state("paid")}), 0)::bigint,
       COALESCE(SUM(p.paid_date - b.invoice_date) FILTER (
         WHERE {state("paid")}), 0)::bigint
FROM vendor_bill b
{bill_rule.BILL_STATUS_JOINS}
WHERE b.vendor_id = %s
"""


def _item(row: Sequence[Any]) -> dict[str, Any]:
    """One row of the page's statement as an item of the answer. It holds
    no id, no description, no fund, no account, no due day and nothing of a
    person."""
    (
        association_name,
        invoice_number,
        invoice_date,
        amount_cents,
        approved,
        approved_on,
        paid,
        paid_date,
        method,
        check_number,
        reference,
    ) = row
    payment = None
    if paid:
        payment = {
            "paid_date": paid_date,
            "method": method,
            "check_number": check_number,
            "reference": reference,
        }
    return {
        "association_name": association_name,
        "invoice_number": invoice_number,
        "invoice_date": invoice_date,
        "amount_cents": amount_cents,
        "status": _STATUS_WORD[bill_rule.bill_status(approved, paid)],
        "approved_on": approved_on,
        "payment": payment,
    }


def invoices(
    vendor_id: UUID,
    status: InvoiceFilter | None,
    after: Place | None,
    limit: int,
) -> tuple[dict[str, Any], Place | None]:
    """A page of one vendor's bills, with the sums of all of them: the
    answer's body without its cursor, and the place the page ended at where
    another page follows. `vendor_id` is the session's vendor.

    The sums and the page are two statements, so a bill approved between
    them shows in one and not yet in the other until the page is asked
    again.
    """
    with connection.cursor() as cursor:
        cursor.execute(_summary_sql(), [vendor_id])
        (
            received_count,
            received_cents,
            approved_count,
            approved_cents,
            paid_count,
            paid_cents,
            paid_days,
        ) = cursor.fetchone()
        params: list[Any] = [vendor_id]
        if after is not None:
            params += [after.invoice_date, after.invoice_number]
        # One row more than asked for: its presence means another page
        # exists.
        params.append(limit + 1)
        cursor.execute(_items_sql(status, after is not None), params)
        rows = cursor.fetchall()
    page = rows[:limit]
    next_place = Place(page[-1][2], page[-1][1]) if len(rows) > limit else None
    body = {
        "summary": {
            "received": {"count": received_count, "cents": received_cents},
            "approved": {"count": approved_count, "cents": approved_cents},
            "paid": {"count": paid_count, "cents": paid_cents},
            "days_to_pay": vendors_api.days_to_pay(paid_days, paid_count),
        },
        "items": [_item(row) for row in page],
    }
    return body, next_place
