"""An owner's request the Architectural request agent read, as a run on the
Agents page (docs/specs/m4-8-architectural-request-agent.md, "The table, the
command and the readings"; work rules 1, 3, 4, 6 and 7): the seventh kind of
run.

A run is one row of `architectural_reading`. It lists the request by its
home and its day, the parts that stood, those code left out with the rule,
the day and the proposal, and no text of a request, of a document or of a
model. Every test is rolled back. Every name and text is made up.
"""

from collections import Counter
from typing import Any, get_args
from uuid import uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.models import Agent, Proposal
from actions.tests.world import World, build_world, table_counts, table_rows
from agents.api import (
    RUN_KINDS,
    AgentRunDetailOut,
    RunArchitecturalRequestTriggerOut,
    RunKind,
    RunOutcome,
    RunTask,
)
from agents.architectural_request_stand_in import StandInRequestReader
from agents.tests.architectural_runs_support import (
    AGENT,
    ALL_PARTS,
    KIND,
    NOT_IN_A_STEP,
    ArchitecturalDesk,
    Read,
    build_architectural_desk,
)
from architectural.models import ArchitecturalRequest
from architectural.tests.reading_support import LOG, SECTIONS_SENT, run, the_reading
from architectural.tests.support import DAY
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


def test_the_seventh_kind_of_run_and_the_names_it_gained() -> None:
    """protects=work rule 3: an owner's request the agent read is the
    seventh kind of run, with four tasks and one outcome of its own, and a
    trigger that names the request by its home and its day;
    fails_when=the kind is not the seventh of `RUN_KINDS` or not in `RunKind`;
    a task or the outcome is missing; or the trigger holds another name than
    these, as a text or a person's name would be;
    no_claim=the names are read, and no request is made. The eighth kind and
    its three tasks are `test_sheet_runs.py`'s.
    """
    assert RUN_KINDS[6] == KIND and len(RUN_KINDS) == 8
    assert get_args(RunKind) == RUN_KINDS
    assert get_args(RunTask)[29:33] == (
        "read_request",
        "leave_out",
        "work_out_day",
        "propose_day",
    )
    assert get_args(RunOutcome)[17:] == ("read",)
    assert list(RunArchitecturalRequestTriggerOut.model_fields) == [
        "kind",
        "request_id",
        "association",
        "unit",
        "sent_on",
    ]
    shapes = get_args(AgentRunDetailOut.model_fields["trigger"].annotation)
    assert RunArchitecturalRequestTriggerOut in shapes and len(shapes) == 8


@pytest.mark.django_db
def test_a_run_of_each_outcome_with_its_steps(world: World) -> None:
    """protects="The run" and work rules 3 to 5: a run lists the parts that
    stood, those left out with the rule, the day or why there is none, and
    the proposal, and what the list shows of it is the last step that holds
    a result;
    fails_when=a run is missing, its outcome is another, a step is missing,
    in another place or holds another value, or the list's subject or its
    detail is another;
    no_claim=the readings are logged as the runner logs them, for the
    fixture's agent: nothing is said of what a model read.
    """
    desk = build_architectural_desk(world)
    waits = desk.with_a_day(sections_sent=9)
    approved = desk.approve(desk.with_a_day())
    rejected = desk.reject(desk.with_a_day())
    by_hand = desk.with_a_day(proposed=False)
    part_left = desk.without_a_day(
        silence=None,
        dropped=[
            {"part": "limit", "rule": "unknown_source"},
            {"part": "silence", "rule": "false_quotation"},
        ],
    )
    stopped = desk.stopped(disposition="level_off", sections_sent=0)
    client = world.client("read_only")
    set_company(world.company.id)
    name = Association.objects.values_list("name", flat=True).get(
        pk=world.association_id
    )
    assert approved.proposal_id is not None
    decided_at = Proposal.objects.get(pk=approved.proposal_id).decided_at
    assert decided_at is not None
    decision = [world.emails["manager"], decided_at.date().isoformat()]

    def with_day(read: Read, *more: dict[str, Any], sections: int = 1) -> Any:
        return [
            _step("read_documents", [sections, name], "done"),
            _step("read_request", ["usable", *ALL_PARTS], "done"),
            _step("work_out_day", read.day, "done"),
            *more,
        ]

    expected: list[tuple[Read, str, list[dict[str, Any]]]] = [
        (
            waits,
            "pending",
            with_day(waits, _step("propose_day", None, "waiting"), sections=9),
        ),
        (
            approved,
            "approved",
            with_day(approved, _step("propose_day", decision, "done")),
        ),
        (
            rejected,
            "rejected",
            with_day(rejected, _step("propose_day", decision, "flagged")),
        ),
        (by_hand, "read", with_day(by_hand)),
        (
            part_left,
            "read",
            [
                _step("read_documents", [1, name], "done"),
                _step("read_request", ["usable", "asked", "given", "upkeep"], "done"),
                _step(
                    "leave_out",
                    ["limit", "unknown_source", "silence", "false_quotation"],
                    "flagged",
                ),
                _step("work_out_day", "no_limit", "flagged"),
            ],
        ),
        (
            stopped,
            "needs_person",
            [
                _step("read_documents", [0, name], "done"),
                _step("read_request", ["level_off"], "flagged"),
            ],
        ),
    ]
    listed = {item["id"]: item for item in _listed(client) if item["kind"] == KIND}
    assert list(listed) == [read.run_id for read, _, _ in reversed(expected)]
    for read, outcome, steps in expected:
        one = _run(client, read.run_id)
        set_company(world.company.id)
        request = ArchitecturalRequest.objects.get(pk=read.request_id)
        label = Unit.objects.values_list("label", flat=True).get(pk=request.unit_id)
        assert (one["kind"], one["outcome"]) == (KIND, outcome)
        assert one["steps"] == steps, outcome
        assert one["trigger"] == {
            "kind": "architectural_request",
            "request_id": str(read.request_id),
            "association": {"id": str(world.association_id), "name": name},
            "unit": {"id": str(request.unit_id), "label": label},
            "sent_on": request.sent_on.isoformat(),
        }
        assert (one["model"], one["prompt_version"]) == ("stand-in", "stand-in")
        item = listed[read.run_id]
        assert item["subject"] == [name, label, request.sent_on.isoformat()]
        assert item["outcome"] == outcome
        assert item["detail"] == [step for step in steps if step["result"]][-1]
        assert one["agent"] == item["agent"]
        assert one["agent"]["id"] == str(world.company.agent_id)
        for word in NOT_IN_A_STEP:
            assert word not in str(one) + str(item), word


@pytest.mark.django_db
def test_the_runners_own_run_has_its_trail_and_no_text(world: World) -> None:
    """protects=work rule 4: the run of a request the runner itself read has
    the entries of the runner's two calls in its trail, and a person's
    decision after them, and holds no word of the request, of the sections
    it quotes or of who sent it;
    fails_when=an entry is missing, as it is where a key's form changes in
    the runner and not here; the agent is not named; or a text or a name is
    in the run or the list;
    no_claim=the stand-in's reply; no model is called.
    """
    desk = build_architectural_desk(world)
    request_id = desk.request()
    run(world, StandInRequestReader(), request_id)
    reading = the_reading(request_id)
    run_id = f"architectural-reading:{reading.id}"
    client = world.client("accountant")
    one = _run(client, run_id)
    assert (one["agent"]["name"], one["outcome"]) == (AGENT, "pending")
    assert one["steps"][0]["result"][0] == SECTIONS_SENT
    commands = [entry["command_name"] for entry in one["trail"]]
    assert sorted(commands) == sorted([LOG, DAY])
    set_company(world.company.id)
    desk.approve(Read(request_id, reading.id, None, reading.proposal_id))
    one = _run(client, run_id)
    assert "approve_proposal" in [entry["command_name"] for entry in one["trail"]]
    set_company(world.company.id)
    request = ArchitecturalRequest.objects.select_related("portal_user__person").get(
        pk=request_id
    )
    sent = str(one) + str(_listed(client))
    for text in (*NOT_IN_A_STEP, request.portal_user.person.full_name):
        assert text not in sent, text


@pytest.mark.django_db
def test_another_companys_run_is_not_read_and_only_its_own_id_answers(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=work rules 3 and 7: a company reads its own runs, and a
    reading is a run under one id of one form;
    fails_when=a run is listed or answered for the other company; or the
    reading's id under another kind, the request's id, the proposal's or an
    id of nothing answers anything but 404;
    no_claim=the ids tried are the ones below.
    """
    read = build_architectural_desk(world).with_a_day()
    client = world.client("manager")
    other = build_world(two_companies.b).client("admin")
    assert other.get(f"{LIST}/{read.run_id}").status_code == 404
    assert KIND not in {item["kind"] for item in _listed(other)}
    for not_a_run in (
        f"architectural_reading:{read.reading_id}",
        f"architectural-reading:{read.request_id}",
        f"architectural-reading:{read.proposal_id}",
        f"architectural-reading:{uuid4()}",
        f"assistant-reading:{read.reading_id}",
        "architectural-reading:",
    ):
        assert client.get(f"{LIST}/{not_a_run}").status_code == 404, not_a_run
    assert _run(client, read.run_id)["trigger"]["request_id"] == str(read.request_id)


def _sixty(desk: ArchitecturalDesk) -> list[str]:
    """Sixty readings in turn: one that waits, one approved, one with no
    day, and one that needed a person."""
    made = []
    for number in range(60):
        fate = number % 4
        if fate == 0:
            read = desk.with_a_day()
        elif fate == 1:
            read = desk.approve(desk.with_a_day())
        elif fate == 2:
            read = desk.without_a_day()
        else:
            read = desk.stopped()
        made.append(read.run_id)
    return made


@pytest.mark.django_db
def test_the_list_asks_the_same_for_four_requests_as_for_fifty(world: World) -> None:
    """protects=work rules 1 and 6: a page of fifty readings costs as many
    statements as one of four, reads no request's text, and writes nothing;
    fails_when=what stands beside a request, its home, its agent or its
    proposal is read run by run; a statement reads the text; or a row is
    left behind;
    no_claim=how many statements a page sends is not held: it moves with
    every kind.
    """
    desk = build_architectural_desk(world)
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
        "pending": 1,
        "approved": 1,
        "read": 1,
        "needs_person": 1,
    }
    assert len(few) == len(many)
    assert not any('"architectural_request"."text"' in sql for sql in many)
    set_company(world.company.id)
    assert (table_counts(), table_rows()) == (counts, rows)
    assert not Agent.objects.filter(name=AGENT).exists()
