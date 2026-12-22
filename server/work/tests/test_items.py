"""The seven kinds of work item (W-1, W-2): each kind holds exactly the
items its row of the spec defines, with the association and the date the
row gives, and an email with a pending proposal is counted once.

The items are read through `GET /api/work/queue`, as a page reads them.
"""

from uuid import UUID

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.actor import Actor
from actions.tests.world import World
from agents.invoice import code_emails
from agents.model import StandInInvoiceModel
from agents.models import BoardReportDraft, InvoiceCoding, QuestionnaireDraft
from agents.questionnaire import draft_questionnaires
from agents.questionnaire_model import StandInQuestionnaireModel
from agents.report import draft_reports
from agents.report_model import StandInReportModel
from agents.tests.close_support import build_desk as build_close_desk
from agents.tests.close_support import preparations, proposals_of, reject_pending
from agents.tests.lender_support import build_desk
from agents.tests.report_support import build_office
from agents.tests.support import Inbox
from conftest import executed
from ledger.models import BankStatement
from ledger.tests.banking import (
    insert_bank_account,
    insert_statement,
    reconcile,
)
from ledger.tests.books import new_association, new_books
from ledger.tests.closing import close
from ledger.tests.documents import new_vendor
from ledger.tests.payments import approve, new_bill, pay_bill, raw_vendor_payment
from packets.tests.support import make_packet
from tenancy.context import set_company
from tenancy.models import Association
from work.tests.support import (
    QUEUE,
    banked_books,
    board,
    counts_of,
    emails_in_every_state,
    item,
    items_of,
    late_entry,
    proposed_on,
    queue,
    quiet_statement,
    square,
    target,
    thing,
    thing_target,
)
from world.questions import KINDS_BY_CODE

# What company A holds before a test adds anything: its agent's proposal to
# create a vendor, which names no association, and the one email of its
# inbox, which needs a person.
FIXTURE_COUNTS = {"proposal": 1, "invoice_email": 1}


@pytest.mark.django_db
def test_a_pending_proposal_is_an_item(world: World) -> None:
    """protects=a proposal that waits for a decision is in a person's work,
    under its association or under none, dated the day it was proposed;
    fails_when=a pending proposal is missing, an approved or a rejected one
    is listed, or an item's association, date, title, agent or target
    differs from the proposal's;
    no_claim=the fixture's agent proposes; a proposal of an invoice coding
    is in the test of W-2.
    """
    company = world.company
    association = (world.association_id, "Alder Association 1")
    for_association = world.propose("create_unit", world.valid_payload("create_unit"))
    approved = world.pending_proposal()
    executed("approve_proposal", {"proposal_id": str(approved)}, world.admin)
    rejected = world.pending_proposal()
    executed("reject_proposal", {"proposal_id": str(rejected)}, world.admin)

    body = queue(world.client("admin"), scope="all")

    # Oldest first: the fixture's, then the one made here.
    assert items_of(body, "proposal") == [
        item(
            None,
            proposed_on(company.proposal_id),
            title="create_vendor",
            agent="Alder Agent",
            target=target("audit"),
            # What the proposal is about: the vendor it would add.
            thing=thing("named", name="Alder Roofing"),
        ),
        item(
            association,
            proposed_on(for_association),
            title="create_unit",
            agent="Alder Agent",
            target=target("audit"),
            # The unit it would add, by its label: the first the world
            # made up in this test.
            thing=thing("home", home="V1"),
        ),
    ]
    assert counts_of(body) == {**FIXTURE_COUNTS, "proposal": 2}
    # On the board the one with an association is that association's, and
    # the other belongs to none.
    shown = board(world.client("admin"), scope="all")
    assert square(shown, world.association_id)["kinds"] == {"proposal": 1}
    assert shown["unplaced"] == 2

    # Deciding it takes it out of the work.
    executed("reject_proposal", {"proposal_id": str(for_association)}, world.admin)
    after = queue(world.client("admin"), scope="all")
    assert [entry["title"] for entry in items_of(after, "proposal")] == [
        "create_vendor"
    ]
    assert counts_of(after) == FIXTURE_COUNTS


@pytest.mark.django_db
def test_an_email_that_is_new_or_needs_a_person_is_an_item(inbox: Inbox) -> None:
    """protects=an invoice email nobody has dealt with is in everybody's
    work, under no association, dated the day it was received, with the
    reason the agent gave;
    fails_when=a new email or one that needs a person is missing, an email
    that is proposed, approved or rejected is listed as an email, an email
    with no subject has a title, or a reason is shown for an email that was
    not coded;
    no_claim=the stand-in model codes the emails.
    """
    emails = emails_in_every_state(inbox)
    # An email with no subject, not coded, received before all the others.
    bare = inbox.take_in(number="GW-0", subject="", received_date="2025-02-01")

    body = queue(inbox.world.client("read_only"))

    # Oldest received date first, then by id: the one with no subject, the
    # fixture's of March 1, then the two of March 10 in the order they were
    # taken in. Each leads to the inbox on itself: its target holds its id.
    assert items_of(body, "invoice_email") == [
        item(None, "2025-02-01", target=target("invoices", email_id=bare)),
        item(
            None,
            "2025-03-01",
            title="Invoice Alder-0002",
            reason="no association is named",
            target=target("invoices", email_id=inbox.world.company.email_id),
        ),
        item(
            None,
            "2025-03-10",
            title="Invoice GW-N",
            target=target("invoices", email_id=emails["new"]),
        ),
        item(
            None,
            "2025-03-10",
            title="Invoice GW-H",
            reason="no association has the name on the Bill to line",
            target=target("invoices", email_id=emails["needs_person"]),
        ),
    ]
    assert counts_of(body)["invoice_email"] == 4


@pytest.mark.django_db
def test_an_email_with_a_pending_proposal_is_counted_once(inbox: Inbox) -> None:
    """protects=W-2: an email whose coding is a pending proposal is one
    piece of work, the proposal's, under the proposal's association, and
    leads to the inbox;
    fails_when=the email is also listed as an email, the proposal is
    missing, it is under no association, or it leads to the audit log;
    no_claim=the stand-in model codes the email.
    """
    email_id = inbox.take_in(number="GW-P")
    code_emails(inbox.company_id, [email_id], StandInInvoiceModel())
    proposal_id = InvoiceCoding.objects.values_list("proposal_id", flat=True).get(
        email_id=email_id
    )

    body = queue(inbox.world.client("manager"), scope="all")

    assert items_of(body, "proposal")[1:] == [
        item(
            (inbox.association_id, inbox.association_name),
            proposed_on(proposal_id),
            title="record_vendor_invoice",
            agent="Invoice agent",
            # The inbox on the email the coding is of.
            target=target("invoices", email_id=email_id),
            # The bill it would record: the inbox's vendor, and the number
            # and the amount of the email that was taken in.
            thing=thing(
                "bill",
                name=inbox.vendor_name,
                invoice_number="GW-P",
                amount_cents=125_000,
            ),
        )
    ]
    # The email itself is no item: the one email listed is the fixture's.
    assert [entry["title"] for entry in items_of(body, "invoice_email")] == [
        "Invoice Alder-0002"
    ]
    assert counts_of(body) == {"proposal": 2, "invoice_email": 1}
    # Counted once on the board as well: one item of the association, and
    # the two of no association that the fixture holds.
    shown = board(inbox.world.client("manager"), scope="all")
    assert square(shown, inbox.association_id)["waiting"] == 1
    assert square(shown, inbox.association_id)["kinds"] == {"proposal": 1}
    assert shown["unplaced"] == 2


@pytest.mark.django_db
def test_an_open_bill_is_to_approve_and_an_approved_one_to_pay(world: World) -> None:
    """protects=a vendor bill waits for its approval while it is open and
    for its payment once it is approved, in the one line of its association
    for that state, which says how many such bills there are;
    fails_when=an approved bill is counted as to approve, a paid bill is
    counted at all, an open bill is counted as to pay, or a line's count,
    association or target differs from the bills', or a line has a date;
    no_claim=one association; a payment with no approval is written by raw
    SQL, around the commands.
    """
    books = new_books(world.admin, operating=100_000)
    association_id = books.association_id
    plumber = new_vendor(world.admin)
    still_open = new_bill(world.admin, books, plumber, 4_100, "2025-03-12")
    approved = new_bill(world.admin, books, plumber, 12_500, "2025-03-10")
    approve(world.actors["manager"], approved, "2025-03-11")
    paid = new_bill(world.admin, books, plumber, 700, "2025-01-15")
    approve(world.admin, paid, "2025-01-16")
    pay_bill(world.actors["accountant"], paid, "2025-01-20", 700)
    # A payment written around the commands, for a bill with no approval:
    # the bill is paid, and waits for nobody.
    unapproved = new_bill(world.admin, books, plumber, 300, "2025-03-20")
    raw_vendor_payment(books, unapproved, plumber, "2025-03-21", 300)

    body = queue(world.client("accountant"), scope="all")
    association = (association_id, _name(association_id))

    # One line for each state, of one bill each: the open bill and the
    # approved one, each with what its bill comes to. The two paid bills
    # are in neither.
    assert items_of(body, "bill_to_approve") == [
        item(
            association,
            None,
            count=1,
            target=target("bills", association_id=association_id, status="open"),
            total_cents=4_100,
            # Thirty days after its bill's invoice day, 2025-03-12.
            due="2025-04-11",
        )
    ]
    assert items_of(body, "bill_to_pay") == [
        item(
            association,
            None,
            count=1,
            target=target("bills", association_id=association_id, status="approved"),
            total_cents=12_500,
            # Thirty days after its bill's invoice day, 2025-03-10.
            due="2025-04-09",
        )
    ]
    assert counts_of(body) == {**FIXTURE_COUNTS, "bill_to_approve": 1, "bill_to_pay": 1}
    # The fixture's own bill, on another association, is paid: no item.
    assert square(board(world.client("admin")), world.association_id)["waiting"] == 0

    # Approving the open one moves it from the one kind to the other.
    approve(world.admin, still_open, "2025-03-13")
    after = queue(world.client("accountant"), scope="all")
    assert items_of(after, "bill_to_approve") == []
    assert items_of(after, "bill_to_pay") == [
        item(
            association,
            None,
            count=2,
            target=target("bills", association_id=association_id, status="approved"),
            # Both, once both are approved.
            total_cents=16_600,
            # The earlier of the two bills' due days.
            due="2025-04-09",
        )
    ]


def _name(association_id: UUID) -> str:
    return str(
        Association.objects.values_list("name", flat=True).get(pk=association_id)
    )


@pytest.mark.django_db
def test_a_statement_of_an_open_month_that_is_not_reconciled_is_an_item(
    world: World,
) -> None:
    """protects=a bank statement of an open month waits to be reconciled
    while it has no reconciliation, and again once its latest one no longer
    holds the books' figures, under the account's association, dated the
    month's first day;
    fails_when=a statement that is reconciled and current is listed, an
    unreconciled or a stale one is missing or is called the other, or a
    statement of a closed month is listed;
    no_claim=statements with no line; the bank account of the closed month
    and its statement are written by raw SQL, since no command opens an
    account after the ledger's first day.
    """
    admin = world.admin
    books, accounts = banked_books(world, "operating_cash", "reserve_cash")
    association_id = books.association_id
    association = (association_id, _name(association_id))
    operating, reserve = accounts["operating_cash"], accounts["reserve_cash"]
    quiet_statement(admin, operating, "operating_cash")
    client = world.client("accountant")

    def bank_item(account_id: UUID, role: str, state: str) -> dict[str, object]:
        return item(
            association,
            "2025-01-01",
            title=f"Bank account behind {role}",
            period="2025-01",
            reconciliation=state,
            target=target(
                "bank",
                association_id=association_id,
                period="2025-01",
                bank_account_id=account_id,
            ),
        )

    # Taken in and not reconciled.
    body = queue(client, association_id=association_id)
    assert items_of(body, "bank_to_reconcile") == [
        bank_item(operating, "operating_cash", "none")
    ]
    # An account with no statement for the month gives no item.
    assert counts_of(body) == {"bank_to_reconcile": 1}

    # Reconciled: nothing waits at the bank. The other account's statement
    # is taken in after it, so it is the later of the two.
    statement_id = _only_statement(operating)
    reconcile(admin, statement_id)
    quiet_statement(admin, reserve, "reserve_cash")
    body = queue(client, association_id=association_id)
    assert items_of(body, "bank_to_reconcile") == [
        bank_item(reserve, "reserve_cash", "none")
    ]

    # A late entry on the operating account: its reconciliation no longer
    # holds the books' figures.
    late_entry(admin, books)
    body = queue(client, association_id=association_id)
    assert items_of(body, "bank_to_reconcile") == [
        bank_item(operating, "operating_cash", "stale"),
        bank_item(reserve, "reserve_cash", "none"),
    ]
    assert counts_of(body) == {"bank_to_reconcile": 2}
    # Reconciled again, it is current again: the latest one counts.
    reconcile(admin, statement_id)
    body = queue(client, association_id=association_id)
    assert items_of(body, "bank_to_reconcile") == [
        bank_item(reserve, "reserve_cash", "none")
    ]

    # A statement of a closed month is no item, reconciled or not: books
    # with no bank account close their January, and an account with an
    # unreconciled January statement is then written behind them.
    closed = new_books(admin)
    close(admin, closed.association_id, "2025-01")
    raw_account = insert_bank_account(closed, "operating_cash")
    insert_statement(closed, raw_account, "2025-01", 0, 0)
    body = queue(client, association_id=closed.association_id)
    assert items_of(body, "bank_to_reconcile") == []
    # The same statement in the open February is one.
    insert_statement(closed, raw_account, "2025-02", 0, 0)
    body = queue(client, association_id=closed.association_id)
    assert [
        (entry["period"], entry["reconciliation"])
        for entry in items_of(body, "bank_to_reconcile")
    ] == [("2025-02", "none")]


def _only_statement(bank_account_id: UUID) -> UUID:
    statement_id: UUID = BankStatement.objects.values_list("id", flat=True).get(
        bank_account_id=bank_account_id
    )
    return statement_id


@pytest.mark.django_db
def test_a_month_is_ready_to_close_when_every_bank_account_is_reconciled(
    world: World,
) -> None:
    """protects=an association's earliest open month is offered for closing
    once each of its bank accounts has a statement for it that is
    reconciled and current, and not before;
    fails_when=a month is called ready with one bank account not
    reconciled, with a stale reconciliation, with a bank account that has
    no statement, or for an association with no bank account; or a later
    open month is offered; or the item's association, date, period or
    target is wrong;
    no_claim=statements with no line; `close_period` still decides, and
    may refuse for a reason the item does not look at.
    """
    admin = world.admin
    books, accounts = banked_books(world, "operating_cash", "reserve_cash")
    association_id = books.association_id
    client = world.client("manager")

    def ready() -> list[dict[str, object]]:
        return items_of(queue(client, association_id=association_id), "month_to_close")

    january = item(
        (association_id, _name(association_id)),
        "2025-01-01",
        period="2025-01",
        target=target("trial-balance", association_id=association_id, period="2025-01"),
    )

    # No statement at all, then one account's taken in, then that one
    # reconciled: the other account still has none.
    assert ready() == []
    operating = quiet_statement(admin, accounts["operating_cash"], "operating_cash")
    assert ready() == []
    reconcile(admin, operating)
    assert ready() == []
    # The second account's statement, taken in and not reconciled.
    reserve = quiet_statement(admin, accounts["reserve_cash"], "reserve_cash")
    assert ready() == []
    # Both reconciled: January looks ready.
    reconcile(admin, reserve)
    assert ready() == [january]
    # A late entry makes one reconciliation stale: not ready.
    late_entry(admin, books)
    assert ready() == []
    reconcile(admin, operating)
    assert ready() == [january]

    # February's statements are reconciled as well, while January is still
    # open: the earliest open month is the one offered, and no other.
    for role in ("operating_cash", "reserve_cash"):
        statement_id = _february(admin, accounts[role], role)
        reconcile(admin, statement_id)
    assert ready() == [january]
    # Closing January makes February the earliest open month.
    close(admin, association_id, "2025-01")
    assert [entry["period"] for entry in ready()] == ["2025-02"]
    close(admin, association_id, "2025-02")
    # March has no statement: a month with no statement gives no item.
    assert ready() == []

    # An association with no bank account has no month to close, though its
    # months are open and `close_period` would close them: the fixture's
    # first association.
    fixtures = queue(client, association_id=world.association_id)
    assert items_of(fixtures, "month_to_close") == []
    # Nor has an association with no books.
    bare = new_association(admin)
    assert counts_of(queue(client, association_id=bare)) == {}


def _february(actor: Actor, bank_account_id: UUID, role: str) -> UUID:
    """February's statement of an account of `banked_books`, with no line.
    The late entry of the test took 500 cents out of operating cash in
    January, and the bank never saw it, so the statement still opens with
    the opening cash."""
    return quiet_statement(actor, bank_account_id, role, "2025-02")


@pytest.mark.django_db
def test_the_latest_closed_month_with_no_packet_is_an_item(world: World) -> None:
    """protects=an association's latest closed month waits for its board
    packet until one exists, under the association, dated the month's
    first day;
    fails_when=a closed month that has a packet is listed, an earlier
    closed month is listed, the latest closed month with no packet is
    missing, or an association with no closed month has an item;
    no_claim=only the latest closed month is looked at: an earlier month
    with no packet is no item, by the spec's known limits.
    """
    admin = world.admin
    client = world.client("admin")
    second = world.company.association_ids[1]

    def waiting(association_id: UUID) -> list[dict[str, object]]:
        return items_of(queue(client, association_id=association_id), "packet_to_make")

    # The fixture's second association: its January is closed and has a
    # packet. Its first has no closed month.
    assert waiting(second) == []
    assert waiting(world.association_id) == []

    books = new_books(admin)
    association_id = books.association_id
    association = (association_id, _name(association_id))
    assert waiting(association_id) == []
    close(admin, association_id, "2025-01")
    assert waiting(association_id) == [
        item(
            association,
            "2025-01-01",
            period="2025-01",
            target=target(
                "board-packets", association_id=association_id, period="2025-01"
            ),
        )
    ]
    # February closes: it is the latest, and January, which still has no
    # packet, is no longer looked at.
    close(admin, association_id, "2025-02")
    assert waiting(association_id) == [
        item(
            association,
            "2025-02-01",
            period="2025-02",
            target=target(
                "board-packets", association_id=association_id, period="2025-02"
            ),
        )
    ]
    # A packet for January does not help February.
    make_packet(admin, association_id, "2025-01")
    assert [entry["period"] for entry in waiting(association_id)] == ["2025-02"]
    # A packet for February: nothing waits.
    make_packet(admin, association_id, "2025-02")
    assert waiting(association_id) == []
    assert counts_of(queue(client, association_id=association_id)) == {}


@pytest.mark.django_db
def test_a_waiting_drafts_proposal_leads_to_where_it_is_decided(inbox: Inbox) -> None:
    """protects=C1-11: a draft that waits leads from a person's work to the
    page where it is decided: a questionnaire's draft to that
    questionnaire, a drafted report to the drafted reports of its
    association, an invoice coding to the inbox, and any other proposal to
    the audit log;
    fails_when=the proposal of a questionnaire's draft or of a drafted
    report leads to the audit log, a target of the page `questionnaire`
    has no questionnaire's id or names an association, one of the page
    `board-reports` names no association, another target holds a
    questionnaire's id, a decided proposal is still an item, or the queue
    asks the database more often with more drafts waiting;
    no_claim=the drafts are made by each agent's runner with its stand-in;
    that the addresses open the pages is held by the screens' tests.
    """
    world = inbox.world
    company = world.company
    desk = build_desk(world)
    office = build_office(world)
    reserve_cash = KINDS_BY_CODE["F01"].wordings[0]
    client = world.client("manager")
    set_company(company.id)

    def asked() -> int:
        """How many statements the queue runs."""
        with CaptureQueriesContext(connection) as captured:
            assert client.get(QUEUE, {"scope": "all"}).status_code == 200
        set_company(company.id)
        return len(captured.captured_queries)

    # A coding, a questionnaire's draft and a drafted report, in this order.
    email_id = inbox.take_in(number="GW-T")
    code_emails(inbox.company_id, [email_id], StandInInvoiceModel())
    first = desk.take_in([reserve_cash])
    draft_questionnaires(desk.company_id, [first], StandInQuestionnaireModel())
    draft_reports(
        office.company_id, [(office.association_id, "2025-01")], StandInReportModel()
    )
    with_three = asked()
    # A second questionnaire's draft, for another home.
    second = desk.take_in([reserve_cash], unit_id=str(desk.unit_ids[1]))
    draft_questionnaires(desk.company_id, [second], StandInQuestionnaireModel())
    assert asked() == with_three

    coding = InvoiceCoding.objects.get(email_id=email_id)
    answers = {
        questionnaire_id: QuestionnaireDraft.objects.get(
            questionnaire_id=questionnaire_id
        )
        for questionnaire_id in (first, second)
    }
    report = BoardReportDraft.objects.get(association_id=office.association_id)
    assert coding.proposal_id and report.proposal_id
    assert answers[first].proposal_id and answers[second].proposal_id
    lender_desk = (desk.association_id, _name(desk.association_id))
    the_office = (office.association_id, _name(office.association_id))

    # The first questionnaire is of the desk's first home, the second of
    # its second.
    homes = {first: "101", second: "102"}

    def answers_item(questionnaire_id: UUID) -> dict[str, object]:
        proposal_id = answers[questionnaire_id].proposal_id
        assert proposal_id is not None
        return item(
            lender_desk,
            proposed_on(proposal_id),
            title="finalize_lender_questionnaire",
            agent="Lender questionnaire agent",
            # A page of the company: the questionnaire's id, and no
            # association.
            target=target("questionnaire", questionnaire_id=questionnaire_id),
            # The questionnaire it would finalize: its lender and its home.
            thing=thing(
                "questionnaire",
                name="Larkmoor Home Loans",
                home=homes[questionnaire_id],
                target=thing_target("questionnaire", questionnaire_id=questionnaire_id),
            ),
        )

    report_item = item(
        the_office,
        proposed_on(report.proposal_id),
        title="make_board_packet",
        agent="Board report agent",
        # A page of an association: its id and the draft's month, and no
        # questionnaire's.
        target=target(
            "board-reports", association_id=office.association_id, period="2025-01"
        ),
        # The packet it would make: its month. The packet is not made, so
        # it has no version and no page.
        thing=thing("packet", period="2025-01"),
    )
    body = queue(client, scope="all")
    # Oldest first: the fixture's, which no agent's row names, then the
    # four in the order they were proposed in.
    assert items_of(body, "proposal") == [
        item(
            None,
            proposed_on(company.proposal_id),
            title="create_vendor",
            agent="Alder Agent",
            target=target("audit"),
            thing=thing("named", name="Alder Roofing"),
        ),
        item(
            (inbox.association_id, inbox.association_name),
            proposed_on(coding.proposal_id),
            title="record_vendor_invoice",
            agent="Invoice agent",
            target=target("invoices", email_id=email_id),
            thing=thing(
                "bill",
                name="Greenway Lawn Care",
                invoice_number="GW-T",
                amount_cents=125_000,
            ),
        ),
        answers_item(first),
        report_item,
        answers_item(second),
    ]
    assert counts_of(body)["proposal"] == 5
    # Written out once, so that the helper is not taken at its word.
    assert items_of(body, "proposal")[2]["target"] == {
        "page": "questionnaire",
        "association_id": None,
        "period": None,
        "bank_account_id": None,
        "status": None,
        "questionnaire_id": str(first),
        "email_id": None,
        "round_id": None,
        "photograph_id": None,
        "violation_id": None,
        "question_id": None,
        "submission_id": None,
        "architectural_request_id": None,
    }
    assert items_of(body, "proposal")[3]["target"] == {
        "page": "board-reports",
        "association_id": str(office.association_id),
        "period": "2025-01",
        "bank_account_id": None,
        "status": None,
        "questionnaire_id": None,
        "email_id": None,
        "round_id": None,
        "photograph_id": None,
        "violation_id": None,
        "question_id": None,
        "submission_id": None,
        "architectural_request_id": None,
    }
    # Every other item's target has no questionnaire's id.
    for kind in body["kinds"]:
        for entry in kind["items"]:
            if entry["target"]["page"] != "questionnaire":
                assert entry["target"]["questionnaire_id"] is None, entry
    # Under its association each draft's proposal is that association's.
    of_desk = queue(client, association_id=desk.association_id)
    assert items_of(of_desk, "proposal") == [answers_item(first), answers_item(second)]
    of_office = queue(client, association_id=office.association_id)
    assert items_of(of_office, "proposal") == [report_item]

    # A decided one is no item: approved or rejected, it has left the work.
    set_company(company.id)
    executed(
        "approve_proposal",
        {"proposal_id": str(answers[first].proposal_id)},
        world.admin,
    )
    executed(
        "reject_proposal",
        {"proposal_id": str(answers[second].proposal_id)},
        world.admin,
    )
    executed("reject_proposal", {"proposal_id": str(report.proposal_id)}, world.admin)
    after = queue(client, scope="all")
    assert [entry["target"]["page"] for entry in items_of(after, "proposal")] == [
        "audit",
        "invoices",
    ]
    assert counts_of(after)["proposal"] == 2
    assert items_of(queue(client, association_id=desk.association_id), "proposal") == []


@pytest.mark.django_db
def test_a_target_holds_what_its_address_needs(inbox: Inbox) -> None:
    """protects=U4-6: one press on Work opens the thing itself, because an
    item's target holds what the address of that thing needs: the email, the
    month of a drafted report, the month of a packet to make;
    fails_when=the target of an email that is new or needs a person does not
    hold that email's id, the target of a coding's proposal holds another
    email's id than the coding's, as the newest's, the target of a drafted
    report's proposal lacks the draft's month or its association, the target
    of a packet to make lacks the month, another target holds an email's id,
    or a proposal says a month of its own;
    no_claim=the coding and the drafted report are made by each agent's
    runner with its stand-in; that the addresses open the pages is held by
    the screens' tests.
    """
    world = inbox.world
    office = build_office(world)
    client = world.client("accountant")
    set_company(world.company.id)
    # An email whose coding waits, and after it a new one and one that
    # needs a person, which wait beside it.
    coded = inbox.take_in(number="GW-C")
    code_emails(inbox.company_id, [coded], StandInInvoiceModel())
    later = inbox.take_in(number="GW-L")
    handed = inbox.take_in(number="GW-K", bill_to="Property Manager")
    code_emails(inbox.company_id, [handed], StandInInvoiceModel())
    draft_reports(
        office.company_id, [(office.association_id, "2025-01")], StandInReportModel()
    )
    # An association whose February is its latest closed month, with no
    # packet.
    books = new_books(world.admin)
    close(world.admin, books.association_id, "2025-01")
    close(world.admin, books.association_id, "2025-02")

    body = queue(client, scope="all")

    emails = {entry["title"]: entry for entry in items_of(body, "invoice_email")}
    assert emails["Invoice GW-L"]["target"] == target("invoices", email_id=later)
    assert emails["Invoice GW-K"]["target"] == target("invoices", email_id=handed)
    assert emails["Invoice Alder-0002"]["target"] == target(
        "invoices", email_id=world.company.email_id
    )
    proposals = {entry["title"]: entry for entry in items_of(body, "proposal")}
    # The coding's own email, and not the one taken in after it.
    assert proposals["record_vendor_invoice"]["target"] == target(
        "invoices", email_id=coded
    )
    assert proposals["make_board_packet"]["target"] == target(
        "board-reports", association_id=office.association_id, period="2025-01"
    )
    # A proposal says no month of its own, whatever its target holds.
    assert [entry["period"] for entry in items_of(body, "proposal")] == [None] * 3
    packets = {
        entry["association"]["id"]: entry for entry in items_of(body, "packet_to_make")
    }
    assert packets[str(books.association_id)]["period"] == "2025-02"
    assert packets[str(books.association_id)]["target"] == target(
        "board-packets", association_id=books.association_id, period="2025-02"
    )
    # Every target that is not of the inbox holds no email's id.
    pages = set()
    for kind in body["kinds"]:
        for entry in kind["items"]:
            pages.add(entry["target"]["page"])
            if entry["target"]["page"] != "invoices":
                assert entry["target"]["email_id"] is None, entry
            else:
                assert entry["target"]["email_id"] is not None, entry
    assert {"invoices", "audit", "board-reports", "board-packets", "bills"} <= pages


@pytest.mark.django_db
def test_a_step_of_a_prepared_close_leads_to_the_close_desk(world: World) -> None:
    """protects=U4-7: a step of a prepared close leads from a person's work
    to the close desk of its association, where it is decided, and no longer
    to the audit log;
    fails_when=a pending step of a preparation has another target than
    `close` with its association and nothing else, a rejected step is still
    an item, a proposal that no agent's row names leads anywhere but to the
    audit log, also where it is of an association that has a preparation,
    or the queue asks the database more often with two preparations than
    with one;
    no_claim=two associations, each prepared once by the close agent's
    runner, which calls no model; that the desk decides the steps is held by
    its own tests.
    """
    company = world.company
    client = world.client("accountant")
    desk = build_close_desk(world, name="Close Desk One")
    set_company(company.id)

    def asked() -> int:
        """How many statements the queue runs."""
        with CaptureQueriesContext(connection) as captured:
            assert client.get(QUEUE, {"scope": "all"}).status_code == 200
        set_company(company.id)
        return len(captured.captured_queries)

    assert desk.prepare().steps == 7
    (preparation,) = preparations(desk.association_id)
    steps = proposals_of(preparation)
    assert len(steps) == 7
    # A proposal of the desk's association that is no step of its close.
    other = world.propose(
        "create_unit",
        {
            "association_id": str(desk.association_id),
            "label": "9",
            "street": "9 Desk Way",
            "city": "Springfield",
            "postal_code": "00000",
        },
    )
    with_one = asked()

    association = (desk.association_id, "Close Desk One")
    body = queue(client, scope="all")

    # What each step is about, by its command, of the desk's own rows: a
    # bank account's month, a line of a statement, or the month.
    def bank(account_id: UUID) -> dict[str, object]:
        return thing_target(
            "bank",
            association_id=desk.association_id,
            bank_account_id=account_id,
            period="2025-01",
        )

    operating_month = thing(
        "bank_month",
        name="Operating account",
        period="2025-01",
        target=bank(desk.operating_account),
    )
    reserve_month = thing(
        "bank_month",
        name="Reserve account",
        period="2025-01",
        target=bank(desk.reserve_account),
    )
    things = [
        operating_month,
        # The fee of 15.00 the operating statement shows on the 31st.
        thing(
            "bank_line",
            name="Operating account",
            amount_cents=1_500,
            day="2025-01-31",
            target=bank(desk.operating_account),
        ),
        operating_month,
        reserve_month,
        # The interest of 3.00 the reserve statement shows on the 31st.
        thing(
            "bank_line",
            name="Reserve account",
            amount_cents=300,
            day="2025-01-31",
            target=bank(desk.reserve_account),
        ),
        reserve_month,
        thing(
            "month",
            period="2025-01",
            target=thing_target(
                "trial-balance", association_id=desk.association_id, period="2025-01"
            ),
        ),
    ]
    assert [step.command_name for step in steps] == [
        "match_bank_statement",
        "record_bank_item",
        "reconcile_bank_account",
        "match_bank_statement",
        "record_bank_item",
        "reconcile_bank_account",
        "close_period",
    ]
    # Oldest first: the fixture's, which names no association, the seven
    # steps in their order, and the one made after them.
    assert items_of(body, "proposal") == [
        item(
            None,
            proposed_on(company.proposal_id),
            title="create_vendor",
            agent="Alder Agent",
            target=target("audit"),
            thing=thing("named", name="Alder Roofing"),
        ),
        *[
            item(
                association,
                proposed_on(step.id),
                title=step.command_name,
                agent="Close agent",
                target=target("close", association_id=desk.association_id),
                thing=named,
            )
            for step, named in zip(steps, things, strict=True)
        ],
        item(
            association,
            proposed_on(other),
            title="create_unit",
            agent="Alder Agent",
            target=target("audit"),
            thing=thing("home", home="9"),
        ),
    ]
    # Written out once, so that the helper is not taken at its word.
    assert items_of(body, "proposal")[1]["target"] == {
        "page": "close",
        "association_id": str(desk.association_id),
        "period": None,
        "bank_account_id": None,
        "status": None,
        "questionnaire_id": None,
        "email_id": None,
        "round_id": None,
        "photograph_id": None,
        "violation_id": None,
        "question_id": None,
        "submission_id": None,
        "architectural_request_id": None,
    }

    # A second association's month, prepared as well: seven steps more,
    # each led to its own desk, and no statement more.
    second = build_close_desk(world, name="Close Desk Two")
    set_company(company.id)
    assert second.prepare().steps == 7
    assert asked() == with_one
    body = queue(client, scope="all")
    led = [
        (entry["target"]["page"], entry["target"]["association_id"])
        for entry in items_of(body, "proposal")
    ]
    assert led == [
        ("audit", None),
        *[("close", str(desk.association_id))] * 7,
        ("audit", None),
        *[("close", str(second.association_id))] * 7,
    ]
    assert counts_of(body)["proposal"] == 16

    # Rejected, the steps of the first are no items: the last first, as the
    # desk rejects them.
    set_company(company.id)
    assert reject_pending(world.actors["manager"], preparation) == 7
    after = queue(client, association_id=desk.association_id)
    assert [
        (entry["title"], entry["target"]["page"])
        for entry in items_of(after, "proposal")
    ] == [("create_unit", "audit")]
