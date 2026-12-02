"""The vendor's reading of its own invoices
(docs/specs/m3-5-a-vendors-own-view.md, acceptance criteria 9, 10 and 11):
`GET /api/vendor-portal/invoices` and `GET /api/vendor-portal/me`.

A vendor's session reads the bills of its own vendor in its own company and
nothing else, by the session's vendor and by no parameter. Every state and
every sum is held to what the staff's two readings of the same vendor give,
`GET /api/vendors/{vendor_id}/bills` and `GET /api/vendors/{vendor_id}`.

Every test here is rolled back. No token, link or password is printed: a
statement of a request is kept only with its literals taken out, since a
session's key is among them.
"""

import ast
import base64
import json
import re
from dataclasses import dataclass, replace
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.tests.world import World, build_world, fenced_tables, table_rows
from conftest import ApiClient, TwoCompanies, executed
from ledger.api import MAX_SAFE_CENTS
from ledger.tests.books import Books, books_of, new_association, set_up_payload
from ledger.tests.documents import invoice_payload, raw_bill
from ledger.tests.payments import (
    approve,
    insert_approval,
    pay_bill,
    raw_vendor_payment,
)
from tenancy.context import set_company
from vendorportal import api as vendor_api
from vendorportal import invoices as reading
from vendorportal.tests.support import VendorOf, new_vendor, run_sql, signed_up

REPO_ROOT = Path(__file__).resolve().parents[3]
URL = "/api/vendor-portal/invoices"
ME_URL = "/api/vendor-portal/me"
NO_STORE = "no-store"
TOO_LARGE = {"detail": "figure too large"}

# What an item, a payment, a sum, the three sums and a page hold, by the
# spec, written out.
ITEM_NAMES = {
    "association_name",
    "invoice_number",
    "invoice_date",
    "amount_cents",
    "status",
    "approved_on",
    "payment",
}
PAYMENT_NAMES = {"paid_date", "method", "check_number", "reference"}
COUNT_NAMES = {"count", "cents"}
SUMMARY_NAMES = {"received", "approved", "paid", "days_to_pay"}
PAGE_NAMES = {"summary", "items", "next_cursor"}

# What the staff's rule calls a state, and what a vendor is told: written
# here a second time, apart from the product's own table.
WORD_FOR_A_VENDOR = {"open": "received", "approved": "approved", "paid": "paid"}

CHANGING = ("INSERT", "UPDATE", "DELETE", "TRUNCATE")
UUID_SHAPE = re.compile(
    r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.IGNORECASE
)
# The column that holds the moment a row was written, and every way a
# statement of PostgreSQL reads the database's date or time.
CLOCK_WORDS = (
    "created_at",
    "now(",
    "current_date",
    "current_timestamp",
    "current_time",
    "statement_timestamp",
    "clock_timestamp",
    "localtimestamp",
    "localtime",
    "transaction_timestamp",
    "timeofday",
)
# And the ways a module of Python reads a clock.
PYTHON_CLOCK_WORDS = (
    "datetime.date.today",
    "timezone.now",
    "datetime.now",
    ".today(",
    "utcnow",
    "time.time",
)

MAPLE, ASPEN, CEDAR = "Maple Court", "Aspen Ridge", "Cedar Homes"
# The day stored as due for vendor one's first bill, and the day the rule
# assumes for its second, thirty days after its invoice's day: neither is
# an invoice's day, a day of approval or a day of payment of a test.
STORED_DUE_DAY = "2025-06-27"
ASSUMED_DUE_DAY = "2025-04-09"
# Made up here, for the manager who approves and the accountant who pays.
STAFF_NAMES = {"manager": "Marlow Quillfeather", "accountant": "Tamsin Underbough"}


# --- Small things ----------------------------------------------------------------


def _get(client: ApiClient, **query: Any) -> Any:
    """A page of the reading, which must be answered and marked not to be
    stored."""
    response = client.get(URL, query)
    assert response.status_code == 200, response.status_code
    assert NO_STORE in response.headers["Cache-Control"]
    return response.json()


def _b64(raw: str) -> str:
    """Text as a cursor carries it: unpadded base64url."""
    return base64.urlsafe_b64encode(raw.encode()).rstrip(b"=").decode()


def _cursor(value: Any) -> str:
    """A cursor as the reading writes one: the compact JSON of `value`."""
    return _b64(json.dumps(value, separators=(",", ":")))


def _decoded(cursor: str) -> Any:
    """What a cursor holds."""
    padded = cursor + "=" * (-len(cursor) % 4)
    return json.loads(base64.urlsafe_b64decode(padded))


def _masked(sql: str) -> str:
    """A statement with every literal taken out. A session's key and a
    password's hash are among the literals of a request's statements, and no
    failure of a test may show one."""
    return re.sub(r"'(?:[^']|'')*'", "'?'", sql)


def _statements(captured: CaptureQueriesContext) -> list[str]:
    """Every statement a request sent, in order, each without its literals."""
    return [_masked(entry["sql"]) for entry in captured.captured_queries]


def _naming_bills(statements: list[str]) -> list[str]:
    """The statements `vendorportal/invoices.py` sends: those that name
    `vendor_bill`."""
    return [sql for sql in statements if "vendor_bill" in sql]


def _kind(sql: str) -> str:
    """What a statement of a request is, in a word."""
    head = sql.lstrip().upper()
    if head.startswith("SAVEPOINT"):
        return "savepoint"
    if head.startswith("RELEASE SAVEPOINT"):
        return "release"
    if "vendor_bill" in sql and "COUNT(*) FILTER" in sql:
        return "the sums"
    if "vendor_bill" in sql and "ORDER BY" in sql:
        return "the page"
    if "django_session" in sql:
        return "the session"
    if "set_config" in sql:
        return "the fence"
    if "vendor_portal_user" in sql:
        return "the login"
    return "another"


def _schema() -> Any:
    """The generated schema, `web/openapi.json`, which `make types` writes
    and the gate holds to what the server exports."""
    return json.loads((REPO_ROOT / "web" / "openapi.json").read_bytes())


def _properties(schema: Any, name: str) -> set[str]:
    """The names a component of the generated schema holds, every one of
    which is always sent."""
    component = schema["components"]["schemas"][name]
    assert sorted(component["required"]) == sorted(component["properties"]), name
    return set(component["properties"])


def _half_up(days: list[int]) -> int | None:
    """The average of `days` rounded to a whole day, a half going up, worked
    out with decimals and not as the product does; None for none."""
    if not days:
        return None
    average = Decimal(sum(days)) / Decimal(len(days))
    return int(average.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _every_uuid(rows: dict[str, list[tuple[Any, ...]]]) -> set[UUID]:
    """Every id that stands in a row of `rows`."""
    return {
        value
        for table in rows.values()
        for row in table
        for value in row
        if isinstance(value, UUID)
    }


# --- Bills as a test records them ---------------------------------------------------


@dataclass(frozen=True)
class Paid:
    """How a test paid a bill."""

    day: str
    method: str
    check_number: int | None = None
    reference: str | None = None


@dataclass(frozen=True)
class Bill:
    """One bill as a test recorded it, with its approval and its payment
    where it has them."""

    bill_id: UUID
    association_name: str
    invoice_number: str
    invoice_date: str
    amount_cents: int
    description: str
    approved_on: str | None = None
    paid: Paid | None = None

    @property
    def status(self) -> str:
        """The state a vendor is told, worked out here from what the test
        did: paid with a payment, approved with an approval and none."""
        if self.paid is not None:
            return "paid"
        return "received" if self.approved_on is None else "approved"

    @property
    def days(self) -> int:
        """The whole days from the invoice's day to the day of payment."""
        assert self.paid is not None
        paid = date.fromisoformat(self.paid.day)
        return (paid - date.fromisoformat(self.invoice_date)).days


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


def _record(
    world: World,
    books: Books,
    association_name: str,
    vendor: VendorOf,
    invoice_number: str,
    amount_cents: int,
    invoice_date: str,
    approved_on: str | None = None,
    paid: Paid | None = None,
    role: str = "expense_plumbing",
) -> Bill:
    """Record a bill under that invoice number as the admin, approve it as
    the manager where `approved_on` is given and pay it as the accountant
    where `paid` is, all through the ledger's commands. Its description is
    one no answer to a vendor may hold."""
    description = f"Staff note {world.number()}, not for the vendor"
    bill_id = UUID(
        executed(
            "record_vendor_invoice",
            invoice_payload(
                books,
                vendor.vendor_id,
                role,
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
    if paid is not None:
        assert approved_on is not None, "a command pays an approved bill only"
        pay_bill(
            world.actors["accountant"],
            bill_id,
            paid.day,
            amount_cents,
            method=paid.method,
            check_number=paid.check_number,
            reference=paid.reference,
        )
    return Bill(
        bill_id=bill_id,
        association_name=association_name,
        invoice_number=invoice_number,
        invoice_date=invoice_date,
        amount_cents=amount_cents,
        description=description,
        approved_on=approved_on,
        paid=paid,
    )


def _paid_around_the_commands(
    books: Books, vendor: VendorOf, bill: Bill, day: str, check_number: int
) -> Bill:
    """Pay a bill that has no approval by a row written around the commands,
    by check: the rule calls it paid, and it has no day of approval."""
    assert bill.approved_on is None and bill.paid is None
    raw_vendor_payment(
        books,
        bill.bill_id,
        vendor.vendor_id,
        day,
        bill.amount_cents,
        check_number=check_number,
    )
    return replace(bill, paid=Paid(day, "check", check_number))


def _expected_item(bill: Bill) -> dict[str, Any]:
    """A bill as the reading gives it to its vendor."""
    payment = None
    if bill.paid is not None:
        payment = {
            "paid_date": bill.paid.day,
            "method": bill.paid.method,
            "check_number": bill.paid.check_number,
            "reference": bill.paid.reference,
        }
    return {
        "association_name": bill.association_name,
        "invoice_number": bill.invoice_number,
        "invoice_date": bill.invoice_date,
        "amount_cents": bill.amount_cents,
        "status": bill.status,
        "approved_on": bill.approved_on,
        "payment": payment,
    }


def _later_first(bills: tuple[Bill, ...]) -> list[Bill]:
    """By the invoice's day and then its number, by code point, each the
    later first: Python orders text by code point."""
    return sorted(
        bills, key=lambda bill: (bill.invoice_date, bill.invoice_number), reverse=True
    )


def _expected_summary(bills: tuple[Bill, ...]) -> dict[str, Any]:
    """The three sums and the days to pay, from what was recorded."""

    def of(status: str) -> dict[str, int]:
        own = [bill for bill in bills if bill.status == status]
        return {
            "count": len(own),
            "cents": sum(bill.amount_cents for bill in own),
        }

    return {
        "received": of("received"),
        "approved": of("approved"),
        "paid": of("paid"),
        "days_to_pay": _half_up([bill.days for bill in bills if bill.status == "paid"]),
    }


def _expected_page(bills: tuple[Bill, ...]) -> dict[str, Any]:
    """The one page of a vendor with fewer than fifty bills."""
    return {
        "summary": _expected_summary(bills),
        "items": [_expected_item(bill) for bill in _later_first(bills)],
        "next_cursor": None,
    }


# --- Two vendors of company A and one of company B -----------------------------------


@dataclass(frozen=True)
class Reader:
    """A vendor with a login: the world of its company, the client that is
    signed in as it, and its bills as the test recorded them."""

    world: World
    vendor: VendorOf
    client: ApiClient
    bills: tuple[Bill, ...]


@dataclass(frozen=True)
class Three:
    """Vendor one and vendor two of company A and vendor three of company
    B, with the books their bills stand in."""

    one: Reader
    two: Reader
    three: Reader
    maple: Books
    aspen: Books
    cedar: Books

    @property
    def readers(self) -> tuple[Reader, Reader, Reader]:
        return (self.one, self.two, self.three)


def _three_vendors(world: World, two_companies: TwoCompanies) -> Three:
    """The made-up world of criteria 9 and 10, written out.

    Company A: vendor one has eight bills, four in Maple Court and four in
    Aspen Ridge, two received, two approved and four paid, by check, by
    transfer, from the reserve fund and by a row written around the commands
    with no approval. Vendor two has three bills in Maple Court, one in each
    state. Company B: vendor three has four bills in Cedar Homes. Vendor two
    and vendor three use invoice numbers and invoice days of vendor one's,
    and vendor three has vendor one's own name and address, at the other
    company: only the amounts, the sums and the session tell them apart.
    Every amount is in exactly one vendor's bills.
    """
    maple, aspen = _books(world, MAPLE), _books(world, ASPEN)
    one = new_vendor(world, name="Quarry Lane Plumbing")
    two = new_vendor(world, name="Tern Street Electric")
    ones = (
        # Maple Court: received, approved, paid by check after 3 days and
        # paid by transfer after 4.
        _record(world, maple, MAPLE, one, "INV-0001", 4_100, "2025-03-12"),
        _record(
            world, maple, MAPLE, one, "INV-0002", 12_500, "2025-03-10", "2025-03-11"
        ),
        _record(
            world,
            maple,
            MAPLE,
            one,
            "INV-0003",
            30_000,
            "2025-02-01",
            "2025-02-02",
            Paid("2025-02-04", "check", check_number=4411),
        ),
        _record(
            world,
            maple,
            MAPLE,
            one,
            "INV-0004",
            700,
            "2025-01-15",
            "2025-01-16",
            Paid("2025-01-19", "ach", reference="TRF-ONE-0004"),
        ),
        # Aspen Ridge: received, approved on its invoice's day, paid from
        # the reserve fund after 15 days, and paid on its invoice's day by a
        # row written around the commands, with no approval.
        _record(world, aspen, ASPEN, one, "INV-0005", 900, "2025-04-02"),
        _record(
            world, aspen, ASPEN, one, "INV-0006", 2_000, "2025-04-01", "2025-04-01"
        ),
        _record(
            world,
            aspen,
            ASPEN,
            one,
            "INV-0007",
            50_000,
            "2025-03-28",
            "2025-03-29",
            Paid("2025-04-12", "check", check_number=4412),
            role="expense_roofing",
        ),
        _paid_around_the_commands(
            aspen,
            one,
            _record(world, aspen, ASPEN, one, "INV-0008", 300, "2025-05-20"),
            "2025-05-20",
            4413,
        ),
    )
    twos = (
        _record(world, maple, MAPLE, two, "INV-0001", 61_000, "2025-03-12"),
        _record(
            world, maple, MAPLE, two, "INV-0002", 73_000, "2025-03-09", "2025-03-10"
        ),
        _record(
            world,
            maple,
            MAPLE,
            two,
            "INV-0003",
            85_000,
            "2025-02-10",
            "2025-02-11",
            Paid("2025-02-17", "ach", reference="TRF-TWO-0003"),
        ),
    )
    # A due day of vendor one's first bill, which no answer to it may hold.
    executed(
        "record_vendor_bill_due_day",
        {"bill_id": str(ones[0].bill_id), "due_date": STORED_DUE_DAY},
        world.admin,
    )
    # The people who approve and pay have names, which no answer may hold.
    for role, name in STAFF_NAMES.items():
        executed(
            "set_staff_name",
            {"staff_user_id": str(world.staff_ids[role]), "name": name},
            world.admin,
        )

    other = build_world(two_companies.b)
    cedar = _books(other, CEDAR)
    three = new_vendor(other, email=one.email, name=one.name)
    threes = (
        _record(other, cedar, CEDAR, three, "INV-0001", 910_000, "2025-03-12"),
        _record(
            other, cedar, CEDAR, three, "INV-0002", 820_000, "2025-03-10", "2025-03-11"
        ),
        _record(
            other,
            cedar,
            CEDAR,
            three,
            "INV-0003",
            730_000,
            "2025-02-01",
            "2025-02-02",
            Paid("2025-02-03", "check", check_number=4411),
        ),
        _record(
            other,
            cedar,
            CEDAR,
            three,
            "INV-0009",
            640_000,
            "2025-01-10",
            "2025-01-10",
            Paid("2025-01-12", "ach", reference="TRF-THREE-0009"),
        ),
    )
    third = Reader(other, three, signed_up(other, three), threes)
    first = Reader(world, one, signed_up(world, one), ones)
    second = Reader(world, two, signed_up(world, two), twos)
    # Every amount stands in one vendor's bills and in no other's.
    amounts = [bill.amount_cents for bill in (*ones, *twos, *threes)]
    assert len(set(amounts)) == len(amounts) == 15
    return Three(first, second, third, maple, aspen, cedar)


# --- Criterion 9: its own bills and no other's ---------------------------------------


@pytest.mark.django_db
def test_each_vendor_reads_its_own_bills_and_no_others(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=criterion 9 and vendor portal rule 4: a vendor's session
    reads the bills of its own vendor in its own company and nothing else,
    by the session's vendor and by no parameter, and an item's association
    name is the association's;
    fails_when=a vendor's page or sums hold a bill of another vendor of its
    company or of a vendor of another company, miss one of its own, a sum
    counts another's bill, `vendor_id`, `vendor`, `company_id`, `company`
    or `association_id` in the address changes what is read, alone or with
    a status, or a bill reads under another association's name;
    no_claim=two vendors of company A and one of company B, fifteen bills;
    the three share invoice numbers and days, and vendor three has vendor
    one's name and address. Ninja ignores a parameter the schema does not
    name, so each such request is answered 200 with the session's own rows,
    and that is what is held; it is not answered 422.
    """
    made = _three_vendors(world, two_companies)
    one, two, three = made.readers

    plain = {id(reader): _get(reader.client) for reader in made.readers}
    for reader in made.readers:
        assert plain[id(reader)] == _expected_page(reader.bills)

    # The sums, written out: they tell the three apart.
    assert plain[id(one)]["summary"] == {
        "received": {"count": 2, "cents": 5_000},
        "approved": {"count": 2, "cents": 14_500},
        "paid": {"count": 4, "cents": 81_000},
        # 3, 4, 15 and 0 days: 5.5, and a half goes up.
        "days_to_pay": 6,
    }
    assert plain[id(two)]["summary"] == {
        "received": {"count": 1, "cents": 61_000},
        "approved": {"count": 1, "cents": 73_000},
        "paid": {"count": 1, "cents": 85_000},
        "days_to_pay": 7,
    }
    assert plain[id(three)]["summary"] == {
        "received": {"count": 1, "cents": 910_000},
        "approved": {"count": 1, "cents": 820_000},
        "paid": {"count": 2, "cents": 1_370_000},
        # 1 and 2 days: 1.5, and a half goes up.
        "days_to_pay": 2,
    }
    # Vendor one's bills stand in two associations, each under its own name,
    # the later invoice day first whatever the association.
    assert [
        (item["invoice_number"], item["association_name"])
        for item in plain[id(one)]["items"]
    ] == [
        ("INV-0008", ASPEN),
        ("INV-0005", ASPEN),
        ("INV-0006", ASPEN),
        ("INV-0007", ASPEN),
        ("INV-0001", MAPLE),
        ("INV-0002", MAPLE),
        ("INV-0003", MAPLE),
        ("INV-0004", MAPLE),
    ]
    assert {item["association_name"] for item in plain[id(two)]["items"]} == {MAPLE}
    assert {item["association_name"] for item in plain[id(three)]["items"]} == {CEDAR}

    for reader in made.readers:
        own = plain[id(reader)]
        for other in made.readers:
            if other is reader:
                continue
            # No amount of another's is among the items, under any choice.
            theirs = {bill.amount_cents for bill in other.bills}
            for query in ({}, {"status": "waiting"}, {"status": "paid"}):
                page = _get(reader.client, **query)
                assert theirs.isdisjoint(
                    item["amount_cents"] for item in page["items"]
                ), query
                assert page["summary"] == own["summary"]
            # And no parameter changes whose bills are read: each of these
            # names the other vendor, its company or one of its
            # associations, and is answered with the session's own rows.
            their_association = (
                made.cedar if other is three else made.maple
            ).association_id
            for strange in (
                {"vendor_id": str(other.vendor.vendor_id)},
                {"vendor": str(other.vendor.vendor_id)},
                {"vendor": other.vendor.name},
                {"company_id": str(other.world.company.id)},
                {"company": str(other.world.company.id)},
                {"association_id": str(their_association)},
                {
                    "vendor_id": str(other.vendor.vendor_id),
                    "company_id": str(other.world.company.id),
                },
            ):
                response = reader.client.get(URL, strange)
                assert response.status_code == 200, strange
                assert response.json() == own, strange
                with_a_status = reader.client.get(URL, {**strange, "status": "paid"})
                assert with_a_status.status_code == 200, strange
                assert with_a_status.json() == _get(reader.client, status="paid")


# --- Criterion 10: the states and the sums are the staff's ---------------------------


def _staff_states(staff: ApiClient, vendor_id: UUID) -> dict[str, str]:
    """The state the staff's bills endpoint gives each bill of a vendor, by
    its invoice number, which a vendor uses once."""
    response = staff.get(f"/api/vendors/{vendor_id}/bills", {"limit": 200})
    assert response.status_code == 200
    body = response.json()
    assert body["next_cursor"] is None
    states = {item["invoice_number"]: item["status"] for item in body["items"]}
    assert len(states) == len(body["items"])
    return states


def _staff_totals(staff: ApiClient, vendor_id: UUID) -> Any:
    """The figures the staff's reading of one vendor gives."""
    response = staff.get(f"/api/vendors/{vendor_id}")
    assert response.status_code == 200
    return response.json()["totals"]


@pytest.mark.django_db
def test_every_state_and_sum_is_the_one_the_staff_read(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=criterion 10 and vendor page rule 2: every item's state is
    the state the staff's bills endpoint gives the same bill, with
    `received` for `open`; `waiting` holds the bills of the first two states
    and `paid` those of the third; and the three sums and the days to pay
    are the figures the staff's reading of that vendor gives;
    fails_when=a bill reads to its vendor in another state than to the
    staff, an approved bill reads as received, `waiting` leaves out an
    approved or a received bill or holds a paid one, `paid` holds a bill
    that waits, a count or a sum differs from the staff's `open`, `approved`
    or `paid` figure, the days to pay differ from the staff's, an average of
    a half goes down, or a vendor with no paid bill is given a number;
    no_claim=four vendors in two companies, seventeen bills, one of them
    paid with no approval by a row written around the commands; the staff's
    two readings are asked as a read-only member of the vendor's company.
    """
    made = _three_vendors(world, two_companies)
    # A fourth vendor, of company A, none of whose bills is paid.
    unpaid = new_vendor(world, name="Never Paid Paving")
    fours = (
        _record(world, made.maple, MAPLE, unpaid, "INV-0001", 1_100, "2025-03-12"),
        _record(
            world,
            made.aspen,
            ASPEN,
            unpaid,
            "INV-0002",
            2_200,
            "2025-03-10",
            "2025-03-11",
        ),
    )
    four = Reader(world, unpaid, signed_up(world, unpaid), fours)
    staff = {
        world.company.id: world.client("read_only"),
        made.three.world.company.id: made.three.world.client("read_only"),
    }

    days: list[int | None] = []
    for reader in (*made.readers, four):
        vendor_id = reader.vendor.vendor_id
        asked_by = staff[reader.world.company.id]
        states = _staff_states(asked_by, vendor_id)
        totals = _staff_totals(asked_by, vendor_id)

        every = _get(reader.client)
        assert every["next_cursor"] is None
        told = {item["invoice_number"]: item["status"] for item in every["items"]}
        assert len(told) == len(every["items"]) == len(reader.bills)
        assert told == {
            number: WORD_FOR_A_VENDOR[state] for number, state in states.items()
        }

        waiting = _get(reader.client, status="waiting")
        paid = _get(reader.client, status="paid")
        assert sorted(item["invoice_number"] for item in waiting["items"]) == sorted(
            number for number, state in states.items() if state in ("open", "approved")
        )
        assert sorted(item["invoice_number"] for item in paid["items"]) == sorted(
            number for number, state in states.items() if state == "paid"
        )
        # Each choice holds the items of the whole list, in its order.
        assert waiting["items"] == [
            item for item in every["items"] if item["status"] != "paid"
        ]
        assert paid["items"] == [
            item for item in every["items"] if item["status"] == "paid"
        ]
        assert (waiting["next_cursor"], paid["next_cursor"]) == (None, None)

        summary = every["summary"]
        assert summary == {
            "received": {"count": totals["open_count"], "cents": totals["open_cents"]},
            "approved": {
                "count": totals["approved_count"],
                "cents": totals["approved_cents"],
            },
            "paid": {"count": totals["paid_count"], "cents": totals["paid_cents"]},
            "days_to_pay": totals["days_to_pay"],
        }
        three_states = ("received", "approved", "paid")
        assert totals["billed_cents"] == sum(
            summary[state]["cents"] for state in three_states
        )
        assert totals["bill_count"] == sum(
            summary[state]["count"] for state in three_states
        )
        days.append(summary["days_to_pay"])

    # Vendor one: 3, 4, 15 and 0 days, 5.5, which goes up to 6. Vendor two:
    # 7 days. Vendor three: 1 and 2 days, 1.5, which goes up to 2. And the
    # vendor with no paid bill has no figure.
    assert days == [6, 7, 2, None]
    # Vendor one has bills in each of the three states, and the one paid
    # around the commands is paid, with its check and no day of approval.
    ones = {item["invoice_number"]: item for item in _get(made.one.client)["items"]}
    assert {item["status"] for item in ones.values()} == {
        "received",
        "approved",
        "paid",
    }
    assert (ones["INV-0008"]["status"], ones["INV-0008"]["approved_on"]) == (
        "paid",
        None,
    )
    assert ones["INV-0008"]["payment"] == {
        "paid_date": "2025-05-20",
        "method": "check",
        "check_number": 4413,
        "reference": None,
    }


@pytest.mark.django_db
def test_an_item_holds_exactly_the_names_the_spec_lists(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=criterion 10 and vendor portal rule 4: an item holds the
    seven names the spec lists and a payment the four, in the generated
    schema, in the classes the server answers by, in a real answer and in
    what the reading's own function builds; a check holds its number and no
    reference, and a transfer its reference and no check number;
    fails_when=the component of the item or of the payment in
    `web/openapi.json` gains or loses a name, a name is not always sent, the
    operation takes a parameter beside `status`, `cursor` and `limit`, an
    item or a payment of an answer holds another name, the function builds
    an item with one more name, as a description would be, or a payment
    holds the other method's field;
    no_claim=vendor one's eight bills; the schema is the committed file,
    which the gate holds to what the server exports.
    """
    made = _three_vendors(world, two_companies)
    one = made.one

    # The generated schema.
    schema = _schema()
    assert _properties(schema, "VendorPortalInvoiceOut") == ITEM_NAMES
    assert _properties(schema, "VendorPortalPaymentOut") == PAYMENT_NAMES
    assert _properties(schema, "VendorPortalInvoicePage") == PAGE_NAMES
    assert _properties(schema, "VendorPortalSummaryOut") == SUMMARY_NAMES
    assert _properties(schema, "VendorPortalCountOut") == COUNT_NAMES
    components = schema["components"]["schemas"]
    page = components["VendorPortalInvoicePage"]["properties"]
    assert page["items"]["items"] == {
        "$ref": "#/components/schemas/VendorPortalInvoiceOut"
    }
    assert page["summary"] == {"$ref": "#/components/schemas/VendorPortalSummaryOut"}
    assert components["VendorPortalInvoiceOut"]["properties"]["payment"] == {
        "anyOf": [
            {"$ref": "#/components/schemas/VendorPortalPaymentOut"},
            {"type": "null"},
        ]
    }
    assert set(schema["paths"][URL]) == {"get"}
    operation = schema["paths"][URL]["get"]
    assert operation["responses"]["200"]["content"]["application/json"]["schema"] == {
        "$ref": "#/components/schemas/VendorPortalInvoicePage"
    }
    assert set(operation["responses"]) == {"200", "500"}
    assert operation["security"] == [{"VendorSessionAuth": []}]
    # No parameter names a vendor, a company or an association.
    assert [(asked["name"], asked["in"]) for asked in operation["parameters"]] == [
        ("status", "query"),
        ("cursor", "query"),
        ("limit", "query"),
    ]

    # The classes the server answers and reads a request by.
    assert set(vendor_api.VendorPortalInvoiceOut.model_fields) == ITEM_NAMES
    assert set(vendor_api.VendorPortalPaymentOut.model_fields) == PAYMENT_NAMES
    assert set(vendor_api.VendorPortalInvoicePage.model_fields) == PAGE_NAMES
    assert set(vendor_api.VendorPortalSummaryOut.model_fields) == SUMMARY_NAMES
    assert set(vendor_api.VendorPortalCountOut.model_fields) == COUNT_NAMES
    assert set(vendor_api.VendorPortalInvoiceParams.model_fields) == {
        "status",
        "cursor",
        "limit",
    }

    # A real answer.
    body = _get(one.client)
    assert set(body) == PAGE_NAMES
    assert set(body["summary"]) == SUMMARY_NAMES
    for state in ("received", "approved", "paid"):
        assert set(body["summary"][state]) == COUNT_NAMES
    assert len(body["items"]) == 8
    for item in body["items"]:
        assert set(item) == ITEM_NAMES, item["invoice_number"]
        if item["payment"] is not None:
            assert set(item["payment"]) == PAYMENT_NAMES, item["invoice_number"]
    by_number = {item["invoice_number"]: item for item in body["items"]}
    assert by_number["INV-0001"] == {
        "association_name": MAPLE,
        "invoice_number": "INV-0001",
        "invoice_date": "2025-03-12",
        "amount_cents": 4_100,
        "status": "received",
        "approved_on": None,
        "payment": None,
    }
    assert by_number["INV-0002"] == {
        "association_name": MAPLE,
        "invoice_number": "INV-0002",
        "invoice_date": "2025-03-10",
        "amount_cents": 12_500,
        "status": "approved",
        "approved_on": "2025-03-11",
        "payment": None,
    }
    # Paid by check: its number, and no reference.
    assert by_number["INV-0003"] == {
        "association_name": MAPLE,
        "invoice_number": "INV-0003",
        "invoice_date": "2025-02-01",
        "amount_cents": 30_000,
        "status": "paid",
        "approved_on": "2025-02-02",
        "payment": {
            "paid_date": "2025-02-04",
            "method": "check",
            "check_number": 4411,
            "reference": None,
        },
    }
    # Paid by transfer: its reference, and no check number.
    assert by_number["INV-0004"]["payment"] == {
        "paid_date": "2025-01-19",
        "method": "ach",
        "check_number": None,
        "reference": "TRF-ONE-0004",
    }

    # What the reading's own function builds, before the schema of the
    # answer is laid over it: a name the schema does not hold would be
    # dropped on the way out, and is refused here.
    set_company(world.company.id)
    built, next_place = reading.invoices(one.vendor.vendor_id, None, None, 50)
    assert next_place is None
    assert set(built) == {"summary", "items"}
    assert set(built["summary"]) == SUMMARY_NAMES
    assert len(built["items"]) == 8
    for item in built["items"]:
        assert set(item) == ITEM_NAMES, item["invoice_number"]
        if item["payment"] is not None:
            assert set(item["payment"]) == PAYMENT_NAMES, item["invoice_number"]


def _strangers(made: Three) -> list[str]:
    """Texts the rows of the two companies hold and no answer to a vendor
    may: every bill's description, the codes of the funds, the code, in
    quotes, and the name of every account a bill is coded to, the two due
    days, every staff member's address, the names of the two who approve and
    pay, every person's name and address, and every id of every row of every
    fenced table, as text and as bare digits."""
    texts = [STORED_DUE_DAY, ASSUMED_DUE_DAY, *STAFF_NAMES.values()]
    funds: set[str] = set()
    for reader in (made.one, made.three):
        set_company(reader.world.company.id)
        texts += reader.world.emails.values()
        funds |= {str(code) for (code,) in run_sql("SELECT code FROM ledger_fund")}
        for code, name in run_sql(
            "SELECT DISTINCT x.code, x.name FROM vendor_bill b "
            "JOIN ledger_account x ON x.id = b.expense_account_id"
        ):
            texts += [f'"{code}"', str(name)]
        texts += [
            str(text) for (text,) in run_sql("SELECT description FROM vendor_bill")
        ]
        for full_name, email in run_sql("SELECT full_name, email FROM person"):
            texts += [str(full_name)] + ([] if email is None else [str(email)])
        for found in _every_uuid(table_rows()):
            texts += [str(found), found.hex]
    assert funds == {"operating", "reserve"}
    return [*texts, *funds]


@pytest.mark.django_db
def test_an_answer_holds_nothing_else_of_the_company(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=vendor portal rule 4 and what must hold whatever else: no
    id, description, fund, account or due day and no person's name or
    address is anywhere in an answer of the reading, and no id is in a
    cursor;
    fails_when=the text of an answer, under any choice or on any page, or
    the text a cursor decodes to, holds a bill's description, a fund's code,
    the code or the name of a bill's account, a stored or an assumed due
    day, a staff member's address or name, a person's name or address, the
    id of any row of either company, anything in the shape of an id, or one
    of the words `description`, `fund`, `account`, `due`, `email`,
    `created`, `_by`, `staff` and `owner`;
    no_claim=the three vendors of two companies; the rows searched for are
    those of every table with a `company_id`, and of `company`.
    """
    made = _three_vendors(world, two_companies)
    strangers = _strangers(made)
    # Among them: the descriptions of the fifteen bills, the approver's
    # address and the id of a bill.
    assert made.one.bills[0].description in strangers
    assert world.emails["manager"] in strangers
    assert str(made.one.bills[0].bill_id) in strangers
    assert str(made.one.vendor.vendor_id) in strangers
    assert str(world.company.id) in strangers

    texts: list[str] = []
    for reader in made.readers:
        for query in (
            {},
            {"status": "waiting"},
            {"status": "paid"},
            {"limit": 1},
            {"limit": 2, "status": "waiting"},
        ):
            response = reader.client.get(URL, query)
            assert response.status_code == 200, query
            texts.append(response.content.decode())
            cursor = response.json()["next_cursor"]
            if cursor is not None:
                texts.append(json.dumps(_decoded(cursor)))
    # Fifteen answers, and the cursors of the four pages that are followed:
    # each vendor's first bill alone, and vendor one's first two that wait.
    assert len(texts) == 19

    for text in texts:
        lowered = text.lower()
        for stranger in strangers:
            assert stranger.lower() not in lowered, stranger
        assert UUID_SHAPE.search(text) is None
        for word in (
            "description",
            "fund",
            "account",
            "due",
            "email",
            "created",
            "_by",
            "staff",
            "owner",
            '"id"',
            '_id"',
        ):
            assert word not in lowered, word


# --- Criterion 11: the statements --------------------------------------------------

# Every statement a request for a page sends, in order, in a word each: the
# savepoint of the request's own transaction, inside the test's; the
# session's row, by its key; the fence set to the session's company; the
# login the session names, by its id; the three sums; the page; and the
# savepoint's release. Seven, of which the reading's own are two.
REQUEST = [
    "savepoint",
    "the session",
    "the fence",
    "the login",
    "the sums",
    "the page",
    "release",
]


def _sixty_bills(world: World) -> Reader:
    """A vendor with sixty bills in the fixture's first association, on
    twenty-eight days, written by raw SQL as the commands write them: twenty
    of them have an approval, and ten of those a payment. The reader's
    `bills` are left empty: the tests that use it count."""
    books = books_of(world.association_id)
    vendor = new_vendor(world)
    for number in range(60):
        amount = 1_000 + number
        bill_id, _ = raw_bill(
            books, vendor.vendor_id, f"2025-03-{1 + number % 28:02d}", amount
        )
        if number % 3 == 0:
            insert_approval(books, bill_id, "2025-04-01")
        if number % 6 == 0:
            raw_vendor_payment(books, bill_id, vendor.vendor_id, "2025-04-02", amount)
    return Reader(world, vendor, signed_up(world, vendor), ())


@pytest.mark.django_db
def test_a_page_of_fifty_sends_the_statements_of_a_page_of_two(world: World) -> None:
    """protects=criterion 11: the reading sends the same number of
    statements for a page of two and of fifty: seven for the whole request,
    two of them the reading's own, one for the sums and one for the page;
    fails_when=a page of fifty sends a statement more than a page of two,
    as a statement for each row would, a request sends other than seven
    statements, or other than two that name `vendor_bill`, with or without a
    status or a cursor;
    no_claim=a vendor with sixty bills; how long a statement takes is not
    measured. The seven are counted with the request's savepoint and its
    release, which a request outside a test's transaction sends as a BEGIN
    and a COMMIT.
    """
    reader = _sixty_bills(world)

    def asked(**query: Any) -> tuple[list[str], Any]:
        """The statements of one request, and its answer."""
        with CaptureQueriesContext(connection) as captured:
            body = _get(reader.client, **query)
        return _statements(captured), body

    of_two, page_of_two = asked(limit=2)
    of_fifty, page_of_fifty = asked(limit=50)
    assert (len(page_of_two["items"]), len(page_of_fifty["items"])) == (2, 50)
    assert page_of_two["next_cursor"] is not None
    assert page_of_fifty["next_cursor"] is not None

    # The two numbers, written out.
    assert (len(of_two), len(of_fifty)) == (7, 7)
    assert [_kind(sql) for sql in of_two] == REQUEST
    assert [_kind(sql) for sql in of_fifty] == REQUEST
    assert (len(_naming_bills(of_two)), len(_naming_bills(of_fifty))) == (2, 2)
    # The page's statement gives the association's name with each row: no
    # other statement names an association.
    assert [_kind(sql) for sql in of_fifty if "association" in sql] == ["the page"]
    (the_page,) = [sql for sql in of_fifty if _kind(sql) == "the page"]
    assert "JOIN association s ON s.id = b.association_id" in " ".join(the_page.split())

    # A status and a cursor add no statement.
    for query in (
        {"status": "waiting"},
        {"status": "paid"},
        {"cursor": page_of_two["next_cursor"]},
        {"status": "waiting", "cursor": page_of_two["next_cursor"]},
    ):
        for limit in (2, 50):
            statements, _ = asked(limit=limit, **query)
            assert [_kind(sql) for sql in statements] == REQUEST, (query, limit)


def _code_of(tree: ast.AST) -> str:
    """The code of a tree `ast` read, written out again in lower case,
    without its docstrings: comments are not in such a tree. The text of
    every statement the code holds is in it."""
    for node in ast.walk(tree):
        if not isinstance(
            node, ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef
        ):
            continue
        first = node.body[0] if node.body else None
        if (
            isinstance(first, ast.Expr)
            and isinstance(first.value, ast.Constant)
            and isinstance(first.value.value, str)
        ):
            node.body = node.body[1:] or [ast.Pass()]
    return ast.unparse(tree).lower()


@pytest.mark.django_db
def test_the_reading_reads_no_created_at_and_no_clock(world: World) -> None:
    """protects=criterion 11 and vendor page rule 1, as the spec has it for
    this reading: it reads no `created_at`, no audit entry and no date or
    time of today, in what it sends and in what its file says;
    fails_when=a statement of a request that names `vendor_bill` holds
    `created_at`, `now(`, `current_date`, `current_timestamp`,
    `statement_timestamp`, `clock_timestamp`, `localtimestamp`,
    `transaction_timestamp`, `localtime`, `current_time` or `timeofday`, in
    any letter case, any statement of a request names `audit_entry`, or the
    code of `vendorportal/invoices.py` or of the endpoint's function holds
    one of those words or `datetime.date.today`, `timezone.now`,
    `datetime.now`, `.today(`, `utcnow` or `time.time`;
    no_claim=the statements are those of twelve requests, with and without
    a status and a cursor; the file is read as code, its docstrings and its
    comments left out, since its first docstring says in words what it does
    not read. Two statements of a request are Django's and are not held
    here: the session's, which compares the session's expiry with the
    server's clock, and the one that loads the session's login, which
    selects every column of `vendor_portal_user`, `created_at` among them.
    Neither names a bill.
    """
    reader = _sixty_bills(world)
    first = _get(reader.client, limit=2)

    sent: list[str] = []
    for query in (
        {},
        {"status": "waiting"},
        {"status": "paid"},
        {"cursor": first["next_cursor"]},
    ):
        for limit in (1, 2, 50):
            with CaptureQueriesContext(connection) as captured:
                _get(reader.client, limit=limit, **query)
            statements = _statements(captured)
            for sql in statements:
                assert "audit_entry" not in sql.lower(), query
            sent += _naming_bills(statements)
    # Two for each of the twelve requests.
    assert len(sent) == 24
    for sql in sent:
        lowered = sql.lower()
        for word in CLOCK_WORDS:
            assert word not in lowered, word
        assert re.search(r"\bage\s*\(", lowered) is None

    # The file itself, as code.
    code = _code_of(ast.parse(Path(str(reading.__file__)).read_text()))
    # The statements' own text is in what is searched.
    assert "from vendor_bill b" in code
    assert "order by b.invoice_date desc" in code
    endpoint = [
        node
        for node in ast.parse(Path(str(vendor_api.__file__)).read_text()).body
        if isinstance(node, ast.FunctionDef) and node.name == "vendor_invoices"
    ]
    assert len(endpoint) == 1
    for text in (code, _code_of(endpoint[0])):
        for word in (*CLOCK_WORDS, *PYTHON_CLOCK_WORDS, "audit"):
            assert word not in text, word


# --- Criterion 11: the pages and the cursor -------------------------------------------

# The capital E with an acute accent, written by its number.
E_ACUTE = chr(201)
SAME_DAY = "2025-03-10"
# Seven bills in the order of the reading: the invoice's day and then its
# number, each the later first, the number by code point. Five of them are
# of one day. By code point a capital letter stands before every small one
# and both before the accented capital, so `INV-B` stands before `inv-a`:
# in a dictionary's order `inv-a` stands before `INV-B`, and the accented
# capital with the plain one, before both.
IN_ORDER = [
    ("2025-03-11", "INV-LATER"),
    (SAME_DAY, E_ACUTE + "T-1"),
    (SAME_DAY, "inv-a"),
    (SAME_DAY, "INV-B"),
    (SAME_DAY, "INV-9"),
    (SAME_DAY, "INV-10"),
    ("2025-03-09", "INV-EARLIER"),
]


def _bills_of_one_day(world: World) -> Reader:
    """A vendor with the seven bills of `IN_ORDER` in one association,
    recorded in another order than the reading's: three received, two
    approved and two paid, after 3 and after 4 days."""
    books = _books(world, MAPLE)
    vendor = new_vendor(world)

    def bill(
        number: str,
        cents: int,
        day: str = SAME_DAY,
        approved_on: str | None = None,
        paid: Paid | None = None,
    ) -> Bill:
        return _record(
            world, books, MAPLE, vendor, number, cents, day, approved_on, paid
        )

    bills = (
        bill("INV-9", 900, approved_on="2025-03-12"),
        bill(
            "inv-a",
            1_100,
            approved_on="2025-03-11",
            paid=Paid("2025-03-13", "check", check_number=5001),
        ),
        bill("INV-EARLIER", 300, day="2025-03-09"),
        bill(
            "INV-10",
            1_000,
            approved_on="2025-03-12",
            paid=Paid("2025-03-14", "ach", reference="TRF-TEN"),
        ),
        bill(E_ACUTE + "T-1", 700, approved_on="2025-03-10"),
        bill("INV-LATER", 500, day="2025-03-11"),
        bill("INV-B", 1_200),
    )
    return Reader(world, vendor, signed_up(world, vendor), bills)


def _walk(client: ApiClient, limit: int, **query: Any) -> list[Any]:
    """Every page of the reading under `query`, `limit` bills to a page,
    each asked with the cursor the page before it gave."""
    pages: list[Any] = []
    cursor: str | None = None
    while True:
        asked = {**query, "limit": limit}
        if cursor is not None:
            asked["cursor"] = cursor
        body = _get(client, **asked)
        pages.append(body)
        # A cursor that led back to a bill already listed would never run
        # out.
        assert len(pages) <= 20, "the pages did not end"
        cursor = body["next_cursor"]
        if cursor is None:
            return pages


def _places(pages: list[Any]) -> list[tuple[str, str]]:
    """The day and the number of every item of some pages, in order."""
    return [
        (item["invoice_date"], item["invoice_number"])
        for page in pages
        for item in page["items"]
    ]


@pytest.mark.django_db
def test_a_second_page_begins_where_the_first_ended(world: World) -> None:
    """protects=criterion 11: the bills are ordered by the invoice's day and
    then by its number, by code point, each the later first, and a second
    page begins where the first ended, also where two bills of one invoice
    day stand on either side of the page's end, with a status as well;
    fails_when=the order within a day is the earlier number first or a
    dictionary's, a page repeats the last bill of the page before it or
    skips a bill, the pages do not end, a full last page is followed by an
    empty one, a status is lost on the second page, or a cursor that names a
    place where no bill stands is not taken as that place;
    no_claim=seven bills, five of them of one day; where the database's own
    order of text is by code point already, the rows alone do not show that
    the statement asks for it, so the words of the statement are held apart,
    in the test after this one.
    """
    reader = _bills_of_one_day(world)
    client = reader.client
    # The test's own numbers: in the order of their code points, as Python
    # and as the bytes of UTF-8 order them, which is not the order a
    # dictionary gives them, whatever the letter case.
    of_one_day = [number for day, number in IN_ORDER if day == SAME_DAY]
    assert of_one_day == sorted(of_one_day, reverse=True)
    assert of_one_day == sorted(of_one_day, key=str.encode, reverse=True)
    assert of_one_day != sorted(of_one_day, key=str.casefold, reverse=True)

    assert _places([_get(client)]) == IN_ORDER
    assert _places([_get(client)]) == [
        (bill.invoice_date, bill.invoice_number) for bill in _later_first(reader.bills)
    ]

    for limit in range(1, 9):
        pages = _walk(client, limit)
        assert _places(pages) == IN_ORDER, limit
        # No empty page follows a full last one.
        assert len(pages) == -(-7 // limit), limit
        assert all(len(page["items"]) == limit for page in pages[:-1]), limit

    # Two to a page: the first page ends and the second begins inside the
    # one day, and so do the second and the third.
    first, second, third, fourth = _walk(client, 2)
    assert _places([first]) == IN_ORDER[0:2]
    assert _places([second]) == IN_ORDER[2:4]
    assert _places([third]) == IN_ORDER[4:6]
    assert _places([fourth]) == IN_ORDER[6:7]
    assert first["items"][-1]["invoice_date"] == second["items"][0]["invoice_date"]
    assert second["items"][-1]["invoice_date"] == third["items"][0]["invoice_date"]
    assert second["items"][0]["invoice_date"] == SAME_DAY

    # With a status the cursor pages through the bills of that choice.
    waiting = _walk(client, 2, status="waiting")
    assert [_places([page]) for page in waiting] == [
        [("2025-03-11", "INV-LATER"), (SAME_DAY, E_ACUTE + "T-1")],
        [(SAME_DAY, "INV-B"), (SAME_DAY, "INV-9")],
        [("2025-03-09", "INV-EARLIER")],
    ]
    paid = _walk(client, 1, status="paid")
    assert [_places([page]) for page in paid] == [
        [(SAME_DAY, "inv-a")],
        [(SAME_DAY, "INV-10")],
    ]

    # A cursor is a place in the list, whether or not a bill stands there,
    # and the page after it holds what stands below it by code point. `INV-A`
    # stands between `INV-9` and `INV-B`, and a small `a` between `INV-B` and
    # `inv-a`, where a dictionary has it below every number of the day.
    after = _get(client, cursor=_cursor([SAME_DAY, "INV-A"]))
    assert _places([after]) == IN_ORDER[4:]
    after = _get(client, cursor=_cursor([SAME_DAY, "a"]))
    assert _places([after]) == IN_ORDER[3:]
    # After the earliest bill there is nothing, and before the latest all.
    assert _get(client, cursor=_cursor(["2025-03-09", "INV-EARLIER"]))["items"] == []
    assert _places([_get(client, cursor=_cursor(["2025-03-12", "A"]))]) == IN_ORDER


@pytest.mark.django_db
def test_the_page_is_ordered_and_compared_by_code_point_in_the_sql(
    world: World,
) -> None:
    """protects=criterion 11: the statement of a page orders the invoice
    numbers and compares a cursor's number under `COLLATE "C"`, by code
    point, whatever the database's own order of text;
    fails_when=the page's statement orders by the invoice number without
    `COLLATE "C"`, orders it the earlier first, compares the cursor's number
    without it on either side, or takes the place the cursor names as part
    of the next page (`<=`);
    no_claim=the words of the two statements that ran, with and without a
    cursor; the test before this one holds the order of the rows.
    """
    reader = _bills_of_one_day(world)

    def the_page(**query: Any) -> str:
        """The statement of a page, on one line, without its literals."""
        with CaptureQueriesContext(connection) as captured:
            _get(reader.client, **query)
        (sql,) = [sql for sql in _statements(captured) if _kind(sql) == "the page"]
        return " ".join(sql.split())

    ordered = 'ORDER BY b.invoice_date DESC, b.invoice_number COLLATE "C" DESC LIMIT'
    compared = (
        'AND (b.invoice_date, b.invoice_number COLLATE "C") '
        "< ('?'::date, '?' COLLATE \"C\") ORDER BY"
    )
    without = the_page(limit=2)
    assert without.count("ORDER BY") == 1
    assert ordered in without
    assert without.count('COLLATE "C"') == 1
    assert "invoice_number COLLATE" not in without.replace(ordered, "")

    cursor = _get(reader.client, limit=2)["next_cursor"]
    for query in ({}, {"status": "waiting"}, {"status": "paid"}):
        with_one = the_page(limit=2, cursor=cursor, **query)
        assert with_one.count("ORDER BY") == 1, query
        assert ordered in with_one, query
        assert compared in with_one, query
        assert with_one.count('COLLATE "C"') == 3, query
        # Every mention of the invoice number is under the collation, but
        # for the one that selects it.
        assert with_one.count("b.invoice_number") == 3, query
        assert with_one.count('b.invoice_number COLLATE "C"') == 2, query


@pytest.mark.django_db
def test_a_cursor_holds_a_day_and_a_number_and_no_id(world: World) -> None:
    """protects=criterion 11: a cursor, decoded, holds the last item's
    invoice day and invoice number, two texts, and no id of a row;
    fails_when=a cursor is not the unpadded base64url of a JSON array of
    exactly two texts, the first is not the last item's day or the second
    not its number, it holds a third part, or anything in it has the shape
    of an id;
    no_claim=the cursors of every page of seven bills, one, two and three to
    a page, with and without a status.
    """
    reader = _bills_of_one_day(world)
    seen = 0
    for query in ({}, {"status": "waiting"}, {"status": "paid"}):
        for limit in (1, 2, 3):
            for page in _walk(reader.client, limit, **query):
                cursor = page["next_cursor"]
                if cursor is None:
                    continue
                seen += 1
                assert re.fullmatch(r"[A-Za-z0-9_-]+", cursor) is not None
                decoded = _decoded(cursor)
                last = page["items"][-1]
                assert decoded == [last["invoice_date"], last["invoice_number"]]
                assert [type(part) for part in decoded] == [str, str]
                assert date.fromisoformat(decoded[0]).isoformat() == decoded[0]
                assert UUID_SHAPE.search(json.dumps(decoded)) is None
                # It is the cursor the test writes for that place.
                assert cursor == _cursor(decoded)
    # 6, 3 and 2 with no status; 4, 2 and 1 under `waiting`; 1 under `paid`.
    assert seen == 19
    # Written out, for the page that ends inside the one day.
    first = _get(reader.client, limit=2)
    assert _decoded(first["next_cursor"]) == [SAME_DAY, E_ACUTE + "T-1"]


@pytest.mark.django_db
def test_a_cursor_that_is_not_valid_is_refused(world: World) -> None:
    """protects=criterion 11: a cursor whose number holds a NUL character,
    does not encode as UTF-8 or is longer than an invoice number can be, one
    whose day is no day, one with three parts and plain rubbish are each
    refused as not valid, 422, and the refusal is marked not to be stored,
    so that no text the database cannot take reaches it;
    fails_when=one of them is answered with a page, with a 500 or with an
    error of the database, a refusal does not name the cursor, or carries no
    `no-store`; or a number of exactly a hundred characters is refused;
    no_claim=the cursors written out here, each alone and with a status and
    a limit.
    """
    reader = _bills_of_one_day(world)
    client = reader.client
    # A lone surrogate, as the escape JSON has for one: the cursor's JSON
    # holds a backslash, a small u and `d800`, written here in two pieces.
    lone = '["' + SAME_DAY + '","' + chr(92) + 'ud800"]'
    with pytest.raises(UnicodeEncodeError):
        json.loads(lone)[1].encode("utf-8")
    assert json.loads(lone)[0] == SAME_DAY
    refused = {
        "a NUL character in the number": _cursor([SAME_DAY, "INV" + chr(0) + "-9"]),
        "a NUL character alone": _cursor([SAME_DAY, chr(0)]),
        "a number that does not encode": _b64(lone),
        "a number of 101 characters": _cursor([SAME_DAY, "9" * 101]),
        "a number of 5,000 characters": _cursor([SAME_DAY, "9" * 5_000]),
        "a day that is no day": _cursor(["2025-02-30", "INV-9"]),
        "a day in words": _cursor(["yesterday", "INV-9"]),
        "an empty day": _cursor(["", "INV-9"]),
        "three parts": _cursor([SAME_DAY, "INV-9", "INV-10"]),
        "three parts, the third an id": _cursor(
            [SAME_DAY, "INV-9", str(reader.bills[0].bill_id)]
        ),
        "one part": _cursor([SAME_DAY]),
        "no part": _cursor([]),
        "a number that is no text": _cursor([SAME_DAY, 9]),
        "a day that is no text": _cursor([20250310, "INV-9"]),
        "a truth for a day": _cursor([True, "INV-9"]),
        "nothing for a number": _cursor([SAME_DAY, None]),
        "an object": _cursor({"day": SAME_DAY, "number": "INV-9"}),
        "a text": _cursor(SAME_DAY),
        "plain rubbish": "not-a-cursor",
        "no base64": "%%%",
        "the base64 of no JSON": _b64("not json"),
    }
    for label, cursor in refused.items():
        for more in ({}, {"status": "waiting", "limit": 1}):
            response = client.get(URL, {"cursor": cursor, **more})
            assert response.status_code == 422, label
            assert NO_STORE in response.headers["Cache-Control"], label
            assert [
                (entry["type"], entry["loc"]) for entry in response.json()["detail"]
            ] == [("value_error", ["query", "cursor"])], label

    # A number as long as an invoice number can be is a place like another.
    longest = _get(client, cursor=_cursor([SAME_DAY, "9" * 100]))
    assert _places([longest]) == IN_ORDER[6:]
    assert reading.MAX_INVOICE_NUMBER_LENGTH == 100


@pytest.mark.django_db
def test_the_sums_are_the_same_under_each_status_and_on_every_page(
    world: World,
) -> None:
    """protects=criterion 11: `summary` is of all the vendor's bills,
    whatever `status` says, and every page carries it;
    fails_when=the sums under `waiting` or under `paid` count only the bills
    of that choice, a page after the first carries other sums or none, or a
    page past the last bill carries none;
    no_claim=seven bills, three received, two approved and two paid, read
    one, two and fifty to a page.
    """
    reader = _bills_of_one_day(world)
    # Received: 500, 300 and 1,200. Approved: 900 and 700. Paid: 1,100 and
    # 1,000, after 3 and 4 days, which is 3.5 and goes up.
    expected = {
        "received": {"count": 3, "cents": 2_000},
        "approved": {"count": 2, "cents": 1_600},
        "paid": {"count": 2, "cents": 2_100},
        "days_to_pay": 4,
    }
    assert _expected_summary(reader.bills) == expected

    pages = 0
    for query in ({}, {"status": "waiting"}, {"status": "paid"}):
        for limit in (1, 2, 50):
            for page in _walk(reader.client, limit, **query):
                pages += 1
                assert page["summary"] == expected, (query, limit)
    # 7, 4 and 1 pages of all; 5, 3 and 1 of those that wait; 2, 1 and 1 of
    # the paid.
    assert pages == 25
    # A page that holds no bill still holds the sums.
    past = _get(reader.client, cursor=_cursor(["2025-03-09", "INV-EARLIER"]))
    assert (past["items"], past["next_cursor"]) == ([], None)
    assert past["summary"] == expected


@pytest.mark.django_db
def test_limit_is_one_to_two_hundred_and_fifty_where_absent(world: World) -> None:
    """protects=criterion 11: `limit` is 1 to 200, and 50 where it is
    absent;
    fails_when=a request with no `limit` gets other than fifty bills, 0 or
    201 is answered with a page, a refusal is not marked `no-store`, 200
    does not give every bill, or a full last page has a cursor;
    no_claim=a vendor with sixty bills.
    """
    reader = _sixty_bills(world)
    client = reader.client

    absent = _get(client)
    assert len(absent["items"]) == 50
    assert absent["next_cursor"] is not None
    assert absent == _get(client, limit=50)
    rest = _get(client, cursor=absent["next_cursor"])
    assert (len(rest["items"]), rest["next_cursor"]) == (10, None)

    for limit in (1, 2, 200):
        assert len(_get(client, limit=limit)["items"]) == min(limit, 60), limit
    assert _get(client, limit=200)["next_cursor"] is None
    # A full last page has no cursor: no empty page follows it.
    assert _get(client, limit=60)["next_cursor"] is None
    assert _get(client, limit=59)["next_cursor"] is not None
    assert absent["summary"] == {
        "received": {"count": 40, "cents": sum(1_000 + n for n in range(60) if n % 3)},
        "approved": {
            "count": 10,
            "cents": sum(1_000 + n for n in range(60) if n % 6 == 3),
        },
        "paid": {"count": 10, "cents": sum(1_000 + n for n in range(60) if n % 6 == 0)},
        # A bill of the day `d` of March that is paid on the second of April
        # is paid after 33 - d days.
        "days_to_pay": _half_up([33 - (1 + n % 28) for n in range(60) if n % 6 == 0]),
    }

    for refused in (0, 201, -1, 1_000, "ten", ""):
        response = client.get(URL, {"limit": refused})
        assert response.status_code == 422, refused
        assert NO_STORE in response.headers["Cache-Control"], refused
    for status in ("received", "approved", "open", "Waiting", "all", ""):
        response = client.get(URL, {"status": status})
        assert response.status_code == 422, status
        assert NO_STORE in response.headers["Cache-Control"], status


# --- Criterion 11: who is signed in --------------------------------------------------


@pytest.mark.django_db
def test_me_holds_exactly_the_names_the_spec_lists(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=criterion 11: `GET /api/vendor-portal/me` holds exactly
    `{vendor: {name}, email, company: {id, name}}`, in the generated schema,
    in the classes the server answers by and in a real answer, and no id of
    the vendor or of its login;
    fails_when=the component of the answer or of its vendor gains or loses a
    name, the answer holds another name, the vendor's id, the login's id or
    anything in the shape of an id but the company's, the names or the
    company are another vendor's, or the answer is not marked `no-store`;
    no_claim=vendor one of company A and vendor three of company B, which
    have one name and one address.
    """
    made = _three_vendors(world, two_companies)

    schema = _schema()
    assert _properties(schema, "VendorPortalMeOut") == {"vendor", "email", "company"}
    assert _properties(schema, "VendorPortalVendorOut") == {"name"}
    assert _properties(schema, "CompanyOut") == {"id", "name"}
    me = schema["components"]["schemas"]["VendorPortalMeOut"]["properties"]
    assert me["vendor"] == {"$ref": "#/components/schemas/VendorPortalVendorOut"}
    assert me["company"] == {"$ref": "#/components/schemas/CompanyOut"}
    assert set(schema["paths"][ME_URL]) == {"get"}
    operation = schema["paths"][ME_URL]["get"]
    assert operation["responses"]["200"]["content"]["application/json"]["schema"] == {
        "$ref": "#/components/schemas/VendorPortalMeOut"
    }
    assert operation["security"] == [{"VendorSessionAuth": []}]
    assert operation.get("parameters", []) == []
    assert set(vendor_api.VendorPortalMeOut.model_fields) == {
        "vendor",
        "email",
        "company",
    }
    assert set(vendor_api.VendorPortalVendorOut.model_fields) == {"name"}

    for reader in (made.one, made.three):
        company = reader.world.company
        response = reader.client.get(ME_URL)
        assert response.status_code == 200
        assert NO_STORE in response.headers["Cache-Control"]
        body = response.json()
        assert set(body) == {"vendor", "email", "company"}
        assert set(body["vendor"]) == {"name"}
        assert set(body["company"]) == {"id", "name"}
        assert body == {
            "vendor": {"name": "Quarry Lane Plumbing"},
            "email": reader.vendor.email,
            "company": {"id": str(company.id), "name": company.name},
        }
        # The one id in the answer is the company's.
        text = response.content.decode()
        assert UUID_SHAPE.findall(text) == [str(company.id)]
        set_company(company.id)
        (login_id,) = run_sql(
            "SELECT id FROM vendor_portal_user WHERE vendor_id = %s",
            [reader.vendor.vendor_id],
        )[0]
        for found in (reader.vendor.vendor_id, login_id):
            assert str(found) not in text
            assert found.hex not in text
    assert made.one.world.company.name == "Alder Management"
    assert made.three.world.company.name == "Birch Management"


# --- A figure too large, and nothing written -----------------------------------------


@pytest.mark.django_db
def test_an_amount_too_large_is_not_sent(world: World) -> None:
    """protects=an amount above `MAX_SAFE_CENTS` is not sent: the answer is
    500 with "figure too large", as the owner's reading answers, and is
    marked not to be stored;
    fails_when=an item's amount or a sum of 9,007,199,254,740,992 cents is
    sent, a sum over the limit is sent because each bill is within it or
    because the choice lists no bill, the refusal carries no `no-store`, or
    the largest figure a browser reads exactly is refused;
    no_claim=no command records such an amount, so the bills are written by
    raw SQL, as the commands write them, and the reading's own two
    statements read them: nothing of the product is replaced.
    """
    assert MAX_SAFE_CENTS == 9_007_199_254_740_991
    books = books_of(world.association_id)
    at_the_limit, over_by_sum, over_alone = (
        new_vendor(world),
        new_vendor(world),
        new_vendor(world),
    )
    # The largest figure a browser reads exactly, as one bill.
    raw_bill(books, at_the_limit.vendor_id, "2025-03-10", MAX_SAFE_CENTS)
    # Two bills, each within the limit, and the two together a cent over.
    raw_bill(books, over_by_sum.vendor_id, "2025-03-10", MAX_SAFE_CENTS)
    raw_bill(books, over_by_sum.vendor_id, "2025-03-11", 1)
    # One bill a cent over, which is approved.
    over_id, _ = raw_bill(books, over_alone.vendor_id, "2025-03-10", MAX_SAFE_CENTS + 1)
    insert_approval(books, over_id, "2025-03-11")
    clients = {
        vendor.vendor_id: signed_up(world, vendor)
        for vendor in (at_the_limit, over_by_sum, over_alone)
    }

    sent = _get(clients[at_the_limit.vendor_id])
    assert sent["summary"]["received"] == {"count": 1, "cents": 9007199254740991}
    assert [item["amount_cents"] for item in sent["items"]] == [9007199254740991]

    for vendor in (over_by_sum, over_alone):
        for query in (
            {},
            {"status": "waiting"},
            # No bill is paid, so this page is empty, and the sums are not.
            {"status": "paid"},
            {"limit": 1},
        ):
            response = clients[vendor.vendor_id].get(URL, query)
            assert response.status_code == 500, query
            assert response.json() == TOO_LARGE, query
            assert NO_STORE in response.headers["Cache-Control"], query


def _outside_the_fence() -> list[str]:
    """The tables of the database that hold no `company_id` and that the
    app role may read: the sessions' and the lockout's among them."""
    fenced = set(fenced_tables())
    names = run_sql(
        "SELECT c.relname FROM pg_class c "
        "JOIN pg_namespace n ON n.oid = c.relnamespace "
        "WHERE n.nspname = 'public' AND c.relkind = 'r' "
        "AND has_table_privilege(c.oid, 'SELECT') ORDER BY c.relname"
    )
    return [str(name) for (name,) in names if name not in fenced]


@pytest.mark.django_db
def test_the_reading_writes_nothing(world: World, two_companies: TwoCompanies) -> None:
    """protects=the reading and `me` write nothing: the rows of every table
    are the same before and after, the session's and the login's among
    them;
    fails_when=a request of the reading or of `me`, answered or refused,
    inserts, updates or deletes a row of a fenced table of either company,
    of the sessions, of the lockout or of any other table the app role can
    read, sends a statement that changes anything, or the address accepts a
    POST;
    no_claim=eighteen requests, nine as vendor one and nine as vendor three.
    A request touches no table of the session: it reads the session's row
    and the login's and writes neither, so nothing is left out of the
    comparison, `django_session` and `vendor_portal_user.last_login`
    included.
    """
    made = _three_vendors(world, two_companies)
    outside = _outside_the_fence()
    assert "django_session" in outside
    assert {name for name in outside if name.startswith("axes_")}

    def everything() -> dict[str, list[tuple[Any, ...]]]:
        """Every row of every table: the fenced ones as each of the two
        companies sees them, and the others whole."""
        rows: dict[str, list[tuple[Any, ...]]] = {}
        for reader in (made.one, made.three):
            set_company(reader.world.company.id)
            for table, found in table_rows().items():
                rows[f"{reader.world.company.name}: {table}"] = found
        for table in outside:
            rows[table] = sorted(run_sql(f"SELECT * FROM {table}"), key=repr)
        return rows

    before = everything()
    # Counted apart, and compared below as truths: a row of a session or of
    # a login is never part of what a failure shows.
    counts = {table: len(found) for table, found in before.items()}
    assert counts["Alder Management: vendor_bill"] == 12
    assert counts["Birch Management: vendor_bill"] == 5
    assert counts["Alder Management: vendor_portal_user"] == 2
    assert counts["django_session"] >= 3

    sent: list[str] = []
    for reader in (made.one, made.three):
        client = reader.client
        cursor = _get(client, limit=1)["next_cursor"]
        with CaptureQueriesContext(connection) as captured:
            _get(client)
            _get(client, status="waiting")
            _get(client, status="paid", limit=1)
            _get(client, cursor=cursor, limit=3)
            assert client.get(URL, {"cursor": "not-a-cursor"}).status_code == 422
            assert client.get(URL, {"limit": 0}).status_code == 422
            assert client.get(ME_URL).status_code == 200
        sent += _statements(captured)
        assert client.post(URL, {}).status_code == 405
    # Seven statements for a page and for `me`, five for a refusal.
    assert len(sent) == 2 * (5 * 7 + 2 * 5)
    for sql in sent:
        assert not sql.lstrip().upper().startswith(CHANGING), sql[:60]

    after = everything()
    assert sorted(after) == sorted(before)
    for table in before:
        same = after[table] == before[table]
        assert same, table
