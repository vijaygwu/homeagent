"""The pass, the schedule and the worker on a Temporal server of the
tests' own (docs/specs/s2-work-on-temporal.md, "The schedule, the pass
and the worker"): what a pass calls and returns, what the schedule is,
what `--once` makes, and what the workflow's file imports.

No test here asks for a database, and none commits: the step's function
is the test's own, which keeps the names it was handed and returns the
code the test scripted. The tests that run the worker with the agents'
real commands stand in the file beside this one.

The server is started once for this file, from the CLI's binary that
`server/Dockerfile` copies into the image, on ports the SDK chooses, so
that two workers of pytest-xdist can each run one. No test reaches the
development stack's `temporal` service or the network. Each test is a
plain function that runs its coroutine with `asyncio.run`, and connects
a client of its own in that loop. No test sleeps, but to wait on its own
server for a state it names, with a limit.
"""

import ast
import asyncio
import base64
import json
import sys
import threading
import time
from collections.abc import Awaitable, Callable, Iterator
from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path
from typing import Any, ClassVar
from uuid import UUID, uuid4

import pytest
from django.core.management.base import CommandError
from google.protobuf.json_format import MessageToDict
from temporalio import activity
from temporalio.client import (
    Client,
    ScheduleActionExecutionStartWorkflow,
    ScheduleActionStartWorkflow,
    ScheduleOverlapPolicy,
    WorkflowExecutionStatus,
    WorkflowHistory,
)
from temporalio.service import RPCError, RPCStatusCode
from temporalio.worker import Replayer
from temporalio.workflow import NondeterminismError

from agents import work_pass
from agents.tests.work_pass_changed import (
    ExchangesTwoAgents,
    HandsOnAnotherArgumentAndTimeout,
    LeavesAnAgentOut,
)
from agents.tests.work_support import LIMIT, NEVER_DUE, a_server, until
from agents.work import AGENT_NAMES, ENDINGS, Work
from agents.work_pass import (
    ACTIVITY_TIMEOUT,
    LOST,
    PASS_TIMEOUT,
    WORKFLOW,
    AgentsPass,
)
from agents.work_temporal import Carrier

Json = dict[str, Any]
SERVER = Path(__file__).resolve().parents[2]
# The recorded histories of the workflow, which a test replays.
HISTORIES = Path(__file__).resolve().parent / "histories"


@pytest.fixture(scope="module")
def server() -> Iterator[str]:
    """A Temporal server for this file's tests, started once from the
    image's own binary, with no download: its address."""
    yield from a_server()


@dataclass
class Scripted:
    """The step's function of a test, in the real one's place: it keeps
    each name it was handed, waits where the test holds that name, and
    returns the code the test scripted for it, `returned` unless given."""

    codes: dict[str, str] = field(default_factory=dict)
    calls: list[str] = field(default_factory=list)
    held: dict[str, threading.Event] = field(default_factory=dict)
    reached: threading.Event = field(default_factory=threading.Event)
    # Each step's beginning and end, and each line its worker printed, in
    # the order they came.
    order: list[str] = field(default_factory=list)
    # The workflow id of the pass each call was a step of, as the activity
    # itself was told it.
    passes: list[str] = field(default_factory=list)
    # The names of the steps that waited for the test to let them go, each
    # added as it began to wait.
    holding: list[str] = field(default_factory=list)

    def __call__(self, work: Work, name: str) -> str:
        self.calls.append(name)
        told = activity.info().workflow_id if activity.in_activity() else None
        self.passes.append(told or "")
        self.order.append(f"{name} begins")
        self.reached.set()
        release = self.held.get(name)
        if release is not None:
            self.holding.append(name)
            assert release.wait(LIMIT), f"{name} was never released"
        self.order.append(f"{name} ends")
        return self.codes.get(name, "returned")


@dataclass
class Started:
    """One worker of a test: its dealings with Temporal, its scripted
    steps and what it printed."""

    carrier: Carrier
    steps: Scripted
    lines: list[str]
    stop: asyncio.Event
    running: "asyncio.Future[None] | None" = None

    @property
    def company_id(self) -> UUID:
        return self.carrier.work.company_id

    def run(self) -> "asyncio.Future[None]":
        """Start the worker beside the test, in the test's event loop."""
        self.running = asyncio.ensure_future(self.carrier.run())
        return self.running


# Every worker the test in hand built, so that none outlives it.
BUILT: list[Started] = []


def play(scene: Callable[[], Awaitable[None]]) -> None:
    """Run a test's coroutine in an event loop of its own. However it
    ends, every worker the test started beside itself is told to stop,
    its held steps are let go, and it is waited for, before the loop is
    closed: a test that fails must end as a failure. A worker that is
    cancelled with its loop, and not stopped, waits for a step nobody
    lets go and can leave the SDK's shutdown half done, and the run then
    hangs where it should fail."""

    async def whole() -> None:
        try:
            await scene()
        finally:
            for one in BUILT:
                for release in one.steps.held.values():
                    release.set()
                one.stop.set()
            beside = [one.running for one in BUILT if one.running is not None]
            BUILT.clear()
            if beside:
                await asyncio.wait(beside, timeout=LIMIT)
            for running in beside:
                if not running.done():
                    running.cancel()
                elif not running.cancelled():
                    # Looked at, so that asyncio does not say it never was.
                    running.exception()

    asyncio.run(whole())


def started(
    address: str,
    agents: tuple[str, ...] = ("close", "invoice"),
    *,
    interval: int | None = None,
    company_id: UUID | None = None,
    steps: Scripted | None = None,
    call: Callable[..., Any] | None = None,
    **handed_in: Any,
) -> Started:
    """A worker for a company of the test's own, with the stand-in, so
    that it is built without a limit for the day; its steps are the
    test's. Where the test hands in `call`, the step is the real one,
    `call_agent`, and `call` stands in the place of `call_command`.
    Called inside the test's event loop."""
    lines: list[str] = []
    steps = steps or Scripted()
    stop = asyncio.Event()

    def write(line: str) -> None:
        lines.append(line)
        steps.order.append(line)

    if call is None:
        work = Work(company_id or uuid4(), agents, stand_in=True, write=write)
        handed_in.setdefault("step", steps)
    else:
        work = Work(
            company_id or uuid4(),
            agents,
            stand_in=True,
            write=write,
            call=call,
            close_connections=lambda: None,
        )
    carrier = Carrier(work, address, interval, stop, **handed_in)
    built = Started(carrier, steps, lines, stop)
    BUILT.append(built)
    return built


def decoded(payload: Any) -> Any:
    """What a payload of the SDK's own converter holds, as JSON gives
    it."""
    return json.loads(payload.data)


def payloads_of(history: Json) -> list[Any]:
    """Every payload of a history, in the JSON form the SDK gives it:
    each object that holds `metadata` and `data` and nothing else, with
    its data decoded."""
    found: list[Any] = []

    def walk(value: Any) -> None:
        if isinstance(value, dict):
            if set(value) == {"metadata", "data"}:
                found.append(json.loads(base64.b64decode(value["data"])))
                return
            for inner in value.values():
                walk(inner)
        elif isinstance(value, list):
            for inner in value:
                walk(inner)

    walk(history)
    return found


# --- The workflow's file (criterion 19) ---------------------------------------------


def test_the_workflows_file_imports_temporalio_and_the_standard_library_alone() -> None:
    """protects=the file the workflow's sandbox imports anew for every run
    brings in nothing of Django or of this project, and neither does the
    package it stands in (criterion 19; worker rule 9);
    fails_when=`agents/work_pass.py` imports a module that is neither
    `temporalio` nor of the standard library, by any form of import, at
    its top or inside a function, or `agents/__init__.py` holds anything
    but one docstring;
    no_claim=the two files are read by their syntax; a module that is
    imported by its name as a text is not seen.
    """
    tree = ast.parse((SERVER / "agents" / "work_pass.py").read_text())
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            # A relative import would be of this project.
            assert node.level == 0 and node.module is not None
            imported.add(node.module.split(".")[0])
    assert imported == {"math", "datetime", "typing", "temporalio"}
    assert imported - {"temporalio"} <= sys.stdlib_module_names

    package = ast.parse((SERVER / "agents" / "__init__.py").read_text())
    (only,) = package.body
    assert isinstance(only, ast.Expr) and isinstance(only.value, ast.Constant)
    assert isinstance(only.value.value, str)


def test_a_value_that_is_no_positive_number_is_taken_as_the_two_hours() -> None:
    """protects=a pass that is handed anything but a positive number for
    its activities' timeout still gives each step the two hours
    (the spec's "The pass is a workflow");
    fails_when=`timeout_of` gives another value than `ACTIVITY_TIMEOUT`
    for nothing, a text, a truth value, zero, a negative, a number that is
    not finite, a list or an object, or does not give a positive whole or
    broken number back as it came;
    no_claim=the function alone; that a pass hands its activities the
    value is held by the test of an activity that times out.
    """
    assert ACTIVITY_TIMEOUT == 7_200 and PASS_TIMEOUT == 86_400
    for odd in (None, "60", True, False, 0, -1, 0.0, -0.5, [60], {"a": 1}):
        assert work_pass.timeout_of(odd) == ACTIVITY_TIMEOUT, odd
    for odd in (float("nan"), float("inf"), float("-inf")):
        assert work_pass.timeout_of(odd) == ACTIVITY_TIMEOUT
    assert work_pass.timeout_of(1) == 1
    assert work_pass.timeout_of(0.5) == 0.5
    assert work_pass.timeout_of(7_200) == ACTIVITY_TIMEOUT


# --- The recorded history (criterion 19) --------------------------------------------


def recorded_histories() -> list[Path]:
    """Every recorded history of the workflow, by its file's name."""
    return sorted(HISTORIES.glob("*.json"))


def test_every_recorded_history_replays_against_the_workflow() -> None:
    """protects=a change to the pass's steps that an open pass could not
    live through is seen before it is merged: the workflow is held to
    every history that was recorded of it (criterion 19; worker rule 9);
    fails_when=the folder of the histories does not hold
    `agents-pass-v1.json`, a file of it is no history of `AgentsPass`,
    the first is not one pass of the six agents there were when it was
    recorded, in the table's order, each step an activity `call_agent` whose id is its agent's name, or the
    SDK's replay of any of them against the workflow reports a failure;
    no_claim=a replay holds which activities the workflow calls, by type
    and id, and in which order, and nothing of their arguments or
    timeouts. It needs no server.
    """
    files = recorded_histories()
    assert [path.name for path in files][:1] == ["agents-pass-v1.json"]
    first = json.loads(files[0].read_text())
    scheduled = [
        event["activityTaskScheduledEventAttributes"]
        for event in first["events"]
        if event["eventType"] == "EVENT_TYPE_ACTIVITY_TASK_SCHEDULED"
    ]
    # The homeowner assistant and the architectural request agent, now the
    # first two, came after it was recorded: a pass's agents are an argument
    # of the workflow.
    assert AGENT_NAMES[:2] == ("homeowner_assistant", "architectural_request")
    assert [step["activityId"] for step in scheduled] == list(AGENT_NAMES[2:])
    assert {step["activityType"]["name"] for step in scheduled} == {"call_agent"}
    assert {step["retryPolicy"]["maximumAttempts"] for step in scheduled} == {1}
    assert {step["startToCloseTimeout"] for step in scheduled} == {"7200s"}
    assert all(
        "heartbeatTimeout" not in step or step["heartbeatTimeout"] == "0s"
        for step in scheduled
    )

    async def scene() -> None:
        for path in files:
            history = WorkflowHistory.from_json(path.stem, path.read_text())
            started_as = history.events[0].workflow_execution_started_event_attributes
            assert started_as.workflow_type.name == WORKFLOW, path.name
            await Replayer(workflows=[AgentsPass]).replay_workflow(history)

    play(scene)


@pytest.mark.parametrize("changed", [LeavesAnAgentOut, ExchangesTwoAgents])
def test_a_pass_that_leaves_an_agent_out_or_exchanges_two_does_not_replay(
    changed: type,
) -> None:
    """protects=the replay is a check that can fail: a workflow that no
    longer calls the agents the recorded pass called, in its order, is
    refused (criterion 19);
    fails_when=a workflow registered as `AgentsPass` that leaves the
    first agent out, or one that calls the first two in each other's
    place, replays against `agents-pass-v1.json` without the SDK's error
    of a workflow that is not what its history holds;
    no_claim=the two changed workflows are the tests' own, in
    `work_pass_changed.py`; the same two changes were made to the real
    file in a copy, which the progress file records.
    """
    path = HISTORIES / "agents-pass-v1.json"

    async def scene() -> None:
        history = WorkflowHistory.from_json(path.stem, path.read_text())
        with pytest.raises(NondeterminismError):
            await Replayer(workflows=[changed]).replay_workflow(history)

    play(scene)


def test_a_changed_argument_or_timeout_still_replays() -> None:
    """protects=what the replay does not hold is said and shown, so that
    nobody takes it for more than it is: an activity's argument and its
    timeout are no part of it (the spec's "Changing the pass");
    fails_when=a workflow that calls the same activities under the same
    ids in the same order, each with another argument and another
    timeout, is refused by the replay;
    no_claim=the changed workflow is the tests' own.
    """
    path = HISTORIES / "agents-pass-v1.json"

    async def scene() -> None:
        history = WorkflowHistory.from_json(path.stem, path.read_text())
        await Replayer(workflows=[HandsOnAnotherArgumentAndTimeout]).replay_workflow(
            history
        )

    play(scene)


# --- One pass (criteria 1 and 7) ----------------------------------------------------


def test_one_pass_calls_the_steps_of_its_agents_in_order_and_makes_no_schedule(
    server: str,
) -> None:
    """protects=`--once` makes one pass and no schedule; the pass calls
    the step of each agent it was started with, in the order handed, once
    each, returns each name with its code, and is started with the
    execution timeout of a day (criteria 1 and 7);
    fails_when=a step is called twice, left out or out of order, the
    pass's result is not the pairs of a name and its step's code, the
    worker makes a schedule of its company's id, the pass is started with
    another execution timeout than a day or with other arguments than the
    names and the number of the two hours, its workflow id is not the
    company's with `once` and the twelve digits of its queue, the queue is
    not the company's with twelve hex digits, or the worker does not print
    its last line;
    no_claim=the steps are the test's own and call no command.
    """

    async def scene() -> None:
        agents = ("close", "lender", "report")
        one = started(server, agents)
        await asyncio.wait_for(one.carrier.run(), LIMIT)
        assert one.steps.calls == list(agents)
        assert one.lines == ["work: stopped after 1 passes"]

        company = str(one.company_id)
        queue = one.carrier.task_queue
        digits = queue.removeprefix(f"work-{company}-")
        assert len(digits) == 12 and all(
            digit in "0123456789abcdef" for digit in digits
        )
        assert one.carrier.once_id == f"work-{company}-once-{digits}"

        client = await Client.connect(server)
        handle = client.get_workflow_handle(one.carrier.once_id)
        result = await asyncio.wait_for(handle.result(), LIMIT)
        assert result == [[name, "returned"] for name in agents]
        history = await handle.fetch_history()
        first = history.events[0].workflow_execution_started_event_attributes
        assert first.workflow_type.name == WORKFLOW == "AgentsPass"
        assert first.task_queue.name == queue
        assert first.workflow_execution_timeout.ToTimedelta() == timedelta(days=1)
        assert [decoded(payload) for payload in first.input.payloads] == [
            list(agents),
            7_200,
        ]
        # No schedule of the company's id, by the server's own description:
        # its list of the schedules can lag behind one that was just made.
        assert not await has_a_schedule(client, company)

    play(scene)


@pytest.mark.parametrize(
    ("codes", "line"),
    [
        ({"invoice": "stopped"}, "work: 1 of the 3 agents met trouble"),
        ({"close": "failed", "report": LOST}, "work: 2 of the 3 agents met trouble"),
        (
            {
                "close": "ledger_unreadable",
                "invoice": "call_failed",
                "report": "nothing_called",
            },
            "work: 3 of the 3 agents met trouble",
        ),
    ],
)
def test_one_pass_ends_with_an_error_where_a_step_met_trouble(
    server: str, codes: dict[str, str], line: str
) -> None:
    """protects=`--once` ends with a `CommandError` where a step's code is
    trouble or `lost`, so that whatever runs it on a schedule of its own
    sees the exit (criterion 7);
    fails_when=a pass in which a step returned `stopped`, `failed`,
    `ledger_unreadable`, `call_failed`, `nothing_called` or `lost` ends
    without a `CommandError`, the error's line does not count those steps
    of the pass's agents, the other steps are not called, or the worker's
    last line is not printed before it;
    no_claim=the steps are the test's own.
    """

    async def scene() -> None:
        one = started(server, ("close", "invoice", "report"), steps=Scripted(codes))
        with pytest.raises(CommandError) as refused:
            await asyncio.wait_for(one.carrier.run(), LIMIT)
        assert str(refused.value) == line
        assert one.steps.calls == ["close", "invoice", "report"]
        assert one.lines == ["work: stopped after 1 passes"]

    play(scene)


@pytest.mark.parametrize("code", ["returned", "resting", "day_limit", "not_run"])
def test_one_pass_ends_well_where_no_step_met_trouble(server: str, code: str) -> None:
    """protects=`--once` ends well where no step's code is trouble or
    `lost`: an agent that rests, one the day's limit kept from a call and
    a name the worker does not run are no trouble (criterion 7);
    fails_when=a pass whose steps returned `returned`, `resting`,
    `day_limit` or `not_run` ends with a `CommandError`;
    no_claim=the steps are the test's own; the ten codes are the nine of
    `ENDINGS` and `lost`, which the test holds.
    """
    assert len({*ENDINGS, LOST}) == 10

    async def scene() -> None:
        one = started(server, steps=Scripted({"close": code, "invoice": code}))
        await asyncio.wait_for(one.carrier.run(), LIMIT)
        assert one.lines == ["work: stopped after 1 passes"]

    play(scene)


# --- The schedule (criterion 16) ----------------------------------------------------


def test_the_schedule_is_what_the_spec_says_and_starts_no_pass_while_one_runs(
    server: str,
) -> None:
    """protects=a company has one schedule, which starts a pass on its
    worker's own task queue every `--interval` seconds, never a second
    while one runs, and makes up no time missed by more than a minute
    (criterion 16);
    fails_when=the schedule read back from the server has another id than
    the company's, starts another workflow than `AgentsPass`, on another
    queue than the worker's own, with other arguments than the names of
    the agents and the number of the two hours, with another execution
    timeout than a day, has more than one interval or another than
    `--interval` seconds, another overlap policy than `SKIP` or another
    catch-up window than a minute; or a second pass starts while the test
    holds one open and two times of the schedule pass;
    no_claim=the steps are the test's own; the times that passed are
    counted by the server, as the passes it skipped for overlap.
    """

    async def scene() -> None:
        # The four agents the stand-in runs with no folder.
        agents = AGENT_NAMES[2:6]
        steps = Scripted(held={"close": threading.Event()})
        one = started(server, agents, interval=1, steps=steps)
        running = one.run()
        client = await Client.connect(server)
        company = str(one.company_id)
        handle = client.get_schedule_handle(f"work-{company}")

        async def a_pass_is_held() -> bool:
            return steps.reached.is_set()

        await until(a_pass_is_held, "the first pass reached its first step")
        described = await handle.describe()
        action = described.schedule.action
        assert isinstance(action, ScheduleActionStartWorkflow)
        assert action.workflow == "AgentsPass"
        assert action.id == f"work-{company}-pass"
        assert action.task_queue == one.carrier.task_queue
        assert action.execution_timeout == timedelta(days=1)
        assert [decoded(payload) for payload in action.args] == [
            ["close", "invoice", "lender", "report"],
            7_200,
        ]
        assert list(agents) == ["close", "invoice", "lender", "report"]
        (interval,) = described.schedule.spec.intervals
        assert interval.every == timedelta(seconds=1)
        assert interval.offset in (None, timedelta())
        assert not described.schedule.spec.calendars
        assert not described.schedule.spec.cron_expressions
        assert described.schedule.policy.overlap == ScheduleOverlapPolicy.SKIP
        assert described.schedule.policy.catchup_window == timedelta(minutes=1)
        assert described.schedule.state.paused is False

        # Two times of the schedule pass while the pass is held open.
        async def two_times_passed() -> bool:
            info = (await handle.describe()).info
            return info.num_actions_skipped_overlap >= 2

        await until(two_times_passed, "two times of the schedule were skipped")
        info = (await handle.describe()).info
        assert info.num_actions == 1
        # The one pass, by the schedule's own description, which lags
        # behind nothing; the server's list is waited for.
        (pass_id,) = [
            found.workflow_id
            for found in info.running_actions
            if isinstance(found, ScheduleActionExecutionStartWorkflow)
        ]
        assert pass_id.startswith(f"work-{company}-pass-")
        assert await status_of(client, pass_id) == WorkflowExecutionStatus.RUNNING
        assert await running_on_soon(client, one.carrier.task_queue) == [pass_id]
        assert steps.calls == ["close"]

        # The end of the test and no part of what it holds: the worker is
        # told to stop and the step let go. What a stop leaves is held by
        # the tests of the stop.
        one.stop.set()
        steps.held["close"].set()
        await asyncio.wait_for(running, LIMIT)
        assert one.lines == ["work: stopped after 1 passes"]

    play(scene)


# --- Stopping (criterion 8) ---------------------------------------------------------
#
# The order of a stop is the founder's session's of 2026-12-03, in the
# place of the spec's step 5: the worker is shut down first, which asks
# for no other task from that moment and waits for the command in hand,
# and the schedule is read, paused and deleted after.


async def has_a_schedule(client: Client, company: object) -> bool:
    """Whether the server holds a schedule of a company's id, by its own
    description of that schedule and not by its list of the schedules,
    which can lag behind one that was just made or just deleted."""
    try:
        await client.get_schedule_handle(f"work-{company}").describe()
    except RPCError as error:
        if error.status == RPCStatusCode.NOT_FOUND:
            return False
        raise
    return True


async def running_on(client: Client, task_queue: str) -> list[str]:
    """The ids of the workflows the server's list names as running on a
    task queue."""
    return [
        found.id
        async for found in client.list_workflows(
            f"TaskQueue = '{task_queue}' AND ExecutionStatus = 'Running'"
        )
    ]


async def nothing_is_left(client: Client, one: Started) -> None:
    """No schedule of the worker's company, by the server's description
    of it, and no workflow running on its task queue once the server's
    list has caught up: each is waited for with the limit, and neither is
    asked of a list at once."""

    async def no_schedule_is_there() -> bool:
        return not await has_a_schedule(client, one.company_id)

    await until(no_schedule_is_there, "no schedule of the worker's company is left")

    async def the_list_is_empty() -> bool:
        return await running_on(client, one.carrier.task_queue) == []

    await until(the_list_is_empty, "no workflow runs on the worker's queue")


async def ended_by_a_worker(client: Client, workflow_id: str) -> None:
    """Hold that a pass was terminated by a worker, with the one reason
    and with nothing else of the worker's: a terminate's details would be
    a payload in the pass's history."""
    handle = client.get_workflow_handle(workflow_id)
    assert (await handle.describe()).status == WorkflowExecutionStatus.TERMINATED
    last = (await handle.fetch_history()).events[-1]
    assert last.HasField("workflow_execution_terminated_event_attributes")
    ended = last.workflow_execution_terminated_event_attributes
    assert ended.reason == "work: ended by a worker"
    assert list(ended.details.payloads) == []


def test_told_to_stop_between_two_passes_the_worker_ends_at_once(server: str) -> None:
    """protects=a worker that is told to stop while no command runs ends
    at once and leaves nothing that runs (criterion 8);
    fails_when=a worker that has carried out a pass and waits for the
    next does not end within the test's limit once it is told to stop,
    ends with an error, leaves a schedule of its company's id or a
    workflow running on its task queue, or does not print its last line
    with the passes it carried out;
    no_claim=the steps are the test's own; the first pass is one the test
    starts on the worker's queue, and the schedule's own interval is one
    that is not due while the test runs.
    """

    async def scene() -> None:
        one = started(server, interval=NEVER_DUE)
        running = one.run()
        client = await Client.connect(server)
        company = str(one.company_id)

        async def the_schedule_is_there() -> bool:
            return await has_a_schedule(client, company)

        await until(the_schedule_is_there, "the worker made its schedule")
        handle = await client.start_workflow(
            WORKFLOW,
            args=[["close", "invoice"], 7_200],
            id=f"work-{company}-pass-by-the-test",
            task_queue=one.carrier.task_queue,
            execution_timeout=timedelta(seconds=PASS_TIMEOUT),
        )
        result = await asyncio.wait_for(handle.result(), LIMIT)
        assert result == [["close", "returned"], ["invoice", "returned"]]
        assert not running.done()

        began = time.monotonic()
        one.stop.set()
        await asyncio.wait_for(running, LIMIT)
        assert time.monotonic() - began < 5
        assert one.lines == ["work: stopped after 1 passes"]
        assert one.steps.calls == ["close", "invoice"]
        await nothing_is_left(client, one)

    play(scene)


def test_told_to_stop_while_a_command_runs_the_worker_finishes_it_and_ends_well(
    server: str,
) -> None:
    """protects=a stop never cuts a command short and never leaves a pass
    half carried out for another worker to take up: the command in hand is
    finished, the pass ended, the schedule deleted (criterion 8);
    fails_when=a worker that is told to stop while a command runs returns
    or prints its last line before that command has ended, touches its
    schedule while it waits, which stays as it was, not paused and naming
    its queue, ends with an error, calls the pass's next step once the
    command has ended, leaves a schedule of its company's id or a workflow
    running on its task queue, leaves its pass otherwise than terminated
    with the one reason and no details, or does not print its last line;
    no_claim=the command is held past the sign for as long as three
    readings of the schedule take, and then let go; a command that ends
    at the very moment of the sign is the next test's. The steps are the
    test's own.
    """

    async def scene() -> None:
        steps = Scripted(held={"close": threading.Event()})
        one = started(server, ("close", "invoice", "lender"), interval=1, steps=steps)
        running = one.run()
        client = await Client.connect(server)
        company = str(one.company_id)
        schedule = client.get_schedule_handle(f"work-{company}")

        async def a_command_runs() -> bool:
            return steps.reached.is_set()

        await until(a_command_runs, "the first pass reached its first step")
        (pass_id,) = await running_on_soon(client, one.carrier.task_queue)

        one.stop.set()
        # While it waits for the command in hand the schedule is as it
        # was: the worker is shut down first, and reads the schedule after.
        for _ in range(3):
            described = await schedule.describe()
            assert described.schedule.state.paused is False
            action = described.schedule.action
            assert isinstance(action, ScheduleActionStartWorkflow)
            assert action.task_queue == one.carrier.task_queue
            assert [
                found.workflow_id
                for found in described.info.running_actions
                if isinstance(found, ScheduleActionExecutionStartWorkflow)
            ] == [pass_id]
        assert not running.done() and one.lines == []
        steps.held["close"].set()
        await asyncio.wait_for(running, LIMIT)

        assert steps.calls == ["close"]
        # The last line comes after the command's end.
        assert steps.order == [
            "close begins",
            "close ends",
            "work: stopped after 1 passes",
        ]
        assert one.lines == ["work: stopped after 1 passes"]
        await nothing_is_left(client, one)
        await ended_by_a_worker(client, pass_id)

    play(scene)


# How often the test below tells a worker to stop at the moment its
# command ends. With the spec's first order, the schedule paused before
# the worker was shut down, a further step was called in 22 of 60 such
# tries: twenty tries would miss that order one time in ten thousand.
TRIES_AT_THE_SIGN = 20


def test_a_command_that_ends_at_the_moment_of_the_sign_is_followed_by_no_step(
    server: str,
) -> None:
    """protects=a worker that is told to stop calls no other command,
    also where the command in hand ends at the very moment of the sign:
    the worker asks for no other task before it does anything else
    (criterion 8, in the order of a stop the founder's session decided on
    2026-12-03);
    fails_when=in any of twenty tries a worker of three agents, told to
    stop at the same moment as its first step is let go, calls the pass's
    second step, ends with an error, or leaves a schedule or a workflow
    running on its task queue: as it would where the schedule is paused,
    by two calls to the server, before the worker is shut down;
    no_claim=the steps are the test's own and end as soon as they are let
    go. A step whose task the worker had already been handed when the sign
    came is carried out and finished: with one command at a time the
    worker asks for a step only once the one before has ended, and the
    progress file says whether that case could be made to happen.
    """

    async def one_try() -> list[str]:
        steps = Scripted(held={"close": threading.Event()})
        one = started(server, ("close", "invoice", "lender"), interval=1, steps=steps)
        running = one.run()

        async def a_command_runs() -> bool:
            return steps.reached.is_set()

        await until(a_command_runs, "the first pass reached its first step")
        # The sign, and the command's end, at one moment.
        one.stop.set()
        steps.held["close"].set()
        await asyncio.wait_for(running, LIMIT)
        assert one.lines == ["work: stopped after 1 passes"]
        await nothing_is_left(await Client.connect(server), one)
        return steps.calls

    async def scene() -> None:
        called = [await one_try() for _ in range(TRIES_AT_THE_SIGN)]
        further = [calls for calls in called if calls != ["close"]]
        assert further == [], f"{len(further)} of {len(called)} tries"

    play(scene)


async def running_on_soon(client: Client, task_queue: str) -> list[str]:
    """The workflows that run on a task queue, once the server's list
    names one."""
    found: list[str] = []

    async def one_is_listed() -> bool:
        found[:] = await running_on(client, task_queue)
        return found != []

    await until(one_is_listed, "the server's list names the pass that runs")
    return found


class ReturnsLate(Client):
    """A client of the test's server whose `create_schedule` makes the
    schedule and then does not return until the test lets it, or the
    limit is reached: whatever a worker does once it has made its
    schedule is held back, while the schedule starts its first pass."""

    go: asyncio.Event

    async def create_schedule(self, *arguments: Any, **options: Any) -> Any:
        made = await super().create_schedule(*arguments, **options)
        await asyncio.wait_for(self.go.wait(), LIMIT)
        return made


def test_a_worker_ends_what_an_earlier_worker_of_its_company_left(server: str) -> None:
    """protects=a worker that was killed leaves nothing a later worker
    has to live beside: the next worker of the company ends the schedule
    and every open pass before its own first pass, and touches nothing
    of another company or of a pass made with `--once` (criterion 8);
    fails_when=at the call of the first step of a later worker whose
    schedule is due every second, the open pass of the schedule an
    earlier worker left, or a scheduled pass of the company that a
    schedule deleted earlier left, is not terminated with the one reason
    and no details, as it would not be where the worker ended either
    only once it had made its own schedule; the schedule the server then
    holds is not one for the later worker's own queue whose one running
    pass is the pass that step is of; or the later worker terminates a
    pass of another company or a `--once` pass of its own company;
    no_claim=the earlier worker is stood in for by a schedule and by
    passes the test starts on queues nobody asks; the steps are the
    test's own. The later worker's `create_schedule` is the test's, which
    makes the schedule and returns only once the test has looked, so that
    what the worker would do after it is not done while the test looks.
    """

    async def scene() -> None:
        client = await Client.connect(server)
        company, other = uuid4(), uuid4()
        # What a killed worker left: its schedule, on its own queue, with
        # an open pass that nobody carries out.
        earlier = started(server, interval=1, company_id=company)
        dead_queue = earlier.carrier.task_queue
        await client.create_schedule(f"work-{company}", earlier.carrier.schedule())
        left_open = await running_on_soon(client, dead_queue)

        async def start_on_a_dead_queue(workflow_id: str) -> str:
            await client.start_workflow(
                WORKFLOW,
                args=[["close"], 7_200],
                id=workflow_id,
                task_queue=f"{dead_queue}-nobody",
                execution_timeout=timedelta(seconds=PASS_TIMEOUT),
            )
            return workflow_id

        # A scheduled pass a schedule deleted earlier left; a `--once`
        # pass of the same company; and a scheduled pass of another.
        orphan = await start_on_a_dead_queue(
            f"work-{company}-pass-2026-12-01T00:00:00Z"
        )
        once = await start_on_a_dead_queue(f"work-{company}-once-0123456789ab")
        another = await start_on_a_dead_queue(f"work-{other}-pass-2026-12-01T00:00:00Z")

        async def all_are_listed() -> bool:
            listed = {
                found.id
                async for found in client.list_workflows(
                    "WorkflowType = 'AgentsPass' AND ExecutionStatus = 'Running'"
                )
            }
            return {orphan, once, another, *left_open} <= listed

        await until(all_are_listed, "the server's list names what was left")

        # The later worker's schedule is due every second, and its first
        # step is held. What the worker does once it has made the
        # schedule waits until the test has looked.
        late = ReturnsLate(client.service_client, namespace=client.namespace)
        late.go = asyncio.Event()

        async def connect(address: str) -> Client:
            return late

        steps = Scripted(held={"close": threading.Event()})
        later = started(
            server, interval=1, company_id=company, steps=steps, connect=connect
        )
        running = later.run()

        async def its_first_step_waits() -> bool:
            return steps.holding != []

        try:
            await until(its_first_step_waits, "the later worker's first step is held")
            # At the call of its first step, what was left is ended: the
            # open pass of the earlier schedule and the pass a schedule
            # deleted earlier left.
            for ended in (*left_open, orphan):
                await ended_by_a_worker(client, ended)
            # And the pass that step is of was started by the schedule the
            # later worker made anew, for its own queue: it is that
            # schedule's one running pass.
            (own_pass,) = steps.passes
            assert own_pass not in (*left_open, orphan, once, another)
            described = await client.get_schedule_handle(f"work-{company}").describe()
            action = described.schedule.action
            assert isinstance(action, ScheduleActionStartWorkflow)
            assert action.task_queue == later.carrier.task_queue != dead_queue
            assert [
                found.workflow_id
                for found in described.info.running_actions
                if isinstance(found, ScheduleActionExecutionStartWorkflow)
            ] == [own_pass]
            assert await status_of(client, own_pass) == WorkflowExecutionStatus.RUNNING
            for kept in (once, another):
                assert await status_of(client, kept) == WorkflowExecutionStatus.RUNNING
        finally:
            late.go.set()

        later.stop.set()
        steps.held["close"].set()
        await asyncio.wait_for(running, LIMIT)
        assert steps.calls == ["close"]
        assert later.lines == ["work: stopped after 1 passes"]
        await nothing_is_left(client, later)
        # Still as they were, after the later worker's own stop.
        for kept in (once, another):
            assert await status_of(client, kept) == WorkflowExecutionStatus.RUNNING
            await client.get_workflow_handle(kept).terminate(reason="the test's end")

    play(scene)


# --- What Temporal holds, and a step that is lost (criteria 17 and 18) --------------

# A made-up person's name, which a command prints and raises. It stands in
# the worker's output and in no history.
A_NAME = "Quillon Ashgrove-Tarn"
# The name and its two words, as a test hands them to the search of what
# Temporal holds, where a command or a step of that test printed, raised
# or returned the name.
THE_NAME = (A_NAME, *A_NAME.split())
# What a payload may hold: a name of the table, a code of the ten, or the
# number of the activities' timeout.
MAY_BE_HANDED = {*AGENT_NAMES, *ENDINGS, LOST, ACTIVITY_TIMEOUT}
# The two search attributes the server itself gives a pass a schedule
# started: the schedule's id and the time the pass was due.
OF_THE_SERVER = {"TemporalScheduledById", "TemporalScheduledStartTime"}


def scalars_of(value: Any) -> list[Any]:
    """Every value of a decoded payload that is no list."""
    if isinstance(value, list):
        return [scalar for inner in value for scalar in scalars_of(inner)]
    return [value]


async def holds_names_and_codes_alone(
    client: Client,
    workflow_id: str,
    timeout: float = ACTIVITY_TIMEOUT,
    *,
    said: tuple[str, ...] = (),
    scheduled_by: str | None = None,
) -> Json:
    """Hold a pass's history, read from the server, to what Temporal may
    be handed, and return it in the JSON form the SDK gives it. The pass
    was started with no memo and no header. Every payload is a name of
    the table, a code of the ten or the timeout's number. No traceback
    and no class of an error a command or a step raises is in it; and
    none of the words in `said`, which a test hands in where its command
    or its step printed, raised or returned them, as text or as bytes.

    A pass a schedule started holds two search attributes of the
    server's own, and no other: they are held by their names, the first
    to the schedule's id, and are taken out of what is returned. A pass
    the test or `--once` started holds none."""
    history = await client.get_workflow_handle(workflow_id).fetch_history()
    text = history.to_json()
    as_json: Json = json.loads(text)
    first: Json = as_json["events"][0]["workflowExecutionStartedEventAttributes"]
    assert not first.get("memo", {}).get("fields"), first["memo"]
    assert not first.get("header", {}).get("fields"), first["header"]
    attributes: Json = first.get("searchAttributes", {}).pop("indexedFields", {})
    if scheduled_by is None:
        assert attributes == {}, attributes
    else:
        assert set(attributes) == OF_THE_SERVER, attributes
        by = attributes["TemporalScheduledById"]
        assert json.loads(base64.b64decode(by["data"])) == scheduled_by
    payloads = payloads_of(as_json)
    assert payloads, "the history holds no payload at all"
    for payload in payloads:
        for scalar in scalars_of(payload):
            assert not isinstance(scalar, (dict, bool)), payload
            assert scalar in {*MAY_BE_HANDED, timeout}, payload
    raw = b"".join(event.SerializeToString() for event in history.events)
    for word in (*said, "Traceback", "CommandError", "SystemExit"):
        assert word not in text, word
        assert word.encode() not in raw, word
    return as_json


def events_of(history: Json, kind: str) -> list[Json]:
    """A history's events of one type, by the type's name without its
    `EVENT_TYPE_`."""
    return [
        event
        for event in history["events"]
        if event["eventType"] == f"EVENT_TYPE_{kind}"
    ]


def test_a_history_holds_names_and_codes_and_no_word_of_a_command(server: str) -> None:
    """protects=a workflow's history, a second place that holds data and
    that the dev server keeps in a file, holds nothing a command printed
    or raised: a model's words and a person's name stay in the worker's
    output (criterion 17; worker rule 7);
    fails_when=a payload of a finished pass's history, read from the
    server, is anything but a name of the table, a code of the ten or the
    number of the timeout, or the history, searched as text and as bytes,
    holds the made-up name a command printed in a line and raised in its
    `CommandError`, or the error's class, or the name is not in the
    worker's output;
    no_claim=the pass is one the test starts itself, with `--once`: a
    pass a schedule starts holds two payloads more, the server's own, the
    time and the schedule's id, and is the next test's. The step is the
    real one, and the command a recorder's that prints and raises.
    """

    def a_command(command: str, **options: Any) -> None:
        if command == "prepare_closes":
            options["stdout"].write(f"the owner {A_NAME} wrote in\n")
            raise CommandError(f"stopped at the email of {A_NAME}")
        options["stdout"].write("nothing to do\n")

    async def scene() -> None:
        one = started(server, ("close", "invoice"), call=a_command)
        with pytest.raises(CommandError) as trouble:
            await asyncio.wait_for(one.carrier.run(), LIMIT)
        assert str(trouble.value) == "work: 1 of the 2 agents met trouble"
        # In the worker's output, both times.
        assert one.lines == [
            f"work: close: the owner {A_NAME} wrote in",
            f"work: close: stopped: stopped at the email of {A_NAME}",
            "work: invoice: nothing to do",
            "work: stopped after 1 passes",
        ]
        client = await Client.connect(server)
        history = await holds_names_and_codes_alone(
            client, one.carrier.once_id, said=THE_NAME
        )
        assert payloads_of(history) == [
            ["close", "invoice"],
            7_200,
            "close",
            "stopped",
            "invoice",
            "returned",
            [["close", "stopped"], ["invoice", "returned"]],
        ]

    play(scene)


def test_a_schedule_and_a_pass_it_started_hold_names_codes_and_the_number_alone(
    server: str,
) -> None:
    """protects=no argument of the worker and no word of a command is
    handed to Temporal with the schedule either: the schedule as the
    server describes it, and the history of a pass that schedule started,
    hold the agents' names, the codes and the timeout's number, and of
    the server's own the schedule's id and the time a pass was due
    (criterion 17; worker rule 7);
    fails_when=the schedule a worker made, as the server describes it,
    holds a payload that is not one of its action's two arguments, a memo
    or a search attribute of the schedule's or of its action's and a
    summary among them, or a note; the history of a pass that schedule
    started and the worker carried out holds a memo, a header, a search
    attribute but the server's own two, by their names, or a payload that
    is no name, code or number of the timeout; or either holds the
    made-up name a command printed, which must stand in the worker's
    output;
    no_claim=the worker's batch and its interval are not searched for,
    being small numbers the server's own fields hold too; the step is the
    real one, and the command a recorder's that prints the name.
    """

    def a_command(command: str, **options: Any) -> None:
        options["stdout"].write(f"the owner {A_NAME} wrote in\n")

    async def scene() -> None:
        one = started(server, ("close", "invoice"), interval=1, call=a_command)
        running = one.run()
        client = await Client.connect(server)
        company = str(one.company_id)
        completed: list[str] = []

        async def a_pass_completed() -> bool:
            completed[:] = [
                found.id
                async for found in client.list_workflows(
                    f"TaskQueue = '{one.carrier.task_queue}' "
                    "AND ExecutionStatus = 'Completed'"
                )
            ]
            return completed != []

        await until(a_pass_completed, "a pass the schedule started has completed")
        assert one.lines[:2] == [
            f"work: close: the owner {A_NAME} wrote in",
            f"work: invoice: the owner {A_NAME} wrote in",
        ]

        # The schedule, as the server describes it.
        described = await client.get_schedule_handle(f"work-{company}").describe()
        told: Json = MessageToDict(described.raw_description)
        assert payloads_of(told) == [["close", "invoice"], 7_200]
        assert not told["schedule"].get("state", {}).get("notes")
        assert not told.get("memo", {}).get("fields"), told["memo"]
        of_the_schedule = told.get("searchAttributes", {}).get("indexedFields")
        assert not of_the_schedule, of_the_schedule
        wire = described.raw_description.SerializeToString()
        for word in THE_NAME:
            assert word not in json.dumps(told), word
            assert word.encode() not in wire, word

        # A pass that schedule started, and this worker carried out.
        history = await holds_names_and_codes_alone(
            client, completed[0], said=THE_NAME, scheduled_by=f"work-{company}"
        )
        assert payloads_of(history) == [
            ["close", "invoice"],
            7_200,
            "close",
            "returned",
            "invoice",
            "returned",
            [["close", "returned"], ["invoice", "returned"]],
        ]

        one.stop.set()
        await asyncio.wait_for(running, LIMIT)
        await nothing_is_left(client, one)

    play(scene)


def test_a_step_that_raises_what_it_should_have_caught_is_lost_and_not_failed(
    server: str,
) -> None:
    """protects=nothing but a code leaves an activity: an exception that
    left it would be written into the history with its text and its
    traceback (criteria 17 and 18; worker rules 7 and 8);
    fails_when=a step's function that raises, a `SystemExit` and a fault
    of the worker's own code among it, ends its activity as failed, the
    pass does not give that agent `lost` and go on to the next, the
    activity is tried a second time, the worker's output does not hold the
    line of what was lost with its class and its text, or the history
    holds the made-up name the exception's text holds;
    no_claim=the step's function is the test's, in the real one's place.
    """
    raised: dict[str, BaseException] = {
        "close": SystemExit(f"told to exit at the email of {A_NAME}"),
        "invoice": KeyError(f"a fault of the worker's own: {A_NAME}"),
    }
    calls: list[str] = []

    def a_step(work: Work, name: str) -> str:
        calls.append(name)
        if name in raised:
            raise raised[name]
        return "returned"

    async def scene() -> None:
        one = started(server, ("close", "invoice", "lender"), step=a_step)
        with pytest.raises(CommandError) as trouble:
            await asyncio.wait_for(one.carrier.run(), LIMIT)
        assert str(trouble.value) == "work: 2 of the 3 agents met trouble"
        assert calls == ["close", "invoice", "lender"]
        assert one.lines == [
            f"work: close: lost: SystemExit: told to exit at the email of {A_NAME}",
            f'work: invoice: lost: KeyError: "a fault of the worker\'s own: {A_NAME}"',
            "work: stopped after 1 passes",
        ]
        client = await Client.connect(server)
        history = await holds_names_and_codes_alone(
            client, one.carrier.once_id, said=THE_NAME
        )
        assert payloads_of(history)[-1] == [
            ["close", "lost"],
            ["invoice", "lost"],
            ["lender", "returned"],
        ]
        # No failure, and each activity tried once.
        assert events_of(history, "ACTIVITY_TASK_FAILED") == []
        assert events_of(history, "ACTIVITY_TASK_TIMED_OUT") == []
        assert len(events_of(history, "ACTIVITY_TASK_COMPLETED")) == 3
        begun = events_of(history, "ACTIVITY_TASK_STARTED")
        assert [
            event["activityTaskStartedEventAttributes"]["attempt"] for event in begun
        ] == [1, 1, 1]

    play(scene)


def test_a_step_that_returns_no_code_is_lost_and_what_it_returned_goes_nowhere(
    server: str,
) -> None:
    """protects=worker rule 7 by the activity itself, and not by what the
    step's function happens to return today: whatever it returns, an
    activity returns a code of the ten and nothing else, so that nothing
    a later change makes a step return is written into a pass's history
    (criterion 17; worker rule 7);
    fails_when=a step's function, in the real one's place, that returns a
    text holding the made-up name, a value that is no text, or nothing,
    does not end its activity with `lost`; the pass does not go on to the
    next agent; the history holds the name, or a payload that is no name,
    code or number of the timeout; the worker's output does not hold
    `work: <name>: lost: the step returned no code` for each, or holds
    what was returned; an activity fails; or a step that returns a code
    of the ten is lost;
    no_claim=the step's function is the test's, in the real one's place.
    The text is returned in a pass of its own, whose history is read
    before anything else is held, so that an activity that hands the text
    on fails the test by the history; a value that is no text, handed on,
    would fail the workflow's task, and the test by its limit.
    """
    returns: dict[str, Any] = {
        "close": f"a line of the owner {A_NAME}",
        "invoice": {"owner": A_NAME},
        "lender": None,
        "report": "returned",
    }
    calls: list[str] = []

    def a_step(work: Work, name: str) -> Any:
        calls.append(name)
        return returns[name]

    async def one_pass(agents: tuple[str, ...]) -> tuple[Started, str | None, Json]:
        """One pass of these agents: its worker, the line of the error it
        ended with, and its history, held before it is returned."""
        one = started(server, agents, step=a_step)
        trouble: str | None = None
        try:
            await asyncio.wait_for(one.carrier.run(), LIMIT)
        except CommandError as ended:
            trouble = str(ended)
        client = await Client.connect(server)
        history = await holds_names_and_codes_alone(
            client, one.carrier.once_id, said=THE_NAME
        )
        assert events_of(history, "ACTIVITY_TASK_FAILED") == []
        completed = events_of(history, "ACTIVITY_TASK_COMPLETED")
        assert len(completed) == len(agents)
        return one, trouble, history

    async def scene() -> None:
        # A text that is no code.
        one, trouble, history = await one_pass(("close", "report"))
        assert payloads_of(history)[-1] == [["close", "lost"], ["report", "returned"]]
        assert one.lines == [
            "work: close: lost: the step returned no code",
            "work: stopped after 1 passes",
        ]
        assert trouble == "work: 1 of the 2 agents met trouble"

        # A value that is no text, and nothing.
        one, trouble, history = await one_pass(("invoice", "lender", "report"))
        assert payloads_of(history)[-1] == [
            ["invoice", "lost"],
            ["lender", "lost"],
            ["report", "returned"],
        ]
        assert one.lines == [
            "work: invoice: lost: the step returned no code",
            "work: lender: lost: the step returned no code",
            "work: stopped after 1 passes",
        ]
        assert trouble == "work: 2 of the 3 agents met trouble"
        assert calls == ["close", "report", "invoice", "lender", "report"]

    play(scene)


def test_an_activity_that_times_out_is_lost_tried_once_and_the_pass_goes_on(
    server: str,
) -> None:
    """protects=a command that runs longer than the activity's timeout is
    lost to the pass and not started a second time beside itself: the
    pass goes on, and its next step waits for the worker's one thread
    (criterion 18; worker rule 8);
    fails_when=with a timeout of a second, which the test hands the
    workflow, a step that is held for longer does not give its agent
    `lost`, is scheduled or started a second time, the pass does not call
    the next agent once the thread is free, the next step is started
    while the first still runs, or a payload of the history is anything
    but a name, a code or the number of the timeout the test handed in;
    no_claim=the steps are the test's own, and print and raise nothing:
    the history is searched for no word here but a traceback's and an
    error's class. The first step is held until the server's history says
    that its activity timed out.
    """

    async def scene() -> None:
        steps = Scripted(held={"close": threading.Event()})
        one = started(server, ("close", "invoice"), steps=steps, activity_timeout=1)
        running = one.run()
        client = await Client.connect(server)
        handle = client.get_workflow_handle(one.carrier.once_id)

        async def the_activity_timed_out() -> bool:
            if not steps.reached.is_set():
                return False
            found = json.loads((await handle.fetch_history()).to_json())
            return events_of(found, "ACTIVITY_TASK_TIMED_OUT") != []

        await until(the_activity_timed_out, "the first step's activity timed out")
        # The pass has gone on, and its next step waits for the one thread.
        assert steps.calls == ["close"] and not running.done()
        steps.held["close"].set()
        with pytest.raises(CommandError) as trouble:
            await asyncio.wait_for(running, LIMIT)
        assert str(trouble.value) == "work: 1 of the 2 agents met trouble"
        assert steps.calls == ["close", "invoice"]
        assert steps.order[:3] == ["close begins", "close ends", "invoice begins"]

        history = await holds_names_and_codes_alone(client, one.carrier.once_id, 1)
        assert payloads_of(history)[-1] == [["close", "lost"], ["invoice", "returned"]]
        (timed_out,) = events_of(history, "ACTIVITY_TASK_TIMED_OUT")
        attributes = timed_out["activityTaskTimedOutEventAttributes"]
        assert attributes["retryState"] == "RETRY_STATE_MAXIMUM_ATTEMPTS_REACHED"
        scheduled = events_of(history, "ACTIVITY_TASK_SCHEDULED")
        assert [
            event["activityTaskScheduledEventAttributes"]["activityId"]
            for event in scheduled
        ] == ["close", "invoice"]
        assert events_of(history, "ACTIVITY_TASK_FAILED") == []

    play(scene)


def test_a_name_a_worker_does_not_run_calls_no_command_whoever_hands_it(
    server: str,
) -> None:
    """protects=nothing that Temporal, its UI or another worker's pass
    hands a worker makes it call a command it was not started to call
    (criterion 18; worker rule 7);
    fails_when=a pass the test starts on a worker's own queue, with an
    agent of the table that worker does not run and with a name the table
    does not hold, calls a command, or its steps return anything but
    `not_run`, or the worker does not say so in its output;
    no_claim=the step is the real one, and `call_command` a recorder's,
    which must stay empty.
    """
    called: list[str] = []

    def a_command(command: str, **options: Any) -> None:
        called.append(command)

    async def scene() -> None:
        one = started(server, ("close", "invoice"), interval=NEVER_DUE, call=a_command)
        running = one.run()
        client = await Client.connect(server)

        async def the_schedule_is_there() -> bool:
            return await has_a_schedule(client, one.company_id)

        await until(the_schedule_is_there, "the worker made its schedule")
        handle = await client.start_workflow(
            WORKFLOW,
            args=[["owner_reply", "draft_owner_replies", "close"], 7_200],
            id=f"work-{one.company_id}-pass-by-another",
            task_queue=one.carrier.task_queue,
            execution_timeout=timedelta(seconds=PASS_TIMEOUT),
        )
        assert await asyncio.wait_for(handle.result(), LIMIT) == [
            ["owner_reply", "not_run"],
            ["draft_owner_replies", "not_run"],
            ["close", "returned"],
        ]
        assert called == ["prepare_closes"]
        assert one.lines == [
            "work: owner_reply: not run by this worker",
            "work: draft_owner_replies: not run by this worker",
        ]
        one.stop.set()
        await asyncio.wait_for(running, LIMIT)
        await nothing_is_left(client, one)

    play(scene)


# --- A server that gives no answer (criterion 14) -----------------------------------


def test_a_server_that_gives_no_answer_is_asked_again_and_said_once(
    server: str,
) -> None:
    """protects=a worker that is started before its server waits for it,
    and says so once and not at every asking (criterion 14);
    fails_when=a worker whose first two connections fail does not ask
    again after `--interval` seconds each time, by the wait it is handed,
    prints `work: Temporal gives no answer` more than once or not at all,
    or does not go on to its passes once the server answers;
    no_claim=the first two connections fail by the test's own function,
    with the error the SDK raises where nothing answers, and the wait is
    the test's, which waits for nothing.
    """

    async def scene() -> None:
        asked: list[str] = []
        waited: list[float] = []

        async def connect(address: str) -> Client:
            asked.append(address)
            if len(asked) <= 2:
                raise RuntimeError("Failed client connect: Server connection error")
            return await Client.connect(address)

        async def wait(seconds: float) -> None:
            waited.append(seconds)

        one = started(server, interval=7, connect=connect, wait=wait)
        running = one.run()
        client = await Client.connect(server)

        async def the_schedule_is_there() -> bool:
            return await has_a_schedule(client, one.company_id)

        await until(the_schedule_is_there, "the worker made its schedule")
        assert asked == [server] * 3 and waited == [7, 7]
        assert one.lines == ["work: Temporal gives no answer"]
        one.stop.set()
        await asyncio.wait_for(running, LIMIT)
        await nothing_is_left(client, one)

    play(scene)


def test_a_worker_told_to_stop_while_no_server_answers_ends_at_once() -> None:
    """protects=a worker that waits for a server that never comes can be
    stopped, and leaves nothing since nothing was its own (criterion 14);
    fails_when=a worker that is told to stop while it waits to ask again
    goes on waiting, asks once more, ends with an error, or does not
    print its last line with no pass;
    no_claim=nothing answers at the address, a port of this container
    that nothing listens on; the wait is the test's, which gives the sign
    and then never ends by itself. No server is started.
    """

    async def scene() -> None:
        stop_now: list[asyncio.Event] = []
        waits: list[float] = []

        async def wait(seconds: float) -> None:
            waits.append(seconds)
            stop_now[0].set()
            await asyncio.Event().wait()

        one = started("127.0.0.1:1", interval=15, wait=wait)
        stop_now.append(one.stop)
        await asyncio.wait_for(one.carrier.run(), LIMIT)
        assert waits == [15]
        assert one.lines == [
            "work: Temporal gives no answer",
            "work: stopped after 0 passes",
        ]
        assert one.steps.calls == []

    play(scene)


def test_with_once_a_server_that_gives_no_answer_is_a_refusal() -> None:
    """protects=`--once`, which whatever runs it expects to end, does not
    wait for a server: it says where it looked and what starts one
    (criterion 14);
    fails_when=one pass at an address where nothing answers waits, asks
    again, or ends otherwise than with the `CommandError` that names the
    address and `make work-server`, or calls a step;
    no_claim=nothing answers at the address, a port of this container
    that nothing listens on. No server is started.
    """

    async def scene() -> None:
        waits: list[float] = []

        async def wait(seconds: float) -> None:
            waits.append(seconds)

        one = started("127.0.0.1:1", wait=wait)
        with pytest.raises(CommandError) as refused:
            await asyncio.wait_for(one.carrier.run(), LIMIT)
        assert str(refused.value) == (
            "work: Temporal gives no answer at 127.0.0.1:1: run make work-server"
        )
        assert waits == [] and one.lines == [] and one.steps.calls == []

    play(scene)


class RaisesAsItRuns:
    """Stands in for the SDK's worker: its `run()` raises, as the real
    one's does on an error it cannot go on from. It counts how often it
    was shut down."""

    built: ClassVar[list["RaisesAsItRuns"]] = []

    def __init__(self, *arguments: Any, **options: Any) -> None:
        self.shut_down = 0
        RaisesAsItRuns.built.append(self)

    async def run(self) -> None:
        raise RuntimeError("the poll of the worker failed for good")

    async def shutdown(self) -> None:
        self.shut_down += 1


@pytest.mark.parametrize("interval", [1, None])
def test_a_worker_whose_run_raises_calls_no_command_and_ends_with_its_line(
    server: str, interval: int | None
) -> None:
    """protects=a worker that lost its server for good does not stay up
    doing nothing: it says so and exits 1, and the next worker ends what
    it left (criterion 14);
    fails_when=a worker whose SDK worker's `run()` raises, with a schedule
    and with `--once`, calls a command, ends otherwise than with the
    `CommandError` `work: Temporal gives no answer: stopping`, does not
    print its last line before it, builds more than one SDK worker or
    never shuts that one down, or deletes the schedule it made, which is
    the next worker's to end;
    no_claim=the SDK's worker is the test's own, whose `run()` raises at
    once; the real one's errors are the SDK's.
    """

    async def scene() -> None:
        RaisesAsItRuns.built.clear()
        one = started(server, interval=interval, new_worker=RaisesAsItRuns)
        with pytest.raises(CommandError) as stopping:
            await asyncio.wait_for(one.carrier.run(), LIMIT)
        assert str(stopping.value) == "work: Temporal gives no answer: stopping"
        assert one.lines == ["work: stopped after 0 passes"]
        assert one.steps.calls == []
        (of_the_sdk,) = RaisesAsItRuns.built
        assert of_the_sdk.shut_down >= 1
        client = await Client.connect(server)
        company = str(one.company_id)
        if interval is None:
            assert not await has_a_schedule(client, company)
            # The one pass it started is nobody's now: the test ends it.
            await client.get_workflow_handle(one.carrier.once_id).terminate(
                reason="the test's end"
            )
        else:
            # Its schedule is left for the next worker of the company,
            # which ends it: here the test's own, by the same function.
            assert await has_a_schedule(client, company)
            await one.carrier.end_what_was_left(client)
            assert not await has_a_schedule(client, company)

    play(scene)


class Away:
    """A schedule's handle whose server has gone away: each call of it
    raises what the SDK raises where nothing answers."""

    async def describe(self) -> Any:
        raise RPCError("the server is away", RPCStatusCode.UNAVAILABLE, b"")

    async def pause(self) -> None:
        raise RPCError("the server is away", RPCStatusCode.UNAVAILABLE, b"")


class GoesAway(Client):
    """A client of the test's server that can be told that the server
    has gone away: from then on a schedule's handle of it reaches
    nothing."""

    away = False

    def get_schedule_handle(self, id: str) -> Any:
        if self.away:
            return Away()
        return super().get_schedule_handle(id)


def test_a_look_for_what_was_left_that_reaches_no_server_ends_with_the_last_line(
    server: str,
) -> None:
    """protects=a worker that cannot ask Temporal what an earlier worker
    left says that it stops after its last line, as at every other end,
    and exits 1 (criterion 14);
    fails_when=a worker that is connected and whose first call for its
    company's schedule then reaches no server ends otherwise than with
    the `CommandError` `work: Temporal gives no answer: stopping`, does
    not print `work: stopped after 0 passes` before it, builds the SDK's
    worker, makes a schedule or calls a step;
    no_claim=the server is the test's own and does not go away: the
    schedule's handle the worker is given is the test's, and raises what
    the SDK raises where nothing answers.
    """

    def no_worker(*arguments: Any, **options: Any) -> Any:
        raise AssertionError("the worker went on to build the SDK's worker")

    async def scene() -> None:
        real = await Client.connect(server)
        gone = GoesAway(real.service_client, namespace=real.namespace)
        gone.away = True

        async def connect(address: str) -> Client:
            return gone

        one = started(server, interval=1, connect=connect, new_worker=no_worker)
        with pytest.raises(CommandError) as stopping:
            await asyncio.wait_for(one.carrier.run(), LIMIT)
        assert str(stopping.value) == "work: Temporal gives no answer: stopping"
        assert one.lines == ["work: stopped after 0 passes"]
        assert one.steps.calls == []
        assert not await has_a_schedule(real, one.company_id)

    play(scene)


def test_a_stop_whose_calls_cannot_reach_the_server_ends_with_its_line(
    server: str,
) -> None:
    """protects=a worker that cannot end its schedule at a stop says that
    it could not, and exits 1, with the command in hand finished
    (criterion 14);
    fails_when=a worker that is told to stop while a command runs, and
    whose reading of the schedule then reaches no server, returns before
    that command has ended, calls another, or ends otherwise than with the
    `CommandError` `work: Temporal gives no answer: stopping` after its
    last line;
    no_claim=the server is the test's own and does not go away: the
    schedule's handle the worker is given at its stop is the test's, and
    raises what the SDK raises where nothing answers.
    """

    async def scene() -> None:
        real = await Client.connect(server)
        gone = GoesAway(real.service_client, namespace=real.namespace)

        async def connect(address: str) -> Client:
            return gone

        steps = Scripted(held={"close": threading.Event()})
        one = started(server, interval=1, steps=steps, connect=connect)
        running = one.run()

        async def a_command_runs() -> bool:
            return steps.reached.is_set()

        await until(a_command_runs, "the first pass reached its first step")
        gone.away = True
        one.stop.set()
        steps.held["close"].set()
        with pytest.raises(CommandError) as stopping:
            await asyncio.wait_for(running, LIMIT)
        assert str(stopping.value) == "work: Temporal gives no answer: stopping"
        assert steps.order == [
            "close begins",
            "close ends",
            "work: stopped after 1 passes",
        ]
        # What it could not end is the next worker's: here the test's.
        await one.carrier.end_what_was_left(real)
        assert not await has_a_schedule(real, one.company_id)

    play(scene)


# --- Two workers of one company (criterion 22) --------------------------------------


async def queue_of_the_schedule(client: Client, company: str) -> tuple[str, bool]:
    """The task queue a company's schedule starts its passes on, and
    whether the schedule is paused."""
    described = await client.get_schedule_handle(f"work-{company}").describe()
    action = described.schedule.action
    assert isinstance(action, ScheduleActionStartWorkflow)
    return action.task_queue, described.schedule.state.paused


async def status_of(client: Client, workflow_id: str) -> Any:
    return (await client.get_workflow_handle(workflow_id).describe()).status


async def holds_a_step(worker: Started, name: str = "close") -> str:
    """Hold the next step of a worker for one agent open, wait until that
    step waits to be let go, and return the workflow id of its pass, as
    the step's own activity was told it."""
    already = len(worker.steps.holding)
    worker.steps.held[name] = threading.Event()

    async def the_step_waits() -> bool:
        return len(worker.steps.holding) > already

    await until(the_step_waits, f"a step for {name} waits to be let go")
    return worker.steps.passes[-1]


def lets_go(worker: Started, name: str = "close") -> None:
    """Let a step that `holds_a_step` holds go, and hold no later one."""
    worker.steps.held.pop(name).set()


@pytest.mark.parametrize("told_first", [False, True])
def test_a_second_worker_takes_the_schedule_and_the_first_ones_stop_leaves_it(
    server: str, told_first: bool
) -> None:
    """protects=a pass is never carried on by another worker in its
    middle, and a worker that stops never takes away what a later worker
    of its company made (criterion 22; worker rule 10);
    fails_when=a second worker started for a company where a first holds
    a pass open does not take the schedule to its own task queue and
    terminate the first one's pass with the one reason; the first is
    handed a step after that; or the first one's stop, whether it was
    told before the second was started and still waited for its command
    or after, pauses or deletes the schedule, ends with an error, or ends
    a pass of the second: one the test holds open across that stop, and
    which the server must then say still runs, with no event that ends
    it in its history, and which the second carries out to its end once
    it is let go;
    no_claim=the two workers are two of the test's in one process, each
    with steps of its own; the passes are the schedule's own, a second
    apart.
    """

    async def scene() -> None:
        client = await Client.connect(server)
        company = uuid4()
        held = Scripted(held={"close": threading.Event()})
        first = started(server, interval=1, company_id=company, steps=held)
        first_runs = first.run()

        async def the_first_holds_a_pass() -> bool:
            return held.reached.is_set()

        await until(the_first_holds_a_pass, "the first worker's pass is held open")
        (first_pass,) = await running_on_soon(client, first.carrier.task_queue)
        if told_first:
            # Told to stop before the second is started: it waits for
            # its command and has not touched the schedule.
            first.stop.set()

        second = started(server, interval=1, company_id=company)
        second_runs = second.run()

        async def the_second_carries_passes_out() -> bool:
            return len(second.steps.calls) >= 4

        await until(the_second_carries_passes_out, "the second worker made two passes")
        assert await queue_of_the_schedule(client, str(company)) == (
            second.carrier.task_queue,
            False,
        )
        await ended_by_a_worker(client, first_pass)
        assert not first_runs.done()

        if told_first:
            # A pass of the second is held open, and then the first one's
            # command ends: its stop runs beside that pass.
            open_pass = await holds_a_step(second)
            held.held["close"].set()
        else:
            # The first one's command ends: it is handed no step after it.
            held.held["close"].set()
            before = len(second.steps.calls)

            async def two_passes_more() -> bool:
                return len(second.steps.calls) >= before + 4

            await until(two_passes_more, "the second worker made two passes more")
            assert held.calls == ["close"]
            # A pass of the second is held open, and then the first is
            # told to stop.
            open_pass = await holds_a_step(second)
            first.stop.set()
        await asyncio.wait_for(first_runs, LIMIT)
        assert held.calls == ["close"]
        assert first.lines == ["work: stopped after 1 passes"]

        # The first one's stop left the schedule and the second one's open
        # pass, by what the server says of each: the pass still runs, no
        # event of its history ends it, and its step still waits.
        assert open_pass.startswith(f"work-{company}-pass-") and open_pass != first_pass
        assert await queue_of_the_schedule(client, str(company)) == (
            second.carrier.task_queue,
            False,
        )
        assert await status_of(client, open_pass) == WorkflowExecutionStatus.RUNNING
        history = await client.get_workflow_handle(open_pass).fetch_history()
        assert not [
            event
            for event in history.events
            if event.HasField("workflow_execution_terminated_event_attributes")
        ]
        assert second.steps.order[-1] == "close begins"

        # Let go, that pass is carried out to its end, and the second
        # goes on.
        lets_go(second)
        carried_out = client.get_workflow_handle(open_pass).result()
        assert await asyncio.wait_for(carried_out, LIMIT) == [
            ["close", "returned"],
            ["invoice", "returned"],
        ]
        after = len(second.steps.calls)

        async def the_second_goes_on() -> bool:
            return len(second.steps.calls) >= after + 2

        await until(the_second_goes_on, "the second worker made a pass more")
        second.stop.set()
        await asyncio.wait_for(second_runs, LIMIT)
        await nothing_is_left(client, second)
        await nothing_is_left(client, first)

    play(scene)


def test_a_second_worker_started_in_the_same_moment_ends_with_its_line(
    server: str,
) -> None:
    """protects=two workers of one company that are started in one moment
    do not both believe the schedule theirs: the one that finds a schedule
    where it creates its own says so and exits 1 (criterion 22);
    fails_when=a worker that finds a schedule of its company's id at the
    moment it creates its own takes it over, deletes it, calls a step, or
    ends otherwise than with the `CommandError` `work: another worker of
    this company was started at the same moment` after its last line;
    no_claim=the moment is made by the test: the first worker's schedule
    is created between the second one's look for what was left and its
    own create, by a worker of the test's whose look ends with that.
    """

    async def scene() -> None:
        client = await Client.connect(server)
        company = uuid4()
        first = started(server, interval=NEVER_DUE, company_id=company)

        class LooksJustBeforeTheOther(Carrier):
            async def end_what_was_left(self, client: Client) -> None:
                await super().end_what_was_left(client)
                await client.create_schedule(
                    first.carrier.schedule_id, first.carrier.schedule()
                )

        second = started(server, interval=NEVER_DUE, company_id=company)
        late = LooksJustBeforeTheOther(
            second.carrier.work,
            server,
            NEVER_DUE,
            second.stop,
            step=second.steps,
        )
        with pytest.raises(CommandError) as same_moment:
            await asyncio.wait_for(late.run(), LIMIT)
        assert str(same_moment.value) == (
            "work: another worker of this company was started at the same moment"
        )
        assert second.lines == ["work: stopped after 0 passes"]
        assert second.steps.calls == []
        # The first one's schedule is as it was made.
        assert await queue_of_the_schedule(client, str(company)) == (
            first.carrier.task_queue,
            False,
        )
        await first.carrier.end_what_was_left(client)
        assert not await has_a_schedule(client, company)

    play(scene)


def test_one_pass_beside_a_running_worker_leaves_that_workers_schedule_and_pass(
    server: str,
) -> None:
    """protects=`--once` beside a running worker of the same company is a
    second run of each command and nothing more: it touches no schedule
    and no pass of the other, and ends its own pass itself (criterion
    22);
    fails_when=a pass made with `--once` while a worker of the company
    holds a pass open pauses, changes or deletes that worker's schedule,
    terminates its pass, is carried out on that worker's queue, or, told
    to stop while its command runs, leaves its own pass otherwise than
    terminated with the one reason or ends with an error;
    no_claim=the workers are the test's, in one process, with steps of
    their own.
    """

    async def scene() -> None:
        client = await Client.connect(server)
        company = uuid4()
        held = Scripted(held={"close": threading.Event()})
        worker = started(server, interval=1, company_id=company, steps=held)
        worker_runs = worker.run()

        async def the_worker_holds_a_pass() -> bool:
            return held.reached.is_set()

        await until(the_worker_holds_a_pass, "the worker's pass is held open")
        (open_pass,) = await running_on_soon(client, worker.carrier.task_queue)

        async def as_it_was() -> None:
            assert await queue_of_the_schedule(client, str(company)) == (
                worker.carrier.task_queue,
                False,
            )
            assert await status_of(client, open_pass) == WorkflowExecutionStatus.RUNNING
            assert held.calls == ["close"]

        # One pass, to its end.
        once = started(server, company_id=company)
        await asyncio.wait_for(once.carrier.run(), LIMIT)
        assert once.steps.calls == ["close", "invoice"]
        assert once.carrier.task_queue != worker.carrier.task_queue
        assert (
            await status_of(client, once.carrier.once_id)
            == WorkflowExecutionStatus.COMPLETED
        )
        await as_it_was()

        # One pass that is told to stop while its command runs: it ends
        # its own pass, and well.
        stopped = Scripted(held={"close": threading.Event()})
        second = started(server, company_id=company, steps=stopped)
        second_runs = second.run()

        async def its_command_runs() -> bool:
            return stopped.reached.is_set()

        await until(its_command_runs, "the one pass reached its first step")
        second.stop.set()
        stopped.held["close"].set()
        await asyncio.wait_for(second_runs, LIMIT)
        assert stopped.calls == ["close"]
        assert second.lines == ["work: stopped after 1 passes"]
        await ended_by_a_worker(client, second.carrier.once_id)
        await as_it_was()

        worker.stop.set()
        held.held["close"].set()
        await asyncio.wait_for(worker_runs, LIMIT)
        await nothing_is_left(client, worker)

    play(scene)
