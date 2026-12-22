"""The Owner reply agent's runs on the Agents page
(docs/specs/m4-2-2-owner-reply-agent.md, "The Agents page"; acceptance
criterion 17, its server part; work rules 3, 4, 5, 6 and 7).

The runs gained a fifth kind, `owner_reply_draft`: one row of
`owner_reply_draft` is one run. Its subject is the email's subject and the
day it was received, its trigger the email with the association whose
sections were sent, and its steps say what the row and its proposal show
and nothing else. Its outcome is its email's status, by the one rule of
`correspondence/status.py`, and here it is held to what the email's own
reading answers, through everything a person can do with a draft.

The drafts are made as the runner logs them, through the commands, by
`owner_reply_runs_support.py`: no model is asked, and the runner itself is
held by its own tests. Both endpoints are read over HTTP, as the page
reads them.

Every test is rolled back. Every name, address and text is made up.
"""

import datetime
from collections import Counter
from typing import Any, get_args
from uuid import UUID, uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.models import Proposal
from actions.tests.world import World, build_world, table_counts, table_rows
from agents.api import (
    RUN_KINDS,
    AgentRunDetailOut,
    RunKind,
    RunOutcome,
    RunOwnerEmailTriggerOut,
    RunTask,
)
from agents.models import InvoiceCoding
from agents.tests.owner_reply_runs_support import (
    NO_ANSWER,
    NOT_IN_A_STEP,
    OPEN_POINT,
    POINT,
    Draft,
    ReplyDesk,
    build_reply_desk,
)
from audit.api import iso_utc
from audit.models import AuditEntry
from conftest import ApiClient, TwoCompanies, run_command
from correspondence.models import OwnerEmailHandling, OwnerReplyDraft
from correspondence.status import OWNER_EMAIL_STATUSES
from inspections.tests.readings_support import log_reading
from inspections.tests.support import LAWN, added, png, record_rule, start_round, system
from ledger.tests.books import run_sql
from tenancy.context import set_company

LIST = "/api/agent-runs"
EMAILS = "/api/owner-emails"
KIND = "owner_reply_draft"
AGENT = "Owner reply agent"
ASSOCIATION = "Alder Association 1"
# The day the test support's emails are received.
RECEIVED = "2025-03-10"
SUBJECT = "A question about the rules"
LIST_NAMES = {"id", "kind", "agent", "subject", "outcome", "started_at", "detail"}
DETAIL_NAMES = {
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
# What the agent's own two calls leave in a run's trail.
PROPOSED = (AGENT, "finalize_owner_reply", "proposed")
LOGGED = ("system", "log_owner_reply_draft", "executed")


def _listed(client: ApiClient, **query: Any) -> dict[str, Any]:
    response = client.get(LIST, query)
    assert response.status_code == 200, response.content
    body: dict[str, Any] = response.json()
    assert set(body) == {"items", "next_cursor"}
    for item in body["items"]:
        assert set(item) == LIST_NAMES, item
    return body


def _replies_listed(client: ApiClient) -> dict[str, dict[str, Any]]:
    """Every run of a drafted reply the list holds, by its id."""
    return {
        item["id"]: item
        for item in _listed(client, limit=200)["items"]
        if item["kind"] == KIND
    }


def _run(client: ApiClient, run_id: str) -> dict[str, Any]:
    response = client.get(f"{LIST}/{run_id}")
    assert response.status_code == 200, response.content
    body: dict[str, Any] = response.json()
    assert set(body) == DETAIL_NAMES
    return body


def _step(task: str, result: Any, state: str) -> dict[str, Any]:
    return {"task": task, "result": result, "state": state}


def _trail(client: ApiClient, run_id: str) -> list[tuple[str, str, str]]:
    """A run's trail as (who, command, outcome), in the order given, which
    must be the order of the entries' times."""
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


def _status(client: ApiClient, email_id: UUID) -> str:
    """An email's status, as its own reading answers it."""
    response = client.get(f"{EMAILS}/{email_id}")
    assert response.status_code == 200, response.content
    status: str = response.json()["status"]
    return status


def _decided_on(draft: Draft) -> str:
    """The UTC day a draft's proposal was decided, as the row holds it."""
    assert draft.proposal_id is not None
    decided_at = Proposal.objects.values_list("decided_at", flat=True).get(
        pk=draft.proposal_id
    )
    assert decided_at is not None
    return decided_at.astimezone(datetime.UTC).date().isoformat()


def _finished_on(email_id: UUID) -> str:
    """The UTC day a person finished an email, from the email's row of
    `owner_email_handling`."""
    created_at = OwnerEmailHandling.objects.values_list("created_at", flat=True).get(
        email_id=email_id
    )
    return created_at.astimezone(datetime.UTC).date().isoformat()


def _last_with_a_result(run: dict[str, Any]) -> dict[str, Any] | None:
    """The last step of a run's own reading whose result is not null."""
    held = [step for step in run["steps"] if step["result"] is not None]
    return held[-1] if held else None


# --- The names ----------------------------------------------------------------------


def test_the_fifth_kind_of_run_and_the_names_it_gained() -> None:
    """protects=work rule 3 and the spec's section The Agents page: a
    drafted reply to an owner's email is the fifth kind of run,
    with five tasks of its own, the statuses of a drafted email as what a
    run can come to, and a trigger that holds the email and the
    association;
    fails_when=`owner_reply_draft` is not the fifth of `RUN_KINDS` or not
    in `RunKind`; the five tasks are not five of a step's tasks one after another,
    in the spec's order; a status of an owner's email other than `new` is
    no outcome of a run, or `replied` is not the one outcome this kind
    brought; the trigger of an owner's email holds another name than the
    five written out here, as a sender's line would be; or a run's detail
    cannot hold that trigger;
    no_claim=the names are read, and no request is made; that the screens
    word each of them is held by the screens' tests. The sixth kind, a
    question the Homeowner assistant read
    (docs/specs/m4-3-homeowner-assistant.md), stands after it with its
    four tasks, its three outcomes and its trigger: those are
    `test_assistant_runs.py`'s. So is the seventh, with its own four, one
    and one, `test_architectural_runs.py`'s, and the eighth, with three
    tasks and a trigger, `test_sheet_runs.py`'s.
    """
    assert RUN_KINDS[4] == KIND
    assert len(RUN_KINDS) == 8
    assert get_args(RunKind) == RUN_KINDS
    tasks = get_args(RunTask)
    assert tasks[20:25] == (
        "read_documents",
        "read_account",
        "draft_reply",
        "propose_reply",
        "finalize_reply",
    )
    assert len(tasks) == len(set(tasks)) == 36
    outcomes = get_args(RunOutcome)
    # A run is a draft, so its email is never `new`.
    assert OWNER_EMAIL_STATUSES == (
        "new",
        "drafted",
        "needs_person",
        "replied",
        "set_aside",
    )
    assert set(OWNER_EMAIL_STATUSES[1:]) <= set(outcomes)
    assert "new" not in outcomes
    assert outcomes[13] == "replied"
    assert len(outcomes) == len(set(outcomes)) == 18
    assert list(RunOwnerEmailTriggerOut.model_fields) == [
        "kind",
        "email_id",
        "subject",
        "received_date",
        "association",
    ]
    assert get_args(RunOwnerEmailTriggerOut.model_fields["kind"].annotation) == (
        "owner_email",
    )
    shapes = get_args(AgentRunDetailOut.model_fields["trigger"].annotation)
    assert RunOwnerEmailTriggerOut in shapes
    assert len(shapes) == 8


# --- A run of each outcome ----------------------------------------------------------


def _left_out(place: int) -> dict[str, Any]:
    """A part of a reply that code left out, as the log holds it."""
    return {"part": place, "rule": "false_quotation", "point": POINT}


@pytest.mark.django_db
def test_a_run_of_each_outcome_with_its_steps_and_its_trail(world: World) -> None:
    """protects=acceptance criterion 17 and work rules 2, 3, 4 and 5: the
    Agents page lists a run for each email the Owner reply agent made a
    draft of; a run says which email it read, how many sections of which
    association and whose account's figures it was sent, how many answers
    were drafted, left out and left open or why there is no draft, what
    became of its proposal and what a person then did, from the row and
    its proposal alone; and what it came to is its email's status, by the
    one rule;
    fails_when=for a draft in any of the eleven states below the run's
    outcome, in the list or in its own reading, is not the status the
    email's own reading answers, or not the one written out here, as when
    it is taken from the draft's row or from its proposal alone; an
    item's id, kind, agent, subject, time or detail is another than the
    one written out; the subject is not the email's subject as stored and
    its received day; a step is missing, added or out of order;
    `read_documents` does not hold the row's count of sections and the
    name of the row's association; `read_account` does not hold the label
    of the home the row names, or holds one where the row names none,
    whatever home the proposal names; `draft_reply` does not hold the
    proposal's parts, the parts left out and the points left open as three
    counts, is not flagged where a part was left out, or for a draft that
    needs a person holds anything but the disposition; a pending proposal
    is shown as done, an approved one as waiting or flagged, a rejected
    one as done, or a decided one without who decided and on which day;
    `finalize_reply` does not say what the person did, who and on which
    day, or stands where no person finished the email; a step, an item or
    a trigger holds a word of a point, of an answer, of an open point, of
    the stored reason or of the email's text; the trigger is not the
    email with its subject, its day and the association; the list's
    detail is not the last step of the run's own reading that holds a
    result; or the trail lacks the agent's call or the log, lacks what
    was done with the proposal, or holds an entry of another email or one
    whose key only begins with a key of the run;
    no_claim=the drafts are logged as the runner logs them, with no
    model: nothing is said of what a model read. The steps are worked out
    from the record and are no log of what a model did, which is not
    stored. A person's own reply names neither a key of the run nor its
    proposal and is in no trail, as a questionnaire finalized with
    changes is in none.
    """
    company = world.company
    desk = build_reply_desk(world)
    manager, accountant = world.emails["manager"], world.emails["accountant"]
    home = desk.home_id

    runs: dict[str, Draft] = {}
    # A draft that waits: two answers, one part left out and one point
    # left open, for the home whose sheet was sent.
    runs["waits"] = desk.drafted(
        parts=[desk.a_section_part(), desk.a_figure_part()],
        unit_id=home,
        unusable=[_left_out(2)],
        left_open=[OPEN_POINT],
    )
    # Sections alone: the proposal names no home, and the row names the
    # home whose sheet was sent.
    runs["sections alone"] = desk.drafted(sheet_of=home, sections_sent=3)
    # An email with no subject.
    runs["no subject"] = desk.drafted(desk.email(subject=""))
    runs["as drafted"] = desk.drafted()
    desk.approve(runs["as drafted"], "manager")
    runs["with changes"] = desk.drafted()
    desk.with_changes(runs["with changes"], "accountant")
    runs["rejected"] = desk.drafted()
    desk.reject(runs["rejected"], "accountant")
    runs["drafted, then set aside"] = desk.drafted()
    desk.drafted_then_aside(runs["drafted, then set aside"], "manager")
    # Four that needed a person: a reply with no answer, one whose parts
    # all broke a rule and whose email a person then replied to, one the
    # model declined and a person then set aside, and an email that was
    # not sent.
    runs["stopped"] = desk.stopped(unit_id=home, left_open=[OPEN_POINT])
    runs["stopped, then replied"] = desk.stopped(
        disposition="nothing_usable",
        reason="no answer of the reply could be used",
        unusable=[_left_out(1)],
    )
    desk.reply_by_hand(runs["stopped, then replied"].email_id, "accountant")
    runs["stopped, then set aside"] = desk.stopped(
        disposition="refused", reason="the model declined to answer"
    )
    desk.aside(runs["stopped, then set aside"].email_id, "manager")
    runs["not sent"] = desk.stopped(
        disposition="tag_in_text",
        reason="the email holds a line that is never sent",
        sections_sent=0,
    )

    def decided(name: str, by: str, state: str) -> dict[str, Any]:
        return _step("propose_reply", [by, _decided_on(runs[name])], state)

    def finished(name: str, did: str, by: str) -> dict[str, Any]:
        return _step(
            "finalize_reply", [did, by, _finished_on(runs[name].email_id)], "done"
        )

    two_sections = _step("read_documents", [2, ASSOCIATION], "done")
    no_account = _step("read_account", None, "done")
    one_answer = _step("draft_reply", [1, 0, 0], "done")
    waiting = _step("propose_reply", None, "waiting")
    expected: dict[str, tuple[str, list[dict[str, Any]]]] = {
        "waits": (
            "drafted",
            [
                two_sections,
                _step("read_account", "101", "done"),
                _step("draft_reply", [2, 1, 1], "flagged"),
                waiting,
            ],
        ),
        "sections alone": (
            "drafted",
            [
                _step("read_documents", [3, ASSOCIATION], "done"),
                _step("read_account", "101", "done"),
                one_answer,
                waiting,
            ],
        ),
        "no subject": ("drafted", [two_sections, no_account, one_answer, waiting]),
        "as drafted": (
            "replied",
            [
                two_sections,
                no_account,
                one_answer,
                decided("as drafted", manager, "done"),
                finished("as drafted", "replied", manager),
            ],
        ),
        "with changes": (
            "replied",
            [
                two_sections,
                no_account,
                one_answer,
                decided("with changes", accountant, "flagged"),
                finished("with changes", "replied", accountant),
            ],
        ),
        "rejected": (
            "needs_person",
            [
                two_sections,
                no_account,
                one_answer,
                decided("rejected", accountant, "flagged"),
            ],
        ),
        "drafted, then set aside": (
            "set_aside",
            [
                two_sections,
                no_account,
                one_answer,
                decided("drafted, then set aside", manager, "flagged"),
                finished("drafted, then set aside", "set_aside", manager),
            ],
        ),
        "stopped": (
            "needs_person",
            [
                two_sections,
                _step("read_account", "101", "done"),
                _step("draft_reply", "nothing_to_cite", "flagged"),
            ],
        ),
        "stopped, then replied": (
            "replied",
            [
                two_sections,
                no_account,
                _step("draft_reply", "nothing_usable", "flagged"),
                finished("stopped, then replied", "replied", accountant),
            ],
        ),
        "stopped, then set aside": (
            "set_aside",
            [
                two_sections,
                no_account,
                _step("draft_reply", "refused", "flagged"),
                finished("stopped, then set aside", "set_aside", manager),
            ],
        ),
        "not sent": (
            "needs_person",
            [
                _step("read_documents", [0, ASSOCIATION], "done"),
                no_account,
                _step("draft_reply", "tag_in_text", "flagged"),
            ],
        ),
    }
    assert set(expected) == set(runs)
    rows = OwnerReplyDraft.objects.in_bulk([draft.draft_id for draft in runs.values()])
    of_agent = {"id": str(desk.agent.id), "name": AGENT}

    client = world.client("read_only")
    listed = _replies_listed(client)
    assert set(listed) == {draft.run_id for draft in runs.values()}
    # Newest first: in the opposite of the order the drafts were logged in.
    assert list(listed) == [draft.run_id for draft in runs.values()][::-1]
    came_to = set()
    for name, (outcome, steps) in expected.items():
        draft = runs[name]
        subject = "" if name == "no subject" else SUBJECT
        shown = _run(client, draft.run_id)
        # The email's status, by the one rule, as the email's own reading
        # answers it, in the list and in the run alike.
        assert _status(client, draft.email_id) == outcome, name
        assert shown["outcome"] == outcome, name
        assert shown["steps"] == steps, name
        assert listed[draft.run_id] == {
            "id": f"owner-reply-draft:{draft.draft_id}",
            "kind": "owner_reply_draft",
            "agent": of_agent,
            # The subject as stored, and the day the email was received.
            "subject": [subject, RECEIVED],
            "outcome": outcome,
            "started_at": iso_utc(rows[draft.draft_id].created_at),
            # What waits in it, or what it came to.
            "detail": _last_with_a_result(shown),
        }, name
        assert listed[draft.run_id]["detail"] is not None, name
        assert {
            held: shown[held] for held in shown if held not in ("steps", "trail")
        } == {
            "id": draft.run_id,
            "kind": "owner_reply_draft",
            "agent": of_agent,
            "outcome": outcome,
            "trigger": {
                "kind": "owner_email",
                "email_id": str(draft.email_id),
                # Null for an email with no subject, and not an empty text.
                "subject": subject or None,
                "received_date": RECEIVED,
                "association": {
                    "id": str(company.association_ids[0]),
                    "name": ASSOCIATION,
                },
            },
            "model": "scripted",
            "prompt_version": "v1",
            "started_at": iso_utc(rows[draft.draft_id].created_at),
        }, name
        came_to.add(outcome)
        set_company(company.id)
    # Every status a drafted email can have, and never `new`.
    assert came_to == {"drafted", "needs_person", "replied", "set_aside"}
    # Written out: what waits in a draft, why one stopped, and what a
    # person did.
    assert listed[runs["waits"].run_id]["detail"] == _step(
        "draft_reply", [2, 1, 1], "flagged"
    )
    assert listed[runs["stopped"].run_id]["detail"] == _step(
        "draft_reply", "nothing_to_cite", "flagged"
    )
    assert listed[runs["rejected"].run_id]["detail"]["task"] == "propose_reply"
    assert listed[runs["as drafted"].run_id]["detail"]["task"] == "finalize_reply"

    # No step, no item and no trigger holds a word of a point, of an
    # answer, of an open point, of the stored reason or of an email's
    # text.
    everything = str(listed) + "".join(
        str(_run(client, draft.run_id)) for draft in runs.values()
    )
    for word in (*NOT_IN_A_STEP, NO_ANSWER, "declined", "never sent", "be used"):
        assert word not in everything, word
    set_company(company.id)
    assert rows[runs["stopped"].draft_id].reason == NO_ANSWER
    assert rows[runs["waits"].draft_id].left_open == [OPEN_POINT]

    # The trails: the agent's call and the log, oldest first, and what
    # was done with the proposal. A person's own reply and a setting
    # aside name neither a key of the run nor its proposal.
    assert _trail(client, runs["waits"].run_id) == [PROPOSED, LOGGED]
    assert _trail(client, runs["as drafted"].run_id) == [
        PROPOSED,
        LOGGED,
        # An approval carries the reply out, as the person who approved.
        (manager, "finalize_owner_reply", "executed"),
        (manager, "approve_proposal", "executed"),
    ]
    for name, by in (
        ("with changes", accountant),
        ("rejected", accountant),
        ("drafted, then set aside", manager),
    ):
        assert _trail(client, runs[name].run_id) == [
            PROPOSED,
            LOGGED,
            (by, "reject_proposal", "executed"),
        ], name
    for name in ("stopped", "stopped, then replied", "stopped, then set aside"):
        assert _trail(client, runs[name].run_id) == [LOGGED], name
    # An entry whose key only begins with one of the run's two keys, or
    # ends with it, is another command's.
    set_company(company.id)
    email_id = runs["waits"].email_id
    for key in (
        f"owner-reply-agent:{email_id}0",
        f"owner-reply-agent:{email_id}:again",
        f"owner-reply-agent:log:{email_id}0",
        f"x-owner-reply-agent:{email_id}",
        f"owner-reply-agent:{str(email_id)[:-1]}",
    ):
        made = run_command(
            "create_person", {"full_name": f"Person {world.number()}"}, world.admin, key
        )
        assert made.outcome == "executed"
        assert AuditEntry.objects.filter(idempotency_key=key).count() == 1
    assert _trail(client, runs["waits"].run_id) == [PROPOSED, LOGGED]
    # An entry under exactly the key of the agent's call is the run's.
    set_company(company.id)
    stopped = runs["stopped"].email_id
    exact = run_command(
        "create_person",
        {"full_name": f"Person {world.number()}"},
        world.admin,
        f"owner-reply-agent:{stopped}",
    )
    assert exact.outcome == "executed"
    assert _trail(client, runs["stopped"].run_id) == [
        LOGGED,
        (world.emails["admin"], "create_person", "executed"),
    ]


# --- The fence, and what is no run --------------------------------------------------


@pytest.mark.django_db
def test_another_companys_run_is_not_read_and_only_a_runs_own_id_answers(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=acceptance criterion 17 and work rules 3 and 7: a company
    reads its own drafted replies alone, and a draft is a run under one
    id of one form;
    fails_when=a drafted reply of one company is listed or answered for
    the other; the id of a draft answers under another kind, written with
    an underscore, in upper case, with no id, with something after it,
    with its email's id or with its proposal's; the id of a row of another
    kind's table answers as a drafted reply; or a company's own run is
    lost with them;
    no_claim=the drafts are logged as the runner logs them; the ids of
    another shape that are tried are the ones written out below.
    """
    company = world.company
    desk = build_reply_desk(world)
    ours = desk.drafted()
    other = build_world(two_companies.b)
    their_desk = build_reply_desk(other)
    theirs = their_desk.stopped()
    as_other = other.client("read_only")
    set_company(company.id)
    client = world.client("manager")

    assert set(_replies_listed(client)) == {ours.run_id}
    assert set(_replies_listed(as_other)) == {theirs.run_id}
    assert _run(client, ours.run_id)["outcome"] == "drafted"
    assert _run(as_other, theirs.run_id)["outcome"] == "needs_person"
    assert client.get(f"{LIST}/{theirs.run_id}").status_code == 404
    assert as_other.get(f"{LIST}/{ours.run_id}").status_code == 404
    assert as_other.get(f"{LIST}/{ours.run_id}").json() == {"detail": "not found"}

    # One run has one id. Everything else answers 404.
    set_company(company.id)
    coding_id = InvoiceCoding.objects.values_list("id", flat=True).get(
        email_id=company.email_id
    )
    assert _run(client, f"invoice-coding:{coding_id}")["kind"] == "invoice_coding"
    draft_id = ours.draft_id
    for not_a_run in (
        f"owner_reply_draft:{draft_id}",
        f"Owner-Reply-Draft:{draft_id}",
        f"owner-reply-draft:{str(draft_id).upper()}",
        f"owner-reply-draft:{ours.email_id}",
        f"owner-reply-draft:{ours.proposal_id}",
        f"owner-reply-draft:{coding_id}",
        f"owner-reply-draft:{uuid4()}",
        f"invoice-coding:{draft_id}",
        f"questionnaire-draft:{draft_id}",
        f"board-report-draft:{draft_id}",
        f"photograph-reading:{draft_id}",
        f"owner-reply-draft:{draft_id}:",
        f"owner-reply:{draft_id}",
        "owner-reply-draft:",
        "owner-reply-draft",
        str(draft_id),
    ):
        response = client.get(f"{LIST}/{not_a_run}")
        assert response.status_code == 404, not_a_run
        assert response.json() == {"detail": "not found"}
    assert _run(client, ours.run_id)["trigger"]["email_id"] == str(ours.email_id)


# --- The list with every kind of run ------------------------------------------------


@pytest.mark.django_db
def test_the_list_holds_a_run_of_every_kind_newest_first(world: World) -> None:
    """protects=acceptance criterion 17 and work rule 3: the Agents page
    lists what every agent did, a drafted reply among the runs of the four
    kinds before it, newest first whichever agent it was;
    fails_when=a drafted reply is left out of the list or a kind before it
    is; the runs stand kind by kind and not by their times; or the kinds
    the list holds are others than the five before the last of
    `RUN_KINDS`;
    no_claim=six runs: the fixture's three, a photograph's reading and two
    drafted replies logged as their runners log them, the reading between
    the two replies; what each kind's run holds is its own tests'.
    """
    company = world.company
    desk = build_reply_desk(world)
    first = desk.stopped()
    record_rule(world, LAWN)
    walked = start_round(world, "2025-03-12")
    reading_id = log_reading(
        world, added(system(world), walked, world.fresh_unit(), png()), "declined"
    )
    second = desk.drafted()
    client = world.client("accountant")

    items = _listed(client)["items"]
    assert [item["id"] for item in items[:3]] == [
        second.run_id,
        f"photograph-reading:{reading_id}",
        first.run_id,
    ]
    assert [(item["kind"], item["outcome"]) for item in items] == [
        ("owner_reply_draft", "drafted"),
        ("photograph_reading", "needs_person"),
        ("owner_reply_draft", "needs_person"),
        ("board_report_draft", "needs_person"),
        ("questionnaire_draft", "finalized"),
        ("invoice_coding", "needs_person"),
    ]
    started = [item["started_at"] for item in items]
    assert started == sorted(started, reverse=True)
    # This world holds a run of each of the first five kinds; the sixth is a
    # question the Homeowner assistant read, the seventh a request to change
    # a home and the eighth an association's documents, and
    # `test_assistant_runs.py`, `test_architectural_runs.py` and
    # `test_sheet_runs.py` give their worlds one.
    assert {item["kind"] for item in items} == set(RUN_KINDS[:5])
    # Two to a page: every run once, in the order of the whole list.
    seen: list[str] = []
    cursor = None
    for _ in range(4):
        query: dict[str, Any] = {"limit": 2}
        if cursor is not None:
            query["cursor"] = cursor
        page = _listed(client, **query)
        seen += [item["id"] for item in page["items"]]
        cursor = page["next_cursor"]
        if cursor is None:
            break
    assert seen == [item["id"] for item in items]
    set_company(company.id)


def _an_older_draft(desk: ReplyDesk, written_at: str) -> str:
    """A draft that needs a person, written around the commands with a
    time of its own, older than every row a fixture makes: the table
    takes no update, so a test that needs an older run writes its row by
    raw SQL, as the app role, inside the company's fence. Returns the
    run's id."""
    email_id = desk.email()
    ((draft_id,),) = run_sql(
        "INSERT INTO owner_reply_draft (company_id, created_at, email_id, "
        "agent_id, association_id, sections_sent, outcome, disposition, reason, "
        "unusable, left_open, model, prompt_version, input_tokens, output_tokens, "
        "cache_read_tokens, cache_write_tokens) "
        "VALUES (%s, %s, %s, %s, %s, 2, 'needs_person', 'nothing_to_cite', "
        "'the reply held no answer', '[]'::jsonb, '[]'::jsonb, 'scripted', 'v1', "
        "0, 0, 0, 0) RETURNING id",
        [
            desk.company.id,
            written_at,
            email_id,
            desk.agent.id,
            desk.association_id,
        ],
    )
    return f"owner-reply-draft:{draft_id}"


@pytest.mark.django_db
def test_the_pages_where_only_drafted_replies_are_left_are_still_reached(
    world: World,
) -> None:
    """protects=acceptance criterion 17 and the list's one cursor: a
    person who pages through the runs reaches every drafted reply, also
    where nothing but drafted replies is left after a page;
    fails_when=a page that drafted replies alone fill, with more of them
    left and no run of another kind after it, has no cursor, as when the
    drafts' own table is not asked whether it holds more; or a drafted
    reply stands in the list by anything but the time its row was
    written;
    no_claim=three drafts written by raw SQL with times of the year 2020,
    older than the fixture's three runs, which are the oldest a command
    can leave; one draft logged as the runner logs one, the newest. No
    command writes a draft with a time of its own.
    """
    desk = build_reply_desk(world)
    older = [_an_older_draft(desk, f"2020-01-0{day}T00:00:00Z") for day in (3, 2, 1)]
    newest = desk.stopped().run_id
    client = world.client("read_only")
    everything = [item["id"] for item in _listed(client)["items"]]
    assert len(everything) == 7
    assert everything[0] == newest
    # After the fixture's three, which are of the three oldest kinds.
    assert everything[-3:] == older
    for limit, pages in ((1, 7), (2, 4), (3, 3)):
        seen: list[str] = []
        cursors: list[str | None] = []
        cursor = None
        for _ in range(9):
            query: dict[str, Any] = {"limit": limit}
            if cursor is not None:
                query["cursor"] = cursor
            page = _listed(client, **query)
            seen += [item["id"] for item in page["items"]]
            cursor = page["next_cursor"]
            cursors.append(cursor)
            if cursor is None:
                break
        assert seen == everything, limit
        assert len(cursors) == pages, limit
        assert cursors[-1] is None and None not in cursors[:-1], limit
    set_company(world.company.id)


# --- The statements -----------------------------------------------------------------


def _sixty_drafts(desk: ReplyDesk) -> list[str]:
    """Sixty drafted replies in turn: of every six, two that need a
    person, of which a person then replies to one; one that waits; one
    approved; one rejected; and one set aside after it was drafted.
    Returns the runs' ids, in the order they were logged."""
    made: list[str] = []
    for number in range(60):
        fate = number % 6
        if fate < 2:
            draft = desk.stopped()
            if fate == 1:
                desk.reply_by_hand(draft.email_id, "accountant")
        else:
            draft = desk.drafted()
            if fate == 3:
                desk.approve(draft, "manager")
            elif fate == 4:
                desk.reject(draft, "accountant")
            elif fate == 5:
                desk.drafted_then_aside(draft, "manager")
        made.append(draft.run_id)
    return made


@pytest.mark.django_db
def test_the_list_asks_the_same_for_two_drafted_replies_as_for_fifty(
    world: World,
) -> None:
    """protects=acceptance criterion 17 and work rules 1 and 6: the runs'
    list asks the database the same number of times for a page of two
    drafted replies as for a page of fifty, reads no text of an email, and
    reads: it writes no row and no audit entry;
    fails_when=a page of fifty drafted replies sends a statement more than
    a page of two, as when a run's email, its proposal, what a person did
    with its email or who did it is read run by run; the drafts of a page
    are read with more than one statement, or what people did with their
    emails with more than one; a statement of the list reads an email's
    body or its sender's line; the list sends a statement that changes a
    row other than the session's, takes a lock, or leaves another row or
    another audit entry behind;
    no_claim=sixty drafts logged as the runner logs them, in six fates in
    turn, so that a page of two and a page of fifty each hold a decided
    proposal and a finished email. A page none of whose runs names a
    proposal sends fewer statements, and how many a page sends is not
    held here: it moves with every statement another kind gains.
    """
    company = world.company
    desk = build_reply_desk(world)
    made = _sixty_drafts(desk)
    client = world.client("accountant")
    set_company(company.id)
    counts = table_counts()
    rows = table_rows()
    entries = AuditEntry.objects.count()

    def asked(limit: int) -> tuple[list[dict[str, Any]], list[str]]:
        with CaptureQueriesContext(connection) as captured:
            page = _listed(client, limit=limit)
        return page["items"], [entry["sql"] for entry in captured.captured_queries]

    two, few = asked(2)
    fifty, many = asked(50)
    # Newest first, and every run of both pages is a drafted reply.
    assert [item["id"] for item in two] == made[::-1][:2]
    assert [item["id"] for item in fifty] == made[::-1][:50]
    assert {item["kind"] for item in fifty} == {KIND}
    assert Counter(item["outcome"] for item in two) == {
        "set_aside": 1,
        "needs_person": 1,
    }
    assert Counter(item["outcome"] for item in fifty) == {
        # Eight that stopped and nine whose proposal was rejected.
        "needs_person": 17,
        # Eight a person replied to after the agent stopped, and eight
        # that were approved.
        "replied": 16,
        "drafted": 8,
        "set_aside": 9,
    }
    # The same number of statements for two as for fifty.
    assert len(few) == len(many)
    for statements in (few, many):
        # The page's drafts, each with its email's subject and day, and
        # what people did with those emails: one statement each.
        (drafts,) = [sql for sql in statements if 'FROM "owner_reply_draft"' in sql]
        assert 'JOIN "owner_email"' in drafts
        assert sum('FROM "owner_email_handling"' in sql for sql in statements) == 1
        # No statement reads an email's text or its sender's line, and
        # none reads the emails apart from their drafts.
        for sql in statements:
            assert '"owner_email"."body"' not in sql
            assert '"owner_email"."from_address"' not in sql
            assert 'FROM "owner_email" ' not in sql
        assert '"owner_email"."subject"' in drafts
        changing = ("INSERT", "UPDATE", "DELETE", "TRUNCATE")
        written = [
            sql for sql in statements if sql.lstrip().upper().startswith(changing)
        ]
        assert all("django_session" in sql for sql in written), written
        assert not any("FOR UPDATE" in sql or "FOR NO KEY" in sql for sql in statements)

    # The whole list, two to a page: every run once, in its order, with the
    # fixture's three runs after the sixty.
    seen: list[str] = []
    cursor = None
    for _ in range(40):
        query: dict[str, Any] = {"limit": 2}
        if cursor is not None:
            query["cursor"] = cursor
        page = _listed(client, **query)
        seen += [item["id"] for item in page["items"]]
        cursor = page["next_cursor"]
        if cursor is None:
            break
    assert seen[:60] == made[::-1]
    assert len(seen) == len(set(seen)) == 63

    set_company(company.id)
    assert table_counts() == counts
    assert table_rows() == rows
    assert AuditEntry.objects.count() == entries
