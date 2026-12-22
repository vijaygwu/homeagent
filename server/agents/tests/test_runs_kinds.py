"""The runs of the lender questionnaire agent and of the board report
agent, beside the invoice agent's (C1-1 to C1-8 of
docs/specs/c1-agents-in-view-and-small-repairs.md): the three kinds and
their ids, the list across the three tables and its one cursor, a run of
each new kind with its trigger, its steps and its trail, the one rule each
outcome follows, who may read, and that reading writes nothing.

A run is read from what its agent's own table holds. Every draft here is
made by its agent's runner, with the stand-in or a scripted model, but for
the fixture's own, which the fixture logs itself. A questionnaire's draft
that needs a person is the fixture's or one whose scripted reply is
`too_large`, and an answer is set aside by a value with no source.
"""

import datetime
from collections import Counter
from typing import Any, get_args
from uuid import UUID, uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.models import Agent, Proposal
from actions.tests.world import ROLES, World, table_counts, table_rows
from agents import report as report_runner
from agents.api import RUN_KINDS, RunKind, report_run_outcome, run_detail
from agents.invoice import RunStopped, code_emails
from agents.model import StandInInvoiceModel
from agents.models import (
    PLACEHOLDER_ANSWER,
    BoardReportDraft,
    InboundEmail,
    InvoiceCoding,
    QuestionnaireAnswerSheet,
    QuestionnaireDraft,
)
from agents.questionnaire import draft_questionnaires
from agents.questionnaire_model import StandInQuestionnaireModel
from agents.report import draft_reports
from agents.report_model import StandInReportModel
from agents.tests import lender_support, report_support
from agents.tests.assistant_runs_support import build_assistant_desk
from agents.tests.lender_support import (
    LENDER,
    Desk,
    ScriptedQuestionnaireModel,
    answer,
    build_desk,
    drafted,
    figure_source,
    not_found,
    nothing,
)
from agents.tests.owner_reply_runs_support import build_reply_desk
from agents.tests.report_support import Office, ScriptedReportModel, build_office
from agents.tests.support import Inbox
from audit.api import iso_utc
from audit.models import AuditEntry
from conftest import ApiClient, TwoCompanies, executed, run_command
from inspections.tests.readings_support import log_reading
from inspections.tests.support import LAWN, added, png, record_rule, start_round, system
from ledger.tests.actors import system_actor
from ledger.tests.closing import close
from tenancy.context import set_company
from tenancy.models import Association
from world.questions import KINDS_BY_CODE

LIST = "/api/agent-runs"
QUESTIONNAIRES = "/api/lender-questionnaires"
LENDER_AGENT = "Lender questionnaire agent"
REPORT_AGENT = "Board report agent"
# A question the stand-in answers from the data sheet.
RESERVE_CASH = KINDS_BY_CODE["F01"].wordings[0]
# Two questions, an answer's sentence and a value, each with a word no
# other text of a run holds.
QUESTIONS = ["Zebra count?", "Quokka limit?"]
SENTENCE = "Okapi sentence."
VALUE = "V-NUMBAT"
# What a run's steps must not hold: the words of a question or of an
# answer.
NOT_IN_A_STEP = ("Zebra", "Quokka", "Wombat", "Okapi", "NUMBAT", "Nothing given")
# The reason each agent's runner writes for a request too large to send.
QUESTIONS_TOO_LARGE = (
    "The documents, the figures and the questions together were too large "
    "to send to the model."
)
MONTH_TOO_LARGE = (
    "The month's figures and bills together were too large to send to the model."
)


@pytest.fixture
def desk(world: World) -> Desk:
    return build_desk(world)


@pytest.fixture
def office(world: World) -> Office:
    return build_office(world)


def _listed(client: ApiClient, **query: Any) -> dict[str, Any]:
    response = client.get(LIST, query)
    assert response.status_code == 200, response.content
    body: dict[str, Any] = response.json()
    assert set(body) == {"items", "next_cursor"}
    for item in body["items"]:
        assert set(item) == {
            "id",
            "kind",
            "agent",
            "subject",
            "outcome",
            "started_at",
            "detail",
        }
    return body


def _run(client: ApiClient, run_id: str) -> dict[str, Any]:
    response = client.get(f"{LIST}/{run_id}")
    assert response.status_code == 200, response.content
    body: dict[str, Any] = response.json()
    assert set(body) == {
        "id",
        "kind",
        "agent",
        "outcome",
        "trigger",
        "model",
        "prompt_version",
        "started_at",
        "steps",
        "trail",
    }
    return body


def _step(task: str, result: Any, state: str) -> dict[str, Any]:
    return {"task": task, "result": result, "state": state}


def _answers_draft(questionnaire_id: UUID) -> QuestionnaireDraft:
    return QuestionnaireDraft.objects.get(questionnaire_id=questionnaire_id)


def _answers_run(questionnaire_id: UUID) -> str:
    """The id of the run that is a questionnaire's draft."""
    return f"questionnaire-draft:{_answers_draft(questionnaire_id).id}"


def _report_draft(office: Office, month: str) -> BoardReportDraft:
    draft = office.draft_of(month)
    assert draft is not None
    return draft


def _report_run(office: Office, month: str) -> str:
    """The id of the run that is the draft of a month's report."""
    return f"board-report-draft:{_report_draft(office, month).id}"


def _agent(name: str) -> dict[str, str]:
    """The company's agent of a name, as a run gives it."""
    return {"id": str(Agent.objects.get(name=name).id), "name": name}


def _name(association_id: UUID) -> str:
    return str(
        Association.objects.values_list("name", flat=True).get(pk=association_id)
    )


def _proposal(proposal_id: UUID | None) -> Proposal:
    """The proposal a draft names, which must name one."""
    assert proposal_id is not None
    return Proposal.objects.get(pk=proposal_id)


def _decided(proposal_id: UUID | None) -> str:
    """The day a proposal was decided, in UTC."""
    decided_at = _proposal(proposal_id).decided_at
    assert decided_at is not None
    return str(decided_at.astimezone(datetime.UTC).date())


def _finalized(questionnaire_id: UUID) -> str:
    """The day a questionnaire was finalized, in UTC."""
    created_at = QuestionnaireAnswerSheet.objects.values_list(
        "created_at", flat=True
    ).get(questionnaire_id=questionnaire_id)
    return str(created_at.astimezone(datetime.UTC).date())


def _clean_reply() -> Any:
    """A reply to QUESTIONS with nothing to set aside: the first answered
    from a figure, the second with nothing."""
    return drafted(
        answer(1, VALUE, figure_source("units_total"), sentence=SENTENCE), nothing(2)
    )


def _proposal_id(desk: Desk, questionnaire_id: UUID) -> str:
    proposal = desk.proposal_of(questionnaire_id)
    assert proposal is not None
    return str(proposal.id)


def questionnaires_in_every_state(desk: Desk) -> dict[str, UUID]:
    """A questionnaire whose draft has come to each state a draft can come
    to, by the runner and a scripted model, each for the first home of the
    desk's association. The fixture's own, for another association, is one
    more: its draft needs a person and its admin finalized it."""
    world = desk.world
    manager, accountant = world.actors["manager"], world.actors["accountant"]
    ids = {
        state: desk.take_in(QUESTIONS)
        for state in (
            "pending",
            "approved",
            "rejected",
            "changed",
            "past",
            "too_large",
            "handed",
            "by_system",
        )
    }
    # Four questions: one answer of each label, and one with a value and
    # no source, which is set aside.
    ids["set_aside"] = desk.take_in(
        [*QUESTIONS, "Wombat share?", "Wombat rule?"], unit_id=str(desk.unit_ids[1])
    )
    proposed = ["pending", "approved", "rejected", "changed", "past"]
    done = draft_questionnaires(
        desk.company_id,
        [ids[state] for state in proposed],
        ScriptedQuestionnaireModel(_clean_reply()),
    )
    assert [one.outcome for one in done] == ["proposed"] * 5
    # A request too large to send is never asked for again.
    done = draft_questionnaires(
        desk.company_id,
        [ids["too_large"], ids["handed"], ids["by_system"]],
        ScriptedQuestionnaireModel(lender_support.no_draft("too_large")),
    )
    assert [one.disposition for one in done] == ["too_large"] * 3
    (aside,) = draft_questionnaires(
        desk.company_id,
        [ids["set_aside"]],
        ScriptedQuestionnaireModel(
            drafted(
                answer(1, VALUE, figure_source("units_total"), sentence=SENTENCE),
                answer(2, VALUE, figure_source("units_rented"), sentence=SENTENCE),
                nothing(3),
                answer(4, VALUE, sentence=SENTENCE),
            )
        ),
    )
    assert aside.unusable == ((4, "uncited_value"),)

    # Approved: the staff member who approves finalizes the draft's
    # answers. Rejected: nothing is finalized.
    executed(
        "approve_proposal",
        {"proposal_id": _proposal_id(desk, ids["approved"])},
        manager,
    )
    executed(
        "reject_proposal",
        {"proposal_id": _proposal_id(desk, ids["rejected"])},
        accountant,
    )
    # Finalized with changes, as the page does it: the person's own
    # answers, and then the draft's proposal rejected.
    answers = [not_found(1), not_found(2)]
    assert desk.finalize(ids["changed"], answers, manager).outcome == "executed"
    executed(
        "reject_proposal",
        {
            "proposal_id": _proposal_id(desk, ids["changed"]),
            "reason": "finalized with changes",
        },
        manager,
    )
    # Finalized by a person while the draft's proposal still waits.
    assert desk.finalize(ids["past"], answers).outcome == "executed"
    # A draft that needs a person, finalized by a person, and one by the
    # system actor, which no staff member is.
    assert desk.finalize(ids["handed"], answers, manager).outcome == "executed"
    assert (
        desk.finalize(ids["by_system"], answers, system_actor(desk.company_id)).outcome
        == "executed"
    )
    ids["fixture"] = world.company.questionnaire_id
    return ids


# The status the questionnaire's own endpoint gives each of those.
QUESTIONNAIRE_OUTCOMES = {
    "pending": "drafted",
    "approved": "finalized",
    "rejected": "needs_person",
    "changed": "finalized",
    "past": "finalized",
    "too_large": "needs_person",
    "handed": "finalized",
    "by_system": "finalized",
    "set_aside": "drafted",
    "fixture": "finalized",
}

# The month whose drafted report has come to each state.
REPORT_MONTHS = {
    "pending": "2025-01",
    "approved": "2025-02",
    "rejected": "2025-03",
    "needs_person": "2025-04",
}


def reports_in_every_state(office: Office) -> dict[str, str]:
    """A month of the office whose drafted report has come to each state a
    draft can come to, by the runner: three drafted by the stand-in, of
    which one is then approved and one rejected, and one whose request was
    too large to send."""
    world = office.world
    for month in ("2025-02", "2025-03", "2025-04"):
        close(office.admin, office.association_id, month)
    done = draft_reports(
        office.company_id,
        [
            (office.association_id, REPORT_MONTHS[state])
            for state in ("pending", "approved", "rejected")
        ],
        StandInReportModel(),
    )
    assert [one.outcome for one in done] == ["drafted"] * 3
    (handed,) = draft_reports(
        office.company_id,
        [(office.association_id, REPORT_MONTHS["needs_person"])],
        ScriptedReportModel(report_support.no_draft("too_large")),
    )
    assert (handed.outcome, handed.disposition) == ("needs_person", "too_large")
    executed(
        "approve_proposal",
        {"proposal_id": str(_report_draft(office, "2025-02").proposal_id)},
        world.actors["manager"],
    )
    executed(
        "reject_proposal",
        {"proposal_id": str(_report_draft(office, "2025-03").proposal_id)},
        world.actors["accountant"],
    )
    return dict(REPORT_MONTHS)


# --- C1-1 ----------------------------------------------------------------------------


@pytest.mark.django_db
def test_the_three_kinds_and_what_is_no_run(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=C1-1: there are three kinds of run, one for each agent,
    each read from its own table under an id of one form, and nothing else
    is answered as a run;
    fails_when=a kind is missing from `RUN_KINDS` or from the schema, a
    run's id has another form, or a draft of another company, an id of
    nothing, the id of a row of another kind's table, a kind written with
    an underscore, an id in upper case or a kind with no id answers
    anything but 404;
    no_claim=the three runs are the fixture's own, one of each kind; the
    ids that are tried are the ones listed below.
    """
    a, b = two_companies.a, two_companies.b
    # The fourth kind is a photograph's reading
    # (docs/specs/m4-7-2-photograph-reading.md): the fixture holds none,
    # the two tests of the list below give their worlds one, and what such
    # a run holds is `test_inspection_runs.py`'s. The fifth is a drafted
    # reply to an owner's email (docs/specs/m4-2-2-owner-reply-agent.md):
    # the fixture holds none either, the same two tests give their worlds
    # one, and what such a run holds is `test_owner_reply_runs.py`'s. The
    # sixth is a question the Homeowner assistant read
    # (docs/specs/m4-3-homeowner-assistant.md): the same again, in
    # `test_assistant_runs.py`. The seventh is an owner's request to change
    # a home (docs/specs/m4-8-architectural-request-agent.md): no world of
    # this file holds one, and `test_architectural_runs.py` holds it in the
    # list beside the others. The eighth is an association's documents the
    # Onboarding agent read (docs/specs/m5-1-association-onboarding.md): the
    # same, in `test_sheet_runs.py`.
    assert RUN_KINDS == (
        "invoice_coding",
        "questionnaire_draft",
        "board_report_draft",
        "photograph_reading",
        "owner_reply_draft",
        "assistant_reading",
        "architectural_reading",
        "sheet_reading",
    )
    assert set(get_args(RunKind)) == set(RUN_KINDS)
    assert len(get_args(RunKind)) == 8
    coding_id = InvoiceCoding.objects.values_list("id", flat=True).get(
        email_id=a.email_id
    )
    runs = {
        "invoice_coding": f"invoice-coding:{coding_id}",
        "questionnaire_draft": f"questionnaire-draft:{a.questionnaire_draft_id}",
        "board_report_draft": f"board-report-draft:{a.board_report_draft_id}",
    }
    client = world.client("read_only")
    assert {item["id"]: item["kind"] for item in _listed(client)["items"]} == {
        run_id: kind for kind, run_id in runs.items()
    }
    for kind, run_id in runs.items():
        shown = _run(client, run_id)
        assert (shown["id"], shown["kind"]) == (run_id, kind)

    answers, report = a.questionnaire_draft_id, a.board_report_draft_id
    not_runs = [
        # A draft of another company, of each new kind.
        f"questionnaire-draft:{b.questionnaire_draft_id}",
        f"board-report-draft:{b.board_report_draft_id}",
        # An id of nothing.
        f"questionnaire-draft:{uuid4()}",
        f"board-report-draft:{uuid4()}",
        # The id of a row of another kind's table, under each kind.
        f"invoice-coding:{answers}",
        f"invoice-coding:{report}",
        f"questionnaire-draft:{coding_id}",
        f"questionnaire-draft:{report}",
        f"board-report-draft:{coding_id}",
        f"board-report-draft:{answers}",
        # The questionnaire and the month are not their drafts.
        f"questionnaire-draft:{a.questionnaire_id}",
        f"board-report-draft:{a.association_ids[1]}",
        # A kind as the schema writes it, with an underscore.
        f"questionnaire_draft:{answers}",
        f"board_report_draft:{report}",
        # An id in upper case, and a kind in upper case.
        f"questionnaire-draft:{str(answers).upper()}",
        f"board-report-draft:{str(report).upper()}",
        f"Questionnaire-Draft:{answers}",
        # A kind with no id, an id with no kind, and no colon at all.
        "questionnaire-draft:",
        "board-report-draft:",
        "questionnaire-draft",
        f":{answers}",
        str(report),
        f"questionnaire-draft:{answers}:",
    ]
    for not_run in not_runs:
        response = client.get(f"{LIST}/{not_run}")
        assert response.status_code == 404, not_run
        assert response.json() == {"detail": "not found"}
    # Company B's own staff read their own, and not company A's.
    as_b = ApiClient()
    assert as_b.login(b.admin_email).status_code == 200
    assert _run(as_b, f"questionnaire-draft:{b.questionnaire_draft_id}")["kind"] == (
        "questionnaire_draft"
    )
    for run_id in runs.values():
        assert as_b.get(f"{LIST}/{run_id}").status_code == 404, run_id
    set_company(a.id)


# --- C1-2 ----------------------------------------------------------------------------


@pytest.mark.django_db
def test_the_list_holds_the_runs_of_every_kind_newest_first(
    inbox: Inbox, desk: Desk, office: Office, two_companies: TwoCompanies
) -> None:
    """protects=C1-2: the agents page lists what every agent did, newest
    first whichever agent it was, each run with its agent, what it worked
    on and what came of it;
    fails_when=a kind is left out of the list, the runs are in order
    inside each kind and not across the six, an agent, a subject or an
    outcome is not the one this kind has, a drafted report with a proposal
    names another agent than its proposal's, or one with no proposal names
    an agent where the company has none of the runner's name, or none
    where it has one;
    no_claim=ten runs: four made by the runners in turn, a question the
    Homeowner assistant read, a drafted reply to an owner's email and a
    photograph's reading logged before them as their runners log them, and the fixture's three; no two rows are
    written at one time. What a reading's run holds is
    test_inspection_runs.py's, and what a drafted reply's holds
    test_owner_reply_runs.py's, and what a question's holds
    test_assistant_runs.py's.
    """
    world = inbox.world
    company = world.company
    client = world.client("read_only")
    fixture_report = f"board-report-draft:{company.board_report_draft_id}"

    # Before any runner has run: the fixture's three, and no agent named
    # "Board report agent", so its report, which has no proposal, has none.
    before = _listed(client)["items"]
    assert [(item["kind"], item["outcome"]) for item in before] == [
        ("board_report_draft", "needs_person"),
        ("questionnaire_draft", "finalized"),
        ("invoice_coding", "needs_person"),
    ]
    assert before[0] == {
        "id": fixture_report,
        "kind": "board_report_draft",
        "agent": None,
        "subject": ["Alder Association 2", "2025-01"],
        "outcome": "needs_person",
        "started_at": before[0]["started_at"],
        # Why it stopped: the fixture's reason.
        "detail": _step(
            "draft_report", "The model refused to write this month's report.", "flagged"
        ),
    }
    assert before[1] == {
        "id": f"questionnaire-draft:{company.questionnaire_draft_id}",
        "kind": "questionnaire_draft",
        "agent": {"id": str(company.agent_id), "name": "Alder Agent"},
        "subject": [LENDER, "Alder Association 2"],
        "outcome": "finalized",
        "started_at": before[1]["started_at"],
        # What it came to: the admin finalized it.
        "detail": _step(
            "finalize_answers",
            [company.admin_email, _finalized(company.questionnaire_id)],
            "done",
        ),
    }
    # Reading it makes no agent either: the runner's own lookup, which
    # creates the agent it does not find, is not what is asked.
    assert _run(client, fixture_report)["agent"] is None
    assert not Agent.objects.filter(name=REPORT_AGENT).exists()

    # The sixth kind first: a question that needs a person, logged as its
    # runner logs one (docs/specs/m4-3-homeowner-assistant.md).
    stopped_question = build_assistant_desk(world).stopped()
    # Then the fifth kind: a drafted reply to an owner's email that needs
    # a person, logged as its runner logs one
    # (docs/specs/m4-2-2-owner-reply-agent.md).
    stopped_reply = build_reply_desk(world).stopped()
    # Then the fourth kind: a photograph's reading that was handed to a
    # person, logged as its runner logs one
    # (docs/specs/m4-7-2-photograph-reading.md).
    record_rule(world, LAWN)
    walked = start_round(world, "2025-03-12")
    reading_id = log_reading(
        world, added(system(world), walked, world.fresh_unit(), png()), "declined"
    )

    # Four runs, made in turn: a questionnaire's draft, a drafted report,
    # a coding, and a month whose request was too large to send.
    questionnaire_id = desk.take_in([RESERVE_CASH])
    draft_questionnaires(
        desk.company_id, [questionnaire_id], StandInQuestionnaireModel()
    )
    draft_reports(
        office.company_id, [(office.association_id, "2025-01")], StandInReportModel()
    )
    email_id = inbox.take_in(number="GW-K")
    code_emails(inbox.company_id, [email_id], StandInInvoiceModel())
    close(office.admin, office.association_id, "2025-02")
    draft_reports(
        office.company_id,
        [(office.association_id, "2025-02")],
        ScriptedReportModel(report_support.no_draft("too_large")),
    )

    answers = _answers_draft(questionnaire_id)
    january = _report_draft(office, "2025-01")
    february = _report_draft(office, "2025-02")
    coding = InvoiceCoding.objects.get(email_id=email_id)
    office_name = _name(office.association_id)
    report_agent = _agent(REPORT_AGENT)
    items = _listed(client)["items"]

    # Newest first across the six tables: the kinds stand in the order
    # the runs were made in, and not one kind after another.
    assert [item["id"] for item in items] == [
        f"board-report-draft:{february.id}",
        f"invoice-coding:{coding.id}",
        f"board-report-draft:{january.id}",
        f"questionnaire-draft:{answers.id}",
        f"photograph-reading:{reading_id}",
        stopped_reply.run_id,
        stopped_question.run_id,
        fixture_report,
        f"questionnaire-draft:{company.questionnaire_draft_id}",
        before[2]["id"],
    ]
    started = [item["started_at"] for item in items]
    assert started == sorted(started, reverse=True)
    assert len(set(started)) == 10
    # This world holds a run of each of the first six kinds.
    assert {item["kind"] for item in items} == set(RUN_KINDS[:6])
    assert (items[4]["kind"], items[4]["outcome"]) == (
        "photograph_reading",
        "needs_person",
    )
    assert (items[5]["kind"], items[5]["outcome"]) == (
        "owner_reply_draft",
        "needs_person",
    )
    assert (items[6]["kind"], items[6]["outcome"]) == (
        "assistant_reading",
        "needs_person",
    )

    # A month that needs a person has no proposal: its agent is the
    # company's agent of the runner's name, which the runner has made.
    assert items[0] == {
        "id": f"board-report-draft:{february.id}",
        "kind": "board_report_draft",
        "agent": report_agent,
        "subject": [office_name, "2025-02"],
        "outcome": "needs_person",
        "started_at": iso_utc(february.created_at),
        "detail": _step("draft_report", MONTH_TOO_LARGE, "flagged"),
    }
    assert february.proposal_id is None
    assert items[1]["agent"] == _agent("Invoice agent")
    assert (items[1]["subject"], items[1]["outcome"]) == ("Invoice GW-K", "proposed")
    # A drafted report has its proposal's agent.
    assert items[2] == {
        "id": f"board-report-draft:{january.id}",
        "kind": "board_report_draft",
        "agent": report_agent,
        "subject": [office_name, "2025-01"],
        "outcome": "pending",
        "started_at": iso_utc(january.created_at),
        # What waits in it: the kinds of the report's statements.
        "detail": _step(
            "write_report",
            ["cash", "result", "over_budget", "over_budget", "owners", "bills_waiting"],
            "done",
        ),
    }
    proposed_by = _proposal(january.proposal_id).proposed_by_agent_id
    assert str(proposed_by) == report_agent["id"]
    assert items[3] == {
        "id": f"questionnaire-draft:{answers.id}",
        "kind": "questionnaire_draft",
        "agent": _agent(LENDER_AGENT),
        "subject": [LENDER, _name(desk.association_id)],
        "outcome": "drafted",
        "started_at": iso_utc(answers.created_at),
        # What waits in it: one answer that stands as supported, none
        # under the other two labels, and none set aside.
        "detail": _step("draft_answers", [1, 0, 0, 0], "done"),
    }
    assert str(answers.agent_id) == items[3]["agent"]["id"]
    # The fixture's report still has no proposal, and the company now has
    # an agent of the runner's name: the list and the run both name it.
    assert items[7] == {**before[0], "agent": report_agent}
    assert _run(client, fixture_report)["agent"] == report_agent
    assert items[8:] == before[1:]
    assert _run(client, f"board-report-draft:{february.id}")["agent"] == report_agent
    assert _run(client, f"board-report-draft:{january.id}")["agent"] == report_agent
    # A page that holds that month alone names the agent as well: the agent
    # is found by the runner's name, and not only where another run of the
    # page happens to name it.
    assert _listed(client, limit=1)["items"] == [items[0]]

    # Company B has no agent of that name: its report has none.
    as_b = ApiClient()
    assert as_b.login(two_companies.b.admin_email).status_code == 200
    theirs = _listed(as_b)["items"]
    assert [(item["kind"], item["agent"] is None) for item in theirs] == [
        ("board_report_draft", True),
        ("questionnaire_draft", False),
        ("invoice_coding", False),
    ]
    assert theirs[0]["subject"] == ["Birch Association 2", "2025-01"]
    assert theirs[1]["agent"]["name"] == "Birch Agent"
    set_company(company.id)


@pytest.mark.django_db
def test_a_drafted_report_names_its_proposals_agent(
    office: Office, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=C1-2: a drafted report is shown with the agent that
    proposed its packet, and a month with no proposal with the company's
    agent of the runner's name: neither is taken for the other;
    fails_when=a draft with a proposal names the company's agent of the
    runner's name where another agent proposed it, or a month with no
    proposal names the agent of another draft's proposal, in the list or
    in a run;
    no_claim=the second agent is made by the admin, and the runner goes by
    its name for one month, so that a proposal exists that the agent of
    the runner's name did not make; no runner of the product goes by two
    names.
    """
    world = office.world
    client = world.client("accountant")
    set_company(office.company_id)
    for month in ("2025-02", "2025-03"):
        close(office.admin, office.association_id, month)
    # January, drafted by the runner under its own name: it makes the
    # company's "Board report agent".
    draft_reports(
        office.company_id, [(office.association_id, "2025-01")], StandInReportModel()
    )
    # February, drafted while the runner goes by another agent's name: its
    # packet is proposed by that agent.
    second = executed("create_agent", {"name": "Second report agent"}, world.admin)
    with monkeypatch.context() as renamed:
        renamed.setattr(report_runner, "AGENT_NAME", "Second report agent")
        draft_reports(
            office.company_id,
            [(office.association_id, "2025-02")],
            StandInReportModel(),
        )
    # March needs a person: it has no proposal.
    draft_reports(
        office.company_id,
        [(office.association_id, "2025-03")],
        ScriptedReportModel(report_support.no_draft("too_large")),
    )
    expected = {
        "2025-01": _agent(REPORT_AGENT),
        "2025-02": {"id": second["agent_id"], "name": "Second report agent"},
        "2025-03": _agent(REPORT_AGENT),
    }
    assert _report_draft(office, "2025-02").proposal_id is not None
    assert _report_draft(office, "2025-03").proposal_id is None
    run_ids = {month: _report_run(office, month) for month in expected}
    listed = {item["id"]: item["agent"] for item in _listed(client)["items"]}
    for month, agent in expected.items():
        assert listed[run_ids[month]] == agent, month
        assert _run(client, run_ids[month])["agent"] == agent, month


# --- C1-3 ----------------------------------------------------------------------------


@pytest.mark.django_db
def test_the_list_is_paged_with_one_cursor_across_the_kinds(
    inbox: Inbox, desk: Desk, office: Office
) -> None:
    """protects=C1-3: a person who pages through the runs meets every run
    once, in the order of the whole list, whichever agent each page's last
    run was of, and the page costs the same however many runs it holds;
    fails_when=a run is lost or repeated at a page boundary between two
    kinds, a page is in another order than the unpaged list, `next_cursor`
    is null before the last page or set on it, or the list asks the
    database more often for a page of six runs of each kind than for one
    of two of each;
    no_claim=thirty-nine runs: thirty-six made in turn by the three
    runners and as the fourth logs a reading, the fifth a drafted reply
    and the sixth a question it read, so that the kinds alternate, and the fixture's three; the number of
    queries is compared for two pages and is not held to a figure.
    """
    company_id = inbox.company_id
    world = inbox.world
    client = world.client("accountant")
    months = [f"2025-0{number}" for number in range(1, 7)]
    for month in months[1:]:
        close(office.admin, office.association_id, month)
    # The fourth kind's ground: a rule in force, a round, and a home for
    # each of the six photographs that are read below.
    record_rule(world, LAWN)
    walked = start_round(world, "2025-03-12")
    homes = [world.fresh_unit() for _ in months]
    # The fifth kind's: the company's agent of the runner's name, at a
    # desk where an owner's email is taken in and its draft logged.
    reply_desk = build_reply_desk(world)
    # The sixth kind's: an owner signed in to the portal, who asks.
    question_desk = build_assistant_desk(world)
    made: list[str] = []
    for round_, month in enumerate(months):
        email_id = inbox.take_in(number=f"GW-P{round_}")
        code_emails(company_id, [email_id], StandInInvoiceModel())
        questionnaire_id = desk.take_in([RESERVE_CASH])
        draft_questionnaires(
            company_id, [questionnaire_id], StandInQuestionnaireModel()
        )
        draft_reports(
            company_id, [(office.association_id, month)], StandInReportModel()
        )
        # A photograph's reading that was handed to a person, logged as its
        # runner logs one.
        photograph_id = added(
            system(world), walked, homes[round_], png(tail=str(round_).encode())
        )
        reading_id = log_reading(world, photograph_id, "declined")
        # A drafted reply to an owner's email that needs a person, logged
        # as its runner logs one.
        stopped_reply = reply_desk.stopped()
        # A question that needs a person, logged as its runner logs one.
        stopped_question = question_desk.stopped()
        made += [
            f"invoice-coding:{InvoiceCoding.objects.get(email_id=email_id).id}",
            _answers_run(questionnaire_id),
            _report_run(office, month),
            f"photograph-reading:{reading_id}",
            stopped_reply.run_id,
            stopped_question.run_id,
        ]

    whole = _listed(client, limit=200)
    assert whole["next_cursor"] is None
    everything = [item["id"] for item in whole["items"]]
    # The thirty-six in the opposite of the order they were made in, then the
    # fixture's three.
    assert everything[:36] == made[::-1]
    assert len(everything) == len(set(everything)) == 39
    assert [item["kind"] for item in whole["items"][:12]] == [
        "assistant_reading",
        "owner_reply_draft",
        "photograph_reading",
        "board_report_draft",
        "questionnaire_draft",
        "invoice_coding",
    ] * 2

    # Two to a page: every boundary but the last falls between two kinds.
    seen: list[str] = []
    cursors: list[str | None] = []
    cursor = None
    while len(cursors) < 21:
        query: dict[str, Any] = {"limit": 2}
        if cursor is not None:
            query["cursor"] = cursor
        page = _listed(client, **query)
        seen += [item["id"] for item in page["items"]]
        cursor = page["next_cursor"]
        cursors.append(cursor)
        if cursor is None:
            break
    assert seen == everything
    # Twenty pages, the last of one run; null on the last and on no
    # other.
    assert len(cursors) == 20
    assert cursors[-1] is None and None not in cursors[:-1]
    # A page that ends with the list's last run has no cursor either, and
    # one that ends a run before it has.
    assert _listed(client, limit=39)["next_cursor"] is None
    assert _listed(client, limit=38)["next_cursor"] is not None
    for size in (1, 3, 5, 7, 20):
        paged: list[str] = []
        cursor = None
        for _ in range(40):
            query = {"limit": size}
            if cursor is not None:
                query["cursor"] = cursor
            page = _listed(client, **query)
            assert len(page["items"]) <= size
            paged += [item["id"] for item in page["items"]]
            cursor = page["next_cursor"]
            if cursor is None:
                break
        assert paged == everything, size
    for refused in ({"limit": 0}, {"limit": 201}, {"cursor": "not-a-cursor"}):
        assert client.get(LIST, refused).status_code == 422, refused

    # The same number of queries for two runs of each kind as for six.
    def asked(limit: int) -> tuple[Counter[str], int]:
        with CaptureQueriesContext(connection) as captured:
            page = _listed(client, limit=limit)
        return (
            Counter(item["kind"] for item in page["items"]),
            len(captured.captured_queries),
        )

    two_of_each, few = asked(12)
    six_of_each, many = asked(36)
    # Of every kind but the last two: this world holds six runs of each of the
    # first six.
    assert two_of_each == dict.fromkeys(RUN_KINDS[:6], 2)
    assert six_of_each == dict.fromkeys(RUN_KINDS[:6], 6)
    assert few == many


# --- C1-4 ----------------------------------------------------------------------------


@pytest.mark.django_db
def test_a_questionnaire_drafts_run_shows_what_the_record_holds(desk: Desk) -> None:
    """protects=C1-4 and rule 3: the run of a questionnaire's draft says
    what set it off, how many questions were read, the month of the
    figures, how many answers stand under each label and how many were set
    aside, what a person decided, and who finalized, from the record
    alone;
    fails_when=a step is missing, added or out of order, a pending
    proposal is shown as done, a rejected one as done or as waiting, an
    answer that was set aside is counted as not found, a draft that needs
    a person shows a proposal's steps, who finalized is another than the
    questionnaire's own endpoint names, or a step holds a word of a
    question or of an answer;
    no_claim=a scripted model; the steps are worked out from the record
    and are not a log of what a model did, which is not stored.
    """
    world = desk.world
    ids = questionnaires_in_every_state(desk)
    client = world.client("manager")
    set_company(desk.company_id)
    manager, accountant = world.emails["manager"], world.emails["accountant"]

    def proposal_of(state: str) -> UUID | None:
        return _answers_draft(ids[state]).proposal_id

    read = [
        _step("read_questions", 2, "done"),
        _step("read_figures", "2025-01", "done"),
    ]
    answered = [*read, _step("draft_answers", [1, 0, 1, 0], "done")]
    handed = [*read, _step("draft_questionnaire", QUESTIONS_TOO_LARGE, "flagged")]
    expected: dict[str, list[dict[str, Any]]] = {
        "pending": [*answered, _step("propose_answers", None, "waiting")],
        "approved": [
            *answered,
            _step(
                "propose_answers", [manager, _decided(proposal_of("approved"))], "done"
            ),
            _step("finalize_answers", [manager, _finalized(ids["approved"])], "done"),
        ],
        "rejected": [
            *answered,
            _step(
                "propose_answers",
                [accountant, _decided(proposal_of("rejected"))],
                "flagged",
            ),
        ],
        "changed": [
            *answered,
            _step(
                "propose_answers",
                [manager, _decided(proposal_of("changed"))],
                "flagged",
            ),
            _step("finalize_answers", [manager, _finalized(ids["changed"])], "done"),
        ],
        "past": [
            *answered,
            _step("propose_answers", None, "waiting"),
            _step(
                "finalize_answers",
                [world.emails["admin"], _finalized(ids["past"])],
                "done",
            ),
        ],
        "too_large": handed,
        "handed": [
            *handed,
            _step("finalize_answers", [manager, _finalized(ids["handed"])], "done"),
        ],
        # No staff member finalized: the actor's type stands for the email.
        "by_system": [
            *handed,
            _step("finalize_answers", ["system", _finalized(ids["by_system"])], "done"),
        ],
        # Four questions: one answer of each label stands, and the fourth
        # was set aside. It is not one more answer that found nothing.
        "set_aside": [
            _step("read_questions", 4, "done"),
            _step("read_figures", "2025-01", "done"),
            _step("draft_answers", [1, 1, 1, 1], "flagged"),
            _step("propose_answers", None, "waiting"),
        ],
        "fixture": [
            *read,
            _step("draft_questionnaire", "the model declined to answer", "flagged"),
            _step(
                "finalize_answers",
                [world.company.admin_email, _finalized(ids["fixture"])],
                "done",
            ),
        ],
    }
    assert set(expected) == set(ids) == set(QUESTIONNAIRE_OUTCOMES)
    for state, steps in expected.items():
        shown = _run(client, _answers_run(ids[state]))
        assert shown["steps"] == steps, state
        assert shown["outcome"] == QUESTIONNAIRE_OUTCOMES[state], state
        assert shown["kind"] == "questionnaire_draft"
        # Who finalized is who the questionnaire's own endpoint says.
        detail = client.get(f"{QUESTIONNAIRES}/{ids[state]}").json()
        sheet = detail["answer_sheet"]
        finalize = [
            step for step in shown["steps"] if step["task"] == "finalize_answers"
        ]
        if sheet is None:
            assert finalize == [], state
        else:
            by = sheet["finalized_by"]
            assert [step["result"] for step in finalize] == [
                [by["label"] or by["type"], sheet["finalized_at"][:10]]
            ], state
        # No step holds a word of a question or of an answer.
        for word in (*NOT_IN_A_STEP, PLACEHOLDER_ANSWER):
            assert word not in str(shown["steps"]), (state, word)
        set_company(desk.company_id)

    # The whole run of a draft that waits, but for its trail.
    draft = _answers_draft(ids["pending"])
    pending = _run(client, _answers_run(ids["pending"]))
    assert {name: pending[name] for name in pending if name != "trail"} == {
        "id": f"questionnaire-draft:{draft.id}",
        "kind": "questionnaire_draft",
        "agent": _agent(LENDER_AGENT),
        "outcome": "drafted",
        "trigger": {
            "kind": "lender_questionnaire",
            "lender_name": LENDER,
            "received_date": "2025-02-10",
            "association": {
                "id": str(desk.association_id),
                "name": _name(desk.association_id),
            },
            "unit": {"id": str(desk.unit_ids[0]), "label": "101"},
        },
        "model": "scripted",
        "prompt_version": draft.prompt_version,
        "started_at": iso_utc(draft.created_at),
        "steps": expected["pending"],
    }
    assert draft.prompt_version
    # The questions and the answers are in the proposal the steps count.
    stored = _proposal(draft.proposal_id).payload
    assert [one["answer"] for one in stored["answers"]] == [
        SENTENCE,
        "Nothing given answers this question.",
    ]
    # The home of the draft with an answer set aside is the second.
    aside = _run(client, _answers_run(ids["set_aside"]))
    assert aside["trigger"]["unit"] == {"id": str(desk.unit_ids[1]), "label": "102"}
    set_company(desk.company_id)
    aside_draft = _answers_draft(ids["set_aside"])
    assert aside_draft.unusable == [{"question": 4, "rule": "uncited_value"}]
    labels = [
        one["label"] for one in _proposal(aside_draft.proposal_id).payload["answers"]
    ]
    # In the proposal the answer that was set aside stands as `not_found`.
    assert labels == ["supported", "needs_confirmation", "not_found", "not_found"]
    # The fixture's run names the fixture's own agent and association.
    fixture = _run(client, _answers_run(ids["fixture"]))
    assert fixture["agent"] == {
        "id": str(world.company.agent_id),
        "name": "Alder Agent",
    }
    assert fixture["trigger"]["association"]["name"] == "Alder Association 2"
    assert fixture["trigger"]["unit"]["label"] == "201"
    assert (fixture["model"], fixture["trail"]) == ("stand-in", [])


# --- C1-5 ----------------------------------------------------------------------------


@pytest.mark.django_db
def test_a_drafted_reports_run_shows_what_the_record_holds(office: Office) -> None:
    """protects=C1-5 and rule 3: the run of a drafted report says which
    month set it off, which statements the report holds, in the report's
    order, and what a person decided of its packet, from the record alone;
    fails_when=a step is missing, added or out of order, the kinds of
    `write_report` are not the stored statements' kinds in their order, a
    pending proposal is shown as done, a rejected one as done or as
    waiting, or a month that needs a person shows a report's steps;
    no_claim=the stand-in model and one scripted reply; a packet a person
    made with a changed report is no step, by the spec's known limits.
    """
    world = office.world
    months = reports_in_every_state(office)
    client = world.client("accountant")
    set_company(office.company_id)
    kinds = ["cash", "result", "over_budget", "over_budget", "owners", "bills_waiting"]
    january = _report_draft(office, months["pending"])
    assert [one["kind"] for one in january.statements] == kinds
    agent = _agent(REPORT_AGENT)

    def written(month: str) -> list[dict[str, Any]]:
        """The two steps a drafted month begins with: its own kinds."""
        stored = [one["kind"] for one in _report_draft(office, month).statements]
        assert stored and stored[0] == "cash"
        return [
            _step("read_figures", month, "done"),
            _step("write_report", stored, "done"),
        ]

    pending = _run(client, _report_run(office, months["pending"]))
    assert {name: pending[name] for name in pending if name != "trail"} == {
        "id": f"board-report-draft:{january.id}",
        "kind": "board_report_draft",
        "agent": agent,
        "outcome": "pending",
        "trigger": {
            "kind": "closed_month",
            "association": {
                "id": str(office.association_id),
                "name": _name(office.association_id),
            },
            "period": "2025-01",
        },
        "model": "stand-in",
        "prompt_version": "stand-in",
        "started_at": iso_utc(january.created_at),
        "steps": [
            _step("read_figures", "2025-01", "done"),
            _step("write_report", kinds, "done"),
            _step("propose_packet", None, "waiting"),
        ],
    }

    set_company(office.company_id)
    approved = _run(client, _report_run(office, months["approved"]))
    assert approved["outcome"] == "approved"
    assert approved["steps"] == [
        *written(months["approved"]),
        _step(
            "propose_packet",
            [
                world.emails["manager"],
                _decided(_report_draft(office, months["approved"]).proposal_id),
            ],
            "done",
        ),
    ]

    rejected = _run(client, _report_run(office, months["rejected"]))
    assert rejected["outcome"] == "rejected"
    assert rejected["steps"] == [
        *written(months["rejected"]),
        _step(
            "propose_packet",
            [
                world.emails["accountant"],
                _decided(_report_draft(office, months["rejected"]).proposal_id),
            ],
            "flagged",
        ),
    ]

    handed = _run(client, _report_run(office, months["needs_person"]))
    assert {
        name: handed[name] for name in ("agent", "outcome", "trigger", "model")
    } == {
        # No proposal: the company's agent of the runner's name.
        "agent": agent,
        "outcome": "needs_person",
        "trigger": {
            "kind": "closed_month",
            "association": pending["trigger"]["association"],
            "period": "2025-04",
        },
        "model": "scripted",
    }
    assert handed["steps"] == [
        _step("read_figures", "2025-04", "done"),
        _step("draft_report", MONTH_TOO_LARGE, "flagged"),
    ]
    # A statement's text is no step's: the kinds are names, and no more.
    for shown in (pending, approved, rejected):
        for statement in january.statements:
            assert statement["text"] not in str(shown["steps"])


# --- C1-6 ----------------------------------------------------------------------------


def _trail(client: ApiClient, run_id: str) -> list[tuple[str, str, str]]:
    """A run's trail as (who, command, outcome), in the order given."""
    trail = _run(client, run_id)["trail"]
    for entry in trail:
        assert set(entry) == {"occurred_at", "actor_label", "command_name", "outcome"}
    assert [entry["occurred_at"] for entry in trail] == sorted(
        entry["occurred_at"] for entry in trail
    )
    return [
        (entry["actor_label"], entry["command_name"], entry["outcome"])
        for entry in trail
    ]


def _with_key(world: World, key: str) -> None:
    """A command of the admin's under an idempotency key of the test's
    choosing: it leaves an audit entry that holds the key."""
    outcome = run_command(
        "create_person", {"full_name": f"Person {world.number()}"}, world.admin, key
    )
    assert outcome.outcome == "executed"
    assert AuditEntry.objects.filter(idempotency_key=key).count() == 1


def _in_the_audit_log(client: ApiClient, proposal_id: UUID | None) -> list[Any]:
    """The audit log's own entries that name a proposal, oldest first, as
    (when, command, who)."""
    listed = client.get("/api/audit", {"limit": 200}).json()["items"]
    return sorted(
        (entry["occurred_at"], entry["command_name"], entry["actor_label"])
        for entry in listed
        if entry["proposal_id"] == str(proposal_id)
    )


@pytest.mark.django_db
def test_a_new_kinds_trail_holds_its_runners_entries_and_its_proposals(
    desk: Desk, office: Office
) -> None:
    """protects=C1-6: under a run of either new kind a person reads every
    command that was part of it, oldest first, each once, with who called
    it: the agent's proposal, the logging of the draft, and what was done
    with the proposal;
    fails_when=the proposal's or the logging's entry is missing from a run
    its runner made, an entry is listed twice, the entries of a second
    questionnaire or of a second month are listed, an entry whose key only
    begins with one of the run's two keys is listed, a run that needs a
    person lists more than its logging, or an actor has another label than
    the audit log gives it;
    no_claim=the stand-in model and two scripted replies; every entry of
    one test has the same time, so the order here is the order of the ids;
    a person's own finalizing and a packet made by hand name neither a key
    nor the proposal and are in no trail, by the spec's known limits.
    """
    world = desk.world
    client = world.client("read_only")
    set_company(desk.company_id)
    manager, accountant = world.emails["manager"], world.emails["accountant"]

    # --- The lender questionnaire agent's.
    first = desk.take_in([RESERVE_CASH])
    second = desk.take_in([RESERVE_CASH])
    large = desk.take_in([RESERVE_CASH])
    draft_questionnaires(desk.company_id, [first, second], StandInQuestionnaireModel())
    draft_questionnaires(
        desk.company_id,
        [large],
        ScriptedQuestionnaireModel(lender_support.no_draft("too_large")),
    )
    proposal = (LENDER_AGENT, "finalize_lender_questionnaire", "proposed")
    logging = ("system", "log_questionnaire_draft", "executed")
    for questionnaire_id in (first, second):
        assert _trail(client, _answers_run(questionnaire_id)) == [proposal, logging]
    # A request too large to send: the logging alone.
    assert _trail(client, _answers_run(large)) == [logging]

    # An entry whose key only begins with one of the run's two keys, and
    # one whose key ends with it, are another command's.
    for key in (
        f"lender-agent:{first}0",
        f"lender-agent:{first}:again",
        f"lender-agent:log:{first}0",
        f"x-lender-agent:{first}",
        f"lender-agent:{str(first)[:-1]}",
    ):
        _with_key(world, key)
    assert _trail(client, _answers_run(first)) == [proposal, logging]

    executed(
        "approve_proposal",
        {"proposal_id": _proposal_id(desk, first)},
        world.actors["manager"],
    )
    executed(
        "reject_proposal",
        {"proposal_id": _proposal_id(desk, second)},
        world.actors["accountant"],
    )
    # Approved: the proposal, the logging, the finalizing by the staff
    # member who approved, and the approval. Each once: the first is found
    # both by its key and by the proposal it names.
    assert _trail(client, _answers_run(first)) == [
        proposal,
        logging,
        (manager, "finalize_lender_questionnaire", "executed"),
        (manager, "approve_proposal", "executed"),
    ]
    # The second questionnaire's entries are its own.
    assert _trail(client, _answers_run(second)) == [
        proposal,
        logging,
        (accountant, "reject_proposal", "executed"),
    ]
    assert _trail(client, _answers_run(large)) == [logging]
    # The labels are the audit log's own, for the entries that name the
    # proposal.
    shown = _run(client, _answers_run(first))["trail"]
    set_company(desk.company_id)
    first_proposal = _answers_draft(first).proposal_id
    assert _in_the_audit_log(client, first_proposal) == sorted(
        (entry["occurred_at"], entry["command_name"], entry["actor_label"])
        for entry in shown
        if entry["command_name"] != "log_questionnaire_draft"
    )
    assert len(_in_the_audit_log(client, first_proposal)) == 3

    # --- The board report agent's.
    set_company(office.company_id)
    for month in ("2025-02", "2025-03"):
        close(office.admin, office.association_id, month)
    draft_reports(
        office.company_id,
        [(office.association_id, "2025-01"), (office.association_id, "2025-02")],
        StandInReportModel(),
    )
    draft_reports(
        office.company_id,
        [(office.association_id, "2025-03")],
        ScriptedReportModel(report_support.no_draft("too_large")),
    )
    packet = (REPORT_AGENT, "make_board_packet", "proposed")
    logged = ("system", "log_board_report_draft", "executed")
    january, february = (
        _report_run(office, "2025-01"),
        _report_run(office, "2025-02"),
    )
    assert _trail(client, january) == [packet, logged]
    assert _trail(client, february) == [packet, logged]
    assert _trail(client, _report_run(office, "2025-03")) == [logged]

    association_id = office.association_id
    for key in (
        f"report-agent:{association_id}:2025-010",
        f"report-agent:{association_id}:2025-01:again",
        f"report-agent:log:{association_id}:2025-012",
        f"report-agent:{association_id}:2025-0",
        f"report-agent:{association_id}",
    ):
        _with_key(world, key)
    assert _trail(client, january) == [packet, logged]

    set_company(office.company_id)
    executed(
        "approve_proposal",
        {"proposal_id": str(_report_draft(office, "2025-01").proposal_id)},
        world.actors["manager"],
    )
    executed(
        "reject_proposal",
        {"proposal_id": str(_report_draft(office, "2025-02").proposal_id)},
        world.actors["accountant"],
    )
    assert _trail(client, january) == [
        packet,
        logged,
        (manager, "make_board_packet", "executed"),
        (manager, "approve_proposal", "executed"),
    ]
    # The second month's entries are its own.
    assert _trail(client, february) == [
        packet,
        logged,
        (accountant, "reject_proposal", "executed"),
    ]
    shown = _run(client, january)["trail"]
    set_company(office.company_id)
    january_proposal = _report_draft(office, "2025-01").proposal_id
    assert _in_the_audit_log(client, january_proposal) == sorted(
        (entry["occurred_at"], entry["command_name"], entry["actor_label"])
        for entry in shown
        if entry["command_name"] != "log_board_report_draft"
    )
    # The questionnaires' trails are as they were.
    assert _trail(client, _answers_run(second)) == [
        proposal,
        logging,
        (accountant, "reject_proposal", "executed"),
    ]


@pytest.mark.django_db
def test_a_refused_call_of_the_lender_agent_is_in_its_drafts_trail(desk: Desk) -> None:
    """protects=C1-6: where the action layer refused the agent's own call,
    a person reads that under the run: the refused call and then the
    logging. The refused call names no proposal, so it is found by the
    runner's key for the agent's call and by nothing else;
    fails_when=the agent's key is not among the keys a questionnaire
    draft's trail is read by, the refused call is listed twice or after
    the logging, the change of the level is listed with it, or the run
    shows a proposal's steps;
    no_claim=the refusal is brought about as the runner's own code meets
    it: a scripted model sets the command's level to `off` for the
    association while it answers, with a reply that answers every
    question, which is not asked for again. Another refusal, as of an
    agent that is no longer active, takes the same path and is not tried.
    """
    world = desk.world
    questionnaire_id = desk.take_in(QUESTIONS)
    other = desk.take_in(QUESTIONS, unit_id=str(desk.unit_ids[1]))
    level = {
        "association_id": str(desk.association_id),
        "command_name": "finalize_lender_questionnaire",
    }

    def switches_off(request: Any) -> Any:
        executed("set_autonomy_level", {**level, "level": "off"}, desk.admin)
        return _clean_reply()

    (done,) = draft_questionnaires(
        desk.company_id, [questionnaire_id], ScriptedQuestionnaireModel(switches_off)
    )
    assert (done.outcome, done.disposition, done.proposal_id) == (
        "needs_person",
        "blocked",
        None,
    )
    # A second questionnaire of the same home's association, drafted once
    # the level is `suggest` again: its entries are its own.
    executed("set_autonomy_level", {**level, "level": "suggest"}, desk.admin)
    draft_questionnaires(
        desk.company_id, [other], ScriptedQuestionnaireModel(_clean_reply())
    )

    client = world.client("read_only")
    shown = _run(client, _answers_run(questionnaire_id))
    assert shown["outcome"] == "needs_person"
    assert shown["steps"] == [
        _step("read_questions", 2, "done"),
        _step("read_figures", "2025-01", "done"),
        # How the agent's call ended is the reason the runner stored.
        _step("draft_questionnaire", "blocked_off", "flagged"),
    ]
    # Oldest first, each once: the call the action layer refused, and the
    # logging. Neither names a proposal: there is none.
    refused = (LENDER_AGENT, "finalize_lender_questionnaire", "blocked_off")
    logging = ("system", "log_questionnaire_draft", "executed")
    assert _trail(client, _answers_run(questionnaire_id)) == [refused, logging]
    assert _trail(client, _answers_run(other)) == [
        (LENDER_AGENT, "finalize_lender_questionnaire", "proposed"),
        logging,
    ]
    set_company(desk.company_id)
    entry = AuditEntry.objects.get(idempotency_key=f"lender-agent:{questionnaire_id}")
    assert (entry.outcome, entry.actor_type, entry.proposal_id) == (
        "blocked_off",
        "agent",
        None,
    )
    assert _answers_draft(questionnaire_id).proposal_id is None


@pytest.mark.django_db
def test_a_refused_call_of_the_board_report_agent_leaves_no_run(
    office: Office,
) -> None:
    """protects=C1-6, for the one case the board report agent's runner
    cannot leave: a month whose packet the action layer did not take as a
    proposal is rolled back whole, so no drafted report has a refused call
    of the agent in its trail; and the trail is still read by the key of
    the agent's call, matched whole, as the spec words it;
    fails_when=a level changed to `off` while the model writes leaves a
    draft, a run, or an audit entry under either of the runner's two keys;
    or an entry whose key is exactly the key of the agent's call for a
    month is left out of that month's trail;
    no_claim=the runner leaves an entry under the agent's key only
    together with the proposal it names, and a month that needs a person
    is one whose reply was no report, for which the agent is never called.
    So the second half writes such an entry by hand, as the admin, under
    the agent's key of a month that needs a person: no run of the runner
    does that.
    """
    world = office.world
    association_id = office.association_id
    agents_key = f"report-agent:{association_id}:2025-01"
    logs_key = f"report-agent:log:{association_id}:2025-01"

    def switches_off(request: Any) -> Any:
        office.set_level("off")
        return report_support.good(request)

    # What does happen: the run stops, and nothing of the month is kept.
    with pytest.raises(RunStopped, match="ended blocked_off"):
        draft_reports(
            office.company_id,
            [(association_id, "2025-01")],
            ScriptedReportModel(switches_off),
        )
    assert office.draft_of("2025-01") is None and office.proposals() == []
    assert not AuditEntry.objects.filter(
        idempotency_key__in=[agents_key, logs_key]
    ).exists()
    client = world.client("read_only")
    names = {
        tuple(item["subject"])
        for item in _listed(client)["items"]
        if item["kind"] == "board_report_draft"
    }
    # The fixture's own draft, and none of the office's.
    assert names == {("Alder Association 2", "2025-01")}

    # A month that needs a person, by the runner: the logging alone.
    set_company(office.company_id)
    office.set_level("suggest")
    draft_reports(
        office.company_id,
        [(association_id, "2025-01")],
        ScriptedReportModel(report_support.no_draft("too_large")),
    )
    run_id = _report_run(office, "2025-01")
    logged = ("system", "log_board_report_draft", "executed")
    assert _trail(client, run_id) == [logged]
    # An entry under exactly the key of the agent's call, written here by
    # hand: the trail is read by that key, so it is listed, after the
    # logging. One under another month's key is not.
    set_company(office.company_id)
    _with_key(world, agents_key)
    _with_key(world, f"report-agent:{association_id}:2025-02")
    assert _trail(client, run_id) == [
        logged,
        (world.emails["admin"], "create_person", "executed"),
    ]


@pytest.mark.django_db
def test_a_refused_call_of_the_invoice_agent_is_in_its_codings_trail(
    inbox: Inbox,
) -> None:
    """protects=the same for the invoice agent's runs, whose trail is read
    by the same function: a call of the agent that the action layer
    refused is under the run, before the logging, found by the runner's
    key for the agent's call;
    fails_when=the agent's key is not among the keys a coding's trail is
    read by, or the refused call is listed twice or after the logging;
    no_claim=the stand-in model, with the level of `record_vendor_invoice`
    at `off` for the association before the email is coded: the invoice
    runner codes the email all the same and hands it to a person.
    """
    executed(
        "set_autonomy_level",
        {
            "association_id": str(inbox.association_id),
            "command_name": "record_vendor_invoice",
            "level": "off",
        },
        inbox.admin,
    )
    email_id = inbox.take_in(number="GW-B")
    code_emails(inbox.company_id, [email_id], StandInInvoiceModel())
    coding = InvoiceCoding.objects.get(email_id=email_id)
    assert (coding.outcome, coding.disposition, coding.proposal_id) == (
        "needs_person",
        "blocked",
        None,
    )
    client = inbox.world.client("read_only")
    assert _trail(client, f"invoice-coding:{coding.id}") == [
        ("Invoice agent", "record_vendor_invoice", "blocked_off"),
        ("system", "log_invoice_coding", "executed"),
    ]
    set_company(inbox.company_id)
    entry = AuditEntry.objects.get(idempotency_key=f"invoice-agent:{email_id}")
    assert (entry.outcome, entry.proposal_id) == ("blocked_off", None)


# --- C1-7 ----------------------------------------------------------------------------


@pytest.mark.django_db
def test_a_runs_outcome_is_its_agents_own_state(desk: Desk, office: Office) -> None:
    """protects=C1-7, one rule in one place: what the agents page says
    came of a run is what the agent's own page says of the same draft;
    fails_when=for a draft in any state, the outcome of its run, in the
    list or on its own, differs from the status the questionnaire's
    endpoint gives its questionnaire, or from the status the drafted
    reports' endpoint gives the draft, with `needs_person` where that is
    null;
    no_claim=the states are those of the two tests above; the drafted
    reports' page words its states by a function of its own, which its
    own tests hold.
    """
    ids = questionnaires_in_every_state(desk)
    months = reports_in_every_state(office)
    client = desk.world.client("read_only")
    set_company(desk.company_id)
    listed = {item["id"]: item["outcome"] for item in _listed(client)["items"]}

    statuses = set()
    for state, questionnaire_id in ids.items():
        set_company(desk.company_id)
        run_id = _answers_run(questionnaire_id)
        own = client.get(f"{QUESTIONNAIRES}/{questionnaire_id}").json()["status"]
        assert own == QUESTIONNAIRE_OUTCOMES[state], state
        assert _run(client, run_id)["outcome"] == own, state
        assert listed[run_id] == own, state
        statuses.add(own)
    # Every status a drafted questionnaire can have, and never `new`.
    assert statuses == {"drafted", "needs_person", "finalized"}

    drafts = client.get(
        f"/api/associations/{office.association_id}/board-report-drafts"
    ).json()["items"]
    assert len(drafts) == 4
    by_month = {item["period"]["label"]: item for item in drafts}
    outcomes = {}
    for state, month in months.items():
        own = by_month[month]["status"] or "needs_person"
        run_id = f"board-report-draft:{by_month[month]['id']}"
        assert _run(client, run_id)["outcome"] == own, state
        assert listed[run_id] == own, state
        outcomes[state] = own
    assert outcomes == {
        "pending": "pending",
        "approved": "approved",
        "rejected": "rejected",
        "needs_person": "needs_person",
    }
    assert by_month[months["needs_person"]]["status"] is None

    # The rule itself, for every pair the record can hold.
    assert report_run_outcome("needs_person", None) == "needs_person"
    for status in ("pending", "approved", "rejected"):
        assert report_run_outcome("drafted", status) == status


# --- C1-8 ----------------------------------------------------------------------------


@pytest.mark.django_db
def test_who_may_read_the_new_kinds_and_that_reading_writes_nothing(
    desk: Desk, office: Office, api_client: ApiClient
) -> None:
    """protects=C1-8 and rule 1: nobody reads a run of a new kind without
    signing in, every staff role may, and the two endpoints read: no row
    and no audit entry is written by either;
    fails_when=either endpoint answers anything but 401 with no session or
    anything but 200 to one of the four roles for a run of a new kind, a
    request runs a statement that changes a row other than the session's
    or takes a lock, or a fenced table holds another row afterwards;
    no_claim=the runs of the two tests of the steps, in every state; the
    session's own row is the one thing a read may touch.
    """
    world = desk.world
    ids = questionnaires_in_every_state(desk)
    months = reports_in_every_state(office)
    set_company(desk.company_id)
    run_ids = [_answers_run(questionnaire_id) for questionnaire_id in ids.values()] + [
        _report_run(office, month) for month in months.values()
    ]
    assert len(run_ids) == 14

    assert api_client.get(LIST).status_code == 401
    assert api_client.get(LIST).json() == {"detail": "Unauthorized"}
    for run_id in run_ids:
        assert api_client.get(f"{LIST}/{run_id}").status_code == 401, run_id
    for role in ROLES:
        client = world.client(role)
        # The fourteen, and the fixture's coding and report.
        assert len(_listed(client)["items"]) == 16, role
        for run_id in run_ids:
            assert _run(client, run_id)["id"] == run_id, role

    client = world.client("admin")
    set_company(desk.company_id)
    counts = table_counts()
    rows = table_rows()
    entries = AuditEntry.objects.count()
    with CaptureQueriesContext(connection) as captured:
        _listed(client)
        _listed(client, limit=3)
        for run_id in run_ids:
            _run(client, run_id)
        assert client.get(f"{LIST}/questionnaire-draft:{uuid4()}").status_code == 404
        assert client.get(f"{LIST}/board-report-draft:{uuid4()}").status_code == 404
    statements = [query["sql"] for query in captured.captured_queries]
    changing = ("INSERT", "UPDATE", "DELETE", "TRUNCATE")
    written = [sql for sql in statements if sql.lstrip().upper().startswith(changing)]
    assert all("django_session" in sql for sql in written), written
    assert not any("FOR UPDATE" in sql or "FOR NO KEY" in sql for sql in statements)
    set_company(desk.company_id)
    assert table_counts() == counts
    assert table_rows() == rows
    assert AuditEntry.objects.count() == entries
    assert client.post(LIST, {}).status_code == 405
    assert client.post(f"{LIST}/{run_ids[0]}", {}).status_code == 405


# --- U5-6 of docs/specs/u5-rows-that-name-the-thing.md ---------------------------

# The seven names of a run of the list, `detail` among them.
RUN_NAMES = {"id", "kind", "agent", "subject", "outcome", "started_at", "detail"}


def _runs_with_their_detail(client: ApiClient, **query: Any) -> list[dict[str, Any]]:
    """The runs of one page of the list, each with its seven names."""
    response = client.get(LIST, query)
    assert response.status_code == 200, response.content
    body: dict[str, Any] = response.json()
    assert set(body) == {"items", "next_cursor"}
    for item in body["items"]:
        assert set(item) == RUN_NAMES
    items: list[dict[str, Any]] = body["items"]
    return items


def _last_with_a_result(run: dict[str, Any]) -> dict[str, Any] | None:
    """The last step of a run's own reading whose result is not null."""
    held = [step for step in run["steps"] if step["result"] is not None]
    return held[-1] if held else None


def _codings_in_every_state(inbox: Inbox) -> dict[str, UUID]:
    """An email whose coding has come to each state a coding can come to:
    it waits, it needs a person, it was approved by the accountant, and it
    was rejected by the manager. The stand-in codes them."""
    emails = {
        "proposed": inbox.take_in(number="GW-P"),
        "needs_person": inbox.take_in(number="GW-H", bill_to="Property Manager"),
        "approved": inbox.take_in(number="GW-A"),
        "rejected": inbox.take_in(number="GW-R"),
    }
    code_emails(inbox.company_id, list(emails.values()), StandInInvoiceModel())
    proposals = dict(InvoiceCoding.objects.values_list("email_id", "proposal_id"))
    executed(
        "approve_proposal",
        {"proposal_id": str(proposals[emails["approved"]])},
        inbox.world.actors["accountant"],
    )
    executed(
        "reject_proposal",
        {"proposal_id": str(proposals[emails["rejected"]])},
        inbox.world.actors["manager"],
    )
    return emails


def _coding_run(email_id: UUID) -> str:
    return f"invoice-coding:{InvoiceCoding.objects.get(email_id=email_id).id}"


@pytest.mark.django_db
def test_a_runs_detail_is_the_last_of_its_steps_that_holds_a_result(
    inbox: Inbox, desk: Desk, office: Office
) -> None:
    """protects=U5-6: the list of the agents' runs shows what waits in a
    run, or what it came to, and the cell can never say another thing than
    the run's own page: the detail is a step of that page;
    fails_when=for a run of any of the three kinds in any state it can
    have, the list's `detail` is not the last step of that run's own
    reading whose result is not null, with its task, its result and its
    state: as the first step, a step with no result, or the answers set
    aside counted among those that stand; a decided proposal whose record
    does not say who decided shows that step and not the one before it; or
    a run none of whose steps holds a result has a detail;
    no_claim=twenty runs: four codings, nine drafts of questionnaires,
    four drafted reports and the fixture's three, made by each agent's
    runner with its stand-in or a scripted model. No command leaves a run
    with no result in any step, so the one function is asked about rows
    that are not stored.
    """
    world = inbox.world
    company = world.company
    emails = _codings_in_every_state(inbox)
    questionnaires = questionnaires_in_every_state(desk)
    months = reports_in_every_state(office)
    client = world.client("read_only")
    set_company(company.id)
    manager, accountant = world.emails["manager"], world.emails["accountant"]
    codings = {state: _coding_run(email_id) for state, email_id in emails.items()}
    answers = {
        state: _answers_run(questionnaire_id)
        for state, questionnaire_id in questionnaires.items()
    }
    reports = {state: _report_run(office, month) for state, month in months.items()}
    fixtures = [
        _coding_run(company.email_id),
        f"board-report-draft:{company.board_report_draft_id}",
    ]

    runs = {item["id"]: item for item in _runs_with_their_detail(client)}

    every_run = [*codings.values(), *answers.values(), *reports.values(), *fixtures]
    assert len(every_run) == 20 and set(runs) == set(every_run)
    # Each run of the list holds the last step of its own reading that
    # holds a result, whole.
    for run_id in every_run:
        assert runs[run_id]["detail"] == _last_with_a_result(_run(client, run_id)), (
            run_id
        )
        assert runs[run_id]["detail"] is not None, run_id

    set_company(company.id)

    def decided(run_ids: dict[str, UUID], state: str) -> str:
        return _decided(InvoiceCoding.objects.get(email_id=run_ids[state]).proposal_id)

    # Written out, by the table of the spec. A run that waits: what was
    # drafted.
    assert runs[codings["proposed"]]["detail"] == _step(
        "read_invoice", ["GW-P", "2025-03-10", 125_000], "done"
    )
    assert runs[answers["pending"]]["detail"] == _step(
        "draft_answers", [1, 0, 1, 0], "done"
    )
    # One answer of each label stands, and one was set aside: it is the
    # fourth number, and is counted under no label.
    assert runs[answers["set_aside"]]["detail"] == _step(
        "draft_answers", [1, 1, 1, 1], "flagged"
    )
    assert runs[reports["pending"]]["detail"] == _step(
        "write_report",
        ["cash", "result", "over_budget", "over_budget", "owners", "bills_waiting"],
        "done",
    )
    # A run where the agent stopped: the reason.
    assert runs[codings["needs_person"]]["detail"] == _step(
        "code_invoice", "no association has the name on the Bill to line", "flagged"
    )
    assert runs[answers["too_large"]]["detail"] == _step(
        "draft_questionnaire", QUESTIONS_TOO_LARGE, "flagged"
    )
    assert runs[reports["needs_person"]]["detail"] == _step(
        "draft_report", MONTH_TOO_LARGE, "flagged"
    )
    assert runs[fixtures[0]]["detail"] == _step(
        "code_invoice", "no association is named", "flagged"
    )
    assert runs[fixtures[1]]["detail"] == _step(
        "draft_report", "The model refused to write this month's report.", "flagged"
    )
    # A run whose proposal was decided: who decided, and the UTC day.
    assert runs[codings["approved"]]["detail"] == _step(
        "propose_bill", [accountant, decided(emails, "approved")], "done"
    )
    assert runs[codings["rejected"]]["detail"] == _step(
        "propose_bill", [manager, decided(emails, "rejected")], "flagged"
    )
    assert runs[answers["rejected"]]["detail"] == _step(
        "propose_answers",
        [
            accountant,
            _decided(_answers_draft(questionnaires["rejected"]).proposal_id),
        ],
        "flagged",
    )
    assert runs[reports["approved"]]["detail"] == _step(
        "propose_packet",
        [manager, _decided(_report_draft(office, months["approved"]).proposal_id)],
        "done",
    )
    assert runs[reports["rejected"]]["detail"] == _step(
        "propose_packet",
        [accountant, _decided(_report_draft(office, months["rejected"]).proposal_id)],
        "flagged",
    )
    # A questionnaire that was finalized: who finalized, and the UTC day,
    # whatever became of its draft's proposal.
    for state, by in (
        ("approved", manager),
        ("changed", manager),
        ("past", company.admin_email),
        ("handed", manager),
        ("by_system", "system"),
        ("fixture", company.admin_email),
    ):
        assert runs[answers[state]]["detail"] == _step(
            "finalize_answers", [by, _finalized(questionnaires[state])], "done"
        ), state

    # A decided proposal whose record does not say who decided: the step
    # before it. The rejected coding's proposal loses its decider.
    undecided = _proposal(
        InvoiceCoding.objects.get(email_id=emails["rejected"]).proposal_id
    )
    assert Proposal.objects.filter(pk=undecided.id).update(decided_by_staff=None) == 1
    after = {item["id"]: item for item in _runs_with_their_detail(client)}
    assert after[codings["rejected"]]["detail"] == _step(
        "read_invoice", ["GW-R", "2025-03-10", 125_000], "done"
    )
    assert after[codings["rejected"]]["detail"] == _last_with_a_result(
        _run(client, codings["rejected"])
    )
    assert after[codings["rejected"]]["outcome"] == "rejected"

    # A run none of whose steps holds a result has no detail. No command
    # leaves such a run, so the one function is asked about a coding that
    # is not stored: of an email with no subject, with no proposal and no
    # reason.
    bare = InvoiceCoding(email=InboundEmail(subject=""), outcome="proposed")
    assert run_detail(bare, None, None, {}) is None
    # With a subject, the email is the one step that holds a result.
    named = InvoiceCoding(email=InboundEmail(subject="Invoice 7"), outcome="proposed")
    assert run_detail(named, None, None, {}) == _step("read_email", "Invoice 7", "done")


@pytest.mark.django_db
def test_the_list_with_its_details_reads_and_asks_as_often_for_twelve_as_for_three(
    inbox: Inbox, desk: Desk, office: Office, api_client: ApiClient
) -> None:
    """protects=U5-6, U5-12 and work rules 1 and 6: the list of the runs
    with what waits in each reads, and asks the database the same number
    of times with three runs as with twelve;
    fails_when=the list answers anything but 401 with no session or
    anything but 200 to one of the four roles, it accepts a POST, a
    request runs a statement that changes a row other than the session's
    or takes a lock, a fenced table holds another row afterwards, or a
    page of twelve runs sends a statement more than a page of three: as
    one statement for each run to read who decided its proposal or who
    finalized its questionnaire;
    no_claim=twelve runs made in four turns of a coding, a questionnaire's
    draft and a drafted report, each decided by a person, so that a page of
    three holds one of each kind; the two counts are made inside this test
    and compared with each other.
    """
    world = inbox.world
    company = world.company
    manager, accountant = world.actors["manager"], world.actors["accountant"]
    for month in ("2025-02", "2025-03", "2025-04"):
        close(office.admin, office.association_id, month)
    for turn, month in enumerate(("2025-01", "2025-02", "2025-03", "2025-04")):
        # A coding, approved by the accountant.
        email_id = inbox.take_in(number=f"GW-T{turn}")
        code_emails(inbox.company_id, [email_id], StandInInvoiceModel())
        coding = InvoiceCoding.objects.get(email_id=email_id)
        executed(
            "approve_proposal", {"proposal_id": str(coding.proposal_id)}, accountant
        )
        # A questionnaire's draft, approved and so finalized by the manager.
        questionnaire_id = desk.take_in(QUESTIONS)
        draft_questionnaires(
            desk.company_id,
            [questionnaire_id],
            ScriptedQuestionnaireModel(_clean_reply()),
        )
        executed(
            "approve_proposal",
            {"proposal_id": _proposal_id(desk, questionnaire_id)},
            manager,
        )
        # A drafted report, rejected by the accountant.
        draft_reports(
            office.company_id, [(office.association_id, month)], StandInReportModel()
        )
        executed(
            "reject_proposal",
            {"proposal_id": str(_report_draft(office, month).proposal_id)},
            accountant,
        )

    assert api_client.get(LIST).status_code == 401
    for role in ROLES:
        client = world.client(role)
        # The twelve, and the fixture's three.
        assert len(_runs_with_their_detail(client)) == 15, role
        assert client.post(LIST, {}).status_code == 405, role

    client = world.client("admin")
    set_company(company.id)
    counts = table_counts()
    rows = table_rows()
    entries = AuditEntry.objects.count()

    def asked(limit: int) -> tuple[list[str], list[dict[str, Any]]]:
        """The statements one page of that size runs, and its runs."""
        with CaptureQueriesContext(connection) as captured:
            items = _runs_with_their_detail(client, limit=limit)
        assert len(items) == limit
        return [entry["sql"] for entry in captured.captured_queries], items

    (of_three, three), (of_twelve, twelve) = asked(3), asked(12)
    assert len(of_three) == len(of_twelve)
    # A page of three holds one run of each kind, each with who decided.
    assert [(item["kind"], item["detail"]["task"]) for item in three] == [
        ("board_report_draft", "propose_packet"),
        ("questionnaire_draft", "finalize_answers"),
        ("invoice_coding", "propose_bill"),
    ]
    assert Counter(item["detail"]["task"] for item in twelve) == {
        "propose_packet": 4,
        "finalize_answers": 4,
        "propose_bill": 4,
    }
    assert {item["detail"]["result"][0] for item in twelve} == {
        world.emails["manager"],
        world.emails["accountant"],
    }
    # The staff members are read once for the page, whoever decided what.
    assert len([sql for sql in of_twelve if '"staff_user"."email"' in sql]) == len(
        [sql for sql in of_three if '"staff_user"."email"' in sql]
    )
    statements = [*of_three, *of_twelve]
    changing = ("INSERT", "UPDATE", "DELETE", "TRUNCATE")
    written = [sql for sql in statements if sql.lstrip().upper().startswith(changing)]
    assert all("django_session" in sql for sql in written), written
    assert not any("FOR UPDATE" in sql or "FOR NO KEY" in sql for sql in statements)
    set_company(company.id)
    assert table_counts() == counts
    assert table_rows() == rows
    assert AuditEntry.objects.count() == entries
