"""The bills endpoint (L6-15): an association's vendor bills, newest first,
each with its status, its approval and its payment.
"""

import base64
import json
from dataclasses import dataclass
from typing import Any
from uuid import UUID

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.actor import Actor
from actions.tests.world import ROLES, World, table_counts
from conftest import ApiClient, TwoCompanies, executed
from ledger.tests.books import Books, new_association, new_books
from ledger.tests.documents import new_vendor
from ledger.tests.payments import (
    approve,
    insert_approval,
    new_bill,
    pay_bill,
    raw_vendor_payment,
)
from tenancy.context import set_company
from tenancy.models import Vendor

MISSING = UUID("01960000-0000-7000-8000-00000000dead")
NOT_FOUND = {"detail": "not found"}


def _url(association_id: UUID) -> str:
    return f"/api/associations/{association_id}/bills"


def _bills(client: ApiClient, association_id: UUID, **query: Any) -> dict[str, Any]:
    response = client.get(_url(association_id), query)
    assert response.status_code == 200, response.content
    body: dict[str, Any] = response.json()
    assert set(body) == {"items", "next_cursor"}
    return body


@dataclass(frozen=True)
class Listed:
    """Books with one bill in each state, and how each should be listed."""

    books: Books
    # Newest invoice date first: open, approved, paid by check, paid by
    # bank transfer.
    expected: list[dict[str, Any]]

    @property
    def ids(self) -> list[str]:
        return [str(item["id"]) for item in self.expected]


def _listed(world: World) -> Listed:
    """An open bill, one approved by the manager, one approved by the system
    actor and paid by the accountant by check from reserve cash, and one
    approved by the admin and paid by the agent by bank transfer."""
    books = new_books(world.admin, operating=100_000, reserve=2_000_000)
    association_id = books.association_id
    plumber, roofer = new_vendor(world.admin), new_vendor(world.admin, "roofing")
    names = dict(Vendor.objects.values_list("id", "name"))

    def item(
        bill_id: UUID,
        vendor_id: UUID,
        invoice_date: str,
        due_date: str,
        amount_cents: int,
        fund: str,
        status: str,
    ) -> dict[str, Any]:
        number, description = _number_and_description(bill_id)
        return {
            "id": str(bill_id),
            "vendor": {
                "id": str(vendor_id),
                "name": names[vendor_id],
                "standing": None,
            },
            "invoice_number": number,
            "invoice_date": invoice_date,
            # No due day is stored for any of the four: each is due thirty
            # days after its invoice day, written out where `item` is
            # called.
            "due_date": due_date,
            "due_stored": False,
            "description": description,
            "amount_cents": amount_cents,
            # The expense account the bill is coded to: plumbing for an
            # operating bill and roofing for a reserve one.
            "account": (
                {"code": "6200", "name": "Plumbing"}
                if fund == "operating"
                else {"code": "7100", "name": "Roofing"}
            ),
            "fund": fund,
            "status": status,
            "approval": None,
            "payment": None,
        }

    still_open = new_bill(
        world.admin, books, plumber, 4_100, "2025-03-12", "expense_plumbing"
    )
    approved = new_bill(
        world.admin, books, plumber, 12_500, "2025-03-10", "expense_plumbing"
    )
    approve(world.actors["manager"], approved, "2025-03-11")
    by_check = new_bill(
        world.admin, books, roofer, 900_000, "2025-02-20", "expense_roofing"
    )
    approve(Actor.system(world.company.id), by_check, "2025-02-21")
    pay_bill(
        world.actors["accountant"], by_check, "2025-03-01", 900_000, check_number=1001
    )
    by_transfer = new_bill(
        world.admin, books, plumber, 700, "2025-01-15", "expense_plumbing"
    )
    approve(world.admin, by_transfer, "2025-01-16")
    # The agent pays at Auto, within its cap.
    scope = {"association_id": str(association_id), "command_name": "pay_vendor_bill"}
    executed("set_autonomy_level", {**scope, "level": "auto"}, world.admin)
    executed("set_spend_cap", {**scope, "cap_cents": 1_000}, world.admin)
    pay_bill(
        world.agent, by_transfer, "2025-01-20", 700, method="ach", reference="ACH-9"
    )

    def staff(role: str) -> dict[str, Any]:
        return {
            "type": "staff",
            "id": str(world.staff_ids[role]),
            "email": world.emails[role],
        }

    expected = [
        item(
            still_open, plumber, "2025-03-12", "2025-04-11", 4_100, "operating", "open"
        ),
        {
            **item(
                approved,
                plumber,
                "2025-03-10",
                "2025-04-09",
                12_500,
                "operating",
                "approved",
            ),
            "approval": {"approved_on": "2025-03-11", "by": staff("manager")},
        },
        {
            **item(
                by_check, roofer, "2025-02-20", "2025-03-22", 900_000, "reserve", "paid"
            ),
            "approval": {
                "approved_on": "2025-02-21",
                "by": {"type": "system", "id": None, "email": None},
            },
            "payment": {
                "paid_date": "2025-03-01",
                "method": "check",
                "check_number": 1001,
                "reference": None,
                "by": staff("accountant"),
            },
        },
        {
            **item(
                by_transfer,
                plumber,
                "2025-01-15",
                "2025-02-14",
                700,
                "operating",
                "paid",
            ),
            "approval": {"approved_on": "2025-01-16", "by": staff("admin")},
            "payment": {
                "paid_date": "2025-01-20",
                "method": "ach",
                "check_number": None,
                "reference": "ACH-9",
                "by": {
                    "type": "agent",
                    "id": str(world.company.agent_id),
                    "email": None,
                },
            },
        },
    ]
    return Listed(books, expected)


def _number_and_description(bill_id: UUID) -> tuple[str, str]:
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT invoice_number, description FROM vendor_bill WHERE id = %s",
            [bill_id],
        )
        number, description = cursor.fetchone()
    return str(number), str(description)


# --- L6-15: what is listed ----------------------------------------------------


@pytest.mark.django_db
def test_bills_are_listed_newest_first_with_their_state(world: World) -> None:
    """The bills endpoint lists an association's bills by invoice date,
    newest first, each with its vendor, its fund, its status, who approved
    it and when, and how it was paid and by whom. A staff member is named by
    email; an agent and the system actor have none."""
    listed = _listed(world)

    body = _bills(world.client("read_only"), listed.books.association_id)

    assert body == {"items": listed.expected, "next_cursor": None}
    # Another association of the company lists its own bills only: the
    # fixture's one, which is paid.
    set_company(world.company.id)
    fixtures = _bills(world.client("admin"), world.association_id)
    assert [item["id"] for item in fixtures["items"]] == [str(world.company.bill_id)]
    (item,) = fixtures["items"]
    assert (item["status"], item["fund"], item["amount_cents"]) == (
        "paid",
        "operating",
        12_500,
    )
    assert item["approval"] == {
        "approved_on": "2025-02-01",
        "by": {"type": "system", "id": None, "email": None},
    }
    assert item["payment"] == {
        "paid_date": "2025-02-05",
        "method": "check",
        "check_number": 1001,
        "reference": None,
        "by": {
            "type": "staff",
            "id": str(world.company.admin_id),
            "email": world.company.admin_email,
        },
    }
    # A ledger with no bill lists none.
    empty = new_books(world.admin)
    assert _bills(world.client("admin"), empty.association_id) == {
        "items": [],
        "next_cursor": None,
    }


@pytest.mark.django_db
def test_bills_are_filtered_by_status(world: World) -> None:
    """`status` keeps the open, the approved or the paid bills; absent, it
    keeps them all. A bill with a payment is paid whatever else it has."""
    listed = _listed(world)
    association_id = listed.books.association_id
    client = world.client("accountant")
    still_open, approved, by_check, by_transfer = listed.ids

    def ids(**query: Any) -> list[str]:
        return [item["id"] for item in _bills(client, association_id, **query)["items"]]

    assert ids() == [still_open, approved, by_check, by_transfer]
    assert ids(status="open") == [still_open]
    assert ids(status="approved") == [approved]
    assert ids(status="paid") == [by_check, by_transfer]
    for status in ("open", "approved", "paid"):
        items = _bills(client, association_id, status=status)["items"]
        assert {item["status"] for item in items} == {status}

    # Approving the open bill moves it from one list to the other.
    set_company(world.company.id)
    approve(world.actors["manager"], UUID(still_open), "2025-03-12")
    assert ids(status="open") == []
    # Under a status that waits the bill due first stands first: the
    # approved bill, dated 2025-03-10, is due two days before the other.
    assert ids(status="approved") == [approved, still_open]
    # A payment written around the commands, for a bill with no approval:
    # the bill is listed as paid, and not as open.
    set_company(world.company.id)
    vendor_id = new_vendor(world.admin)
    unapproved = new_bill(world.admin, listed.books, vendor_id, 300, "2025-03-20")
    raw_vendor_payment(listed.books, unapproved, vendor_id, "2025-03-21", 300)
    assert ids(status="open") == []
    assert ids(status="paid") == [str(unapproved), by_check, by_transfer]
    (item,) = [
        item
        for item in _bills(client, association_id)["items"]
        if item["id"] == str(unapproved)
    ]
    assert (item["status"], item["approval"]) == ("paid", None)
    assert item["payment"]["by"] == {"type": "system", "id": None, "email": None}


@pytest.mark.django_db
def test_bills_are_paged_with_a_cursor(world: World) -> None:
    """`limit` and `cursor` page through the bills in order: invoice date
    descending, then id descending, with no bill twice and none left out. A
    limit outside 1 to 200 and a cursor the endpoint did not make answer
    422."""
    books = new_books(world.admin)
    association_id = books.association_id
    vendor_id = world.company.vendor_id
    # Seven bills on three dates, recorded oldest date last, so that the
    # order of the ids is not the order of the dates.
    invoice_dates = (
        "2025-03-10",
        "2025-03-10",
        "2025-03-10",
        "2025-04-01",
        "2025-04-01",
        "2025-02-01",
        "2025-02-01",
    )
    recorded = [
        new_bill(world.admin, books, vendor_id, 100 + number, invoice_date)
        for number, invoice_date in enumerate(invoice_dates)
    ]
    # An approval does not change a bill's place.
    insert_approval(books, recorded[1], "2025-03-10")
    # The expected order, worked out here from the dates and the ids: the
    # newest date first, and within a date the largest id first.
    expected = [
        str(bill_id)
        for _, bill_id in sorted(
            zip(invoice_dates, recorded, strict=True), reverse=True
        )
    ]
    # Ids rise as the bills are recorded, so within a date that is the bill
    # recorded last.
    assert expected == [str(recorded[index]) for index in (4, 3, 2, 1, 0, 6, 5)]
    client = world.client("admin")

    assert [item["id"] for item in _bills(client, association_id)["items"]] == expected
    for limit in (1, 2, 3, 6, 7, 8, 200):
        seen: list[str] = []
        cursor: str | None = None
        pages = 0
        while True:
            query: dict[str, Any] = {"limit": limit}
            if cursor is not None:
                query["cursor"] = cursor
            body = _bills(client, association_id, **query)
            pages += 1
            # Seven bills are at most seven pages: a cursor that led back
            # to a bill already listed would otherwise never run out.
            assert pages <= 7, limit
            assert 0 < len(body["items"]) <= limit
            seen += [item["id"] for item in body["items"]]
            cursor = body["next_cursor"]
            if cursor is None:
                break
        assert seen == expected, limit
        # A full last page has no cursor: no empty page follows it.
        assert pages == -(-7 // limit), limit
    # With a status, the cursor pages through the filtered list. Under a
    # status that waits the bill due first stands first, and two of one
    # due day by id, the smallest first: with no due day stored that is
    # the reverse of `expected`.
    first = _bills(client, association_id, status="open", limit=4)
    rest = _bills(
        client, association_id, status="open", limit=4, cursor=first["next_cursor"]
    )
    assert [item["id"] for item in first["items"] + rest["items"]] == [
        bill_id for bill_id in reversed(expected) if bill_id != str(recorded[1])
    ]
    assert rest["next_cursor"] is None
    # The default is 50.
    assert len(_bills(client, association_id)["items"]) == 7

    for query in (
        {"limit": 0},
        {"limit": 201},
        {"limit": -1},
        {"limit": "ten"},
        {"cursor": "not-a-cursor"},
        {"cursor": "%%%"},
        {"cursor": _cursor(["not-a-date", str(MISSING)])},
        {"cursor": _cursor(["2025-03-10", "not-an-id"])},
        {"cursor": _cursor(["2025-03-10"])},
        {"cursor": _cursor(["2025-03-10", str(MISSING), "more"])},
        {"cursor": _cursor({"invoice_date": "2025-03-10"})},
        {"cursor": _cursor([20250310, str(MISSING)])},
    ):
        response = client.get(_url(association_id), query)
        assert response.status_code == 422, query
    # A cursor of the right form is a place in the list, whether or not a
    # bill is there: everything dated before it follows.
    after = _bills(
        client, association_id, cursor=_cursor(["2025-03-10", str(recorded[0])])
    )
    assert [item["id"] for item in after["items"]] == expected[5:]
    nothing = _bills(
        client, association_id, cursor=_cursor(["2025-01-01", str(MISSING)])
    )
    assert nothing == {"items": [], "next_cursor": None}


def _cursor(value: Any) -> str:
    """A cursor as the endpoint writes one: unpadded base64url of compact
    JSON."""
    raw = json.dumps(value, separators=(",", ":"))
    return base64.urlsafe_b64encode(raw.encode()).rstrip(b"=").decode()


# --- L6-15: who may read, and what is not found --------------------------------


@pytest.mark.django_db
def test_bills_need_a_session_and_a_ledger_of_the_company(
    world: World, books: Books, two_companies: TwoCompanies, api_client: ApiClient
) -> None:
    """The endpoint answers 401 without a session, 404 for another company's
    association, for one with no ledger and for one that does not exist,
    and 422 for an unknown status and for an id that is not one. All four
    roles can read it."""
    association_id = books.association_id
    response = api_client.get(_url(association_id))
    assert response.status_code == 401
    assert response.json() == {"detail": "Unauthorized"}

    for role in ROLES:
        body = _bills(world.client(role), association_id)
        assert [item["id"] for item in body["items"]] == [str(world.company.bill_id)]

    client = world.client("read_only")
    no_ledger = new_association(world.admin)
    # Company B's first association has a ledger and a bill of its own.
    for other in (two_companies.b.association_ids[0], no_ledger, MISSING):
        for query in ({}, {"status": "paid"}, {"limit": 1}):
            response = client.get(_url(other), query)
            assert response.status_code == 404, other
            assert response.json() == NOT_FOUND

    for status in ("overdue", "Open", "", "open,paid"):
        response = client.get(_url(association_id), {"status": status})
        assert response.status_code == 422, status
    assert client.get("/api/associations/not-an-id/bills").status_code == 422


@pytest.mark.django_db
def test_the_bills_endpoint_changes_nothing(world: World) -> None:
    """Reading the bills writes no row, reads the bills with one statement
    so that each is listed as of one moment, and the endpoint accepts no
    POST."""
    listed = _listed(world)
    association_id = listed.books.association_id
    client = world.client("admin")
    set_company(world.company.id)
    counts = table_counts()
    with CaptureQueriesContext(connection) as captured:
        _bills(client, association_id)
        _bills(client, association_id, status="approved", limit=1)
    statements = [query["sql"] for query in captured.captured_queries]
    changing = ("INSERT", "UPDATE", "DELETE", "TRUNCATE")
    written = [sql for sql in statements if sql.lstrip().upper().startswith(changing)]
    # The session is the only thing a read may touch.
    assert all("django_session" in sql for sql in written), written
    # One statement per request reads the bills, their approvals and their
    # payments together.
    reading = [sql for sql in statements if "vendor_bill" in sql]
    assert len(reading) == 2
    assert all(
        "vendor_bill_approval" in sql and "vendor_payment" in sql for sql in reading
    )
    set_company(world.company.id)
    assert table_counts() == counts
    assert client.post(_url(association_id), {}).status_code == 405
