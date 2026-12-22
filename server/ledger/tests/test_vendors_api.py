"""The vendor endpoints (docs/specs/m3-3-vendor-page.md, VP-1 to VP-5): the
company's vendors with what each was billed, one vendor's figures by
association and by month, and one vendor's bills in every association.
"""

import base64
import json
from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any
from uuid import UUID

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.tests.world import ROLES, World, table_counts
from conftest import ApiClient, TwoCompanies, executed
from ledger import vendors_api
from ledger.api import MAX_SAFE_CENTS, FigureTooLarge
from ledger.tests.books import Books, books_of, new_association, set_up_payload
from ledger.tests.documents import invoice_payload
from ledger.tests.payments import approve, pay_bill, raw_vendor_payment
from ledger.vendors_api import (
    VendorAssociationRow,
    VendorFigureRows,
    VendorListRow,
    VendorMonthRow,
    build_vendor_figures,
    days_to_pay,
)
from tenancy.context import set_company

MISSING = UUID("01960000-0000-7000-8000-00000000dead")
# An id below every id the database makes.
LOWEST = UUID("00000000-0000-7000-8000-000000000000")
NOT_FOUND = {"detail": "not found"}
TOO_LARGE = {"detail": "figure too large"}
LIST_URL = "/api/vendors"
# The trades whose expense accounts are in the reserve fund.
RESERVE_TRADES = ("roofing", "painting", "paving")


def _url(vendor_id: UUID | str) -> str:
    return f"/api/vendors/{vendor_id}"


def _bills_url(vendor_id: UUID | str) -> str:
    return f"/api/vendors/{vendor_id}/bills"


def _get(client: ApiClient, url: str, **query: Any) -> Any:
    response = client.get(url, query)
    assert response.status_code == 200, response.content
    return response.json()


def _cursor(value: Any) -> str:
    """A cursor as the endpoints write one: unpadded base64url of compact
    JSON."""
    raw = json.dumps(value, separators=(",", ":"))
    return base64.urlsafe_b64encode(raw.encode()).rstrip(b"=").decode()


def _vendor(world: World, name: str, trade: str = "plumbing", **more: Any) -> UUID:
    """A vendor of the company with that name, made by the command."""
    result = executed(
        "create_vendor", {"name": name, "trade": trade, **more}, world.admin
    )
    return UUID(result["vendor_id"])


def _books(world: World, name: str) -> Books:
    """A new association with that name and a ledger for 2025 that holds
    cash enough in both funds for every payment of a test."""
    association_id = new_association(world.admin, name)
    executed(
        "set_up_ledger",
        set_up_payload(association_id, "2025-01", 50_000_000, 50_000_000),
        world.admin,
    )
    return books_of(association_id)


@dataclass(frozen=True)
class Recorded:
    """One bill as a test recorded it, with its approval and its payment
    where it has them."""

    bill_id: UUID
    association_id: UUID
    association_name: str
    invoice_number: str
    description: str
    amount_cents: int
    invoice_date: str
    fund: str
    approved_on: str | None
    paid_date: str | None

    @property
    def status(self) -> str:
        if self.paid_date is not None:
            return "paid"
        return "open" if self.approved_on is None else "approved"

    @property
    def days(self) -> int:
        """The whole days from the invoice date to the paid date."""
        assert self.paid_date is not None
        paid = date.fromisoformat(self.paid_date)
        return (paid - date.fromisoformat(self.invoice_date)).days


def _record(
    world: World,
    books: Books,
    association_name: str,
    vendor_id: UUID,
    amount_cents: int,
    invoice_date: str,
    approved_on: str | None = None,
    paid_date: str | None = None,
    trade: str = "plumbing",
) -> Recorded:
    """Record a bill coded to the expense account of `trade`, approve it as
    the manager when `approved_on` is given and pay it as the accountant
    when `paid_date` is, all through the commands."""
    number = world.number()
    invoice_number, description = f"VP-{number:04d}", f"Work order {number}"
    bill_id = UUID(
        executed(
            "record_vendor_invoice",
            invoice_payload(
                books,
                vendor_id,
                f"expense_{trade}",
                invoice_date,
                amount_cents,
                invoice_number=invoice_number,
                description=description,
            ),
            world.admin,
        )["bill_id"]
    )
    if approved_on is not None:
        approve(world.actors["manager"], bill_id, approved_on)
    if paid_date is not None:
        assert approved_on is not None, "a command pays an approved bill only"
        pay_bill(world.actors["accountant"], bill_id, paid_date, amount_cents)
    return Recorded(
        bill_id=bill_id,
        association_id=books.association_id,
        association_name=association_name,
        invoice_number=invoice_number,
        description=description,
        amount_cents=amount_cents,
        invoice_date=invoice_date,
        fund="reserve" if trade in RESERVE_TRADES else "operating",
        approved_on=approved_on,
        paid_date=paid_date,
    )


def _half_up(days: list[int]) -> int | None:
    """The average of `days` rounded to a whole day, a half going up, worked
    out with decimals and not as the product does; None for none."""
    if not days:
        return None
    average = Decimal(sum(days)) / Decimal(len(days))
    return int(average.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _cents(bills: list[Recorded], *statuses: str) -> int:
    return sum(bill.amount_cents for bill in bills if bill.status in statuses)


def _count(bills: list[Recorded], *statuses: str) -> int:
    return sum(1 for bill in bills if bill.status in statuses)


def _expected_totals(bills: list[Recorded]) -> dict[str, Any]:
    """The eleven figures of a vendor, from what was recorded."""
    return {
        "bill_count": len(bills),
        "billed_cents": sum(bill.amount_cents for bill in bills),
        "paid_count": _count(bills, "paid"),
        "paid_cents": _cents(bills, "paid"),
        "approved_count": _count(bills, "approved"),
        "approved_cents": _cents(bills, "approved"),
        "open_count": _count(bills, "open"),
        "open_cents": _cents(bills, "open"),
        "waiting_count": _count(bills, "approved", "open"),
        "waiting_cents": _cents(bills, "approved", "open"),
        "days_to_pay": _half_up([bill.days for bill in bills if bill.status == "paid"]),
    }


def _expected_by_association(bills: list[Recorded]) -> list[dict[str, Any]]:
    """The five figures of each association, in the order of the names."""
    names = {bill.association_name: bill.association_id for bill in bills}
    rows = []
    for name in sorted(names):
        own = [bill for bill in bills if bill.association_name == name]
        rows.append(
            {
                "association": {"id": str(names[name]), "name": name},
                "bill_count": len(own),
                "billed_cents": sum(bill.amount_cents for bill in own),
                "paid_cents": _cents(own, "paid"),
                "waiting_cents": _cents(own, "approved", "open"),
                "days_to_pay": _half_up(
                    [bill.days for bill in own if bill.status == "paid"]
                ),
            }
        )
    return rows


def _expected_by_month(bills: list[Recorded]) -> list[dict[str, Any]]:
    """What was billed and what was paid in each month, newest first."""
    billed: dict[str, int] = defaultdict(int)
    paid: dict[str, int] = defaultdict(int)
    for bill in bills:
        billed[bill.invoice_date[:7]] += bill.amount_cents
        if bill.paid_date is not None:
            paid[bill.paid_date[:7]] += bill.amount_cents
    return [
        {"month": month, "billed_cents": billed[month], "paid_cents": paid[month]}
        for month in sorted({*billed, *paid}, reverse=True)
    ]


def _expected_bill(bill: Recorded) -> dict[str, Any]:
    """A bill as the vendor's bills list it."""
    return {
        "id": str(bill.bill_id),
        "association": {
            "id": str(bill.association_id),
            "name": bill.association_name,
        },
        "invoice_number": bill.invoice_number,
        "invoice_date": bill.invoice_date,
        "description": bill.description,
        "amount_cents": bill.amount_cents,
        "fund": bill.fund,
        "status": bill.status,
        "approved_on": bill.approved_on,
        "paid_date": bill.paid_date,
    }


def _newest_first(bills: list[Recorded]) -> list[Recorded]:
    """By invoice date and then id, both descending."""
    return sorted(
        bills, key=lambda bill: (bill.invoice_date, bill.bill_id), reverse=True
    )


@dataclass(frozen=True)
class Billed:
    """One vendor billed in two associations, with bills in each of the
    three states in both, and everything recorded for it."""

    vendor_id: UUID
    maple: Books
    aspen: Books
    bills: list[Recorded]


MAPLE, ASPEN = "Maple Court", "Aspen Ridge"


def _billed(world: World) -> Billed:
    """A vendor with four bills in Maple Court and four in Aspen Ridge.

    Maple Court is made first, so the order of the associations' names is
    not the order of their ids. Another vendor has a bill in each of the
    two, and the fixture's vendor its own: none of them is this vendor's.
    """
    maple, aspen = _books(world, MAPLE), _books(world, ASPEN)
    vendor_id = _vendor(
        world, "Figures Plumbing", email="office@figures.example.com", phone="555-0100"
    )
    other = _vendor(world, "Another Plumber")
    _record(
        world, maple, MAPLE, other, 99_999, "2025-03-10", "2025-03-11", "2025-03-12"
    )
    _record(world, aspen, ASPEN, other, 88_888, "2025-03-10")
    bills = [
        # Maple Court: open, approved, and two paid after 3 and 5 days.
        _record(world, maple, MAPLE, vendor_id, 4_100, "2025-03-12"),
        _record(world, maple, MAPLE, vendor_id, 12_500, "2025-03-10", "2025-03-11"),
        _record(
            world,
            maple,
            MAPLE,
            vendor_id,
            30_000,
            "2025-02-01",
            "2025-02-02",
            "2025-02-04",
        ),
        _record(
            world,
            maple,
            MAPLE,
            vendor_id,
            700,
            "2025-01-15",
            "2025-01-16",
            "2025-01-20",
        ),
        # Aspen Ridge: open, two approved, one of them dated as a bill of
        # Maple Court is, and one paid from the reserve fund after 15 days,
        # in the month after its invoice.
        _record(world, aspen, ASPEN, vendor_id, 900, "2025-04-02"),
        _record(world, aspen, ASPEN, vendor_id, 2_000, "2025-04-01", "2025-04-01"),
        _record(world, aspen, ASPEN, vendor_id, 6_000, "2025-03-10", "2025-03-15"),
        _record(
            world,
            aspen,
            ASPEN,
            vendor_id,
            50_000,
            "2025-03-28",
            "2025-03-29",
            "2025-04-12",
            trade="roofing",
        ),
    ]
    return Billed(vendor_id, maple, aspen, bills)


# --- VP-1: the figures -----------------------------------------------------------


@pytest.mark.django_db
def test_a_vendors_figures_are_those_of_its_bills(world: World) -> None:
    """protects=the eleven figures of a vendor, and the five of each
    association it has a bill in, are what its bills, approvals and payments
    come to;
    fails_when=a figure differs from the one worked out here from what was
    recorded, a bill of another vendor is counted, the associations are not
    in the order of their names, billed is not paid plus waiting, or a total
    is not the sum of the rows by association;
    no_claim=one vendor, eight bills in two associations of one company,
    built by commands.
    """
    billed = _billed(world)

    body = _get(world.client("read_only"), _url(billed.vendor_id))

    assert set(body) == {
        "id",
        "name",
        "trade",
        "email",
        "phone",
        "is_active",
        "totals",
        "by_association",
        "by_month",
        "standing",
        "tax_forms",
        "insurance",
        "requirement",
        "licenses",
        "by_year",
    }
    assert (body["id"], body["name"], body["trade"]) == (
        str(billed.vendor_id),
        "Figures Plumbing",
        "plumbing",
    )
    assert (body["email"], body["phone"], body["is_active"]) == (
        "office@figures.example.com",
        "555-0100",
        True,
    )
    totals = body["totals"]
    assert totals == _expected_totals(billed.bills)
    # The same figures, written out: eight bills of 106,200 cents, three
    # paid, three approved, two open, and (3 + 5 + 15) / 3 days, which is
    # 7.67 and rounds to 8.
    assert totals == {
        "bill_count": 8,
        "billed_cents": 106_200,
        "paid_count": 3,
        "paid_cents": 80_700,
        "approved_count": 3,
        "approved_cents": 20_500,
        "open_count": 2,
        "open_cents": 5_000,
        "waiting_count": 5,
        "waiting_cents": 25_500,
        "days_to_pay": 8,
    }
    assert totals["billed_cents"] == totals["paid_cents"] + totals["waiting_cents"]
    assert totals["bill_count"] == totals["paid_count"] + totals["waiting_count"]

    rows = body["by_association"]
    assert rows == _expected_by_association(billed.bills)
    # Aspen Ridge was made second and comes first: the order is the names'.
    assert [row["association"]["name"] for row in rows] == [ASPEN, MAPLE]
    assert [row["days_to_pay"] for row in rows] == [15, 4]
    # The vendor's days are over all its paid bills, and not the average of
    # the two associations' figures, which would be 10.
    assert totals["days_to_pay"] != _half_up([row["days_to_pay"] for row in rows])
    for row in rows:
        assert row["billed_cents"] == row["paid_cents"] + row["waiting_cents"]
    for field in ("bill_count", "billed_cents", "paid_cents", "waiting_cents"):
        assert totals[field] == sum(row[field] for row in rows), field

    assert body["by_month"] == _expected_by_month(billed.bills)

    # A vendor with no email and no phone has null for each, and one with
    # no bill has zeros, no days, no association and no month.
    set_company(world.company.id)
    bare = _vendor(world, "No Bill Yet", "paving")
    empty = _get(world.client("admin"), _url(bare))
    assert (empty["email"], empty["phone"], empty["trade"]) == (None, None, "paving")
    assert empty["totals"] == _expected_totals([])
    assert empty["totals"]["days_to_pay"] is None
    assert (empty["by_association"], empty["by_month"]) == ([], [])


@pytest.mark.django_db
def test_days_to_pay_is_the_average_rounded_a_half_up(world: World) -> None:
    """protects=days to pay is the average of the whole days from invoice to
    payment over the paid bills, a half going up, and null with none;
    fails_when=a vendor with no paid bill has a figure, bills of 1 and 2 days
    give other than 2, a bill paid on its invoice's day other than 0, or a
    vendor with 1 and 1 days in one association and 2 in another has other
    than 1, 2 and, for itself, 1;
    no_claim=four vendors of a few bills each; unpaid bills beside the paid
    ones take no part.
    """
    first, second = _books(world, "Cedar Homes"), _books(world, "Dune Villas")

    def paid(books: Books, name: str, vendor_id: UUID, invoiced: str, on: str) -> None:
        _record(world, books, name, vendor_id, 1_000, invoiced, invoiced, on)

    # No paid bill: one open and one approved.
    unpaid = _vendor(world, "Unpaid Electric")
    _record(world, first, "Cedar Homes", unpaid, 1_000, "2025-03-01")
    _record(world, first, "Cedar Homes", unpaid, 1_000, "2025-03-01", "2025-03-09")
    # 1 day and 2 days: 1.5, which rounds to 2.
    half = _vendor(world, "Half Day Electric")
    paid(first, "Cedar Homes", half, "2025-03-01", "2025-03-02")
    paid(first, "Cedar Homes", half, "2025-03-01", "2025-03-03")
    # Paid on its invoice's day.
    same_day = _vendor(world, "Same Day Electric")
    paid(first, "Cedar Homes", same_day, "2025-03-05", "2025-03-05")
    _record(world, first, "Cedar Homes", same_day, 1_000, "2025-01-01")
    # 1 and 1 days in the first association and 2 in the second: 1.33.
    spread = _vendor(world, "Spread Electric")
    paid(first, "Cedar Homes", spread, "2025-03-01", "2025-03-02")
    paid(first, "Cedar Homes", spread, "2025-04-01", "2025-04-02")
    paid(second, "Dune Villas", spread, "2025-05-01", "2025-05-03")

    client = world.client("manager")

    def days(vendor_id: UUID) -> tuple[Any, list[Any]]:
        body = _get(client, _url(vendor_id))
        return (
            body["totals"]["days_to_pay"],
            [row["days_to_pay"] for row in body["by_association"]],
        )

    assert days(unpaid) == (None, [None])
    assert days(half) == (2, [2])
    assert days(same_day) == (0, [0])
    assert days(spread) == (1, [1, 2])


def test_the_rounding_of_days_to_pay() -> None:
    """protects=the average of the days is rounded to a whole day with a
    half going up, by whole numbers alone;
    fails_when=a half goes down or to the even number, an average below a
    half goes up, or no paid bill gives a number;
    no_claim=sums of 0 to 400 days over 1 to 12 bills, against decimals.
    """
    assert days_to_pay(0, 0) is None
    assert days_to_pay(3, 2) == 2
    assert days_to_pay(1, 2) == 1
    assert days_to_pay(5, 2) == 3
    assert days_to_pay(4, 3) == 1
    assert days_to_pay(5, 3) == 2
    assert days_to_pay(0, 4) == 0
    for count in range(1, 13):
        for total in range(401):
            exact = (Decimal(total) / Decimal(count)).quantize(
                Decimal(1), rounding=ROUND_HALF_UP
            )
            assert days_to_pay(total, count) == int(exact), (total, count)


@pytest.mark.django_db
def test_a_month_holds_what_was_billed_and_what_was_paid_in_it(world: World) -> None:
    """protects=the table by month puts a bill in the month of its invoice
    date and its payment in the month of its paid date, lists no month with
    neither, and is newest first;
    fails_when=a payment is counted in its bill's month, a month with no
    bill and no payment is listed, a month is missing or the order is not
    newest first;
    no_claim=one vendor, three bills in one association.
    """
    books = _books(world, "Elm Park")
    vendor_id = _vendor(world, "Monthly Pool Care", "pool")
    # Billed on the last day of January and paid on the first of March:
    # February has neither.
    _record(
        world,
        books,
        "Elm Park",
        vendor_id,
        7_000,
        "2025-01-31",
        "2025-02-28",
        "2025-03-01",
    )
    # Billed and paid in June, and one more bill of June that is not paid.
    _record(
        world,
        books,
        "Elm Park",
        vendor_id,
        900,
        "2025-06-02",
        "2025-06-03",
        "2025-06-30",
    )
    _record(world, books, "Elm Park", vendor_id, 50, "2025-06-30")

    body = _get(world.client("accountant"), _url(vendor_id))

    assert body["by_month"] == [
        {"month": "2025-06", "billed_cents": 950, "paid_cents": 900},
        {"month": "2025-03", "billed_cents": 0, "paid_cents": 7_000},
        {"month": "2025-01", "billed_cents": 7_000, "paid_cents": 0},
    ]
    # Over the months, what was billed and what was paid are the totals.
    totals = body["totals"]
    assert sum(row["billed_cents"] for row in body["by_month"]) == 7_950
    assert totals["billed_cents"] == 7_950
    assert sum(row["paid_cents"] for row in body["by_month"]) == totals["paid_cents"]


# --- VP-2: the list --------------------------------------------------------------


@pytest.mark.django_db
def test_vendors_are_listed_by_name_with_their_figures(world: World) -> None:
    """protects=the list holds every vendor of the company by name, each
    with its trade, whether it is active and what it was billed, paid and
    still waits for, a vendor with no bill among them with zeros;
    fails_when=a vendor is missing, the order is the order they were made
    in, a figure is another vendor's or is not what was recorded, or a
    vendor with no bill is left out or has a figure;
    no_claim=three vendors; the names are in one letter case, so the order
    does not depend on how the database compares cases.
    """
    books = _books(world, "Fern Hollow")
    # Made in this order, which is not the order of their names.
    zeta = _vendor(world, "Zeta Paving", "paving")
    beta = _vendor(world, "Beta Pool Care", "pool")
    _record(world, books, "Fern Hollow", beta, 1_000, "2025-03-03")
    _record(world, books, "Fern Hollow", beta, 2_000, "2025-03-02", "2025-03-04")
    _record(
        world,
        books,
        "Fern Hollow",
        beta,
        3_000,
        "2025-03-01",
        "2025-03-02",
        "2025-03-09",
    )
    executed("update_vendor", {"vendor_id": str(zeta), "is_active": False}, world.admin)

    body = _get(world.client("read_only"), LIST_URL)

    assert body == {
        "items": [
            {
                # The fixture's vendor, with its one bill, which is paid.
                "id": str(world.company.vendor_id),
                "name": "Alder Landscaping",
                "trade": "landscaping",
                "is_active": True,
                "bill_count": 1,
                "billed_cents": 12_500,
                "paid_cents": 12_500,
                "waiting_cents": 0,
                "standing": None,
            },
            {
                "id": str(beta),
                "name": "Beta Pool Care",
                "trade": "pool",
                "is_active": True,
                "bill_count": 3,
                "billed_cents": 6_000,
                "paid_cents": 3_000,
                "waiting_cents": 3_000,
                "standing": None,
            },
            {
                "id": str(zeta),
                "name": "Zeta Paving",
                "trade": "paving",
                "is_active": False,
                "bill_count": 0,
                "billed_cents": 0,
                "paid_cents": 0,
                "waiting_cents": 0,
                "standing": None,
            },
        ],
        "next_cursor": None,
    }


@pytest.mark.django_db
def test_vendors_are_found_by_a_part_of_the_name(world: World) -> None:
    """protects=`q` keeps the vendors whose name holds it, whatever the
    letter case, with its ends trimmed, and takes `%`, `_` and a backslash
    as themselves;
    fails_when=a search misses a name for its case, finds a name that does
    not hold the text, or one of the three characters stands for other
    characters;
    no_claim=seven names; the search is of the name alone.
    """
    names = [
        "Gonzalez, King and Dodson",
        "Davis, Moreno and Gonzalez",
        "100% Painting",
        "Under_Score Electric",
        "Back\\slash Plumbing",
        "Plain Roofing",
    ]
    for name in names:
        _vendor(world, name)
    client = world.client("read_only")

    def found(q: str) -> list[str]:
        body = _get(client, LIST_URL, q=q)
        assert body["next_cursor"] is None
        return [item["name"] for item in body["items"]]

    both = ["Davis, Moreno and Gonzalez", "Gonzalez, King and Dodson"]
    assert found("gonzalez") == both
    assert found("GONZALEZ") == both
    assert found("GoNz") == both
    assert found("king and") == ["Gonzalez, King and Dodson"]
    assert found(", ") == both
    # The ends are trimmed, and what is between them is kept.
    assert found("  alder  ") == ["Alder Landscaping"]
    assert found(" moreno and ") == ["Davis, Moreno and Gonzalez"]
    # Each of the three characters is itself.
    assert found("%") == ["100% Painting"]
    assert found("_") == ["Under_Score Electric"]
    assert found("\\") == ["Back\\slash Plumbing"]
    assert found("0% p") == ["100% Painting"]
    # As a pattern each of these would find a name: "Alder" has an l, a
    # letter and an e, and every name begins with something.
    assert found("l_e") == []
    assert found("a%") == []
    assert found("%a") == []
    assert found("\\s") == ["Back\\slash Plumbing"]
    assert found("\\\\") == []
    assert found("no such vendor") == []
    # 100 characters are a search, with spaces around them as well.
    assert found("x" * 100) == []
    assert found(f" {'x' * 100} ") == []
    # With no search, all seven are listed.
    assert len(_get(client, LIST_URL)["items"]) == 7


def _paged_vendors(world: World, count: int) -> list[str]:
    """Make `count` vendors, out of the order of their names, and return
    the names in order."""
    names = [f"Paged Vendor {number:03d}" for number in range(count)]
    # 37 is coprime with 120, so this visits every index once, shuffled.
    assert count == 120
    for step in range(count):
        _vendor(world, names[(step * 37) % count])
    return names


@pytest.mark.django_db
def test_vendors_are_paged_with_a_cursor(world: World) -> None:
    """protects=`limit` and `cursor` page through the vendors by name and
    then id, with no vendor twice and none left out, with a search as well;
    fails_when=a page repeats or skips a vendor, the last page has a cursor,
    the search is lost on the second page, or the cursor's id is not looked
    at;
    no_claim=121 vendors, 120 of them made here; names are unique in a
    company, so the id decides only where a cursor names one.
    """
    names = ["Alder Landscaping", *_paged_vendors(world, 120)]
    client = world.client("read_only")

    pages = []
    query: dict[str, Any] = {"limit": 50}
    for _ in range(3):
        pages.append(_get(client, LIST_URL, **query))
        query = {"limit": 50, "cursor": pages[-1]["next_cursor"]}
    assert [len(page["items"]) for page in pages] == [50, 50, 21]
    assert pages[2]["next_cursor"] is None
    listed = [item["name"] for page in pages for item in page["items"]]
    assert listed == names
    assert len({item["id"] for page in pages for item in page["items"]}) == 121
    # The default is 50, and 200 is one page of them all.
    assert len(_get(client, LIST_URL)["items"]) == 50
    everything = _get(client, LIST_URL, limit=200)
    assert [item["name"] for item in everything["items"]] == names
    assert everything["next_cursor"] is None
    # A full last page has no cursor: no empty page follows it.
    assert _get(client, LIST_URL, limit=121)["next_cursor"] is None
    assert _get(client, LIST_URL, limit=120)["next_cursor"] is not None

    # With a search, the cursor pages through what the search found: the
    # twenty vendors numbered 100 to 119.
    first = _get(client, LIST_URL, q="VENDOR 1", limit=15)
    rest = _get(client, LIST_URL, q="VENDOR 1", limit=15, cursor=first["next_cursor"])
    assert [item["name"] for item in first["items"] + rest["items"]] == names[101:]
    assert (len(first["items"]), rest["next_cursor"]) == (15, None)

    # A cursor is a place in the list, by name and then id. One that names
    # a vendor's name and a lower id stands before that vendor, and one
    # with the vendor's own id after it.
    target = pages[0]["items"][3]
    before = _get(
        client, LIST_URL, limit=1, cursor=_cursor([target["name"], str(LOWEST)])
    )
    assert [item["id"] for item in before["items"]] == [target["id"]]
    after = _get(
        client, LIST_URL, limit=1, cursor=_cursor([target["name"], target["id"]])
    )
    assert [item["id"] for item in after["items"]] == [pages[0]["items"][4]["id"]]
    # After the last name there is nothing.
    assert _get(client, LIST_URL, cursor=_cursor(["Zz", str(MISSING)])) == {
        "items": [],
        "next_cursor": None,
    }


def _vendor_statements(captured: CaptureQueriesContext) -> list[str]:
    """The statements of a request that name the vendors, their bills, the
    approvals or the payments: not the session's own."""
    return [
        query["sql"] for query in captured.captured_queries if "vendor" in query["sql"]
    ]


@pytest.mark.django_db
def test_a_page_of_vendors_is_read_by_one_statement(world: World) -> None:
    """protects=a page of the list is read by one statement, whatever the
    number of vendors or bills;
    fails_when=the list asks once per vendor, counts the vendors apart, or
    reads the bills apart;
    no_claim=3 vendors and then 120 more; how long the statement takes is
    not measured.
    """
    books = _books(world, "Glen Oaks")
    billed = _vendor(world, "Billed Janitorial", "janitorial")
    _vendor(world, "Idle Janitorial", "janitorial")
    _record(world, books, "Glen Oaks", billed, 5_000, "2025-03-01", "2025-03-02")
    client = world.client("admin")

    with CaptureQueriesContext(connection) as few:
        assert len(_get(client, LIST_URL)["items"]) == 3
    assert len(_vendor_statements(few)) == 1
    (statement,) = _vendor_statements(few)
    for table in ("vendor_bill", "vendor_bill_approval", "vendor_payment"):
        assert table in statement

    set_company(world.company.id)
    _paged_vendors(world, 120)
    client = world.client("admin")
    for query in ({}, {"limit": 200}, {"q": "paged", "limit": 7}):
        with CaptureQueriesContext(connection) as many:
            _get(client, LIST_URL, **query)
        assert len(_vendor_statements(many)) == 1, query


# --- VP-3: a vendor's bills ------------------------------------------------------


@pytest.mark.django_db
def test_a_vendors_bills_are_listed_across_associations(world: World) -> None:
    """protects=a vendor's bills come newest first across the associations,
    each with its association, its fund, its state and the days it was
    approved and paid, and each in the state the association's own bills
    page gives it;
    fails_when=a bill of the vendor is missing or one of another vendor is
    listed, the order is by association, a field differs from what was
    recorded, `status` keeps a bill of another state, or the two endpoints
    disagree on a bill's state;
    no_claim=nine bills in two associations, one of them paid by a row
    written around the commands.
    """
    billed = _billed(world)
    # A payment written around the commands, for a bill with no approval:
    # paid, and not open.
    raw = _record(world, billed.maple, MAPLE, billed.vendor_id, 300, "2025-05-20")
    raw_vendor_payment(billed.maple, raw.bill_id, billed.vendor_id, "2025-05-21", 300)
    raw = replace(raw, paid_date="2025-05-21")
    bills = _newest_first([*billed.bills, raw])
    client = world.client("read_only")

    body = _get(client, _bills_url(billed.vendor_id))

    assert body == {
        "items": [_expected_bill(bill) for bill in bills],
        "next_cursor": None,
    }
    # Two bills of one day in two associations: the larger id first.
    same_day = [item for item in body["items"] if item["invoice_date"] == "2025-03-10"]
    assert [item["association"]["name"] for item in same_day] == [ASPEN, MAPLE]
    assert {item["fund"] for item in body["items"]} == {"operating", "reserve"}
    assert (raw.status, raw.approved_on) == ("paid", None)

    # `status` keeps the bills of one state.
    for status in ("open", "approved", "paid"):
        kept = _get(client, _bills_url(billed.vendor_id), status=status)["items"]
        assert kept == [_expected_bill(bill) for bill in bills if bill.status == status]
        assert kept, status

    # For every bill, the state is the one the association's bills give it.
    by_association: dict[str, str] = {}
    for books in (billed.maple, billed.aspen):
        listed = _get(client, f"/api/associations/{books.association_id}/bills")
        assert listed["next_cursor"] is None
        for item in listed["items"]:
            if item["vendor"]["id"] == str(billed.vendor_id):
                by_association[item["id"]] = item["status"]
    assert by_association == {item["id"]: item["status"] for item in body["items"]}
    assert set(by_association.values()) == {"open", "approved", "paid"}
    # And the association's own filter keeps the same bills of the vendor.
    for status in ("open", "approved", "paid"):
        ours = {
            item["id"]
            for item in _get(client, _bills_url(billed.vendor_id), status=status)[
                "items"
            ]
        }
        theirs = set()
        for books in (billed.maple, billed.aspen):
            url = f"/api/associations/{books.association_id}/bills"
            theirs |= {
                item["id"]
                for item in _get(client, url, status=status)["items"]
                if item["vendor"]["id"] == str(billed.vendor_id)
            }
        assert ours == theirs, status


@pytest.mark.django_db
def test_a_vendors_bills_are_paged_with_a_cursor(world: World) -> None:
    """protects=`limit` and `cursor` page through a vendor's bills in order,
    invoice date descending and then id descending, with no bill twice and
    none left out, with a status as well;
    fails_when=a page repeats or skips a bill, a full last page is followed
    by an empty one, or the filter is lost on the second page;
    no_claim=eight bills on seven days.
    """
    billed = _billed(world)
    expected = [str(bill.bill_id) for bill in _newest_first(billed.bills)]
    client = world.client("accountant")
    url = _bills_url(billed.vendor_id)

    for limit in (1, 2, 3, 7, 8, 9, 200):
        seen: list[str] = []
        cursor: str | None = None
        pages = 0
        while True:
            query: dict[str, Any] = {"limit": limit}
            if cursor is not None:
                query["cursor"] = cursor
            body = _get(client, url, **query)
            pages += 1
            # Eight bills are at most eight pages: a cursor that led back to
            # a bill already listed would otherwise never run out.
            assert pages <= 8, limit
            assert 0 < len(body["items"]) <= limit
            seen += [item["id"] for item in body["items"]]
            cursor = body["next_cursor"]
            if cursor is None:
                break
        assert seen == expected, limit
        assert pages == -(-8 // limit), limit
    # The default is 50.
    assert len(_get(client, url)["items"]) == 8

    # With a status, the cursor pages through the filtered list.
    approved = [
        str(bill.bill_id)
        for bill in _newest_first(billed.bills)
        if bill.status == "approved"
    ]
    first = _get(client, url, status="approved", limit=2)
    rest = _get(client, url, status="approved", limit=2, cursor=first["next_cursor"])
    assert [item["id"] for item in first["items"] + rest["items"]] == approved
    assert (len(approved), rest["next_cursor"]) == (3, None)
    # A cursor of the right form is a place in the list, whether or not a
    # bill is there: everything dated before it follows.
    after = _get(client, url, cursor=_cursor(["2025-03-10", str(LOWEST)]))
    assert [item["id"] for item in after["items"]] == expected[6:]


# --- VP-4: fences ----------------------------------------------------------------


@pytest.mark.django_db
def test_vendor_endpoints_need_a_staff_session_and_no_role(
    world: World, api_client: ApiClient
) -> None:
    """protects=each of the three endpoints answers 401 with no session, and
    every staff role reads all three;
    fails_when=an endpoint answers a visitor who is not signed in, or
    refuses a read-only member;
    no_claim=the fixture's vendor and its one bill.
    """
    vendor_id = world.company.vendor_id
    for url in (LIST_URL, _url(vendor_id), _bills_url(vendor_id)):
        response = api_client.get(url)
        assert response.status_code == 401, url
        assert response.json() == {"detail": "Unauthorized"}

    for role in ROLES:
        client = world.client(role)
        listed = _get(client, LIST_URL)
        assert [item["id"] for item in listed["items"]] == [str(vendor_id)], role
        assert _get(client, _url(vendor_id))["totals"]["billed_cents"] == 12_500, role
        bills = _get(client, _bills_url(vendor_id))
        assert [item["id"] for item in bills["items"]] == [
            str(world.company.bill_id)
        ], role


@pytest.mark.django_db
def test_a_vendor_of_another_company_is_not_found(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=a vendor of another company is in no list and answers 404
    on its page and on its bills, as a vendor that does not exist does;
    fails_when=the list or a search shows another company's vendor, or
    either of the other two answers anything but 404 for its id, with or
    without a filter;
    no_claim=two companies, one vendor each.
    """
    theirs = two_companies.b.vendor_id
    client = world.client("read_only")

    for query in ({}, {"q": "birch"}, {"q": "landscaping"}, {"limit": 200}):
        items = _get(client, LIST_URL, **query)["items"]
        assert str(theirs) not in {item["id"] for item in items}, query
        assert "Birch Landscaping" not in {item["name"] for item in items}, query
    assert _get(client, LIST_URL, q="birch")["items"] == []

    for other in (theirs, MISSING):
        response = client.get(_url(other))
        assert response.status_code == 404, other
        assert response.json() == NOT_FOUND
        for query in ({}, {"status": "paid"}, {"limit": 1}):
            response = client.get(_bills_url(other), query)
            assert response.status_code == 404, (other, query)
            assert response.json() == NOT_FOUND

    # Company B's own member reads its vendor, and not company A's.
    b_client = ApiClient()
    assert b_client.login(two_companies.b.admin_email).status_code == 200
    assert [item["id"] for item in _get(b_client, LIST_URL)["items"]] == [str(theirs)]
    assert _get(b_client, _url(theirs))["name"] == "Birch Landscaping"
    assert b_client.get(_url(world.company.vendor_id)).status_code == 404


@pytest.mark.django_db
def test_vendor_endpoints_refuse_what_is_not_well_formed(world: World) -> None:
    """protects=a query or an id that is not well formed answers 422 and
    reads nothing;
    fails_when=a bad `status`, `limit` or `cursor`, a `q` that is empty or
    longer than 100 characters, or an id that is no id is answered with a
    list, a 404 or a 500;
    no_claim=the queries listed here.
    """
    vendor_id = world.company.vendor_id
    client = world.client("read_only")

    for query in (
        {"limit": 0},
        {"limit": 201},
        {"limit": -1},
        {"limit": "ten"},
        {"cursor": "not-a-cursor"},
        {"cursor": "%%%"},
        {"cursor": _cursor(["Alder Landscaping"])},
        {"cursor": _cursor(["Alder Landscaping", "not-an-id"])},
        {"cursor": _cursor(["Alder Landscaping", str(MISSING), "more"])},
        {"cursor": _cursor({"name": "Alder Landscaping"})},
        {"cursor": _cursor([7, str(MISSING)])},
        {"cursor": _cursor(["Alder\x00Landscaping", str(MISSING)])},
        {"q": ""},
        {"q": "   "},
        {"q": "x" * 101},
        {"q": f" {'x' * 101} "},
        {"q": "al\x00der"},
    ):
        response = client.get(LIST_URL, query)
        assert response.status_code == 422, query

    for query in (
        {"status": "overdue"},
        {"status": "Open"},
        {"status": ""},
        {"status": "open,paid"},
        {"limit": 0},
        {"limit": 201},
        {"limit": "ten"},
        {"cursor": "not-a-cursor"},
        {"cursor": _cursor(["not-a-date", str(MISSING)])},
        {"cursor": _cursor(["2025-03-10", "not-an-id"])},
        {"cursor": _cursor(["2025-03-10"])},
        {"cursor": _cursor([20250310, str(MISSING)])},
    ):
        response = client.get(_bills_url(vendor_id), query)
        assert response.status_code == 422, query

    assert client.get(_url("not-an-id")).status_code == 422
    assert client.get(_bills_url("not-an-id")).status_code == 422
    assert client.get(_bills_url("not-an-id"), {"status": "paid"}).status_code == 422


def _list_row(vendor_id: UUID, name: str, billed_cents: int) -> VendorListRow:
    return VendorListRow(
        id=vendor_id,
        name=name,
        trade="plumbing",
        is_active=True,
        bill_count=1,
        billed_cents=billed_cents,
        paid_cents=0,
        waiting_cents=billed_cents,
    )


def _association_row(number: int, billed_cents: int) -> VendorAssociationRow:
    """One paid bill of `billed_cents` in an association of its own."""
    return VendorAssociationRow(
        association_id=UUID(int=number),
        association_name=f"Association {number}",
        bill_count=1,
        billed_cents=billed_cents,
        paid_count=1,
        paid_cents=billed_cents,
        approved_count=0,
        approved_cents=0,
        open_count=0,
        open_cents=0,
        paid_days=3,
    )


@pytest.mark.django_db
def test_vendor_endpoints_answer_500_for_a_figure_too_large(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=the list and a vendor's page refuse to answer with a figure
    a browser would not read exactly: 500 `{"detail": "figure too large"}`;
    fails_when=a figure of 9,007,199,254,740,992 cents is sent, in a row or
    as a total of rows that are each within the limit, or the largest figure
    a browser reads exactly is refused;
    no_claim=no command can record such a sum, so the function that reads
    the rows is replaced, as for the trial balance.
    """
    vendor_id = world.company.vendor_id
    client = world.client("admin")
    rows: list[VendorListRow] = []
    monkeypatch.setattr(vendors_api, "vendor_list_rows", lambda *args: rows)

    # The largest figure a browser reads exactly is sent as it is.
    rows[:] = [_list_row(vendor_id, "At The Limit", MAX_SAFE_CENTS)]
    (item,) = _get(client, LIST_URL)["items"]
    assert (item["billed_cents"], item["waiting_cents"]) == (9007199254740991,) * 2
    # One cent more is not.
    rows[:] = [
        _list_row(vendor_id, "Within", 5),
        _list_row(MISSING, "Over The Limit", MAX_SAFE_CENTS + 1),
    ]
    response = client.get(LIST_URL)
    assert response.status_code == 500
    assert response.json() == TOO_LARGE
    # The figures are those of the page: the row past it, which only says
    # that another page exists, is not sent and is not looked at.
    body = _get(client, LIST_URL, limit=1)
    assert [item["name"] for item in body["items"]] == ["Within"]
    assert body["next_cursor"] is not None

    figures = VendorFigureRows(by_association=[], by_month=[])
    monkeypatch.setattr(vendors_api, "vendor_figure_rows", lambda vendor_id: figures)
    assert _get(client, _url(vendor_id))["totals"]["billed_cents"] == 0
    # Each row within the limit, and their total one cent over.
    figures = VendorFigureRows(
        by_association=[
            _association_row(1, 4503599627370496),
            _association_row(2, 4503599627370496),
        ],
        by_month=[],
    )
    response = client.get(_url(vendor_id))
    assert response.status_code == 500
    assert response.json() == TOO_LARGE
    # A month's figure one cent over.
    figures = VendorFigureRows(
        by_association=[_association_row(1, 100)],
        by_month=[VendorMonthRow("2025-01", 9007199254740992, 0)],
    )
    response = client.get(_url(vendor_id))
    assert response.status_code == 500
    assert response.json() == TOO_LARGE


def test_the_figures_builder_holds_every_figure_to_the_limit() -> None:
    """protects=the figures of a vendor are built from the rows by
    association alone, and no figure above what a browser reads exactly is
    built;
    fails_when=a total is not the sum of the rows, the days are averaged
    over the associations, a figure of 9,007,199,254,740,991 is refused or
    one a cent larger is let through;
    no_claim=rows written here, not read from a database.
    """
    limit = build_vendor_figures(
        VendorFigureRows(
            by_association=[_association_row(1, MAX_SAFE_CENTS)],
            by_month=[VendorMonthRow("2025-01", MAX_SAFE_CENTS, MAX_SAFE_CENTS)],
        )
    )
    assert limit["totals"]["billed_cents"] == 9007199254740991
    assert limit["by_association"][0]["paid_cents"] == 9007199254740991
    assert limit["by_month"][0]["billed_cents"] == 9007199254740991

    for rows in (
        VendorFigureRows([_association_row(1, MAX_SAFE_CENTS + 1)], []),
        VendorFigureRows(
            [_association_row(1, MAX_SAFE_CENTS), _association_row(2, 1)], []
        ),
        VendorFigureRows([], [VendorMonthRow("2025-01", 0, MAX_SAFE_CENTS + 1)]),
    ):
        with pytest.raises(FigureTooLarge):
            build_vendor_figures(rows)

    # Two associations: one paid bill after 1 day in the first, and three
    # after 9 days in all in the second, with an approved and an open bill.
    first = VendorAssociationRow(UUID(int=1), "First", 1, 100, 1, 100, 0, 0, 0, 0, 1)
    second = VendorAssociationRow(
        UUID(int=2), "Second", 5, 900, 3, 600, 1, 200, 1, 100, 9
    )
    built = build_vendor_figures(VendorFigureRows([first, second], []))
    assert built["totals"] == {
        "bill_count": 6,
        "billed_cents": 1_000,
        "paid_count": 4,
        "paid_cents": 700,
        "approved_count": 1,
        "approved_cents": 200,
        "open_count": 1,
        "open_cents": 100,
        "waiting_count": 2,
        "waiting_cents": 300,
        # 10 days over 4 paid bills: 2.5, which rounds to 3. The average of
        # the two associations' figures, 1 and 3, would be 2.
        "days_to_pay": 3,
    }
    assert [row["days_to_pay"] for row in built["by_association"]] == [1, 3]
    assert [row["waiting_cents"] for row in built["by_association"]] == [0, 300]
    assert built["by_month"] == []


# --- VP-5: nothing is written ----------------------------------------------------


@pytest.mark.django_db
def test_the_vendor_endpoints_change_nothing(world: World) -> None:
    """protects=reading the vendors writes no row, and each endpoint reads
    within the number of statements the spec gives it: one for the list, at
    most four for a vendor and at most two for its bills, whatever it has;
    fails_when=a read inserts, updates or deletes anything but the session,
    a table's row count moves, an endpoint asks once per bill, association
    or month, or accepts a POST;
    no_claim=a vendor of one bill and a vendor of eight bills in two
    associations and four months.
    """
    billed = _billed(world)
    small = world.company.vendor_id
    client = world.client("admin")
    set_company(world.company.id)
    counts = table_counts()

    def statements(url: str, **query: Any) -> int:
        with CaptureQueriesContext(connection) as captured:
            _get(client, url, **query)
        every = [entry["sql"] for entry in captured.captured_queries]
        changing = ("INSERT", "UPDATE", "DELETE", "TRUNCATE")
        written = [sql for sql in every if sql.lstrip().upper().startswith(changing)]
        # The session is the only thing a read may touch.
        assert all("django_session" in sql for sql in written), written
        return len(_vendor_statements(captured))

    assert statements(LIST_URL) == 1
    assert statements(LIST_URL, q="plumb", limit=1) == 1
    # A vendor: the same number of statements for one bill in one
    # association and one month as for eight bills in two and four.
    for_one = statements(_url(small))
    assert for_one <= 4
    assert statements(_url(billed.vendor_id)) == for_one
    # Its bills: one statement finds the vendor and one reads the page.
    assert statements(_bills_url(small)) <= 2
    assert statements(_bills_url(billed.vendor_id)) <= 2
    assert statements(_bills_url(billed.vendor_id), status="approved", limit=1) <= 2

    set_company(world.company.id)
    assert table_counts() == counts
    for url in (LIST_URL, _url(small), _bills_url(small)):
        assert client.post(url, {}).status_code == 405, url
