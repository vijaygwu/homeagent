"""Each agent's record (docs/specs/n1-names-and-records.md, part 10):
GET /api/agent-records, held to rows these tests store with each agent's
own fixtures and count again by themselves, row by row.

The shared fixture leaves rows in each company as well: its counts are read
from the tables and no number of them is written here. Every test is rolled
back; none starts a thread.
"""

import copy
from collections.abc import Callable
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from accounts.bootstrap import create_company
from accounts.names import RUNNER_AGENT_NAMES
from actions.execute import execute
from actions.models import Proposal
from actions.tests.world import ROLES, World, build_world, table_counts, table_rows
from agents import architectural_request as architectural_runner
from agents import close as close_runner
from agents import homeowner_assistant as assistant_runner
from agents import inspection as inspection_runner
from agents import invoice as invoice_runner
from agents import onboarding as onboarding_runner
from agents import owner_reply as owner_reply_runner
from agents import questionnaire as questionnaire_runner
from agents import report as report_runner
from agents.api import RECORD_KINDS, RUN_KINDS, agent_records, answers_changed
from agents.handling import bill_key
from agents.invoice import code_emails
from agents.model import StandInInvoiceModel
from agents.models import (
    BoardReportDraft,
    ClosePreparation,
    EmailHandling,
    InvoiceCoding,
    QuestionnaireAnswerSheet,
    QuestionnaireDraft,
)
from agents.questionnaire import draft_questionnaires
from agents.report import draft_reports
from agents.report_model import StandInReportModel
from agents.tests import close_support, lender_support, report_support
from agents.tests.close_support import approve_steps, preparations, proposals_of
from agents.tests.lender_support import (
    Desk,
    ScriptedQuestionnaireModel,
    answer,
    drafted,
    figure_source,
    not_found,
    nothing,
)
from agents.tests.report_support import ScriptedReportModel, build_office
from agents.tests.support import Inbox, build_inbox
from architectural.models import ArchitecturalReading
from assistant.models import AssistantReading, PersonAsked
from audit.models import AuditEntry
from conftest import PASSWORD, ApiClient, TwoCompanies, executed
from correspondence.models import OwnerEmailHandling, OwnerReply, OwnerReplyDraft
from inspections.models import (
    PhotographReading,
    PhotographReadingProposal,
    ViolationClosingProposal,
)
from ledger.tests.books import new_books
from ledger.tests.closing import close
from onboarding.models import SheetReading
from tenancy.context import set_company
from tenancy.models import Association

RECORDS = "/api/agent-records"

# The nine kinds in the order of the cards, written out here and not
# imported, and the name each runner gives its agent. The fifth is the
# Inspection agent's (docs/specs/m4-7-2-photograph-reading.md): the rows of
# these tests hold no reading, and its counts with rows are held by
# `test_inspection_card.py`. The sixth is the Owner reply agent's
# (docs/specs/m4-2-2-owner-reply-agent.md): the rows of these tests hold
# no drafted reply, and its counts with rows are held by
# `test_owner_reply_card.py`. The seventh is the Homeowner assistant's
# (docs/specs/m4-3-homeowner-assistant.md): the rows of these tests hold no
# question it read, and its counts with rows are held by
# `test_assistant_card.py`. The eighth is the Architectural request agent's
# (docs/specs/m4-8-architectural-request-agent.md): the rows of these tests
# hold no request it read, and its counts with rows are held by
# `test_architectural_card.py`. The ninth is the Onboarding agent's
# (docs/specs/m5-1-association-onboarding.md): the rows of these tests hold
# no association's documents it read, and its counts with rows are held by
# `test_sheet_card.py`.
KINDS = (
    "invoice_coding",
    "questionnaire_draft",
    "board_report_draft",
    "close_preparation",
    "photograph_reading",
    "owner_reply_draft",
    "assistant_reading",
    "architectural_reading",
    "sheet_reading",
)
NAMES = (
    "Invoice agent",
    "Lender questionnaire agent",
    "Board report agent",
    "Close agent",
    "Inspection agent",
    "Owner reply agent",
    "Homeowner assistant",
    "Architectural request agent",
    "Onboarding agent",
)
# The five counts of the Inspection agent's card, which are null for the
# eight other agents, but for `read`, which the Architectural request
# agent's and the Onboarding agent's cards have as well.
INSPECTION_COUNTS = (
    "read",
    "nothing_found",
    "closings_waiting",
    "closings_as_proposed",
    "closings_rejected",
)
# The two counts of the Homeowner assistant's card alone, which are null for
# the eight other agents.
ASSISTANT_COUNTS = ("posted_alone", "person_asked")
# The fourteen counts of an item, in the order of the card's rows.
COUNTS = (
    "waiting",
    "as_proposed",
    "changed",
    "rejected",
    "needs_person",
    "then_by_hand",
    "then_set_aside",
    *INSPECTION_COUNTS,
    *ASSISTANT_COUNTS,
)
ITEM_KEYS = {"kind", "name", *COUNTS}

# The tables a record is counted from, and those its statements join.
AGENT_TABLES = (
    "invoice_coding",
    "inbound_email",
    "email_handling",
    "questionnaire_draft",
    "questionnaire_answer_sheet",
    "lender_questionnaire",
    "board_report_draft",
    "close_preparation",
    "photograph_reading",
    "photograph_reading_proposal",
    "violation_closing_proposal",
    "owner_reply_draft",
    "assistant_reading",
    "person_asked",
    "architectural_reading",
    "sheet_reading",
    "proposal",
)

QUESTIONS = ["Zebra count?", "Quokka limit?"]
SENTENCE = "Okapi sentence."
VALUE = "V-NUMBAT"

Counted = dict[str, dict[str, int | None]]

# The five counts of the Inspection agent's card and the two of the Homeowner
# assistant's, as the item of each of the five agents that have neither
# holds them: null.
NOT_READ_BY_IT: dict[str, int | None] = dict.fromkeys(
    (*INSPECTION_COUNTS, *ASSISTANT_COUNTS)
)

# What one call of `rows_in_every_state` adds to each record, written out
# beside the rows it makes.
MADE: Counted = {
    # One coding waits; one was approved, and one more was approved before
    # a person finished its email; one was rejected; one was rejected and
    # its bill then recorded by hand, which is a change; four stopped, and of
    # those a person recorded one by hand and set two aside, so that the
    # two counts differ and one read in the other's place is seen. The
    # email with no coding that a person set aside is in no count.
    "invoice_coding": {
        "waiting": 1,
        "as_proposed": 2,
        "changed": 1,
        "rejected": 1,
        "needs_person": 4,
        "then_by_hand": 1,
        "then_set_aside": 2,
        **NOT_READ_BY_IT,
    },
    # Two proposals wait, one of them beside a sheet; one was approved, and
    # one rejected draft was finalized with its own answers; one rejected
    # draft was finalized with another value; one was rejected with no
    # sheet; one draft stopped.
    "questionnaire_draft": {
        "waiting": 2,
        "as_proposed": 2,
        "changed": 1,
        "rejected": 1,
        "needs_person": 1,
        "then_by_hand": None,
        "then_set_aside": None,
        **NOT_READ_BY_IT,
    },
    # One draft waits; one was approved; two were rejected, one of them
    # after a packet was made with a changed note; one month stopped.
    "board_report_draft": {
        "waiting": 1,
        "as_proposed": 1,
        "changed": None,
        "rejected": 2,
        "needs_person": 1,
        "then_by_hand": None,
        "then_set_aside": None,
        **NOT_READ_BY_IT,
    },
    # Seven steps wait, and four more of the month that stopped part of
    # the way; seven steps and two were approved; one was rejected; one
    # month stopped before any step.
    "close_preparation": {
        "waiting": 7 + 4,
        "as_proposed": 7 + 2,
        "changed": None,
        "rejected": 1,
        "needs_person": 1,
        "then_by_hand": None,
        "then_set_aside": None,
        **NOT_READ_BY_IT,
    },
    # No photograph is read by these rows: nothing is added to the
    # Inspection agent's record, whose counts are whole numbers but for the
    # five it cannot tell apart or has no place for.
    "photograph_reading": {
        "waiting": 0,
        "as_proposed": 0,
        "changed": None,
        "rejected": 0,
        "needs_person": 0,
        "then_by_hand": None,
        "then_set_aside": None,
        "read": 0,
        "nothing_found": 0,
        "closings_waiting": 0,
        "closings_as_proposed": 0,
        "closings_rejected": 0,
        "posted_alone": None,
        "person_asked": None,
    },
    # No owner's email is drafted by these rows: nothing is added to the
    # Owner reply agent's record, whose seven counts are whole numbers.
    "owner_reply_draft": {
        "waiting": 0,
        "as_proposed": 0,
        "changed": 0,
        "rejected": 0,
        "needs_person": 0,
        "then_by_hand": 0,
        "then_set_aside": 0,
        **NOT_READ_BY_IT,
    },
    # No question of an owner is read by these rows: nothing is added to the
    # Homeowner assistant's record, whose counts are whole numbers but for
    # the three it has no place for and the Inspection agent's five.
    "assistant_reading": {
        "waiting": 0,
        "as_proposed": 0,
        "changed": None,
        "rejected": 0,
        "needs_person": 0,
        "then_by_hand": None,
        "then_set_aside": None,
        **dict.fromkeys(INSPECTION_COUNTS),
        "posted_alone": 0,
        "person_asked": 0,
    },
    # No request to change a home is read by these rows: nothing is added to
    # the Architectural request agent's record, whose counts are whole
    # numbers but for those it has no place for.
    "architectural_reading": {
        "waiting": 0,
        "as_proposed": 0,
        "changed": None,
        "rejected": 0,
        "needs_person": 0,
        "then_by_hand": None,
        "then_set_aside": None,
        **NOT_READ_BY_IT,
        "read": 0,
    },
    # Nor are an association's documents: the Onboarding agent's record has
    # the same counts.
    "sheet_reading": {
        "waiting": 0,
        "as_proposed": 0,
        "changed": None,
        "rejected": 0,
        "needs_person": 0,
        "then_by_hand": None,
        "then_set_aside": None,
        **NOT_READ_BY_IT,
        "read": 0,
    },
}


@pytest.fixture
def desk(world: World) -> Desk:
    """The lender's desk of company A, with its January closed."""
    return lender_support.build_desk(world)


def records(client: ApiClient) -> list[dict[str, Any]]:
    """The reading, which must answer 200 with one item for each kind, in
    the order of the cards, each with its sixteen names."""
    response = client.get(RECORDS)
    assert response.status_code == 200, response.content
    body: dict[str, Any] = response.json()
    assert set(body) == {"items"}
    items: list[dict[str, Any]] = body["items"]
    assert [item["kind"] for item in items] == list(KINDS)
    for item in items:
        assert set(item) == ITEM_KEYS, item
    return items


def by_kind(items: list[dict[str, Any]]) -> Counted:
    """The counts of each item, by its kind."""
    return {item["kind"]: {count: item[count] for count in COUNTS} for item in items}


# --- The rows, counted again by the test ---------------------------------------


def _nothing(**null: None) -> dict[str, int | None]:
    """The counts of one of the five agents that read no photograph and no
    owner's question, with no row: noughts, the nulls named, and the five
    counts of the Inspection agent's card and the two of the Homeowner
    assistant's, which are null for it."""
    counts: dict[str, int | None] = dict.fromkeys(COUNTS, 0)
    counts.update(NOT_READ_BY_IT)
    counts.update(null)
    return counts


def _nothing_read() -> dict[str, int | None]:
    """The counts of the Inspection agent with no row: noughts, and null
    for the three counts its record cannot tell apart or has no place
    for, and for the two of the Homeowner assistant's card."""
    counts: dict[str, int | None] = dict.fromkeys(COUNTS, 0)
    counts.update(changed=None, then_by_hand=None, then_set_aside=None)
    counts.update(dict.fromkeys(ASSISTANT_COUNTS))
    return counts


def _nothing_asked() -> dict[str, int | None]:
    """The counts of the Homeowner assistant with no row: noughts, and null
    for the three counts its record has no place for and for the five of
    the Inspection agent's card."""
    counts: dict[str, int | None] = dict.fromkeys(COUNTS, 0)
    counts.update(changed=None, then_by_hand=None, then_set_aside=None)
    counts.update(dict.fromkeys(INSPECTION_COUNTS))
    return counts


def _nothing_changed() -> dict[str, int | None]:
    """The counts of the Architectural request agent with no row, and of
    the Onboarding agent: noughts,
    and null for the three counts its record has no place for, for four of
    the Inspection agent's five and for the Homeowner assistant's two."""
    counts = _nothing(changed=None, then_by_hand=None, then_set_aside=None)
    counts["read"] = 0
    return counts


def _add(counts: dict[str, int | None], name: str, by: int = 1) -> None:
    held = counts[name]
    assert held is not None, name
    counts[name] = held + by


def _told(answers: list[dict[str, Any]]) -> list[tuple[Any, Any, Any, Any]]:
    """What a list of answers says, question by question: the label, the
    sentence and the value, and no source."""
    return [
        (one["question"], one["label"], one["answer"], one["value"])
        for one in sorted(answers, key=lambda one: int(one["question"]))
    ]


def proposals_named() -> dict[str, list[UUID]]:
    """The proposals the rows of each agent's table name, in the company
    that is set, read row by row."""
    return {
        "invoice_coding": [
            coding.proposal_id
            for coding in InvoiceCoding.objects.all()
            if coding.proposal_id is not None
        ],
        "questionnaire_draft": [
            draft.proposal_id
            for draft in QuestionnaireDraft.objects.all()
            if draft.proposal_id is not None
        ],
        "board_report_draft": [
            draft.proposal_id
            for draft in BoardReportDraft.objects.all()
            if draft.proposal_id is not None
        ],
        "close_preparation": [
            UUID(step["proposal_id"])
            for preparation in ClosePreparation.objects.all()
            for step in preparation.steps
        ],
        # The findings the readings proposed. The closings the runner
        # proposed are counted beside them, under names of their own.
        "photograph_reading": [
            named.proposal_id for named in PhotographReadingProposal.objects.all()
        ],
        "owner_reply_draft": [
            draft.proposal_id
            for draft in OwnerReplyDraft.objects.all()
            if draft.proposal_id is not None
        ],
        "assistant_reading": [
            question_read.proposal_id
            for question_read in AssistantReading.objects.all()
            if question_read.proposal_id is not None
        ],
        "architectural_reading": [
            request_read.proposal_id
            for request_read in ArchitecturalReading.objects.all()
            if request_read.proposal_id is not None
        ],
        "sheet_reading": [
            UUID(proposal_id)
            for sheet_read in SheetReading.objects.all()
            for proposal_id in sheet_read.proposals.values()
        ],
    }


def counted_from_the_tables() -> Counted:
    """What became of each agent's proposals in the company that is set,
    counted by this test from the stored rows, one row at a time, with
    none of the reading's statements."""
    statuses: dict[UUID, str] = dict(Proposal.objects.values_list("id", "status"))
    handled: dict[UUID, str] = dict(
        EmailHandling.objects.values_list("email_id", "kind")
    )
    sheets: dict[UUID, list[dict[str, Any]]] = dict(
        QuestionnaireAnswerSheet.objects.values_list("questionnaire_id", "answers")
    )
    place = {"pending": "waiting", "approved": "as_proposed", "rejected": "rejected"}

    invoice = _nothing()
    for coding in InvoiceCoding.objects.all():
        if coding.proposal_id is not None:
            status = statuses[coding.proposal_id]
            by_hand = handled.get(coding.email_id) == "recorded_by_hand"
            if status == "rejected" and by_hand:
                _add(invoice, "changed")
            else:
                _add(invoice, place[status])
        if coding.outcome == "needs_person":
            _add(invoice, "needs_person")
            did = handled.get(coding.email_id)
            if did == "recorded_by_hand":
                _add(invoice, "then_by_hand")
            elif did == "set_aside":
                _add(invoice, "then_set_aside")

    lender = _nothing(then_by_hand=None, then_set_aside=None)
    for draft in QuestionnaireDraft.objects.all():
        if draft.outcome == "needs_person":
            _add(lender, "needs_person")
        if draft.proposal_id is None:
            continue
        status = statuses[draft.proposal_id]
        finalized = sheets.get(draft.questionnaire_id)
        if status != "rejected":
            _add(lender, place[status])
        elif finalized is None:
            _add(lender, "rejected")
        else:
            proposed = Proposal.objects.get(pk=draft.proposal_id).payload["answers"]
            same = _told(proposed) == _told(finalized)
            _add(lender, "as_proposed" if same else "changed")

    report = _nothing(changed=None, then_by_hand=None, then_set_aside=None)
    for month in BoardReportDraft.objects.all():
        if month.outcome == "needs_person":
            _add(report, "needs_person")
        if month.proposal_id is not None:
            _add(report, place[statuses[month.proposal_id]])

    closes = _nothing(changed=None, then_by_hand=None, then_set_aside=None)
    for preparation in ClosePreparation.objects.all():
        if preparation.outcome == "needs_person":
            _add(closes, "needs_person")
        for step in preparation.steps:
            _add(closes, place[statuses[UUID(step["proposal_id"])]])

    readings = _nothing_read()
    for reading in PhotographReading.objects.all():
        _add(readings, "read")
        if reading.outcome in ("nothing_found", "needs_person"):
            _add(readings, reading.outcome)
    for finding in PhotographReadingProposal.objects.all():
        _add(readings, place[statuses[finding.proposal_id]])
    for closing in ViolationClosingProposal.objects.all():
        _add(readings, f"closings_{place[statuses[closing.proposal_id]]}")

    # The Owner reply agent's: a rejected proposal whose email holds a
    # reply was carried out after a change, and of the drafts that needed
    # a person, what a person then did with the email.
    finished: dict[UUID, str] = dict(
        OwnerEmailHandling.objects.values_list("email_id", "kind")
    )
    replied_to = set(OwnerReply.objects.values_list("email_id", flat=True))
    replies = _nothing()
    for drafted_reply in OwnerReplyDraft.objects.all():
        if drafted_reply.outcome == "needs_person":
            _add(replies, "needs_person")
            did = finished.get(drafted_reply.email_id)
            if did == "replied":
                _add(replies, "then_by_hand")
            elif did == "set_aside":
                _add(replies, "then_set_aside")
        if drafted_reply.proposal_id is None:
            continue
        status = statuses[drafted_reply.proposal_id]
        if status == "rejected" and drafted_reply.email_id in replied_to:
            _add(replies, "changed")
        else:
            _add(replies, place[status])

    # The Homeowner assistant's: what became of the answers it proposed,
    # those it posted alone, the questions that needed a person, and those
    # whose owner then asked for one.
    pressed = set(PersonAsked.objects.values_list("question_id", flat=True))
    questions = _nothing_asked()
    for question_read in AssistantReading.objects.all():
        if question_read.outcome == "needs_person":
            _add(questions, "needs_person")
        elif question_read.outcome == "answered":
            _add(questions, "posted_alone")
        if question_read.question_id in pressed:
            _add(questions, "person_asked")
        if question_read.proposal_id is not None:
            _add(questions, place[statuses[question_read.proposal_id]])

    # The Architectural request agent's: the requests it read, those that
    # needed a person, and what became of the days it proposed.
    changes = _nothing_changed()
    for request_read in ArchitecturalReading.objects.all():
        _add(changes, request_read.outcome)
        if request_read.proposal_id is not None:
            _add(changes, place[statuses[request_read.proposal_id]])

    # The Onboarding agent's: the requests it read, those that needed a
    # person, and what became of the groups of rules it proposed.
    rule_sheets = _nothing_changed()
    for sheet_read in SheetReading.objects.all():
        _add(rule_sheets, sheet_read.outcome)
        for proposal_id in sheet_read.proposals.values():
            _add(rule_sheets, place[statuses[UUID(proposal_id)]])

    return {
        "invoice_coding": invoice,
        "questionnaire_draft": lender,
        "board_report_draft": report,
        "close_preparation": closes,
        "photograph_reading": readings,
        "owner_reply_draft": replies,
        "assistant_reading": questions,
        "architectural_reading": changes,
        "sheet_reading": rule_sheets,
    }


def with_the_rows_made(before: Counted, times: int = 1) -> Counted:
    """What the tables must hold once `rows_in_every_state` has run that
    many times on top of what they held."""
    after: Counted = {}
    for kind in KINDS:
        after[kind] = {}
        for count in COUNTS:
            held, made = before[kind][count], MADE[kind][count]
            assert (held is None) == (made is None), (kind, count)
            after[kind][count] = (
                None if held is None or made is None else held + times * made
            )
    return after


# --- The rows a test stores, written out ---------------------------------------


def _reject(world: World, proposal_id: UUID | None, role: str, **more: str) -> None:
    assert proposal_id is not None
    executed(
        "reject_proposal",
        {"proposal_id": str(proposal_id), **more},
        world.actors[role],
    )


def _approve(world: World, proposal_id: UUID | None, role: str) -> None:
    assert proposal_id is not None
    executed("approve_proposal", {"proposal_id": str(proposal_id)}, world.actors[role])


def _record_by_hand(inbox: Inbox, email_id: UUID, number: str) -> None:
    """Record an email's bill by hand as the manager, as the page does: the
    ledger's own command under the email's key, and then the command that
    names the bill."""
    manager = inbox.world.actors["manager"]
    recorded = execute(
        "record_vendor_invoice",
        {
            "association_id": str(inbox.association_id),
            "vendor_id": str(inbox.vendor_id),
            "invoice_number": number,
            "invoice_date": "2025-03-10",
            "amount_cents": 43_000,
            "expense_account_id": str(inbox.account_id("expense_landscaping")),
            "description": "Mowing, recorded by hand",
        },
        bill_key(email_id),
        manager,
    )
    assert recorded.outcome == "executed", recorded
    executed("mark_email_recorded", {"email_id": str(email_id)}, manager)


def _set_aside(inbox: Inbox, email_id: UUID) -> None:
    executed(
        "mark_email_set_aside",
        {"email_id": str(email_id), "reason": "not_invoice", "note": None},
        inbox.world.actors["manager"],
    )


def _invoice_rows(inbox: Inbox, tag: str) -> None:
    """Ten emails. Nine are coded by the stand-in: one coding waits, one
    is approved, one is rejected, one is rejected and its bill then
    recorded by hand, one is approved and its email then
    finished by a person who recorded a bill under its key, as **Finish
    this email** leaves one, and four need a person, of which a person
    records the bill of one by hand and sets two aside. The tenth has no
    coding, and a person sets it aside."""
    world = inbox.world
    emails = {
        "waits": inbox.take_in(number=f"{tag}-P"),
        "approved": inbox.take_in(number=f"{tag}-A"),
        "rejected": inbox.take_in(number=f"{tag}-R"),
        "changed": inbox.take_in(number=f"{tag}-C"),
        "finished": inbox.take_in(number=f"{tag}-F"),
    }
    stopped = [
        inbox.take_in(number=f"{tag}-H{number}", bill_to="Property Manager")
        for number in (1, 2, 3, 4)
    ]
    done = code_emails(
        inbox.company_id, [*emails.values(), *stopped], StandInInvoiceModel()
    )
    assert [one.outcome for one in done] == ["proposed"] * 5 + ["needs_person"] * 4
    proposals = dict(InvoiceCoding.objects.values_list("email_id", "proposal_id"))
    _approve(world, proposals[emails["approved"]], "accountant")
    _reject(world, proposals[emails["rejected"]], "manager")
    _reject(world, proposals[emails["changed"]], "manager")
    _record_by_hand(inbox, emails["changed"], f"{tag}-C")
    _approve(world, proposals[emails["finished"]], "accountant")
    _record_by_hand(inbox, emails["finished"], f"{tag}-F-HAND")
    _record_by_hand(inbox, stopped[0], f"{tag}-H1-HAND")
    _set_aside(inbox, stopped[1])
    _set_aside(inbox, stopped[2])
    _set_aside(inbox, inbox.take_in(number=f"{tag}-N"))


def _clean_reply() -> Any:
    """A reply to QUESTIONS with nothing to set aside: the first answered
    from a figure, the second with nothing."""
    return drafted(
        answer(1, VALUE, figure_source("units_total"), sentence=SENTENCE), nothing(2)
    )


def _lender_rows(desk: Desk) -> None:
    """Seven questionnaires. Six are drafted with a proposal: one waits;
    one is approved; one is rejected and nothing is finalized; one is
    finalized with another value and its proposal then rejected, as the
    page does it; one is finalized with the draft's own answers and its
    proposal then rejected; and one is finalized by a person while its
    proposal still waits. The seventh's draft needs a person."""
    world = desk.world
    manager = world.actors["manager"]
    states = ("waits", "approved", "rejected", "changed", "same", "beside_a_sheet")
    ids = {state: desk.take_in(QUESTIONS) for state in states}
    done = draft_questionnaires(
        desk.company_id,
        [ids[state] for state in states],
        ScriptedQuestionnaireModel(_clean_reply()),
    )
    assert [one.outcome for one in done] == ["proposed"] * len(states)
    (stopped,) = draft_questionnaires(
        desk.company_id,
        [desk.take_in(QUESTIONS)],
        ScriptedQuestionnaireModel(lender_support.no_draft("too_large")),
    )
    assert stopped.outcome == "needs_person"

    def proposal(state: str) -> Proposal:
        found = desk.proposal_of(ids[state])
        assert found is not None
        return found

    _approve(world, proposal("approved").id, "manager")
    _reject(world, proposal("rejected").id, "accountant")
    # Another value for the first question, and nothing else of the draft.
    other = copy.deepcopy(proposal("changed").payload["answers"])
    other[0]["value"] = "V-OTHER"
    assert desk.finalize(ids["changed"], other, manager).outcome == "executed"
    _reject(world, proposal("changed").id, "manager", reason="finalized with changes")
    # The draft's own answers, sent as the proposal's payload holds them.
    own = copy.deepcopy(proposal("same").payload["answers"])
    assert desk.finalize(ids["same"], own, manager).outcome == "executed"
    _reject(world, proposal("same").id, "manager", reason="finalized with changes")
    assert (
        desk.finalize(ids["beside_a_sheet"], [not_found(1), not_found(2)]).outcome
        == "executed"
    )


def _report_rows(world: World) -> None:
    """Five closed months of a new association. Four are drafted by the
    stand-in: January's draft waits, February's is approved, March's is
    rejected with no packet, and April's is rejected after the manager
    made the month's packet with a changed note, as the page does it. May's
    request was too large to send, so the month needs a person."""
    office = build_office(world)
    for month in ("2025-02", "2025-03", "2025-04", "2025-05"):
        close(office.admin, office.association_id, month)
    drafted_months = ("2025-01", "2025-02", "2025-03", "2025-04")
    done = draft_reports(
        office.company_id,
        [(office.association_id, month) for month in drafted_months],
        StandInReportModel(),
    )
    assert [one.outcome for one in done] == ["drafted"] * 4
    (stopped,) = draft_reports(
        office.company_id,
        [(office.association_id, "2025-05")],
        ScriptedReportModel(report_support.no_draft("too_large")),
    )
    assert stopped.outcome == "needs_person"

    def proposal_id(month: str) -> UUID | None:
        draft = office.draft_of(month)
        assert draft is not None
        return draft.proposal_id

    _approve(world, proposal_id("2025-02"), "manager")
    _reject(world, proposal_id("2025-03"), "accountant")
    executed(
        "make_board_packet",
        {
            "association_id": str(office.association_id),
            "period": "2025-04",
            "note": "A report the manager changed.",
        },
        world.actors["manager"],
    )
    _reject(world, proposal_id("2025-04"), "manager", reason="made with changes")


def _close_rows(world: World) -> None:
    """Four new associations whose January is ready. The first is prepared
    and its seven steps wait. The second's seven are all approved. Of the
    third's the first two are approved and the last is rejected, and four
    still wait. The fourth's statement holds a line that matches no rule,
    so the month needs a person."""
    waits = close_support.build_desk(world)
    waits.prepare()
    done = close_support.build_desk(world)
    done.prepare()
    approve_steps(done.accountant, preparations(done.association_id)[0], 7)
    part = close_support.build_desk(world)
    part.prepare()
    (preparation,) = preparations(part.association_id)
    approve_steps(part.accountant, preparation, 2)
    _reject(world, proposals_of(preparation)[-1].id, "manager")
    odd = close_support.build_desk(
        world, operating_extra=[("2025-01-28", "check", 900, "9999")]
    )
    odd.prepare()
    assert [
        [one.outcome for one in preparations(desk.association_id)]
        for desk in (waits, done, part, odd)
    ] == [["prepared"], ["prepared"], ["prepared"], ["needs_person"]]


def rows_in_every_state(inbox: Inbox, desk: Desk, tag: str) -> None:
    """Give company A rows of each agent in every state its record tells
    apart, with the agents' own fixtures. What it adds to each record is
    MADE. It can be called again under another tag."""
    world = inbox.world
    _invoice_rows(inbox, tag)
    _lender_rows(desk)
    _report_rows(world)
    _close_rows(world)
    set_company(world.company.id)


def a_company_with_no_row() -> ApiClient:
    """A company made by `create_company` alone, which holds no row of an
    agent, and a client signed in as its admin. The company that was set
    is another afterwards: a test sets its own again."""
    email = f"bare-{uuid4().hex[:12]}@example.com"
    create_company("Bare Company", email, PASSWORD)
    client = ApiClient()
    assert client.login(email).status_code == 200
    return client


# --- N1-34 -----------------------------------------------------------------------


@pytest.mark.django_db
def test_the_counts_are_the_rows(inbox: Inbox, desk: Desk) -> None:
    """protects=N1-34 and rule 6: GET /api/agent-records gives, for each of
    the nine agents, exactly what became of its proposals as the stored
    rows hold it;
    fails_when=a count of any kind is not the one this test works out from
    the rows, one row at a time: a questionnaire's draft that was changed
    and finalized is counted as rejected, or one finalized with its own
    answers as changed or rejected; a pending proposal beside a sheet is
    counted as carried out; an email with no coding that a person set
    aside is counted under `then_set_aside`; an approved coding whose
    email a person then finished is counted under `then_by_hand`; an email
    that was set aside is counted as recorded by hand, or one recorded by
    hand as set aside; a rejected coding whose bill a person then recorded
    by hand is counted as rejected; a step
    of a close is counted as a month, or a month as a step; or the
    fixture's own rows are left out;
    no_claim=the stand-ins and scripted models make the rows; nothing is
    said of what a model read. What the shared fixture left is read from
    the tables and no number of it is written here.
    """
    world = inbox.world
    company = world.company
    set_company(company.id)
    before = counted_from_the_tables()
    # What the fixture left is among it: a coding that needs a person, and
    # an email with no coding that the admin set aside.
    fixture_coding = InvoiceCoding.objects.get(email_id=company.email_id)
    assert (fixture_coding.outcome, fixture_coding.proposal_id) == (
        "needs_person",
        None,
    )
    assert not InvoiceCoding.objects.filter(
        email_id=company.set_aside_email_id
    ).exists()
    assert (
        EmailHandling.objects.get(email_id=company.set_aside_email_id).kind
        == "set_aside"
    )
    client = world.client("accountant")
    assert by_kind(records(client)) == before

    rows_in_every_state(inbox, desk, "T")

    after = counted_from_the_tables()
    assert after == with_the_rows_made(before)
    listed = records(client)
    assert listed == [
        {"kind": kind, "name": name, **after[kind]}
        for kind, name in zip(KINDS, NAMES, strict=True)
    ]
    # The function is the endpoint's, with nothing between them.
    assert agent_records() == listed


# --- N1-35 -----------------------------------------------------------------------


def _answer(question: int, label: str, sentence: str, value: str | None) -> Any:
    return {
        "question": question,
        "label": label,
        "answer": sentence,
        "value": value,
        "sources": [],
    }


@pytest.mark.django_db
def test_a_count_the_record_cannot_establish_is_null(inbox: Inbox) -> None:
    """protects=N1-35 and rule 6: a count the stored rows cannot tell apart
    is null and not a nought, and a change is a label, a sentence or a
    value that differs;
    fails_when=`changed` is a number for the board report agent, the close
    agent, the Inspection agent, the Homeowner assistant, the Architectural
    request agent or the Onboarding agent, with rows or with none, or null
    for the invoice agent, the lender questionnaire agent or the Owner
    reply agent; `then_by_hand` or `then_set_aside` is null for the
    invoice agent or the Owner reply agent, or a number for one of the
    seven others; one of the five counts of the Inspection agent's card is
    a number for another agent or null for the Inspection agent, but for
    `read`, a number for the Architectural request agent and the Onboarding
    agent too; or one of
    the two of the Homeowner assistant's the same; a drafted report
    that a manager changed is counted apart from one that was turned down;
    or `answers_changed` misses a label, a sentence or a value that
    differs, a question more or a question fewer, or calls two lists
    changed whose sources alone differ;
    no_claim=that a null count is not drawn is the page's test.
    """
    world = inbox.world
    set_company(world.company.id)
    client = world.client("read_only")
    before = by_kind(records(client))
    _report_rows(world)
    _invoice_rows(inbox, "N")
    set_company(world.company.id)
    with_rows = by_kind(records(client))
    bare = by_kind(records(a_company_with_no_row()))
    set_company(world.company.id)

    for counts in (before, with_rows, bare):
        for kind in (
            "board_report_draft",
            "close_preparation",
            "photograph_reading",
            "assistant_reading",
            "architectural_reading",
            "sheet_reading",
        ):
            assert counts[kind]["changed"] is None, kind
        assert isinstance(counts["invoice_coding"]["changed"], int)
        assert isinstance(counts["questionnaire_draft"]["changed"], int)
        assert isinstance(counts["owner_reply_draft"]["changed"], int)
        for name in ("then_by_hand", "then_set_aside"):
            assert isinstance(counts["invoice_coding"][name], int), name
            # The four between the first and the Owner reply agent's, and
            # the last three: the Owner reply agent's record holds the two, of the drafts that needed a
            # person (docs/specs/m4-2-2-owner-reply-agent.md).
            for kind in (*KINDS[1:5], *KINDS[6:]):
                assert counts[kind][name] is None, (kind, name)
            assert isinstance(counts["owner_reply_draft"][name], int), name
        # The five counts of the Inspection agent's card: whole numbers for
        # it, and null for each of the eight other agents, but for `read`,
        # which is the Architectural request agent's and the Onboarding
        # agent's too. And the two of the
        # Homeowner assistant's.
        for name in INSPECTION_COUNTS:
            assert isinstance(counts["photograph_reading"][name], int), name
            for kind in (*KINDS[:4], *KINDS[5:7]):
                assert counts[kind][name] is None, (kind, name)
            for kind in KINDS[7:]:
                assert (counts[kind][name] is None) == (name != "read"), (kind, name)
        for name in ASSISTANT_COUNTS:
            assert isinstance(counts["assistant_reading"][name], int), name
            for kind in (*KINDS[:6], *KINDS[7:]):
                assert counts[kind][name] is None, (kind, name)
        # Every other count is a whole number, for every kind.
        for kind in KINDS:
            for name in ("waiting", "as_proposed", "rejected", "needs_person"):
                assert isinstance(counts[kind][name], int), (kind, name)
    # A company with no row of an agent: noughts, and the nulls.
    assert bare == {
        "invoice_coding": _nothing(),
        "questionnaire_draft": _nothing(then_by_hand=None, then_set_aside=None),
        "board_report_draft": _nothing(
            changed=None, then_by_hand=None, then_set_aside=None
        ),
        "close_preparation": _nothing(
            changed=None, then_by_hand=None, then_set_aside=None
        ),
        "photograph_reading": _nothing_read(),
        "owner_reply_draft": _nothing(),
        "assistant_reading": _nothing_asked(),
        "architectural_reading": _nothing_changed(),
        "sheet_reading": _nothing_changed(),
    }
    # The report that was turned down and the one that was changed before
    # the packet was made are both rejected, and neither is carried out.
    report_before, report = (
        before["board_report_draft"],
        with_rows["board_report_draft"],
    )
    assert report["rejected"] == (report_before["rejected"] or 0) + 2
    assert report["as_proposed"] == (report_before["as_proposed"] or 0) + 1

    # The one comparison, on lists written out here.
    first = _answer(1, "supported", "Okapi sentence.", "V-NUMBAT")
    second = _answer(2, "not_found", "Nothing on file answers this.", None)
    draft = [first, second]
    assert answers_changed(draft, copy.deepcopy(draft)) is False
    assert answers_changed(draft, [second, first]) is False
    for name, other in (
        ("label", "needs_confirmation"),
        ("answer", "Another sentence."),
        ("value", "V-OTHER"),
        ("value", None),
    ):
        assert answers_changed(draft, [{**first, name: other}, second]) is True, name
    third = _answer(3, "not_found", "Nothing on file answers this.", None)
    assert answers_changed(draft, [first, second, third]) is True
    assert answers_changed(draft, [first]) is True
    assert answers_changed([], []) is False
    # The sources are not compared: a sheet stores a figure's text with it.
    drafted_source = {"kind": "figure", "figure": "units_total", "value": "3"}
    stored_source = {**drafted_source, "text": "Total units"}
    assert (
        answers_changed(
            [{**first, "sources": [drafted_source]}, second],
            [{**first, "sources": [stored_source]}, {**second, "sources": []}],
        )
        is False
    )


# --- N1-36 -----------------------------------------------------------------------


def _asked(read: Callable[[], Any]) -> tuple[list[str], list[str]]:
    """Every statement one reading sends, and those of them that name a
    table of an agent or `proposal`."""
    with CaptureQueriesContext(connection) as captured:
        read()
    statements = [entry["sql"] for entry in captured.captured_queries]
    return statements, [
        sql for sql in statements if any(table in sql for table in AGENT_TABLES)
    ]


def _codings_in_thirty_associations(inbox: Inbox, tag: str) -> None:
    """Thirty new associations with a ledger, and for each an email billed
    to it, coded by the stand-in: thirty proposals that wait, each of an
    association of its own."""
    names = []
    for _ in range(30):
        books = new_books(inbox.admin)
        names.append(
            Association.objects.values_list("name", flat=True).get(
                pk=books.association_id
            )
        )
    emails = [
        inbox.take_in(number=f"{tag}-{place}", bill_to=name)
        for place, name in enumerate(names)
    ]
    done = code_emails(inbox.company_id, emails, StandInInvoiceModel())
    assert [one.outcome for one in done] == ["proposed"] * 30
    proposals = InvoiceCoding.objects.filter(email_id__in=emails).values_list(
        "proposal_id", flat=True
    )
    assert (
        Proposal.objects.filter(pk__in=proposals)
        .values("association_id")
        .distinct()
        .count()
        == 30
    )


@pytest.mark.django_db
def test_the_records_sums_names_fence_and_statements(
    inbox: Inbox, desk: Desk, two_companies: TwoCompanies
) -> None:
    """protects=N1-36 and work rules 6 and 7: a record's counts add up to
    the proposals its rows name, each card is named by its runner's own
    name, a company reads its own rows alone, and the reading asks the
    database a fixed number of times;
    fails_when=for a kind, `waiting`, `as_proposed`, `changed` and
    `rejected` do not add up to the proposals its rows name, or the nine
    `waiting` to the pending proposals those rows name; a proposal no row
    of the agents' tables names is counted; `then_by_hand` and
    `then_set_aside` come to more than `needs_person`; a name is not the
    runner's own or not that of `RUNNER_AGENT_NAMES`, in a company with
    rows or in one with none; a row of one company is in a count of the
    other; or the reading sends more than fourteen statements that name a
    table of an agent or `proposal`, six for the first four agents,
    three for the Inspection agent, one for the Owner reply agent, one
    for the Homeowner assistant, one for the Architectural request agent
    and two for the Onboarding agent, or
    another number for the rows of N1-34 and for three times as many in
    thirty associations more;
    no_claim=how long a statement takes on more rows than these; the
    second of the questionnaires' statements reads the answers of every
    questionnaire finalized past a rejected draft.
    """
    world = inbox.world
    company = world.company
    other = build_world(two_companies.b)
    client, theirs = world.client("manager"), other.client("admin")
    theirs_before = records(theirs)
    set_company(company.id)

    rows_in_every_state(inbox, desk, "S1")

    def read() -> list[dict[str, Any]]:
        return records(client)

    listed = read()
    counts = by_kind(listed)
    # The sums.
    named = proposals_named()
    statuses = dict(Proposal.objects.values_list("id", "status"))
    for kind in KINDS:
        held = counts[kind]
        assert sum(
            held[name] or 0
            for name in ("waiting", "as_proposed", "changed", "rejected")
        ) == len(named[kind]), kind
        assert len(set(named[kind])) == len(named[kind]), kind
    pending = [
        proposal_id
        for kind in KINDS
        for proposal_id in named[kind]
        if statuses[proposal_id] == "pending"
    ]
    assert sum(counts[kind]["waiting"] or 0 for kind in KINDS) == len(pending)
    # The fixture's own proposal, of the fixture's agent, waits and is
    # named by no row of the agents' tables: it is in no record.
    assert statuses[company.proposal_id] == "pending"
    assert company.proposal_id not in pending
    invoice = counts["invoice_coding"]
    assert (invoice["then_by_hand"] or 0) + (invoice["then_set_aside"] or 0) <= (
        invoice["needs_person"] or 0
    )

    # The names: the runners' own, and those the rules of a name keep.
    runners = (
        invoice_runner.AGENT_NAME,
        questionnaire_runner.AGENT_NAME,
        report_runner.AGENT_NAME,
        close_runner.AGENT_NAME,
        inspection_runner.AGENT_NAME,
        owner_reply_runner.AGENT_NAME,
        assistant_runner.AGENT_NAME,
        architectural_runner.AGENT_NAME,
        onboarding_runner.AGENT_NAME,
    )
    assert [item["name"] for item in listed] == list(NAMES) == list(runners)
    assert runners == RUNNER_AGENT_NAMES
    # The close agent has a record and no run, and the Inspection agent's
    # kind, the Owner reply agent's, the Homeowner assistant's, the
    # Architectural request agent's and then the Onboarding agent's are the
    # last five of both.
    assert (
        RECORD_KINDS == (*RUN_KINDS[:3], "close_preparation", *RUN_KINDS[3:]) == KINDS
    )
    bare = records(a_company_with_no_row())
    assert [item["name"] for item in bare] == list(NAMES)
    assert all(item[count] in (0, None) for item in bare for count in COUNTS)
    set_company(company.id)

    # The fence: company A's rows are in none of company B's counts, and a
    # coding that waits in company B is in none of company A's.
    assert records(theirs) == theirs_before
    set_company(other.company.id)
    their_inbox = build_inbox(other)
    billed_to = Association.objects.values_list("name", flat=True).get(
        pk=their_inbox.association_id
    )
    (coded,) = code_emails(
        other.company.id,
        [their_inbox.take_in(number="B-1", bill_to=billed_to)],
        StandInInvoiceModel(),
    )
    assert coded.outcome == "proposed"
    set_company(company.id)
    assert read() == listed
    theirs_now = by_kind(records(theirs))
    assert theirs_now["invoice_coding"]["waiting"] == (
        (by_kind(theirs_before)["invoice_coding"]["waiting"] or 0) + 1
    )

    # The statements, for these rows.
    every, of_agents = _asked(read)
    of_function = _asked(agent_records)[0]
    assert len(of_agents) <= 14
    # Only the fourteen of the reading name such a table: the rest of a request
    # are the session's and the fence's.
    assert of_function == of_agents
    # The Inspection agent's three: its readings, the proposals of a
    # finding its readings name, whose table's name holds the readings'
    # own, and the proposals of a closing its runner logged. The
    # Owner reply agent's one: its drafts. The Homeowner assistant's one:
    # its readings, with who then asked for a person. The Architectural
    # request agent's one: its readings. And the Onboarding agent's two: the
    # groups its readings propose, and its readings.
    assert [
        sum(table in sql for sql in of_agents)
        for table in (
            "invoice_coding",
            "questionnaire_draft",
            "board_report_draft",
            "close_preparation",
            "photograph_reading",
            "photograph_reading_proposal",
            "violation_closing_proposal",
            "owner_reply_draft",
            "assistant_reading",
            "person_asked",
            "architectural_reading",
            "sheet_reading",
        )
    ] == [1, 2, 1, 2, 2, 1, 1, 1, 1, 1, 1, 2]

    # Three times as many rows, and thirty associations more with a coding.
    rows_in_every_state(inbox, desk, "S2")
    rows_in_every_state(inbox, desk, "S3")
    _codings_in_thirty_associations(inbox, "S4")
    set_company(company.id)
    more_every, more_of_agents = _asked(read)
    assert len(more_of_agents) == len(of_agents)
    assert len(more_every) == len(every)
    grown = by_kind(read())
    expected = with_the_rows_made(counts, times=2)
    waiting = expected["invoice_coding"]["waiting"]
    assert waiting is not None
    expected["invoice_coding"]["waiting"] = waiting + 30
    assert grown == expected == counted_from_the_tables()


# --- N1-26, for this reading -----------------------------------------------------


@pytest.mark.django_db
def test_the_records_reading_reads(inbox: Inbox, api_client: ApiClient) -> None:
    """protects=N1-26 and work rule 1: the reading of the agents' records
    reads, for every staff member and for nobody else;
    fails_when=it writes a row of any table or an audit entry, sends a
    statement that changes a row other than the session's, takes a lock,
    answers anything but 401 with no session or but 200 to one of the four
    roles, or accepts a POST;
    no_claim=an owner's session: `portal/tests/test_signin.py` holds every
    staff endpoint of the schema to 401 for one.
    """
    world = inbox.world
    company = world.company
    _invoice_rows(inbox, "R")
    assert api_client.get(RECORDS).status_code == 401
    assert api_client.post(RECORDS, {}).status_code in (401, 405)
    clients = {role: world.client(role) for role in ROLES}
    set_company(company.id)
    counts = table_counts()
    rows = table_rows()
    entries = AuditEntry.objects.count()

    statements: list[str] = []
    answers = []
    for role, client in clients.items():
        with CaptureQueriesContext(connection) as captured:
            answers.append(records(client))
        statements += [entry["sql"] for entry in captured.captured_queries]
        assert client.post(RECORDS, {}).status_code == 405, role
    assert all(answer == answers[0] for answer in answers)

    changing = ("INSERT", "UPDATE", "DELETE", "TRUNCATE")
    written = [sql for sql in statements if sql.lstrip().upper().startswith(changing)]
    assert all("django_session" in sql for sql in written), written
    assert not any("FOR UPDATE" in sql or "FOR NO KEY" in sql for sql in statements)
    assert not any("LOCK TABLE" in sql.upper() for sql in statements)
    set_company(company.id)
    assert table_counts() == counts
    assert table_rows() == rows
    assert AuditEntry.objects.count() == entries
