"""A tuning run and a check of its candidate, each from its first step
to its last: the files, the guard, the money, the records
(docs/specs/t2-a-tuning-harness.md, "A run" and "The check of a
candidate").

It imports nothing of DSPy as it is loaded: `tuning.gepa_run` is imported
inside the function that searches, after the command has shown that it
can be imported.

**The order is the eval's**, so that nothing is marked by a run that
cannot start or cannot be paid for: the version and its sets, with every
file held to its pin; the lock, the ledger, the tracked record read whole,
the models and the money; and only then the opening line of the tracked
record. From that line on, whatever this module raises closes the run as
`stopped`, by its reason or its class: the page, the run's folder, the
search and the close all stand where an error is caught.

**The close writes before it speaks.** Once the search has returned, the
run's files are written, `texts.jsonl`, `candidate.txt` and `stopped.txt`,
then the record's closing line and the page, and only then is a word of
the close printed. An error of printing leaves them as written, and the
status is 1. An error in writing a file of a run that had not stopped
closes the run as `stopped`, by its class, and nothing is put forward.
Whatever else the close itself raises is kept apart from the run's stop:
it is said as the close's last line, whatever the run had come to, and
the error is kept whole in a file beside the others where one can still
be written. A check closes in the same order. So a status of 1 is of a
run that stopped or of a close that is not whole, and `Ended` tells the
command which.

**A run changes nothing.** What comes out is a candidate text in a file
under var/tune/, for a person to read. A run is never resumed, and a run
that stopped puts nothing forward: its folder keeps every text and every
rollout.

**What reaches a terminal.** A run prints its opening line, a line for
each text it met, with its SHA-256 and its count, a line for each
proposal that gave no text, with the reason's one word, how it ended,
where the candidate is, and what it cost. It prints no text of a
proposal and no text of an error: an error that stopped the run by its
class is written whole to a file of the run's folder.
"""

import dataclasses
import inspect
import json
import signal
import threading
from collections.abc import Callable
from importlib import metadata
from pathlib import Path
from types import FrameType, TracebackType
from typing import Any, Literal, Self

from django.conf import settings

from agents.evalrun import TOKEN_KINDS, EvalError, Spent, run_id_at, spent_by
from agents.files import AgentFiles, agent_files
from agents.inspection import wait_between_attempts
from agents.inspection_grading import CLASSES
from agents.inspection_model import (
    INSPECTION_PROMPTS,
    InspectionPrompt,
    build_inspection_model,
    fixed_text_sha256,
    largest_call_micro,
    money_problem,
)
from agents.invoice import RunStopped
from agents.model import ModelError, is_live
from agents.prices import UnknownPrice, dollars_to_micro, micro_to_dollars
from agents.record import read_record
from agents.spend import (
    Clock,
    Ledger,
    SpendError,
    SpendGuard,
    read_ledger,
    utc_now,
)
from tuning import record
from tuning.inspection import (
    ADDITIONAL,
    AGENT,
    CANDIDATE,
    INTERRUPTED,
    NOT_USED,
    Read,
    Stop,
    Task,
    TuneStopped,
    problem_of,
    read_sets,
    sha256_of,
)
from tuning.reflection import (
    Reflection,
    build_reflection_model,
    largest_reflection_micro,
)
from world import pictures

Json = dict[str, Any]
Write = Callable[[str], None]

# The most rollouts a budget may name, and how many more than the val
# set's cases the least budget is: one step, a parent's three and a
# child's three, after the first pass.
MOST_ROLLOUTS = 2_000
LEAST_OVER_THE_VAL_SET = 6
# The files of a run's folder.
RUN_FILE = "run.json"
ROLLOUTS_FILE = "rollouts.jsonl"
TEXTS_FILE = "texts.jsonl"
CANDIDATE_FILE = "candidate.txt"
REPORT_FILE = "report.txt"
STOPPED_FILE = "stopped.txt"
# What the close itself raised, where it could not be written or printed
# whole: a file of `stopped.txt`'s kind beside it.
CLOSE_FILE = "close-failed.txt"


# --- What both commands check before the lock ----------------------------------------


def tuning_files(files: AgentFiles) -> tuple[Path, Path, Path]:
    """The harness's three files: the tracked record, its page, and the
    folder of the runs."""
    if (
        files.tuning_runs_record is None
        or files.tuning_runs_document is None
        or files.tuning_runs is None
    ):
        raise EvalError("the tuning harness's three files are not set")
    return files.tuning_runs_record, files.tuning_runs_document, files.tuning_runs


def run_folder(runs: Path, run_id: str) -> Path:
    """The folder of one run of the Inspection agent's tuning."""
    return runs / AGENT / run_id


def limit_of(max_usd: str | None) -> int:
    """A run's own limit, in millionths of a dollar: an amount above
    zero, which is always asked for. A guard with no limit for its run is
    never built."""
    if max_usd is None:
        raise EvalError("--max-usd is needed: every run has a limit of its own")
    try:
        max_micro = dollars_to_micro(max_usd)
    except ValueError as exc:
        raise EvalError(f"--max-usd: {exc}") from None
    if max_micro <= 0:
        raise EvalError("--max-usd: the limit of a run is an amount above zero")
    return max_micro


def budget_of(budget: str | None, val_cases: int) -> int:
    """A run's budget of rollouts: a whole number from the val set's size
    plus 6 to 2,000, written in digits."""
    least = val_cases + LEAST_OVER_THE_VAL_SET
    if (
        budget is None
        or not budget.isascii()
        or not budget.isdigit()
        or len(budget) > len(str(MOST_ROLLOUTS))
        or not least <= int(budget) <= MOST_ROLLOUTS
    ):
        raise EvalError(
            f"--budget: {budget!r} is not a whole number from {least} to "
            f"{MOST_ROLLOUTS:,}"
        )
    return int(budget)


def version_of(name: str | None) -> InspectionPrompt:
    """A version of the fixed text, by its name."""
    prompt = None if name is None else INSPECTION_PROMPTS.get(name)
    if prompt is None:
        raise EvalError(
            f"--from: {name!r} is no version of the fixed text; the versions are "
            f"{', '.join(INSPECTION_PROMPTS)}"
        )
    return prompt


def read_for(world_dir: Path, prompt: InspectionPrompt, fixture: bool) -> Read:
    """What a run or a check of a version reads. A fixture is taken only
    under HA_TESTING."""
    if fixture and not settings.TESTING:
        raise EvalError("--fixture is accepted only under HA_TESTING")
    return read_sets(world_dir, prompt, fixture)


def starting_problem(prompt: InspectionPrompt, read: Read) -> str | None:
    """Why a version cannot be a run's starting text, or None: it has a
    problem, as any candidate can; or its instructions are not their own
    `inspect.cleandoc`, so that DSPy would run another text than the one
    the run names."""
    problem = problem_of(prompt.instructions, read.bodies)
    if problem is not None:
        return (
            f"the fixed text {prompt.version} cannot be a starting text: it has "
            f"the problem {problem}"
        )
    if inspect.cleandoc(prompt.instructions) != prompt.instructions:
        return (
            f"the fixed text {prompt.version} cannot be a starting text: DSPy "
            "would read it back as another text"
        )
    return None


def _ledger(files: AgentFiles) -> Ledger:
    """The spend ledger as it is, or an empty one when there is none."""
    if not files.spend_ledger.exists():
        return Ledger()
    return read_ledger(files.spend_ledger)


def cost_line(spent: Spent) -> str:
    """What a run or a check cost, by the ledger."""
    tokens = ", ".join(
        f"{kind.replace('_', ' ')} {spent.tokens[kind]}" for kind in TOKEN_KINDS
    )
    return (
        f"cost: {micro_to_dollars(spent.cost_micro)} dollars for "
        f"{spent.attempts} attempts, by the project's ledger; tokens: {tokens}"
        + (
            f"; {spent.unsettled} of the attempts have no settled bill and "
            "count at their reservation"
            if spent.unsettled
            else ""
        )
    )


# --- What stops a run outside a rollout ----------------------------------------------

# The errors whose reason is the harness's or the project's own words: the
# harness's own stop, and what stops the eval.
KNOWN_ERRORS = (TuneStopped, RunStopped, SpendError, ModelError, EvalError)


class Steps:
    """The steps of a run, or of a check, after its opening line, as a
    block. Whatever is raised inside it goes no further and stops the
    run: the harness's own stop as it is, what stops the eval with its
    own reason, every other `Exception` by its class, and an interrupt
    that reached the run as "interrupted"."""

    def __init__(self, stop: Stop) -> None:
        self.stop = stop

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        raised: BaseException | None,
        trace: TracebackType | None,
    ) -> bool:
        if raised is None:
            return False
        if isinstance(raised, KeyboardInterrupt):
            self.stop.set(INTERRUPTED)
            return True
        if not isinstance(raised, Exception):
            return False
        if isinstance(raised, KNOWN_ERRORS):
            self.stop.set(raised.reason)
        else:
            self.stop.set(type(raised).__name__, raised)
        return True


class Interrupts:
    """The run's own handler for SIGINT, for the time of the search,
    where the command runs in the main thread. The first interrupt sets
    the run's stop and raises nothing: the request in flight is finished
    and settled, and every rollout, every pause and every proposal after
    it raises at once. A second interrupt is handed on: where the earlier
    handler is a function it is called, and otherwise
    `signal.default_int_handler` is, which raises `KeyboardInterrupt` in
    the main thread. The earlier handler is put back after."""

    def __init__(self, stop: Stop) -> None:
        self.stop = stop
        self.seen = False
        self._set = False
        self._earlier: Any = None

    def __enter__(self) -> Self:
        if threading.current_thread() is threading.main_thread():
            self._earlier = signal.getsignal(signal.SIGINT)
            signal.signal(signal.SIGINT, self._handle)
            self._set = True
        return self

    def _handle(self, number: int, frame: FrameType | None) -> None:
        if not self.seen:
            self.seen = True
            self.stop.set(INTERRUPTED)
            return
        if callable(self._earlier):
            self._earlier(number, frame)
        else:
            signal.default_int_handler(number, frame)

    def __exit__(
        self,
        kind: type[BaseException] | None,
        raised: BaseException | None,
        trace: TracebackType | None,
    ) -> Literal[False]:
        if self._set and self._earlier is not None:
            signal.signal(signal.SIGINT, self._earlier)
        return False


# --- A run ---------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class Ended:
    """How a run or a check came to its end, for the command that started
    it: whether it stopped, and whether its close was written and printed
    whole. The two are apart: a run that found a candidate and could not
    write its page did not stop."""

    stopped: bool
    whole: bool

    @property
    def status(self) -> int:
        """The status `manage.py` exits with: 0 where it did not stop and
        its close is whole, and 1 otherwise."""
        return 0 if self.whole and not self.stopped else 1


def _search(
    task: Task, reflection_model: Reflection, budget: int
) -> list[tuple[str, float, int]]:
    """The search itself. DSPy and GEPA are imported here and nowhere
    before: the command has shown that they can be."""
    from tuning import gepa_run

    return gepa_run.optimize(task, reflection_model, budget)


def _how_it_ended(task: Task) -> str:
    """How a run ended, read after the search has returned or raised and
    after the account's last look."""
    if task.stop.is_set:
        return record.STOPPED
    whole = len(task.val)
    counted = task.account.counts()
    if task.account.count_of(task.start_text) == whole:
        return record.NOTHING_TO_TUNE
    if any(count == whole for _, count in counted):
        return record.FULL_SCORE
    return record.BUDGET


def tune_inspection_agent(
    *,
    world_dir: Path,
    version: str | None,
    budget: str | None,
    max_usd: str | None,
    model_id: str,
    reflection_model_id: str | None,
    fixture: bool,
    write: Write,
    clock: Clock = utc_now,
    pause: Callable[[float], None] | None = None,
) -> Ended:
    """Search for a better text than a version of the Inspection agent's
    fixed text, and say how the run came to its end: whether it stopped,
    and whether its close was written and printed whole. Its status is 0
    for a run that ended as `nothing_to_tune`, `full_score` or `budget`
    and closed whole, and 1 otherwise. `pause` waits between two attempts
    of one call; left out, it sleeps. Raises `EvalError`, `RecordError`,
    `SpendError` or `ModelError` for a run that cannot start: nothing is
    written for it."""
    # 1. The version and its sets. Nothing is called and nothing is
    # written for a file that is not the pinned one.
    prompt = version_of(version)
    read = read_for(world_dir, prompt, fixture)
    rollouts_budget = budget_of(budget, len(read.val))
    max_micro = limit_of(max_usd)
    proposing_id = model_id if reflection_model_id is None else reflection_model_id
    live = is_live(model_id)
    if live != is_live(proposing_id):
        raise EvalError(
            "the stand-in is taken for both models or for neither: it reads no "
            "instructions and proposes none"
        )
    problem = starting_problem(prompt, read)
    if problem is not None:
        raise EvalError(problem)
    files = agent_files()
    runs_record, runs_document, runs = tuning_files(files)
    run_id = run_id_at(clock)
    folder = run_folder(runs, run_id)
    text_sha256 = fixed_text_sha256(prompt)
    known: dict[str, pictures.Scene] = {}
    said: list[str] = []

    def say(line: str) -> None:
        said.append(line)
        write(line)

    # 2. The lock, the ledger, the models and the money. With the
    # stand-in there is no guard and no record.
    guard = (
        SpendGuard(files.spend, run_max_micro=max_micro, clock=clock) if live else None
    )
    try:
        ledger = Ledger()
        if guard is not None:
            guard.lock()
            ledger = guard.ready()
            # The record is read whole before a line is added to it: one
            # that does not parse is a person's to repair, and the run is
            # refused with no line and no folder.
            read_record(runs_record)
        try:
            model = build_inspection_model(model_id, guard, known=known)
            reflection_model = build_reflection_model(proposing_id, guard)
        except UnknownPrice as exc:
            raise EvalError(f"{exc.model} cannot be called: {exc.reason}") from None
        if guard is not None:
            for needed, what in (
                (largest_call_micro(model_id), "one call of the largest size"),
                (
                    largest_reflection_micro(proposing_id),
                    "one proposal of the largest size",
                ),
            ):
                refusal = money_problem(
                    guard=guard,
                    ledger=ledger,
                    max_micro=max_micro,
                    needed_micro=needed,
                    what=what,
                )
                if refusal is not None:
                    raise EvalError(refusal)
        # The task writes nothing as it is built.
        task = Task(
            purpose={"run": run_id},
            start=prompt,
            read=read,
            model=model,
            guard=guard,
            known=known,
            pause=wait_between_attempts if pause is None else pause,
            rollouts=folder / ROLLOUTS_FILE,
        )
        # A run writes into the folder it makes, and into no other's: one
        # that is there already refuses the run, with no line written.
        if folder.exists():
            raise EvalError(
                f"{folder} is there already: a run makes its own folder, and "
                "no run was started"
            )

        # 3. The opening line; then the page and the run's folder.
        dspy_version = metadata.version("dspy")
        gepa_version = metadata.version("gepa")
        at = clock().isoformat()
        opened = {
            "at": at,
            "run": run_id,
            "agent": AGENT,
            "version": prompt.version,
            "fixed_text_sha256": text_sha256,
            "model": model_id,
            "reflection_model": proposing_id,
            "train": read.sets.train,
            "val": read.sets.val,
            "check": read.sets.check,
            "golden_sha256": read.golden.sha256,
            "tune_sha256": read.tune.sha256,
            "budget": rollouts_budget,
            "max_usd": max_usd,
            "dspy": dspy_version,
            "gepa": gepa_version,
        }
        if live:
            record.append_opened(
                runs_record,
                at=at,
                run_id=run_id,
                agent=AGENT,
                version=prompt.version,
                fixed_text_sha256=text_sha256,
                model=model_id,
                reflection_model=proposing_id,
                train=read.sets.train,
                val=read.sets.val,
                check=read.sets.check,
                golden_sha256=read.golden.sha256,
                tune_sha256=read.tune.sha256,
                budget=rollouts_budget,
                max_usd=str(max_usd),
                dspy=dspy_version,
                gepa=gepa_version,
            )
        # The opening line stands. From here on whatever this function
        # raises closes the run as stopped: the page, the run's folder,
        # the search and the close each stand in a block that catches it.
        with Steps(task.stop):
            if live:
                record.write_document(runs_record, runs_document)
            folder.mkdir(parents=True, exist_ok=False)
            (folder / RUN_FILE).write_text(
                json.dumps(
                    {**opened, "additional_sha256": sha256_of(ADDITIONAL)},
                    sort_keys=True,
                )
                + "\n",
                encoding="ascii",
            )
            say(
                f"tune {run_id}: from {prompt.version} of the {AGENT}, shown "
                f"{read.sets.train}, scored on {read.sets.val}, model {model_id}, "
                f"proposing model {proposing_id}, budget {rollouts_budget} "
                f"rollouts, limit {max_usd} dollars"
            )
            # 4. The search, and the account's last look.
            with Interrupts(task.stop):
                held = _search(task, reflection_model, rollouts_budget)
            task.account.returned(held)

        # 5. How it ended, and the candidate. The search has returned: from
        # here to the closing line nothing is printed.
        with Steps(task.stop):
            task.close()
        spent = _spent(files, run_id, task.stop)
        close = _close_of(task, prompt, read, folder)

        # 6. The run's files first: every text, the candidate, and the
        # error that stopped the run. What the close itself raises from
        # here on is kept apart from the run's stop, so that it is said
        # whatever the run had come to.
        failed = Stop()
        _write_folder(folder, close, task.stop, failed)
        if task.stop.is_set and close.ended != record.STOPPED:
            # A file of the run could not be written. The run closes as
            # stopped, by the error's class, and puts nothing forward: a
            # `candidate.txt` that was written, whole or in part, is
            # taken away, and what can still be written of the folder is.
            close = _close_of(task, prompt, read, folder)
            with Steps(failed):
                (folder / CANDIDATE_FILE).unlink(missing_ok=True)
            _write_folder(folder, close, task.stop, failed)

        # 7. The closing line and the page, and what the run says, kept in
        # the run's folder. Only then is a word of the close printed.
        lines = [*close.lines]
        kept = folder / STOPPED_FILE
        if kept.exists():
            lines.append(f"the error that stopped the run is in {kept}")
        lines += [close.last, cost_line(spent)]
        unwritten = folder / CLOSE_FILE
        if live:
            with Steps(failed):
                record.append_closed(
                    runs_record,
                    at=clock().isoformat(),
                    run_id=run_id,
                    ended=close.ended,
                    why=close.why,
                    rollouts=task.made,
                    sent=task.sent,
                    proposals=close.proposals,
                    no_text=close.no_text,
                    start_right=close.start_right,
                    best_right=close.best_right,
                    candidate_fixed_text_sha256=close.candidate_sha256,
                    tokens=spent.tokens,
                    cost_microusd=spent.cost_micro,
                )
                record.write_document(runs_record, runs_document)
        # The report holds what the run says, the close's own failure
        # among it. A report that cannot be written is said after it.
        with Steps(failed):
            (folder / REPORT_FILE).write_text(
                "\n".join([*said, *lines, *_not_whole(failed, "run", unwritten)])
                + "\n",
                encoding="utf-8",
            )
        lines += _not_whole(failed, "run", unwritten)
        # An error of printing leaves everything above as it was written,
        # and is kept in the run's folder as the others are.
        with Steps(failed):
            for line in lines:
                write(line)
        _not_whole(failed, "run", unwritten)
        return Ended(stopped=task.stop.is_set, whole=not failed.is_set)
    finally:
        if guard is not None:
            guard.unlock()


@dataclasses.dataclass(frozen=True)
class Close:
    """How a run closes, worked out from the run's own account once the
    search has returned: how it ended and, for a run that stopped, why;
    the two counts; the candidate, where one is put forward, with the hash
    of its fixed text; the proposals and those that gave no text, by
    reason; the lines of `texts.jsonl`; and what the run says of it all:
    a line for each text and how it ended, and last where the candidate
    is, or that there is none."""

    ended: str
    why: str | None
    start_right: int | None
    best_right: int | None
    candidate: str | None
    candidate_sha256: str | None
    proposals: int
    no_text: dict[str, int]
    texts: list[Json]
    lines: list[str]
    last: str


def _close_of(task: Task, prompt: InspectionPrompt, read: Read, folder: Path) -> Close:
    """Work out how a run closes. It writes nothing and prints nothing: a
    run whose stop is set after it was asked is asked again."""
    ended = _how_it_ended(task)
    account = task.account
    best = account.best()
    start_right = account.count_of(task.start_text)
    candidate: str | None = None
    if (
        ended in (record.FULL_SCORE, record.BUDGET)
        and best is not None
        and best[0] != task.start_text
    ):
        candidate = best[0]
    candidate_sha256 = (
        None
        if candidate is None
        else fixed_text_sha256(
            dataclasses.replace(prompt, instructions=candidate, version=CANDIDATE)
        )
    )
    texts: list[Json] = [
        {
            "start": True,
            "text": task.start_text,
            "sha256": sha256_of(task.start_text),
            "length": len(task.start_text),
            "right": start_right,
        }
    ]
    of_the_start = (
        f"text 1, the starting text {prompt.version}: sha256 "
        f"{sha256_of(task.start_text)}, {_count_said(start_right, read)}"
    )
    lines = [of_the_start]
    no_text: dict[str, int] = {}
    met = 1
    for place, proposal in enumerate(account.proposals, start=1):
        if proposal.reason is None and proposal.text is not None:
            met += 1
            right = account.count_of(proposal.text)
            texts.append(
                {
                    "proposal": place,
                    "text": proposal.text,
                    "sha256": sha256_of(proposal.text),
                    "length": len(proposal.text),
                    "right": right,
                }
            )
            lines.append(
                f"text {met}, of proposal {place}: sha256 "
                f"{sha256_of(proposal.text)}, {_count_said(right, read)}"
            )
        else:
            reason = str(proposal.reason)
            no_text[reason] = no_text.get(reason, 0) + 1
            texts.append({"proposal": place, "reason": reason, "text": proposal.text})
            lines.append(f"proposal {place}: no text ({reason})")
    if ended == record.STOPPED:
        lines.append(f"ended: stopped ({task.stop.reason})")
    else:
        lines.append(f"ended: {ended}")
    if candidate is None:
        last = f"no candidate beat {prompt.version} on {read.sets.val}"
    else:
        last = (
            f"candidate: {folder / CANDIDATE_FILE}, sha256 {sha256_of(candidate)}; "
            "it is a text for a person to read, and changes nothing"
        )
    return Close(
        ended=ended,
        why=task.stop.reason if ended == record.STOPPED else None,
        start_right=start_right,
        best_right=None if best is None else best[1],
        candidate=candidate,
        candidate_sha256=candidate_sha256,
        proposals=len(account.proposals),
        no_text=no_text,
        texts=texts,
        lines=lines,
        last=last,
    )


def _write_texts(folder: Path, close: Close, error: str | None) -> None:
    """`texts.jsonl`: each line as the records' lines are written."""
    (folder / TEXTS_FILE).write_text(
        "".join(
            json.dumps(line, sort_keys=True, separators=(",", ":")) + "\n"
            for line in close.texts
        ),
        encoding="ascii",
    )


def _write_candidate(folder: Path, close: Close, error: str | None) -> None:
    """`candidate.txt`: the candidate as UTF-8 with nothing added."""
    if close.candidate is not None:
        (folder / CANDIDATE_FILE).write_bytes(close.candidate.encode("utf-8"))


def _write_stopped(folder: Path, close: Close, error: str | None) -> None:
    """`stopped.txt`, for a run that an error stopped by its class: that
    error whole, as one JSON text, so that no character of it is raw."""
    if close.ended == record.STOPPED and error is not None:
        (folder / STOPPED_FILE).write_text(json.dumps(error) + "\n", encoding="ascii")


def _write_folder(folder: Path, close: Close, stop: Stop, failed: Stop) -> None:
    """Write what a run's folder holds of its close, each file whole and
    each in a block of its own, so that one that cannot be written keeps
    no other from being written. Where a file of a run that had not
    stopped cannot be written, the run's stop is set by the error's class
    and nothing more is written: the run is then closed again, as
    stopped. Where the run had stopped, a file that cannot be written is
    a failure of the close itself, and is noted apart from the run's
    stop, in `failed`."""
    had_stopped = close.ended == record.STOPPED
    for write_file in (_write_texts, _write_candidate, _write_stopped):
        with Steps(failed if had_stopped else stop):
            write_file(folder, close, stop.error)
        if stop.is_set and not had_stopped:
            return


def _not_whole(failed: Stop, of_what: str, kept_at: Path) -> list[str]:
    """What is said of a close that could not be written or printed
    whole: nothing where it was; and otherwise that it was not, with the
    class of what the close itself raised, whatever the run or the check
    had come to before. The error is kept whole in a file beside the
    others, as one JSON text, where one can still be written, and the
    line after says where."""
    if not failed.is_set:
        return []
    lines = [f"the close of the {of_what} was not written whole: {failed.reason}"]
    if failed.error is not None:
        with Steps(failed):
            kept_at.write_text(json.dumps(failed.error) + "\n", encoding="ascii")
    if kept_at.exists():
        lines.append(f"the error that kept it from being written is in {kept_at}")
    return lines


def _spent(files: AgentFiles, run_id: str, stop: Stop) -> Spent:
    """What the ledger holds under a run's id, or a check's. Where the
    ledger cannot be read, the stop is set as for any other error after
    the opening line, and nothing is counted."""
    spent = Spent(
        tokens=dict.fromkeys(TOKEN_KINDS, 0), cost_micro=0, attempts=0, unsettled=0
    )
    with Steps(stop):
        spent = spent_by(_ledger(files), run_id)
    return spent


def _count_said(right: int | None, read: Read) -> str:
    """A text's count on the val set, as a run prints it."""
    if right is None:
        return f"no count on {read.sets.val}"
    return f"{right} right of {len(read.val)} on {read.sets.val}"


# --- The check of a candidate --------------------------------------------------------


def check_candidate(
    *,
    world_dir: Path,
    run_id: str | None,
    max_usd: str | None,
    fixture: bool,
    write: Write,
    clock: Clock = utc_now,
    pause: Callable[[float], None] | None = None,
) -> Ended:
    """Ask the starting text and the candidate of one run, each once, for
    every case of the run's held-back set, which no run scores a text on,
    and say how the check came to its end: whether it stopped, and
    whether its close was written and printed whole. Its status is 0 for
    a check that asked every case and closed whole, and 1 otherwise. The
    model is the run's own, by its opening line, so that the two texts
    are compared under the model the candidate was chosen with. Raises
    `EvalError`, `RecordError`, `SpendError` or `ModelError` for a check
    that cannot start: nothing is written for it."""
    files = agent_files()
    runs_record, runs_document, runs = tuning_files(files)
    if run_id is None:
        raise EvalError("--run is needed: the id of the run whose candidate is checked")
    lines = read_record(runs_record)
    opening = record.opening_of(lines, run_id)
    if opening is None:
        raise EvalError(f"the record of the tuning runs holds no run {run_id}")
    closing = record.closing_of(lines, run_id)
    if closing is None:
        raise EvalError(f"run {run_id} is not closed: it put nothing forward")
    candidate_sha256 = closing.get("candidate_fixed_text_sha256")
    if candidate_sha256 is None:
        raise EvalError(f"run {run_id} put no candidate forward")
    prompt = version_of(opening.get("version"))
    if fixed_text_sha256(prompt) != opening.get("fixed_text_sha256"):
        raise EvalError(
            f"the fixed text {prompt.version} is no longer the text run {run_id} "
            "started from"
        )
    folder = run_folder(runs, run_id)
    path = folder / CANDIDATE_FILE
    if not path.exists():
        raise EvalError(f"{path} does not exist")
    candidate: str | None
    try:
        candidate = path.read_bytes().decode("utf-8")
    except UnicodeDecodeError:
        candidate = None
    if candidate is None or (
        fixed_text_sha256(
            dataclasses.replace(prompt, instructions=candidate, version=CANDIDATE)
        )
        != candidate_sha256
    ):
        raise EvalError(f"{path} is not the candidate run {run_id} put forward")
    read = read_for(world_dir, prompt, fixture)
    if read.tune.sha256 != opening.get("tune_sha256"):
        raise EvalError(
            f"{read.tune.path} is no longer the file the texts of run {run_id} "
            "were scored on"
        )
    max_micro = limit_of(max_usd)
    model_id = str(opening.get("model"))
    check_id = run_id_at(clock)
    known: dict[str, pictures.Scene] = {}
    guard = (
        SpendGuard(files.spend, run_max_micro=max_micro, clock=clock)
        if is_live(model_id)
        else None
    )
    try:
        ledger = Ledger()
        if guard is not None:
            guard.lock()
            ledger = guard.ready()
        # The record was read before the lock, to refuse what can be
        # refused there. It is read again, whole, under the lock and
        # before the check's opening line, as a run reads it: a line that
        # was torn in between gains no line of this check.
        read_record(runs_record)
        try:
            model = build_inspection_model(model_id, guard, known=known)
        except UnknownPrice as exc:
            raise EvalError(f"{exc.model} cannot be called: {exc.reason}") from None
        if guard is not None:
            refusal = money_problem(
                guard=guard,
                ledger=ledger,
                max_micro=max_micro,
                needed_micro=largest_call_micro(model_id),
                what="one call of the largest size",
            )
            if refusal is not None:
                raise EvalError(refusal)
        task = Task(
            # The check's calls are reserved under its own id, so that
            # what the ledger holds under the run's id is not moved.
            purpose={"run": check_id, "of": run_id},
            start=prompt,
            read=read,
            model=model,
            guard=guard,
            known=known,
            pause=wait_between_attempts if pause is None else pause,
            rollouts=folder / f"check-{check_id}.jsonl",
        )
        record.append_check_opened(
            runs_record,
            at=clock().isoformat(),
            check_id=check_id,
            run_id=run_id,
            model=model_id,
            check=read.sets.check,
            tune_sha256=read.tune.sha256,
            start_fixed_text_sha256=fixed_text_sha256(prompt),
            candidate_fixed_text_sha256=str(candidate_sha256),
            max_usd=str(max_usd),
        )
        counts = {
            "start": dict.fromkeys(CLASSES, 0),
            "candidate": dict.fromkeys(CLASSES, 0),
        }
        # The opening line stands. From here on whatever this function
        # raises closes the check as stopped.
        with Steps(task.stop):
            record.write_document(runs_record, runs_document)
            write(
                f"check {check_id} of run {run_id}: {len(read.check)} cases of "
                f"{read.sets.check}, model {model_id}, limit {max_usd} dollars"
            )
            for case in read.check:
                # The starting text first, and then the candidate.
                for which, text in (
                    ("start", prompt.instructions),
                    ("candidate", candidate),
                ):
                    rolled = task.rollout(case["id"], text)
                    if rolled.grade == NOT_USED:
                        raise RunStopped(
                            "a text of the check has a problem and was not asked"
                        )
                    counts[which][rolled.grade] += 1
        with Steps(task.stop):
            task.close()
        spent = _spent(files, check_id, task.stop)

        # The close, in a run's order: the error that stopped the check,
        # kept whole; then the record's line and the page; and only then
        # a word of it. An error of printing leaves them as written. What
        # the close itself raises is kept apart from the check's stop, so
        # that it is said whatever the check had come to.
        stopped = task.stop.is_set
        failed = Stop()
        unwritten = folder / f"check-{check_id}-{CLOSE_FILE}"
        words: list[str] = []
        if stopped:
            words.append(f"the check stopped: {task.stop.reason}")
            if task.stop.error is not None:
                # As a run's: one JSON text, so that no character is raw.
                kept = folder / f"check-{check_id}-{STOPPED_FILE}"
                with Steps(failed):
                    kept.write_text(
                        json.dumps(task.stop.error) + "\n", encoding="ascii"
                    )
                if kept.exists():
                    words.append(f"the error that stopped the check is in {kept}")
        else:
            for which, name in (
                ("start", f"the starting text {prompt.version}"),
                ("candidate", "the candidate"),
            ):
                words.append(
                    f"{name}: "
                    + ", ".join(
                        f"{grade.replace('_', ' ')} {counts[which][grade]}"
                        for grade in CLASSES
                    )
                    + f", of {len(read.check)}"
                )
            words.append(record.ASKED_ONCE)
        words.append(cost_line(spent))
        with Steps(failed):
            if stopped:
                record.append_check_stopped(
                    runs_record,
                    at=clock().isoformat(),
                    check_id=check_id,
                    run_id=run_id,
                    why=str(task.stop.reason),
                    rollouts=task.made,
                    tokens=spent.tokens,
                    cost_microusd=spent.cost_micro,
                )
            else:
                record.append_checked(
                    runs_record,
                    at=clock().isoformat(),
                    check_id=check_id,
                    run_id=run_id,
                    start=counts["start"],
                    candidate=counts["candidate"],
                    sent=task.sent,
                    tokens=spent.tokens,
                    cost_microusd=spent.cost_micro,
                )
            record.write_document(runs_record, runs_document)
        words += _not_whole(failed, "check", unwritten)
        with Steps(failed):
            for word in words:
                write(word)
        _not_whole(failed, "check", unwritten)
        return Ended(stopped=stopped, whole=not failed.is_set)
    finally:
        if guard is not None:
            guard.unlock()
