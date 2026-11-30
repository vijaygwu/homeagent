"""The bills that wait for a person (docs/specs/u2-bills-and-trial-balance.md,
U2-1 to U2-3 and the list's and the summary's part of U2-8): an
association's list gives each bill's account and takes `status=waiting`,
and the summary counts and sums the bills to approve and to pay.
"""

from dataclasses import dataclass
from typing import Any
from uuid import UUID

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.tests.world import World, table_counts
from conftest import ApiClient, TwoCompanies
from ledger import api as ledger_api
from ledger.api import MAX_SAFE_CENTS, BillSummaryRow
from ledger.status import (
    BILL_STATUS_JOINS,
    BILL_STATUS_SQL,
    BILL_WAITING_SQL,
    bill_status,
)
from ledger.tests.books import Books, new_books, run_sql
from ledger.tests.documents import new_vendor, raw_bill
from ledger.tests.payments import approve, new_bill, pay_bill, raw_vendor_payment
from tenancy.context import set_company

TOO_LARGE = {"detail": "figure too large"}
CHANGING = ("INSERT", "UPDATE", "DELETE", "TRUNCATE")


def _list_url(association_id: UUID) -> str:
    return f"/api/associations/{association_id}/bills"


def _summary_url(association_id: UUID) -> str:
    return f"/api/associations/{association_id}/bills/summary"


def _get(client: ApiClient, url: str, **query: Any) -> Any:
    response = client.get(url, query)
    assert response.status_code == 200, response.content
    return response.json()


def _listed(client: ApiClient, association_id: UUID, **query: Any) -> list[Any]:
    """Every item the list gives under `query`, all its pages together."""
    items: list[Any] = []
    cursor: str | None = None
    for _ in range(100):
        asked = dict(query) if cursor is None else {**query, "cursor": cursor}
        body = _get(client, _list_url(association_id), **asked)
        items += body["items"]
        cursor = body["next_cursor"]
        if cursor is None:
            return items
    raise AssertionError("the list did not end")


@dataclass(frozen=True)
class Bill:
    """One bill the test recorded, and what the list should say of it."""

    id: UUID
    invoice_date: str
    amount_cents: int
    status: str
    account: dict[str, str]
    fund: str


LANDSCAPING = {"code": "6100", "name": "Landscaping"}
PLUMBING = {"code": "6200", "name": "Plumbing"}
ROOFING = {"code": "7100", "name": "Roofing"}
PAINTING = {"code": "7200", "name": "Painting"}


def _every_state(world: World, cents: int = 1_000) -> tuple[Books, list[Bill]]:
    """Books with bills in each state a bill can be in, as
    `work/tests/test_one_rule.py` makes them: open, approved, approved and
    paid, and paid with no approval, which only raw SQL can make. There are
    two open and two approved, in both funds, and the amounts all differ by
    `cents`, so that a figure which took a bill for another shows."""
    admin = world.admin
    books = new_books(admin, operating=100 * cents, reserve=100 * cents)
    plumber, roofer = new_vendor(admin), new_vendor(admin, "roofing")
    made: list[Bill] = []

    def bill(
        number: int,
        invoice_date: str,
        role: str,
        account: dict[str, str],
        status: str,
    ) -> UUID:
        fund = "reserve" if account["code"].startswith("7") else "operating"
        vendor_id = roofer if fund == "reserve" else plumber
        amount = number * cents + number
        bill_id = new_bill(admin, books, vendor_id, amount, invoice_date, role)
        made.append(Bill(bill_id, invoice_date, amount, status, account, fund))
        return bill_id

    bill(1, "2025-03-01", "expense_landscaping", LANDSCAPING, "open")
    approved = bill(2, "2025-03-02", "expense_roofing", ROOFING, "approved")
    paid = bill(3, "2025-03-03", "expense_plumbing", PLUMBING, "paid")
    unapproved = bill(4, "2025-03-04", "expense_plumbing", PLUMBING, "paid")
    # Two more that wait, one of them on a day another bill has, so that
    # the order within a day shows.
    bill(5, "2025-03-05", "expense_painting", PAINTING, "open")
    also_approved = bill(
        6, "2025-03-02", "expense_landscaping", LANDSCAPING, "approved"
    )
    manager, accountant = world.actors["manager"], world.actors["accountant"]
    approve(manager, approved, "2025-03-05")
    approve(manager, also_approved, "2025-03-05")
    approve(manager, paid, "2025-03-05")
    pay_bill(accountant, paid, "2025-03-06", 3 * cents + 3)
    raw_vendor_payment(books, unapproved, plumber, "2025-03-06", 4 * cents + 4)
    return books, made


def _newest_first(bills: list[Bill]) -> list[str]:
    """The ids in the list's order, worked out here: the newest invoice
    date first, and within a date the largest id first."""
    return [
        str(bill.id)
        for bill in sorted(
            bills, key=lambda bill: (bill.invoice_date, bill.id), reverse=True
        )
    ]


def _due_first(bills: list[Bill]) -> list[str]:
    """The ids in the list's order under a status that waits, worked out
    here: the bill due first, and within a due day the smallest id first.
    No due day is stored for these bills, so each is due thirty days after
    its invoice date, and the order by due day is the order by invoice
    date, the oldest first."""
    return [
        str(bill.id)
        for bill in sorted(bills, key=lambda bill: (bill.invoice_date, bill.id))
    ]


# --- U2-1: the list ---------------------------------------------------------------


@pytest.mark.django_db
def test_the_list_gives_each_bills_account_and_the_bills_that_wait(
    world: World,
) -> None:
    """protects=U2-1: a person who approves sees the account each bill is
    coded to, and the list under `waiting` is exactly the bills to approve
    and to pay, newest first, one page after the other;
    fails_when=an item has no `account` or another bill's, for an operating
    or for a reserve bill; `waiting` lists a paid bill, a bill with a
    payment and no approval among them, or leaves an open or an approved
    one out; its pages hold a bill twice or miss one; no `status` no longer
    lists every bill; or a vendor's bills take `waiting`;
    no_claim=six bills in one association, one of them paid with no
    approval by raw SQL; the order is by invoice date and then id.
    """
    books, bills = _every_state(world)
    association_id = books.association_id
    client = world.client("read_only")

    # No status still lists every bill, each with its account.
    every = _listed(client, association_id)
    assert [item["id"] for item in every] == _newest_first(bills)
    by_id = {str(bill.id): bill for bill in bills}
    for item in every:
        bill = by_id[item["id"]]
        assert item["account"] == bill.account, item["invoice_number"]
        assert item["fund"] == bill.fund
        assert item["status"] == bill.status
    assert {item["account"]["code"] for item in every} == {
        "6100",
        "6200",
        "7100",
        "7200",
    }

    # Waiting is what open and approved list, and nothing else.
    waiting = _listed(client, association_id, status="waiting")
    open_ids = [item["id"] for item in _listed(client, association_id, status="open")]
    approved_ids = [
        item["id"] for item in _listed(client, association_id, status="approved")
    ]
    assert len(open_ids) == 2 and len(approved_ids) == 2
    assert sorted(item["id"] for item in waiting) == sorted(open_ids + approved_ids)
    assert [item["id"] for item in waiting] == _due_first(
        [bill for bill in bills if bill.status != "paid"]
    )
    assert {item["status"] for item in waiting} == {"open", "approved"}
    # The bill with a payment and no approval is paid, and does not wait.
    (unapproved,) = [
        item for item in every if item["status"] == "paid" and item["approval"] is None
    ]
    assert unapproved["id"] not in [item["id"] for item in waiting]
    # The two lists hold the same bills, each once: `every` stands newest
    # first and `waiting` by due day, whose order is held above.
    assert sorted(item["id"] for item in waiting) == sorted(
        item["id"] for item in every if item["status"] != "paid"
    )

    # One bill to a page: four pages, with none twice or missing, and no
    # cursor after the last.
    pages: list[Any] = []
    cursor: str | None = None
    while True:
        query: dict[str, Any] = {"status": "waiting", "limit": 1}
        if cursor is not None:
            query["cursor"] = cursor
        body = _get(client, _list_url(association_id), **query)
        pages.append(body)
        assert len(pages) <= 4
        cursor = body["next_cursor"]
        if cursor is None:
            break
    assert [len(body["items"]) for body in pages] == [1, 1, 1, 1]
    assert [body["items"][0] for body in pages] == waiting

    # A vendor's bills keep their own parameters: `waiting` is no status
    # there.
    for vendor_id in {item["vendor"]["id"] for item in every}:
        url = f"/api/vendors/{vendor_id}/bills"
        assert client.get(url, {"status": "waiting"}).status_code == 422
        assert client.get(url, {"status": "open"}).status_code == 200
    # And the association's list still refuses what is no status.
    for status in ("overdue", "Waiting", ""):
        response = client.get(_list_url(association_id), {"status": status})
        assert response.status_code == 422, status


# --- U2-2: the summary ------------------------------------------------------------


def _figures(items: list[Any]) -> dict[str, int]:
    return {
        "count": len(items),
        "amount_cents": sum(item["amount_cents"] for item in items),
    }


@pytest.mark.django_db
def test_the_summary_counts_and_sums_what_the_list_gives(world: World) -> None:
    """protects=U2-2: the three figures at the top of the bills page are the
    bills the list shows under Open and under Approved, and the two
    together, for that association alone;
    fails_when=a count or a sum of `open` or of `approved` differs from the
    items the list gives under that status, `waiting` is not the two
    together, a paid bill is counted, another association's bills are
    counted, or a ledger with no bill does not read zero;
    no_claim=two associations of one company with six bills each, in every
    state; amounts of a few thousand cents.
    """
    first, first_bills = _every_state(world, cents=1_000)
    second, second_bills = _every_state(world, cents=70_000)
    empty = new_books(world.admin)
    client = world.client("read_only")

    summaries = {}
    for books in (first, second):
        association_id = books.association_id
        summary = _get(client, _summary_url(association_id))
        assert set(summary) == {"open", "approved", "waiting", "overdue"}
        for status in ("open", "approved"):
            listed = _listed(client, association_id, status=status)
            assert summary[status] == _figures(listed), status
        assert summary["waiting"] == _figures(
            _listed(client, association_id, status="waiting")
        )
        assert summary["waiting"] == {
            "count": summary["open"]["count"] + summary["approved"]["count"],
            "amount_cents": summary["open"]["amount_cents"]
            + summary["approved"]["amount_cents"],
        }
        summaries[association_id] = summary

    # Written out for the first: bills 1 and 5 are open and 2 and 6
    # approved, each of its number of thousands of cents and its number.
    assert summaries[first.association_id] == {
        "open": {"count": 2, "amount_cents": 1_001 + 5_005},
        "approved": {"count": 2, "amount_cents": 2_002 + 6_006},
        "waiting": {"count": 4, "amount_cents": 14_014},
        # No day was asked, so nothing overdue is counted.
        "overdue": None,
    }
    assert sum(bill.amount_cents for bill in first_bills) == 21_021
    # The second association's bills are seventy times as large, and are
    # its own.
    assert summaries[second.association_id]["waiting"] == {
        "count": 4,
        "amount_cents": 14 * 70_000 + 14,
    }
    assert len(second_bills) == 6

    # A ledger with no bill has zeros, and the fixture's association, whose
    # one bill is paid, has them too.
    nothing = {"count": 0, "amount_cents": 0}
    zeros = {
        "open": nothing,
        "approved": nothing,
        "waiting": nothing,
        "overdue": None,
    }
    assert _get(client, _summary_url(empty.association_id)) == zeros
    assert _get(client, _summary_url(world.association_id)) == zeros


@pytest.mark.django_db
def test_the_summary_answers_500_for_a_figure_too_large(
    world: World, books: Books, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=U2-2: the summary refuses to answer with a sum a browser
    would not read exactly: 500 `{"detail": "figure too large"}`;
    fails_when=a sum of 9,007,199,254,740,992 cents is sent, as the sum of
    one state or as the two together when each is within the limit, or the
    largest figure a browser reads exactly is refused;
    no_claim=no command can record such a sum, so the function that reads
    the row is replaced, as for the trial balance.
    """
    client = world.client("admin")
    url = _summary_url(books.association_id)
    # What the replaced function answers: the one row of this list.
    answer = [BillSummaryRow(1, MAX_SAFE_CENTS, 0, 0)]
    monkeypatch.setattr(
        ledger_api, "bill_summary_row", lambda association_id: answer[0]
    )

    # The largest figure a browser reads exactly is sent as it is.
    assert MAX_SAFE_CENTS == 9007199254740991
    assert _get(client, url) == {
        "open": {"count": 1, "amount_cents": 9007199254740991},
        "approved": {"count": 0, "amount_cents": 0},
        "waiting": {"count": 1, "amount_cents": 9007199254740991},
        "overdue": None,
    }
    for too_large in (
        # One cent more, in either state.
        BillSummaryRow(1, MAX_SAFE_CENTS + 1, 0, 0),
        BillSummaryRow(0, 0, 1, MAX_SAFE_CENTS + 1),
        # Each within the limit, and the two together one cent over.
        BillSummaryRow(1, MAX_SAFE_CENTS, 1, 1),
    ):
        answer[0] = too_large
        response = client.get(url)
        assert response.status_code == 500, too_large
        assert response.json() == TOO_LARGE


# --- U2-3: one rule, one place ----------------------------------------------------


@pytest.mark.django_db
def test_what_waits_follows_the_one_rule_of_a_bills_state(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=U2-3 and vendor page rule 2: what waits is worked out from
    the one rule of a bill's state, so that a change to the rule reaches
    the list, the summary and the bills endpoint together;
    fails_when=`BILL_WAITING_SQL` selects a bill that `bill_status` does
    not call open or approved, or leaves such a bill out; the summary's
    figures do not follow `BILL_STATUS_SQL` when it is replaced, or the
    list under `waiting` does not follow `BILL_WAITING_SQL`;
    no_claim=six bills, in every state; each name is replaced by one that
    gives another answer, and what the real ones answer is held by the
    tests above.
    """
    books, bills = _every_state(world)
    association_id = books.association_id
    client = world.client("admin")
    set_company(world.company.id)

    # The condition, on the rows themselves: it selects exactly the bills
    # the function calls open or approved, from whether each has an
    # approval and whether it has a payment.
    selected = {
        bill_id
        for (bill_id,) in run_sql(
            f"SELECT b.id FROM vendor_bill b {BILL_STATUS_JOINS} "
            f"WHERE b.association_id = %s{BILL_WAITING_SQL}",
            [association_id],
        )
    }
    rows = run_sql(
        "SELECT b.id, "
        "EXISTS (SELECT 1 FROM vendor_bill_approval a WHERE a.bill_id = b.id), "
        "EXISTS (SELECT 1 FROM vendor_payment p WHERE p.bill_id = b.id) "
        "FROM vendor_bill b WHERE b.association_id = %s",
        [association_id],
    )
    assert len(rows) == 6
    assert {(approved, paid) for _, approved, paid in rows} == {
        (False, False),
        (True, False),
        (True, True),
        (False, True),
    }
    named = {
        bill_id
        for bill_id, approved, paid in rows
        if bill_status(approved=approved, paid=paid) in ("open", "approved")
    }
    assert selected == named
    assert selected == {bill.id for bill in bills if bill.status != "paid"}
    # It is made of the two fragments, and holds no condition of its own.
    assert BILL_STATUS_SQL["open"] in BILL_WAITING_SQL
    assert BILL_STATUS_SQL["approved"] in BILL_WAITING_SQL
    remainder = BILL_WAITING_SQL.replace(BILL_STATUS_SQL["open"], "").replace(
        BILL_STATUS_SQL["approved"], ""
    )
    assert remainder == " AND ((TRUE) OR (TRUE))"

    # The summary follows the fragments: with `open` given the condition
    # of `paid`, it counts the two paid bills as open.
    paid = [bill for bill in bills if bill.status == "paid"]
    before = _get(client, _summary_url(association_id))
    assert before["open"]["count"] == 2
    monkeypatch.setattr(
        ledger_api,
        "BILL_STATUS_SQL",
        {**BILL_STATUS_SQL, "open": BILL_STATUS_SQL["paid"]},
    )
    after = _get(client, _summary_url(association_id))
    assert after["open"] == {
        "count": 2,
        "amount_cents": sum(bill.amount_cents for bill in paid),
    }
    assert after["open"] != before["open"]
    assert after["approved"] == before["approved"]
    monkeypatch.setattr(ledger_api, "BILL_STATUS_SQL", BILL_STATUS_SQL)

    # The list under `waiting` follows the one name: given the condition
    # of `paid`, it lists the paid bills.
    monkeypatch.setattr(ledger_api, "BILL_WAITING_SQL", BILL_STATUS_SQL["paid"])
    waiting = _listed(client, association_id, status="waiting")
    assert [item["id"] for item in waiting] == _due_first(paid)
    # The other filters are as they were.
    assert len(_listed(client, association_id, status="open")) == 2


# --- U2-8: nothing is written, and the statements are counted ------------------------


@pytest.mark.django_db
def test_the_list_and_the_summary_change_nothing(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=U2-8: reading the bills that wait and their summary writes
    nothing, reads no audit entry and no date of today, and the summary is
    one statement over the bills however many they are;
    fails_when=a read inserts, updates or deletes anything but the session,
    a table's row count moves, a statement names `audit_entry` or
    `CURRENT_DATE`, the summary asks once per bill or per state, or either
    address accepts a POST;
    no_claim=three bills and then three hundred more, written by raw SQL as
    the command writes them; how long the statement takes is not measured
    here.
    """
    admin = world.admin
    books = new_books(admin, operating=100_000)
    association_id = books.association_id
    vendor_id = new_vendor(admin)
    still_open = new_bill(admin, books, vendor_id, 1_100, "2025-03-01")
    approved = new_bill(admin, books, vendor_id, 1_200, "2025-03-02")
    paid = new_bill(admin, books, vendor_id, 1_300, "2025-03-03")
    approve(world.actors["manager"], approved, "2025-03-05")
    approve(world.actors["manager"], paid, "2025-03-05")
    pay_bill(world.actors["accountant"], paid, "2025-03-06", 1_300)
    client = world.client("read_only")
    set_company(world.company.id)
    counts = table_counts()

    def statements(url: str, **query: Any) -> list[str]:
        with CaptureQueriesContext(connection) as captured:
            _get(client, url, **query)
        every = [entry["sql"] for entry in captured.captured_queries]
        written = [sql for sql in every if sql.lstrip().upper().startswith(CHANGING)]
        # The session is the only thing a read may touch.
        assert all("django_session" in sql for sql in written), written
        for sql in every:
            assert "audit_entry" not in sql, sql
            assert "current_date" not in sql.lower(), sql
        return every

    def naming_bills(every: list[str]) -> list[str]:
        return [sql for sql in every if "vendor_bill" in sql]

    few = statements(_summary_url(association_id))
    assert len(naming_bills(few)) == 1
    (statement,) = naming_bills(few)
    for table in ("vendor_bill_approval", "vendor_payment"):
        assert table in statement
    assert len(naming_bills(statements(_list_url(association_id)))) == 1
    waiting = statements(_list_url(association_id), status="waiting", limit=1)
    assert len(naming_bills(waiting)) == 1
    set_company(world.company.id)
    assert table_counts() == counts

    # Three hundred more bills, open: the summary is still one statement,
    # and as many statements in all.
    for number in range(300):
        raw_bill(books, vendor_id, "2025-03-10", 100 + number)
    counts = table_counts()
    many = statements(_summary_url(association_id))
    assert len(naming_bills(many)) == 1
    assert len(many) == len(few)
    summary = _get(client, _summary_url(association_id))
    assert summary["open"] == {
        "count": 301,
        "amount_cents": 1_100 + sum(100 + number for number in range(300)),
    }
    assert summary["approved"] == {"count": 1, "amount_cents": 1_200}
    assert still_open != approved

    set_company(world.company.id)
    assert table_counts() == counts
    for url in (_list_url(association_id), _summary_url(association_id)):
        assert client.post(url, {}).status_code == 405, url
    # Another company's association has a ledger and a bill of its own, and
    # neither reading answers for it.
    other = two_companies.b.association_ids[0]
    for url in (_list_url(other), _summary_url(other)):
        assert client.get(url).status_code == 404, url
