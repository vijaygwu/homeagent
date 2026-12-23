"""What a call of a command names (U5-1 to U5-3, U5-8 and U5-9 of
docs/specs/u5-rows-that-name-the-thing.md, and the queue's and the log's
halves of U5-12).

One rule says what a call names, `audit/things.py`: a proposal on Work
and an entry of the Audit log both read it. The things are read over
HTTP, as a page reads them: a proposal's through `GET /api/work/queue`
and an entry's through `GET /api/audit`.

No test here counts an entry of the fixture: an entry is read by the id of
the call that made it. Every test is rolled back.
"""

import datetime
import json
import re
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext, override_settings

from accounts.models import StaffUser
from actions.actor import Actor
from actions.execute import CommandOutcome
from actions.models import Proposal
from actions.registry import registered_commands
from actions.tests.world import ROLES, World, table_counts, table_rows
from agents.handling import bill_key
from agents.invoice import code_emails
from agents.model import StandInInvoiceModel
from agents.models import BoardReportDraft, InvoiceCoding, QuestionnaireDraft
from agents.questionnaire import draft_questionnaires
from agents.questionnaire_model import StandInQuestionnaireModel
from agents.report import draft_reports
from agents.report_model import StandInReportModel
from agents.tests.check_support import read_bill
from agents.tests.close_support import build_desk as build_close_desk
from agents.tests.close_support import preparations, proposals_of
from agents.tests.lender_support import build_desk
from agents.tests.report_support import build_office
from agents.tests.support import Inbox, plain_body
from architectural.tests.raw_rows import request_row
from assistant.tests.raw_rows import a_login, question_row
from audit import things
from audit.models import AuditEntry
from conftest import (
    PASSWORD,
    ApiClient,
    TwoCompanies,
    add_staff,
    executed,
    run_command,
)
from correspondence.tests.raw_rows import insert
from inspections.tests.readings_support import (
    closing_payload,
    log_reading,
    reading_payload,
)
from inspections.tests.support import (
    LAWN,
    add_photograph,
    png,
    record_finding,
    record_rule,
    start_round,
)
from ledger.models import JournalLine, VendorPayment
from ledger.tests.banking import statement_payload
from ledger.tests.books import books_of, new_books
from ledger.tests.closing import close
from ledger.tests.payments import approve, new_bill
from portal import logins
from portal.models import PortalUser
from portal.ownership import database_date
from reserves.tests.support import save_payload
from tenancy.context import set_company
from tenancy.models import Association
from vendorportal import logins as vendor_logins
from vendorportal.tests.raw_rows import insert_login as insert_vendor_login
from vendorportal.tests.raw_rows import submission_row
from vendors.tests.support import (
    certificate_payload,
    compensation_payload,
    cover_payload,
    requirement_payload,
)
from work.tests.support import (
    MISSING,
    QUEUE,
    banked_books,
    counts_of,
    item,
    items_of,
    proposed_on,
    queue,
    quiet_statement,
    reconciled_statement,
    target,
    thing,
    thing_target,
)
from world.questions import KINDS_BY_CODE

AUDIT = "/api/audit"
SERVER = Path(__file__).resolve().parents[2]
RESERVE_CASH = KINDS_BY_CODE["F01"].wordings[0]


def _call(
    name: str, payload: Any, actor: Actor, key: str | None = None
) -> CommandOutcome:
    """Run a command that the test needs to succeed, and return how it
    ended: the outcome holds the id of the entry the call wrote."""
    outcome = run_command(name, payload, actor, key)
    assert outcome.outcome == "executed", (name, outcome)
    assert outcome.audit_id is not None and outcome.result is not None
    return outcome


def _entries(client: ApiClient, **query: Any) -> dict[str, dict[str, Any]]:
    """Every entry of the company's log the query selects, by its id: the
    list is paged to its end, and must answer 200 for every page."""
    found: dict[str, dict[str, Any]] = {}
    cursor = None
    while True:
        asked = {"limit": 200, **query}
        if cursor is not None:
            asked["cursor"] = cursor
        response = client.get(AUDIT, asked)
        assert response.status_code == 200, response.content
        body = response.json()
        for entry in body["items"]:
            found[entry["id"]] = entry
        cursor = body["next_cursor"]
        if cursor is None:
            return found


def _insert(company_id: UUID, command_name: str, payload: Any, **fields: Any) -> str:
    """An entry the test writes itself, as a command that was carried out
    with no key leaves one, and its id. The company must be set."""
    entry = AuditEntry.objects.create(
        company_id=company_id,
        actor_type="system",
        actor_id=None,
        command_name=command_name,
        payload=payload,
        outcome="executed",
        request_id=uuid4(),
        **fields,
    )
    return str(entry.id)


def _statements(client: ApiClient, path: str, **query: Any) -> list[str]:
    """The statements one request runs."""
    with CaptureQueriesContext(connection) as captured:
        response = client.get(path, query)
    assert response.status_code == 200, response.content
    return [entry["sql"] for entry in captured.captured_queries]


# The commands whose call names nothing.
NAMES_NOTHING = {"set_liability_requirement", "test_spend"}


# --- U5-1 --------------------------------------------------------------------------


def _names_written_outside_the_action_layer() -> set[str]:
    """The names three files write to the log outside the action layer, read
    from the files as text: two of each. A fourth file writes there too, under
    a command's own name."""
    bootstrap = (SERVER / "accounts" / "bootstrap.py").read_text()
    of_bootstrap = set(re.findall(r'_audit\(\s*company_id,\s*"([a-z_]+)"', bootstrap))
    owners = (SERVER / "portal" / "logins.py").read_text()
    of_logins = set(re.findall(r'command_name="([a-z_]+)"', owners))
    vendors = (SERVER / "vendorportal" / "logins.py").read_text()
    of_vendor_logins = set(re.findall(r'command_name="([a-z_]+)"', vendors))
    assert len(of_bootstrap) == 2 and len(of_logins) == 2, (of_bootstrap, of_logins)
    assert len(of_vendor_logins) == 2, of_vendor_logins
    return of_bootstrap | of_logins | of_vendor_logins


@pytest.mark.django_db
def test_the_rule_holds_every_command() -> None:
    """protects=U5-1: every command a row of Work or of the Audit log can
    show has a rule for what it names, so a new command is given a rule or
    is listed as having none, and never left out by accident;
    fails_when=a registered command, or one of the six names written
    outside the action layer, has no rule and is not listed as having
    none; the fourth file that writes there writes another name than
    `record_document`; a name has a rule or is listed that no command has; a
    name is both; or another name than `test_spend` and the command that sets what
    insurance is required is listed as having none;
    no_claim=the names alone are held, and what each rule gives by the
    test of U5-8; the six names are read from the three files as text.
    """
    outside = _names_written_outside_the_action_layer()
    assert len(outside) == 6
    # A fourth file writes an entry there, for a document a hosted copy
    # refuses before it is read, since `execute` would keep its text. It has
    # no name of its own: it writes the refused command's.
    refusal = (SERVER / "homeagent" / "middleware.py").read_text()
    assert re.findall(r'command_name="([a-z_]+)"', refusal) == ["record_document"]
    assert "record_document" in registered_commands()
    with_a_rule = set(things.RULES) | set(things.DECISIONS)
    # A decision's rule is its proposal's command's: it is no rule of its
    # own in the table, and no name is in both.
    assert not set(things.RULES) & set(things.DECISIONS)
    assert not with_a_rule & set(things.NO_THING)
    every_name = set(registered_commands()) | outside
    assert with_a_rule | set(things.NO_THING) == every_name
    assert set(things.NO_THING) == NAMES_NOTHING
    # The four commands that record what is on file for a vendor are among
    # those with a rule.
    assert {
        "record_insurance_certificate",
        "record_vendor_tax_form",
        "record_vendor_insurance",
        "record_vendor_license",
    } <= set(things.RULES)
    # The command that gives a bill a due day has a rule of its own, which
    # names the day beside the bill: it is not the rule of an approval.
    assert "record_vendor_bill_due_day" in things.RULES
    assert (
        things.RULES["record_vendor_bill_due_day"]
        is not things.RULES["approve_vendor_bill"]
    )


# --- U5-2 --------------------------------------------------------------------------


def _coded(
    inbox: Inbox,
    number: str,
    amount: str = "$1,250.00",
    vendor: tuple[str, str] | None = None,
) -> UUID:
    """Take in a plain email and have the stand-in code it: from the
    inbox's vendor, or from another one given by name and address."""
    name, address = vendor or (inbox.vendor_name, inbox.vendor_email)
    email_id = inbox.take_in(
        number=number,
        from_address=f"{name} <{address}>",
        body=plain_body(inbox.association_name, number, amount=amount, signed=name),
    )
    code_emails(inbox.company_id, [email_id], StandInInvoiceModel())
    return email_id


def _bank(association_id: UUID, account_id: UUID, period: str) -> dict[str, Any]:
    return thing_target(
        "bank", association_id=association_id, bank_account_id=account_id, period=period
    )


@pytest.mark.django_db
def test_a_proposal_says_what_it_is_about(inbox: Inbox) -> None:
    """protects=U5-2: a person who decides a proposal reads on Work what
    it would act on: the bill, the questionnaire, the month or the bank
    account, by the one rule, whichever agent proposed it;
    fails_when=a proposal's thing holds another kind or value than its
    stored payload names, as the amount or the vendor of another
    proposal's bill, the newest vendor's name or another questionnaire's
    home; a questionnaire's thing has no target or a bill's or a packet's
    has one; an item that is no proposal has a thing; a proposal's title,
    agent, date, target or period is another than before; or the queue
    asks the database more often with four proposals of a kind than with
    one;
    no_claim=the proposals are made by each agent's runner with its
    stand-in and by the fixture's agent; one month is prepared, whose seven
    steps are seven proposals, and server/work/tests/test_items.py holds
    that a second preparation adds no statement; of 23 proposals the queue
    shows twenty, so the last three, which add a vendor, are not read.
    """
    world = inbox.world
    company = world.company
    admin = world.admin
    lender = build_desk(world)
    office = build_office(world, name="Thing Office")
    desk = build_close_desk(world, name="Thing Close Desk")
    # Work of every other kind: an open bill and an approved one, a month
    # that is ready to close, a violation that waits for a notice, a
    # photograph that needs a person, an owner's email, an owner's
    # question and a vendor's invoice that are not finished, a bill to
    # check, and, with the desk's two statements
    # that are not reconciled, the office's closed January that has no
    # packet and the fixture's email, an item of each kind.
    billed = new_books(admin, operating=100_000)
    new_bill(admin, billed, company.vendor_id, 1_100, "2025-03-10")
    approve(
        world.actors["manager"],
        new_bill(admin, billed, company.vendor_id, 1_200, "2025-03-11"),
        "2025-03-12",
    )
    _, ready = banked_books(world, "operating_cash")
    reconciled_statement(admin, ready["operating_cash"], "operating_cash")
    # The violation, in the fixture's first association: a lawn rule line,
    # a round, a photograph of its home, which the system actor adds, and
    # a finding on it.
    record_rule(world, LAWN)
    walked = start_round(world, "2025-02-12")
    pictured = add_photograph(
        Actor.system(company.id),
        walked,
        company.unit_ids[0],
        png(),
    )
    assert pictured.outcome == "executed" and pictured.result is not None
    record_finding(world, UUID(pictured.result["photograph_id"]))
    # The photograph that needs a person, in the same round: one of
    # another home, which the agent's reading handed to a person.
    handed = add_photograph(
        Actor.system(company.id), walked, world.fresh_unit(), png(tail=b"handed over")
    )
    assert handed.outcome == "executed" and handed.result is not None
    log_reading(world, handed.result["photograph_id"], "declined")
    # The owner's email that is not finished, of no association: one taken
    # in from an address on no record, with the command itself.
    executed(
        "receive_owner_email",
        {
            "source_key": "things:owner:waits",
            "received_date": "2025-03-09",
            "from_address": "A Made-up Owner <made.up.owner@example.com>",
            "subject": "A question about the gate",
            "body": "Hello,\n\nWhen is the gate mended?\n\nA made-up owner",
        },
        admin,
    )
    # The owner's question that is not finished, about the fixture's home.
    insert(
        "owner_question",
        question_row(
            company.id,
            a_login(company.id),
            company.association_ids[0],
            company.unit_ids[0],
        ),
    )
    # The request to change that home that waits for a decision.
    insert(
        "architectural_request",
        request_row(
            company.id,
            a_login(company.id),
            company.association_ids[0],
            company.unit_ids[0],
        ),
    )
    # The invoice a vendor sent that is not finished.
    sender = insert_vendor_login(company.id, company.vendor_id)
    insert("vendor_submission", submission_row(company.id, sender, company.vendor_id))
    # The bill the invoice agent read that waits for a blind check. Its
    # proposal is on no list of proposals until then.
    read_bill(inbox)
    # A second vendor with an address, made after the inbox's: the newest
    # vendor with an address is never the one the first email is from.
    executed(
        "create_vendor",
        {
            "name": "Hillside Paving",
            "trade": "landscaping",
            "email": "hillside-billing@example.com",
        },
        admin,
    )
    hillside = ("Hillside Paving", "hillside-billing@example.com")
    client = world.client("accountant")
    set_company(company.id)

    def asked() -> int:
        """How many statements the queue runs."""
        count = len(_statements(client, QUEUE, scope="all"))
        set_company(company.id)
        return count

    # One proposal of each kind an agent proposes today, in this order: a
    # bill to record, a questionnaire to finalize, a packet to make and the
    # seven steps of a prepared close. The fixture's own, to add a vendor,
    # was made before them.
    email_id = _coded(inbox, "TH-1")
    first = lender.take_in([RESERVE_CASH])
    draft_questionnaires(lender.company_id, [first], StandInQuestionnaireModel())
    draft_reports(
        office.company_id, [(office.association_id, "2025-01")], StandInReportModel()
    )
    assert desk.prepare().steps == 7
    (preparation,) = preparations(desk.association_id)
    steps = proposals_of(preparation)
    with_one = asked()

    coding = InvoiceCoding.objects.get(email_id=email_id)
    answers = QuestionnaireDraft.objects.get(questionnaire_id=first)
    report = BoardReportDraft.objects.get(association_id=office.association_id)
    assert coding.proposal_id and answers.proposal_id and report.proposal_id
    close_desk = (desk.association_id, "Thing Close Desk")
    operating_month = thing(
        "bank_month",
        name="Operating account",
        period="2025-01",
        target=_bank(desk.association_id, desk.operating_account, "2025-01"),
    )
    reserve_month = thing(
        "bank_month",
        name="Reserve account",
        period="2025-01",
        target=_bank(desk.association_id, desk.reserve_account, "2025-01"),
    )
    of_steps = [
        ("match_bank_statement", operating_month),
        (
            "record_bank_item",
            # The fee of 15.00 the operating statement shows on the 31st.
            thing(
                "bank_line",
                name="Operating account",
                amount_cents=1_500,
                day="2025-01-31",
                target=_bank(desk.association_id, desk.operating_account, "2025-01"),
            ),
        ),
        ("reconcile_bank_account", operating_month),
        ("match_bank_statement", reserve_month),
        (
            "record_bank_item",
            # The interest of 3.00 the reserve statement shows on the 31st.
            thing(
                "bank_line",
                name="Reserve account",
                amount_cents=300,
                day="2025-01-31",
                target=_bank(desk.association_id, desk.reserve_account, "2025-01"),
            ),
        ),
        ("reconcile_bank_account", reserve_month),
        (
            "close_period",
            thing(
                "month",
                period="2025-01",
                target=thing_target(
                    "trial-balance",
                    association_id=desk.association_id,
                    period="2025-01",
                ),
            ),
        ),
    ]
    body = queue(client, scope="all")
    shown = items_of(body, "proposal")
    # Each proposal with its title, its agent, its day, where it is
    # decided and no month of its own, as before, and with what it is
    # about.
    assert shown == [
        item(
            None,
            proposed_on(company.proposal_id),
            title="create_vendor",
            agent="Alder Agent",
            target=target("audit"),
            # The vendor the fixture's agent would add.
            thing=thing("named", name="Alder Roofing"),
        ),
        item(
            (inbox.association_id, inbox.association_name),
            proposed_on(coding.proposal_id),
            title="record_vendor_invoice",
            agent="Invoice agent",
            target=target("invoices", email_id=email_id),
            # The vendor the email is from, its number and its amount: a
            # bill has no page of its own.
            thing=thing(
                "bill",
                name="Greenway Lawn Care",
                invoice_number="TH-1",
                amount_cents=125_000,
            ),
        ),
        item(
            (lender.association_id, _name_of(lender.association_id)),
            proposed_on(answers.proposal_id),
            title="finalize_lender_questionnaire",
            agent="Lender questionnaire agent",
            target=target("questionnaire", questionnaire_id=first),
            # The lender, and the desk's first home.
            thing=thing(
                "questionnaire",
                name="Larkmoor Home Loans",
                home="101",
                target=thing_target("questionnaire", questionnaire_id=first),
            ),
        ),
        item(
            (office.association_id, "Thing Office"),
            proposed_on(report.proposal_id),
            title="make_board_packet",
            agent="Board report agent",
            target=target(
                "board-reports", association_id=office.association_id, period="2025-01"
            ),
            # The month: the packet is not made, so no version and no page.
            thing=thing("packet", period="2025-01"),
        ),
        *[
            item(
                close_desk,
                proposed_on(step.id),
                title=command_name,
                agent="Close agent",
                target=target("close", association_id=desk.association_id),
                thing=named,
            )
            for step, (command_name, named) in zip(steps, of_steps, strict=True)
        ],
    ]
    # Written out once, so that the helpers are not taken at their word.
    assert shown[2]["thing"] == {
        "kind": "questionnaire",
        "command_name": None,
        "name": "Larkmoor Home Loans",
        "name_set": None,
        "home": "101",
        "invoice_number": None,
        "amount_cents": None,
        "day": None,
        "period": None,
        "version": None,
        "rule_kind": None,
        "target": {
            "page": "questionnaire",
            "association_id": None,
            "period": None,
            "bank_account_id": None,
            "packet_id": None,
            "questionnaire_id": str(first),
            "email_id": None,
            "vendor_id": None,
            "document_id": None,
            "round_id": None,
            "photograph_id": None,
            "violation_id": None,
            "question_id": None,
            "submission_id": None,
            "architectural_request_id": None,
            "reserve_plan_id": None,
        },
    }
    assert shown[5]["thing"] == {
        "kind": "bank_line",
        "command_name": None,
        "name": "Operating account",
        "name_set": None,
        "home": None,
        "invoice_number": None,
        "amount_cents": 1_500,
        "day": "2025-01-31",
        "period": None,
        "version": None,
        "rule_kind": None,
        "target": {
            "page": "bank",
            "association_id": str(desk.association_id),
            "period": "2025-01",
            "bank_account_id": str(desk.operating_account),
            "packet_id": None,
            "questionnaire_id": None,
            "email_id": None,
            "vendor_id": None,
            "document_id": None,
            "round_id": None,
            "photograph_id": None,
            "violation_id": None,
            "question_id": None,
            "submission_id": None,
            "architectural_request_id": None,
            "reserve_plan_id": None,
        },
    }
    assert [entry["period"] for entry in shown] == [None] * 11
    # An item of every other kind has no thing, and each kind
    # has an item here.
    for kind in body["kinds"]:
        if kind["kind"] != "proposal":
            assert kind["items"], kind["kind"]
            assert [entry["thing"] for entry in kind["items"]] == [None] * len(
                kind["items"]
            ), kind["kind"]

    # Four of each: three bills more, of two vendors and three amounts,
    # three questionnaires more, of the desk's three homes, three packets
    # more, of three months, and three vendors more to add.
    more_emails = [
        _coded(inbox, "TH-2", "$2,345.67", hillside),
        _coded(inbox, "TH-3", "$10.00"),
        _coded(inbox, "TH-4", "$99.99", hillside),
    ]
    more_answers = []
    for unit_id in (lender.unit_ids[1], lender.unit_ids[2], lender.unit_ids[0]):
        questionnaire_id = lender.take_in([RESERVE_CASH], unit_id=str(unit_id))
        draft_questionnaires(
            lender.company_id, [questionnaire_id], StandInQuestionnaireModel()
        )
        more_answers.append(questionnaire_id)
    for month in ("2025-02", "2025-03", "2025-04"):
        close(admin, office.association_id, month)
        draft_reports(
            office.company_id, [(office.association_id, month)], StandInReportModel()
        )
    for number in (1, 2, 3):
        world.propose(
            "create_vendor", {"name": f"Proposed Vendor {number}", "trade": "roofing"}
        )

    # No statement more, though the queue reads the things of twenty
    # proposals where it read those of eleven.
    assert asked() == with_one
    body = queue(client, scope="all")
    assert counts_of(body)["proposal"] == 23
    shown = items_of(body, "proposal")
    assert len(shown) == 20
    by_title: dict[str, list[dict[str, Any]]] = {}
    for entry in shown:
        by_title.setdefault(entry["title"], []).append(entry)
    # Each bill holds its own vendor, number and amount, and no row holds
    # another's.
    assert [entry["thing"] for entry in by_title["record_vendor_invoice"]] == [
        thing(
            "bill",
            name="Greenway Lawn Care",
            invoice_number="TH-1",
            amount_cents=125_000,
        ),
        thing(
            "bill", name="Hillside Paving", invoice_number="TH-2", amount_cents=234_567
        ),
        thing(
            "bill", name="Greenway Lawn Care", invoice_number="TH-3", amount_cents=1_000
        ),
        thing(
            "bill", name="Hillside Paving", invoice_number="TH-4", amount_cents=9_999
        ),
    ]
    assert [
        entry["target"]["email_id"] for entry in by_title["record_vendor_invoice"]
    ] == [str(email_id), *[str(more) for more in more_emails]]
    # Each questionnaire holds its own home and leads to itself.
    assert [
        (
            entry["thing"]["name"],
            entry["thing"]["home"],
            entry["thing"]["target"]["questionnaire_id"],
        )
        for entry in by_title["finalize_lender_questionnaire"]
    ] == [
        ("Larkmoor Home Loans", "101", str(first)),
        ("Larkmoor Home Loans", "102", str(more_answers[0])),
        ("Larkmoor Home Loans", "103", str(more_answers[1])),
        ("Larkmoor Home Loans", "101", str(more_answers[2])),
    ]
    # Each packet holds its own month.
    assert [entry["thing"] for entry in by_title["make_board_packet"]] == [
        thing("packet", period=month)
        for month in ("2025-01", "2025-02", "2025-03", "2025-04")
    ]
    assert len(by_title["create_vendor"]) == 1


def _name_of(association_id: UUID) -> str:
    return str(
        Association.objects.values_list("name", flat=True).get(pk=association_id)
    )


# --- U5-3 --------------------------------------------------------------------------


def _outside_the_payload(entry: dict[str, Any]) -> str:
    """Everything an entry of the list sends but its payload, as text."""
    return json.dumps(
        {name: value for name, value in entry.items() if name != "payload"}
    )


@pytest.mark.django_db
def test_nothing_is_guessed_and_nothing_crosses_the_fence(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=U5-3: the Audit log names a thing only where the server
    read it inside the company's fence, and a payload that was never
    accepted, or holds a value of the wrong type, names nothing and never
    fails the page;
    fails_when=an entry whose payload names another company's vendor has a
    thing, a name or a target, or that vendor's id stands anywhere in the
    answer but in the payload as stored; an entry whose payload names a
    month of another company's association has a target, or loses its
    month; an entry refused with
    `validation_error` has a thing, also one whose payload holds a name and
    an approval whose proposal's stored payload no longer holds; a bill
    whose vendor does not exist has a name, or loses its number or its
    amount; an entry with a number where an id belongs, a text that is no
    id, no `period`, or a number as its `name` has a thing or fails the
    list; an entry with a yes or no where an amount belongs has an amount;
    or company B's log holds a name or an id of company A;
    no_claim=two companies; four entries are written by the test itself,
    as a command that was carried out with no key leaves one, since no
    command accepts such a payload.
    """
    a, b = two_companies.a, two_companies.b
    admin = world.admin
    client = world.client("read_only")
    set_company(a.id)

    # A vendor of company B, named by a call of company A: not found.
    crossed = run_command(
        "update_vendor", {"vendor_id": str(b.vendor_id), "phone": "555-0100"}, admin
    )
    assert (crossed.outcome, crossed.error_code) == ("rejected_invalid", "not_found")
    # A month of an association of company B, named by a call of company
    # A: not found. The month is the payload's, and the association was
    # not read, so there is no page to lead to.
    crossed_month = run_command(
        "close_period",
        {"association_id": str(b.association_ids[1]), "period": "2025-02"},
        admin,
    )
    assert (crossed_month.outcome, crossed_month.error_code) == (
        "rejected_invalid",
        "not_found",
    )
    # Refused as not valid: an empty payload, one that holds a name, and
    # one with a number where an id belongs.
    empty = run_command("create_vendor", {}, admin)
    with_a_name = run_command(
        "create_vendor", {"name": "Named But Refused", "trade": "no such trade"}, admin
    )
    a_number = run_command(
        "update_vendor", {"vendor_id": 7, "phone": "555-0101"}, admin
    )
    # An approval whose proposal's stored payload no longer holds: the
    # approval's own payload was accepted, and its handler refused it.
    emptied = world.propose(
        "create_vendor", {"name": "Emptied Roofing", "trade": "roofing"}
    )
    assert Proposal.objects.filter(pk=emptied).update(payload={}) == 1
    not_held = run_command("approve_proposal", {"proposal_id": str(emptied)}, admin)
    for refused in (empty, with_a_name, a_number, not_held):
        assert (refused.outcome, refused.error_code) == (
            "rejected_invalid",
            "validation_error",
        ), refused
    # Beside it, a rejection of a proposal whose payload holds: it names
    # the vendor the proposal would have added.
    held = world.propose("create_vendor", {"name": "Held Roofing", "trade": "roofing"})
    rejected = _call("reject_proposal", {"proposal_id": str(held)}, admin)
    # A bill whose vendor does not exist: refused, not found. Its number
    # and its amount are the payload's, which was accepted.
    books = books_of(a.association_ids[0])
    no_vendor = run_command(
        "record_vendor_invoice",
        {
            "association_id": str(books.association_id),
            "vendor_id": str(MISSING),
            "invoice_number": "NG-0001",
            "invoice_date": "2025-03-10",
            "amount_cents": 4_321,
            "expense_account_id": books.account_id("expense_plumbing"),
            "description": "Nobody's work",
        },
        admin,
    )
    assert (no_vendor.outcome, no_vendor.error_code) == (
        "rejected_invalid",
        "not_found",
    )
    # Four entries the test writes itself, each as carried out and none
    # under a key: a number where the vendor's id belongs, a text that is
    # no id, no `period`, and a number as a name.
    nothing_named = [
        _insert(a.id, "update_vendor", {"vendor_id": 7, "phone": "555-0102"}),
        _insert(a.id, "match_bank_statement", {"statement_id": "no statement at all"}),
        _insert(
            a.id, "make_board_packet", {"association_id": str(a.association_ids[1])}
        ),
        _insert(a.id, "create_vendor", {"name": 7, "trade": "roofing"}),
    ]
    # And beside each, the same command with a payload that holds.
    beside = {
        _insert(
            a.id, "update_vendor", {"vendor_id": str(a.vendor_id), "phone": "555-0103"}
        ): thing(
            "named",
            name="Alder Landscaping",
            target=thing_target("vendor", vendor_id=a.vendor_id),
        ),
        _insert(
            a.id, "match_bank_statement", {"statement_id": str(a.bank_statement_id)}
        ): thing(
            "bank_month",
            name="Alder reserve account",
            period="2025-01",
            target=_bank(a.association_ids[1], a.bank_account_id, "2025-01"),
        ),
        _insert(
            a.id,
            "make_board_packet",
            {"association_id": str(a.association_ids[1]), "period": "2025-01"},
        ): thing("packet", period="2025-01"),
        _insert(a.id, "create_vendor", {"name": "Seven Roofing", "trade": "roofing"}): (
            thing("named", name="Seven Roofing")
        ),
        # A yes or no where an amount belongs: the vendor and the number
        # are named, and no amount is read from it.
        _insert(
            a.id,
            "record_vendor_invoice",
            {
                "vendor_id": str(a.vendor_id),
                "invoice_number": "NG-0002",
                "amount_cents": True,
            },
        ): thing("bill", name="Alder Landscaping", invoice_number="NG-0002"),
    }

    # The list answers 200 for every page, whatever a payload holds.
    entries = _entries(client)

    of_crossed = entries[str(crossed.audit_id)]
    assert of_crossed["thing"] is None
    # The payload is as it was stored, and nothing else holds that id.
    assert of_crossed["payload"]["vendor_id"] == str(b.vendor_id)
    assert str(b.vendor_id) not in _outside_the_payload(of_crossed)
    # An association's id is sent on only where the reading found that
    # association: the month is named, and has no target.
    of_crossed_month = entries[str(crossed_month.audit_id)]
    assert of_crossed_month["thing"] == thing("month", period="2025-02")
    assert str(b.association_ids[1]) not in _outside_the_payload(of_crossed_month)
    for refused in (empty, with_a_name, a_number, not_held):
        assert entries[str(refused.audit_id)]["thing"] is None, refused
    assert entries[str(with_a_name.audit_id)]["payload"]["name"] == "Named But Refused"
    assert entries[str(rejected.audit_id)]["thing"] == thing(
        "named", command_name="create_vendor", name="Held Roofing"
    )
    assert entries[str(no_vendor.audit_id)]["thing"] == thing(
        "bill", invoice_number="NG-0001", amount_cents=4_321
    )
    for entry_id in nothing_named:
        assert entries[entry_id]["thing"] is None, entries[entry_id]["command_name"]
    for entry_id, named in beside.items():
        assert entries[entry_id]["thing"] == named, entries[entry_id]["command_name"]
    # Nothing of company B is in company A's answer outside a payload.
    theirs = [
        str(value)
        for value in (
            b.id,
            b.vendor_id,
            *b.association_ids,
            *b.unit_ids,
            *b.person_ids,
            b.bank_account_id,
            b.bank_statement_id,
            b.board_packet_id,
            b.document_id,
            b.questionnaire_id,
            b.email_id,
        )
    ]
    for entry in entries.values():
        sent = _outside_the_payload(entry)
        assert "Birch" not in sent, entry["command_name"]
        assert not [value for value in theirs if value in sent], entry["command_name"]

    # A staff member of company B reads their own log: an entry of theirs
    # whose payload names company A's vendor names nothing, and no thing of
    # their log holds a name or an id of company A.
    set_company(b.id)
    crossed_back = _insert(
        b.id, "update_vendor", {"vendor_id": str(a.vendor_id), "phone": "555-0104"}
    )
    own = _insert(
        b.id, "update_vendor", {"vendor_id": str(b.vendor_id), "phone": "555-0105"}
    )
    as_b = ApiClient()
    assert as_b.login(b.admin_email).status_code == 200
    of_b = _entries(as_b)
    assert of_b[crossed_back]["thing"] is None
    assert of_b[own]["thing"] == thing(
        "named",
        name="Birch Landscaping",
        target=thing_target("vendor", vendor_id=b.vendor_id),
    )
    assert not set(of_b) & set(entries)
    ours = [
        str(value)
        for value in (
            a.id,
            a.vendor_id,
            *a.association_ids,
            a.bank_account_id,
            a.board_packet_id,
            a.document_id,
            a.questionnaire_id,
            a.email_id,
        )
    ]
    named_by_b = [entry["thing"] for entry in of_b.values() if entry["thing"]]
    assert len(named_by_b) > 20
    for named in named_by_b:
        sent = json.dumps(named)
        # No name of company A's rows, and none this test gave one.
        for theirs_alone in ("Alder", "Held Roofing", "Seven Roofing", "Refused"):
            assert theirs_alone not in sent, named
        assert not [value for value in ours if value in sent], named
    set_company(a.id)


# --- U5-8 --------------------------------------------------------------------------

_NO_TOKENS = {
    "model": "stand-in",
    "prompt_version": "stand-in",
    "input_tokens": 0,
    "output_tokens": 0,
    "cache_read_tokens": 0,
    "cache_write_tokens": 0,
}


@pytest.mark.django_db
def test_an_entry_of_every_command_names_what_the_table_states(world: World) -> None:
    """protects=U5-8: an entry of the Audit log names the thing its
    command touched, by the rule of that command, from the entry's payload
    and from the result stored for it;
    fails_when=for an entry of any command of the table, or of one of the
    four names written outside the action layer, the kind, a value or the
    target is another than the table states for the row the test made; a
    command of the table has no entry here; an entry that made a packet
    under a key lacks the packet's version or its target; the entry an
    approval wrote for the stored command has a version or a target; the
    approval's own entry lacks the stored command's name, the month, the
    version or the target; an entry that proposed names another thing than
    its proposal's item on Work; a decision on a proposal whose command
    names nothing holds more than that command's name; or a call that was
    refused and sent again under the same key reads the result of the call
    that was carried out;
    no_claim=one entry of each command, made on books this test builds: a
    month at the close desk, an association with a ledger and one whose
    fiscal year starts in February; the names the fixture gives its rows
    are not read, but for the company's own, which a company's bootstrap
    alone writes.
    """
    company = world.company
    admin = world.admin
    system = Actor.system(company.id)
    desk = build_close_desk(world, name="Things Desk")
    desk_id = str(desk.association_id)
    set_company(company.id)
    # The entry each command left, by the command's name, and what the
    # table states for it.
    ids: dict[str, str] = {}
    expected: dict[str, dict[str, Any]] = {}

    def did(name: str, payload: Any, actor: Actor = admin) -> dict[str, Any]:
        """Carry a command out, and keep the id of the entry it wrote."""
        outcome = _call(name, payload, actor)
        assert name not in ids, name
        ids[name] = str(outcome.audit_id)
        assert outcome.result is not None
        return outcome.result

    def written_outside(name: str, **holds: str) -> None:
        """Keep the id of the one entry of a name that is written outside
        the action layer, found by what its payload holds."""
        ids[name] = str(
            AuditEntry.objects.get(
                command_name=name,
                **{f"payload__{key}": value for key, value in holds.items()},
            ).id
        )

    # --- The company's own: an association, an agent, staff and limits ---
    court = did(
        "create_association", {"name": "Things Court", "kind": "condo", "state": "TX"}
    )["association_id"]
    expected["create_association"] = thing("named", name="Things Court")
    did("create_agent", {"name": "Things Agent"})
    expected["create_agent"] = thing("named", name="Things Agent")
    staff_id, staff_email = add_staff(company.id, "read_only")
    written_outside("create_staff", email=staff_email)
    expected["create_staff"] = thing("named", name=staff_email)
    # A company's bootstrap is the one entry of its name in its log.
    written_outside("bootstrap_company")
    expected["bootstrap_company"] = thing("named", name="Alder Management")
    did(
        "assign_staff",
        {"association_id": court, "staff_user_id": str(staff_id), "assigned": True},
    )
    expected["assign_staff"] = thing("named", name=staff_email)
    # The world's manager is given a name: the entry names the person by
    # the email address, and holds the name that call set.
    did(
        "set_staff_name",
        {"staff_user_id": str(world.staff_ids["manager"]), "name": "Dana Whitcombe"},
    )
    expected["set_staff_name"] = thing(
        "named", name=world.emails["manager"], name_set="Dana Whitcombe"
    )
    did(
        "set_autonomy_level",
        {"association_id": court, "command_name": "create_person", "level": "off"},
    )
    expected["set_autonomy_level"] = thing("command", command_name="create_person")
    did(
        "set_spend_cap",
        {"association_id": court, "command_name": "test_spend", "cap_cents": 4_321},
    )
    expected["set_spend_cap"] = thing(
        "command", command_name="test_spend", amount_cents=4_321
    )

    # --- A home and a person --------------------------------------------------
    unit_id = did(
        "create_unit",
        {
            "association_id": court,
            "label": "T-7",
            "street": "7 Things Court",
            "city": "Springfield",
            "postal_code": "00000",
        },
    )["unit_id"]
    expected["create_unit"] = thing("home", home="T-7")
    person_id = did(
        "create_person",
        {"full_name": "Tess Thing", "email": "tess.thing@example.com"},
    )["person_id"]
    expected["create_person"] = thing("named", name="Tess Thing")
    occupants = {
        "unit_id": unit_id,
        "person_ids": [person_id],
        "start_date": "2024-01-01",
    }
    did("set_ownership", occupants)
    did("set_residency", occupants)
    expected["set_ownership"] = expected["set_residency"] = thing("home", home="T-7")
    did(
        "set_board_seat",
        {
            "association_id": court,
            "person_id": person_id,
            "title": "treasurer",
            "start_date": "2024-01-01",
        },
    )
    invite_id = UUID(did("invite_owner", {"person_id": person_id})["invite_id"])
    # The two names of an owner's login, written outside the action layer:
    # a staff member takes the link, and the owner sets a password.
    assert logins.take_link(StaffUser.objects.get(pk=company.admin_id), invite_id)
    logins.set_password(company.id, invite_id, PASSWORD)
    written_outside("take_portal_link", invite_id=str(invite_id))
    written_outside("activate_portal_login", invite_id=str(invite_id))
    did("set_portal_access", {"person_id": person_id, "active": False})
    for name in (
        "set_board_seat",
        "invite_owner",
        "take_portal_link",
        "activate_portal_login",
        "set_portal_access",
    ):
        expected[name] = thing("named", name="Tess Thing")

    # --- A vendor and what is on file for it ------------------------------------
    vendor_id = did(
        "create_vendor",
        {
            "name": "Thing Plumbing",
            "trade": "plumbing",
            "email": "thing.plumbing@example.com",
        },
    )["vendor_id"]
    # The entry that made it names it as the payload did; every entry that
    # names it by its id reads the name it has today.
    expected["create_vendor"] = thing(
        "named",
        name="Thing Plumbing",
        target=thing_target("vendor", vendor_id=vendor_id),
    )
    did("update_vendor", {"vendor_id": vendor_id, "name": "Thing Plumbing and Heating"})
    did(
        "record_vendor_tax_form",
        {
            "vendor_id": vendor_id,
            "received_on": "2024-05-06",
            "tax_classification": "partnership",
        },
    )
    did(
        "record_vendor_insurance",
        {
            "vendor_id": vendor_id,
            "kind": "general_liability",
            "carrier": "Alderwick Casualty Mutual",
            "policy_number": "DEMO-GL-000777",
            "expires_on": "2031-06-01",
        },
    )
    did(
        "record_vendor_license",
        {
            "vendor_id": vendor_id,
            "license_number": "DEMO-LIC-000777",
            "issued_by": "Demo licensing board",
            "expires_on": "2031-06-01",
        },
    )
    # One certificate with both kinds of cover, and what stands on it.
    did(
        "record_insurance_certificate",
        certificate_payload(vendor_id, cover_payload(), compensation_payload()),
    )
    # What the company requires of every vendor names nothing: its phrase
    # says enough.
    required = _call("set_liability_requirement", requirement_payload(), admin)
    # The four names of a vendor's login, two of them written outside the
    # action layer: a staff member takes the link, and the vendor sets a
    # password.
    vendor_invite_id = UUID(did("invite_vendor", {"vendor_id": vendor_id})["invite_id"])
    assert vendor_logins.take_link(
        StaffUser.objects.get(pk=company.admin_id), vendor_invite_id
    )
    vendor_logins.set_password(company.id, vendor_invite_id, PASSWORD)
    written_outside("take_vendor_link", invite_id=str(vendor_invite_id))
    written_outside("activate_vendor_login", invite_id=str(vendor_invite_id))
    did("set_vendor_portal_access", {"vendor_id": vendor_id, "active": False})
    for name in (
        "update_vendor",
        "record_vendor_tax_form",
        "record_vendor_insurance",
        "record_vendor_license",
        "record_insurance_certificate",
        "invite_vendor",
        "take_vendor_link",
        "activate_vendor_login",
        "set_vendor_portal_access",
    ):
        expected[name] = thing(
            "named",
            name="Thing Plumbing and Heating",
            target=thing_target("vendor", vendor_id=vendor_id),
        )

    # --- The ledger of Things Court ---------------------------------------------
    did(
        "set_up_ledger",
        {
            "association_id": court,
            "first_period": "2025-01",
            "opening_operating_cash_cents": 100_000,
            "opening_reserve_cash_cents": 50_000,
        },
    )
    expected["set_up_ledger"] = thing("month", period="2025-01")
    did("open_next_year", {"association_id": court, "first_period": "2026-01"})
    expected["open_next_year"] = thing("month", period="2026-01")
    books = books_of(UUID(court))
    account_id = did(
        "open_bank_account",
        {
            "association_id": court,
            "account_role": "operating_cash",
            "name": "Things operating",
            "opened_on": "2025-01-01",
            "opening_balance_cents": 100_000,
        },
    )["bank_account_id"]
    # The account the result names, and no month.
    expected["open_bank_account"] = thing(
        "named",
        name="Things operating",
        target=thing_target("bank", association_id=court, bank_account_id=account_id),
    )
    did(
        "import_bank_statement",
        statement_payload(account_id, "2025-01", 100_000, []),
    )
    expected["import_bank_statement"] = thing(
        "bank_month",
        name="Things operating",
        period="2025-01",
        target=_bank(UUID(court), UUID(account_id), "2025-01"),
    )
    entry_id = did(
        "post_journal_entry",
        books.entry(
            ("expense_plumbing", "debit", 500),
            ("operating_cash", "credit", 500),
            entry_date="2025-01-15",
            memo="A memo of things",
        ),
    )["entry_id"]
    expected["post_journal_entry"] = thing(
        "entry", name="A memo of things", day="2025-01-15"
    )
    did(
        "reverse_journal_entry",
        {"entry_id": entry_id, "entry_date": "2025-01-16", "memo": "Posted in error"},
    )
    expected["reverse_journal_entry"] = thing(
        "entry", name="Posted in error", day="2025-01-16"
    )
    # An assessment with a share for the reserve fund, so that once it is
    # paid the operating fund owes the reserve fund what a transfer settles.
    did(
        "bill_assessment",
        {
            "unit_id": unit_id,
            "period_label": "2025-01",
            "due_date": "2025-01-01",
            "amount_cents": 30_000,
            "reserve_cents": 5_000,
        },
    )
    expected["bill_assessment"] = thing("home", home="T-7", amount_cents=30_000)
    did(
        "record_owner_payment",
        {
            "unit_id": unit_id,
            "received_date": "2025-01-10",
            "amount_cents": 31_000,
            "method": "check",
            "reference": "Things check 1",
        },
    )
    expected["record_owner_payment"] = thing("home", home="T-7", amount_cents=31_000)
    did(
        "transfer_between_funds",
        {"association_id": court, "transfer_date": "2025-01-17", "amount_cents": 2_500},
    )
    expected["transfer_between_funds"] = thing(
        "transfer", amount_cents=2_500, day="2025-01-17"
    )
    bill_id = did(
        "record_vendor_invoice",
        {
            "association_id": court,
            "vendor_id": vendor_id,
            "invoice_number": "TH-0001",
            "invoice_date": "2025-01-20",
            "amount_cents": 12_345,
            "expense_account_id": books.account_id("expense_plumbing"),
            "description": "Things plumbing, January",
        },
    )["bill_id"]
    # Approved by one person and paid by another.
    did(
        "approve_vendor_bill",
        {"bill_id": bill_id, "approved_on": "2025-01-21"},
        world.actors["manager"],
    )
    did(
        "pay_vendor_bill",
        {
            "bill_id": bill_id,
            "paid_date": "2025-01-22",
            "amount_cents": 12_345,
            "method": "check",
            "check_number": 7001,
        },
    )
    # The bill is given a due day, and then a second one: the two calls
    # are of one bill and read apart by their days.
    did("record_vendor_bill_due_day", {"bill_id": bill_id, "due_date": "2025-02-04"})
    second_due_day = _call(
        "record_vendor_bill_due_day",
        {"bill_id": bill_id, "due_date": "2025-02-19"},
        admin,
    )
    # The vendor's name as it is today, and the bill's number and amount.
    for name in ("record_vendor_invoice", "approve_vendor_bill", "pay_vendor_bill"):
        expected[name] = thing(
            "bill",
            name="Thing Plumbing and Heating",
            invoice_number="TH-0001",
            amount_cents=12_345,
        )
    # The same three values, read from the bill, and the day the call gave
    # it. A bill has no page of its own, so the thing has no target.
    expected["record_vendor_bill_due_day"] = thing(
        "bill",
        name="Thing Plumbing and Heating",
        invoice_number="TH-0001",
        amount_cents=12_345,
        day="2025-02-04",
    )
    did(
        "adopt_budget",
        {
            "association_id": court,
            "first_month": "2025-01",
            "adopted_on": "2025-01-01",
            "lines": [
                {
                    "account_id": books.account_id("operating_assessment_revenue"),
                    "monthly_cents": [100_000] * 12,
                }
            ],
        },
    )
    expected["adopt_budget"] = thing("year", period="2025-01")
    document_id = did(
        "record_document",
        {
            "association_id": court,
            "kind": "declaration",
            "title": "Declaration of Things Court",
            "effective_date": "2020-01-01",
            "sections": [
                {
                    "number": "1",
                    "heading": "Name",
                    "body": "The community is known as Things Court.",
                }
            ],
        },
    )["document_id"]
    expected["record_document"] = thing(
        "named",
        name="Declaration of Things Court",
        target=thing_target("document", association_id=court, document_id=document_id),
    )

    # --- The inspections of Things Court ------------------------------------------
    # A rule line for the lawn, which cites the one section of that
    # declaration: the kind, the document's title, and the association's
    # rule lines as the target.
    did(
        "record_inspection_rule",
        {
            "association_id": court,
            "kind": "lawn",
            "document_id": document_id,
            "section_number": "1",
            "pickup_weekday": None,
            "in_force": True,
        },
    )
    expected["record_inspection_rule"] = thing(
        "inspection_rule",
        name="Declaration of Things Court",
        rule_kind="lawn",
        target=thing_target("inspections", association_id=court),
    )
    walked = did(
        "start_inspection_round", {"association_id": court, "walked_on": "2025-02-12"}
    )["round_id"]
    # The day walked, and the round itself.
    expected["start_inspection_round"] = thing(
        "inspection_round",
        day="2025-02-12",
        target=thing_target("inspections", association_id=court, round_id=walked),
    )
    # A photograph of T-7. Its bytes come beside the call and are in no
    # payload, so the call is made by the inspections' own helper and not
    # by `did`, as the system actor, which alone adds a file the company
    # does not hold.
    pictured = add_photograph(system, walked, unit_id, png(tail=b"Things, February"))
    assert pictured.outcome == "executed", pictured
    assert pictured.audit_id is not None and pictured.result is not None
    assert "add_inspection_photograph" not in ids
    ids["add_inspection_photograph"] = str(pictured.audit_id)
    photograph_id = pictured.result["photograph_id"]
    # The home, the round's day, and the photograph in its round.
    expected["add_inspection_photograph"] = thing(
        "inspection_photograph",
        home="T-7",
        day="2025-02-12",
        target=thing_target(
            "inspections",
            association_id=court,
            round_id=walked,
            photograph_id=photograph_id,
        ),
    )
    violation_id = did(
        "record_inspection_finding",
        {
            "photograph_id": photograph_id,
            "kind": "lawn",
            "observation": "The front lawn has not been mowed.",
        },
    )["violation_id"]
    of_violation = thing_target(
        "inspections", association_id=court, violation_id=violation_id
    )
    # The kind, the home, the round's day, and the violation it opened.
    expected["record_inspection_finding"] = thing(
        "violation",
        rule_kind="lawn",
        home="T-7",
        day="2025-02-12",
        target=of_violation,
    )
    # A notice, made by the system actor, which is held to no draft: the
    # notice's own day.
    did(
        "make_violation_notice",
        {
            "violation_id": violation_id,
            "notice_date": "2025-02-14",
            "cure_by": "2025-02-28",
        },
        system,
    )
    expected["make_violation_notice"] = thing(
        "violation",
        rule_kind="lawn",
        home="T-7",
        day="2025-02-14",
        target=of_violation,
    )
    # A round of March, with a photograph that shows the lawn put right
    # and one added by mistake. The closing names the violation and no
    # day, and the withdrawal the home and its round's day and no target.
    later = executed(
        "start_inspection_round",
        {"association_id": court, "walked_on": "2025-03-12"},
        admin,
    )["round_id"]
    put_right = add_photograph(system, later, unit_id, png(tail=b"Things, March"))
    mistaken = add_photograph(system, later, unit_id, png(tail=b"Things, a mistake"))
    for outcome in (put_right, mistaken):
        assert outcome.outcome == "executed", outcome
    assert put_right.result is not None and mistaken.result is not None
    # What came with the agent that reads the photographs, each call made
    # as the runner and a person make it, for the photograph of March that
    # shows the lawn put right. The record of a reading, as the system
    # actor: the home, the round's day, and the photograph in its round.
    put_right_id = put_right.result["photograph_id"]
    in_march = thing_target(
        "inspections", association_id=court, round_id=later, photograph_id=put_right_id
    )
    did("log_photograph_reading", reading_payload(world, put_right_id), system)
    expected["log_photograph_reading"] = thing(
        "inspection_photograph", home="T-7", day="2025-03-12", target=in_march
    )
    # A proposal to close the violation by that photograph, which the
    # fixture's agent makes, and the record that it was proposed, as the
    # system actor: the violation, as a closing names it. A person then
    # rejects the proposal, so that it does not wait on Work below.
    to_close = world.propose(
        "close_violation", closing_payload(violation_id, put_right_id)
    )
    did(
        "log_closing_proposal",
        {
            "violation_id": violation_id,
            "photograph_id": put_right_id,
            "agent_id": str(company.agent_id),
            "proposal_id": str(to_close),
        },
        system,
    )
    expected["log_closing_proposal"] = thing(
        "violation", rule_kind="lawn", home="T-7", target=of_violation
    )
    executed("reject_proposal", {"proposal_id": str(to_close)}, admin)
    # A person's look at that photograph: the photograph, as the record of
    # its reading names it.
    did("record_photograph_looked_at", {"photograph_id": put_right_id, "note": "Mown."})
    expected["record_photograph_looked_at"] = thing(
        "inspection_photograph", home="T-7", day="2025-03-12", target=in_march
    )
    did(
        "close_violation",
        {
            "violation_id": violation_id,
            "reason": "cured",
            "photograph_id": put_right.result["photograph_id"],
            "note": "",
        },
    )
    expected["close_violation"] = thing(
        "violation", rule_kind="lawn", home="T-7", target=of_violation
    )
    did(
        "withdraw_inspection_photograph",
        {
            "photograph_id": mistaken.result["photograph_id"],
            "why": "Added to the wrong round.",
        },
        system,
    )
    expected["withdraw_inspection_photograph"] = thing(
        "inspection_photograph", home="T-7", day="2025-03-12"
    )

    # --- The bank and the close, at the desk -------------------------------------
    # The desk's January: the check of 125.00 the bank shows on the 24th is
    # matched by hand to the payment's line of the books, the rest by rule,
    # the fee of 15.00 is recorded, and the operating account reconciled.
    payment = VendorPayment.objects.get(
        association_id=desk.association_id, amount_cents=12_500
    )
    cash_line = JournalLine.objects.get(
        entry_id=payment.entry_id, account_id=desk.books.account_id("operating_cash")
    )
    did(
        "match_bank_line",
        {
            "bank_line_id": str(desk.line(desk.operating_statement, 3)),
            "journal_line_ids": [str(cash_line.id)],
        },
    )
    expected["match_bank_line"] = thing(
        "bank_line",
        name="Operating account",
        amount_cents=12_500,
        day="2025-01-24",
        target=_bank(desk.association_id, desk.operating_account, "2025-01"),
    )
    did("match_bank_statement", {"statement_id": str(desk.operating_statement)})
    did(
        "record_bank_item",
        {"bank_line_id": str(desk.line(desk.operating_statement, 4))},
    )
    expected["record_bank_item"] = thing(
        "bank_line",
        name="Operating account",
        amount_cents=1_500,
        day="2025-01-31",
        target=_bank(desk.association_id, desk.operating_account, "2025-01"),
    )
    reconciliation_id = did(
        "reconcile_bank_account", {"statement_id": str(desk.operating_statement)}
    )["reconciliation_id"]
    expected["match_bank_statement"] = expected["reconcile_bank_account"] = thing(
        "bank_month",
        name="Operating account",
        period="2025-01",
        target=_bank(desk.association_id, desk.operating_account, "2025-01"),
    )
    # A review of that reconciliation, by the world's accountant, since
    # the admin reconciled: its entry names what the reconciliation's own
    # names, the bank account and the month.
    did(
        "review_bank_reconciliation",
        {"reconciliation_id": reconciliation_id},
        world.actors["accountant"],
    )
    expected["review_bank_reconciliation"] = expected["reconcile_bank_account"]
    # The reserve account, which is not looked at here, and the close.
    executed(
        "match_bank_statement", {"statement_id": str(desk.reserve_statement)}, admin
    )
    executed(
        "record_bank_item",
        {"bank_line_id": str(desk.line(desk.reserve_statement, 2))},
        admin,
    )
    executed(
        "reconcile_bank_account", {"statement_id": str(desk.reserve_statement)}, admin
    )
    did("close_period", {"association_id": desk_id, "period": "2025-01"})
    expected["close_period"] = thing(
        "month",
        period="2025-01",
        target=thing_target("trial-balance", association_id=desk_id, period="2025-01"),
    )

    # --- A fiscal year, and a packet asked for twice under one key ------------------
    # An association whose fiscal year starts in February: the year from
    # February 2024 ends with January 2025, its one month in the books.
    year_id = executed(
        "create_association",
        {
            "name": "Things Year",
            "kind": "hoa",
            "state": "TX",
            "fiscal_year_start_month": 2,
        },
        admin,
    )["association_id"]
    executed(
        "set_up_ledger",
        {
            "association_id": year_id,
            "first_period": "2025-01",
            "opening_operating_cash_cents": 0,
            "opening_reserve_cash_cents": 0,
        },
        admin,
    )
    # A packet for a month that is open is refused; asked for again under
    # the same key once the month is closed, it is made.
    asked_twice = {"association_id": year_id, "period": "2025-01"}
    too_early = run_command("make_board_packet", asked_twice, admin, "things-one-key")
    assert too_early.outcome == "rejected_invalid", too_early
    close(admin, UUID(year_id), "2025-01")
    in_time = _call("make_board_packet", asked_twice, admin, "things-one-key")
    assert in_time.result is not None and in_time.result["version"] == 1
    did("close_fiscal_year", {"association_id": year_id, "fiscal_year": "2024-02"})
    expected["close_fiscal_year"] = thing("year", period="2024-02")

    # --- A packet, and what the agents' runners log ---------------------------------
    packet = did("make_board_packet", {"association_id": desk_id, "period": "2025-01"})
    assert packet["version"] == 1
    expected["make_board_packet"] = thing(
        "packet",
        period="2025-01",
        version=1,
        target=thing_target(
            "board-packet",
            association_id=desk_id,
            packet_id=packet["board_packet_id"],
        ),
    )

    def stored_on(table: str, row_id: str) -> str:
        """The UTC day of the time a row was stored, read from the row."""
        with connection.cursor() as cursor:
            cursor.execute(f"SELECT created_at FROM {table} WHERE id = %s", [row_id])
            row = cursor.fetchone()
        assert row is not None
        stored_at: datetime.datetime = row[0]
        return stored_at.astimezone(datetime.UTC).date().isoformat()

    # That packet recorded as given to the board and its review as
    # ratified, each on the UTC day its row holds: both entries name the
    # packet, as the entry that made it does.
    made_on = stored_on("board_packet", packet["board_packet_id"])
    did(
        "record_packet_given",
        {
            "board_packet_id": packet["board_packet_id"],
            "given_on": made_on,
            "method": "email",
            "given_to": "The five directors",
        },
    )
    did(
        "record_packet_ratified",
        {"board_packet_id": packet["board_packet_id"], "ratified_on": made_on},
    )
    expected["record_packet_given"] = expected["record_packet_ratified"] = expected[
        "make_board_packet"
    ]
    did(
        "log_board_report_draft",
        {
            "association_id": desk_id,
            "period": "2025-01",
            "outcome": "needs_person",
            "disposition": "refused",
            "reason": "The model refused to write this month's report.",
            "statements": [],
            "figures_sha256": "0" * 64,
            **_NO_TOKENS,
        },
        system,
    )
    expected["log_board_report_draft"] = thing(
        "report",
        period="2025-01",
        target=thing_target("board-reports", association_id=desk_id, period="2025-01"),
    )
    did(
        "log_close_preparation",
        {
            "association_id": desk_id,
            "period": "2025-02",
            "number": 1,
            "outcome": "needs_person",
            "reason": "not_tied",
            "steps": [],
        },
        system,
    )
    expected["log_close_preparation"] = thing(
        "close",
        period="2025-02",
        target=thing_target("close", association_id=desk_id),
    )
    # A questionnaire for a home of the desk's association, whose January
    # is closed by now.
    home_id = executed(
        "create_unit",
        {
            "association_id": desk_id,
            "label": "D-9",
            "street": "9 Desk Way",
            "city": "Springfield",
            "postal_code": "00000",
        },
        admin,
    )["unit_id"]
    questionnaire_id = did(
        "receive_lender_questionnaire",
        {
            "association_id": desk_id,
            "unit_id": home_id,
            "lender_name": "Thornfield Lending",
            "received_date": "2025-02-10",
            "questions": ["How many units are in the project?"],
        },
    )["questionnaire_id"]
    # A second questionnaire of that lender and that home, taken in with a
    # return-by day and a contact: its entry names what the first one's
    # names, and neither the day nor anything of the contact.
    with_the_four = _call(
        "receive_lender_questionnaire",
        {
            "association_id": desk_id,
            "unit_id": home_id,
            "lender_name": "Thornfield Lending",
            "received_date": "2025-02-10",
            "questions": ["How many units are in the project?"],
            "return_by": "2025-02-24",
            "contact_name": "Marlow Quince",
            "contact_email": "marlow.quince@example.com",
            "contact_phone": "555-0147",
        },
        admin,
    )
    did(
        "log_questionnaire_draft",
        {
            "questionnaire_id": questionnaire_id,
            "agent_id": str(company.agent_id),
            "as_of_period_id": str(desk.period().id),
            "outcome": "needs_person",
            "disposition": "refused",
            "reason": "the model declined to answer",
            "unusable": [],
            **_NO_TOKENS,
        },
        system,
    )
    answer_sheet_id = did(
        "finalize_lender_questionnaire",
        {
            "questionnaire_id": questionnaire_id,
            "as_of": "2025-01",
            "answers": [
                {
                    "question": 1,
                    "label": "not_found",
                    "answer": "Nothing on file answers this question.",
                    "value": None,
                    "sources": [],
                }
            ],
        },
    )["answer_sheet_id"]
    for name in (
        "receive_lender_questionnaire",
        "log_questionnaire_draft",
        "finalize_lender_questionnaire",
    ):
        expected[name] = thing(
            "questionnaire",
            name="Thornfield Lending",
            home="D-9",
            target=thing_target("questionnaire", questionnaire_id=questionnaire_id),
        )
    # That sheet recorded as sent to the lender, on the UTC day its row
    # holds: the entry names the sheet's questionnaire, as the entry that
    # finalized it does.
    did(
        "record_answer_sheet_sent",
        {
            "answer_sheet_id": answer_sheet_id,
            "sent_on": stored_on("questionnaire_answer_sheet", answer_sheet_id),
            "method": "email",
            "sent_to": "Thornfield Lending",
        },
    )
    expected["record_answer_sheet_sent"] = expected["finalize_lender_questionnaire"]
    email_id = did(
        "receive_invoice_email",
        {
            "source_key": "things:1",
            "received_date": "2025-03-01",
            "from_address": "Thing Plumbing <billing@example.com>",
            "subject": "Invoice TH-9",
            "body": "Invoice TH-9 for work done.",
        },
    )["email_id"]
    did(
        "log_invoice_coding",
        {
            "email_id": email_id,
            "agent_id": str(company.agent_id),
            "outcome": "needs_person",
            "disposition": "declined",
            "reason": "no association is named",
            **_NO_TOKENS,
        },
        system,
    )
    expected["receive_invoice_email"] = expected["log_invoice_coding"] = thing(
        "email",
        name="Invoice TH-9",
        target=thing_target("invoices", email_id=email_id),
    )

    # --- Decisions ------------------------------------------------------------------
    # The agent proposes a second packet of the desk's January, and a
    # person approves it: version 2.
    to_approve = world.propose(
        "make_board_packet", {"association_id": desk_id, "period": "2025-01"}
    )
    approved = did("approve_proposal", {"proposal_id": str(to_approve)})
    assert approved["result"]["version"] == 2
    expected["approve_proposal"] = thing(
        "packet",
        command_name="make_board_packet",
        period="2025-01",
        version=2,
        target=thing_target(
            "board-packet",
            association_id=desk_id,
            packet_id=approved["result"]["board_packet_id"],
        ),
    )
    to_reject = world.propose(
        "create_vendor", {"name": "Rejected Roofing", "trade": "roofing"}
    )
    did("reject_proposal", {"proposal_id": str(to_reject)})
    expected["reject_proposal"] = thing(
        "named", command_name="create_vendor", name="Rejected Roofing"
    )
    # A proposal whose command names nothing, held over the cap of 43.21,
    # and rejected: the command stands alone.
    over_cap = run_command(
        "test_spend", {"association_id": court, "amount_cents": 20_000}, world.agent
    )
    assert over_cap.outcome == "held_over_cap" and over_cap.result is not None
    of_nothing = _call(
        "reject_proposal", {"proposal_id": over_cap.result["proposal_id"]}, admin
    )
    # A proposal that waits: a bill the fixture's agent would record for
    # Things Court.
    waiting = run_command(
        "record_vendor_invoice",
        {
            "association_id": court,
            "vendor_id": vendor_id,
            "invoice_number": "TH-0002",
            "invoice_date": "2025-02-20",
            "amount_cents": 777,
            "expense_account_id": books.account_id("expense_plumbing"),
            "description": "Things plumbing, February",
        },
        world.agent,
    )
    assert waiting.outcome == "proposed"

    # --- The inbox's next step --------------------------------------------------------
    # Each of its three commands names the email of its payload's
    # `email_id`. The rows they need are made through `_call`, since `did`
    # takes a command's name once: two emails of one sender and one
    # invoice number, which the rule of a possible duplicate gives as a
    # pair, and a third with a bill under its key.
    def another_email(source_key: str, subject: str, number: str) -> str:
        taken = _call(
            "receive_invoice_email",
            {
                "source_key": source_key,
                "received_date": "2025-03-02",
                "from_address": "Thing Plumbing <billing@example.com>",
                "subject": subject,
                "body": f"Invoice number: {number}\nFor work done.",
            },
            admin,
        )
        assert taken.result is not None
        email: str = taken.result["email_id"]
        return email

    opened = another_email("things:2", "Invoice TH-21", "TH-21")
    other = another_email("things:3", "Invoice TH-21, sent again", "TH-21")
    # It names the email that was open, and not the other.
    did("mark_emails_different", {"email_id": opened, "other_email_id": other})
    expected["mark_emails_different"] = thing(
        "email",
        name="Invoice TH-21",
        target=thing_target("invoices", email_id=opened),
    )
    did("mark_email_set_aside", {"email_id": other, "reason": "duplicate"})
    expected["mark_email_set_aside"] = thing(
        "email",
        name="Invoice TH-21, sent again",
        target=thing_target("invoices", email_id=other),
    )
    by_hand = another_email("things:4", "Invoice TH-0003", "TH-0003")
    _call(
        "record_vendor_invoice",
        {
            "association_id": court,
            "vendor_id": vendor_id,
            "invoice_number": "TH-0003",
            "invoice_date": "2025-02-21",
            "amount_cents": 4_321,
            "expense_account_id": books.account_id("expense_plumbing"),
            "description": "Things plumbing, recorded by hand",
        },
        admin,
        bill_key(UUID(by_hand)),
    )
    did("mark_email_recorded", {"email_id": by_hand})
    expected["mark_email_recorded"] = thing(
        "email",
        name="Invoice TH-0003",
        target=thing_target("invoices", email_id=by_hand),
    )

    # --- The checks of what the invoice agent read ------------------------------------
    # A bill the agent proposed that was picked for a check: a person says
    # that the email holds none, rules for the agent, approves the bill and
    # reports a mistake in it. Each entry names the email.
    checked = another_email("things:5", "Invoice TH-0005", "TH-0005")
    proposed = world.propose(
        "record_vendor_invoice",
        {
            "association_id": court,
            "vendor_id": vendor_id,
            "invoice_number": "TH-0005",
            "invoice_date": "2025-02-21",
            "amount_cents": 5_432,
            "expense_account_id": books.account_id("expense_plumbing"),
            "description": "Things plumbing, read by the agent",
        },
    )
    _call(
        "log_invoice_coding",
        {
            "email_id": checked,
            "agent_id": str(company.agent_id),
            "outcome": "proposed",
            "disposition": "coded",
            "proposal_id": str(proposed),
            "drawn": True,
            **_NO_TOKENS,
        },
        system,
    )
    check = did(
        "check_invoice_coding", {"email_id": checked, "not_a_bill": True, "bill": None}
    )
    did(
        "settle_invoice_check",
        {"check_id": check["check_id"], "verdict": "agent_right"},
    )
    _call("approve_proposal", {"proposal_id": str(proposed)}, admin)
    did(
        "report_invoice_mistake",
        {"email_id": checked, "fields": ["account"], "note": None},
    )
    expected["check_invoice_coding"] = expected["settle_invoice_check"] = expected[
        "report_invoice_mistake"
    ] = thing(
        "email",
        name="Invoice TH-0005",
        target=thing_target("invoices", email_id=checked),
    )

    # --- The owners' emails -----------------------------------------------------------
    # An owner's email taken in: the subject and the received day the call
    # was sent, and the email the call made.
    owner_mail = did(
        "receive_owner_email",
        {
            "source_key": "things:owner:1",
            "received_date": "2025-03-03",
            "from_address": "Tess Thing <tess.thing@example.com>",
            "subject": "A question of things",
            "body": "Hello,\n\nMay I plant a tree by my door?\n\nTess Thing",
        },
    )["email_id"]
    expected["receive_owner_email"] = thing(
        "owner_email",
        name="A question of things",
        day="2025-03-03",
        target=thing_target("owner_email", email_id=owner_mail),
    )
    # A reply to it, of one part that cites nothing, for Things Court and
    # no home, finalized as a person does it: the letter is read first, and
    # its digest is handed back with the command. Its entry names the
    # email, as the entry that took it in does.
    reply = {
        "association_id": court,
        "unit_id": None,
        "parts": [{"point": None, "answer": "Thank you for writing.", "sources": []}],
    }
    letter = world.client("admin").post(f"/api/owner-emails/{owner_mail}/letter", reply)
    assert letter.status_code == 200, letter.content
    set_company(company.id)
    did(
        "finalize_owner_reply",
        {
            "email_id": owner_mail,
            **reply,
            "letter_sha256": letter.json()["letter_sha256"],
        },
    )
    expected["finalize_owner_reply"] = expected["receive_owner_email"]
    # A second email, set aside. It is taken in through `_call`, since
    # `did` takes a command's name once, and the entry of the setting aside
    # names it by its subject and its received day.
    taken_in = _call(
        "receive_owner_email",
        {
            "source_key": "things:owner:2",
            "received_date": "2025-03-04",
            "from_address": "nobody-on-record@example.com",
            "subject": "A second question of things",
            "body": "Hello,\n\nIs the pool open in May?\n\nA made-up owner",
        },
        admin,
    )
    assert taken_in.result is not None
    aside = taken_in.result["email_id"]
    did("set_owner_email_aside", {"email_id": aside, "reason": "no_reply_needed"})
    expected["set_owner_email_aside"] = thing(
        "owner_email",
        name="A second question of things",
        day="2025-03-04",
        target=thing_target("owner_email", email_id=aside),
    )
    # A third email, and the record of what the Owner reply agent made of
    # it (docs/specs/m4-2-2-owner-reply-agent.md): a draft that needs a
    # person, logged by the system. Its entry names the email by its
    # subject and its received day, and nothing of a point, an open point
    # or the reason.
    taken_in = _call(
        "receive_owner_email",
        {
            "source_key": "things:owner:3",
            "received_date": "2025-03-05",
            "from_address": "nobody-on-record@example.com",
            "subject": "A third question of things",
            "body": "Hello,\n\nWho mows the verge?\n\nA made-up owner",
        },
        admin,
    )
    assert taken_in.result is not None
    drafted = taken_in.result["email_id"]
    did(
        "log_owner_reply_draft",
        {
            "email_id": drafted,
            "agent_id": str(company.agent_id),
            "association_id": court,
            "unit_id": None,
            "sections_sent": 3,
            "outcome": "needs_person",
            "disposition": "nothing_usable",
            "proposal_id": None,
            "reason": "no answer of the reply could be used",
            "unusable": [
                {"part": 1, "rule": "no_source", "point": "A point of things"}
            ],
            "left_open": ["An open point of things"],
            "model": "stand-in",
            "prompt_version": "stand-in",
            "input_tokens": 0,
            "output_tokens": 0,
            "cache_read_tokens": 0,
            "cache_write_tokens": 0,
        },
        system,
    )
    expected["log_owner_reply_draft"] = thing(
        "owner_email",
        name="A third question of things",
        day="2025-03-05",
        target=thing_target("owner_email", email_id=drafted),
    )

    # --- The owners' questions --------------------------------------------------------
    # Three questions Tess Thing asked in the portal about T-7, with the login
    # turned on again for them: the home and the day it was asked, which is
    # the database's, and nothing of a text. One is replied to and one is
    # closed; each after the first is asked through `_call`, since `did` takes a
    # command's name once.
    _call("set_portal_access", {"person_id": person_id, "active": True}, admin)
    about = {
        "portal_user_id": str(PortalUser.objects.get(person_id=person_id).id),
        "unit_id": unit_id,
    }
    replied_to = did(
        "ask_owner_question", {**about, "text": "May I keep a second cat?"}, system
    )["question_id"]
    did(
        "reply_to_owner_question",
        {"question_id": replied_to, "reply": "Yes, two cats are allowed."},
    )
    expected["ask_owner_question"] = expected["reply_to_owner_question"] = thing(
        "owner_question",
        home="T-7",
        day=str(database_date()),
        target=thing_target("owner_question", question_id=replied_to),
    )
    second_asked = _call(
        "ask_owner_question", {**about, "text": "Is the gate mended?"}, system
    )
    assert second_asked.result is not None
    closed_question = second_asked.result["question_id"]
    # The assistant found nothing for that one, which its reading says.
    did(
        "log_assistant_reading",
        {
            "question_id": closed_question,
            "agent_id": str(company.agent_id),
            "outcome": "needs_person",
            "disposition": "nothing_picked",
            "codes": ["not_answered"],
            "left_out": [],
            "sections_sent": 1,
            "model": "stand-in",
            "prompt_version": "v1",
            "input_tokens": 0,
            "output_tokens": 0,
            "cache_read_tokens": 0,
            "cache_write_tokens": 0,
        },
        system,
    )
    did("close_owner_question", {"question_id": closed_question})
    expected["close_owner_question"] = expected["log_assistant_reading"] = thing(
        "owner_question",
        home="T-7",
        day=str(database_date()),
        target=thing_target("owner_question", question_id=closed_question),
    )
    # A third is answered with a sentence of the declaration, and its owner
    # then asks for a person.
    third_asked = _call(
        "ask_owner_question", {**about, "text": "What is our name?"}, system
    )
    assert third_asked.result is not None
    answered_question = third_asked.result["question_id"]
    did(
        "post_assistant_answer",
        {
            "question_id": answered_question,
            "unit_id": unit_id,
            "association_id": court,
            "picks": [
                {
                    "kind": "section",
                    "document_id": document_id,
                    "section_number": "1",
                    "quotation": "The community is known as Things Court.",
                }
            ],
        },
    )
    did(
        "ask_for_a_person",
        {
            "portal_user_id": about["portal_user_id"],
            "question_id": answered_question,
        },
        system,
    )
    expected["post_assistant_answer"] = expected["ask_for_a_person"] = thing(
        "owner_question",
        home="T-7",
        day=str(database_date()),
        target=thing_target("owner_question", question_id=answered_question),
    )

    # --- The invoices vendors send -----------------------------------------------------
    # One a vendor of its own sent from the portal, returned by a person:
    # the vendor, the number and the amount, and no text either typed.
    sending = _call(
        "create_vendor", {"name": "Sender of Things", "trade": "plumbing"}, admin
    )
    assert sending.result is not None
    returned = did(
        "submit_vendor_invoice",
        {
            "login_id": str(
                insert_vendor_login(company.id, UUID(sending.result["vendor_id"]))
            ),
            "other_association": "A typed place",
            "invoice_number": "THINGS-SENT",
            "invoice_date": "2025-03-10",
            "amount_cents": 4_200,
            "description": "Made-up work",
        },
        system,
    )["submission_id"]
    did(
        "return_vendor_submission",
        {"submission_id": returned, "reason": "Not ours."},
    )
    expected["submit_vendor_invoice"] = expected["return_vendor_submission"] = thing(
        "vendor_submission",
        name="Sender of Things",
        invoice_number="THINGS-SENT",
        amount_cents=4_200,
        target=thing_target("vendor_submission", submission_id=returned),
    )

    # --- The requests to change a home -------------------------------------------------
    # One the owner of T-7 sent, given a day to decide by and then closed:
    # the home and the day it was sent, and neither the day to decide by nor
    # a text of either.
    requested = did(
        "submit_architectural_request",
        {
            "portal_user_id": about["portal_user_id"],
            "unit_id": unit_id,
            "kind": "fence",
            "text": "A made-up cedar fence",
            "follows_id": None,
        },
        system,
    )["request_id"]
    did(
        "log_architectural_reading",
        {
            "request_id": requested,
            "agent_id": str(company.agent_id),
            "outcome": "needs_person",
            "disposition": "level_off",
            "sections_sent": 0,
            "model": "stand-in",
            "prompt_version": "stand-in",
            "input_tokens": 0,
            "output_tokens": 0,
            "cache_read_tokens": 0,
            "cache_write_tokens": 0,
        },
        system,
    )
    did(
        "record_architectural_decide_by_day",
        {"request_id": requested, "day": "2999-12-31"},
    )
    did(
        "decide_architectural_request",
        {
            "request_id": requested,
            "replaces_id": None,
            "outcome": "closed",
            "decided_by": None,
            "decided_on": None,
            "document_id": None,
            "section_number": None,
            "text": "This change needs no approval.",
        },
    )
    for name in (
        "submit_architectural_request",
        "log_architectural_reading",
        "record_architectural_decide_by_day",
        "decide_architectural_request",
    ):
        expected[name] = thing(
            "architectural_request",
            home="T-7",
            day=str(database_date()),
            target=thing_target(
                "architectural_request", architectural_request_id=requested
            ),
        )

    # --- The rule sheet of Things Court ------------------------------------------------
    # A request to read its documents, a reading that called nothing, and a
    # late fee a person typed: each names the association's sheet, the last with
    # the group its rule is of, and none a value or a sentence.
    with override_settings(ONBOARDING_STAND_IN=False):
        to_read = did("request_sheet_reading", {"association_id": court})["request_id"]
    did(
        "log_sheet_reading",
        {
            "request_id": to_read,
            "agent_id": str(company.agent_id),
            "outcome": "needs_person",
            "disposition": "level_off",
            "model": "stand-in",
            "prompt_version": "stand-in",
            "input_tokens": 0,
            "output_tokens": 0,
            "cache_read_tokens": 0,
            "cache_write_tokens": 0,
        },
        system,
    )
    did(
        "record_association_rules",
        {
            "association_id": court,
            "rules": [
                {
                    "rule": "late_fee",
                    "value": {"kind": "cents", "number": 5_000},
                    "source": None,
                    "sheet_request_id": None,
                    "stands_id": None,
                }
            ],
        },
    )
    its_sheet = thing_target("rule_sheet", association_id=court)
    expected["request_sheet_reading"] = thing("rule_sheet", target=its_sheet)
    expected["log_sheet_reading"] = thing("rule_sheet", target=its_sheet)
    expected["record_association_rules"] = thing(
        "rule_sheet", name="money", target=its_sheet
    )

    # --- The reserve plans --------------------------------------------------------------
    # One saved from the second association's closed January: its name, its
    # version and that month, and no figure and nothing else a person typed.
    saved = did(
        "save_reserve_plan",
        {
            **save_payload(company.association_ids[1]),
            "name": "The roof of things",
        },
    )["reserve_plan_id"]
    expected["save_reserve_plan"] = thing(
        "reserve_plan",
        name="The roof of things",
        period="2025-01",
        version=1,
        target=thing_target(
            "reserve-plan",
            association_id=company.association_ids[1],
            reserve_plan_id=saved,
        ),
    )

    # --- What the log says of each ---------------------------------------------------
    # Every command of the table has an entry here, and no other name.
    assert set(ids) == set(expected)
    assert set(ids) == set(things.RULES) | set(things.DECISIONS)
    client = world.client("read_only")
    entries = _entries(client)
    set_company(company.id)
    for name, entry_id in ids.items():
        assert entries[entry_id]["command_name"] == name
        assert entries[entry_id]["thing"] == expected[name], name
    # The twenty-five kinds, each held by an entry here.
    assert {named["kind"] for named in expected.values()} == {
        "bill",
        "bank_month",
        "bank_line",
        "named",
        "month",
        "year",
        "packet",
        "report",
        "close",
        "questionnaire",
        "email",
        "home",
        "entry",
        "transfer",
        "command",
        "inspection_rule",
        "inspection_round",
        "inspection_photograph",
        "violation",
        "owner_email",
        "owner_question",
        "vendor_submission",
        "architectural_request",
        "rule_sheet",
        "reserve_plan",
    }

    # The entry the approval wrote for the stored command has no key: it
    # holds the month and no version and no target, though the month has
    # two packets by now. The approval's own entry, above, holds the link.
    stored = AuditEntry.objects.get(
        command_name="make_board_packet", proposal_id=to_approve, outcome="executed"
    )
    assert stored.idempotency_key is None
    assert entries[str(stored.id)]["thing"] == thing("packet", period="2025-01")
    # A decision on a proposal whose command names nothing.
    assert entries[str(of_nothing.audit_id)]["thing"] == thing(
        "command", command_name="test_spend"
    )
    # And the call that was held names nothing: its command has no rule.
    assert entries[str(over_cap.audit_id)]["thing"] is None
    # Nor does what insurance is required, which was carried out.
    assert entries[str(required.audit_id)]["outcome"] == "executed"
    assert entries[str(required.audit_id)]["thing"] is None
    # Two due days of one bill read apart, by their days and by nothing
    # else, and neither has a target.
    first_due = entries[ids["record_vendor_bill_due_day"]]["thing"]
    second_due = entries[str(second_due_day.audit_id)]["thing"]
    assert second_due == {**first_due, "day": "2025-02-19"}
    assert first_due != second_due
    assert first_due["target"] is None and second_due["target"] is None
    # A questionnaire taken in with a return-by day and a contact names
    # what one taken in without them names: the lender, the home and the
    # questionnaire the call made, and no day.
    assert with_the_four.result is not None
    of_the_four = entries[str(with_the_four.audit_id)]["thing"]
    assert of_the_four == thing(
        "questionnaire",
        name="Thornfield Lending",
        home="D-9",
        target=thing_target(
            "questionnaire",
            questionnaire_id=with_the_four.result["questionnaire_id"],
        ),
    )
    assert with_the_four.result["questionnaire_id"] != questionnaire_id
    assert of_the_four == {
        **expected["receive_lender_questionnaire"],
        "target": of_the_four["target"],
    }
    for text in ("2025-02-24", "Marlow", "marlow.quince", "555-0147"):
        assert text not in json.dumps(of_the_four), text
    # An entry that proposed holds what its proposal's item holds on Work.
    of_bill = thing(
        "bill",
        name="Thing Plumbing and Heating",
        invoice_number="TH-0002",
        amount_cents=777,
    )
    assert entries[str(waiting.audit_id)]["thing"] == of_bill
    on_work = items_of(queue(client, association_id=court), "proposal")
    assert [entry["thing"] for entry in on_work] == [of_bill]
    # Two entries of one key: the call that was refused holds the month
    # and nothing of the packet the second call made.
    set_company(company.id)
    of_key = AuditEntry.objects.filter(idempotency_key="things-one-key")
    assert {str(entry.id) for entry in of_key} == {
        str(too_early.audit_id),
        str(in_time.audit_id),
    }
    assert entries[str(too_early.audit_id)]["thing"] == thing(
        "packet", period="2025-01"
    )
    assert entries[str(in_time.audit_id)]["thing"] == thing(
        "packet",
        period="2025-01",
        version=1,
        target=thing_target(
            "board-packet",
            association_id=year_id,
            packet_id=in_time.result["board_packet_id"],
        ),
    )


# --- U5-9 --------------------------------------------------------------------------


@pytest.mark.django_db
def test_like_rows_are_told_apart_by_their_thing(world: World) -> None:
    """protects=U5-9: a run of entries of one command by one actor for one
    association reads apart in the Audit log wherever the entries touched
    different things, and two entries of one thing read alike;
    fails_when=of the twelve entries that match and reconcile three months
    of two bank accounts two of one command hold one thing, an entry holds
    another account's name or another month than its statement's, as the
    first bank account of its association, its target names another
    account or month, two entries of two statements written at one moment
    hold one thing, or a statement's second matching, under another key,
    holds another thing than its first;
    no_claim=one association with two bank accounts and three statements
    each with no line, matched and reconciled by the system actor; the two
    entries of one moment are written by the test itself.
    """
    company = world.company
    admin = world.admin
    system = Actor.system(company.id)
    books, accounts = banked_books(world, "operating_cash", "reserve_cash")
    months = ["2025-01", "2025-02", "2025-03"]
    names = {
        "operating_cash": "Bank account behind operating_cash",
        "reserve_cash": "Bank account behind reserve_cash",
    }
    # Each account's statement of each month, taken in, matched and
    # reconciled: twelve entries of two commands.
    made: dict[str, list[tuple[str, str, str]]] = {
        "match_bank_statement": [],
        "reconcile_bank_account": [],
    }
    statements: dict[tuple[str, str], UUID] = {}
    for month in months:
        for role in names:
            statement_id = quiet_statement(admin, accounts[role], role, month)
            statements[(role, month)] = statement_id
            for command_name, written in made.items():
                outcome = _call(
                    command_name, {"statement_id": str(statement_id)}, system
                )
                written.append((str(outcome.audit_id), role, month))
        # The month is closed, so that the next can be reconciled.
        close(admin, books.association_id, month)
    client = world.client("accountant")
    entries = _entries(client, association_id=str(books.association_id))
    set_company(company.id)

    def of_statement(role: str, month: str) -> dict[str, Any]:
        return thing(
            "bank_month",
            name=names[role],
            period=month,
            target=_bank(books.association_id, accounts[role], month),
        )

    for command_name, written in made.items():
        assert len(written) == 6
        held = [entries[entry_id]["thing"] for entry_id, _, _ in written]
        assert held == [of_statement(role, month) for _, role, month in written]
        # No two of one command alike: six texts and six addresses.
        assert len({json.dumps(named, sort_keys=True) for named in held}) == 6
        assert len({json.dumps(named["target"], sort_keys=True) for named in held}) == 6
        assert {entries[entry_id]["command_name"] for entry_id, _, _ in written} == {
            command_name
        }
        assert {entries[entry_id]["actor_label"] for entry_id, _, _ in written} == {
            "system"
        }

    # Two entries written at one moment, of two statements: their things
    # differ, as their statements do.
    moment = datetime.datetime(2025, 4, 1, 12, 0, 0, tzinfo=datetime.UTC)
    at_once = [
        _insert(
            company.id,
            "match_bank_statement",
            {"statement_id": str(statements[(role, "2025-02")])},
            occurred_at=moment,
            association_id=books.association_id,
        )
        for role in names
    ]
    # A statement matched a second time, under another key: a second
    # entry, which matched nothing, of the same thing.
    first_key, second_key = uuid4().hex, uuid4().hex
    reserve_march = {"statement_id": str(statements[("reserve_cash", "2025-03")])}
    once = _call("match_bank_statement", reserve_march, system, first_key)
    again = _call("match_bank_statement", reserve_march, system, second_key)
    assert once.audit_id != again.audit_id

    entries = _entries(client, command_name="match_bank_statement")
    both = [entries[entry_id] for entry_id in at_once]
    assert both[0]["occurred_at"] == both[1]["occurred_at"]
    assert [entry["thing"] for entry in both] == [
        of_statement("operating_cash", "2025-02"),
        of_statement("reserve_cash", "2025-02"),
    ]
    assert both[0]["thing"] != both[1]["thing"]
    twice = [entries[str(once.audit_id)], entries[str(again.audit_id)]]
    assert twice[0]["id"] != twice[1]["id"]
    assert (
        twice[0]["thing"]
        == twice[1]["thing"]
        == of_statement("reserve_cash", "2025-03")
    )


# --- U5-12, the queue's and the log's halves ------------------------------------


@pytest.mark.django_db
def test_the_queue_and_the_log_with_their_things_read(
    inbox: Inbox, api_client: ApiClient
) -> None:
    """protects=U5-12 and work rule 1: the queue with a proposal's thing
    and the Audit log with an entry's thing read; neither writes a row or
    an audit entry or takes a lock, and every staff role may read both;
    fails_when=either answers anything but 401 with no session or anything
    but 200 to one of the four roles, either accepts a POST, a request
    runs a statement that changes a row other than the session's or takes
    a lock, or a fenced table holds another row afterwards;
    no_claim=one company whose proposals and entries name things of many
    tables; an owner's session is refused by the test that walks every
    operation of the schema.
    """
    world = inbox.world
    company = world.company
    desk = build_close_desk(world, name="Read Desk")
    set_company(company.id)
    _coded(inbox, "RD-1")
    assert desk.prepare().steps == 7
    for path in (QUEUE, AUDIT):
        response = api_client.get(path)
        assert response.status_code == 401, path
        assert response.json() == {"detail": "Unauthorized"}
    for role in ROLES:
        client = world.client(role)
        shown = items_of(queue(client, scope="all"), "proposal")
        # The fixture's, the coding's and the seven steps, each with its thing.
        assert len(shown) == 9 and all(entry["thing"] for entry in shown), role
        listed = client.get(AUDIT, {"limit": 200})
        assert listed.status_code == 200, role
        assert any(entry["thing"] for entry in listed.json()["items"]), role
        assert client.post(QUEUE, {}).status_code == 405, role
        assert client.post(AUDIT, {}).status_code == 405, role

    client = world.client("admin")
    set_company(company.id)
    counts = table_counts()
    rows = table_rows()
    entries = AuditEntry.objects.count()

    statements: list[str] = []
    for path, query in (
        (QUEUE, {}),
        (QUEUE, {"scope": "all"}),
        (QUEUE, {"association_id": str(desk.association_id)}),
        (AUDIT, {}),
        (AUDIT, {"limit": 200}),
        (AUDIT, {"command_name": "match_bank_statement"}),
        (AUDIT, {"outcome": "proposed"}),
    ):
        statements += _statements(client, path, **query)

    changing = ("INSERT", "UPDATE", "DELETE", "TRUNCATE")
    written = [sql for sql in statements if sql.lstrip().upper().startswith(changing)]
    # The session is the only thing a read may touch.
    assert all("django_session" in sql for sql in written), written
    assert not any("FOR UPDATE" in sql or "FOR NO KEY" in sql for sql in statements)
    set_company(company.id)
    assert table_counts() == counts
    assert table_rows() == rows
    assert AuditEntry.objects.count() == entries


@pytest.mark.django_db
def test_the_log_asks_as_often_for_a_page_of_fifty_as_for_a_page_of_two(
    world: World,
) -> None:
    """protects=U5-12 and work rule 6: the Audit log with its things asks
    the database the same number of times for a page of fifty entries as
    for a page of two of the same commands;
    fails_when=the list runs a statement more for fifty entries than for
    two, as one statement for each entry to read its vendor or its stored
    result, or reads the stored results with more than one statement;
    no_claim=fifty entries of two commands, a vendor added and that vendor
    changed, twenty-five times: one reads a row its result names and the
    other a row its payload names. The two counts are made inside this
    test and compared with each other.
    """
    admin = world.admin
    client = world.client("read_only")
    set_company(world.company.id)
    for number in range(25):
        added = _call(
            "create_vendor",
            {"name": f"Counted Vendor {number}", "trade": "plumbing"},
            admin,
        )
        assert added.result is not None
        _call(
            "update_vendor",
            {"vendor_id": added.result["vendor_id"], "phone": f"555-02{number:02d}"},
            admin,
        )

    of_two = _statements(client, AUDIT, limit=2)
    of_fifty = _statements(client, AUDIT, limit=50)

    assert len(of_fifty) == len(of_two)
    listed = client.get(AUDIT, {"limit": 50}).json()["items"]
    assert len(listed) == 50
    # Twenty-five vendors, each named twice: by the entry that made it,
    # with the page it is shown on, and by the entry that changed it.
    assert {entry["command_name"] for entry in listed} == {
        "create_vendor",
        "update_vendor",
    }
    assert len({entry["thing"]["target"]["vendor_id"] for entry in listed}) == 25
    assert all(entry["thing"]["name"].startswith("Counted Vendor") for entry in listed)
    # The stored results and the vendors are each read once.
    for table in ('"command_result"', '"vendor"'):
        assert len([sql for sql in of_fifty if table in sql]) == 1, table


# --- I2-40 of docs/specs/i2-a-next-step-in-the-inbox.md ---------------------------


@pytest.mark.django_db
def test_an_entry_of_the_inboxs_three_commands_names_its_email(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=I2-40 and work rule 10: an entry of each of the three
    commands of the inbox's next step names the email of its payload's
    `email_id`, read inside the fence, and leads to that email;
    fails_when=such an entry does not hold the kind `email`, the email's
    subject and the target `invoices` with that email's id; an entry of
    `mark_emails_different` names the other email, and not the one that
    was open; an email with no subject has a name, or loses its target; a
    payload whose `email_id` is no id, or names an email of another
    company, names anything, or that id stands anywhere in the answer but
    in the payload as stored; a rule is missing for one of the three, or
    `NO_THING` holds one; or a page of the log that holds entries of the
    three reads the emails with more than one statement;
    no_claim=two companies; one entry is written by the test itself, as a
    command that was carried out with no key leaves one, since no command
    accepts such a payload.
    """
    a, b = two_companies.a, two_companies.b
    admin = world.admin
    client = world.client("read_only")
    set_company(a.id)
    assert set(things.NO_THING) == NAMES_NOTHING
    for name in (
        "mark_email_recorded",
        "mark_email_set_aside",
        "mark_emails_different",
    ):
        assert things.RULES[name] is things.RULES["log_invoice_coding"], name

    def taken(key: str, subject: str, number: str) -> str:
        outcome = _call(
            "receive_invoice_email",
            {
                "source_key": key,
                "received_date": "2025-03-03",
                "from_address": "Named Plumbing <billing@example.com>",
                "subject": subject,
                "body": f"Invoice number: {number}\nFor work done.",
            },
            admin,
        )
        assert outcome.result is not None
        email: str = outcome.result["email_id"]
        return email

    named = taken("named:1", "Invoice NM-1", "NM-1")
    # An email with no subject.
    bare = taken("named:2", "", "NM-1")
    by_hand = taken("named:3", "", "NM-3")
    books = books_of(a.association_ids[0])
    _call(
        "record_vendor_invoice",
        {
            "association_id": str(books.association_id),
            "vendor_id": str(a.vendor_id),
            "invoice_number": "NM-3",
            "invoice_date": "2025-03-10",
            "amount_cents": 2_100,
            "expense_account_id": books.account_id("expense_plumbing"),
            "description": "Named plumbing",
        },
        admin,
        bill_key(UUID(by_hand)),
    )
    # The one that was open has no subject, and the other has one.
    different = _call(
        "mark_emails_different", {"email_id": bare, "other_email_id": named}, admin
    )
    aside = _call(
        "mark_email_set_aside",
        {"email_id": named, "reason": "other", "note": "A reminder"},
        admin,
    )
    recorded = _call("mark_email_recorded", {"email_id": by_hand}, admin)

    # Another company's email, and a text that is no id: refused, and
    # nothing named.
    crossed = [
        run_command(
            "mark_email_set_aside",
            {"email_id": str(b.email_id), "reason": "duplicate", "note": None},
            admin,
        ),
        run_command("mark_email_recorded", {"email_id": str(b.email_id)}, admin),
        run_command(
            "mark_emails_different",
            {"email_id": str(b.email_id), "other_email_id": named},
            admin,
        ),
    ]
    for outcome in crossed:
        assert (outcome.outcome, outcome.error_code) == (
            "rejected_invalid",
            "not_found",
        )
    no_id = run_command("mark_email_recorded", {"email_id": "not an id"}, admin)
    assert (no_id.outcome, no_id.error_code) == ("rejected_invalid", "validation_error")
    # An entry the test writes itself: a number where the id belongs, and
    # the other email's id beside it, which is not what the entry names.
    a_number = _insert(
        a.id, "mark_emails_different", {"email_id": 7, "other_email_id": named}
    )
    # And one of company B's email, written as carried out.
    theirs = _insert(a.id, "mark_email_set_aside", {"email_id": str(b.email_id)})

    statements = _statements(client, AUDIT, limit=200)
    entries = _entries(client)

    assert entries[str(different.audit_id)]["thing"] == thing(
        "email", target=thing_target("invoices", email_id=bare)
    )
    assert entries[str(aside.audit_id)]["thing"] == thing(
        "email", name="Invoice NM-1", target=thing_target("invoices", email_id=named)
    )
    assert entries[str(recorded.audit_id)]["thing"] == thing(
        "email", target=thing_target("invoices", email_id=by_hand)
    )
    for outcome in (*crossed, no_id):
        entry = entries[str(outcome.audit_id)]
        assert entry["thing"] is None, entry["command_name"]
        assert str(b.email_id) not in _outside_the_payload(entry)
    assert entries[a_number]["thing"] is None
    assert named not in _outside_the_payload(entries[a_number])
    assert entries[theirs]["thing"] is None
    assert str(b.email_id) not in _outside_the_payload(entries[theirs])
    # The emails of the page are read with one statement.
    assert len([sql for sql in statements if 'FROM "inbound_email"' in sql]) == 1
