"""The Inspection agent's runs on the Agents page
(docs/specs/m4-7-2-photograph-reading.md, "Reading and the pages", the
bullet **On the Agents page**; acceptance criterion 16, its server part;
work rules 3, 5, 6 and 7).

The runs gained a fourth kind, `photograph_reading`: a reading that
proposed a finding or handed its photograph to a person is a run, read
from the reading's own row, and a reading that found nothing is none. A
run's outcome is its photograph's state, by the one rule of
`inspections/status.py`, and here it is held to what the photograph's own
reading answers, through every decision a person can make.

The first test's readings are made by the runner itself, with a scripted
model, on the fixture of the runner's own tests; the others' as the runner
logs them, through the commands. Both endpoints are read over HTTP, as the
page reads them.

Every test is rolled back. Every name is made up, every day is a fixed
day, and a picture is a drawing of this project's code or bytes `png()` of
the inspections' test support writes out.
"""

import datetime
from collections import Counter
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
    RunPhotographTriggerOut,
    RunTask,
)
from agents.inspection import AGENT_NAME
from agents.models import InvoiceCoding
from agents.tests.inspection_support import (
    ScriptedInspectionModel,
    Walk,
    answer,
    build_walk,
    declines,
    found,
    scene,
)
from audit.api import iso_utc
from audit.models import AuditEntry
from conftest import ApiClient, TwoCompanies, agent_actor, executed, run_command
from inspections.models import PhotographReading, PhotographReadingProposal
from inspections.status import PHOTOGRAPH_STATES
from inspections.tests.readings_support import (
    approved,
    log_reading,
    look,
    propose_finding,
    read_with_findings,
    rejected,
    second_agent,
)
from inspections.tests.support import (
    LAWN,
    VEHICLES,
    WITHDRAW,
    added,
    close_as_withdrawn,
    png,
    record_finding,
    record_rule,
    start_round,
    system,
)
from tenancy.context import set_company

LIST = "/api/agent-runs"
KIND = "photograph_reading"
ASSOCIATION = "Taylor Homeowners Association"
# The day the fixture's second round was walked.
WALKED = "2025-03-12"
# What a scripted model says it saw, each with a word no other text of a
# run holds, and why it handed a photograph over.
BOAT = "A quokka-blue boat stands on the driveway."
SEEN = "Okapi-high grass covers the front yard."
BEHIND_A_VAN = "The yard is behind a van."
# What the system writes for a number that is not the home's, as the
# spec's table gives it.
NOT_THIS_HOMES = "The number read in the picture is not this home's."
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


def _listed(client: ApiClient, **query: Any) -> dict[str, Any]:
    response = client.get(LIST, query)
    assert response.status_code == 200, response.content
    body: dict[str, Any] = response.json()
    assert set(body) == {"items", "next_cursor"}
    for item in body["items"]:
        assert set(item) == LIST_NAMES, item
    return body


def _readings_listed(client: ApiClient) -> dict[str, dict[str, Any]]:
    """Every run of a photograph's reading the list holds, by its id."""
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


def _run_id(reading_id: UUID | None) -> str:
    assert reading_id is not None
    return f"photograph-reading:{reading_id}"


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


def _state(client: ApiClient, photograph_id: UUID) -> str:
    """A photograph's state, as its own reading answers it."""
    response = client.get(f"/api/inspection-photographs/{photograph_id}")
    assert response.status_code == 200, response.content
    state: str = response.json()["state"]
    return state


def _decided_on(proposal_id: UUID) -> str:
    """The UTC day a proposal was decided, as the row holds it."""
    decided_at = Proposal.objects.values_list("decided_at", flat=True).get(
        pk=proposal_id
    )
    assert decided_at is not None
    return decided_at.astimezone(datetime.UTC).date().isoformat()


# --- The names ----------------------------------------------------------------------


def test_the_fourth_kind_of_run_and_the_names_it_gained() -> None:
    """protects=work rule 3 and the spec's bullet On the Agents page: a
    photograph's reading is the fourth kind of run, with two
    tasks of its own, the five states of a photograph as what a run can
    come to, and a trigger that holds what the photograph's own address
    needs;
    fails_when=`photograph_reading` is not the fourth of `RUN_KINDS` or
    not in `RunKind`, `read_photograph` or `propose_finding` is no task of
    a step, one of the five states of `PHOTOGRAPH_STATES` is no outcome of
    a run, the trigger of a photograph holds another name than the six
    written out here, or a run's detail cannot hold that trigger;
    no_claim=the names are read, and no request is made; that the screens
    word each of them is held by the screens' tests. The fifth kind, a
    drafted reply to an owner's email
    (docs/specs/m4-2-2-owner-reply-agent.md), stands after it with its
    five tasks, its one outcome and its trigger: those are
    `test_owner_reply_runs.py`'s.
    """
    assert RUN_KINDS[3] == KIND
    assert len(RUN_KINDS) == 7
    assert get_args(RunKind) == RUN_KINDS
    tasks = get_args(RunTask)
    assert tasks[18:20] == ("read_photograph", "propose_finding")
    assert len(tasks) == len(set(tasks)) == 33
    outcomes = get_args(RunOutcome)
    assert set(PHOTOGRAPH_STATES) <= set(outcomes)
    assert PHOTOGRAPH_STATES == (
        "finding_proposed",
        "finding_recorded",
        "needs_person",
        "nothing_found",
        "not_read",
    )
    assert len(outcomes) == len(set(outcomes)) == 18
    assert list(RunPhotographTriggerOut.model_fields) == [
        "kind",
        "association",
        "unit",
        "walked_on",
        "round_id",
        "photograph_id",
    ]
    assert get_args(RunPhotographTriggerOut.model_fields["kind"].annotation) == (
        "inspection_photograph",
    )
    shapes = get_args(AgentRunDetailOut.model_fields["trigger"].annotation)
    assert RunPhotographTriggerOut in shapes
    assert len(shapes) == 7


# --- A run for each reading that proposed or needs a person -------------------------


def _photographed(walk: Walk, number: int) -> UUID:
    """A photograph, in the second round, of one more home of the walk:
    the home `0<number>` at that number of Ashlee Grove, clean, with the
    number on its plate."""
    home = walk.home(f"0{number}", f"{number} Ashlee Grove")
    return walk.photograph(unit_id=home, shown=scene(number=str(number)))


@pytest.mark.django_db
def test_a_reading_that_proposed_or_needs_a_person_is_a_run_and_a_clean_one_is_none(
    two_companies: TwoCompanies,
) -> None:
    """protects=acceptance criterion 16 and work rules 3, 5 and 7: the
    Agents page lists a run for each photograph the Inspection agent
    proposed a finding on or handed to a person, and none for one it read
    and found nothing on; a run says which home of which round it read,
    what it found or why it stopped, and what became of each finding it
    proposed, from the record alone;
    fails_when=a reading that found nothing is listed or its id answers
    anything but 404; a reading that proposed, or one that needs a person,
    is not listed; an item's id, kind, agent, subject, outcome, time or
    detail is another than the one written out here; the subject is not
    the association's name, the home's label and the round's day; the
    first step of a reading that proposed holds anything but the kinds
    found, in the order of the kinds, or of one that stopped anything but
    the stored reason, with the digits read for a number that is not the
    home's; a finding the reading proposed has no step, two findings share
    one, a pending one is shown as done, an approved one as waiting or
    flagged, a rejected one as done, or a decided one without who decided
    and on which day; a step holds a word of an observation; the trigger
    is not the photograph in its round with the association and the home;
    the trail lacks the runner's log or a proposal's entries, or holds the
    entry of another photograph; a finding another agent proposed on the
    photograph is a step of the run or an entry of its trail, or the run's
    outcome does not follow it; a run of another company is listed or
    answered;
    no_claim=the runner's own fixture, with a scripted model: nothing is
    said of what a model read. The steps are worked out from the record
    and are no log of what a model did, which is not stored. The other
    company's run is made as the runner logs one.
    """
    walk = build_walk()
    clean, two, covered, misnumbered = (
        _photographed(walk, number) for number in (971, 972, 973, 974)
    )
    done = [
        *walk.read(ScriptedInspectionModel(answer(number_seen="971")), clean),
        # Found in the order the model gave them: vehicles, then the lawn.
        *walk.read(
            ScriptedInspectionModel(
                answer(
                    number_seen="972",
                    found=[found(VEHICLES, BOAT), found(LAWN, SEEN)],
                )
            ),
            two,
        ),
        *walk.read(ScriptedInspectionModel(declines(BEHIND_A_VAN)), covered),
        *walk.read(
            ScriptedInspectionModel(answer(number_seen="7", found=[found(LAWN, SEEN)])),
            misnumbered,
        ),
    ]
    set_company(walk.company_id)
    assert [(one.state, one.disposition) for one in done] == [
        ("read", "read_nothing"),
        ("read", "read_findings"),
        ("read", "declined"),
        ("read", "wrong_number"),
    ]
    nothing, proposed, declined, wrong = done
    readings = PhotographReading.objects.in_bulk([one.reading_id for one in done])
    agent = Agent.objects.get(name=AGENT_NAME)
    of_agent = {"id": str(agent.id), "name": "Inspection agent"}
    by_kind = dict(
        PhotographReadingProposal.objects.filter(
            reading_id=proposed.reading_id
        ).values_list("kind", "proposal_id")
    )
    assert set(by_kind) == {LAWN, VEHICLES}
    assert set(by_kind.values()) == set(proposed.proposal_ids)

    client = ApiClient()
    assert client.login("admin@example.com").status_code == 200

    def item(read: Any, home: str, outcome: str, detail: dict[str, Any]) -> Any:
        return {
            "id": _run_id(read.reading_id),
            "kind": "photograph_reading",
            "agent": of_agent,
            # The association, the home and the day the round was walked.
            "subject": [ASSOCIATION, home, WALKED],
            "outcome": outcome,
            "started_at": iso_utc(readings[read.reading_id].created_at),
            "detail": detail,
        }

    # Three runs, newest first, and none for the reading that found
    # nothing. The company holds no other agent's run.
    body = _listed(client)
    assert body["next_cursor"] is None
    assert body["items"] == [
        item(
            wrong,
            "0974",
            "needs_person",
            # Why it stopped, and the digits that were read.
            _step("read_photograph", [NOT_THIS_HOMES, "7"], "flagged"),
        ),
        item(
            declined,
            "0973",
            "needs_person",
            _step("read_photograph", BEHIND_A_VAN, "flagged"),
        ),
        item(
            proposed,
            "0972",
            "finding_proposed",
            # What waits in it: the last of its proposed findings.
            _step("propose_finding", VEHICLES, "waiting"),
        ),
    ]
    assert client.get(f"{LIST}/{_run_id(nothing.reading_id)}").status_code == 404
    set_company(walk.company_id)
    assert readings[nothing.reading_id].outcome == "nothing_found"

    # The run that proposed, whole: the photograph in its round, the kinds
    # found in the order of the kinds, a step for each finding, and the
    # runner's calls for this photograph, oldest first.
    run = _run(client, _run_id(proposed.reading_id))
    trail = run.pop("trail")
    assert run == {
        "id": _run_id(proposed.reading_id),
        "kind": "photograph_reading",
        "agent": of_agent,
        "outcome": "finding_proposed",
        "trigger": {
            "kind": "inspection_photograph",
            "association": {"id": str(walk.association_id), "name": ASSOCIATION},
            "unit": {
                "id": str(readings[proposed.reading_id].photograph.unit_id),
                "label": "0972",
            },
            "walked_on": WALKED,
            "round_id": str(walk.taylor.second_round),
            "photograph_id": str(two),
        },
        "model": "scripted",
        "prompt_version": "v3",
        "started_at": iso_utc(readings[proposed.reading_id].created_at),
        "steps": [
            _step("read_photograph", [LAWN, VEHICLES], "done"),
            _step("propose_finding", LAWN, "waiting"),
            _step("propose_finding", VEHICLES, "waiting"),
        ],
    }
    assert [
        (entry["actor_label"], entry["command_name"], entry["outcome"])
        for entry in trail
    ] == [
        ("Inspection agent", "record_inspection_finding", "proposed"),
        ("Inspection agent", "record_inspection_finding", "proposed"),
        ("system", "log_photograph_reading", "executed"),
    ]
    # The runs that stopped: one step, and the one call that logged it.
    for read, photograph_id, result in (
        (declined, covered, BEHIND_A_VAN),
        (wrong, misnumbered, [NOT_THIS_HOMES, "7"]),
    ):
        stopped = _run(client, _run_id(read.reading_id))
        assert stopped["outcome"] == "needs_person"
        assert stopped["steps"] == [_step("read_photograph", result, "flagged")]
        assert stopped["trigger"]["photograph_id"] == str(photograph_id)
        assert _trail(client, _run_id(read.reading_id)) == [
            ("system", "log_photograph_reading", "executed")
        ]

    # A person approves the lawn's finding and rejects the vehicles': each
    # step says who decided and on which day, and the trail gains the
    # decisions.
    set_company(walk.company_id)
    for name, kind in (("approve_proposal", LAWN), ("reject_proposal", VEHICLES)):
        executed(name, {"proposal_id": str(by_kind[kind])}, walk.admin)
    days = {kind: _decided_on(proposal_id) for kind, proposal_id in by_kind.items()}
    decided = _run(client, _run_id(proposed.reading_id))
    assert decided["outcome"] == "finding_recorded"
    assert decided["steps"] == [
        _step("read_photograph", [LAWN, VEHICLES], "done"),
        _step("propose_finding", [LAWN, "admin@example.com", days[LAWN]], "done"),
        _step(
            "propose_finding",
            [VEHICLES, "admin@example.com", days[VEHICLES]],
            "flagged",
        ),
    ]
    assert _trail(client, _run_id(proposed.reading_id)) == [
        ("Inspection agent", "record_inspection_finding", "proposed"),
        ("Inspection agent", "record_inspection_finding", "proposed"),
        ("system", "log_photograph_reading", "executed"),
        # An approval carries the finding out, as the person who approved.
        ("admin@example.com", "record_inspection_finding", "executed"),
        ("admin@example.com", "approve_proposal", "executed"),
        ("admin@example.com", "reject_proposal", "executed"),
    ]
    (shown,) = [
        one
        for one in _listed(client)["items"]
        if one["id"] == _run_id(proposed.reading_id)
    ]
    assert (shown["outcome"], shown["detail"]) == (
        "finding_recorded",
        decided["steps"][-1],
    )
    # No step and no item holds a word of an observation.
    everything = str(_listed(client)) + str(decided["steps"])
    for word in ("quokka", "Okapi", BOAT, SEEN):
        assert word not in everything, word

    # Another agent proposes a finding on the photograph that was handed
    # over: the run's outcome follows the photograph, and the proposal is
    # no step of the run and in no trail of it, since the reading names
    # none.
    set_company(walk.company_id)
    borrowed = executed("create_agent", {"name": "Borrowed Agent"}, walk.admin)
    theirs_waits = run_command(
        "record_inspection_finding",
        {"photograph_id": str(covered), "kind": LAWN, "observation": SEEN},
        agent_actor(UUID(borrowed["agent_id"])),
    )
    assert theirs_waits.outcome == "proposed"
    handed = _run(client, _run_id(declined.reading_id))
    assert handed["outcome"] == "finding_proposed" == _state(client, covered)
    assert handed["agent"] == of_agent
    assert handed["steps"] == [_step("read_photograph", BEHIND_A_VAN, "flagged")]
    assert _trail(client, _run_id(declined.reading_id)) == [
        ("system", "log_photograph_reading", "executed")
    ]

    # The fence. The other company has a run of its own, logged as the
    # runner logs one: neither company lists or answers the other's.
    other = build_world(two_companies.a)
    record_rule(other, LAWN)
    theirs = added(
        system(other),
        start_round(other, WALKED),
        other.fresh_unit(),
        png(tail=b"theirs"),
    )
    their_run = _run_id(log_reading(other, theirs, "declined"))
    as_other = other.client("read_only")
    assert set(_readings_listed(as_other)) == {their_run}
    assert _run(as_other, their_run)["outcome"] == "needs_person"
    ours = {_run_id(one.reading_id) for one in (proposed, declined, wrong)}
    assert set(_readings_listed(client)) == ours
    assert client.get(f"{LIST}/{their_run}").status_code == 404
    for run_id in ours:
        assert as_other.get(f"{LIST}/{run_id}").status_code == 404, run_id


# --- A run's outcome is its photograph's state --------------------------------------


@pytest.mark.django_db
def test_a_runs_outcome_is_its_photographs_state(world: World) -> None:
    """protects=acceptance criterion 16 and work rule 2: what a run of a
    photograph's reading came to is that photograph's state, by the one
    rule of `inspections/status.py`, in the list and in the run's own
    reading alike, whatever a person or another agent did since the
    reading;
    fails_when=for a reading in any of the cases below the run's outcome,
    in the list or in its own reading, is not the state the photograph's
    own reading answers, or not the state written out here: a proposed
    finding that waits; one a person approved; one a person rejected; one
    whose violation was closed as withdrawn, before and after a person
    looked; a photograph handed to a person, as it stands, with another
    agent's proposal that waits and after it was rejected, with a finding
    a person recorded by hand, and after a person's look; a reading that
    was blocked after one finding was proposed, before and after that
    proposal was rejected; and two findings of which one is approved while
    the other waits and then is rejected. As when the outcome is worked
    out from the reading's own outcome or from its own proposals alone;
    no_claim=the readings are logged as the runner logs them, by the
    system actor, for the fixture's agent. `not_read` is the state of a
    photograph with no reading, which has no run: it is never a run's
    outcome, and nothing is held of it here.
    """
    company = world.company
    record_rule(world, LAWN)
    record_rule(world, VEHICLES)
    walked = start_round(world, WALKED)
    client = world.client("read_only")

    def photograph() -> UUID:
        return added(
            system(world),
            walked,
            world.fresh_unit(),
            png(tail=str(world.number()).encode()),
        )

    runs: dict[str, tuple[UUID, UUID]] = {}

    def proposed(name: str, kinds: tuple[str, ...] = (LAWN,)) -> dict[str, UUID]:
        photograph_id = photograph()
        reading_id, proposals = read_with_findings(world, photograph_id, kinds)
        runs[name] = (photograph_id, reading_id)
        return proposals

    def handed(name: str) -> UUID:
        photograph_id = photograph()
        runs[name] = (photograph_id, log_reading(world, photograph_id, "declined"))
        return photograph_id

    def outcomes() -> dict[str, str]:
        """Each run's outcome, which must be the same in the list and in
        the run's own reading, and the state its photograph's own reading
        answers."""
        listed = _readings_listed(client)
        assert set(listed) == {_run_id(reading_id) for _, reading_id in runs.values()}
        held = {}
        for name, (photograph_id, reading_id) in runs.items():
            state = _state(client, photograph_id)
            assert listed[_run_id(reading_id)]["outcome"] == state, name
            assert _run(client, _run_id(reading_id))["outcome"] == state, name
            held[name] = state
        set_company(company.id)
        return held

    proposed("waits")
    approved(world, proposed("approved")[LAWN])
    rejected(world, proposed("rejected")[LAWN])
    taken_back = approved(world, proposed("taken back")[LAWN])
    close_as_withdrawn(world, taken_back["violation_id"])
    handed("handed over")
    other = second_agent(world, "Borrowed Agent")
    others = propose_finding(world, handed("another agent's proposal"), agent=other)
    record_finding(world, handed("found by hand"))
    look(world, handed("looked at"))
    # A reading that was blocked after its first finding was proposed.
    blocked_photograph = photograph()
    first = propose_finding(world, blocked_photograph)
    runs["blocked"] = (
        blocked_photograph,
        log_reading(
            world,
            blocked_photograph,
            "blocked",
            reason="blocked_off",
            proposals=[{"kind": LAWN, "proposal_id": str(first)}],
        ),
    )
    both = proposed("two kinds", (LAWN, VEHICLES))
    approved(world, both[LAWN])

    assert outcomes() == {
        "waits": "finding_proposed",
        "approved": "finding_recorded",
        # Its reading stands: the photograph was read, and nothing waits.
        "rejected": "nothing_found",
        # A finding that was taken back, and nobody has looked.
        "taken back": "needs_person",
        "handed over": "needs_person",
        # A proposal that waits comes first, whoever made it.
        "another agent's proposal": "finding_proposed",
        "found by hand": "finding_recorded",
        "looked at": "nothing_found",
        "blocked": "finding_proposed",
        # One of the two still waits.
        "two kinds": "finding_proposed",
    }
    # The blocked run: why it stopped, and the finding proposed before.
    blocked = _run(client, _run_id(runs["blocked"][1]))
    assert blocked["steps"] == [
        _step("read_photograph", "blocked_off", "flagged"),
        _step("propose_finding", LAWN, "waiting"),
    ]
    # Another agent's proposal is no step of the run: the run says what
    # its own reading did.
    borrowed = _run(client, _run_id(runs["another agent's proposal"][1]))
    assert borrowed["steps"] == [
        _step("read_photograph", "The yard and the driveway cannot be seen.", "flagged")
    ]

    # A person decides once more.
    set_company(company.id)
    look(world, runs["taken back"][0])
    rejected(world, others)
    rejected(world, first)
    rejected(world, both[VEHICLES])
    assert outcomes() == {
        "waits": "finding_proposed",
        "approved": "finding_recorded",
        "rejected": "nothing_found",
        "taken back": "nothing_found",
        "handed over": "needs_person",
        "another agent's proposal": "needs_person",
        "found by hand": "finding_recorded",
        "looked at": "nothing_found",
        "blocked": "needs_person",
        "two kinds": "finding_recorded",
    }


# --- What is no run -----------------------------------------------------------------


@pytest.mark.django_db
def test_a_withdrawn_photographs_reading_is_no_run_and_only_a_runs_own_id_answers(
    world: World,
) -> None:
    """protects=acceptance criterion 16 and work rule 3: a reading is a
    run under one id of one form, and what is no run is neither listed nor
    answered: a reading that found nothing, and the reading of a
    photograph that was withdrawn;
    fails_when=the reading of a withdrawn photograph is still listed or
    its id still answers 200; a reading that found nothing is listed or
    answered, also after a person looked at its photograph; the id of a
    reading answers under another kind, written with an underscore, in
    upper case, with no id or with its photograph's id; the id of a row of
    another kind's table answers as a reading; or the run that stays is
    lost with them;
    no_claim=the readings are logged as the runner logs them. A withdrawn
    photograph's reading is still counted on the agent's card, which
    `test_inspection_card.py` holds.
    """
    company = world.company
    record_rule(world, LAWN)
    walked = start_round(world, WALKED)
    client = world.client("manager")

    def handed_over() -> tuple[UUID, UUID]:
        photograph_id = added(
            system(world),
            walked,
            world.fresh_unit(),
            png(tail=str(world.number()).encode()),
        )
        return photograph_id, log_reading(world, photograph_id, "declined")

    stays_photograph, stays = handed_over()
    gone_photograph, gone = handed_over()
    clean_photograph = added(
        system(world), walked, world.fresh_unit(), png(tail=b"clean")
    )
    clean = log_reading(world, clean_photograph, "read_nothing")
    assert set(_readings_listed(client)) == {_run_id(stays), _run_id(gone)}
    assert _run(client, _run_id(gone))["outcome"] == "needs_person"
    assert client.get(f"{LIST}/{_run_id(clean)}").status_code == 404

    # The photograph is withdrawn: its reading is no run any more.
    set_company(company.id)
    executed(
        WITHDRAW,
        {"photograph_id": str(gone_photograph), "why": "Of another home."},
        system(world),
    )
    assert set(_readings_listed(client)) == {_run_id(stays)}
    assert client.get(f"{LIST}/{_run_id(gone)}").status_code == 404
    assert client.get(f"{LIST}/{_run_id(gone)}").json() == {"detail": "not found"}
    # A look at the clean photograph makes its reading no run either.
    set_company(company.id)
    look(world, clean_photograph)
    assert set(_readings_listed(client)) == {_run_id(stays)}
    assert client.get(f"{LIST}/{_run_id(clean)}").status_code == 404
    set_company(company.id)
    assert PhotographReading.objects.filter(pk__in=[gone, clean]).count() == 2

    # One run has one id. Everything else answers 404.
    coding_id = InvoiceCoding.objects.values_list("id", flat=True).get(
        email_id=company.email_id
    )
    assert _run(client, f"invoice-coding:{coding_id}")["kind"] == "invoice_coding"
    for not_a_run in (
        f"photograph_reading:{stays}",
        f"Photograph-Reading:{stays}",
        f"photograph-reading:{str(stays).upper()}",
        f"photograph-reading:{stays_photograph}",
        f"photograph-reading:{coding_id}",
        f"photograph-reading:{uuid4()}",
        f"invoice-coding:{stays}",
        f"questionnaire-draft:{stays}",
        f"board-report-draft:{stays}",
        f"photograph-reading:{stays}:lawn",
        "photograph-reading:",
        "photograph-reading",
        str(stays),
    ):
        assert client.get(f"{LIST}/{not_a_run}").status_code == 404, not_a_run
    assert _run(client, _run_id(stays))["trigger"]["photograph_id"] == str(
        stays_photograph
    )


# --- The statements -----------------------------------------------------------------


@pytest.mark.django_db
def test_the_list_asks_the_same_for_two_readings_as_for_fifty(world: World) -> None:
    """protects=acceptance criterion 16 and work rules 1 and 6: the runs'
    list asks the database the same number of times for a page of two
    readings as for a page of fifty, and reads: it writes no row and no
    audit entry;
    fails_when=a page of fifty readings sends a statement more than a page
    of two, as when a run's outcome, its findings, its home, its round or
    its association is read run by run; the readings of a page are read
    with more than one statement, the findings they name with more than
    one, or what their outcomes are worked out from with more than one;
    that last statement is not built with the fragment of the one rule
    that counts the proposals that wait; the list sends a statement that
    changes a row other than the session's, takes a lock, or leaves
    another row or another audit entry behind;
    no_claim=sixty readings that are runs, of photographs of six homes in
    one round: forty handed to a person and twenty with a proposed
    finding, of which a person approved seven and rejected seven, and six
    wait. The page of two holds a reading whose finding was decided and
    one that names none; the page of fifty holds all four. A page none of
    whose runs names a proposal sends fewer statements, and how many a
    page sends is in the build's notes and is not held here: it moves with
    every statement another kind gains.
    """
    company = world.company
    record_rule(world, LAWN)
    walked = start_round(world, WALKED)
    homes = [world.fresh_unit() for _ in range(6)]
    made: list[str] = []
    for number in range(60):
        photograph_id = added(
            system(world), walked, homes[number % 6], png(tail=str(number).encode())
        )
        if number % 3 != 2:
            made.append(_run_id(log_reading(world, photograph_id, "declined")))
            continue
        reading_id, proposals = read_with_findings(world, photograph_id)
        made.append(_run_id(reading_id))
        # Of every three readings that proposed, one finding is approved,
        # one is rejected and one waits.
        decision = (number // 3) % 3
        if decision == 0:
            approved(world, proposals[LAWN])
        elif decision == 1:
            rejected(world, proposals[LAWN])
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
    # Newest first, and every run of both pages is a reading's.
    assert [item["id"] for item in two] == made[::-1][:2]
    assert [item["id"] for item in fifty] == made[::-1][:50]
    assert {item["kind"] for item in fifty} == {KIND}
    assert Counter(item["outcome"] for item in two) == {
        "needs_person": 1,
        "nothing_found": 1,
    }
    assert Counter(item["outcome"] for item in fifty) == {
        "needs_person": 33,
        "finding_recorded": 6,
        "nothing_found": 6,
        "finding_proposed": 5,
    }
    # The same number of statements for two as for fifty.
    assert len(few) == len(many)
    for statements in (few, many):
        # The page's readings, each with its photograph, its round and its
        # home; the findings they name; and what their outcomes are worked
        # out from: one statement each.
        assert sum('FROM "photograph_reading" ' in sql for sql in statements) == 1
        assert (
            sum('FROM "photograph_reading_proposal"' in sql for sql in statements) == 1
        )
        (inputs,) = [sql for sql in statements if "FROM inspection_photograph p" in sql]
        assert "photograph_look" in inputs
        assert "inspection_finding" in inputs
        assert "record_inspection_finding" in inputs
        # The Homeowner assistant's readings, of which this world holds
        # none, are read with their home as well, by a statement of theirs,
        # and so are the Architectural request agent's.
        (of_questions,) = [s for s in statements if 'FROM "assistant_reading"' in s]
        (of_changes,) = [s for s in statements if 'FROM "architectural_reading"' in s]
        of_readings = [
            sql for sql in statements if sql not in (of_questions, of_changes)
        ]
        for table in ("inspection_round", "inspection_photograph", "unit"):
            assert sum(f'JOIN "{table}"' in sql for sql in of_readings) == 1, table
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
