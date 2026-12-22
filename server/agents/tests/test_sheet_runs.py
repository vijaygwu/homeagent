"""An association's documents the Onboarding agent read, as a run on the
Agents page (docs/specs/m5-1-association-onboarding.md; work rules 1, 3, 4, 6
and 7 of the Agents page): the eighth kind of run.

A run is one row of `sheet_reading`. It lists the documents by their
association and the day they were asked for, how many rules were found, how
many entries code dropped and each group it proposed, and no value and no
sentence. Every test is rolled back. Every name and text is made up.
"""

from typing import Any, get_args
from uuid import uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.actor import Actor
from actions.models import Proposal
from actions.tests.world import World, build_world, table_counts
from agents.api import (
    RUN_KINDS,
    AgentRunDetailOut,
    RunKind,
    RunOutcome,
    RunRuleSheetTriggerOut,
    RunTask,
)
from agents.onboarding import AGENT_NAME
from conftest import ApiClient, TwoCompanies, executed
from onboarding.models import SheetReading
from onboarding.rules import GROUPS
from onboarding.tests.support import (
    FOUND,
    LOG,
    RECORD,
    Commons,
    approve,
    asked,
    new_commons,
    proposals_of,
    reading_of,
    reject,
    set_level,
)
from tenancy.context import set_company
from world import quillmere

LIST = "/api/agent-runs"
KIND = "sheet_reading"


@pytest.fixture
def commons(world: World) -> Commons:
    return new_commons(world.admin)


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


def _read(world: World, commons: Commons) -> SheetReading:
    return reading_of(asked(world.actors["manager"], commons.association_id))


def test_the_eighth_kind_of_run_and_the_names_it_gained() -> None:
    """protects=work rule 3 of the Agents page: an association's documents
    the agent read are the eighth kind of run, with three tasks of its own,
    and a trigger that names the association, how many documents and the day;
    fails_when=the kind is not the last of `RUN_KINDS` or not in `RunKind`;
    a task is missing; or the trigger holds another name than these, as a
    title or a person's name would be;
    no_claim=the names are read, and no request is made.
    """
    assert RUN_KINDS[7] == KIND and len(RUN_KINDS) == 8
    assert get_args(RunKind) == RUN_KINDS
    assert get_args(RunTask)[33:] == ("find_rules", "drop_entries", "propose_rules")
    assert {"needs_person", "pending", "read"} <= set(get_args(RunOutcome))
    assert list(RunRuleSheetTriggerOut.model_fields) == [
        "kind",
        "association",
        "documents",
        "asked_on",
    ]
    shapes = get_args(AgentRunDetailOut.model_fields["trigger"].annotation)
    assert RunRuleSheetTriggerOut in shapes and len(shapes) == 8


@pytest.mark.django_db
def test_a_run_says_what_was_found_and_what_became_of_each_group(
    world: World, commons: Commons
) -> None:
    """protects="The rule sheet" on the Agents page: a run lists how many
    rules were found, how many need a person and each group with who decided
    it, and is open while one group waits;
    fails_when=a step is missing, in another place or holds another value; the
    outcome is another; the trail lacks a call of the run or a decision; or a
    value or a sentence is in the run or in the list;
    no_claim=what the stand-in finds is its own tests'.
    """
    reading = _read(world, commons)
    run_id = f"sheet-reading:{reading.id}"
    client = world.client("accountant")
    one = _run(client, run_id)
    asked_on = reading.request.created_at.date().isoformat()
    assert (one["kind"], one["outcome"]) == (KIND, "pending")
    assert one["agent"]["name"] == AGENT_NAME
    association = {"id": str(commons.association_id), "name": quillmere.NAME}
    assert one["trigger"] == {
        "kind": "rule_sheet",
        "association": association,
        "documents": 6,
        "asked_on": asked_on,
    }
    read = [
        _step("read_documents", [6, quillmere.NAME], "done"),
        _step("find_rules", ["usable", FOUND, 32 - FOUND], "done"),
    ]
    assert one["steps"][:2] == read
    groups = one["steps"][2:]
    assert [step["result"] for step in groups] == [group.name for group in GROUPS]
    assert {(step["task"], step["state"]) for step in groups} == {
        ("propose_rules", "waiting")
    }
    assert sorted(entry["command_name"] for entry in one["trail"]) == sorted(
        [LOG, *[RECORD] * 5]
    )

    set_company(world.company.id)
    manager = world.actors["manager"]
    first, *rest = proposals_of(reading).values()
    assert reject(manager, first).outcome == "executed"
    for proposal in rest:
        assert _run(client, run_id)["outcome"] == "pending"
        set_company(world.company.id)
        assert approve(manager, proposal).outcome == "executed"
    one = _run(client, run_id)
    set_company(world.company.id)
    decided_at = Proposal.objects.get(pk=first.id).decided_at
    assert decided_at is not None
    who = [world.emails["manager"], decided_at.date().isoformat()]
    assert one["outcome"] == "read"
    assert one["steps"][2:] == [
        _step(
            "propose_rules",
            [group.name, *who],
            "flagged" if place == 0 else "done",
        )
        for place, group in enumerate(GROUPS)
    ]
    assert "approve_proposal" in [entry["command_name"] for entry in one["trail"]]

    (item,) = [each for each in _listed(client) if each["kind"] == KIND]
    assert (item["id"], item["outcome"]) == (run_id, "read")
    assert item["subject"] == [quillmere.NAME, asked_on]
    assert item["detail"] == one["steps"][-1]
    said = str(one) + str(item)
    for entry in reading.stood:
        assert entry["source"]["quotation"] not in said


@pytest.mark.django_db
def test_a_run_that_read_nothing_or_dropped_an_entry_says_so(
    world: World, commons: Commons, settings: Any
) -> None:
    """protects=criterion 24: a request that was not read needs a person and
    says why, and entries code dropped are counted;
    fails_when=it says how many rules were found, the reason is another, the
    number dropped is not there, or the step is not marked;
    no_claim=the reading with a dropped entry is logged as the runner logs
    one, for the fixture's agent.
    """
    client = world.client("read_only")
    set_level(world.admin, commons.association_id, "off")
    stopped = _read(world, commons)
    one = _run(client, f"sheet-reading:{stopped.id}")
    assert one["outcome"] == "needs_person"
    assert one["steps"] == [
        _step("read_documents", [6, quillmere.NAME], "done"),
        _step("find_rules", ["level_off"], "flagged"),
    ]
    set_company(world.company.id)
    settings.ONBOARDING_STAND_IN = False
    request_id = asked(world.actors["manager"], commons.association_id)
    executed(
        LOG,
        {
            "request_id": str(request_id),
            "agent_id": str(world.company.agent_id),
            "outcome": "read",
            "disposition": "usable",
            "dropped": [
                {"rule": None, "broke": "unknown_rule", "source": None},
                {"rule": "late_fee", "broke": "false_quotation", "source": None},
            ],
            "model": "stand-in",
            "prompt_version": "stand-in",
            "input_tokens": 0,
            "output_tokens": 0,
            "cache_read_tokens": 0,
            "cache_write_tokens": 0,
        },
        Actor.system(world.company.id),
    )
    one = _run(client, f"sheet-reading:{reading_of(request_id).id}")
    assert one["outcome"] == "read"
    assert one["steps"][1:] == [
        _step("find_rules", ["usable", 0, 32], "done"),
        _step("drop_entries", 2, "flagged"),
    ]


@pytest.mark.django_db
def test_another_companys_run_is_not_read_and_the_list_asks_the_same(
    world: World, commons: Commons, two_companies: TwoCompanies
) -> None:
    """protects=work rules 1, 3, 6 and 7 of the Agents page: a company reads
    its own runs, a reading is a run under one id of one form, and a page of
    four readings costs as many statements as one of one;
    fails_when=a run is listed or answered for the other company; the
    reading's id under another kind, the request's id or an id of nothing
    answers anything but 404; what stands beside a reading is read run by
    run; or a row is left behind;
    no_claim=how many statements a page sends moves with every kind.
    """
    reading = _read(world, commons)
    for number in range(3):
        _read(world, new_commons(world.admin, f"List Commons {number}"))
    client = world.client("manager")
    other = build_world(two_companies.b).client("admin")
    assert other.get(f"{LIST}/sheet-reading:{reading.id}").status_code == 404
    assert KIND not in {item["kind"] for item in _listed(other)}
    for not_a_run in (
        f"sheet_reading:{reading.id}",
        f"sheet-reading:{reading.request_id}",
        f"sheet-reading:{uuid4()}",
        f"assistant-reading:{reading.id}",
        "sheet-reading:",
    ):
        assert client.get(f"{LIST}/{not_a_run}").status_code == 404, not_a_run

    set_company(world.company.id)
    before = table_counts()

    def statements(limit: int) -> int:
        with CaptureQueriesContext(connection) as captured:
            items = _listed(client, limit=limit)
        assert {item["kind"] for item in items} == {KIND} and len(items) == limit
        return len(captured.captured_queries)

    assert statements(1) == statements(4)
    set_company(world.company.id)
    assert table_counts() == before
