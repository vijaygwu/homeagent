"""One rule, one place (W-9). A bill's status, an email's status and
whether a reconciliation is current are each worked out by one function of
the app that owns them. The existing endpoints call those functions, and
the work items give the same answer as the endpoints for rows in every
state. Where the rule is also written as a query, the query gives the
function's answer.
"""

from typing import Any
from uuid import UUID

import pytest

from actions.models import Proposal
from actions.tests.world import World
from agents import api as agents_api
from agents.api import email_status, emails_with_status
from agents.models import InboundEmail, InvoiceCoding
from agents.tests.support import Inbox
from audit import api as audit_api
from conftest import ApiClient
from ledger import api as ledger_api
from ledger.bank import figures
from ledger.models import BankReconciliation, VendorBill
from ledger.status import (
    BILL_STATUS_JOINS,
    BILL_STATUS_SQL,
    bill_status,
    reconciliation_is_current,
)
from ledger.tests.banking import insert_reconciliation, reconcile
from ledger.tests.books import Books, new_books, run_sql
from ledger.tests.documents import new_vendor
from ledger.tests.payments import approve, new_bill, pay_bill, raw_vendor_payment
from work.tests.support import (
    OPENING,
    banked_books,
    emails_in_every_state,
    items_of,
    late_entry,
    queue,
    quiet_statement,
)

BILL_STATUSES = ("open", "approved", "paid")
EMAIL_STATUSES = ("new", "proposed", "needs_person", "approved", "rejected")


def _bills_in_every_state(world: World) -> tuple[Books, dict[str, UUID]]:
    """Books with a bill in each state a bill can be in: open, approved,
    approved and paid, and paid with no approval, which only raw SQL can
    make."""
    admin = world.admin
    books = new_books(admin, operating=100_000)
    vendor_id = new_vendor(admin)
    bills = {
        "open": new_bill(admin, books, vendor_id, 1_100, "2025-03-01"),
        "approved": new_bill(admin, books, vendor_id, 1_200, "2025-03-02"),
        "approved and paid": new_bill(admin, books, vendor_id, 1_300, "2025-03-03"),
        "paid, not approved": new_bill(admin, books, vendor_id, 1_400, "2025-03-04"),
    }
    approve(world.actors["manager"], bills["approved"], "2025-03-05")
    approve(world.actors["manager"], bills["approved and paid"], "2025-03-05")
    pay_bill(
        world.actors["accountant"], bills["approved and paid"], "2025-03-06", 1_300
    )
    raw_vendor_payment(
        books, bills["paid, not approved"], vendor_id, "2025-03-06", 1_400
    )
    return books, bills


def _endpoint_bills(client: ApiClient, association_id: UUID) -> dict[str, str]:
    """Each bill's status as the bills endpoint gives it, by invoice
    number."""
    response = client.get(f"/api/associations/{association_id}/bills")
    assert response.status_code == 200
    return {item["invoice_number"]: item["status"] for item in response.json()["items"]}


@pytest.mark.django_db
def test_the_work_items_and_the_bills_endpoint_agree_on_every_bill(
    world: World,
) -> None:
    """protects=W-9: a bill waits for its approval exactly when the bills
    page calls it Open and for its payment exactly when the page calls it
    Approved, because both read one rule; and the rule as a query selects
    the bills the rule as a function names;
    fails_when=for a bill in any state the work items and the bills
    endpoint disagree, or `BILL_STATUS_SQL` and `bill_status` do;
    no_claim=four bills, one in each state; a payment with no approval is
    written by raw SQL.
    """
    books, bills = _bills_in_every_state(world)
    association_id = books.association_id
    numbers = dict(VendorBill.objects.values_list("id", "invoice_number"))
    client = world.client("read_only")

    listed = _endpoint_bills(client, association_id)
    assert {state: listed[numbers[bill_id]] for state, bill_id in bills.items()} == {
        "open": "open",
        "approved": "approved",
        "approved and paid": "paid",
        "paid, not approved": "paid",
    }
    body = queue(client, association_id=association_id)
    for kind, status in (("bill_to_approve", "open"), ("bill_to_pay", "approved")):
        assert {entry["invoice_number"] for entry in items_of(body, kind)} == {
            number for number, shown in listed.items() if shown == status
        }, kind

    # The function and the query, on the rows themselves: each bill is
    # selected by the condition of exactly the status the function gives
    # it, from whether it has an approval and whether it has a payment.
    selected = {
        status: {
            bill_id
            for (bill_id,) in run_sql(
                f"SELECT b.id FROM vendor_bill b {BILL_STATUS_JOINS} "
                f"WHERE b.association_id = %s{BILL_STATUS_SQL[status]}",
                [association_id],
            )
        }
        for status in BILL_STATUSES
    }
    rows = run_sql(
        "SELECT b.id, "
        "EXISTS (SELECT 1 FROM vendor_bill_approval a WHERE a.bill_id = b.id), "
        "EXISTS (SELECT 1 FROM vendor_payment p WHERE p.bill_id = b.id) "
        "FROM vendor_bill b WHERE b.association_id = %s",
        [association_id],
    )
    assert len(rows) == 4
    assert {(approved, paid) for _, approved, paid in rows} == {
        (False, False),
        (True, False),
        (True, True),
        (False, True),
    }
    for bill_id, approved, paid in rows:
        named = bill_status(approved=approved, paid=paid)
        assert [status for status in BILL_STATUSES if bill_id in selected[status]] == [
            named
        ]
    # The function alone, on every pair.
    assert bill_status(approved=False, paid=False) == "open"
    assert bill_status(approved=True, paid=False) == "approved"
    assert bill_status(approved=True, paid=True) == "paid"
    assert bill_status(approved=False, paid=True) == "paid"


@pytest.mark.django_db
def test_the_work_items_and_the_inbox_agree_on_every_email(inbox: Inbox) -> None:
    """protects=W-9: an email is in a person's work exactly when the inbox
    calls it New or Needs a person, and its proposal is exactly when the
    inbox calls it Proposed, because both read one rule; and the rule as a
    query selects the emails the rule as a function names;
    fails_when=for an email in any state the work items and the inbox's
    endpoint disagree, or `emails_with_status` and `email_status` do;
    no_claim=six emails, one in each of the five states and the fixture's;
    the stand-in model codes them.
    """
    emails = emails_in_every_state(inbox)
    client = inbox.world.client("read_only")
    response = client.get("/api/invoice-emails")
    assert response.status_code == 200
    listed = {item["subject"]: item["status"] for item in response.json()["items"]}
    assert len(listed) == 6
    assert set(listed.values()) == set(EMAIL_STATUSES)

    body = queue(client, scope="all")
    assert {entry["title"] for entry in items_of(body, "invoice_email")} == {
        subject
        for subject, status in listed.items()
        if status in ("new", "needs_person")
    }
    # The proposals that came of an email lead to the inbox: there is one
    # for each email the inbox calls Proposed.
    assert len(
        [
            entry
            for entry in items_of(body, "proposal")
            if entry["target"]["page"] == "invoices"
        ]
    ) == len([status for status in listed.values() if status == "proposed"])

    # The function and the query, on the rows themselves: each email is
    # selected by the condition of exactly the status the function gives
    # it, from its coding and that coding's proposal.
    selected = {
        status: set(
            InboundEmail.objects.filter(emails_with_status(status)).values_list(
                "id", flat=True
            )
        )
        for status in EMAIL_STATUSES
    }
    codings = {
        email_id: (outcome, proposal_id)
        for email_id, outcome, proposal_id in InvoiceCoding.objects.values_list(
            "email_id", "outcome", "proposal_id"
        )
    }
    proposals = dict(Proposal.objects.values_list("id", "status"))
    named_states = set()
    for email_id in InboundEmail.objects.values_list("id", flat=True):
        outcome, proposal_id = codings.get(email_id, (None, None))
        named = email_status(
            outcome, None if proposal_id is None else proposals[proposal_id]
        )
        named_states.add(named)
        assert [
            status for status in EMAIL_STATUSES if email_id in selected[status]
        ] == [named], email_id
    assert named_states == set(EMAIL_STATUSES)
    assert selected["new"] == {emails["new"]}


@pytest.mark.django_db
def test_the_work_items_and_the_bank_page_agree_on_every_reconciliation(
    world: World,
) -> None:
    """protects=W-9: a statement of an open month waits to be reconciled
    exactly when the bank page says Not reconciled or Needs reconciling
    again, because both read one rule from the latest reconciliation;
    fails_when=for a statement in any state the work items and the
    reconciliation endpoint disagree: with no reconciliation, with a
    current one, with one a late entry made stale, with a stale one after a
    current one, or with a current one after a stale one;
    no_claim=five associations with one bank account each and statements
    with no line; the two states that need an older reconciliation of
    other figures are written by raw SQL.
    """
    admin = world.admin
    client = world.client("read_only")
    role = "operating_cash"
    right = (OPENING[role], OPENING[role], 0, 0)
    wrong = (OPENING[role], OPENING[role] - 1, 0, 1)
    expected: dict[str, tuple[UUID, UUID, str | None]] = {}

    made_books: dict[str, Books] = {}

    def made(state: str, shown: str | None) -> tuple[Books, UUID]:
        books, accounts = banked_books(world, role)
        statement_id = quiet_statement(admin, accounts[role], role)
        expected[state] = (books.association_id, accounts[role], shown)
        made_books[state] = books
        return books, statement_id

    made("none", "none")
    _, statement_id = made("current", None)
    reconcile(admin, statement_id)
    books, statement_id = made("stale by a late entry", "stale")
    reconcile(admin, statement_id)
    late_entry(admin, books)
    # A reconciliation of the right figures, and a later one of others: the
    # latest counts, so it is stale.
    books, statement_id = made("stale after current", "stale")
    reconcile(admin, statement_id)
    insert_reconciliation(books, statement_id, wrong)
    # The other way round: current.
    books, statement_id = made("current after stale", None)
    insert_reconciliation(books, statement_id, wrong)
    reconcile(admin, statement_id)
    assert BankReconciliation.objects.filter(statement_id=statement_id).count() == 2

    for state, (association_id, account_id, shown) in expected.items():
        response = client.get(
            f"/api/bank-accounts/{account_id}/reconciliation", {"period": "2025-01"}
        )
        assert response.status_code == 200, state
        reconciliation = response.json()["reconciliation"]
        # What the bank page says of it.
        if reconciliation is None:
            said = "none"
        elif reconciliation["current"]:
            said = None
        else:
            said = "stale"
        assert said == shown, state
        # What the work items say of it.
        items = items_of(
            queue(client, association_id=association_id), "bank_to_reconcile"
        )
        assert [entry["reconciliation"] for entry in items] == (
            [] if shown is None else [shown]
        ), state

    # The function alone: the four figures stored against the four now.
    books = made_books["current"]
    now = figures(books.association_id, books.accounts[role].id, _last_day(books))
    assert reconciliation_is_current(right, OPENING[role], now) is True
    assert reconciliation_is_current(wrong, OPENING[role], now) is False
    assert reconciliation_is_current(right, OPENING[role] + 1, now) is False


def _last_day(books: Books) -> Any:
    return books.periods["2025-01"].last_day


@pytest.mark.django_db
def test_the_existing_endpoints_call_the_lifted_functions(
    inbox: Inbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=W-9: the bills page, the bank page, the inbox and the
    audit log each take their answer from the one function, so that a
    change to the rule reaches them and the work items together;
    fails_when=one of the four endpoints still works its answer out by
    itself: its answer does not follow the function when the function is
    replaced;
    no_claim=each function is replaced by one that gives a fixed answer;
    what the real functions answer is held by the three tests above and by
    each endpoint's own tests, which are unchanged.
    """
    world = inbox.world
    client = world.client("admin")
    books, bills = _bills_in_every_state(world)
    emails = emails_in_every_state(inbox)

    # A bill's status.
    monkeypatch.setattr(ledger_api, "bill_status", lambda approved, paid: "paid")
    assert set(_endpoint_bills(client, books.association_id).values()) == {"paid"}
    monkeypatch.setattr(
        ledger_api,
        "BILL_STATUS_SQL",
        {**BILL_STATUS_SQL, "open": BILL_STATUS_SQL["paid"]},
    )
    response = client.get(
        f"/api/associations/{books.association_id}/bills", {"status": "open"}
    )
    assert len(response.json()["items"]) == 2
    assert len(bills) == 4

    # Whether a reconciliation is current: the fixture's one, which is.
    account_id = world.company.bank_account_id
    url = f"/api/bank-accounts/{account_id}/reconciliation"
    assert client.get(url, {"period": "2025-01"}).json()["reconciliation"]["current"]
    monkeypatch.setattr(
        ledger_api, "reconciliation_is_current", lambda stored, closing, books: False
    )
    shown = client.get(url, {"period": "2025-01"}).json()["reconciliation"]
    assert shown["current"] is False

    # An email's status, in the list, in one email, and as the filter.
    monkeypatch.setattr(
        agents_api, "email_status", lambda outcome, proposal: "rejected"
    )
    listed = client.get("/api/invoice-emails").json()["items"]
    assert {item["status"] for item in listed} == {"rejected"}
    one = client.get(f"/api/invoice-emails/{emails['new']}").json()
    assert one["status"] == "rejected"
    monkeypatch.setattr(
        agents_api, "emails_with_status", lambda status: emails_with_status("new")
    )
    filtered = client.get("/api/invoice-emails", {"status": "approved"}).json()
    assert [item["id"] for item in filtered["items"]] == [str(emails["new"])]

    # The label of an audit entry's actor.
    monkeypatch.setattr(
        audit_api,
        "actor_labels",
        lambda entries: {entry.id: "somebody" for entry in entries},
    )
    entries = client.get("/api/audit", {"limit": 5}).json()["items"]
    assert {entry["actor_label"] for entry in entries} == {"somebody"}
