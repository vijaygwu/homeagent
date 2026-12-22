"""A question the Homeowner assistant read, as a run on the Agents page
(docs/specs/m4-3-homeowner-assistant.md, "The Agents page"; work rules 1, 3,
4, 6 and 7): the sixth kind of run.

A run is one row of `assistant_reading`. It lists the question by its home
and its day, the outcome, the disposition, the codes, the proposal and the
answer, and no text of a question, of a document or of a model. Every test
is rolled back. Every name and text is made up.
"""

from collections import Counter
from datetime import UTC, datetime
from typing import Any, get_args
from uuid import UUID, uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.models import Agent, Proposal
from actions.tests.world import World, build_world, table_counts, table_rows
from agents.api import (
    RUN_KINDS,
    AgentRunDetailOut,
    RunKind,
    RunOutcome,
    RunOwnerQuestionTriggerOut,
    RunTask,
)
from agents.homeowner_assistant import answer_questions
from agents.homeowner_assistant_model import StandInHomeownerModel
from agents.tests.assistant_runs_support import (
    AGENT,
    KIND,
    NOT_IN_A_STEP,
    AssistantDesk,
    build_assistant_desk,
)
from assistant.models import AssistantAnswer, AssistantReading, OwnerQuestion
from assistant.status import OWNER_QUESTION_STATUSES
from assistant.suggested import SUGGESTED_TEXTS
from conftest import ApiClient, TwoCompanies
from tenancy.context import set_company
from tenancy.models import Association, Unit

LIST = "/api/agent-runs"


def _listed(client: ApiClient, **query: Any) -> list[dict[str, Any]]:
    response = client.get(LIST, query)
    assert response.status_code == 200, response.content
    items: list[dict[str, Any]] = response.json()["items"]
    return items


def _run(client: ApiClient, run_id: str) -> dict[str, Any]:
    response = client.get(f"{LIST}/{run_id}")
    assert response.status_code == 200, response.content
    body: dict[str, Any] = response.json()
    return body


def _step(task: str, result: Any, state: str) -> dict[str, Any]:
    return {"task": task, "result": result, "state": state}


def _day(moment: datetime | None) -> str:
    assert moment is not None
    return moment.astimezone(UTC).date().isoformat()


def test_the_sixth_kind_of_run_and_the_names_it_gained() -> None:
    """protects=work rule 3: a question the assistant read is the sixth kind
    of run, with four tasks of its own, the statuses of a question
    as what it can come to, and a trigger that names the question by its
    home and its day;
    fails_when=the kind is not the sixth of `RUN_KINDS` or not in `RunKind`;
    a task is missing; a status other than `new` is no outcome of a run; or
    the trigger holds another name than these, as a text or a person's name
    would be;
    no_claim=the names are read, and no request is made. The seventh kind
    and what it brought are `test_architectural_runs.py`'s, and the eighth
    `test_sheet_runs.py`'s.
    """
    assert RUN_KINDS[5] == KIND and len(RUN_KINDS) == 8
    assert get_args(RunKind) == RUN_KINDS
    tasks = get_args(RunTask)
    assert tasks[25:29] == (
        "find_answer",
        "leave_to_person",
        "propose_answer",
        "post_answer",
    )
    assert "read_documents" in tasks
    outcomes = get_args(RunOutcome)
    assert set(OWNER_QUESTION_STATUSES) - {"new"} <= set(outcomes)
    assert outcomes[14:17] == ("to_approve", "answered", "closed")
    assert list(RunOwnerQuestionTriggerOut.model_fields) == [
        "kind",
        "question_id",
        "association",
        "unit",
        "asked_on",
    ]
    shapes = get_args(AgentRunDetailOut.model_fields["trigger"].annotation)
    assert RunOwnerQuestionTriggerOut in shapes


@pytest.mark.django_db
def test_a_run_of_each_outcome_with_its_steps(world: World) -> None:
    """protects=the spec's "The Agents page" and work rules 3 to 5: a run
    lists its question, outcome, disposition, codes, proposal and answer,
    and what the list shows of it is the last step that holds a result;
    fails_when=a run of a question is missing, its outcome is not the
    question's status, a step is missing, in another place or holds
    another value, or the list's subject or its detail is another;
    no_claim=the readings are logged as the runner logs them, for the
    fixture's agent: nothing is said of what a model read.
    """
    desk = build_assistant_desk(world)
    waits = desk.drafted(sections_sent=9)
    part_left = desk.approve(
        desk.drafted(codes=["request"], left_out=[{"pick": 2, "rule": "malformed"}])
    )
    approved = desk.approve(desk.drafted())
    rejected = desk.reject(desk.drafted())
    stopped = desk.stopped(codes=["report", "complaint"], sections_sent=4)
    replied = desk.stopped(disposition="call_failed", codes=[], sections_sent=4)
    desk.reply(replied)
    closed = desk.stopped(disposition="level_off", codes=[], sections_sent=0)
    desk.close(closed)
    alone = desk.posted_alone()
    client = world.client("read_only")
    set_company(world.company.id)
    name = Association.objects.values_list("name", flat=True).get(
        pk=world.association_id
    )
    manager, today = (
        world.emails["manager"],
        _day(AssistantAnswer.objects.get(question_id=approved.question_id).created_at),
    )

    def read_step(sections: int) -> dict[str, Any]:
        return _step("read_documents", [sections, name], "done")

    expected: list[tuple[Any, str, list[dict[str, Any]]]] = [
        (
            waits,
            "to_approve",
            [
                read_step(9),
                _step("find_answer", ["usable", 1, 0], "done"),
                _step("propose_answer", None, "waiting"),
            ],
        ),
        (
            part_left,
            "needs_person",
            [
                read_step(1),
                _step("find_answer", ["usable", 1, 1], "flagged"),
                _step("leave_to_person", ["request"], "flagged"),
                _step("propose_answer", [manager, today], "done"),
                _step("post_answer", [manager, today], "done"),
            ],
        ),
        (
            approved,
            "answered",
            [
                read_step(1),
                _step("find_answer", ["usable", 1, 0], "done"),
                _step("propose_answer", [manager, today], "done"),
                _step("post_answer", [manager, today], "done"),
            ],
        ),
        (
            rejected,
            "needs_person",
            [
                read_step(1),
                _step("find_answer", ["usable", 1, 0], "done"),
                _step("propose_answer", [manager, today], "flagged"),
            ],
        ),
        (
            stopped,
            "needs_person",
            [
                read_step(4),
                _step("find_answer", ["nothing_picked", 0, 0], "flagged"),
                _step("leave_to_person", ["report", "complaint"], "flagged"),
            ],
        ),
        (
            replied,
            "replied",
            [read_step(4), _step("find_answer", ["call_failed", 0, 0], "flagged")],
        ),
        (
            closed,
            "closed",
            [read_step(0), _step("find_answer", ["level_off", 0, 0], "flagged")],
        ),
        (
            alone,
            "answered",
            [
                read_step(1),
                _step("find_answer", ["usable", 1, 0], "done"),
                _step("post_answer", ["Alder Agent", today], "done"),
            ],
        ),
    ]
    listed = {item["id"]: item for item in _listed(client) if item["kind"] == KIND}
    assert list(listed) == [read.run_id for read, _, _ in reversed(expected)]
    set_company(world.company.id)
    for read, outcome, steps in expected:
        run = _run(client, read.run_id)
        set_company(world.company.id)
        question = OwnerQuestion.objects.get(pk=read.question_id)
        label = Unit.objects.values_list("label", flat=True).get(pk=question.unit_id)
        assert (run["kind"], run["outcome"]) == (KIND, outcome), outcome
        assert run["steps"] == steps
        assert run["trigger"] == {
            "kind": "owner_question",
            "question_id": str(read.question_id),
            "association": {"id": str(world.association_id), "name": name},
            "unit": {"id": str(question.unit_id), "label": label},
            "asked_on": question.asked_on.isoformat(),
        }
        assert (run["model"], run["prompt_version"]) == ("stand-in", "v1")
        assert run["agent"]["name"] == "Alder Agent"
        item = listed[read.run_id]
        assert item["subject"] == [name, label, question.asked_on.isoformat()]
        assert item["outcome"] == outcome
        assert item["detail"] == [step for step in steps if step["result"]][-1]
    for word in NOT_IN_A_STEP:
        assert word not in str(listed), word


@pytest.mark.django_db
def test_the_runners_own_run_has_its_trail_and_no_text(world: World) -> None:
    """protects=the spec's "The Agents page" and work rule 4: the run of a
    question the runner itself read has the entries of the runner's calls
    in its trail, and holds no word of the question, of the section it
    quotes or of who asked;
    fails_when=the trail misses the answer's proposal or its log, as it does where a key's form changes in the runner
    and not here; the agent is not named; or a text or a name is in the
    run or the list;
    no_claim=the stand-in's reply; no model is called.
    """
    desk = build_assistant_desk(world)
    # One of the six suggested questions, which the stand-in answers.
    question_id = desk.question(SUGGESTED_TEXTS[0])
    answer_questions(world.company.id, [question_id], StandInHomeownerModel())
    set_company(world.company.id)
    reading = AssistantReading.objects.get(question_id=question_id)
    client = world.client("accountant")
    run = _run(client, f"assistant-reading:{reading.id}")
    assert run["agent"]["name"] == AGENT
    assert (run["steps"][0]["task"], run["steps"][1]["task"]) == (
        "read_documents",
        "find_answer",
    )
    commands = [entry["command_name"] for entry in run["trail"]]
    assert sorted(commands) == ["log_assistant_reading", "post_assistant_answer"]
    assert run["steps"][2:] == [_step("propose_answer", None, "waiting")]
    assert run["outcome"] == "to_approve"
    set_company(world.company.id)
    question = OwnerQuestion.objects.select_related("portal_user__person").get(
        pk=question_id
    )
    sent = str(run) + str(_listed(client))
    for text in (*NOT_IN_A_STEP, question.text, question.portal_user.person.full_name):
        assert text not in sent, text


@pytest.mark.django_db
def test_a_proposals_entries_are_in_the_trail(world: World) -> None:
    """protects=work rule 4: the trail of a drafted answer holds the
    person's decision and the reading's entry;
    fails_when=either is missing;
    no_claim=the proposal is made here under a key of the test's own, so
    the proposing call is held by the runner's own run above and in the
    runner's tests.
    """
    desk = build_assistant_desk(world)
    read = desk.approve(desk.drafted())
    run = _run(world.client("admin"), read.run_id)
    commands = [entry["command_name"] for entry in run["trail"]]
    assert "approve_proposal" in commands


@pytest.mark.django_db
def test_another_companys_run_is_not_read_and_only_its_own_id_answers(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=work rules 3 and 7: a company reads its own runs, and a
    reading is a run under one id of one form;
    fails_when=a run is listed or answered for the other company; or the
    reading's id under another kind, the question's id, the proposal's or
    an id of nothing answers anything but 404;
    no_claim=the ids tried are the ones below.
    """
    read = build_assistant_desk(world).drafted()
    client = world.client("manager")
    other = build_world(two_companies.b).client("admin")
    assert other.get(f"{LIST}/{read.run_id}").status_code == 404
    assert KIND not in {item["kind"] for item in _listed(other)}
    for not_a_run in (
        f"assistant_reading:{read.reading_id}",
        f"assistant-reading:{read.question_id}",
        f"assistant-reading:{read.proposal_id}",
        f"assistant-reading:{uuid4()}",
        f"owner-reply-draft:{read.reading_id}",
        "assistant-reading:",
    ):
        assert client.get(f"{LIST}/{not_a_run}").status_code == 404, not_a_run
    assert _run(client, read.run_id)["trigger"]["question_id"] == str(read.question_id)


def _sixty(desk: AssistantDesk) -> list[str]:
    """Sixty readings in turn: one that waits, one approved, one that
    needed a person and is replied to, and one posted alone."""
    made = []
    for number in range(60):
        fate = number % 4
        if fate == 0:
            read = desk.drafted()
        elif fate == 1:
            read = desk.approve(desk.drafted())
        elif fate == 2:
            read = desk.stopped()
            desk.reply(read)
        else:
            read = desk.posted_alone()
        made.append(read.run_id)
    return made


@pytest.mark.django_db
def test_the_list_asks_the_same_for_four_questions_as_for_fifty(world: World) -> None:
    """protects=work rules 1 and 6: a page of fifty readings costs as many
    statements as one of four, reads no question's text, and writes
    nothing;
    fails_when=what stands beside a question, its home, its agent or who
    posted its answer is read run by run; a statement reads the text; or a
    row is left behind;
    no_claim=how many statements a page sends is not held: it moves with
    every kind.
    """
    desk = build_assistant_desk(world)
    made = _sixty(desk)
    client = world.client("accountant")
    set_company(world.company.id)
    counts, rows = table_counts(), table_rows()

    def asked(limit: int) -> tuple[list[dict[str, Any]], list[str]]:
        with CaptureQueriesContext(connection) as captured:
            items = _listed(client, limit=limit)
        return items, [entry["sql"] for entry in captured.captured_queries]

    four, few = asked(4)
    fifty, many = asked(50)
    assert [item["id"] for item in four] == made[::-1][:4]
    assert [item["id"] for item in fifty] == made[::-1][:50]
    assert Counter(item["outcome"] for item in four) == {
        "answered": 2,
        "replied": 1,
        "to_approve": 1,
    }
    assert len(few) == len(many)
    assert not any('"owner_question"."text"' in sql for sql in many)
    set_company(world.company.id)
    assert (table_counts(), table_rows()) == (counts, rows)


@pytest.mark.django_db
def test_a_reading_names_the_agent_it_was_logged_for(world: World) -> None:
    """protects=work rule 3: a run names its own agent;
    fails_when=it names the runner's name where the row names another;
    no_claim=nothing more.
    """
    read = build_assistant_desk(world).drafted()
    assert read.proposal_id is not None
    set_company(world.company.id)
    agent_id: UUID = AssistantReading.objects.get(pk=read.reading_id).agent_id
    assert Proposal.objects.get(pk=read.proposal_id).proposed_by_agent_id == agent_id
    assert _run(world.client("admin"), read.run_id)["agent"] == {
        "id": str(agent_id),
        "name": Agent.objects.get(pk=agent_id).name,
    }
