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

**The second golden file**
(docs/specs/m4-8-4-instructions-after-the-trial.md, sections 3 to 5) holds the
sets `dev-2`, `test-2` and `compare-2`. A run on one of them names the version of
the fixed text it is made with, is graded by the second grader and held to its 14
marks, and is opened in an order of its own, by `refusal_to_open_2` of the
record. Each of its runs records a digest of the code that builds a request,
makes a reading and grades it (`CHECK_FILES`), and none is made while the check for sentences on
needing approval is not in the code. `dev-2` is to it what `dev` is to the first
file, but is never traced, and a later text than version 2 waits there for
version 2. A run of it says plainly where the spec has the builder stop. `test-2`
is run once, whole, over the numbers of cases its marks are counted over. Then
version 2 is run once on `compare-2`, and what the run ends with is no pass but a
comparison with the run of `test-2`, case by case, from the record.
"""

import hashlib
import importlib
import json
from collections.abc import Callable
from dataclasses import dataclass, fields
from pathlib import Path
from types import ModuleType
from typing import Any

from django.conf import settings

from agents import silence_words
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
from agents.architectural_request_grading_2 import (
    DEV_2_CASES,
    MARKS_IN_WORDS,
    Graded2,
    Score2,
    compare,
    compared_with,
    count_faults_2,
    grade_case_2,
    marks_missed,
    passes_2,
    score_2,
)
from agents.architectural_request_model import (
    ARCHITECTURAL_PROMPTS,
    CURRENT_ARCHITECTURAL_PROMPT,
    MAX_TOKENS,
    ArchitecturalPrompt,
    build_request_reader,
    fixed_text_sha256,
    largest_call_micro,
    money_problem,
)
from agents.architectural_request_record import (
    COMPARE_SET,
    DEV_SET,
    DEV_SET_2,
    DEV_SETS,
    MEASURED_SETS_2,
    MEASUREMENT_ORDER,
    SET_NAMES_2,
    TEST_SET_2,
    append_measurement_closed,
    append_measurement_opened,
    append_tuning_closed,
    append_tuning_ended,
    append_tuning_opened,
    classes_text,
    comparison_lines,
    comparison_of,
    dev_set_of,
    is_second,
    last_completed_dev_run,
    number_lines_of,
    numbers_of,
    refusal_to_open,
    refusal_to_open_2,
    set_micro,
    why_nothing_is_settled,
    why_to_stop_after_dev_2,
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
from agents.owner_reply import DocumentGiven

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
    measurement_of,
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

# Every set a run can be made on: the first golden file's, in the order it holds
# them, and then the second's.
ALL_SET_NAMES = (*SET_NAMES, *SET_NAMES_2)
# The measured sets, of each file in the order they are opened in.
MEASUREMENT_SETS = (*MEASUREMENT_ORDER, *MEASURED_SETS_2)
# The version a later one is compared with, and the versions a set of the second
# file can be run with: that one and every later one.
BASELINE_PROMPT = ARCHITECTURAL_PROMPTS["v2"]
SECOND_FILE_VERSIONS = tuple(name for name in ARCHITECTURAL_PROMPTS if name != "v1")
# The files that put a case's documents together, make a reading of a reply and
# grade it, for the second golden file. The words a model is sent are held by the
# fixed text's own hash and by the golden file's, which holds the wordings too.
# `papers.py` is not among them: a run takes its documents from the golden file's
# writer and not from there.
CHECK_FILES = (
    "agents/architectural_request.py",
    "agents/silence.py",
    "agents/silence_words.py",
    "agents/silence_held.py",
    "agents/list_edges.py",
    "agents/quoting.py",
    "agents/architectural_request_grading.py",
    "agents/architectural_request_grading_2.py",
    "world/architectural_cases.py",
    "world/architectural_cases_2.py",
)
# The check the second file's measurement rests on, a function of
# `silence_words.py`: a sentence that only says that approval is needed states no
# meaning of silence.
NEEDED_CHECK = "speaks_of_need"
# What a run says wherever it reports a score.
OF_MADE_UP_REQUESTS = (
    "the requests and the documents are made up, written by this project: the "
    "score says nothing of a real owner's request, of a real association's "
    "documents, or of a rule that another section limits; and the golden file "
    "holds no clause that the agent's checks cannot bear"
)
OF_MADE_UP_REQUESTS_2 = (
    "the requests and the documents are made up, in the manner of recorded "
    "documents as this project knows it: the score says nothing of how often the "
    "agent is right on a real declaration"
)


# --- What a run reads ----------------------------------------------------------------


def checks_sha256(server: Path = Path(__file__).parent.parent) -> str:
    """The digest of the checks as the code has them: the SHA-256 of the name and
    of the SHA-256 of each file of `CHECK_FILES`, and of the most tokens a reply
    may hold. Any change of a file moves it, a comment's too."""
    listed = "".join(f"{name} {file_sha256(server / name)}\n" for name in CHECK_FILES)
    listed += f"reply tokens {MAX_TOKENS}\n"
    return hashlib.sha256(listed.encode("ascii")).hexdigest()


@dataclass(frozen=True)
class CaseFile:
    """One of the two golden files: its name, the module and the name its hash is
    pinned under, the command that writes it, and the two functions of its
    writer that a run asks."""

    name: str
    module: ModuleType
    pin: str
    made_by: str
    documents_of: Callable[[Json, list[Json]], tuple[DocumentGiven, ...]]
    why_not_borne: Callable[[Json, list[Json]], str | None]

    @property
    def pinned(self) -> str | None:
        """The hash, read where it stands, at the time it is asked."""
        pinned: str | None = getattr(self.module, self.pin)
        return pinned


FIRST_CASE_FILE = CaseFile(
    GOLDEN_FILE,
    architectural_cases,
    "ARCHITECTURAL_GOLDEN_SHA256",
    "build_architectural_request_golden_set",
    documents_of,
    why_not_borne,
)
SECOND_CASES_MODULE = "world.architectural_cases_2"


def case_file_of(set_name: str) -> CaseFile:
    """The golden file a set is of. The module that writes the second is asked for
    only where a set of it is run, so that a run on the first file rests on
    nothing of the second."""
    if not is_second(set_name):
        return FIRST_CASE_FILE
    try:
        module = importlib.import_module(SECOND_CASES_MODULE)
    except ModuleNotFoundError as exc:
        if exc.name != SECOND_CASES_MODULE:
            raise
        raise EvalError(
            f"{set_name} is a set of the second golden file, and the code that "
            f"writes it, {SECOND_CASES_MODULE}, is not there"
        ) from None
    return CaseFile(
        module.GOLDEN_2_FILE,
        module,
        "ARCHITECTURAL_GOLDEN_2_SHA256",
        "build_architectural_request_golden_set --second",
        module.documents_of_2,
        module.why_not_borne_2,
    )


def prompt_for(set_name: str, version: str | None) -> ArchitecturalPrompt:
    """The fixed text of a run, from what `--prompt` names. A set of the second
    file is run with the version that is named, so that none is run with one by
    default; a set of the first is run with the version in use, and takes no
    other."""
    if not is_second(set_name):
        if version is not None:
            raise EvalError(
                "--prompt is for the sets of the second golden file alone, "
                f"{', '.join(SET_NAMES_2)}: {set_name} is run with the version in "
                "use"
            )
        return CURRENT_ARCHITECTURAL_PROMPT
    if version not in SECOND_FILE_VERSIONS:
        raise EvalError(
            f"a run on {set_name} names its version of the instructions: --prompt "
            f"{' or '.join(SECOND_FILE_VERSIONS)}"
        )
    return ARCHITECTURAL_PROMPTS[version]


def golden_for(
    world_dir: Path, golden: Path | None, cases: CaseFile = FIRST_CASE_FILE
) -> Golden:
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
    pinned = cases.pinned
    if pinned is None:
        first = cases is FIRST_CASE_FILE
        raise EvalError(
            f"no hash is pinned for {cases.name} yet: nobody who did not write "
            "its wordings has read them, and no run is made on any set of it, "
            f"{DEV_SET if first else DEV_SET_2} among them, until {cases.pin} of "
            f"{cases.module.__name__.replace('.', '/')}.py holds one"
        )
    path = world_dir / cases.name
    if not path.exists():
        raise EvalError(f"{path} does not exist; run {cases.made_by} first")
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


def set_faults(set_name: str, cases: list[Json]) -> list[str]:
    """What keeps a set of the second file from being run: an id that two cases
    have, or another number of cases than its marks, the stop rule or the
    comparison are counted over; none for a set of the first file, whose writer
    and tests hold its counts."""
    if not is_second(set_name):
        return []
    faults = []
    if repeated := len(cases) - len({str(case["id"]) for case in cases}):
        faults.append(f"cases with the id of another: {repeated}")
    if set_name == TEST_SET_2:
        return faults + count_faults_2(cases)
    wanted = {DEV_SET_2: DEV_2_CASES, **MEASURED_SETS_2}[set_name]
    if len(cases) != wanted:
        faults.append(f"cases: {len(cases)} and not {wanted}")
    if set_name == COMPARE_SET and len({compared_with(case) for case in cases}) != len(
        cases
    ):
        faults.append("two cases are the same case of the measured set again")
    return faults


def prepare_cases(
    cases: list[Json],
    world: WorldFiles,
    run_id: str,
    prompt: ArchitecturalPrompt,
    file: CaseFile = FIRST_CASE_FILE,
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
            if file.why_not_borne(case, in_force[association]) is not None:
                return (
                    f"{name}: the agent's checks would not let what is right for "
                    "the case stand"
                )
            if file is FIRST_CASE_FILE:
                grade_case(case, CheckedReading())
            else:
                grade_case_2(case, CheckedReading())
            prepared[case["id"]] = build_request(
                RequestSent(case["request"]["kind"], case["request"]["text"]),
                file.documents_of(case, in_force[association]),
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


def read_results(path: Path, second: bool = False) -> tuple[dict[str, Json], int]:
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
            if second:
                graded_of_2(line)
            else:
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


# What a line of the second file's results holds beside those.
FLAGS_2 = ("list_right", "list_wrong", "other_kind_used")
NUMBERS_2 = (
    "held_right",
    "held_missed",
    "dropped_right",
    "dropped_missed",
    "held_shown",
)


def graded_of_2(line: Json) -> Graded2:
    """The same of a line of a run on a set of the second file."""
    first = graded_of(line)
    both: Json = {one.name: getattr(first, one.name) for one in fields(first)}
    both |= {name: bool(line[name]) for name in FLAGS_2}
    both |= {name: int(line[name]) for name in NUMBERS_2}
    return Graded2(**both, wrong_on=tuple(str(name) for name in line["wrong_on"]))


def score_of(
    cases: list[Json], results: dict[str, Json], second: bool = False
) -> Score | Score2:
    """Every case of the set with its class. A case with no result, because
    the run stopped before it reached the case or the result's line was cut
    short, has no answer."""
    if second:
        return score_2(
            cases, {case_id: graded_of_2(line) for case_id, line in results.items()}
        )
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
) -> Score | Score2:
    """Print a run's report and return its score: what the score is of and
    what it says nothing of; the count of each class; the numbers the bar is
    held to; what is counted with no bar; each case that was not right; the
    tokens and the cost."""
    result = score_of(cases, results, is_second(set_name))
    total = len(cases)
    write(f"run {run_id} on {set_name}: {total} cases, {len(results)} reached")
    write(OF_MADE_UP_REQUESTS_2 if is_second(set_name) else OF_MADE_UP_REQUESTS)
    write(classes_text(result.counts, total))
    for line in number_lines_of(set_name, numbers_of(result)):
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
            # Of a set of the second file alone.
            ("what is handed in", line.get("list_wrong")),
            ("a rule for another kind", line.get("other_kind_used")),
        )
        if said
    ]
    return f"wrong: {', '.join(wrong)}" if wrong else "nothing stated wrongly"


def say_the_bar(
    result: Score | Score2, set_name: str, completed: bool, write: Write
) -> None:
    """Whether a run passes, for a set of 120 that was run to its end; and
    for every other run, why the bar is not held to it."""
    if set_name not in MEASUREMENT_SETS:
        write(
            f"a run of {dev_set_of(set_name)} is for tuning: the "
            + (
                f"marks apply to {TEST_SET_2}"
                if is_second(set_name)
                else f"bar applies to a set of {MEASURED_CASES}"
            )
        )
        return
    if not completed:
        write(
            "not completed: the run spent the set and is no measurement, "
            "passed or failed"
        )
        return
    if set_name == COMPARE_SET:
        write(f"{COMPARE_SET} is held to no mark: it is there to be compared")
        return
    if isinstance(result, Score2):
        missed = marks_missed(result)
        rows = f"the marks are {MARKS_IN_WORDS} rows"
    else:
        missed = bar_failures(result)
        rows = f"the bar is {BAR_IN_WORDS} rows"
    write(f"{'passed' if not missed else 'failed'}: {rows}")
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
    of_second: Json = {}
    if isinstance(graded, Graded2):
        of_second = {name: getattr(graded, name) for name in (*FLAGS_2, *NUMBERS_2)}
        of_second["wrong_on"] = list(graded.wrong_on)
    return {
        "case": case["id"],
        "kind": case["kind"],
        "class": graded.grade,
        "disposition": disposition,
        "failure": failure,
        "reading": None if returned is None else returned.model_dump(mode="json"),
        **{name: getattr(graded, name) for name in (*FLAGS, *NUMBERS)},
        **of_second,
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
    0 for a passing run of a set of 120 and for any run of `dev`, `dev-2` or
    `compare-2` that reached its end, 1 otherwise. `pause` waits between two
    attempts of one call; left out, it sleeps."""
    if set_name not in ALL_SET_NAMES:
        # The sets of the second file are the names that end so.
        near = SET_NAMES_2 if set_name.endswith("-2") else SET_NAMES
        raise EvalError(f"{set_name} is not one of {', '.join(near)}")
    second = is_second(set_name)
    if second and not callable(getattr(silence_words, NEEDED_CHECK, None)):
        raise EvalError(
            f"no run is made on {set_name}: the check {NEEDED_CHECK} is not in "
            "agents/silence_words.py, and the second golden file is measured with it"
        )
    # The set the fixed text is tuned on, of the file this set is of.
    dev_set = dev_set_of(set_name)
    # How many cases a measured set holds, for what is said of it.
    size = MEASURED_SETS_2.get(set_name, MEASURED_CASES)
    if limit is not None and set_name not in DEV_SETS:
        raise EvalError(
            f"--limit is for {dev_set} alone: a set of {size} is run "
            "whole, or not at all"
        )
    if limit is not None and limit < 1:
        raise EvalError("--limit must be at least 1")
    # Before anything else: the files. Nothing is called and nothing is
    # written while no hash is pinned, or for a file with another hash.
    case_file = case_file_of(set_name)
    file = golden_for(world_dir, golden, case_file)
    live = is_live(model_id)
    if not live and not file.fixture and set_name not in DEV_SETS:
        raise EvalError(
            f"the stand-in model is accepted only with --set {dev_set}; it never "
            f"touches the sets of {size}"
        )
    try:
        max_micro = dollars_to_micro(max_usd)
    except ValueError as exc:
        raise EvalError(f"--max-usd: {exc}") from None
    files = agent_files()
    world = read_world(world_dir, file.fixture)
    whole = read_cases_of(file, set_name)
    # Under `--limit` the first N cases of the set, in the file's order.
    cases = whole if limit is None else whole[:limit]
    run_id = run_id_at(clock)
    prepared = prepare_cases(cases, world, run_id, prompt, case_file)
    if isinstance(prepared, str):
        raise EvalError(prepared)
    if faults := set_faults(set_name, whole):
        raise EvalError(f"{set_name} is not the set it has to be: {'; '.join(faults)}")
    text_sha256 = fixed_text_sha256(prompt)
    baseline_sha256 = fixed_text_sha256(BASELINE_PROMPT)
    checks = checks_sha256() if second else None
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
        if live and (measured or second):
            refusal = (
                refusal_to_open_2(
                    lines,
                    set_name,
                    model=model_id,
                    fixed_text_sha256=text_sha256,
                    golden_sha256=file.sha256,
                    baseline_sha256=baseline_sha256,
                    checks_sha256=checks,
                )
                if checks is not None
                else refusal_to_open(lines, set_name, fixed_text_sha256=text_sha256)
            )
            if refusal is None and set_name == COMPARE_SET:
                known = classes_of_test_2(lines)
                if any(compared_with(case) not in known for case in cases):
                    refusal = (
                        f"a case of {set_name} is no case of the run on {TEST_SET_2}"
                    )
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
                    dev_set=dev_set,
                    checks_sha256=checks,
                )
                if completed is None:
                    raise EvalError(
                        f"the record shows no completed live run of {dev_set} with "
                        f"the model {model_id}, the fixed text "
                        f"{prompt.version} ({text_sha256}) and the golden file "
                        f"{file.sha256}"
                        + (", and with the checks as they are now" if second else "")
                        + f"; a set of {size} is run only "
                        f"with a configuration that has answered {dev_set}"
                    )
                dearest: int = completed["dearest_call_microusd"]
                problem = money_problem(
                    guard=guard,
                    ledger=ledger,
                    max_micro=max_micro,
                    needed_micro=set_micro(size, dearest),
                    what=(
                        f"{size} calls at one and a half times the "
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
                checks_sha256=checks,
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
                set_name=set_name,
                checks_sha256=checks,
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
                graded = (grade_case_2 if second else grade_case)(
                    case, checked, call_failed=failure is not None
                )
                line = result_line(case, graded, checked, reply, failure)
                line["cost_microusd"] = case_cost_micro(
                    _ledger(files), run_id, case["id"]
                )
                # Flushed, so that a run that stops leaves what it had done.
                append_line(results_path, line)
        except (RunStopped, SpendError, ModelError, EvalError) as exc:
            stopped = exc.reason

        # The classes, the report, the closing line.
        results, unreadable = read_results(results_path, second)
        classes = {case_id: line["class"] for case_id, line in results.items()}
        failed_calls = [name for name, line in results.items() if line["call_failed"]]
        if second and stopped is None and len(results) != len(cases):
            # Every case has to be reached, or the run is no measurement.
            stopped = "the results do not hold every case of the set"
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
        dearest_now = dearest_settled_call_micro(ledger_now, run_id)
        passed = _passed(result, set_name)
        comparison: Json | None = None
        if opening is not None and set_name == COMPARE_SET and stopped is None:
            with_run = measurement_of(lines, TEST_SET_2)
            assert with_run is not None
            comparison = comparison_of(
                *compare(
                    cases,
                    new=classes_of_test_2(lines),
                    old=classes,
                    new_failed=failed_calls_of_test_2(lines),
                    old_failed=failed_calls,
                ),
                new_run=str(with_run["run"]),
            )
            for said in comparison_lines(comparison):
                write(said)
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
                passed=passed,
                tokens=spent.tokens,
                cost_microusd=spent.cost_micro,
                classes=classes if second else None,
                comparison=comparison,
                failed_calls=failed_calls if second else None,
            )
            write_document(record, document)
        elif live and limit is None and stopped is None:
            # A live run of `dev` or of `dev-2` that reached the end of its
            # set: every case with its class, and the run's dearest settled
            # call. A run under --limit writes no closing line.
            append_tuning_closed(
                record,
                at=clock().isoformat(),
                run_id=run_id,
                model=model_id,
                prompt_version=prompt.version,
                fixed_text_sha256=text_sha256,
                golden_sha256=file.sha256,
                classes=classes,
                result=result,
                dearest_call_microusd=dearest_now,
                tokens=spent.tokens,
                cost_microusd=spent.cost_micro,
                set_name=set_name,
                checks_sha256=checks,
                failed_calls=failed_calls if second else None,
            )
            write_document(record, document)
        elif live and checks is not None and dearest_now > 0:
            # A run of `dev-2` that stopped, or was made under `--limit`: no
            # completed run, but its dearest call is not forgotten.
            append_tuning_ended(
                record,
                at=clock().isoformat(),
                run_id=run_id,
                model=model_id,
                prompt_version=prompt.version,
                fixed_text_sha256=text_sha256,
                golden_sha256=file.sha256,
                checks_sha256=checks,
                reached=len(results),
                dearest_call_microusd=dearest_now,
                cost_microusd=spent.cost_micro,
            )
            write_document(record, document)
        if live and set_name == DEV_SET_2:
            last = read_record(record)[-1]
            if last.get("run") == run_id and last.get("event") is not None:
                for said in why_to_stop_after_dev_2(
                    last, baseline_sha256=baseline_sha256
                ):
                    write(f"STOP: {said}")
                doubt = why_nothing_is_settled(last, baseline_sha256=baseline_sha256)
                if doubt is not None:
                    write(f"NOT SETTLED: {doubt}")
        if live and limit is not None:
            write(
                f"run {run_id} was made under --limit {limit}: it wrote no "
                f"closing line, is no completed run of {dev_set} and opens no "
                f"set of {MEASURED_CASES}"
            )
            for said in call_lines(ledger_now, run_id):
                write(said)
        if stopped is not None:
            return 1
        return 1 if passed is False else 0
    finally:
        if guard is not None:
            guard.unlock()
        # After the lock is let go: what was kept is sent now, once, and
        # nothing of it can break or hold the run's end.
        if tracer is not None:
            tracer.close()


def _passed(result: Score | Score2, set_name: str) -> bool | None:
    """Whether a run passes by its numbers, or None for a set that is held to
    none: a tuning set, and `compare-2`."""
    if set_name not in MEASUREMENT_SETS or set_name == COMPARE_SET:
        return None
    return passes_2(result) if isinstance(result, Score2) else passes(result)


def classes_of_test_2(lines: list[Json]) -> dict[str, str]:
    """The class of every case of the run on `test-2`, by its id, as its closing
    line holds them."""
    measurement = measurement_of(lines, TEST_SET_2)
    closing = None if measurement is None else closing_of(lines, measurement["run"])
    return {} if closing is None else dict(closing.get("classes") or {})


def failed_calls_of_test_2(lines: list[Json]) -> list[str]:
    """The ids of the cases of the run on `test-2` whose call failed, as its
    closing line holds them."""
    measurement = measurement_of(lines, TEST_SET_2)
    closing = None if measurement is None else closing_of(lines, measurement["run"])
    return [] if closing is None else list(closing.get("failed_calls") or [])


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
    if run.set_name == COMPARE_SET:
        raise EvalError(
            f"the cases of {COMPARE_SET} are cases of {TEST_SET_2}, which was "
            "passed: they are not shown"
        )
    file = golden_for(world_dir, golden, case_file_of(run.set_name))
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
    results, unreadable = read_results(run.results_path, is_second(run.set_name))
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
    write(OF_MADE_UP_REQUESTS_2 if is_second(run.set_name) else OF_MADE_UP_REQUESTS)


__all__ = [
    "ALL_SET_NAMES",
    "DEFAULT_WORLD_DIR",
    "SECOND_FILE_VERSIONS",
    "EvalError",
    "RecordError",
    "prompt_for",
    "run_eval",
    "show_failures",
]
