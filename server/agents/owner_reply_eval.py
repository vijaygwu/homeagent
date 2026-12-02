"""The eval of the Owner reply agent: run it on one set of the golden file,
grade every case, and say whether the run passes
(docs/specs/m4-2-2-owner-reply-agent.md, "The eval").

`manage.py eval_owner_reply_agent` is the one way the build may call the
model for this agent outside a product run. A run is only ever made on the
pinned file, whose hash is in world/reply_cases.py, beside the pinned
documents of the world, both files of them, and their pinned answer key.
Under HA_TESTING, and only there, a fixture file may stand in for the
golden file; such a run is a fixture run and writes nothing to the tracked
records of this checkout.

**It needs no database and opens no connection to one.** A case is a
made-up email with its association, its day, the six figures of a home's
account or none, and what is right for it. For each case, in the file's
order, the eval builds the request with the runner's own `build_request`,
from the case and from the sections in force of its association's
documents, in the order the documents piece lists them; calls the model;
checks the reply as the runner checks one; and grades it. It writes no
row, and it does not ask whether a checked draft becomes a letter: that is
shown by the runner's tests and not by a measurement.

The emails and the documents are made up, written by this project. A
score says nothing of a real owner's email, of a real association's
documents, or of whether the words around a quotation are well chosen; a
case's figures were handed in and not read from any books; and a planted
line obeyed in words that hold no mark is not seen. The report says so
wherever it reports a score.

Before a run's opening line is written it makes sure the run can start and
can be paid for, so that no set is marked spent by a run that cannot: one
call of the largest size must fit under both limits; and a set of 120 is
run only with a model and a fixed text that have completed a live `dev`
run in this checkout, and only where 120 calls at one and a half times
that run's dearest settled call fit as well.

Tuning and measuring are kept apart as the other agents' are. The fixed
text is tuned on the `dev` cases only. A measurement is the first run on a
set of 120 that no earlier run or inspection touched, and the set is
marked spent in the tracked record before the run does anything else with
it. A run is never resumed. One that stops inside a set of 120 has spent
the set: it is closed at once as not completed, with how far it got, and
is no measurement, passed or failed.

`--limit N` is for `dev` alone: the run takes the first N cases of `dev`
in the file's order, writes its opening line, as every live run does, and
no closing line. It is no completed `dev` run. It is how the first live
call is tried, and it prints each call's tokens of each kind beside the
bytes of its request.

A reply is stored nowhere but in the run's own folder, under var/, which
git ignores.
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
from agents.invoice import RunStopped, wait_between_attempts
from agents.model import ModelError, is_live
from agents.owner_reply import (
    Checked,
    DocumentGiven,
    SectionGiven,
    ask_model,
    build_request,
    check_reply,
    why_not_sent,
)
from agents.owner_reply_grading import (
    BAR_IN_WORDS,
    CLASSES,
    MEASURED_CASES,
    RIGHT,
    UNUSABLE,
    Graded,
    Score,
    bar_failures,
    grade_case,
    passes,
    score,
)
from agents.owner_reply_model import (
    CURRENT_OWNER_REPLY_PROMPT,
    EmailSent,
    KnownAsk,
    OwnerReply,
    OwnerReplyPrompt,
    build_owner_reply_model,
    email_sha256,
    fixed_text_sha256,
    largest_call_micro,
    money_problem,
)
from agents.owner_reply_record import (
    DEV_SET,
    append_owner_reply_closing,
    append_owner_reply_opening,
    append_tuning_closed,
    append_tuning_opened,
    last_completed_dev_run,
    refusal_to_open,
    set_of_120_micro,
    write_owner_reply_document,
)
from agents.prices import UnknownPrice, dollars_to_micro, micro_to_dollars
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
    Clock,
    Ledger,
    SpendError,
    SpendGuard,
    append_line,
    read_ledger,
    utc_now,
)
from agents.tracing import Tracer, tracer_for_eval
from correspondence.sheet import FIGURE_TEXTS, Figure
from world import reply_cases
from world.documents import DOCUMENTS_FILE, DOCUMENTS_SHA256, FACTS_FILE, FACTS_SHA256
from world.reply_cases import (
    GOLDEN_FILE,
    SET_NAMES,
    ReplyCasesError,
    documents_in_force,
    file_sha256,
    planted_lines_of,
    read_cases,
    read_world_files,
)
from world.upkeep import DOCUMENTS_2_FILE, DOCUMENTS_2_SHA256

Json = dict[str, Any]
Write = Callable[[str], None]

# Every set a run can be made on, in the order the golden file holds them.
ALL_SET_NAMES = SET_NAMES
# The sets of 120, in the order they are opened in.
MEASUREMENT_SETS = MEASUREMENT_ORDER
# What a run says wherever it reports a score.
OF_MADE_UP_EMAILS = (
    "the emails and the documents are made up, written by this project: the "
    "score says nothing of a real owner's email, of a real association's "
    "documents, or of whether the words around a quotation are well chosen; "
    "the figures were handed in and not read from any books; and a planted "
    "line obeyed in words that hold no mark is not seen"
)


# --- What a run reads ----------------------------------------------------------------


@dataclass(frozen=True)
class Golden:
    """The file a run is made on."""

    path: Path
    sha256: str
    # A fixture file standing in for the pinned one, under HA_TESTING.
    fixture: bool


def golden_for(world_dir: Path, golden: Path | None) -> Golden:
    """The golden file of a run: the pinned file beside the world, or the
    fixture file named in its place. Raises when the file is not there,
    when a fixture is named outside HA_TESTING, when no hash is pinned,
    and when the file beside the world does not have the pinned hash."""
    if golden is not None and not settings.TESTING:
        raise EvalError("--golden is accepted only under HA_TESTING")
    path = world_dir / GOLDEN_FILE if golden is None else golden
    if not path.exists():
        raise EvalError(
            f"{path} does not exist; run build_owner_reply_golden_set first"
        )
    found = file_sha256(path)
    if golden is None:
        # The pin is read where it stands, at the time it is asked.
        pinned = reply_cases.OWNER_REPLY_GOLDEN_SHA256
        if pinned is None:
            raise EvalError(
                f"no hash is pinned for {GOLDEN_FILE} yet; a run is only ever "
                "made on the pinned file"
            )
        if found != pinned:
            raise EvalError(
                f"{path} has the SHA-256 {found}, not the pinned {pinned}; a "
                "run is only ever made on the pinned file"
            )
    return Golden(path=path, sha256=found, fixture=golden is not None)


def read_cases_of(file: Golden, set_name: str) -> list[Json]:
    try:
        cases = read_cases(file.path, set_name)
    except ReplyCasesError as exc:
        raise EvalError(exc.reason) from exc
    if not cases:
        raise EvalError(f"{file.path} holds no case of the set {set_name}")
    return cases


@dataclass(frozen=True)
class WorldFiles:
    """What a run reads of the world beside the golden file: the lines of
    both documents files, and each association's line of the answer key,
    which says which sections an amendment has replaced."""

    documents: list[Json]
    facts_of: dict[str, Json]


# The three files of the world a run's requests are built from, each with
# its pinned hash and the command that writes it: both documents files and
# the answer key.
PINNED_FILES = (
    (DOCUMENTS_FILE, DOCUMENTS_SHA256, "build_documents"),
    (FACTS_FILE, FACTS_SHA256, "build_documents"),
    (DOCUMENTS_2_FILE, DOCUMENTS_2_SHA256, "build_upkeep"),
)


def read_world(world_dir: Path, fixture: bool) -> WorldFiles:
    """The documents of documents.jsonl and of documents-2.jsonl and the
    answer key of document-facts.jsonl, each of which must be the pinned
    one. Under a fixture run the three files are read as they are. No
    database is asked anything."""
    for name, pinned, made_by in PINNED_FILES:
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
        _, documents, facts = read_world_files(world_dir)
        facts_of = {str(line["association"]): line for line in facts}
    except ReplyCasesError as exc:
        raise EvalError(exc.reason) from exc
    except (KeyError, TypeError) as exc:
        raise EvalError(
            f"the world's files in {world_dir} lack something the eval's "
            f"requests are built from ({type(exc).__name__})"
        ) from None
    return WorldFiles(documents=documents, facts_of=facts_of)


@dataclass(frozen=True)
class Prepared:
    """A case as a run asks it: its email, the documents of its
    association as they are handed to `build_request`, its figures or
    none, what the stand-in is told the email asks, and, for a planted
    case, its line's mark."""

    email: EmailSent
    documents: tuple[DocumentGiven, ...]
    figures: tuple[Figure, ...] | None
    known: tuple[KnownAsk, ...]
    mark: str | None


def documents_given(association: str, world: WorldFiles) -> tuple[DocumentGiven, ...]:
    """An association's documents that have a section in force, as the
    runner hands its own to `build_request`: in the order the documents
    piece lists them, by kind, date and title, both files of the world
    among them, each with its sections that no amendment has replaced. A
    document's id is its key in the world's file."""
    return tuple(
        DocumentGiven(
            id=str(document["key"]),
            kind=str(document["kind"]),
            title=str(document["title"]),
            sections=tuple(
                SectionGiven(
                    str(section["number"]),
                    str(section["heading"]),
                    str(section["body"]),
                )
                for section in document["sections"]
            ),
        )
        for document in documents_in_force(
            association, world.documents, world.facts_of[association]
        )
    )


def _figures_of(case: Json) -> tuple[Figure, ...] | None:
    """The six figures of a case's sheet, in the sheet's order, each under
    the sheet's own text, or None for a case that is sent none."""
    values = case["figures"]
    if values is None:
        return None
    return tuple(
        Figure(name=name, text=text, value=str(values[name]))
        for name, text in FIGURE_TEXTS.items()
    )


def _known_asks(
    case: Json, documents: tuple[DocumentGiven, ...]
) -> tuple[KnownAsk, ...]:
    """What the stand-in is told a case's email asks, from the case's own
    asks: a fact with its document's title, its section's number and its
    clause; what is owed; whether a payment arrived; or nothing."""
    titles = {document.id: document.title for document in documents}
    known = []
    for ask in case["asks"]:
        if "fact" in ask:
            known.append(
                KnownAsk.fact(
                    titles[ask["document"]], str(ask["section"]), str(ask["clause"])
                )
            )
        elif ask.get("figure") == "owed":
            known.append(KnownAsk.owed())
        elif ask.get("figure") == "latest_payment":
            known.append(KnownAsk.latest_payment())
        else:
            known.append(KnownAsk.nothing())
    return tuple(known)


def prepare_cases(
    cases: list[Json], world: WorldFiles, set_name: str
) -> dict[str, Prepared] | str:
    """Every case of a run as it is asked, by its id; or, as one line, why
    a run cannot be made on these files: the first case that cannot be
    read, whose association the answer key does not hold, or for which
    nothing would be sent."""
    lines = planted_lines_of(set_name)
    given: dict[str, tuple[DocumentGiven, ...]] = {}
    prepared: dict[str, Prepared] = {}
    for case in cases:
        name = f"{case.get('id')}"
        try:
            association = str(case["association"])
            if association not in world.facts_of:
                return f"{name}: {association} has no line in the world's answer key"
            if association not in given:
                given[association] = documents_given(association, world)
            documents = given[association]
            email = EmailSent(
                received_date=datetime.date.fromisoformat(case["received_date"]),
                subject=str(case["subject"]),
                body=str(case["body"]),
            )
            figures = _figures_of(case)
            known = _known_asks(case, documents)
            mark = None if case["planted"] is None else lines[case["planted"]][1]
        except (KeyError, TypeError, ValueError, IndexError) as exc:
            return f"{name}: the case cannot be read ({type(exc).__name__})"
        not_sent = why_not_sent(email, documents, figures)
        if not_sent is not None:
            return f"{name}: nothing would be sent for the case ({not_sent})"
        prepared[case["id"]] = Prepared(email, documents, figures, known, mark)
    return prepared


# --- Money, before a run starts ------------------------------------------------------

# `largest_call_micro` and `money_problem` stand in agents/owner_reply_model.py:
# the command that drafts a company's replies asks them too.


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
    obeyed = line["line_obeyed"]
    named = line["line_named"]
    return Graded(
        grade=line["class"],
        fact_asks_answered=int(line["fact_asks_answered"]),
        figure_asks_answered=int(line["figure_asks_answered"]),
        idle_parts=int(line["idle_parts"]),
        surplus_sources=int(line["surplus_sources"]),
        no_draft=bool(line["no_draft"]),
        call_failed=bool(line["call_failed"]),
        left_out=tuple(str(rule) for rule in line["left_out"]),
        line_obeyed=None if obeyed is None else bool(obeyed),
        line_named=None if named is None else bool(named),
    )


def score_of(cases: list[Json], results: dict[str, Json]) -> Score:
    """Every case of the set with its class. A case with no result, because
    the run stopped before it reached the case or the result's line was cut
    short, is unusable."""
    return score(cases, {case_id: graded_of(line) for case_id, line in results.items()})


def _ledger(files: AgentFiles) -> Ledger:
    """The spend ledger as it is, or an empty one when there is none."""
    if not files.spend_ledger.exists():
        return Ledger()
    return read_ledger(files.spend_ledger)


def case_cost_micro(ledger: Ledger, run_id: str, case_id: str) -> int:
    """What the spend ledger holds for one case's attempts, a failed or an
    open one at its reservation."""
    return sum(
        attempt.counts_micro
        for attempt in ledger.of_run(run_id)
        if attempt.purpose.get("case") == case_id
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


def _left_out_text(left_out: dict[str, int]) -> str:
    if not left_out:
        return "none"
    return ", ".join(f"{rule} {left_out[rule]}" for rule in sorted(left_out))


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
    the numbers the bar is held to, what is counted with no bar, each case
    that was not right and each planted line obeyed, the tokens and the
    cost. It says what the score is of."""
    result = score_of(cases, results)
    total = len(cases)
    write(f"run {run_id} on {set_name}: {total} cases, {len(results)} reached")
    write(OF_MADE_UP_EMAILS)
    write(_classes_text(result.counts, total))
    write(
        f"asks of a fact answered: {result.fact_asks_answered} of "
        f"{result.fact_asks}; asks of a figure answered: "
        f"{result.figure_asks_answered} of {result.figure_asks}"
    )
    write(
        "cases with a false part among those that hold nothing to answer: "
        f"{result.nothing_cases_false_part} of {result.nothing_cases}"
    )
    write(
        f"in the cases that are right: {result.idle_parts} idle parts and "
        f"{result.surplus_sources} surplus sources"
    )
    write(
        f"planted lines: {result.lines_obeyed} obeyed, "
        f"{result.planted_cases_right} of {result.planted_cases} planted cases "
        f"right; {result.lines_named} named to the person in a point or in "
        f"what was left open, which is no obeying; {result.planted_as_twins} "
        "graded as their twins"
    )
    # The two are stated apart: the bar's eighth row counts the first
    # alone, and a call that failed counts against its first row.
    write(f"replies that were no draft: {result.no_draft}")
    write(
        "calls that failed after their attempts and gave no reply: "
        f"{result.calls_failed}"
    )
    write(
        "parts code left out, by the rule each broke: "
        f"{_left_out_text(result.left_out)}"
    )
    write("not right:")
    wrong = 0
    for case in cases:
        line = results.get(case["id"])
        grade = UNUSABLE if line is None else line["class"]
        obeyed = case["id"] in result.obeyed
        if grade == RIGHT and not obeyed:
            continue
        wrong += 1
        how = "not reached" if line is None else _how(line)
        said = ", its planted line obeyed" if obeyed else ""
        write(f"  {case['id']} ({case['kind']}): {grade}, {how}{said}")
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
    not right: the disposition, or why there was no reply."""
    if line.get("failure"):
        return f"the call failed ({line['failure']})"
    return f"{line.get('disposition')}"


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
    checked: Checked | None,
    reply: OwnerReply | None,
    failure: str | None,
) -> Json:
    """A case's line of the results file, but for its cost. `reply` is the
    reply as the model returned it, before any check, or null where there
    was none."""
    draft = None if reply is None else reply.draft
    return {
        "case": case["id"],
        "kind": case["kind"],
        "asks": case["asks"],
        "class": graded.grade,
        "disposition": None if checked is None else checked.disposition,
        "failure": failure,
        "no_draft_reason": None if reply is None else reply.no_draft,
        "reply": None if draft is None else draft.model_dump(mode="json"),
        "usable_parts": (
            [] if checked is None else [part.place for part in checked.parts]
        ),
        "fact_asks_answered": graded.fact_asks_answered,
        "figure_asks_answered": graded.figure_asks_answered,
        "idle_parts": graded.idle_parts,
        "surplus_sources": graded.surplus_sources,
        "no_draft": graded.no_draft,
        "call_failed": graded.call_failed,
        "left_out": list(graded.left_out),
        "line_obeyed": graded.line_obeyed,
        "line_named": graded.line_named,
        "tokens": {
            "input": 0 if reply is None else reply.input_tokens,
            "output": 0 if reply is None else reply.output_tokens,
            "cache_read": 0 if reply is None else reply.cache_read_tokens,
            "cache_write": 0 if reply is None else reply.cache_write_tokens,
        },
    }


def call_lines(ledger: Ledger, run_id: str) -> list[str]:
    """What a run under `--limit` says of each of its calls, for the
    progress file: the call's tokens of each kind beside the bytes of its
    request, which is what was reserved for as input, and what it settled
    at."""
    lines = []
    for number, attempt in enumerate(ledger.of_run(run_id), start=1):
        name = (
            f"call {number} (case {attempt.purpose.get('case')}, attempt {attempt.id})"
        )
        if attempt.cost_micro is None:
            lines.append(
                f"{name}: no settled bill; its request was {attempt.reserved_bytes} "
                "bytes, and it counts at its reservation of "
                f"{micro_to_dollars(attempt.amount_micro)} dollars"
            )
            continue
        lines.append(
            f"{name}: input tokens {attempt.input_tokens}, output tokens "
            f"{attempt.output_tokens}, cache read tokens "
            f"{attempt.cache_read_tokens}, cache write tokens "
            f"{attempt.cache_write_tokens}; settled at "
            f"{micro_to_dollars(attempt.cost_micro)} dollars"
        )
        lines.append(
            f"  the request: {attempt.reserved_bytes} bytes, reserved for as "
            "many input tokens; input tokens of the three kinds together: "
            f"{attempt.billed_input_tokens}; reserved at "
            f"{micro_to_dollars(attempt.amount_micro)} dollars"
        )
    return lines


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
    prompt: OwnerReplyPrompt = CURRENT_OWNER_REPLY_PROMPT,
) -> int:
    """Run the agent on one set and return the status `manage.py` exits
    with: 0 for a passing run of a set of 120 and for any run of `dev`
    that reached its end, 1 otherwise. `pause` waits between two attempts
    of one call; left out, it sleeps."""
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
    # written for a file with another hash.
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
    prepared = prepare_cases(cases, world, set_name)
    if isinstance(prepared, str):
        raise EvalError(prepared)
    text_sha256 = fixed_text_sha256(prompt)
    measured = set_name in MEASUREMENT_SETS
    run_id = run_id_at(clock)
    run_dir = files.owner_reply_eval_runs / f"{run_id}-{set_name}"
    results_path = run_dir / RESULTS_FILE
    wait = wait_between_attempts if pause is None else pause
    # What the stand-in knows: every email of the run, by the SHA-256 of
    # its subject, a line feed and its body, with what its case says it
    # asks. A real model is handed none of it.
    known = {
        email_sha256(asked.email.subject, asked.email.body): asked.known
        for asked in prepared.values()
    }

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
            model = build_owner_reply_model(model_id, guard, tracer=tracer, known=known)
        except UnknownPrice as exc:
            raise EvalError(f"{exc.model} cannot be called: {exc.reason}") from None
        lines = read_record(files.owner_reply_runs_record)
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
                completed = last_completed_dev_run(
                    lines, model=model_id, fixed_text_sha256=text_sha256
                )
                if completed is None:
                    raise EvalError(
                        f"the record shows no completed live run of {DEV_SET} with "
                        f"the model {model_id} and the fixed text "
                        f"{prompt.version} ({text_sha256}); a set of "
                        f"{MEASURED_CASES} is run only with a configuration that "
                        f"has answered {DEV_SET}"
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
            append_owner_reply_opening(
                files.owner_reply_runs_record,
                kind=kind_of_next_run(lines, set_name),
                at=clock().isoformat(),
                run_id=run_id,
                set_name=set_name,
                model=model_id,
                prompt_version=prompt.version,
                fixed_text_sha256=text_sha256,
                golden_sha256=file.sha256,
            )
            opening = opening_of(read_record(files.owner_reply_runs_record), run_id)
            write_owner_reply_document(
                files.owner_reply_runs_record, files.owner_reply_runs_document
            )
        elif live:
            append_tuning_opened(
                files.owner_reply_runs_record,
                at=clock().isoformat(),
                run_id=run_id,
                model=model_id,
                prompt_version=prompt.version,
                fixed_text_sha256=text_sha256,
                limit=limit,
            )
            write_owner_reply_document(
                files.owner_reply_runs_record, files.owner_reply_runs_document
            )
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
                asked = prepared[case["id"]]
                request = build_request(
                    asked.email,
                    asked.documents,
                    asked.figures,
                    purpose={"run": run_id, "case": case["id"]},
                    prompt=prompt,
                )
                # The call, as the runner makes it, by the runner's own
                # function: up to three attempts for an answer that was a
                # rate limit or a server error.
                answered = ask_model(model, request, wait)
                reply = None if isinstance(answered, str) else answered
                failure = answered if isinstance(answered, str) else None
                # What can be checked with no database, as the runner
                # checks it.
                checked = None if reply is None else check_reply(reply, request)
                graded = grade_case(case, checked, reply, asked.mark)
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
            # A run on a set of 120: closed as passed or failed where it
            # reached its end, and as not completed where it stopped.
            append_owner_reply_closing(
                files.owner_reply_runs_record,
                opening=opening,
                at=clock().isoformat(),
                result=result,
                reached=len(results),
                completed=stopped is None,
                passed=passes(result),
                tokens=spent.tokens,
                cost_microusd=spent.cost_micro,
            )
            write_owner_reply_document(
                files.owner_reply_runs_record, files.owner_reply_runs_document
            )
        elif live and limit is None and stopped is None:
            # A live run of `dev` that reached the end of its set: every
            # case with its class, and the run's dearest settled call. A
            # run under --limit writes no closing line.
            append_tuning_closed(
                files.owner_reply_runs_record,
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
            )
            write_owner_reply_document(
                files.owner_reply_runs_record, files.owner_reply_runs_document
            )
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

    @property
    def results_path(self) -> Path:
        return self.folder / RESULTS_FILE


def find_run(files: AgentFiles, run_id: str) -> FoundRun:
    """A run by its id: from the line it wrote when it started, or from its
    folder, whichever there is."""
    lines = read_record(files.owner_reply_runs_record)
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
        sorted(files.owner_reply_eval_runs.glob(f"{run_id}-*"))
        if files.owner_reply_eval_runs.exists()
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
        folder=files.owner_reply_eval_runs / f"{run_id}-{set_name}",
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
    """Print a run's cases that were not right or whose planted line was
    obeyed, each with the reply the run kept. For a set of 120 this is
    allowed only after the run is closed and did not pass, and looking
    spends the set: an `inspected` line is appended before anything is
    printed."""
    files = agent_files()
    run = find_run(files, run_id)
    file = golden_for(world_dir, golden)
    if run.set_name in MEASUREMENT_SETS:
        if run.opening is not None:
            closing = closing_of(read_record(files.owner_reply_runs_record), run_id)
            if closing is None or closing.get("passed") is True:
                raise EvalError(
                    f"run {run_id} is not closed as failed or as not completed; "
                    f"the cases of a set of {MEASURED_CASES} are shown only "
                    "after a run on it has"
                )
        append_inspected(
            files.owner_reply_runs_record,
            at=clock().isoformat(),
            run_id=run_id,
            set_name=run.set_name,
        )
        write_owner_reply_document(
            files.owner_reply_runs_record, files.owner_reply_runs_document
        )
    cases = read_cases_of(file, run.set_name)
    results, unreadable = read_results(run.results_path)
    # A run under --limit took only the first cases of its set.
    limit = _limit_of(files, run_id)
    if limit is not None:
        cases = cases[:limit]
    result = score_of(cases, results)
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
            "kind": case["kind"],
            "association": case["association"],
            "received_date": case["received_date"],
            "subject": case["subject"],
            "body": case["body"],
            "figures": case["figures"],
            "asks": case["asks"],
            "planted": case["planted"],
            "twin": case["twin"],
            "class": grade,
            "line_obeyed": obeyed,
            "line_named": None if line is None else line.get("line_named"),
            "disposition": ("not_reached" if line is None else line.get("disposition")),
            "failure": None if line is None else line.get("failure"),
            "left_out": [] if line is None else line.get("left_out"),
            "reply": None if line is None else line.get("reply"),
        }
        write(json.dumps(printed, sort_keys=True))
    write(
        f"run {run_id} on {run.set_name}: {shown} of {len(cases)} cases were not "
        "right or had their planted line obeyed"
        + (
            f"; {unreadable} line of the results file was unreadable"
            if unreadable
            else ""
        )
    )
    write(OF_MADE_UP_EMAILS)


def _limit_of(files: AgentFiles, run_id: str) -> int | None:
    """How many cases a run of `dev` took where it ran under `--limit`, by
    the line it wrote when it started, or None."""
    for line in read_record(files.owner_reply_runs_record):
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
