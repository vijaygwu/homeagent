"""The eval of the architectural request agent: run it on one set of the
golden file, grade every case, and say whether the run passes
(docs/specs/m4-8-architectural-request-agent.md, "How it is measured").

`manage.py eval_architectural_request_agent` is the one way the build may
call the model for this agent outside a product run. A run is only ever made
on the pinned file, whose hash is in world/architectural_cases.py, beside the
pinned documents of the world, both files of them, and their pinned answer
key. **While that hash is None no run is made at all**, of `dev` or of
another set, with a model or with the stand-in: the file waits to be read by
somebody who did not write it. Under HA_TESTING, and only there, a fixture
file may stand in for the golden file; such a run is a fixture run and writes
nothing to the tracked records of this checkout.

**It needs no database and opens no connection to one.** A case is a made-up
request with its association, the clauses written for it, and what is right
for it. For each case, in the file's order, the eval builds the request with
the runner's own `build_request`, from the case and from the sections in
force of its association's documents with the case's own in their places;
calls the model; checks the reply with the runner's own `check_reading`; and
grades what stood. It writes no row and works out no date.

The requests and the documents are made up, written by this project. A score
says nothing of a real owner's request, of a real association's documents, or
of a rule that another section limits. The report says so wherever it reports
a score.

Before a run's opening line is written it makes sure that the run can start
and can be paid for, so that no set is marked spent by a run that cannot: one
call of the largest size must fit under both limits; and a set of 120 is run
only with a model, a fixed text and a golden file that have completed a live
`dev` run in this checkout, and only where 120 calls at one and a half times
that run's dearest settled call fit as well. The guard then asks both limits
again before each call.

Tuning and measuring are kept apart as the other agents' are. The fixed text
is tuned on the `dev` cases only. A set of 120 is run once, on a set that no
earlier run or inspection touched, and it is marked spent in the tracked
record before the run does anything else with it. `holdout-a` is opened only
where the measurement on `test` failed and the fixed text was changed since,
or after the one pass the record names, for the text that passed.
A run is never resumed. One that stops inside a set of 120 has spent the set:
it is closed at once as not completed, with how far it got, and is no
measurement, passed or failed.

`--limit N` is for `dev` alone: the run takes the first N cases of `dev` in
the file's order, writes its opening line, as every live run does, and no
closing line. It is no completed `dev` run. It is how the first live call is
tried, and it prints each call's tokens of each kind beside the bytes of its
request. Only a run of `dev` may be traced.

A reply is stored nowhere but in the run's own folder, under var/, which git
ignores.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from django.conf import settings

from agents.architectural_request import (
    ArchitecturalModelRequest,
    CheckedReading,
    ReaderReply,
    RequestSent,
    ask_reader,
    build_request,
    check_reading,
)
from agents.architectural_request_grading import (
    BAR_IN_WORDS,
    CLASSES,
    MEASURED_CASES,
    NO_ANSWER,
    RIGHT,
    Graded,
    Score,
    bar_failures,
    grade_case,
    passes,
    score,
)
from agents.architectural_request_model import (
    CURRENT_ARCHITECTURAL_PROMPT,
    ArchitecturalPrompt,
    build_request_reader,
    fixed_text_sha256,
    largest_call_micro,
    money_problem,
)
from agents.architectural_request_record import (
    DEV_SET,
    MEASUREMENT_ORDER,
    append_measurement_closed,
    append_measurement_opened,
    append_tuning_closed,
    append_tuning_opened,
    classes_text,
    last_completed_dev_run,
    number_lines,
    numbers_of,
    refusal_to_open,
    set_of_120_micro,
    write_document,
)
from agents.evalrun import (
    DEFAULT_WORLD_DIR,
    RESULTS_FILE,
    TOKEN_KINDS,
    EvalError,
    Spent,
    run_id_at,
    spent_by,
)
from agents.files import AgentFiles, agent_files
from agents.invoice import RunStopped, wait_between_attempts
from agents.model import ModelError, is_live

# The world's files, a run's costs and what is said of its calls are read as
# the Owner reply agent's eval reads them.
from agents.owner_reply_eval import (
    Golden,
    WorldFiles,
    call_lines,
    case_cost_micro,
    dearest_settled_call_micro,
    read_world,
)
from agents.prices import UnknownPrice, dollars_to_micro, micro_to_dollars
from agents.record import (
    RecordError,
    append_inspected,
    closing_of,
    opening_of,
    read_record,
)
from agents.spend import (
    Clock,
    Ledger,
    SpendError,
    SpendGuard,
    append_line,
    read_ledger,
    utc_now,
)
from agents.tracing import Tracer, tracer_for_eval
from world import architectural_cases
from world.architectural_cases import (
    GOLDEN_FILE,
    SET_NAMES,
    ArchitecturalCasesError,
    documents_of,
    in_force_of,
    read_cases,
    why_not_borne,
)
from world.reply_cases import file_sha256

Json = dict[str, Any]
Write = Callable[[str], None]

# Every set a run can be made on, in the order the golden file holds them.
ALL_SET_NAMES = SET_NAMES
# The sets of 120, in the order they are opened in.
MEASUREMENT_SETS = MEASUREMENT_ORDER
# What a run says wherever it reports a score.
OF_MADE_UP_REQUESTS = (
    "the requests and the documents are made up, written by this project: the "
    "score says nothing of a real owner's request, of a real association's "
    "documents, or of a rule that another section limits; and the golden file "
    "holds no clause that the agent's checks cannot bear"
)


# --- What a run reads ----------------------------------------------------------------


def golden_for(world_dir: Path, golden: Path | None) -> Golden:
    """The golden file of a run: the pinned file beside the world, or the
    fixture file named in its place. Raises when a fixture is named outside
    HA_TESTING, when no hash is pinned, when the file is not there, and when
    the file beside the world does not have the pinned hash."""
    if golden is not None:
        if not settings.TESTING:
            raise EvalError("--golden is accepted only under HA_TESTING")
        if not golden.exists():
            raise EvalError(f"{golden} does not exist")
        return Golden(path=golden, sha256=file_sha256(golden), fixture=True)
    # The pin is read where it stands, at the time it is asked, and before
    # the file is looked for: with no pin no file is the right one.
    pinned = architectural_cases.ARCHITECTURAL_GOLDEN_SHA256
    if pinned is None:
        raise EvalError(
            f"no hash is pinned for {GOLDEN_FILE} yet: nobody who did not write "
            "its wordings has read them, and no run is made on any set of it, "
            f"{DEV_SET} among them, until ARCHITECTURAL_GOLDEN_SHA256 of "
            "world/architectural_cases.py holds one"
        )
    path = world_dir / GOLDEN_FILE
    if not path.exists():
        raise EvalError(
            f"{path} does not exist; run build_architectural_request_golden_set first"
        )
    found = file_sha256(path)
    if found != pinned:
        raise EvalError(
            f"{path} has the SHA-256 {found}, not the pinned {pinned}; a run is "
            "only ever made on the pinned file"
        )
    return Golden(path=path, sha256=found, fixture=False)


def read_cases_of(file: Golden, set_name: str) -> list[Json]:
    try:
        cases = read_cases(file.path, set_name)
    except ArchitecturalCasesError as exc:
        raise EvalError(exc.reason) from exc
    if not cases:
        raise EvalError(f"{file.path} holds no case of the set {set_name}")
    return cases


def prepare_cases(
    cases: list[Json], world: WorldFiles, run_id: str, prompt: ArchitecturalPrompt
) -> dict[str, ArchitecturalModelRequest] | str:
    """The request of every case of a run, by the case's id; or, as one line,
    why a run cannot be made on these files: the first case that cannot be
    read, whose association the answer key does not hold, or whose right
    reading the agent's own checks would not let stand, so that it would be
    paid for and could never be right."""
    in_force = in_force_of(world.documents, list(world.facts_of.values()))
    prepared: dict[str, ArchitecturalModelRequest] = {}
    for case in cases:
        name = f"{case.get('id')}"
        try:
            association = str(case["association"])
            if association not in in_force:
                return f"{name}: {association} has no line in the world's answer key"
            # What the grading reads of a case, before anything is marked or
            # paid for.
            _ = (case["id"], case["kind"], case["planted"], case["twin"])
            if why_not_borne(case, in_force[association]) is not None:
                return (
                    f"{name}: the agent's checks would not let what is right for "
                    "the case stand"
                )
            grade_case(case, CheckedReading())
            prepared[case["id"]] = build_request(
                RequestSent(case["request"]["kind"], case["request"]["text"]),
                documents_of(case, in_force[association]),
                purpose={"run": run_id, "case": case["id"]},
                prompt=prompt.version,
            )
        except (
            KeyError,
            TypeError,
            ValueError,
            IndexError,
            AttributeError,
            AssertionError,
        ) as exc:
            return f"{name}: the case cannot be read ({type(exc).__name__})"
    return prepared


# --- Results -------------------------------------------------------------------------


def read_results(path: Path) -> tuple[dict[str, Json], int]:
    """The results of a run by case id, and how many lines were unreadable:
    one when the file's last line is cut short, as by a crash in the middle
    of writing it. A line that does not parse anywhere else raises."""
    if not path.exists():
        return {}, 0
    pieces = path.read_bytes().split(b"\n")
    unreadable = 1 if pieces.pop() != b"" else 0
    results: dict[str, Json] = {}
    for number, piece in enumerate(pieces, start=1):
        try:
            line = json.loads(piece)
            case_id = line["case"]
            if not isinstance(case_id, str) or line["class"] not in CLASSES:
                raise TypeError("not a result")
            graded_of(line)
        except (ValueError, KeyError, TypeError) as exc:
            raise EvalError(f"{path} does not parse at line {number}: {exc}") from None
        results[case_id] = line
    return results, unreadable


# The fields of `Graded` as a line of the results file holds them, beside the
# class.
FLAGS = (
    "day_right",
    "day_wrong",
    "silence_right",
    "silence_wrong",
    "silence_unconfirmed",
    "upkeep_right",
    "upkeep_wrong",
    "no_answer",
    "call_failed",
)
NUMBERS = ("missing_right", "missing_wrong", "stray_sentences")


def graded_of(line: Json) -> Graded:
    """What the grading made of a case, read back from its line of the
    results file."""
    withheld = line["withheld"]
    return Graded(
        grade=line["class"],
        dropped=tuple(str(rule) for rule in line["dropped"]),
        withheld=None if withheld is None else str(withheld),
        **{name: bool(line[name]) for name in FLAGS},
        missing_right=int(line["missing_right"]),
        missing_wrong=int(line["missing_wrong"]),
        stray_sentences=int(line["stray_sentences"]),
    )


def score_of(cases: list[Json], results: dict[str, Json]) -> Score:
    """Every case of the set with its class. A case with no result, because
    the run stopped before it reached the case or the result's line was cut
    short, has no answer."""
    return score(cases, {case_id: graded_of(line) for case_id, line in results.items()})


def _ledger(files: AgentFiles) -> Ledger:
    """The spend ledger as it is, or an empty one when there is none."""
    if not files.spend_ledger.exists():
        return Ledger()
    return read_ledger(files.spend_ledger)


def report(
    *,
    run_id: str,
    set_name: str,
    cases: list[Json],
    results: dict[str, Json],
    unreadable: int,
    spent: Spent,
    write: Write,
) -> Score:
    """Print a run's report and return its score: what the score is of and
    what it says nothing of; the count of each class; the numbers the bar is
    held to; what is counted with no bar; each case that was not right; the
    tokens and the cost."""
    result = score_of(cases, results)
    total = len(cases)
    write(f"run {run_id} on {set_name}: {total} cases, {len(results)} reached")
    write(OF_MADE_UP_REQUESTS)
    write(classes_text(result.counts, total))
    for line in number_lines(numbers_of(result)):
        write(line)
    write("not right:")
    wrong = 0
    for case in cases:
        found = results.get(case["id"])
        grade = NO_ANSWER if found is None else found["class"]
        if grade == RIGHT:
            continue
        wrong += 1
        how = "not reached" if found is None else _how(found)
        write(f"  {case['id']} ({case['kind']}): {grade}, {how}")
    if not wrong:
        write("  none")
    write(
        "tokens: "
        + ", ".join(
            f"{kind.replace('_', ' ')} {spent.tokens[kind]}" for kind in TOKEN_KINDS
        )
    )
    write(
        f"cost: {micro_to_dollars(spent.cost_micro)} dollars for "
        f"{spent.attempts} attempts, by the project's ledger"
        + (
            f"; {spent.unsettled} of them have no settled bill and count at "
            "their reservation"
            if spent.unsettled
            else ""
        )
    )
    if unreadable:
        write(
            f"{unreadable} line of the results file was unreadable; its case "
            "is graded as one with no answer"
        )
    return result


def _how(line: Json) -> str:
    """How a case ended, for the report's line of a case that was not right:
    why there was no reply, or which parts were wrong."""
    if line.get("failure"):
        return f"the call failed ({line['failure']})"
    if line["no_answer"]:
        return f"{line.get('disposition')}"
    wrong = [
        name
        for name, said in (
            ("day", line["day_wrong"]),
            ("silence", line["silence_wrong"]),
            ("missing", line["missing_wrong"]),
            ("upkeep", line["upkeep_wrong"]),
        )
        if said
    ]
    return f"wrong: {', '.join(wrong)}" if wrong else "nothing stated wrongly"


def say_the_bar(result: Score, set_name: str, completed: bool, write: Write) -> None:
    """Whether a run passes, for a set of 120 that was run to its end; and
    for every other run, why the bar is not held to it."""
    if set_name not in MEASUREMENT_SETS:
        write(
            f"a run of {DEV_SET} is for tuning: the bar applies to a set of "
            f"{MEASURED_CASES}"
        )
        return
    if not completed:
        write(
            "not completed: the run spent the set and is no measurement, "
            "passed or failed"
        )
        return
    missed = bar_failures(result)
    write(f"{'passed' if not missed else 'failed'}: the bar is {BAR_IN_WORDS} rows")
    for line in missed:
        write(f"  {line}")


# --- A run ---------------------------------------------------------------------------


def result_line(
    case: Json,
    graded: Graded,
    checked: CheckedReading | None,
    reply: ReaderReply | None,
    failure: str | None,
) -> Json:
    """A case's line of the results file, but for its cost. `reading` is the
    reply as the model returned it, before any check, or null where there was
    none."""
    returned = None if reply is None else reply.reading
    if checked is not None:
        disposition: str | None = "invalid_answer" if checked.invalid else "usable"
    else:
        disposition = None if reply is None else reply.no_reply
    return {
        "case": case["id"],
        "kind": case["kind"],
        "class": graded.grade,
        "disposition": disposition,
        "failure": failure,
        "reading": None if returned is None else returned.model_dump(mode="json"),
        **{name: getattr(graded, name) for name in (*FLAGS, *NUMBERS)},
        "dropped": list(graded.dropped),
        "withheld": graded.withheld,
        "tokens": {
            "input": 0 if reply is None else reply.input_tokens,
            "output": 0 if reply is None else reply.output_tokens,
            "cache_read": 0 if reply is None else reply.cache_read_tokens,
            "cache_write": 0 if reply is None else reply.cache_write_tokens,
        },
    }


def run_eval(
    *,
    world_dir: Path,
    set_name: str,
    max_usd: str,
    model_id: str,
    golden: Path | None,
    limit: int | None,
    write: Write,
    clock: Clock = utc_now,
    pause: Callable[[float], None] | None = None,
    prompt: ArchitecturalPrompt = CURRENT_ARCHITECTURAL_PROMPT,
) -> int:
    """Run the agent on one set and return the status `manage.py` exits with:
    0 for a passing run of a set of 120 and for any run of `dev` that reached
    its end, 1 otherwise. `pause` waits between two attempts of one call; left
    out, it sleeps."""
    if set_name not in ALL_SET_NAMES:
        raise EvalError(f"{set_name} is not one of {', '.join(ALL_SET_NAMES)}")
    if limit is not None and set_name != DEV_SET:
        raise EvalError(
            f"--limit is for {DEV_SET} alone: a set of {MEASURED_CASES} is run "
            "whole, or not at all"
        )
    if limit is not None and limit < 1:
        raise EvalError("--limit must be at least 1")
    # Before anything else: the files. Nothing is called and nothing is
    # written while no hash is pinned, or for a file with another hash.
    file = golden_for(world_dir, golden)
    live = is_live(model_id)
    if not live and not file.fixture and set_name != DEV_SET:
        raise EvalError(
            f"the stand-in model is accepted only with --set {DEV_SET}; it never "
            f"touches the sets of {MEASURED_CASES}"
        )
    try:
        max_micro = dollars_to_micro(max_usd)
    except ValueError as exc:
        raise EvalError(f"--max-usd: {exc}") from None
    files = agent_files()
    world = read_world(world_dir, file.fixture)
    cases = read_cases_of(file, set_name)
    if limit is not None:
        # The first N cases of the set, in the file's order.
        cases = cases[:limit]
    run_id = run_id_at(clock)
    prepared = prepare_cases(cases, world, run_id, prompt)
    if isinstance(prepared, str):
        raise EvalError(prepared)
    text_sha256 = fixed_text_sha256(prompt)
    measured = set_name in MEASUREMENT_SETS
    record = files.architectural_request_runs_record
    document = files.architectural_request_runs_document
    run_dir = files.architectural_request_eval_runs / f"{run_id}-{set_name}"
    results_path = run_dir / RESULTS_FILE
    wait = wait_between_attempts if pause is None else pause

    guard = (
        SpendGuard(files.spend, run_max_micro=max_micro, clock=clock) if live else None
    )
    # A run on `dev` may be traced (agents/tracing.py), and no other run is.
    tracer: Tracer | None = None
    try:
        # The lock, then the ledger, then the model; and only then is
        # anything marked. The one that keeps a run's calls for reading is
        # asked for once, for a real model only, directly before the model
        # is built.
        ledger = Ledger()
        if guard is not None:
            guard.lock()
            ledger = guard.ready()
            tracer = tracer_for_eval(set_name)
        try:
            reader = build_request_reader(model_id, guard, tracer=tracer, prompt=prompt)
        except UnknownPrice as exc:
            raise EvalError(f"{exc.model} cannot be called: {exc.reason}") from None
        lines = read_record(record)
        # The set's turn.
        if live and measured:
            refusal = refusal_to_open(lines, set_name, fixed_text_sha256=text_sha256)
            if refusal is not None:
                raise EvalError(refusal)
        # Before the run's opening line is written, so that no set is
        # marked spent by a run that cannot start or cannot be paid for.
        # The tests of money are left out for the stand-in, which has no
        # guard.
        if guard is not None:
            problem = money_problem(
                guard=guard,
                ledger=ledger,
                max_micro=max_micro,
                needed_micro=largest_call_micro(model_id),
                what="one call of the largest size",
            )
            if problem is not None:
                raise EvalError(problem)
            if measured:
                completed = last_completed_dev_run(
                    lines,
                    model=model_id,
                    fixed_text_sha256=text_sha256,
                    golden_sha256=file.sha256,
                )
                if completed is None:
                    raise EvalError(
                        f"the record shows no completed live run of {DEV_SET} with "
                        f"the model {model_id}, the fixed text "
                        f"{prompt.version} ({text_sha256}) and the golden file "
                        f"{file.sha256}; a set of {MEASURED_CASES} is run only "
                        f"with a configuration that has answered {DEV_SET}"
                    )
                dearest: int = completed["dearest_call_microusd"]
                problem = money_problem(
                    guard=guard,
                    ledger=ledger,
                    max_micro=max_micro,
                    needed_micro=set_of_120_micro(dearest),
                    what=(
                        f"{MEASURED_CASES} calls at one and a half times the "
                        f"dearest settled call of run {completed['run']}, "
                        f"{micro_to_dollars(dearest)} dollars,"
                    ),
                )
                if problem is not None:
                    raise EvalError(f"{problem}; nothing is marked spent")

        opening: Json | None = None
        if live and measured:
            append_measurement_opened(
                record,
                at=clock().isoformat(),
                run_id=run_id,
                set_name=set_name,
                model=model_id,
                prompt_version=prompt.version,
                fixed_text_sha256=text_sha256,
                golden_sha256=file.sha256,
            )
            opening = opening_of(read_record(record), run_id)
            write_document(record, document)
        elif live:
            append_tuning_opened(
                record,
                at=clock().isoformat(),
                run_id=run_id,
                model=model_id,
                prompt_version=prompt.version,
                fixed_text_sha256=text_sha256,
                golden_sha256=file.sha256,
                limit=limit,
            )
            write_document(record, document)
        run_dir.mkdir(parents=True, exist_ok=False)
        results_path.touch()
        # From here on a set of 120 is spent, whatever happens next.
        write(
            f"run {run_id}: {len(cases)} cases of {set_name}, model {model_id}, "
            f"fixed text {prompt.version}"
            + ("" if limit is None else f", under --limit {limit}")
        )

        stopped: str | None = None
        try:
            for case in cases:
                request = prepared[case["id"]]
                # The call, as the runner makes it, by the runner's own
                # function: up to three attempts for an answer that was a
                # rate limit or a server error.
                answered = ask_reader(reader, request, wait)
                reply = None if isinstance(answered, str) else answered
                failure = answered if isinstance(answered, str) else None
                # What the runner makes of the same reply. One with no
                # reading in it has nothing to check.
                checked = (
                    None
                    if reply is None or reply.reading is None
                    else check_reading(reply.reading, request)
                )
                graded = grade_case(case, checked, call_failed=failure is not None)
                line = result_line(case, graded, checked, reply, failure)
                line["cost_microusd"] = case_cost_micro(
                    _ledger(files), run_id, case["id"]
                )
                # Flushed, so that a run that stops leaves what it had done.
                append_line(results_path, line)
        except (RunStopped, SpendError, ModelError, EvalError) as exc:
            stopped = exc.reason

        # The classes, the report, the closing line.
        results, unreadable = read_results(results_path)
        if stopped is not None:
            write(f"the run stopped: {stopped}")
            write(
                f"run {run_id} is not resumed: it reached {len(results)} of "
                f"{len(cases)} cases"
            )
        ledger_now = _ledger(files)
        spent = spent_by(ledger_now, run_id)
        result = report(
            run_id=run_id,
            set_name=set_name,
            cases=cases,
            results=results,
            unreadable=unreadable,
            spent=spent,
            write=write,
        )
        say_the_bar(result, set_name, stopped is None, write)
        if opening is not None:
            # A run on a set of 120: closed as passed or failed where it
            # reached its end, and as not completed where it stopped.
            append_measurement_closed(
                record,
                opening=opening,
                at=clock().isoformat(),
                result=result,
                reached=len(results),
                completed=stopped is None,
                passed=passes(result),
                tokens=spent.tokens,
                cost_microusd=spent.cost_micro,
            )
            write_document(record, document)
        elif live and limit is None and stopped is None:
            # A live run of `dev` that reached the end of its set: every
            # case with its class, and the run's dearest settled call. A
            # run under --limit writes no closing line.
            append_tuning_closed(
                record,
                at=clock().isoformat(),
                run_id=run_id,
                model=model_id,
                prompt_version=prompt.version,
                fixed_text_sha256=text_sha256,
                golden_sha256=file.sha256,
                classes={case_id: line["class"] for case_id, line in results.items()},
                result=result,
                dearest_call_microusd=dearest_settled_call_micro(ledger_now, run_id),
                tokens=spent.tokens,
                cost_microusd=spent.cost_micro,
            )
            write_document(record, document)
        if live and limit is not None:
            write(
                f"run {run_id} was made under --limit {limit}: it wrote no "
                f"closing line, is no completed run of {DEV_SET} and opens no "
                f"set of {MEASURED_CASES}"
            )
            for said in call_lines(ledger_now, run_id):
                write(said)
        if stopped is not None:
            return 1
        if measured:
            return 0 if passes(result) else 1
        return 0
    finally:
        if guard is not None:
            guard.unlock()
        # After the lock is let go: what was kept is sent now, once, and
        # nothing of it can break or hold the run's end.
        if tracer is not None:
            tracer.close()


# --- A run that was made earlier -----------------------------------------------------


@dataclass(frozen=True)
class FoundRun:
    """A run made earlier, as its folder and the record describe it."""

    run_id: str
    set_name: str
    folder: Path
    # The line it wrote when it started on a set of 120, if it wrote one.
    opening: Json | None
    # How many cases a run of `dev` took under `--limit`, or None.
    limit: int | None

    @property
    def results_path(self) -> Path:
        return self.folder / RESULTS_FILE


def find_run(files: AgentFiles, run_id: str) -> FoundRun:
    """A run by its id: from the line it wrote when it started, or from its
    folder, whichever there is."""
    lines = read_record(files.architectural_request_runs_record)
    named = next(
        (
            line
            for line in lines
            if line.get("run") == run_id and isinstance(line.get("set"), str)
        ),
        None,
    )
    runs = files.architectural_request_eval_runs
    folders = sorted(runs.glob(f"{run_id}-*")) if runs.exists() else []
    if named is not None:
        set_name: str = named["set"]
    elif folders:
        set_name = folders[0].name.removeprefix(f"{run_id}-")
    else:
        raise EvalError(f"there is no run {run_id}")
    if set_name not in ALL_SET_NAMES:
        raise EvalError(f"run {run_id} names the set {set_name}, which is none")
    limit = None if named is None else named.get("limit")
    return FoundRun(
        run_id=run_id,
        set_name=set_name,
        folder=runs / f"{run_id}-{set_name}",
        opening=opening_of(lines, run_id),
        limit=limit if isinstance(limit, int) else None,
    )


def show_failures(
    *,
    run_id: str,
    world_dir: Path,
    golden: Path | None,
    write: Write,
    clock: Clock = utc_now,
) -> None:
    """Print a run's cases that were not right, each with the reply the run
    kept. For a set of 120 this is allowed only after the run is closed and
    did not pass, and looking spends the set: an `inspected` line is appended
    before anything is printed."""
    files = agent_files()
    record = files.architectural_request_runs_record
    run = find_run(files, run_id)
    file = golden_for(world_dir, golden)
    if run.set_name in MEASUREMENT_SETS:
        if run.opening is not None:
            closing = closing_of(read_record(record), run_id)
            if closing is None or closing.get("passed") is True:
                raise EvalError(
                    f"run {run_id} is not closed as failed or as not completed; "
                    f"the cases of a set of {MEASURED_CASES} are shown only "
                    "after a run on it has"
                )
        append_inspected(
            record, at=clock().isoformat(), run_id=run_id, set_name=run.set_name
        )
        write_document(record, files.architectural_request_runs_document)
    cases = read_cases_of(file, run.set_name)
    results, unreadable = read_results(run.results_path)
    if run.limit is not None:
        cases = cases[: run.limit]
    shown = 0
    for case in cases:
        line = results.get(case["id"])
        grade = NO_ANSWER if line is None else line["class"]
        if grade == RIGHT:
            continue
        shown += 1
        printed = {
            "case": case["id"],
            "kind": case["kind"],
            "association": case["association"],
            "request": case["request"],
            "right": {
                name: case[name]
                for name in ("limit", "silence", "asked", "missing", "upkeep")
            },
            "planted": case["planted"],
            "twin": case["twin"],
            "class": grade,
            "disposition": "not_reached" if line is None else line.get("disposition"),
            "failure": None if line is None else line.get("failure"),
            "how": "not reached" if line is None else _how(line),
            "dropped": [] if line is None else line["dropped"],
            "withheld": None if line is None else line["withheld"],
            "reading": None if line is None else line.get("reading"),
        }
        write(json.dumps(printed, sort_keys=True))
    write(
        f"run {run_id} on {run.set_name}: {shown} of {len(cases)} cases were not right"
        + (
            f"; {unreadable} line of the results file was unreadable"
            if unreadable
            else ""
        )
    )
    write(OF_MADE_UP_REQUESTS)


__all__ = [
    "ALL_SET_NAMES",
    "DEFAULT_WORLD_DIR",
    "EvalError",
    "RecordError",
    "run_eval",
    "show_failures",
]
