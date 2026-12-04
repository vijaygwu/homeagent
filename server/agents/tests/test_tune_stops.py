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
until the handler has run, by an event the handler's own work sets; and
the sending thread has ended before the test's handler is taken off. No
test waits to see that something has not happened.
"""

import contextlib
import json
import re
import signal
import threading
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

from agents.files import AgentFiles
from agents.inspection_grading import grade_case
from agents.inspection_model import INSTRUCTIONS_V1, largest_call_micro
from agents.prices import micro_to_dollars
from agents.spend import SpendGuard, read_ledger
from agents.tests.inspection_eval_support import USAGE
from agents.tests.support import api_error, message
from agents.tests.tune_support import (
    Photographs,
    Ran,
    Reply,
    Scripted,
    TuneWorld,
    by_place,
    mended,
    proposal,
    run_tune,
    with_tuning_files,
    write_tune_world,
)
from tuning import gepa_run
from tuning import inspection as tuned
from tuning import run as run_module
from tuning.inspection import Account, Stop, Task, TuneStopped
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
    # Once the stop was set, nothing was sent.
    assert transport.late == 0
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
    request once the stop is set, keeps the lock, or tries the call
    another number of times;
    no_claim=a scripted transport stands in for the provider.
    """
    files = tuning_files
    seen: list[bool] = []
    transport = Watching(
        world, photographs=failing(world, reply, where, seen), tasks=tasks
    )
    ran = run_tune(world, files, transport, budget="400")
    closed = ended_stopped(ran, transport, files, reason)
    before = 4 if where == "pass" else 60
    assert len(transport.photographed) == before + requests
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


@dataclass
class Interrupting:
    """What a test of an interrupt holds: an event the transport sets
    when it has the request the test waits for, an event that is set when
    an interrupt was handled, by the run's stop being set or by the
    test's own handler, and the thread that sends."""

    in_call: threading.Event = field(default_factory=threading.Event)
    handled: threading.Event = field(default_factory=threading.Event)
    called_off: threading.Event = field(default_factory=threading.Event)
    sent: list[int] = field(default_factory=list)
    sender: threading.Thread | None = None

    def tell_of_the_stop(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Have every setting of a run's stop set the event."""
        real = Stop.set
        handled = self.handled

        def set_and_tell(
            stop: Stop, reason: str, error: BaseException | None = None
        ) -> None:
            real(stop, reason, error)
            handled.set()

        monkeypatch.setattr(Stop, "set", set_and_tell)

    def send(self, times: int) -> None:
        """Start the thread that sends SIGINT to the main thread, once
        the transport holds the request: once, or a second time when the
        first was handled."""
        main = threading.main_thread().ident
        assert main is not None

        def sending() -> None:
            if not self.in_call.wait(WAIT) or self.called_off.is_set():
                return
            signal.pthread_kill(main, signal.SIGINT)
            self.sent.append(1)
            if times == 2 and self.handled.wait(WAIT):
                signal.pthread_kill(main, signal.SIGINT)
                self.sent.append(2)

        self.sender = threading.Thread(target=sending)
        self.sender.start()

    def end(self) -> None:
        """Let the sending thread end, and wait for it: after this no
        signal of the test is on its way."""
        self.called_off.set()
        self.in_call.set()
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
    elsewhere: list[int] = []

    def earlier(number: int, frame: Any) -> None:
        elsewhere.append(number)
        held.handled.set()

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
            assert held.handled.wait(WAIT), "no interrupt was handled"
        return usual(case, instructions)

    transport = Watching(world, photographs=provider, proposals=[GOOD], tasks=tasks)
    with handler_of_the_test(earlier):
        held.send(times=1)
        try:
            ran = run_tune(world, files, transport, budget="400")
        finally:
            held.end()
        put_back = signal.getsignal(signal.SIGINT)
    assert held.sent == [1] and elsewhere == []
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
    tools before it leaves the search; a function that stood before is
    not the one called; the run ends otherwise than `stopped` with "interrupted" and
    status 1; a request is sent after it; or the handler that stood
    before the run is not put back;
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
    never = threading.Event()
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
                never.wait(WAIT)
            except BaseException as error:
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
