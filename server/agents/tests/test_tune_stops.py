"""A run of the tuning harness that stops (criterion T2-9 of
docs/specs/t2-a-tuning-harness.md): what goes wrong in a rollout or in a
proposal, what the run's own account sees of DSPy and GEPA, an error of
the search itself, and an interrupt.

DSPy catches what a case raises and scores the case as failed, and GEPA
catches what a proposal raises and drops the step. So each test here
makes a whole run, through both tools, and holds it to the same end: the
closing line says `stopped` with the reason, the status is 1, no
candidate is put forward, nothing is sent once the stop is set, and the
lock is let go.

Every request goes to a scripted transport in the provider's place:
nothing is sent, and no model is called. No test of this file asks for a
database.

**The interrupts.** Three tests send SIGINT to this process's own main
thread, from a thread of the test's own. Each is held so that the signal
reaches the run's handler and nothing else: the test sets a handler of
its own for its length and puts back the one it found; the signal is sent
only once the transport holds a request of the run, which is inside the
search, and has seen that another handler than the test's own stands
there; the transport holds that request
until the handler has run, which it sees in a plain list the handler's
own work adds to, looked at in a loop with an end: nothing a handler runs
sets or waits on an event, a lock or a condition, since the main thread,
which runs it, may stand inside one; and the sending thread has ended
before the test's handler is taken off. No test waits to see that
something has not happened.
"""

import contextlib
import datetime
import json
import re
import signal
import threading
import time
import traceback
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import dspy
import httpx2
import pytest
from dspy.adapters.json_adapter import JSONAdapter
from dspy.teleprompt.gepa.gepa_utils import DspyAdapter

from agents import model as model_module
from agents.evalrun import EvalError, run_id_at
from agents.files import AgentFiles
from agents.inspection_grading import grade_case
from agents.inspection_model import INSTRUCTIONS_V1, largest_call_micro
from agents.prices import micro_to_dollars
from agents.record import RecordError
from agents.spend import SpendGuard, read_ledger
from agents.tests.inspection_eval_support import USAGE
from agents.tests.support import api_error, held, manage, message
from agents.tests.tune_support import (
    LEVELS,
    Photographs,
    Ran,
    Reply,
    Scripted,
    TuneWorld,
    by_place,
    closed_after,
    lawn_only_with,
    levels_now,
    mended,
    proposal,
    run_check,
    run_tune,
    with_loggers,
    with_tuning_files,
    write_tune_world,
)
from tuning import gepa_run, record
from tuning import inspection as tuned
from tuning import run as run_module
from tuning.inspection import Account, Stop, Task, TuneStopped
from tuning.run import Ended
from world.inspection_cases import DEV_SIGNS

Json = dict[str, Any]

# A sentence no code of the project holds: where it turns up, the text of
# an error has reached a place it must not.
MARKED = "ZEBRA CROSSES THE QUIET ORCHARD AT NOON"
START = INSTRUCTIONS_V1
GOOD = mended(START)
# What the project's own model class says of a call that timed out.
TIMED_OUT = (
    "the call timed out with no answer; the request may still be running at "
    "the provider"
)
FAILED_500 = "a call failed after its last attempt: the API answered 500 (server error)"
ANSWERED_401 = "the API answered 401 (authentication_error)"
# The longest a test waits on an event it holds, in seconds. Nothing waits
# so long unless a test is about to fail.
WAIT = 30.0
NO_HANDLER = "the run set no handler of its own for SIGINT"


@pytest.fixture
def tuning_files(files: AgentFiles, tmp_path: Path) -> Iterator[AgentFiles]:
    yield from with_tuning_files(files, tmp_path)


@pytest.fixture
def world(tmp_path: Path) -> TuneWorld:
    return write_tune_world(tmp_path / "world")


@pytest.fixture(autouse=True)
def loggers() -> Iterator[dict[str, int]]:
    """Every test of this file meets the two tools' loggers at levels of
    its own: a run that stops leaves them as it found them."""
    yield from with_loggers()


@pytest.fixture
def tasks(monkeypatch: pytest.MonkeyPatch) -> list[Task]:
    """Every task a run of the test builds, as the run builds it."""
    made: list[Task] = []

    def kept(**named: Any) -> Task:
        task = Task(**named)
        made.append(task)
        return task

    monkeypatch.setattr(run_module, "Task", kept)
    return made


@dataclass
class Watching(Scripted):
    """A scripted transport that counts the requests that reach it once
    the stop of a run of the test is set."""

    tasks: list[Task] = field(default_factory=list)
    late: int = 0

    def handle_request(self, request: httpx2.Request) -> httpx2.Response:
        if any(task.stop.is_set for task in self.tasks):
            self.late += 1
        return super().handle_request(request)


def ended_stopped(
    ran: Ran, transport: Watching, files: AgentFiles, reason: str
) -> Json:
    """Hold a run to how a run that stopped ends, and hand back its
    closing line."""
    assert ran.status == 1, ran.output
    closed = ran.record[-1]
    assert (closed["kind"], closed["run"]) == ("closed", ran.run_id)
    assert (closed["ended"], closed["why"]) == ("stopped", reason)
    assert f"ended: stopped ({reason})" in ran.said
    assert not (ran.folder / "candidate.txt").exists()
    assert closed["candidate_fixed_text_sha256"] is None
    assert not [line for line in ran.said if line.startswith("candidate:")]
    # Once the stop was set, nothing was sent: the transport watched the
    # stop of the run's own task, the last one built, which is set.
    assert transport.tasks and transport.tasks[-1].run_id == ran.run_id
    assert transport.tasks[-1].stop.is_set
    assert transport.late == 0
    # The two tools' loggers are as the run found them.
    assert levels_now() == LEVELS
    # The lock is let go: a second run can take it.
    guard = SpendGuard(files.spend)
    guard.lock()
    guard.unlock()
    return closed


def kept_error(ran: Ran) -> str:
    """The error that stopped a run by its class, as the run's folder
    holds it."""
    path = ran.folder / "stopped.txt"
    assert f"the error that stopped the run is in {path}" in ran.said
    whole: str = json.loads(path.read_text(encoding="ascii"))
    return whole


def never_said(sentence: str, ran: Ran, capfd: pytest.CaptureFixture[str]) -> bool:
    """Whether no word of a sentence of five letters or more reached the
    run's own lines, standard output or standard error."""
    captured = capfd.readouterr()
    everywhere = ran.output + captured.out + captured.err
    words = [word for word in sentence.split() if len(word) > 4]
    return not [word for word in words if word in everywhere]


def on_main() -> bool:
    return threading.current_thread() is threading.main_thread()


def failing(
    world: TuneWorld, reply: Reply, where: str, seen: list[bool]
) -> Photographs:
    """A provider under which the starting text has 40 of the val set's
    cases right and no case of the train set, and one call is answered
    with `reply`: the fifth of the first pass, or the first of the first
    step. It notes whether that call came on the main thread."""
    usual = by_place(world, start=40, child=60, child_wins=True)
    fifth = world.of_set("tune")[4]["id"]

    def answer(case: Json, instructions: str) -> Reply | None:
        if case["id"] == fifth if where == "pass" else case["set"] == "dev":
            seen.append(on_main())
            return reply
        return usual(case, instructions)

    return answer


def calls_of_the_module(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Every call DSPy and GEPA make of the module a search runs, by its
    case, whatever becomes of it: a call that is refused for the run's
    stop, before its rollout begins, among them."""
    called: list[str] = []
    real = gepa_run.Student.forward

    def counted(self: Any, case: str) -> Any:
        called.append(case)
        return real(self, case)

    monkeypatch.setattr(gepa_run.Student, "forward", counted)
    return called


# --- A rollout that stops the run -------------------------------------------------------


@pytest.mark.parametrize("where", ["pass", "step"])
@pytest.mark.parametrize(
    ("reply", "reason", "requests"),
    [
        (api_error(401, "authentication_error"), ANSWERED_401, 1),
        (api_error(500, "api_error"), FAILED_500, 3),
        (httpx2.ReadTimeout("the read timed out"), TIMED_OUT, 1),
    ],
)
def test_a_call_that_fails_in_a_rollout_stops_the_run(
    world: TuneWorld,
    tuning_files: AgentFiles,
    marker_key: str,
    tasks: list[Task],
    monkeypatch: pytest.MonkeyPatch,
    where: str,
    reply: Any,
    reason: str,
    requests: int,
) -> None:
    """protects=no text is scored on the provider's weather: a rollout
    whose call the provider refuses, fails three times or never answers
    stops the whole run, on the first pass, which DSPy makes on the
    caller's thread, and in a step, which it makes on another (T2-9);
    fails_when=a run in which one call is answered 401, answered 500
    three times or times out, as the fifth of its first pass or the first
    of its first step, does not end `stopped` with the eval's own reason
    in its closing line and status 1, writes a `candidate.txt`, sends a
    request once the stop is set, keeps the lock, tries the call another
    number of times, or has GEPA take a further step once the stop is
    set, so that the module is called for more cases than the pass in
    hand holds;
    no_claim=a scripted transport stands in for the provider.
    """
    files = tuning_files
    seen: list[bool] = []
    called = calls_of_the_module(monkeypatch)
    transport = Watching(
        world, photographs=failing(world, reply, where, seen), tasks=tasks
    )
    ran = run_tune(world, files, transport, budget="400")
    closed = ended_stopped(ran, transport, files, reason)
    before = 4 if where == "pass" else 60
    assert len(transport.photographed) == before + requests
    # Once the stop is set GEPA takes no further step. The pass in hand
    # is finished, each of its cases refused before it begins: the 60 of
    # the first pass, or they and the three of the one step. With a
    # budget of 400, a search that was not told of the stop would call
    # the module some 340 times more.
    assert len(called) == (60 if where == "pass" else 63)
    assert called[:60] == [case["id"] for case in world.of_set("tune")]
    assert {case.split("-")[0] for case in called[60:]} <= {"dev"}
    assert (closed["rollouts"], closed["sent"]) == (before + 1, before + 1)
    assert transport.proposing == [] and closed["proposals"] == 0
    # The first pass is made on the caller's thread, and a step on another.
    assert seen == [where == "pass"] * requests
    count = None if where == "pass" else 40
    assert (closed["start_right"], closed["best_right"]) == (count, count)
    lines = ran.lines("rollouts.jsonl")
    assert len(lines) == before + 1
    assert lines[-1]["class"] is None and lines[-1]["sent"] is True
    assert not (ran.folder / "stopped.txt").exists()


def test_a_run_that_reaches_its_own_limit_stops(
    world: TuneWorld, tuning_files: AgentFiles, marker_key: str, tasks: list[Task]
) -> None:
    """protects=a run can spend no more than a person said: the call
    that would pass `--max-usd` is refused by the guard, and the run
    stops, and no text is scored 0 for the money that ran out (T2-9);
    fails_when=a run whose calls cost enough to reach its limit inside
    its first pass goes on past the refused call, ends otherwise than
    `stopped` with the guard's own reason and status 1, sends the refused
    call, or counts another amount for the run than the calls it settled;
    no_claim=the scripted provider says each reply cost 4,000 output
    tokens, so that the limit is reached within the first pass.
    """
    files = tuning_files
    dear = {**USAGE, "output_tokens": 4_000}
    each = 700 * 4 + 4_000 * 20 + 1_200 * 5
    transport = Watching(
        world,
        photographs=lambda case, text: message(world.right_answer(case), usage=dear),
        tasks=tasks,
    )
    ran = run_tune(world, files, transport, budget="400", max_usd="1.5")
    assert ran.status == 1, ran.output
    why = ran.record[-1]["why"]
    closed = ended_stopped(ran, transport, files, why)
    said = re.fullmatch(
        r"an attempt that can cost \d+\.\d{6} dollars would take this run, at "
        r"(\d+\.\d{6}), past its limit of 1\.500000",
        why,
    )
    assert said is not None, why
    settled = len(transport.photographed)
    assert 0 < settled < 60
    assert said.group(1) == micro_to_dollars(settled * each)
    assert (closed["rollouts"], closed["sent"]) == (settled + 1, settled)
    assert closed["cost_microusd"] == settled * each
    assert (closed["start_right"], closed["best_right"]) == (None, None)
    lines = ran.lines("rollouts.jsonl")
    assert lines[-1]["class"] is None and lines[-1]["sent"] is False


def errors_handed_to_dspy(monkeypatch: pytest.MonkeyPatch) -> list[BaseException]:
    """Keep every error the module GEPA runs hands DSPy for a case."""
    handed: list[BaseException] = []
    real = gepa_run.Student.forward

    def kept(self: Any, case: str) -> Any:
        try:
            return real(self, case)
        except Exception as error:
            handed.append(error)
            raise

    monkeypatch.setattr(gepa_run.Student, "forward", kept)
    return handed


@pytest.mark.parametrize("where", ["pass", "step"])
def test_an_error_of_no_known_class_in_a_rollout_stops_the_run_by_its_class(
    world: TuneWorld,
    tuning_files: AgentFiles,
    marker_key: str,
    tasks: list[Task],
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
    where: str,
) -> None:
    """protects=an error nobody foresaw stops the run and tells a
    terminal nothing but its class: DSPy writes the text of what a case
    raises, and on its first pass the whole traceback, so the error it is
    handed carries nothing of the first (T2-9);
    fails_when=a run in which the grading raises a `KeyError` whose text
    is a marked sentence, on the first pass or in a step, does not end
    `stopped` with the reason `KeyError` and status 1; standard output,
    standard error or a line of the run holds a word of the sentence;
    `stopped.txt` does not hold the sentence and its traceback; or the
    error DSPy was handed for the case is not the harness's own, carries
    the first error, has no `__suppress_context__`, or has a formatted
    traceback that holds a word of the sentence;
    no_claim=the grading is made to raise for the length of this test.
    """
    files = tuning_files
    fifth = world.of_set("tune")[4]["id"]

    def raises(case: Json, *handed: Any) -> Any:
        if case["id"] == fifth if where == "pass" else case["set"] == "dev":
            raise KeyError(MARKED)
        return grade_case(case, *handed)

    monkeypatch.setattr(tuned, "grade_case", raises)
    handed = errors_handed_to_dspy(monkeypatch)
    transport = Watching(
        world,
        photographs=by_place(world, start=40, child=60, child_wins=True),
        tasks=tasks,
    )
    ran = run_tune(world, files, transport, budget="400")
    ended_stopped(ran, transport, files, "KeyError")
    assert never_said(MARKED, ran, capfd)
    kept = kept_error(ran)
    assert MARKED in kept and "Traceback" in kept and "KeyError" in kept
    assert len(transport.photographed) == (5 if where == "pass" else 61)
    first = handed[0]
    assert isinstance(first, TuneStopped) and str(first) == "KeyError"
    assert first.__cause__ is None and first.__suppress_context__ is True
    shown = "".join(traceback.format_exception(first))
    assert "ZEBRA" not in shown and "ORCHARD" not in shown
    # Every case after it is handed the harness's own error, and no other.
    assert {type(error) for error in handed} == {TuneStopped}
    assert {str(error) for error in handed} == {"KeyError"}


def test_an_error_in_the_module_itself_stops_the_run_by_its_class(
    world: TuneWorld,
    tuning_files: AgentFiles,
    marker_key: str,
    tasks: list[Task],
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
) -> None:
    """protects=all of the module GEPA runs stands inside the rollout's
    guard, and not the task's rollout alone: an error of its own lines
    stops the run, where DSPy would score the case 0 and go on (T2-9);
    fails_when=a run in which the account's note of a rollout begun
    raises for the fifth case does not end `stopped` with that error's
    class and status 1, sends the fifth case's request or a later one, or
    writes a word of the error's text to a terminal;
    no_claim=the account is made to raise for the length of this test.
    """
    files = tuning_files
    real = Account.begun
    fifth = world.of_set("tune")[4]["id"]

    def raises(self: Account, case: str, text: str) -> None:
        if case == fifth:
            raise ValueError(MARKED)
        real(self, case, text)

    monkeypatch.setattr(Account, "begun", raises)
    transport = Watching(world, tasks=tasks)
    ran = run_tune(world, files, transport, budget="400")
    closed = ended_stopped(ran, transport, files, "ValueError")
    assert len(transport.photographed) == 4 and closed["rollouts"] == 4
    assert never_said(MARKED, ran, capfd)
    assert MARKED in kept_error(ran)


# --- A proposal that stops the run ------------------------------------------------------

CUT_OFF = proposal(f"{GOOD}\n\n{MARKED}", stop_reason="max_tokens")


@pytest.mark.parametrize(
    ("reply", "reason", "requests", "noted"),
    [
        (api_error(401, "authentication_error"), ANSWERED_401, 1, {}),
        (api_error(500, "api_error"), FAILED_500, 3, {}),
        (httpx2.ReadTimeout("the read timed out"), TIMED_OUT, 1, {}),
        (CUT_OFF, gepa_run.CANNOT_ANSWER, 3, {"truncated": 3}),
    ],
)
def test_a_proposal_that_cannot_be_had_stops_the_run(
    world: TuneWorld,
    tuning_files: AgentFiles,
    marker_key: str,
    tasks: list[Task],
    reply: Any,
    reason: str,
    requests: int,
    noted: dict[str, int],
) -> None:
    """protects=GEPA drops a step whose proposal raised and goes on, so a
    proposer that cannot be called, or cannot answer, would eat a run's
    budget three rollouts at a time: each stops the run (T2-9);
    fails_when=a run whose proposing call is answered 401, answered 500
    three times, times out, or is cut off three times in a row does not
    end `stopped` with its reason and status 1, sends a request once the
    stop is set, makes another number of proposing requests, or writes a
    `candidate.txt`;
    no_claim=a scripted transport stands in for both models.
    """
    files = tuning_files
    transport = Watching(
        world,
        photographs=by_place(world, start=40, child=60, child_wins=True),
        proposals=[reply],
        tasks=tasks,
    )
    ran = run_tune(world, files, transport, budget="400")
    closed = ended_stopped(ran, transport, files, reason)
    assert len(transport.proposing) == requests
    steps = requests if noted else 1
    assert len(transport.photographed) == 60 + 3 * steps
    assert closed["no_text"] == noted and closed["proposals"] == sum(noted.values())
    assert (closed["start_right"], closed["best_right"]) == (40, 40)


def test_a_proposal_the_guard_refuses_stops_the_run(
    world: TuneWorld, tuning_files: AgentFiles, marker_key: str, tasks: list[Task]
) -> None:
    """protects=a proposal is a call behind the guard as a photograph's
    is: one that would pass the run's own limit is refused and stops the
    run, and GEPA does not go on without it (T2-9);
    fails_when=under a limit that every rollout before the first proposal
    fits and the proposal's own reservation passes by a millionth of a
    dollar, the run sends a proposing request, goes on to another step,
    or ends otherwise than `stopped` with the guard's own reason and
    status 1;
    no_claim=the limit is worked out from a first run under the same
    scripted provider, whose ledger says what each call reserved.
    """
    files = tuning_files
    dear = {**USAGE, "output_tokens": 390}
    val = [case["id"] for case in world.of_set("tune")]

    def provider(case: Json, instructions: str) -> Reply:
        if case["set"] == "tune" and val.index(case["id"]) < 40:
            return message(world.right_answer(case), usage=dear)
        return message("", stop_reason="refusal", usage=dear)

    first = Watching(world, photographs=provider, proposals=[GOOD], tasks=tasks)
    ran = run_tune(world, files, first, budget="66")
    assert ran.status == 0 and "ended: budget" in ran.said, ran.output
    attempts = read_ledger(files.spend_ledger).of_run(ran.run_id)
    place = next(n for n, one in enumerate(attempts) if "proposal" in one.purpose)
    assert place == 63
    spent = sum(one.counts_micro for one in attempts[:place])
    limit = spent + attempts[place].amount_micro - 1
    # Every rollout before the proposal fits under it, and so does the
    # largest call a run asks about before it starts.
    assert limit >= largest_call_micro(ran.record[0]["model"])
    before = 0
    for one in attempts[:place]:
        assert before + one.amount_micro <= limit
        before += one.counts_micro

    second = Watching(world, photographs=provider, proposals=[GOOD], tasks=tasks)
    again = run_tune(world, files, second, budget="66", max_usd=micro_to_dollars(limit))
    reason = (
        f"an attempt that can cost {micro_to_dollars(attempts[place].amount_micro)} "
        f"dollars would take this run, at {micro_to_dollars(spent)}, past its "
        f"limit of {micro_to_dollars(limit)}"
    )
    closed = ended_stopped(again, second, files, reason)
    assert second.proposing == [] and len(second.photographed) == 63
    assert (closed["rollouts"], closed["proposals"]) == (63, 0)
    assert closed["cost_microusd"] == spent


def adapter_raising_from(monkeypatch: pytest.MonkeyPatch, call: int) -> list[int]:
    """Make DSPy's own adapter raise as it writes the proposer's request,
    before the engine is called, from its call of a number on; and count
    its calls."""
    calls = [0]
    real = JSONAdapter.format

    def raises(self: Any, *handed: Any, **named: Any) -> Any:
        calls[0] += 1
        if calls[0] >= call:
            raise ValueError(MARKED)
        return real(self, *handed, **named)

    monkeypatch.setattr(JSONAdapter, "format", raises)
    return calls


@pytest.mark.parametrize("after_no_text", [False, True])
def test_an_error_of_dspys_own_around_the_engine_stops_the_run_by_its_class(
    world: TuneWorld,
    tuning_files: AgentFiles,
    marker_key: str,
    tasks: list[Task],
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
    after_no_text: bool,
) -> None:
    """protects=an error DSPy's own code raises around the engine, where
    no guard of the harness stands, stops the run by its class; and the
    engine's mark of a proposal that gave no text is cleared before each
    asking, so that the error of a later step is not taken for it (T2-9);
    fails_when=a run in which DSPy's adapter raises before the engine is
    called, in the first step or in the step after a proposal that gave
    no text, goes on to another step, ends otherwise than `stopped` with
    the error's class and status 1, sends a proposing request for that
    step, or writes a word of the error's text to a terminal;
    no_claim=the adapter is made to raise for the length of this test.
    """
    files = tuning_files
    # A proposal that gave no text is asked for twice by GEPA, so the
    # adapter writes two requests for it, and the third is the next step's.
    calls = adapter_raising_from(monkeypatch, 3 if after_no_text else 1)
    with_a_sign = f"{GOOD}\n{DEV_SIGNS[0]}"
    transport = Watching(
        world,
        photographs=by_place(world, start=40, child=60, child_wins=True),
        proposals=[with_a_sign, GOOD] if after_no_text else [GOOD],
        tasks=tasks,
    )
    ran = run_tune(world, files, transport, budget="400")
    closed = ended_stopped(ran, transport, files, "ValueError")
    assert never_said(MARKED, ran, capfd)
    assert MARKED in kept_error(ran)
    if after_no_text:
        assert calls == [3] and len(transport.proposing) == 1
        assert len(transport.photographed) == 60 + 3 + 3
        assert closed["no_text"] == {"sign": 1} and closed["proposals"] == 1
    else:
        assert calls == [1] and transport.proposing == []
        assert len(transport.photographed) == 60 + 3
        assert closed["proposals"] == 0


def test_the_engine_calls_no_model_once_the_stop_is_set(
    world: TuneWorld,
    tuning_files: AgentFiles,
    marker_key: str,
    tasks: list[Task],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=once the stop is set no request is begun, a proposal's
    among them, whatever DSPy still calls: the engine looks at the stop
    itself, behind the proposer's own look (T2-9);
    fails_when=a stop that is set after the proposer was asked and before
    DSPy calls the engine, as an interrupt in that moment sets it, is
    followed by a proposing request, or the run ends otherwise than
    `stopped` with that stop's reason;
    no_claim=the stop is set by the test, inside DSPy's adapter, in the
    place of a person's interrupt.
    """
    files = tuning_files
    real = JSONAdapter.format

    def stops_first(self: Any, *handed: Any, **named: Any) -> Any:
        for task in tasks:
            task.stop.set("interrupted")
        return real(self, *handed, **named)

    monkeypatch.setattr(JSONAdapter, "format", stops_first)
    transport = Watching(
        world,
        photographs=by_place(world, start=40, child=60, child_wins=True),
        proposals=[GOOD],
        tasks=tasks,
    )
    ran = run_tune(world, files, transport, budget="400")
    closed = ended_stopped(ran, transport, files, "interrupted")
    assert transport.proposing == [] and len(transport.photographed) == 63
    assert closed["proposals"] == 0


def test_a_stop_in_the_pause_of_a_proposal_ends_its_call(
    world: TuneWorld, tuning_files: AgentFiles, marker_key: str, tasks: list[Task]
) -> None:
    """protects=a proposal's second and third attempts wait by the run's
    own pause, which looks at the stop: after the stop no attempt is made
    (T2-9);
    fails_when=a stop that is set while a proposing call that was
    answered 500 waits for its second attempt is followed by that
    attempt, or the run ends otherwise than `stopped` with that stop's
    reason;
    no_claim=the wait is a function the test hands in, which sets the
    stop itself in the place of a person's interrupt.
    """
    files = tuning_files
    waits: list[float] = []

    def wait(seconds: float) -> None:
        waits.append(seconds)
        for task in tasks:
            task.stop.set("interrupted")

    transport = Watching(
        world,
        photographs=by_place(world, start=40, child=60, child_wins=True),
        proposals=[api_error(500, "api_error")],
        tasks=tasks,
    )
    ran = run_tune(world, files, transport, budget="400", pause=wait)
    ended_stopped(ran, transport, files, "interrupted")
    assert len(transport.proposing) == 1 and waits == [5.0]


# --- The run's own account --------------------------------------------------------------


def test_a_proposal_that_was_never_asked_for_stops_the_run(
    world: TuneWorld,
    tuning_files: AgentFiles,
    marker_key: str,
    tasks: list[Task],
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
) -> None:
    """protects=GEPA catches what the making of the proposer's examples
    raises and goes on to the next step, in a place no guard of the
    harness stands in: the run's account sees that a parent's three were
    not all right and no proposal was asked for (T2-9);
    fails_when=a run in which `make_reflective_dataset` raises after a
    parent's three that were not all right goes on, ends otherwise than
    `stopped` with "no proposal was asked for" and status 1, sends a
    request once the stop is set, or writes a word of the error's text to
    a terminal;
    no_claim=DSPy's function is made to raise for the length of this
    test.
    """
    files = tuning_files

    def raises(self: Any, *handed: Any, **named: Any) -> Any:
        raise ValueError(MARKED)

    monkeypatch.setattr(DspyAdapter, "make_reflective_dataset", raises)
    transport = Watching(
        world,
        photographs=by_place(world, start=40, child=60, child_wins=True),
        proposals=[GOOD],
        tasks=tasks,
    )
    ran = run_tune(world, files, transport, budget="400")
    closed = ended_stopped(ran, transport, files, "no proposal was asked for")
    assert transport.proposing == [] and len(transport.photographed) == 63
    assert closed["rollouts"] == 63
    assert never_said(MARKED, ran, capfd)
    assert not (ran.folder / "stopped.txt").exists()


def test_a_case_dspy_dropped_after_its_rollout_stops_the_run(
    world: TuneWorld,
    tuning_files: AgentFiles,
    marker_key: str,
    tasks: list[Task],
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
) -> None:
    """protects=DSPy catches what the metric raises and scores the case
    as failed, after the case was asked and paid for: the run's account
    sees a rollout whose score was never read (T2-9);
    fails_when=a run in which the metric raises for the fifth case of the
    first pass goes on, ends otherwise than `stopped` with "DSPy dropped
    a case after its rollout" and status 1, sends the sixth case's
    request, or writes a word of the error's text to a terminal;
    no_claim=the metric is made to raise for the length of this test.
    """
    files = tuning_files
    real = gepa_run.metric_of
    fifth = world.of_set("tune")[4]["id"]
    raised: list[str] = []

    def raising(task: Task) -> Any:
        metric = real(task)

        def bad(gold: Any, pred: Any, *more: Any, **named: Any) -> Any:
            if gold.case == fifth and not raised:
                raised.append(gold.case)
                raise ValueError(MARKED)
            return metric(gold, pred, *more, **named)

        return bad

    monkeypatch.setattr(gepa_run, "metric_of", raising)
    transport = Watching(world, tasks=tasks)
    ran = run_tune(world, files, transport, budget="400")
    reason = "DSPy dropped a case after its rollout"
    closed = ended_stopped(ran, transport, files, reason)
    assert raised == [fifth]
    assert len(transport.photographed) == 5 and closed["sent"] == 5
    assert (closed["start_right"], closed["best_right"]) == (None, None)
    assert never_said(MARKED, ran, capfd)


def test_a_pass_of_three_that_was_cut_short_stops_the_run(
    world: TuneWorld,
    tuning_files: AgentFiles,
    marker_key: str,
    tasks: list[Task],
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
) -> None:
    """protects=DSPy catches what a case raises before the module's own
    lines are reached, where no guard of the harness stands, and scores
    the case as failed: the run's account sees a pass of three of which
    only two began (T2-9);
    fails_when=a run in which the second case of a parent's three fails
    before `forward` is reached goes on to a proposal, ends otherwise
    than `stopped` with "a pass of three was cut short" and status 1,
    sends a proposing request, or writes a word of the error's text to a
    terminal;
    no_claim=the module's call is made to raise before `forward` for the
    length of this test.
    """
    files = tuning_files
    real = gepa_run.Student.forward
    of_train: list[str] = []

    def fails_before(self: Any, case: str) -> Any:
        if case.startswith("dev-"):
            of_train.append(case)
            if len(of_train) == 2:
                raise ValueError(MARKED)
        return real(self, case)

    monkeypatch.setattr(gepa_run.Student, "forward", fails_before)
    transport = Watching(
        world,
        photographs=by_place(world, start=40, child=60, child_wins=True),
        proposals=[GOOD],
        tasks=tasks,
    )
    ran = run_tune(world, files, transport, budget="400")
    closed = ended_stopped(ran, transport, files, "a pass of three was cut short")
    assert transport.proposing == [] and len(transport.photographed) == 62
    assert closed["rollouts"] == 62 and closed["proposals"] == 0
    assert never_said(MARKED, ran, capfd)


@pytest.mark.parametrize("changed", ["a score", "a text", "a count of cases"])
def test_scores_of_gepa_that_are_not_the_runs_stop_the_run(
    world: TuneWorld,
    tuning_files: AgentFiles,
    marker_key: str,
    tasks: list[Task],
    monkeypatch: pytest.MonkeyPatch,
    changed: str,
) -> None:
    """protects=what GEPA holds at its end is what the run saw: a case of
    the val set that DSPy dropped before the module was called is seen by
    nothing else (T2-9);
    fails_when=a run whose search hands back, for the starting text,
    another sum of scores than the run's own count, another text, or
    scores for another number of cases than the val set has, ends
    otherwise than `stopped` with "GEPA's account is not the run's" and
    status 1;
    no_claim=what the search hands back is changed by the test; the run
    would have ended with nothing to tune.
    """
    files = tuning_files
    real = gepa_run.optimize

    def other(*handed: Any) -> list[tuple[str, float, int]]:
        ((text, right, scored),) = real(*handed)
        assert (text, right, scored) == (START, 60.0, 60)
        return {
            "a score": [(text, right - 1.0, scored)],
            "a text": [(text + " ", right, scored)],
            "a count of cases": [(text, right, scored - 1)],
        }[changed]

    monkeypatch.setattr(gepa_run, "optimize", other)
    transport = Watching(world, tasks=tasks)
    ran = run_tune(world, files, transport, budget="400")
    closed = ended_stopped(ran, transport, files, "GEPA's account is not the run's")
    assert len(transport.photographed) == 60
    # The counts are the run's own, and are written though it stopped.
    assert (closed["start_right"], closed["best_right"]) == (60, 60)


def test_a_search_that_raises_stops_the_run_by_the_errors_class(
    world: TuneWorld,
    tuning_files: AgentFiles,
    marker_key: str,
    tasks: list[Task],
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
) -> None:
    """protects=a run never ends with status 0, and never without its
    closing line, after an error of the search itself: whatever `compile`
    raises with the stop not set stops the run by its class (T2-9);
    fails_when=a run whose `compile` raises an error with a marked
    sentence as its text ends otherwise than `stopped` with the error's
    class and status 1, lacks its closing line, keeps the lock, writes a
    word of the sentence to a terminal, or does not write the error whole
    to `stopped.txt`;
    no_claim=`compile` is made to raise for the length of this test.
    """
    files = tuning_files

    def raises(self: Any, *handed: Any, **named: Any) -> Any:
        raise RuntimeError(MARKED)

    monkeypatch.setattr(dspy.GEPA, "compile", raises)
    transport = Watching(world, tasks=tasks)
    ran = run_tune(world, files, transport, budget="400")
    closed = ended_stopped(ran, transport, files, "RuntimeError")
    assert transport.got == []
    assert (closed["rollouts"], closed["sent"], closed["proposals"]) == (0, 0, 0)
    assert (closed["start_right"], closed["best_right"]) == (None, None)
    assert never_said(MARKED, ran, capfd)
    kept = kept_error(ran)
    assert MARKED in kept and "RuntimeError" in kept and "Traceback" in kept
    assert ran.lines("rollouts.jsonl") == []
    assert [line["right"] for line in ran.lines("texts.jsonl")] == [None]


# --- The close of a run, and what follows its opening line ------------------------------


def put_forward(
    world: TuneWorld, files: AgentFiles, tasks: list[Task], **named: Any
) -> tuple[Ran, Watching]:
    """A run of T2-6's kind: a proposal that mends the starting text is
    put forward as the candidate."""
    transport = Watching(
        world, photographs=lawn_only_with(world), proposals=[GOOD], tasks=tasks
    )
    return run_tune(world, files, transport, budget="400", **named), transport


def but_for_its_run(line: Json) -> Json:
    """A line of the record without its run's id and its time."""
    return {name: value for name, value in line.items() if name not in ("run", "at")}


def lock_is_free(files: AgentFiles) -> bool:
    guard = SpendGuard(files.spend)
    guard.lock()
    guard.unlock()
    return True


def test_a_close_that_cannot_be_printed_is_written_before_it_is_said(
    world: TuneWorld, tuning_files: AgentFiles, marker_key: str, tasks: list[Task]
) -> None:
    """protects=a paid search is not lost at its last step: once the
    search has returned, the run's files, the record's closing line and
    the page are written before a word of the close is printed, so that
    a terminal that was closed loses the words and nothing else ("A
    run", steps 6 and 7);
    fails_when=a run of T2-6's kind whose printing raises
    `BrokenPipeError` from the first line of its close lacks
    `candidate.txt` or `texts.jsonl`, holds another closing line than the
    same run holds where it can print, lacks its report or its entry of
    the page, ends with status 0, raises out of the function, or keeps
    the lock;
    no_claim=the terminal is a function of the test's own that raises;
    a scripted transport stands in for both models.
    """
    files = tuning_files
    assert files.tuning_runs_document is not None
    whole, _ = put_forward(world, files, tasks)
    assert whole.status == 0 and "ended: full_score" in whole.said
    broken, _ = put_forward(world, files, tasks, write=closed_after(1, MARKED))
    assert broken.status == 1
    # The opening line was printed, and no word of the close.
    assert len(broken.said) == 1 and broken.said[0].startswith("tune ")
    assert (broken.folder / "candidate.txt").read_bytes() == GOOD.encode()
    assert broken.lines("texts.jsonl") == whole.lines("texts.jsonl")
    assert [line["right"] for line in broken.lines("texts.jsonl")] == [49, 60]
    _opened, closed_whole, _again, closed = broken.record
    assert (closed["kind"], closed["run"]) == ("closed", broken.run_id)
    assert but_for_its_run(closed) == but_for_its_run(closed_whole)
    assert closed["ended"] == "full_score" and closed["candidate_fixed_text_sha256"]
    # What the run would have said is kept in its folder.
    report = (broken.folder / "report.txt").read_text().splitlines()
    assert report[0] == broken.said[0]
    assert report[1:] == [
        line.replace(whole.run_id, broken.run_id) for line in whole.said[1:]
    ]
    page = files.tuning_runs_document.read_text()
    assert page == record.render_document(broken.record)
    assert page.count("- Ended: full score") == 2 and "not closed" not in page
    assert not (broken.folder / "stopped.txt").exists()
    # The run did not stop; its close is not whole, and what the printing
    # raised is kept whole beside the run's other files.
    assert broken.ended == Ended(stopped=False, whole=False)
    kept = json.loads((broken.folder / "close-failed.txt").read_text("ascii"))
    assert "BrokenPipeError" in kept and MARKED in kept
    assert lock_is_free(files)


def not_whole(folder: Path, of_what: str, reason: str, stem: str = "") -> list[str]:
    """The two lines a run, or a check, says last of a close that was not
    written whole, where the error could be kept in its folder."""
    kept = folder / f"{stem}close-failed.txt"
    return [
        f"the close of the {of_what} was not written whole: {reason}",
        f"the error that kept it from being written is in {kept}",
    ]


@pytest.mark.parametrize(
    ("name", "in_part"),
    [("texts.jsonl", False), ("candidate.txt", False), ("candidate.txt", True)],
)
def test_a_file_of_the_close_that_cannot_be_written_stops_the_run(
    world: TuneWorld,
    tuning_files: AgentFiles,
    marker_key: str,
    tasks: list[Task],
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
    name: str,
    in_part: bool,
) -> None:
    """protects=a run that cannot write a file of its close does not end
    as if it had: it closes as `stopped`, by the error's class, with its
    closing line, puts nothing forward, and keeps of its folder what can
    still be written ("A run", step 3);
    fails_when=a run of T2-6's kind in which the writing of `texts.jsonl`
    or of `candidate.txt` raises an `OSError` raises out of the function,
    lacks its closing line, closes otherwise than `stopped` with the
    reason `OSError` and status 1, leaves a `candidate.txt`, whole or the
    part that was written before the error, does not keep the error whole
    in `stopped.txt`, loses `texts.jsonl` where the candidate alone could
    not be written, does not say that its close was not written whole
    where `texts.jsonl` still cannot be written when the run is closed as
    stopped, or writes a word of the error's text to a terminal;
    no_claim=the file's writing is made to raise for the length of this
    test, each time it is tried; in one case after a part of the
    candidate was written.
    """
    files = tuning_files
    as_text, as_bytes = Path.write_text, Path.write_bytes
    parts: list[int] = []

    def write_text(self: Path, *handed: Any, **named: Any) -> Any:
        if self.name == name:
            raise OSError(MARKED)
        return as_text(self, *handed, **named)

    def write_bytes(self: Path, data: bytes) -> Any:
        if self.name == name:
            if in_part:
                parts.append(as_bytes(self, data[: len(data) // 2]))
            raise OSError(MARKED)
        return as_bytes(self, data)

    monkeypatch.setattr(Path, "write_text", write_text)
    monkeypatch.setattr(Path, "write_bytes", write_bytes)
    ran, transport = put_forward(world, files, tasks)
    closed = ended_stopped(ran, transport, files, "OSError")
    # A part of the candidate was written, where the test has it so, and
    # is not there after the close.
    assert parts == ([len(GOOD.encode()) // 2] if in_part else [])
    assert (closed["start_right"], closed["best_right"]) == (49, 60)
    assert closed["proposals"] == 1
    assert closed["rollouts"] == len(transport.photographed) == 129
    assert "no candidate beat v1 on tune" in ran.said
    assert never_said(MARKED, ran, capfd)
    kept = kept_error(ran)
    assert MARKED in kept and "OSError" in kept and "Traceback" in kept
    texts = ran.lines("texts.jsonl")
    if name == "candidate.txt":
        # Every text and its count is kept, the one not put forward too,
        # and the close is whole: the run is stopped, and says no more.
        assert [(line["text"], line["right"]) for line in texts] == [
            (START, 49),
            (GOOD, 60),
        ]
        assert ran.ended == Ended(stopped=True, whole=True)
        assert not [line for line in ran.said if "not written whole" in line]
        assert not (ran.folder / "close-failed.txt").exists()
    else:
        # The texts could not be written when the run was closed as
        # stopped either: that is said, and kept, apart from the stop.
        assert not (ran.folder / "texts.jsonl").exists()
        assert ran.ended == Ended(stopped=True, whole=False)
        assert ran.said[-2:] == not_whole(ran.folder, "run", "OSError")
    assert (ran.folder / "report.txt").read_text() == ran.output + "\n"


@pytest.mark.parametrize("what", ["the closing line", "the page"])
def test_a_closing_line_or_a_page_that_cannot_be_written_ends_with_1(
    world: TuneWorld,
    tuning_files: AgentFiles,
    marker_key: str,
    tasks: list[Task],
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
    what: str,
) -> None:
    """protects=a run whose record or page cannot be written at its close
    still keeps its files, says what it found and that its close was not
    written whole, and does not end with status 0 ("A run", steps 6 and
    7);
    fails_when=a run of T2-6's kind in which the appending of the closing
    line, or the writing of the page after it, raises an `OSError` raises
    out of the function, lacks `candidate.txt` or `texts.jsonl`, ends
    with status 0, does not say that its close was not written whole,
    writes a word of the error's text to a terminal, keeps the lock, or,
    where the page alone failed, lacks the closing line the run would
    have had;
    no_claim=the record's function is made to raise for the length of
    this test.
    """
    files = tuning_files
    if what == "the closing line":

        def raises(*handed: Any, **named: Any) -> None:
            raise OSError(MARKED)

        monkeypatch.setattr(record, "append_closed", raises)
    else:
        written: list[int] = []
        real = record.write_document

        def at_the_close(*handed: Any) -> None:
            written.append(1)
            if len(written) == 2:
                raise OSError(MARKED)
            real(*handed)

        monkeypatch.setattr(record, "write_document", at_the_close)
    ran, _ = put_forward(world, files, tasks)
    assert ran.status == 1, ran.output
    assert (ran.folder / "candidate.txt").read_bytes() == GOOD.encode()
    assert [line["right"] for line in ran.lines("texts.jsonl")] == [49, 60]
    assert "ended: full_score" in ran.said
    assert ran.ended == Ended(stopped=False, whole=False)
    assert ran.said[-2:] == not_whole(ran.folder, "run", "OSError")
    assert (ran.folder / "report.txt").read_text() == ran.output + "\n"
    assert never_said(MARKED, ran, capfd)
    kept = json.loads((ran.folder / "close-failed.txt").read_text("ascii"))
    assert MARKED in kept and "OSError" in kept and "Traceback" in kept
    assert not (ran.folder / "stopped.txt").exists()
    kinds = [line["kind"] for line in ran.record]
    if what == "the closing line":
        assert kinds == ["opened"]
    else:
        assert kinds == ["opened", "closed"]
        closed = ran.record[-1]
        assert (closed["ended"], closed["best_right"]) == ("full_score", 60)
        assert closed["candidate_fixed_text_sha256"] is not None
    assert lock_is_free(files)


@pytest.mark.parametrize("what", ["the page", "the run's folder"])
def test_an_error_after_the_opening_line_closes_the_run(
    world: TuneWorld,
    tuning_files: AgentFiles,
    marker_key: str,
    tasks: list[Task],
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
    what: str,
) -> None:
    """protects=no run leaves an opening line with no closing line for an
    error of its own: the page and the run's folder are made after the
    opening line, where whatever is raised closes the run as `stopped`,
    by its class ("A run", step 3);
    fails_when=a run in which the writing of the page at the opening, or
    the making of the run's folder, raises raises out of the function,
    lacks its closing line, closes otherwise than `stopped` with the
    error's class and status 1, sends a request, writes a word of the
    error's text to a terminal, does not say that its close, which has
    no folder to be written into, was not written whole, or keeps the
    lock;
    no_claim=the page's writing, or the folder's making, is made to raise
    for the length of this test; a folder that is there already is the
    next test's.
    """
    files = tuning_files
    assert files.tuning_runs is not None
    if what == "the page":
        written: list[int] = []
        real = record.write_document

        def at_the_opening(*handed: Any) -> None:
            written.append(1)
            if len(written) == 1:
                raise OSError(MARKED)
            real(*handed)

        monkeypatch.setattr(record, "write_document", at_the_opening)
        reason = "OSError"
    else:
        make = Path.mkdir

        def mkdir(self: Path, *handed: Any, **named: Any) -> None:
            if self.parent.name == "inspection-agent":
                raise PermissionError(MARKED)
            make(self, *handed, **named)

        monkeypatch.setattr(Path, "mkdir", mkdir)
        reason = "PermissionError"
    transport = Watching(world, tasks=tasks)
    ran = run_tune(world, files, transport, budget="400")
    assert ran.status == 1, ran.output
    assert transport.got == [] and len(tasks) == 1
    opened, closed = ran.record
    assert (opened["kind"], closed["kind"]) == ("opened", "closed")
    assert closed["run"] == opened["run"]
    assert (closed["ended"], closed["why"]) == ("stopped", reason)
    assert (closed["rollouts"], closed["start_right"]) == (0, None)
    assert f"ended: stopped ({reason})" in ran.said
    assert "no candidate beat v1 on tune" in ran.said
    # The search was never begun, and its opening line never printed.
    assert not [line for line in ran.said if line.startswith("tune ")]
    assert not (files.tuning_runs / "inspection-agent" / opened["run"]).exists()
    # The run stopped, and its close had no folder to be written into:
    # that is said, by the class of what the first of its files raised.
    assert ran.ended == Ended(stopped=True, whole=False)
    assert ran.said[-1] == (
        "the close of the run was not written whole: FileNotFoundError"
    )
    assert never_said(MARKED, ran, capfd)
    assert lock_is_free(files)


def test_a_folder_that_is_there_already_refuses_the_run(
    world: TuneWorld, tuning_files: AgentFiles, marker_key: str, tasks: list[Task]
) -> None:
    """protects=a run writes into the folder it made and into no other's:
    where a folder stands under the run's own id, the run is refused
    before its opening line, so that no close is written into another
    run's folder and no second closing line under that id ("A run", the
    order);
    fails_when=a run whose folder is really there, with another run's
    candidate in it, is not refused, is refused with a line of the record
    or the page written, changes or adds a file of that folder, builds a
    task that sends a request, or keeps the lock;
    no_claim=the run's id is the test's own clock's, so that the folder
    can be made before the run.
    """
    files = tuning_files
    assert files.tuning_runs is not None and files.tuning_runs_record is not None

    def clock() -> datetime.datetime:
        return datetime.datetime(2026, 12, 4, 12, 0, 0, tzinfo=datetime.UTC)

    folder = files.tuning_runs / "inspection-agent" / run_id_at(clock)
    folder.mkdir(parents=True)
    (folder / "candidate.txt").write_bytes(b"another run's candidate")
    transport = Watching(world, tasks=tasks)
    with pytest.raises(EvalError) as refused:
        run_tune(world, files, transport, budget="66", clock=clock)
    there = f"{folder} is there already: "
    assert refused.value.reason == (
        there + "a run makes its own folder, and no run was started"
    )
    assert sorted(path.name for path in folder.iterdir()) == ["candidate.txt"]
    assert (folder / "candidate.txt").read_bytes() == b"another run's candidate"
    assert not files.tuning_runs_record.exists() and transport.got == []
    assert lock_is_free(files)
    # A moment later the id is another, and the run is made.
    ran = run_tune(world, files, transport, budget="66")
    assert ran.status == 0 and ran.folder != folder


def test_a_stopped_run_whose_closing_line_cannot_be_written_says_so(
    world: TuneWorld,
    tuning_files: AgentFiles,
    marker_key: str,
    tasks: list[Task],
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
) -> None:
    """protects=a failure of the close is said whatever the run had come
    to: what the close itself raised is kept apart from the run's stop,
    which keeps its first reason, so that a run that had stopped and
    then could not write its closing line does not leave an opening line
    with no word of why ("A run", steps 6 and 7);
    fails_when=a run that a call answered 401 stopped, and whose closing
    line then cannot be appended, raises out of the function, says
    nothing of its close, does not say why it stopped, does not keep the
    close's error whole in a file of its folder, writes a word of that
    error's text to a terminal, ends with status 0, or keeps the lock;
    no_claim=the record's function is made to raise for the length of
    this test.
    """
    files = tuning_files

    def raises(*handed: Any, **named: Any) -> None:
        raise OSError(MARKED)

    monkeypatch.setattr(record, "append_closed", raises)
    refused = api_error(401, "authentication_error")
    transport = Watching(
        world, photographs=failing(world, refused, "pass", []), tasks=tasks
    )
    ran = run_tune(world, files, transport, budget="400")
    assert ran.status == 1 and ran.ended == Ended(stopped=True, whole=False)
    assert f"ended: stopped ({ANSWERED_401})" in ran.said
    assert ran.said[-2:] == not_whole(ran.folder, "run", "OSError")
    kept = json.loads((ran.folder / "close-failed.txt").read_text("ascii"))
    assert MARKED in kept and "OSError" in kept and "Traceback" in kept
    # The stop had a reason of the project's own, and keeps no error.
    assert not (ran.folder / "stopped.txt").exists()
    assert [line["kind"] for line in ran.record] == ["opened"]
    assert (ran.folder / "report.txt").read_text() == ran.output + "\n"
    assert never_said(MARKED, ran, capfd)
    assert transport.late == 0 and lock_is_free(files)


def test_a_report_that_cannot_be_written_is_said(
    world: TuneWorld,
    tuning_files: AgentFiles,
    marker_key: str,
    tasks: list[Task],
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
) -> None:
    """protects=the last file of the close is held as the others are: a
    report that cannot be written is said after it was tried, and not
    passed over because its own lines were made before it ("A run", step
    7);
    fails_when=a run of T2-6's kind whose `report.txt` cannot be written
    says nothing of it, ends with status 0, lacks its candidate or the
    closing line it would have had, does not keep the error whole in a
    file of its folder, or writes a word of the error's text to a
    terminal;
    no_claim=the file's writing is made to raise for the length of this
    test.
    """
    files = tuning_files
    as_text = Path.write_text

    def write_text(self: Path, *handed: Any, **named: Any) -> Any:
        if self.name == "report.txt":
            raise OSError(MARKED)
        return as_text(self, *handed, **named)

    monkeypatch.setattr(Path, "write_text", write_text)
    ran, _ = put_forward(world, files, tasks)
    assert ran.status == 1 and ran.ended == Ended(stopped=False, whole=False)
    assert (ran.folder / "candidate.txt").read_bytes() == GOOD.encode()
    closed = ran.record[-1]
    assert (closed["kind"], closed["ended"]) == ("closed", "full_score")
    assert "ended: full_score" in ran.said
    assert ran.said[-2:] == not_whole(ran.folder, "run", "OSError")
    assert not (ran.folder / "report.txt").exists()
    kept = json.loads((ran.folder / "close-failed.txt").read_text("ascii"))
    assert MARKED in kept and "OSError" in kept
    assert never_said(MARKED, ran, capfd)
    assert lock_is_free(files)


def test_a_record_that_does_not_parse_is_added_to_by_no_run_and_no_check(
    world: TuneWorld, tuning_files: AgentFiles, marker_key: str, tasks: list[Task]
) -> None:
    """protects=a record that a person must repair gains no line: a run
    reads the tracked record whole before its opening line, and a run
    and a check whose record does not parse are refused as every other
    refusal is made, with no line, no page and no folder ("A run", the
    order);
    fails_when=with an earlier line of the tracked record that does not
    parse, a run or a check adds a line to it, writes the page, makes a
    folder, builds a task, sends a request, is refused with another
    error than the record's own, or keeps the lock; or either command
    exits otherwise than 1 with the record's reason;
    no_claim=the record is a test's own file; a run with the stand-in,
    which writes no line, does not read it.
    """
    files = tuning_files
    assert files.tuning_runs_record is not None and files.tuning_runs is not None
    assert files.tuning_runs_document is not None
    # A ledger first, as a checkout that has spent money has one.
    held(files).unlock()
    run_id = "20261203T100000000000Z"
    damaged = b'{"kind":"opened","run":"' + run_id.encode() + b'"}\nno line at all\n'
    files.tuning_runs_record.parent.mkdir(parents=True, exist_ok=True)
    files.tuning_runs_record.write_bytes(damaged)
    transport = Watching(world, tasks=tasks)

    def nothing_was_done() -> bool:
        assert files.tuning_runs_record is not None and files.tuning_runs is not None
        assert files.tuning_runs_document is not None
        return (
            files.tuning_runs_record.read_bytes() == damaged
            and not files.tuning_runs.exists()
            and not files.tuning_runs_document.exists()
            and transport.got == []
            and tasks == []
            and lock_is_free(files)
        )

    with pytest.raises(RecordError) as refused:
        run_tune(world, files, transport, budget="66")
    reason = refused.value.reason
    assert reason.startswith(f"{files.tuning_runs_record} does not parse at line 2")
    assert nothing_was_done()
    with pytest.raises(RecordError) as refused:
        run_check(world, files, transport, run_id)
    assert refused.value.reason == reason and nothing_was_done()
    # As each command says it.
    arguments = ("--dir", str(world.folder), "--fixture", "--max-usd", "12")
    model_module.testing_transport = transport
    for_a_run = (*arguments, "--from", "v1", "--budget", "66")
    a_run = manage("tune_inspection_agent", *for_a_run)
    assert (a_run.exit_code, a_run.output) == (1, reason) and nothing_was_done()
    a_check = manage("tune_check_inspection_agent", *arguments, "--run", run_id)
    assert (a_check.exit_code, a_check.output) == (1, reason) and nothing_was_done()
    # A run with the stand-in writes no line of the record, and runs.
    stand_in = run_tune(world, files, None, model="stand-in", budget="66")
    assert stand_in.status == 0 and "ended: nothing_to_tune" in stand_in.said
    assert files.tuning_runs_record.read_bytes() == damaged


# --- An interrupt -----------------------------------------------------------------------


@contextlib.contextmanager
def handler_of_the_test(handler: Any) -> Iterator[None]:
    """Set a handler for SIGINT for the length of a test, and put back
    the one that was found."""
    assert on_main(), "a test of an interrupt runs in the main thread"
    found = signal.getsignal(signal.SIGINT)
    signal.signal(signal.SIGINT, handler)
    try:
        yield
    finally:
        signal.signal(
            signal.SIGINT, signal.default_int_handler if found is None else found
        )


# What happens around a second interrupt, in the order it must happen.
STOP_SET = "the stop is set"
SECOND_SENT = "the second signal is sent"
REACHED = "an interrupt reaches the call"


# How long a thread rests between two looks at what a handler noted.
LOOK = 0.005


@dataclass
class Interrupting:
    """What a test of an interrupt holds.

    **Nothing a signal handler runs sets or waits on an event, a lock or
    a condition.** A handler runs in the main thread, between two
    instructions of whatever that thread was doing, and the main thread
    may itself stand inside an event's own lock: a handler that then set
    that event would block the thread for good, and no limit of a wait
    would apply. So a handler's side notes what happened in a plain list,
    `order` for the run's stop and `elsewhere` for a signal the test's
    own handler took, and a thread that waits for it looks at the lists
    in a loop with an end.

    The three events are set by a call's own code and by the test, never
    by a handler, and are waited on by the sending thread alone: the
    transport holds the request the test waits for; the first interrupt
    was handled and nothing was raised in the call for it, which is what
    a second signal waits for; and the test has called the sending off."""

    in_call: threading.Event = field(default_factory=threading.Event)
    go_on: threading.Event = field(default_factory=threading.Event)
    called_off: threading.Event = field(default_factory=threading.Event)
    sent: list[int] = field(default_factory=list)
    order: list[str] = field(default_factory=list)
    elsewhere: list[int] = field(default_factory=list)
    sender: threading.Thread | None = None

    def tell_of_the_stop(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Have the first setting of a run's stop noted, in the list and
        by nothing else: the run's handler is among what sets it."""
        real = Stop.set

        def set_and_note(
            stop: Stop, reason: str, error: BaseException | None = None
        ) -> None:
            real(stop, reason, error)
            if STOP_SET not in self.order:
                self.order.append(STOP_SET)

        monkeypatch.setattr(Stop, "set", set_and_note)

    def handled(self) -> bool:
        """Whether an interrupt was handled: the run's stop is set, or the
        test's own handler took a signal."""
        return STOP_SET in self.order or bool(self.elsewhere)

    def until_handled(self) -> bool:
        """Look for an interrupt to have been handled, in a loop that
        ends after `WAIT` seconds, and say whether one was. In the main
        thread a handler runs between two looks: where it raises, this
        raises."""
        end = time.monotonic() + WAIT
        while not self.handled() and time.monotonic() < end:
            time.sleep(LOOK)
        return self.handled()

    def until_interrupted(self) -> None:
        """Rest in the main thread until an interrupt is raised in it,
        for `WAIT` seconds at the most."""
        end = time.monotonic() + WAIT
        while time.monotonic() < end:
            time.sleep(LOOK)

    def send(self, times: int) -> None:
        """Start the thread that sends SIGINT to the main thread, once
        the transport holds the request: once, or a second time once the
        transport says to go on. Each sending is noted before it is
        made."""
        main = threading.main_thread().ident
        assert main is not None

        def sending() -> None:
            if not self.in_call.wait(WAIT) or self.called_off.is_set():
                return
            self.sent.append(1)
            signal.pthread_kill(main, signal.SIGINT)
            if times == 2:
                self.go_on.wait(WAIT)
                if self.called_off.is_set() or not self.go_on.is_set():
                    return
                self.order.append(SECOND_SENT)
                self.sent.append(2)
                signal.pthread_kill(main, signal.SIGINT)

        self.sender = threading.Thread(target=sending)
        self.sender.start()

    def end(self) -> None:
        """Let the sending thread end, and wait for it: after this no
        signal of the test is on its way. A second signal that was not
        yet sent is called off, and is not sent."""
        self.called_off.set()
        self.in_call.set()
        self.go_on.set()
        assert self.sender is not None
        self.sender.join(WAIT)
        assert not self.sender.is_alive()


def test_an_interrupt_ends_the_call_in_flight_and_begins_no_other(
    world: TuneWorld,
    tuning_files: AgentFiles,
    marker_key: str,
    tasks: list[Task],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=a person's Ctrl-C stops a run without waiting out a pass
    of paid calls on the other thread, and without breaking the call in
    flight: that call is finished and settled, and no other is begun
    (T2-9);
    fails_when=a SIGINT sent to the main thread while a rollout on the
    other thread is in its call reaches the handler that stood before the
    run and not the run's own; the call in flight is not settled; a
    request is sent once the stop is set; the run ends otherwise than
    `stopped` with "interrupted" and status 1; or the handler that stood
    before the run is not put back;
    no_claim=the signal is sent to this process's own main thread, by a
    thread of the test's own, once the transport holds the request; the
    transport holds it until an interrupt was handled.
    """
    files = tuning_files
    held = Interrupting()
    held.tell_of_the_stop(monkeypatch)

    def earlier(number: int, frame: Any) -> None:
        held.elsewhere.append(number)

    usual = by_place(world, start=40, child=60, child_wins=True)
    in_flight: list[str] = []
    on_the_main_thread: list[bool] = []

    def provider(case: Json, instructions: str) -> Reply | None:
        if case["set"] == "dev" and not in_flight:
            in_flight.append(case["id"])
            on_the_main_thread.append(on_main())
            # No signal is sent unless another handler than the test's
            # own stands, as it does inside the search.
            assert signal.getsignal(signal.SIGINT) is not earlier, NO_HANDLER
            held.in_call.set()
            # Held until an interrupt was handled, and not only sent.
            assert held.until_handled(), "no interrupt was handled"
        return usual(case, instructions)

    transport = Watching(world, photographs=provider, proposals=[GOOD], tasks=tasks)
    with handler_of_the_test(earlier):
        held.send(times=1)
        try:
            ran = run_tune(world, files, transport, budget="400")
        finally:
            held.end()
        put_back = signal.getsignal(signal.SIGINT)
    assert held.sent == [1] and held.elsewhere == []
    assert put_back is earlier
    closed = ended_stopped(ran, transport, files, "interrupted")
    assert on_the_main_thread == [False]
    # The call in flight was finished and settled, and no other begun.
    assert len(transport.photographed) == 61 and transport.proposing == []
    attempts = read_ledger(files.spend_ledger).of_run(ran.run_id)
    assert len(attempts) == 61
    assert all(attempt.cost_micro is not None for attempt in attempts)
    lines = ran.lines("rollouts.jsonl")
    assert len(lines) == 61 and lines[-1]["case"] == in_flight[0]
    assert lines[-1]["class"] is not None and lines[-1]["sent"] is True
    assert (closed["rollouts"], closed["sent"]) == (61, 61)


def raises_an_interrupt(called: list[int]) -> Any:
    """A handler as Python's own: it raises `KeyboardInterrupt`. It notes
    that it was called."""

    def handler(number: int, frame: Any) -> None:
        called.append(number)
        raise KeyboardInterrupt

    return handler


@pytest.mark.parametrize("earlier", ["a function", "SIG_DFL", "SIG_IGN"])
def test_a_second_interrupt_reaches_the_run_and_ends_it(
    world: TuneWorld,
    tuning_files: AgentFiles,
    marker_key: str,
    tasks: list[Task],
    monkeypatch: pytest.MonkeyPatch,
    earlier: str,
) -> None:
    """protects=a person's second Ctrl-C breaks off a call the main
    thread itself is in, whatever handler stood before the run: no guard
    of the harness catches it, and the run still closes, as `stopped`,
    with its closing line and the lock let go (T2-9);
    fails_when=with the handler that stood before the run a function,
    `SIG_DFL` or `SIG_IGN`, a second SIGINT sent while the main thread is
    in a call of the first pass does not reach that call as a
    `KeyboardInterrupt`, or is caught by a guard or by one of the two
    tools before it leaves the search; the first interrupt already raises
    in the call, before the second signal is sent; a function that stood
    before is not the one called; the run ends otherwise than `stopped`
    with "interrupted" and status 1; a request is sent after it; or the
    handler that stood before the run is not put back;
    no_claim=the signals are sent to this process's own main thread, by
    a thread of the test's own, the second once the first was handled;
    the transport holds the request until the interrupt reaches it.
    """
    files = tuning_files
    held = Interrupting()
    held.tell_of_the_stop(monkeypatch)
    called: list[int] = []
    before: Any = {
        "a function": raises_an_interrupt(called),
        "SIG_DFL": signal.SIG_DFL,
        "SIG_IGN": signal.SIG_IGN,
    }[earlier]
    fifth = world.of_set("tune")[4]["id"]
    reached: list[type[BaseException]] = []
    on_the_main_thread: list[bool] = []

    def provider(case: Json, instructions: str) -> Reply | None:
        if case["id"] == fifth:
            on_the_main_thread.append(on_main())
            # No signal is sent unless another handler than the test's
            # own stands, as it does inside the search.
            assert signal.getsignal(signal.SIGINT) is not before, NO_HANDLER
            held.in_call.set()
            try:
                # The first interrupt is handled in this thread, between
                # two looks at what its handler noted: the handler sets
                # the stop and returns. Only then is the second signal
                # let go, and it is raised in this thread as it rests.
                if held.until_handled():
                    held.go_on.set()
                    held.until_interrupted()
            except BaseException as error:
                held.order.append(REACHED)
                reached.append(type(error))
                raise
            raise AssertionError("no second interrupt reached the call")
        return None

    # What the search itself raised, as the run's own steps were handed it.
    left: list[type[BaseException]] = []
    search = vars(run_module)["_search"]

    def noted(*handed: Any) -> Any:
        try:
            return search(*handed)
        except BaseException as error:
            left.append(type(error))
            raise

    monkeypatch.setattr(run_module, "_search", noted)
    transport = Watching(world, photographs=provider, tasks=tasks)
    with handler_of_the_test(before):
        held.send(times=2)
        try:
            ran = run_tune(world, files, transport, budget="400")
        finally:
            held.end()
        put_back = signal.getsignal(signal.SIGINT)
    # The first interrupt set the stop and raised nothing in the call:
    # the second signal was sent after it, and only then was anything
    # raised there.
    assert held.order == [STOP_SET, SECOND_SENT, REACHED]
    assert held.sent == [1, 2] and on_the_main_thread == [True]
    # It reached the call, and no guard and neither tool caught it: it
    # left the search as it was raised.
    assert reached == [KeyboardInterrupt] == left
    assert called == ([signal.SIGINT] if earlier == "a function" else [])
    assert put_back is before
    closed = ended_stopped(ran, transport, files, "interrupted")
    assert len(transport.photographed) == 5
    assert (closed["rollouts"], closed["sent"]) == (5, 5)
    assert (closed["start_right"], closed["best_right"]) == (None, None)
    # The call the main thread was in is left open in the ledger.
    ledger = read_ledger(files.spend_ledger)
    assert len(ledger.of_run(ran.run_id)) == 5
    assert [one.purpose["case"] for one in ledger.open_attempts()] == [fifth]
    lines = ran.lines("rollouts.jsonl")
    assert len(lines) == 5 and lines[-1]["class"] is None
    assert lines[-1]["sent"] is True
    assert not (ran.folder / "stopped.txt").exists()


def test_the_tests_of_an_interrupt_leave_the_handler_they_found() -> None:
    """protects=a test of an interrupt cannot leave a handler of its own
    for the tests after it, nor take a signal for the runner's: it runs
    in the main thread and puts back the handler it found;
    fails_when=the block the three tests above set their handler in
    leaves another handler than the one that stood before it, after it
    ended well or with an error;
    no_claim=no signal is sent here.
    """
    found = signal.getsignal(signal.SIGINT)
    with handler_of_the_test(signal.SIG_IGN):
        assert signal.getsignal(signal.SIGINT) is signal.SIG_IGN
    assert signal.getsignal(signal.SIGINT) is found
    with pytest.raises(ValueError, match="inside"), handler_of_the_test(signal.SIG_IGN):
        raise ValueError("inside")
    assert signal.getsignal(signal.SIGINT) is found
