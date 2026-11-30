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
from agents.invoice import code_emails
from agents.model import StandInInvoiceModel
from agents.models import EmailHandling, InboundEmail, InvoiceCoding
from agents.tests.support import Inbox
from agents.tests.test_inbox_by_hand import (
    bill_payload,
    record_by_hand,
    record_under_key,
    set_email_aside,
)
from audit import api as audit_api
from conftest import ApiClient, executed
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
    board,
    counts_of,
    emails_a_person_finished,
    emails_in_every_state,
    items_of,
    late_entry,
    queue,
    quiet_statement,
)

BILL_STATUSES = ("open", "approved", "paid")
EMAIL_STATUSES = (
    "new",
    "proposed",
    "needs_person",
    "approved",
    "rejected",
    "recorded_by_hand",
    "set_aside",
)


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
    no_claim=six bills, one in each state and two approved ones more; a
    payment with no approval is written by raw SQL.
    """
    books, bills = _bills_in_every_state(world)
    # Two approved bills more, so that no two states hold the same number
    # of bills: one open, three approved and two paid. A bill counted under
    # the wrong state then changes a count.
    for amount_cents in (1_500, 1_600):
        more = new_bill(
            world.admin, books, new_vendor(world.admin), amount_cents, "2025-03-07"
        )
        approve(world.actors["manager"], more, "2025-03-08")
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
    # Each kind is one line, whose count is the number of bills the bills
    # endpoint gives that status.
    shown = list(listed.values())
    assert [shown.count(status) for status in BILL_STATUSES] == [1, 3, 2]
    for kind, status in (("bill_to_approve", "open"), ("bill_to_pay", "approved")):
        assert [entry["count"] for entry in items_of(body, kind)] == [
            shown.count(status)
        ], kind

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
    assert len(rows) == 6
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
    no_claim=nine emails, one in each of the seven states and the
    fixture's two; the stand-in model codes five of them, and a manager
    records the bill of one by hand and sets one aside.
    """
    emails = {**emails_in_every_state(inbox), **emails_a_person_finished(inbox)}
    client = inbox.world.client("read_only")
    response = client.get("/api/invoice-emails")
    assert response.status_code == 200
    listed = {item["subject"]: item["status"] for item in response.json()["items"]}
    assert len(listed) == 9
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
    # it, from what a person did with it, its coding and that coding's
    # proposal.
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
    # The kind of each email's handling, read from `email_handling`.
    handlings = dict(EmailHandling.objects.values_list("email_id", "kind"))
    named_states = set()
    for email_id in InboundEmail.objects.values_list("id", flat=True):
        outcome, proposal_id = codings.get(email_id, (None, None))
        named = email_status(
            handlings.get(email_id),
            outcome,
            None if proposal_id is None else proposals[proposal_id],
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
        agents_api, "email_status", lambda handling, outcome, proposal: "rejected"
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


@pytest.mark.django_db
def test_the_inbox_as_it_opens_holds_the_emails_work_holds(inbox: Inbox) -> None:
    """protects=U4-8: the emails the inbox opens on are exactly those Work
    holds, as an email or as the proposal of its coding, so a person who
    comes from Work finds the row of what they opened;
    fails_when=an email under `status=waiting` is the target of no item of
    the queue under `all`, or an item's target names an email that is not
    under `waiting`: as when `waiting` leaves a new email out or lets an
    approved one through, or an email whose coding waits is counted twice;
    no_claim=six emails, one in each of the five states and the fixture's;
    the stand-in model codes them.
    """
    emails = emails_in_every_state(inbox)
    client = inbox.world.client("read_only")
    response = client.get("/api/invoice-emails", {"status": "waiting"})
    assert response.status_code == 200
    waiting = [item["id"] for item in response.json()["items"]]
    assert len(waiting) == len(set(waiting)) == 4

    body = queue(client, scope="all")
    as_emails = [
        entry["target"]["email_id"] for entry in items_of(body, "invoice_email")
    ]
    as_proposals = [
        entry["target"]["email_id"]
        for entry in items_of(body, "proposal")
        if entry["target"]["page"] == "invoices"
    ]
    # Each once: three as an email, and one as the proposal of its coding.
    assert sorted([*as_emails, *as_proposals]) == sorted(waiting)
    assert as_proposals == [str(emails["proposed"])]
    assert str(emails["new"]) in as_emails and str(emails["needs_person"]) in as_emails
    assert None not in as_emails
    for finished in ("approved", "rejected"):
        assert str(emails[finished]) not in waiting


@pytest.mark.django_db
def test_waiting_is_made_of_the_statuses_rule(
    inbox: Inbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=U4-8 and work rule 2: which emails are not finished is made
    of the conditions of the one rule of an email's status, and of no
    condition of its own, so that a change to the rule reaches the list
    the inbox opens on;
    fails_when=the list under `status=waiting` does not follow
    `agents.api.emails_with_status` when that function is replaced: as when
    the condition of `waiting` is written out again;
    no_claim=the function is replaced by one that gives the condition of
    `approved` whatever it is asked; what the real one gives is held by the
    test above and by the inbox's own tests.
    """
    emails = emails_in_every_state(inbox)
    client = inbox.world.client("admin")
    before = client.get("/api/invoice-emails", {"status": "waiting"}).json()["items"]
    assert str(emails["approved"]) not in [item["id"] for item in before]
    assert len(before) == 4

    monkeypatch.setattr(
        agents_api, "emails_with_status", lambda status: emails_with_status("approved")
    )
    after = client.get("/api/invoice-emails", {"status": "waiting"}).json()["items"]
    # The approved email alone, with its own status and not `waiting`.
    assert [(item["id"], item["status"]) for item in after] == [
        (str(emails["approved"]), "approved")
    ]


# --- docs/specs/i2-a-next-step-in-the-inbox.md -----------------------------------


def _email_states(client: ApiClient) -> dict[str, str]:
    """Every email of the list, by its id, with the status the list gives
    it."""
    response = client.get("/api/invoice-emails", {"limit": 200})
    assert response.status_code == 200
    return {item["id"]: item["status"] for item in response.json()["items"]}


@pytest.mark.django_db
def test_what_a_person_did_comes_first_in_an_emails_status(inbox: Inbox) -> None:
    """protects=I2-11 and work rule 2: an email a person finished reads as
    what the person did, whatever its coding and its proposal say, in the
    list, in the reading of the one email, by the function and by the
    condition;
    fails_when=an email a person set aside whose coding needs a person
    still reads `needs_person`, or one whose bill a person recorded while
    its proposal waits still reads `proposed`; the list, the reading of
    one email and `email_status` disagree on one of them; one of them is
    selected by the condition of another status than its own, or by two,
    as when `needs_person` still selects a finished email; or the list
    filtered by `recorded_by_hand` or by `set_aside` holds other emails
    than those of that status, as the approved ones;
    no_claim=an email in each of the seven states and the fixture's two,
    with two more a person finished after the stand-in coded them: one
    that needed a person and was set aside, and one whose proposal still
    waits and whose bill was recorded by hand.
    """
    world = inbox.world
    manager = world.actors["manager"]
    emails = {**emails_in_every_state(inbox), **emails_a_person_finished(inbox)}
    # Finished after the agent stopped, and after the agent proposed.
    handed = inbox.take_in(number="GW-HS", bill_to="Property Manager")
    decided = inbox.take_in(number="GW-PB")
    code_emails(inbox.company_id, [handed, decided], StandInInvoiceModel())
    assert (
        InvoiceCoding.objects.get(email_id=handed).outcome,
        InvoiceCoding.objects.get(email_id=decided).outcome,
    ) == ("needs_person", "proposed")
    set_email_aside(handed, manager, "duplicate")
    record_by_hand(inbox, decided, manager, "GW-PB-HAND")
    assert (
        Proposal.objects.values_list("status", flat=True).get(
            invoicecoding__email_id=decided
        )
        == "pending"
    )
    expected = {
        **{str(email_id): state for state, email_id in emails.items()},
        str(handed): "set_aside",
        str(decided): "recorded_by_hand",
        str(world.company.email_id): "needs_person",
        str(world.company.set_aside_email_id): "set_aside",
    }
    client = world.client("read_only")

    # The list, the reading of one email, the function and the condition.
    assert _email_states(client) == expected
    handlings = dict(EmailHandling.objects.values_list("email_id", "kind"))
    codings = {
        email_id: (outcome, proposal)
        for email_id, outcome, proposal in InvoiceCoding.objects.values_list(
            "email_id", "outcome", "proposal__status"
        )
    }
    for email_id, state in expected.items():
        one = client.get(f"/api/invoice-emails/{email_id}").json()
        assert one["status"] == state, email_id
        outcome, proposal = codings.get(UUID(email_id), (None, None))
        assert email_status(handlings.get(UUID(email_id)), outcome, proposal) == state
        assert [
            status
            for status in EMAIL_STATUSES
            if InboundEmail.objects.filter(emails_with_status(status), pk=email_id)
        ] == [state], email_id
    # What a person did comes first, whatever the two other values are.
    for outcome, proposal in (
        (None, None),
        ("needs_person", None),
        ("proposed", "pending"),
        ("proposed", "approved"),
        ("proposed", "rejected"),
    ):
        for kind in ("recorded_by_hand", "set_aside"):
            assert email_status(kind, outcome, proposal) == kind
    # The list filtered by each of the two new values.
    for status in ("recorded_by_hand", "set_aside"):
        response = client.get("/api/invoice-emails", {"status": status})
        assert response.status_code == 200
        items = response.json()["items"]
        assert {item["id"] for item in items} == {
            email_id for email_id, state in expected.items() if state == status
        }, status
        assert {item["status"] for item in items} == {status}
    assert len([state for state in expected.values() if state == "set_aside"]) == 3


@pytest.mark.django_db
def test_work_and_the_shell_count_an_email_until_a_person_finished_it(
    inbox: Inbox,
) -> None:
    """protects=I2-18, work rule 2 and look rule 4: Work, the board and the
    count beside Invoice inbox follow the one rule with no line of their
    own changed: an email a person finished is counted by none of them,
    and one whose bill is recorded and not yet named by all three;
    fails_when=the queue's invoice emails are not those the inbox calls
    New or Needs a person; the queue's count, the board's `unplaced` or
    `invoice_emails` of `GET /api/work/waiting` does not fall by one when
    an email is set aside, or by one more when another's bill is recorded
    and named; one of the three falls while the bill stands under the
    email's key and the email does not name it; or `work` does not fall
    with each email and rise by one for the bill that then waits to be
    approved;
    no_claim=a read-only person, who has no association assigned and so
    reads everybody's work; an email in each of the seven states and the
    fixture's two.
    """
    world = inbox.world
    manager = world.actors["manager"]
    emails = {**emails_in_every_state(inbox), **emails_a_person_finished(inbox)}
    client = world.client("read_only")

    def counted() -> dict[str, int]:
        body = queue(client, scope="all")
        waiting = client.get("/api/work/waiting").json()
        # The queue's invoice emails are those the inbox calls New or
        # Needs a person, each once.
        assert sorted(
            entry["target"]["email_id"] for entry in items_of(body, "invoice_email")
        ) == sorted(
            email_id
            for email_id, state in _email_states(client).items()
            if state in ("new", "needs_person")
        )
        return {
            "queue": counts_of(body).get("invoice_email", 0),
            "unplaced": board(client, scope="all")["unplaced"],
            "invoice_emails": waiting["invoice_emails"],
            "work": waiting["work"],
            "bills": counts_of(body).get("bill_to_approve", 0),
        }

    before = counted()
    # The new one, the one that needs a person and the fixture's first.
    assert before["queue"] == 3
    # Those three, and the one that is to decide.
    assert before["invoice_emails"] == 4

    # One of them is set aside.
    set_email_aside(emails["needs_person"], manager, "not_invoice")
    after_aside = counted()
    assert after_aside == {
        **before,
        "queue": before["queue"] - 1,
        "unplaced": before["unplaced"] - 1,
        "invoice_emails": before["invoice_emails"] - 1,
        "work": before["work"] - 1,
    }

    # The other's bill is recorded, and the email does not name it yet:
    # the email is still counted by all three, and the bill waits too.
    recorded = record_under_key(
        emails["new"], bill_payload(inbox, "GW-N-HAND"), manager
    )
    assert recorded.outcome == "executed"
    unnamed = counted()
    assert unnamed == {
        **after_aside,
        "work": after_aside["work"] + 1,
        "bills": after_aside["bills"] + 1,
    }

    # The email names its bill: it is counted no more, and the bill is.
    executed("mark_email_recorded", {"email_id": str(emails["new"])}, manager)
    named = counted()
    assert named == {
        **unnamed,
        "queue": unnamed["queue"] - 1,
        "unplaced": unnamed["unplaced"] - 1,
        "invoice_emails": unnamed["invoice_emails"] - 1,
        "work": unnamed["work"] - 1,
    }
    assert named["work"] == before["work"] - 2 + 1
