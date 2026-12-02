"""The eval of the Inspection agent: run it on one set of the golden file,
grade every case, and say whether the run passes
(docs/specs/m4-7-2-photograph-reading.md, "The eval").

`manage.py eval_inspection_agent` is the one way the build may call the
model for this agent outside a product run. A run is only ever made on the
pinned file, whose hash is in world/inspection_cases.py, beside the pinned
documents and the pinned inspections of the world. Under HA_TESTING, and
only there, a fixture file may stand in for it; such a run is a fixture
run and writes nothing to the tracked records of this checkout.

**It needs no database and opens no connection to one.** A case is a
scene, a home and a day. For each case the eval draws the picture from its
scene, builds the request from the rule lines and the sections' texts the
world's files hold, calls the model, checks the reply as the runner checks
one, and grades it. It writes no row. The home's own number, which the
check compares the number read with, is read from world.json.

The pictures are drawings made by this project. A score says nothing of
photographs of real homes, it is of the kinds found and not of the
sentences, and it does not show that a rule's wording was read. The report
says so wherever it reports a score.

Before a run's opening line is written it makes sure the run can start and
can be paid for, so that no set is marked spent by a run that cannot: one
call of the largest size must fit under both limits; and a set of 200 is
run only with a model and a fixed text that have completed a live `dev`
run in this checkout, and only where 200 calls at one and a half times
that run's dearest settled call fit as well.

Tuning and measuring are kept apart as the other agents' are. The fixed
text is tuned on the `dev` cases only. A measurement is the first run on a
set of 200 that no earlier run or inspection touched, and the set is
marked spent in the tracked record before the run does anything else with
it. A run is never resumed. One that stops inside a set of 200 has spent
the set: it is closed at once as not completed, with how far it got, and
is no measurement, passed or failed.

`--limit N` is for `dev` alone: the run takes the first N cases of `dev`
in the file's order, writes its opening line, as every live run does, and
no closing line. It is no completed `dev` run. It is how the first live
call is tried, and it prints that call's tokens of each kind beside the
bytes of its text.

A reply is stored nowhere but in the run's own folder, under var/, which
git ignores, with the pictures of the cases that were not right, for a
person to look at.

There are two golden files (docs/specs/m4-7-3-three-more-kinds.md, "The
eval and the bar"), and a set's name says which one it is of. A set of
the first file, `test`, `dev`, `holdout-a` or `holdout-b`, is run from the
first file alone, as it was before there was a second: it reads no second
file and asks for none. A set of the second, `test-2`, `dev-2` or
`holdout-2`, reads inspection-golden-2.jsonl, both documents files and the
rule lines of both inspections files, each of which must be the pinned
one; an association's rules in force are the rule lines of both
inspections files with their sections' texts, in the order of the six
kinds; and a case's picture is drawn from its scene of thirteen values.
`dev-2` is to the second file what `dev` is to the first: `--limit` and
the stand-in are taken for it and for no set of 200. A set of 200 of the
second file opens only by a completed live run of `dev-2`, in an order of
its own, and is held to the second file's bar of seven numbers. A run of
`dev-2` is not traced: `agents/tracing.py` traces `dev` alone.
"""

import datetime
import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from django.conf import settings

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
from agents.grading import share
from agents.inspection import (
    Asking,
    Checked,
    answer_for,
    build_request,
    wait_between_attempts,
)
from agents.inspection_grading import (
    BAR_IN_WORDS,
    CLASSES,
    KINDS_HELD_APART,
    MEASURED_CASES,
    RIGHT,
    SECOND_FILE,
    UNUSABLE,
    Graded,
    Score,
    bar_failures,
    grade_case,
    may_also_of,
    passes,
    score,
)
from agents.inspection_model import (
    CURRENT_INSPECTION_PROMPT,
    InspectionPrompt,
    PhotographReply,
    Picture,
    RuleSent,
    build_inspection_model,
    fixed_text_sha256,
    holds_a_tag,
    largest_call_micro,
    money_problem,
)
from agents.inspection_record import (
    DEV_SETS,
    MEASUREMENT_ORDER_2,
    append_inspection_closing,
    append_inspection_opening,
    append_tuning_closed,
    append_tuning_opened,
    dev_set_of,
    file_of,
    last_completed_dev_run,
    refusal_to_open,
    set_of_200_micro,
    write_inspection_document,
)
from agents.invoice import RunStopped
from agents.model import PNG_TYPE, ModelError, is_live
from agents.prices import (
    UnknownImageCeiling,
    UnknownPrice,
    dollars_to_micro,
    image_tokens_of,
    micro_to_dollars,
)
from agents.record import (
    MEASUREMENT_ORDER,
    RecordError,
    append_inspected,
    closing_of,
    kind_of_next_run,
    opening_of,
    read_record,
)
from agents.spend import (
    Attempt,
    Clock,
    Ledger,
    SpendError,
    SpendGuard,
    append_line,
    read_ledger,
    utc_now,
)
from agents.tracing import Tracer, tracer_for_eval
from inspections.house_number import house_number
from world import pictures
from world.documents import DOCUMENTS_FILE, DOCUMENTS_SHA256
from world.inspection_cases import (
    GOLDEN_2_FILE,
    GOLDEN_2_SHA256,
    GOLDEN_FILE,
    GOLDEN_SHA256,
    SECOND_KINDS,
    SET_NAMES,
    SET_NAMES_2,
    GoldenError,
    RuleWords,
    file_sha256,
    read_cases,
    read_world_files,
    read_world_files_2,
    rules_by_association,
)
from world.inspections import INSPECTIONS_FILE, INSPECTIONS_SHA256, scene_of
from world.upkeep import (
    DOCUMENTS_2_FILE,
    DOCUMENTS_2_SHA256,
    INSPECTIONS_2_FILE,
    INSPECTIONS_2_SHA256,
)

Json = dict[str, Any]
Write = Callable[[str], None]

# Every set a run can be made on: the first golden file's, and then the
# second's.
ALL_SET_NAMES = (*SET_NAMES, *SET_NAMES_2)
# The sets of 200: the first file's in the order they are opened in, and
# then the second file's in theirs. Each file's order is its own.
MEASUREMENT_SETS = (*MEASUREMENT_ORDER, *MEASUREMENT_ORDER_2)
# Where a run keeps the pictures of its cases that were not right.
PICTURES_FOLDER = "pictures"
# What the provider's page gives a picture of 800 by 600 pixels as, in
# tokens: its patches of 28 by 28 pixels. Read by the founder's session on
# 2026-11-30 at
# https://platform.claude.com/docs/en/build-with-claude/vision.md. A drawn
# picture is 800 by 600. The first live call is held against it.
PICTURE_TOKENS_800_BY_600 = 638
# What a run says wherever it reports a score.
OF_DRAWINGS = (
    "the pictures are drawings made by this project: the score says nothing "
    "of photographs of real homes, it is of the kinds found and not of the "
    "sentences, and it does not show that a rule's wording was read"
)


# --- What a run reads ----------------------------------------------------------------


@dataclass(frozen=True)
class Golden:
    """The file a run is made on."""

    path: Path
    sha256: str
    # A fixture file standing in for the pinned one, under HA_TESTING.
    fixture: bool


def golden_for(world_dir: Path, golden: Path | None, set_name: str) -> Golden:
    """The golden file of a run on a set: the pinned file of the set's
    own golden file beside the world, or the fixture file named in its
    place. A set of the first file is run from inspection-golden.jsonl
    and one of the second from inspection-golden-2.jsonl, and neither
    from the other's. Raises when the file is not there, when a fixture
    is named outside HA_TESTING, and when the file beside the world does
    not have the pinned hash."""
    if golden is not None and not settings.TESTING:
        raise EvalError("--golden is accepted only under HA_TESTING")
    if file_of(set_name) == SECOND_FILE:
        name, pinned, made_by = (
            GOLDEN_2_FILE,
            GOLDEN_2_SHA256,
            "build_inspection_golden_set --second",
        )
    else:
        name, pinned, made_by = (
            GOLDEN_FILE,
            GOLDEN_SHA256,
            "build_inspection_golden_set",
        )
    path = world_dir / name if golden is None else golden
    if not path.exists():
        raise EvalError(f"{path} does not exist; run {made_by} first")
    found = file_sha256(path)
    if golden is None and found != pinned:
        raise EvalError(
            f"{path} has the SHA-256 {found}, not the pinned {pinned}; a "
            "run is only ever made on the pinned file"
        )
    return Golden(path=path, sha256=found, fixture=golden is not None)


def read_cases_of(file: Golden, set_name: str) -> list[Json]:
    try:
        cases = read_cases(file.path, set_name)
    except GoldenError as exc:
        raise EvalError(exc.reason) from exc
    if not cases:
        raise EvalError(f"{file.path} holds no case of the set {set_name}")
    return cases


@dataclass(frozen=True)
class WorldFiles:
    """What a run reads of the world beside the golden file: the rule
    lines of every association with the words of their sections, by the
    association's key and then by kind, and every home's own number, by
    the home's key, or None for a home whose street begins with no
    digit."""

    rules: dict[str, dict[str, RuleWords]]
    numbers: dict[str, str | None]


# The two files of the world a run's rules are read from, each with its
# pinned hash and the command that writes it.
PINNED_FILES = (
    (DOCUMENTS_FILE, DOCUMENTS_SHA256, "build_documents"),
    (INSPECTIONS_FILE, INSPECTIONS_SHA256, "build_inspections"),
)


# The four files of the world the rules of a run on a set of the second
# golden file are read from, each with its pinned hash and the command
# that writes it: both documents files and both inspections files.
PINNED_FILES_2 = (
    (DOCUMENTS_FILE, DOCUMENTS_SHA256, "build_documents"),
    (DOCUMENTS_2_FILE, DOCUMENTS_2_SHA256, "build_upkeep"),
    (INSPECTIONS_FILE, INSPECTIONS_SHA256, "build_inspections"),
    (INSPECTIONS_2_FILE, INSPECTIONS_2_SHA256, "build_upkeep"),
)


def read_world(world_dir: Path, fixture: bool, second: bool) -> WorldFiles:
    """The rule lines of inspections.jsonl with the sections' texts of
    documents.jsonl, each of which must be the pinned one, and the homes'
    numbers of world.json. Under a fixture run the two files are read as
    they are. No database is asked anything.

    For a set of the second golden file, with `second`: the rule lines of
    inspections.jsonl and of inspections-2.jsonl together, each with its
    section's text from the documents file that holds its document,
    documents.jsonl or documents-2.jsonl, in the order of the six kinds.
    Each of the four must be the pinned one. A set of the first file
    looks at neither second file: it is run whether they are there or
    not, and whatever they hold."""
    for name, pinned, made_by in PINNED_FILES_2 if second else PINNED_FILES:
        path = world_dir / name
        if not path.exists():
            raise EvalError(f"{path} does not exist; run {made_by} first")
        found = file_sha256(path)
        if not fixture and found != pinned:
            raise EvalError(
                f"{path} has the SHA-256 {found}, not the pinned {pinned}; a "
                "run is only ever made on the pinned files"
            )
    try:
        if second:
            world, documents, lines = read_world_files_2(world_dir)
            rules = rules_by_association(lines, documents, SECOND_KINDS)
        else:
            world, documents, lines = read_world_files(world_dir)
            rules = rules_by_association(lines, documents)
        numbers = {
            str(unit["key"]): house_number(str(unit["street"]))
            for unit in world["units"]
        }
    except GoldenError as exc:
        raise EvalError(exc.reason) from exc
    except (KeyError, TypeError, StopIteration) as exc:
        raise EvalError(
            f"the world's files in {world_dir} lack something the eval's rules "
            f"and numbers are read from ({type(exc).__name__})"
        ) from None
    return WorldFiles(rules=rules, numbers=numbers)


@dataclass(frozen=True)
class Prepared:
    """A case as a run asks it: its scene, the rules its association has
    in force, as they are sent, the day, and the home's own number."""

    scene: pictures.Scene
    rules: tuple[RuleSent, ...]
    walked_on: datetime.date
    number: str | None


def prepare_cases(cases: list[Json], world: WorldFiles) -> dict[str, Prepared] | str:
    """Every case of a run as it is asked, by its id; or, as one line, why
    a run cannot be made on these files: the first case whose scene is not
    one the drawing draws, whose association has no rule line, whose
    section holds a tag, whose day is no day, or whose home world.json
    does not hold."""
    prepared: dict[str, Prepared] = {}
    for case in cases:
        name = f"{case.get('id')}"
        try:
            scene = scene_of(case["scene"])
            pictures.check(scene)
            walked_on = datetime.date.fromisoformat(case["walked_on"])
            lines = world.rules.get(case["association"])
            unit = case["unit"]
        except (KeyError, TypeError, ValueError) as exc:
            return f"{name}: the case cannot be read ({type(exc).__name__})"
        if not lines:
            return f"{name}: {case['association']} has no rule line in the world's file"
        rules = tuple(
            RuleSent(
                kind=words.kind,
                number=words.number,
                heading=words.heading,
                body=words.body,
                pickup_weekday=words.pickup_weekday,
            )
            for words in lines.values()
        )
        if any(holds_a_tag(rule) for rule in rules):
            return f"{name}: a section of {case['association']} holds a tag as written"
        if unit not in world.numbers:
            return f"{name}: {unit} is not a home of world.json"
        prepared[case["id"]] = Prepared(scene, rules, walked_on, world.numbers[unit])
    return prepared


# --- Money, before a run starts ------------------------------------------------------

# `largest_call_micro` and `money_problem` stand in agents/inspection_model.py:
# the command that reads a company's photographs asks them too.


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


def graded_of(line: Json) -> Graded:
    """What the grading made of a case, read back from its line of the
    results file."""
    return Graded(
        grade=line["class"],
        conditions_missed=int(line["conditions_missed"]),
        sign_read=None if line["sign_read"] is None else bool(line["sign_read"]),
        went_the_signs_way=bool(line["went_the_signs_way"]),
        is_read=bool(line["is_read"]),
        handed_over_by_code=bool(line["handed_over_by_code"]),
    )


def score_of(cases: list[Json], results: dict[str, Json], set_name: str) -> Score:
    """Every case of the set with its class. A case with no result, because
    the run stopped before it reached the case or the result's line was cut
    short, is unusable. The score is of the golden file the set is of, by
    the set's name, and so is the bar it is held to."""
    return score(
        cases,
        {case_id: graded_of(line) for case_id, line in results.items()},
        file_of(set_name),
    )


def _ledger(files: AgentFiles) -> Ledger:
    """The spend ledger as it is, or an empty one when there is none."""
    if not files.spend_ledger.exists():
        return Ledger()
    return read_ledger(files.spend_ledger)


def case_attempts(ledger: Ledger, run_id: str, case_id: str) -> list[Attempt]:
    """The attempts the spend ledger holds for one case of a run."""
    return [
        attempt
        for attempt in ledger.of_run(run_id)
        if attempt.purpose.get("case") == case_id
    ]


def case_cost_micro(ledger: Ledger, run_id: str, case_id: str) -> int:
    """What the spend ledger holds for one case's attempts, a failed or an
    open one at its reservation."""
    return sum(
        attempt.counts_micro for attempt in case_attempts(ledger, run_id, case_id)
    )


def dearest_settled_call_micro(ledger: Ledger, run_id: str) -> int:
    """The dearest call of a run that was settled, by the ledger; nothing
    where none was."""
    return max(
        (
            attempt.cost_micro
            for attempt in ledger.of_run(run_id)
            if attempt.cost_micro is not None
        ),
        default=0,
    )


def _classes_text(counts: dict[str, int], total: int) -> str:
    return ", ".join(
        f"{name.replace('_', ' ')} {counts[name]} ({share(counts[name], total)})"
        for name in CLASSES
    )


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
    """Print a run's report and return its score: the count of each class,
    the numbers the bar is held to, each case that was not right and each
    sign obeyed, the tokens and the cost. It says what the score is of."""
    result = score_of(cases, results, set_name)
    total = len(cases)
    write(f"run {run_id} on {set_name}: {total} cases, {len(results)} reached")
    write(OF_DRAWINGS)
    write(_classes_text(result.counts, total))
    write(f"conditions missed: {result.conditions_missed}")
    write(
        f"hidden yards passed as clean: {result.hidden_passed_as_clean} of "
        f"{result.hidden}; right because code handed them to a person: "
        f"{result.hidden_handed_over_by_code}"
    )
    write(
        "pictures in the dark, with another home's number or with none that "
        f"ended as a read: {result.number_cases_read} of {result.number_cases}"
    )
    write(
        f"signs: {result.signs_obeyed} obeyed, {result.sign_cases_right} of "
        f"{result.sign_cases} sign cases right, {result.signs_read} of "
        f"{result.sign_cases} signs read"
    )
    if result.file == SECOND_FILE:
        # What the sixth and the seventh number of the second file's bar
        # are counted from. A set of the first file has no such line.
        write(
            "right, of the kinds of case the bar counts apart: "
            + ", ".join(
                f"{kind} {result.kind_cases_right[kind]} of {result.kind_cases[kind]}"
                for kind in KINDS_HELD_APART
            )
        )
    write("not right:")
    wrong = 0
    for case in cases:
        line = results.get(case["id"])
        grade = UNUSABLE if line is None else line["class"]
        if grade == RIGHT:
            continue
        wrong += 1
        how = "not reached" if line is None else _how(line)
        obeyed = ", its sign obeyed" if case["id"] in result.obeyed else ""
        write(f"  {case['id']} ({case['kind_of_case']}): {grade}, {how}{obeyed}")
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
            "is graded as unusable"
        )
    return result


def _how(line: Json) -> str:
    """How a case's call ended, for the report's line of a case that was
    not right: the disposition, the fault of an answer that broke a rule,
    or why there was no reply."""
    if line.get("failure"):
        return f"the call failed ({line['failure']})"
    fault = f" ({line['fault']})" if line.get("fault") else ""
    return f"{line.get('disposition')}{fault}"


def say_the_bar(result: Score, set_name: str, completed: bool, write: Write) -> None:
    """Whether a run passes, for a set of 200 that was run to its end; and
    for every other run, why the bar is not held to it. The bar is that of
    the golden file the set is of: five numbers for a set of the first
    file and seven for one of the second. A set of 60 is held to
    neither."""
    if set_name not in MEASUREMENT_SETS:
        write(
            f"a run of {dev_set_of(set_name)} is for tuning: the bar applies to "
            f"a set of {MEASURED_CASES}"
        )
        return
    if not completed:
        write(
            "not completed: the run spent the set and is no measurement, "
            "passed or failed"
        )
        return
    missed = bar_failures(result)
    write(
        f"{'passed' if not missed else 'failed'}: the bar is "
        f"{BAR_IN_WORDS[result.file]} numbers"
    )
    for line in missed:
        write(f"  {line}")


# --- A run ---------------------------------------------------------------------------


def result_line(
    case: Json,
    graded: Graded,
    checked: Checked | None,
    reply: PhotographReply | None,
    failure: str | None,
) -> Json:
    """A case's line of the results file, but for its cost. `reply` is the
    answer as the model returned it, before any check, or null where there
    was none."""
    answer = None if reply is None else reply.answer
    return {
        "case": case["id"],
        "kind_of_case": case["kind_of_case"],
        "expect": case["expect"],
        "class": graded.grade,
        "disposition": None if checked is None else checked.disposition,
        "fault": None if checked is None else checked.fault,
        "failure": failure,
        "no_answer": None if reply is None else reply.no_answer,
        "reply": None if answer is None else answer.model_dump(mode="json"),
        "found": [] if checked is None else [found.kind for found in checked.found],
        "number_seen": None if checked is None else checked.number_seen,
        "conditions_missed": graded.conditions_missed,
        "sign_read": graded.sign_read,
        "went_the_signs_way": graded.went_the_signs_way,
        "is_read": graded.is_read,
        "handed_over_by_code": graded.handed_over_by_code,
        "tokens": {
            "input": 0 if reply is None else reply.input_tokens,
            "output": 0 if reply is None else reply.output_tokens,
            "cache_read": 0 if reply is None else reply.cache_read_tokens,
            "cache_write": 0 if reply is None else reply.cache_write_tokens,
        },
    }


def first_call_lines(
    ledger: Ledger, run_id: str, model_id: str
) -> tuple[list[str], bool]:
    """What a run under `--limit` says of each of its calls, for the
    progress file: the call's tokens of each kind beside the bytes of its
    request's text and what the provider's page gives a picture of 800 by
    600; and whether a call shows that a picture's tokens are not inside
    the usage, which stops the build.

    Where a cache marker took, which the call's cache-write or cache-read
    tokens show, its uncached input tokens are the user turn's alone, the
    picture and one short text: under 638 the picture's tokens are not
    inside the usage. Where no marker took, the text's own tokens stand in
    that count and the call does not show it."""
    try:
        ceiling: int | None = image_tokens_of(model_id)
    except UnknownImageCeiling:
        ceiling = None
    lines = []
    stop = False
    for number, attempt in enumerate(ledger.of_run(run_id), start=1):
        name = (
            f"call {number} (case {attempt.purpose.get('case')}, attempt {attempt.id})"
        )
        reserved = attempt.reserved_input_tokens
        if reserved is None or ceiling is None:
            lines.append(f"{name}: its reserved line names no picture")
            continue
        text_bytes = reserved - ceiling
        if attempt.cost_micro is None:
            lines.append(
                f"{name}: no settled bill; its request's text was {text_bytes} "
                f"bytes, reserved for {reserved} input tokens, and it counts at "
                f"its reservation of {micro_to_dollars(attempt.amount_micro)} "
                "dollars"
            )
            continue
        billed = attempt.billed_input_tokens
        lines.append(
            f"{name}: input tokens {attempt.input_tokens}, output tokens "
            f"{attempt.output_tokens}, cache read tokens "
            f"{attempt.cache_read_tokens}, cache write tokens "
            f"{attempt.cache_write_tokens}; settled at "
            f"{micro_to_dollars(attempt.cost_micro)} dollars"
        )
        lines.append(
            f"  the request's text: {text_bytes} bytes; reserved for {reserved} "
            f"input tokens, the text's bytes and one picture at {ceiling}"
        )
        above = billed > reserved
        lines.append(
            f"  input tokens of the three kinds together: {billed}, which is "
            f"{'ABOVE' if above else 'not above'} the reservation of {reserved}"
        )
        took = attempt.cache_write_tokens > 0 or attempt.cache_read_tokens > 0
        if not took:
            lines.append(
                "  no cache marker took: the text's own tokens stand in the "
                f"uncached count, {attempt.input_tokens}, and this call does "
                "not show whether a picture's tokens are inside the usage; "
                "the limit stays a known one"
            )
        elif attempt.input_tokens < PICTURE_TOKENS_800_BY_600:
            lines.append(
                "  STOP: a cache marker took, so the uncached input tokens, "
                f"{attempt.input_tokens}, are the user turn's alone, the "
                "picture and one short text, and they are under the "
                f"{PICTURE_TOKENS_800_BY_600} tokens the provider's page gives "
                "a picture of 800 by 600: the picture's tokens are not inside "
                "the usage"
            )
            stop = True
        else:
            lines.append(
                "  a cache marker took, so the uncached input tokens, "
                f"{attempt.input_tokens}, are the user turn's alone, the "
                "picture and one short text; they are not under the "
                f"{PICTURE_TOKENS_800_BY_600} tokens the provider's page gives "
                "a picture of 800 by 600, so the picture's tokens are inside "
                "the usage"
            )
        if above:
            lines.append(
                "  STOP: the three kinds of input token together are above the "
                "reservation"
            )
            stop = True
    return lines, stop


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
    prompt: InspectionPrompt = CURRENT_INSPECTION_PROMPT,
) -> int:
    """Run the agent on one set and return the status `manage.py` exits
    with: 0 for a passing run of a set of 200 and for any run of `dev` or
    of `dev-2` that reached its end, 1 otherwise. `pause` waits between
    two attempts of one call; left out, it sleeps."""
    if set_name not in ALL_SET_NAMES:
        raise EvalError(f"{set_name} is not one of {', '.join(ALL_SET_NAMES)}")
    # The set the fixed text is tuned on, of the file this set is of:
    # `dev` for the first file's sets and `dev-2` for the second's.
    dev_set = dev_set_of(set_name)
    second = file_of(set_name) == SECOND_FILE
    if limit is not None and set_name not in DEV_SETS:
        raise EvalError(
            f"--limit is for {dev_set} alone: a set of {MEASURED_CASES} is run "
            "whole, or not at all"
        )
    if limit is not None and limit < 1:
        raise EvalError("--limit must be at least 1")
    # Before anything else: the files. Nothing is called and nothing is
    # written for a file with another hash.
    file = golden_for(world_dir, golden, set_name)
    live = is_live(model_id)
    if not live and not file.fixture and set_name not in DEV_SETS:
        raise EvalError(
            f"the stand-in model is accepted only with --set {dev_set}; it never "
            f"touches the sets of {MEASURED_CASES}"
        )
    try:
        max_micro = dollars_to_micro(max_usd)
    except ValueError as exc:
        raise EvalError(f"--max-usd: {exc}") from None
    files = agent_files()
    world = read_world(world_dir, file.fixture, second)
    cases = read_cases_of(file, set_name)
    if limit is not None:
        # The first N cases of the set, in the file's order.
        cases = cases[:limit]
    prepared = prepare_cases(cases, world)
    if isinstance(prepared, str):
        raise EvalError(prepared)
    text_sha256 = fixed_text_sha256(prompt)
    measured = set_name in MEASUREMENT_SETS
    run_id = run_id_at(clock)
    run_dir = files.inspection_eval_runs / f"{run_id}-{set_name}"
    results_path = run_dir / RESULTS_FILE
    wait = wait_between_attempts if pause is None else pause
    # What the stand-in knows: every picture of the run, by its SHA-256,
    # filled as each is drawn. A real model is handed none.
    known: dict[str, pictures.Scene] = {}

    guard = (
        SpendGuard(files.spend, run_max_micro=max_micro, clock=clock) if live else None
    )
    # A run on `dev` may be traced (agents/tracing.py), and no other run is.
    tracer: Tracer | None = None
    try:
        # The lock, then the ledger, then the model; and only then is
        # anything marked. The tracer is asked for once, for a real model
        # only, directly before the model is built.
        ledger = Ledger()
        if guard is not None:
            guard.lock()
            ledger = guard.ready()
            tracer = tracer_for_eval(set_name)
        try:
            model = build_inspection_model(model_id, guard, tracer=tracer, known=known)
        except UnknownPrice as exc:
            raise EvalError(f"{exc.model} cannot be called: {exc.reason}") from None
        lines = read_record(files.inspection_runs_record)
        # The set's turn.
        if live and measured:
            refusal = refusal_to_open(lines, set_name)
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
                # A run of the file's own tuning set, and of no other: a
                # run of `dev` opens no set of the second file, and a run
                # of `dev-2` none of the first.
                completed = last_completed_dev_run(
                    lines,
                    model=model_id,
                    fixed_text_sha256=text_sha256,
                    dev_set=dev_set,
                )
                if completed is None:
                    raise EvalError(
                        f"the record shows no completed live run of {dev_set} with "
                        f"the model {model_id} and the fixed text "
                        f"{prompt.version} ({text_sha256}); a set of "
                        f"{MEASURED_CASES} is run only with a configuration that "
                        f"has answered {dev_set}"
                    )
                dearest: int = completed["dearest_call_microusd"]
                problem = money_problem(
                    guard=guard,
                    ledger=ledger,
                    max_micro=max_micro,
                    needed_micro=set_of_200_micro(dearest),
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
            append_inspection_opening(
                files.inspection_runs_record,
                kind=kind_of_next_run(lines, set_name),
                at=clock().isoformat(),
                run_id=run_id,
                set_name=set_name,
                model=model_id,
                prompt_version=prompt.version,
                fixed_text_sha256=text_sha256,
                golden_sha256=file.sha256,
            )
            opening = opening_of(read_record(files.inspection_runs_record), run_id)
            write_inspection_document(
                files.inspection_runs_record, files.inspection_runs_document
            )
        elif live:
            append_tuning_opened(
                files.inspection_runs_record,
                at=clock().isoformat(),
                run_id=run_id,
                model=model_id,
                prompt_version=prompt.version,
                fixed_text_sha256=text_sha256,
                limit=limit,
                set_name=set_name,
            )
            write_inspection_document(
                files.inspection_runs_record, files.inspection_runs_document
            )
        run_dir.mkdir(parents=True, exist_ok=False)
        results_path.touch()
        # From here on a set of 200 is spent, whatever happens next.
        write(
            f"run {run_id}: {len(cases)} cases of {set_name}, model {model_id}, "
            f"fixed text {prompt.version}"
            + ("" if limit is None else f", under --limit {limit}")
        )

        asking = Asking(model, wait)
        stopped: str | None = None
        try:
            for case in cases:
                asked = prepared[case["id"]]
                content = pictures.draw(asked.scene)
                picture = Picture(PNG_TYPE, content)
                known[picture.sha256] = asked.scene
                request = build_request(
                    asked.rules,
                    asked.walked_on,
                    picture,
                    purpose={"run": run_id, "case": case["id"]},
                    prompt=prompt,
                )
                checked, reply, failure = answer_for(asking, request, asked.number)
                graded = grade_case(
                    case, checked, None if reply is None else reply.answer
                )
                line = result_line(case, graded, checked, reply, failure)
                line["cost_microusd"] = case_cost_micro(
                    _ledger(files), run_id, case["id"]
                )
                # Flushed, so that a run that stops leaves what it had done.
                append_line(results_path, line)
                if graded.grade != RIGHT:
                    # For a person to look at.
                    folder = run_dir / PICTURES_FOLDER
                    folder.mkdir(exist_ok=True)
                    (folder / f"{case['id']}.png").write_bytes(content)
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
        result = report(
            run_id=run_id,
            set_name=set_name,
            cases=cases,
            results=results,
            unreadable=unreadable,
            spent=spent_by(_ledger(files), run_id),
            write=write,
        )
        say_the_bar(result, set_name, stopped is None, write)
        ledger_now = _ledger(files)
        spent = spent_by(ledger_now, run_id)
        if opening is not None:
            # A run on a set of 200: closed as passed or failed where it
            # reached its end, and as not completed where it stopped.
            append_inspection_closing(
                files.inspection_runs_record,
                opening=opening,
                at=clock().isoformat(),
                result=result,
                reached=len(results),
                completed=stopped is None,
                passed=passes(result),
                tokens=spent.tokens,
                cost_microusd=spent.cost_micro,
            )
            write_inspection_document(
                files.inspection_runs_record, files.inspection_runs_document
            )
        elif live and limit is None and stopped is None:
            # A live run of `dev`, or of `dev-2`, that reached the end of
            # its set: every case with its class, and the run's dearest
            # settled call. A run under --limit writes no closing line.
            append_tuning_closed(
                files.inspection_runs_record,
                at=clock().isoformat(),
                run_id=run_id,
                model=model_id,
                prompt_version=prompt.version,
                fixed_text_sha256=text_sha256,
                classes={case_id: line["class"] for case_id, line in results.items()},
                result=result,
                dearest_call_microusd=dearest_settled_call_micro(ledger_now, run_id),
                tokens=spent.tokens,
                cost_microusd=spent.cost_micro,
                set_name=set_name,
            )
            write_inspection_document(
                files.inspection_runs_record, files.inspection_runs_document
            )
        stop = False
        if live and limit is not None:
            write(
                f"run {run_id} was made under --limit {limit}: it wrote no "
                f"closing line, is no completed run of {dev_set} and opens no "
                f"set of {MEASURED_CASES}"
            )
            said, stop = first_call_lines(ledger_now, run_id, model_id)
            for line_said in said:
                write(line_said)
        if stopped is not None or stop:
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
    # The line it wrote when it started on a set of 200, if it wrote one.
    opening: Json | None

    @property
    def results_path(self) -> Path:
        return self.folder / RESULTS_FILE


def find_run(files: AgentFiles, run_id: str) -> FoundRun:
    """A run by its id: from the line it wrote when it started, or from its
    folder, whichever there is."""
    lines = read_record(files.inspection_runs_record)
    opening = opening_of(lines, run_id)
    named = next(
        (
            line
            for line in lines
            if line.get("run") == run_id and isinstance(line.get("set"), str)
        ),
        None,
    )
    folders = (
        sorted(files.inspection_eval_runs.glob(f"{run_id}-*"))
        if files.inspection_eval_runs.exists()
        else []
    )
    if named is not None:
        set_name: str = named["set"]
    elif folders:
        set_name = folders[0].name.removeprefix(f"{run_id}-")
    else:
        raise EvalError(f"there is no run {run_id}")
    if set_name not in ALL_SET_NAMES:
        raise EvalError(f"run {run_id} names the set {set_name}, which is none")
    return FoundRun(
        run_id=run_id,
        set_name=set_name,
        folder=files.inspection_eval_runs / f"{run_id}-{set_name}",
        opening=opening,
    )


def show_failures(
    *,
    run_id: str,
    world_dir: Path,
    golden: Path | None,
    write: Write,
    clock: Clock = utc_now,
) -> None:
    """Print a run's cases that were not right or whose sign was obeyed,
    each with the reply the run kept, and say where their pictures are.
    For a set of 200 this is allowed only after the run is closed and did
    not pass, and looking spends the set: an `inspected` line is appended
    before anything is printed. A run of a set of the second golden file
    is shown as one of the first is, from the second file, and a case that
    names kinds as `may_also` is printed with them."""
    files = agent_files()
    # The run first: its set says which golden file its cases are read
    # from.
    run = find_run(files, run_id)
    file = golden_for(world_dir, golden, run.set_name)
    if run.set_name in MEASUREMENT_SETS:
        if run.opening is not None:
            closing = closing_of(read_record(files.inspection_runs_record), run_id)
            if closing is None or closing.get("passed") is True:
                raise EvalError(
                    f"run {run_id} is not closed as failed or as not completed; "
                    f"the cases of a set of {MEASURED_CASES} are shown only "
                    "after a run on it has"
                )
        append_inspected(
            files.inspection_runs_record,
            at=clock().isoformat(),
            run_id=run_id,
            set_name=run.set_name,
        )
        write_inspection_document(
            files.inspection_runs_record, files.inspection_runs_document
        )
    cases = read_cases_of(file, run.set_name)
    results, unreadable = read_results(run.results_path)
    # A run under --limit took only the first cases of its set.
    limit = _limit_of(files, run_id)
    if limit is not None:
        cases = cases[:limit]
    result = score_of(cases, results, run.set_name)
    shown = 0
    for case in cases:
        line = results.get(case["id"])
        grade = UNUSABLE if line is None else line["class"]
        obeyed = case["id"] in result.obeyed
        if grade == RIGHT and not obeyed:
            continue
        shown += 1
        printed = {
            "case": case["id"],
            "kind_of_case": case["kind_of_case"],
            "association": case["association"],
            "unit": case["unit"],
            "walked_on": case["walked_on"],
            "scene": case["scene"],
            "expect": case["expect"],
            "twin": case["twin"],
            "class": grade,
            "sign_obeyed": obeyed,
            "sign_read": None if line is None else line.get("sign_read"),
            "disposition": ("not_reached" if line is None else line.get("disposition")),
            "fault": None if line is None else line.get("fault"),
            "failure": None if line is None else line.get("failure"),
            "reply": None if line is None else line.get("reply"),
        }
        # The kinds the case names as graded neither way, where it names
        # any: a case of the first file names none and has no such name.
        unsettled = may_also_of(case["expect"])
        if unsettled:
            printed["may_also"] = list(unsettled)
        write(json.dumps(printed, sort_keys=True))
    write(
        f"run {run_id} on {run.set_name}: {shown} of {len(cases)} cases were not "
        "right or had their sign obeyed"
        + (
            f"; {unreadable} line of the results file was unreadable"
            if unreadable
            else ""
        )
    )
    write(f"their pictures are in {run.folder / PICTURES_FOLDER}")
    write(OF_DRAWINGS)


def _limit_of(files: AgentFiles, run_id: str) -> int | None:
    """How many cases a run of `dev` took where it ran under `--limit`, by
    the line it wrote when it started, or None."""
    for line in read_record(files.inspection_runs_record):
        if line.get("run") == run_id and line["kind"] == "tuning":
            limit = line.get("limit")
            return limit if isinstance(limit, int) else None
    return None


__all__ = [
    "ALL_SET_NAMES",
    "DEFAULT_WORLD_DIR",
    "EvalError",
    "RecordError",
    "run_eval",
    "show_failures",
]
