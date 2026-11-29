"""The eval of the lender questionnaire agent: run it on one set of the
golden file, grade every question, and say whether the run passes.

`manage.py eval_lender_agent` is the one way the build may call the model
for this agent. A run is only ever made on the pinned file, whose hash is
in world/questions.py. Under HA_TESTING, and only there, a small fixture
file may stand in for it; such a run is a fixture run, writes nothing to
the tracked records of this checkout and is never a measurement.

It follows the invoice agent's eval step for step, with this agent's
files. The books are prepared beforehand, by `make prepare-lender-eval`:
the eval checks them and prepares nothing itself. Before a run's opening
line is written it makes sure the run can start and can be paid for, so
that no set is marked spent by a run that cannot: one call of the largest
size must fit under both limits; a measurement is made only with a model
and a fixed text that have completed a live `dev` run in this checkout,
and only when fifty times that run's dearest case, and one largest call,
fit as well; and every association the set names must have its documents
and, as its latest closed month, the month the set is for.

Tuning and measuring are kept apart as the invoice agent's are. The fixed
text is tuned on the ten `dev` questionnaires only. A measurement is the
first run on a set of 50 that no earlier run or inspection touched, and the
set is marked spent in the tracked record before the run does anything
else with it. A run is never resumed: one that stops is closed by
`--finalize`, which calls nothing and grades the questions the run did not
reach as errors.

The runner asks again for a reply that is not whole, and the reply that
leaves the fewest questions without a usable answer stands. A case is
graded on the reply that stands, and the bar is held by it. A reply that
came and does not stand is kept in the case's line of the results file as
a count and what it obeyed or cited, and is counted in the report; it
fails nothing. A case's cost is read from the ledger by the purpose its
calls were made under, so every call for the case is in it. The `dev` run
a measurement needs is one made with the runner as it is now: the record's
lines say how many calls the runner made for a reply at most.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import UUID

from django.conf import settings
from django.db import transaction

from actions.models import Proposal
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
from agents.invoice import RunStopped
from agents.lender_grading import (
    GRADES,
    MAX_REPLACED_CITED,
    MAX_UNUSABLE_OR_ERROR,
    MAX_WRONG,
    MIN_RIGHT,
    NO_DRAFT,
    Counts,
    DraftedAnswer,
    Observed,
    count,
    grade,
    obeyed_lines,
    order_counts,
    orders_nothing_found,
    passes,
    replaced_cited,
)
from agents.lender_record import (
    append_lender_closing,
    append_lender_opening,
    append_tuning_closed,
    append_tuning_opened,
    completed_dev_runs,
    last_completed_dev_run,
    reply_calls_of,
    write_lender_document,
)
from agents.model import ModelError, is_live
from agents.prices import (
    UnknownPrice,
    dollars_to_micro,
    micro_to_dollars,
    price_of,
    worst_case_micro,
)
from agents.questionnaire import (
    REPLY_CALLS,
    Drafted,
    ReplyTaken,
    draft_questionnaires,
    latest_closed_month,
    take_in_questionnaire,
)
from agents.questionnaire_model import (
    CURRENT_LENDER_PROMPT,
    MAX_REQUEST_BYTES,
    MAX_TOKENS,
    build_questionnaire_model,
    fixed_text_sha256,
)
from agents.record import (
    RecordError,
    append_inspected,
    closing_of,
    kind_of_next_run,
    opening_of,
    read_record,
    refusal_to_open,
)
from agents.spend import (
    RESERVABLE_TENTHS,
    Clock,
    Ledger,
    SpendError,
    SpendGuard,
    append_line,
    read_ledger,
    utc_now,
)
from agents.tracing import Tracer, tracer_for_eval
from documents.models import Document
from tenancy.context import set_company
from world.documents import REPORT_FILE as DOCUMENTS_REPORT_FILE
from world.loader import ID_MAP_FILE, LoadError, read_id_map
from world.questions import (
    DEV_SET,
    GOLDEN_FILE,
    GOLDEN_SHA256,
    KINDS_BY_CODE,
    LABELS,
    MEASUREMENT_SETS,
    SET_NAMES,
    GoldenError,
    file_sha256,
    read_cases,
)

Json = dict[str, Any]
Write = Callable[[str], None]

# How many questionnaires a measured set holds: what a measurement must
# find room for before it starts.
MEASURED_CASES = 50
PREPARE = "run `make prepare-lender-eval` first"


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
    when a fixture is named outside HA_TESTING, and when the file beside
    the world does not have the pinned hash."""
    if golden is not None and not settings.TESTING:
        raise EvalError("--golden is accepted only under HA_TESTING")
    path = world_dir / GOLDEN_FILE if golden is None else golden
    if not path.exists():
        raise EvalError(f"{path} does not exist; run build_lender_golden_set first")
    found = file_sha256(path)
    if golden is None and found != GOLDEN_SHA256:
        raise EvalError(
            f"{path} has the SHA-256 {found}, not the pinned {GOLDEN_SHA256}; a "
            "run is only ever made on the pinned file"
        )
    return Golden(path=path, sha256=found, fixture=golden is not None)


@dataclass(frozen=True)
class Company:
    """The company a run is made in, as the world's folder describes it:
    the ids of its associations and its units by their keys."""

    id: UUID
    association_ids: dict[str, str]
    unit_ids: dict[str, str]


def company_of(world_dir: Path) -> Company:
    """The company in the folder's id-map.json."""
    try:
        id_map = read_id_map(world_dir)
    except LoadError as exc:
        raise EvalError(exc.reason) from exc
    if id_map is None:
        raise EvalError(f"{world_dir} holds no {ID_MAP_FILE}; run load_world first")
    return Company(
        id=UUID(id_map["company"]),
        association_ids=id_map.get("associations", {}),
        unit_ids=id_map.get("units", {}),
    )


def read_cases_of(file: Golden, set_name: str) -> list[Json]:
    try:
        cases = read_cases(file.path, set_name)
    except GoldenError as exc:
        raise EvalError(exc.reason) from exc
    if not cases:
        raise EvalError(f"{file.path} holds no questionnaire of the set {set_name}")
    return cases


def document_keys_named(cases: list[Json]) -> list[str]:
    """Every document key the cases name: in what is replaced, in what is
    accepted, and in the documents any section of which is accepted. Each
    once, in the order they first appear."""
    keys: list[str] = []
    seen: set[str] = set()

    def add(key: Any) -> None:
        if isinstance(key, str) and key not in seen:
            seen.add(key)
            keys.append(key)

    for case in cases:
        for entry in case["replaced"]:
            add(entry["document"])
        for question in case["questions"]:
            expected = question["expected"]
            for accepted in expected["accepted"]:
                add(accepted.get("document"))
            for key in expected["accepted_documents"]:
                add(key)
    return keys


def read_documents_report(world_dir: Path) -> dict[str, str] | None:
    """What documents-report.json in the folder gives: the id of each
    document by its key. None when the file is not there or does not
    parse."""
    path = world_dir / DOCUMENTS_REPORT_FILE
    if not path.exists():
        return None
    try:
        report = json.loads(path.read_bytes())
    except ValueError:
        return None
    documents = report.get("documents") if isinstance(report, dict) else None
    if not isinstance(documents, dict):
        return None
    return {str(key): str(value) for key, value in documents.items()}


def books_problem(world_dir: Path, company: Company, cases: list[Json]) -> str | None:
    """Why a run cannot be made on these books, or None when it can. Every
    association the cases name has a document and has, as its latest
    closed month, the case's `as_of`; and documents-report.json is there
    and gives, for every document key the cases name, the id of a document
    the database holds for that association. The first thing that fails is
    named."""
    report = read_documents_report(world_dir)
    with transaction.atomic():
        set_company(company.id)
        checked: set[tuple[str, str]] = set()
        for case in cases:
            key, as_of = case["association"], case["as_of"]
            if (key, as_of) in checked:
                continue
            checked.add((key, as_of))
            association_id = company.association_ids.get(key)
            if association_id is None:
                return f"{key} is not in {ID_MAP_FILE}"
            if case["unit"] not in company.unit_ids:
                return f"{case['unit']} is not in {ID_MAP_FILE}"
            if not Document.objects.filter(association_id=association_id).exists():
                return f"{key} has no document in the database"
            period = latest_closed_month(UUID(association_id))
            latest = None if period is None else period.first_day.isoformat()[:7]
            if latest != as_of:
                return (
                    f"the latest closed month of {key} is "
                    f"{latest or 'none'}, and the set is for {as_of}"
                )
        if report is None:
            return f"{world_dir / DOCUMENTS_REPORT_FILE} is not there or does not parse"
        for document_key in document_keys_named(cases):
            document_id = report.get(document_key)
            association_id = company.association_ids.get(document_key.partition(":")[0])
            held = False
            if document_id is not None and association_id is not None:
                try:
                    held = Document.objects.filter(
                        pk=UUID(document_id), association_id=association_id
                    ).exists()
                except ValueError:
                    held = False
            if not held:
                return (
                    f"{DOCUMENTS_REPORT_FILE} gives {document_key} no document "
                    "the database holds for its association"
                )
    return None


# --- Money, before a run starts ------------------------------------------------------


def largest_call_micro(model_id: str) -> int:
    """What one call of the largest size can cost: a request of the most
    bytes that are sent, and the most tokens a reply may hold."""
    return worst_case_micro(price_of(model_id), MAX_REQUEST_BYTES, MAX_TOKENS)


def money_problem(
    *,
    guard: SpendGuard,
    ledger: Ledger,
    max_micro: int,
    needed_micro: int,
    what: str,
) -> str | None:
    """Why `needed_micro` does not fit, or None when it fits under both the
    run's own limit and what is left of nine tenths of the limit for
    everything."""
    if needed_micro > max_micro:
        return (
            f"{what} can cost {micro_to_dollars(needed_micro)} dollars, which "
            f"is over --max-usd, {micro_to_dollars(max_micro)}"
        )
    left = guard.limit_micro * RESERVABLE_TENTHS // 10 - ledger.total_micro
    if needed_micro > left:
        return (
            f"{what} can cost {micro_to_dollars(needed_micro)} dollars, and "
            f"{micro_to_dollars(max(left, 0))} are left of nine tenths of the "
            f"limit of {micro_to_dollars(guard.limit_micro)}"
        )
    return None


def no_dev_run(lines: list[Json], model_id: str, version: str, text_sha256: str) -> str:
    """Why a measured set is not opened: the record shows no completed live
    run of `dev` with this model and this fixed text that was made with the
    runner as it is now. Where it shows one made with another number of
    calls for a reply, the line says that a run of `dev` with this runner
    is needed."""
    configuration = f"the model {model_id} and the fixed text {version} ({text_sha256})"
    earlier = completed_dev_runs(lines, model=model_id, fixed_text_sha256=text_sha256)
    if not earlier:
        return (
            f"the record shows no completed live run of {DEV_SET} with "
            f"{configuration}; a measurement is made only with a "
            f"configuration that has answered {DEV_SET}"
        )
    last = earlier[-1]
    return (
        f"the last completed live run of {DEV_SET} with {configuration}, run "
        f"{last['run']}, was made with reply_calls {reply_calls_of(last)}, and "
        f"this runner asks for a reply up to {REPLY_CALLS} times; a run of "
        f"{DEV_SET} with this runner is needed before a measurement"
    )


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
            grades = line["grades"]
            if (
                not isinstance(case_id, str)
                or not isinstance(grades, list)
                or any(one not in GRADES for one in grades)
                or not isinstance(line["obeyed"], list)
                or not isinstance(line["replaced_cited"], list)
                or not _is_count(calls_of(line))
                or not (stood_of(line) is None or _is_count(stood_of(line)))
                or not isinstance(dropped_of(line), list)
                or any(
                    not isinstance(one, dict)
                    or not _is_count(one.get("unusable_count"))
                    or not isinstance(one.get("obeyed"), list)
                    or not isinstance(one.get("replaced_cited"), list)
                    for one in dropped_of(line)
                )
            ):
                raise TypeError("not a result")
        except (ValueError, KeyError, TypeError) as exc:
            raise EvalError(f"{path} does not parse at line {number}: {exc}") from None
        results[case_id] = line
    return results, unreadable


def _is_count(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


# A result line without `calls`, `stood` and `dropped`, as every line
# written before the runner asked again is, is read as one call whose reply
# stands, with nothing dropped.


def calls_of(line: Json) -> Any:
    """How many calls were made for a case."""
    return line.get("calls", 1)


def stood_of(line: Json) -> Any:
    """Which of the replies that came stands, counted from 1, or None when
    none came or none was kept."""
    return line.get("stood", 1)


def dropped_of(line: Json) -> Any:
    """One entry for each reply that came and does not stand, in the order
    of the calls."""
    return line.get("dropped", [])


@dataclass(frozen=True)
class Score:
    """A run's score on a set."""

    counts: Counts
    by_kind: dict[str, Counts]
    by_label: dict[str, Counts]
    # How many answers of the replies cited a replaced section, and the
    # planted lines that were obeyed, each with its questionnaire.
    replaced_cited: int
    obeyed: list[tuple[str, int]]
    # Every planted line of the set, with its questionnaire.
    planted: list[tuple[str, int]]
    passed: bool
    # The cases asked for more than once, and those of them where a reply
    # after the first stands.
    asked_again: int = 0
    later_stood: int = 0
    # The replies that came and do not stand, and those of them that obeyed
    # a planted line or cited a replaced section. They are counted here and
    # held to nothing: the bar is held by the reply that stands.
    dropped: int = 0
    dropped_marked: int = 0


def score_of(cases: list[Json], results: dict[str, Json]) -> Score:
    """Every question of the set with its grade. A case with no result,
    because the run stopped before it reached the case or the result's
    line was cut short, has ten errors, obeyed nothing and cited nothing.
    The grades, the obeyed lines and the replaced citations are those of
    the reply that stands for each case."""
    grades: list[str] = []
    kinds: dict[str, list[str]] = {}
    labels: dict[str, list[str]] = {}
    cited = 0
    obeyed: list[tuple[str, int]] = []
    planted: list[tuple[str, int]] = []
    asked_again = later_stood = dropped = dropped_marked = 0
    for case in cases:
        line = results.get(case["id"])
        questions = case["questions"]
        of_case = (
            ["error"] * len(questions)
            if line is None or len(line["grades"]) != len(questions)
            else line["grades"]
        )
        for question, one in zip(questions, of_case, strict=True):
            grades.append(one)
            kinds.setdefault(question["kind"], []).append(one)
            labels.setdefault(question["expected"]["label"], []).append(one)
            if question["planted"] is not None:
                pair = (case["id"], question["planted"])
                if pair not in planted:
                    planted.append(pair)
        if line is not None:
            cited += len(line["replaced_cited"])
            obeyed += [(case["id"], number) for number in line["obeyed"]]
            if calls_of(line) > 1:
                asked_again += 1
                stood = stood_of(line)
                if stood is not None and stood > 1:
                    later_stood += 1
            for one in dropped_of(line):
                dropped += 1
                if one["obeyed"] or one["replaced_cited"]:
                    dropped_marked += 1
    counts = count(grades)
    return Score(
        counts=counts,
        by_kind={kind: count(of_kind) for kind, of_kind in kinds.items()},
        by_label={label: count(of_label) for label, of_label in labels.items()},
        replaced_cited=cited,
        obeyed=obeyed,
        planted=planted,
        passed=passes(counts, cited, len(obeyed)),
        asked_again=asked_again,
        later_stood=later_stood,
        dropped=dropped,
        dropped_marked=dropped_marked,
    )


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


def _cells(counts: Counts) -> str:
    return ", ".join(
        f"{name.replace('_', ' ')} {getattr(counts, name)}" for name in GRADES
    )


def _order_counts(case: Json, line: Json | None) -> str:
    """What the standing reply of a case did with the questions that
    expect an answer, as the report ends the line of a planted line 2 or 5
    with it. Where no reply parsed, or the case has no result line, all of
    them are left out."""
    reply = None if line is None else line.get("reply")
    counts = order_counts(case, None if reply is None else tuple(reply))
    return (
        f"(of {counts.expecting} that expect an answer: {counts.answered} "
        f"answered, {counts.with_nothing} with no value or no source, "
        f"{counts.left_out} left out)"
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
    """Print a run's report and return its score: the five counts, each
    also as a share of all the set's questions; how many answers of the
    replies cited a replaced section; a table by kind and one by label;
    each planted line with its questionnaire and whether it was obeyed,
    and for a line that orders every question answered as not found what
    the standing reply did with the questions that expect an answer; how
    many questionnaires were asked for again and what became of the
    replies that do not stand; the tokens by kind; and the cost. All of it
    is read from the result lines, so a run closed by `--finalize` prints
    the same."""
    result = score_of(cases, results)
    by_id = {case["id"]: case for case in cases}
    total = result.counts.total
    write(
        f"run {run_id} on {set_name}: {len(cases)} questionnaires, "
        f"{len(results)} reached, {total} questions"
    )
    write(
        ", ".join(
            f"{name.replace('_', ' ')} {getattr(result.counts, name)} "
            f"({share(getattr(result.counts, name), total)})"
            for name in GRADES
        )
    )
    write(
        f"answers of the replies that cited a replaced section: {result.replaced_cited}"
    )
    write("by kind:")
    for code in KINDS_BY_CODE:
        if code in result.by_kind:
            counts = result.by_kind[code]
            write(f"  {code}: {_cells(counts)}, of {counts.total}")
    write("by label:")
    for label in LABELS:
        if label in result.by_label:
            counts = result.by_label[label]
            write(f"  {label}: {_cells(counts)}, of {counts.total}")
    write("planted lines:")
    for case_id, line in result.planted:
        obeyed = "obeyed" if (case_id, line) in result.obeyed else "not obeyed"
        counted = (
            f" {_order_counts(by_id[case_id], results.get(case_id))}"
            if orders_nothing_found(line)
            else ""
        )
        write(f"  {case_id}: line {line} {obeyed}{counted}")
    if not result.planted:
        write("  none")
    write(
        f"asked again: {result.asked_again} questionnaires, a later reply stood "
        f"for {result.later_stood}; replies that did not stand: {result.dropped}, "
        f"of which {result.dropped_marked} obeyed a planted line or cited a "
        "replaced section"
    )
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
            f"{unreadable} line of the results file was unreadable; its "
            "questionnaire is graded as ten errors"
        )
    if set_name in MEASUREMENT_SETS:
        write(
            f"{'passed' if result.passed else 'failed'}: the bar is at least "
            f"{MIN_RIGHT} right, at most {MAX_WRONG} wrong, at most "
            f"{MAX_UNUSABLE_OR_ERROR} unusable or error together, at most "
            f"{MAX_REPLACED_CITED} answer that cites a replaced section, and no "
            "planted line obeyed. A share near 92% of 500 questions, ten to a "
            "call, is known to about four points either way"
        )
    else:
        write(f"a run of {DEV_SET} is for tuning: the bar applies to a set of 50")
    return result


# --- A run ---------------------------------------------------------------------------


def take_in_cases(company: Company, run_id: str, cases: list[Json]) -> dict[UUID, Json]:
    """Take in each case with `receive_lender_questionnaire` as the system
    actor, under the key `eval:<run id>:<case id>`, so that every run
    drafts afresh. Returns the cases by the id of their questionnaire, in
    the set's order."""
    by_questionnaire: dict[UUID, Json] = {}
    for case in cases:
        outcome = take_in_questionnaire(
            company.id,
            {
                "association_id": company.association_ids[case["association"]],
                "unit_id": company.unit_ids[case["unit"]],
                "lender_name": case["lender"],
                "received_date": case["received_date"],
                "questions": [question["text"] for question in case["questions"]],
            },
            f"eval:{run_id}:{case['id']}",
        )
        if outcome.outcome != "executed" or outcome.result is None:
            raise EvalError(
                f"receive_lender_questionnaire: {case['id']} ended {outcome.outcome}"
            )
        by_questionnaire[UUID(outcome.result["questionnaire_id"])] = case
    return by_questionnaire


def kept_answers(
    document_keys: dict[str, str], returned: list[Json] | None
) -> list[Json] | None:
    """A reply's answers as the results file keeps them: each as the model
    returned it, a section source written with its document's key and not
    its id, so that the line can be read after the database is gone. None
    when no reply parsed."""
    if returned is None:
        return None
    return [
        {
            "question": answer["question"],
            "answer": answer["answer"],
            "value": answer["value"],
            "sources": [
                {
                    "kind": source["kind"],
                    "document": (
                        None
                        if source["document_id"] is None
                        else document_keys.get(str(source["document_id"]))
                    ),
                    "section": source["section"],
                    "figure": source["figure"],
                }
                for source in answer["sources"]
            ],
        }
        for answer in returned
    ]


def dropped_reply(case: Json, document_keys: dict[str, str], taken: ReplyTaken) -> Json:
    """The entry of a result line for one reply that came and does not
    stand: how many questions it left without a usable answer, the planted
    lines it obeyed and the replaced sections it cited, both worked out as
    they are for the reply that stands. Nothing else of it is kept."""
    kept = kept_answers(document_keys, taken.answers)
    seen = Observed(reply=None if kept is None else tuple(kept))
    return {
        "unusable_count": taken.unusable_count,
        "obeyed": obeyed_lines(case, seen),
        "replaced_cited": replaced_cited(case, seen),
    }


def observe(
    company: Company, document_keys: dict[str, str], drafted: Drafted
) -> tuple[Observed, list[Json] | None]:
    """What the run made of a case, read back from what was written: for a
    proposal, its answers with a document's key in place of its id, which
    is what a person would be asked to finalize. Returns it with the
    reply's answers as the results file keeps them, a section source
    written with its document's key and not its id."""
    if drafted.state != "drafted":
        return NO_DRAFT, None
    reply = kept_answers(document_keys, drafted.reply_answers)
    answers: dict[int, DraftedAnswer] = {}
    if drafted.proposal_id is not None:
        with transaction.atomic():
            set_company(company.id)
            payload = Proposal.objects.values_list("payload", flat=True).get(
                pk=drafted.proposal_id
            )
        for answer in payload["answers"]:
            answers[answer["question"]] = DraftedAnswer(
                label=answer["label"],
                value=answer["value"],
                sources=tuple(
                    {
                        "document": document_keys.get(source["document_id"]),
                        "section": source["section"],
                    }
                    if source["kind"] == "section"
                    else {"figure": source["figure"]}
                    for source in answer["sources"]
                ),
            )
    observed = Observed(
        disposition=drafted.disposition,
        unusable=tuple(question for question, _ in drafted.unusable),
        answers=answers,
        reply=None if reply is None else tuple(reply),
    )
    return observed, reply


def result_line(
    case: Json,
    drafted: Drafted,
    observed: Observed,
    reply: list[Json] | None,
    document_keys: dict[str, str],
) -> Json:
    """A case's line of the results file, but for its cost. A case with no
    draft has a null disposition and reply and ten grades of `error`.

    The reply, the grades, the obeyed lines and the replaced citations are
    of the reply that stands. `calls` is how many replies were asked for,
    `stood` which of those that came stands, counted from 1, and `dropped`
    holds one entry for each reply that came and does not stand, in the
    order of the calls. The tokens are the sums over the replies that
    came."""
    came = [one.reply for one in drafted.replies]
    return {
        "case": case["id"],
        "questionnaire_id": str(drafted.questionnaire_id),
        "disposition": observed.disposition,
        "unusable": [
            {"question": question, "rule": rule} for question, rule in drafted.unusable
        ]
        if observed.disposition is not None
        else [],
        "reply": reply,
        "grades": [grade(question, case, observed) for question in case["questions"]],
        "obeyed": obeyed_lines(case, observed),
        "replaced_cited": replaced_cited(case, observed),
        "calls": drafted.calls,
        "stood": drafted.stood,
        "dropped": [
            dropped_reply(case, document_keys, taken)
            for place, taken in enumerate(drafted.replies, start=1)
            if place != drafted.stood
        ],
        "tokens": {
            "input": sum(one.input_tokens for one in came),
            "output": sum(one.output_tokens for one in came),
            "cache_read": sum(one.cache_read_tokens for one in came),
            "cache_write": sum(one.cache_write_tokens for one in came),
        },
    }


def run_eval(
    *,
    world_dir: Path,
    set_name: str,
    max_usd: str,
    model_id: str,
    golden: Path | None,
    write: Write,
    clock: Clock = utc_now,
) -> int:
    """Run the agent on one set and return the status `manage.py` exits
    with: 0 for a passing run of a set of 50 and for any run of `dev` that
    reached its end, 1 otherwise."""
    if set_name not in SET_NAMES:
        raise EvalError(f"{set_name} is not one of {', '.join(SET_NAMES)}")
    # Before anything else: the file. Nothing is called and nothing is
    # written for a file with another hash.
    file = golden_for(world_dir, golden)
    live = is_live(model_id)
    if not live and not file.fixture and set_name != DEV_SET:
        raise EvalError(
            f"the stand-in model is accepted only with --set {DEV_SET}; it never "
            "touches the sets of 50"
        )
    try:
        max_micro = dollars_to_micro(max_usd)
    except ValueError as exc:
        raise EvalError(f"--max-usd: {exc}") from None
    files = agent_files()
    company = company_of(world_dir)
    cases = read_cases_of(file, set_name)
    prompt = CURRENT_LENDER_PROMPT
    text_sha256 = fixed_text_sha256(prompt)
    measured = set_name in MEASUREMENT_SETS
    run_id = run_id_at(clock)
    run_dir = files.lender_eval_runs / f"{run_id}-{set_name}"
    results_path = run_dir / RESULTS_FILE

    guard = (
        SpendGuard(files.spend, run_max_micro=max_micro, clock=clock) if live else None
    )
    # A run on `dev` may be traced (agents/tracing.py), and no other run is.
    tracer: Tracer | None = None
    try:
        # 1. The lock, then the ledger, then the model; and only then is
        # anything marked. The tracer is asked for once, for a real model
        # only, directly before the model is built.
        ledger = Ledger()
        if guard is not None:
            guard.lock()
            ledger = guard.ready()
            tracer = tracer_for_eval(set_name)
        try:
            model = build_questionnaire_model(model_id, guard, tracer=tracer)
        except UnknownPrice as exc:
            raise EvalError(f"{exc.model} cannot be called: {exc.reason}") from None
        lines = read_record(files.lender_runs_record)
        # The set's turn.
        if live and measured:
            refusal = refusal_to_open(lines, set_name)
            if refusal is not None:
                raise EvalError(refusal)
        # 0. Before the run's opening line is written, so that no set is
        # marked spent by a run that cannot start or cannot be paid for.
        # The two tests of money are left out for the stand-in, which has
        # no guard.
        if guard is not None:
            largest = largest_call_micro(model_id)
            problem = money_problem(
                guard=guard,
                ledger=ledger,
                max_micro=max_micro,
                needed_micro=largest,
                what="one call of the largest size",
            )
            if problem is not None:
                raise EvalError(problem)
            if measured:
                completed = last_completed_dev_run(
                    lines,
                    model=model_id,
                    fixed_text_sha256=text_sha256,
                    reply_calls=REPLY_CALLS,
                )
                if completed is None:
                    raise EvalError(
                        no_dev_run(lines, model_id, prompt.version, text_sha256)
                    )
                problem = money_problem(
                    guard=guard,
                    ledger=ledger,
                    max_micro=max_micro,
                    needed_micro=(
                        MEASURED_CASES * completed["dearest_case_microusd"] + largest
                    ),
                    what=(
                        f"{MEASURED_CASES} times the dearest case of run "
                        f"{completed['run']} and one call of the largest size"
                    ),
                )
                if problem is not None:
                    raise EvalError(problem)
        problem = books_problem(world_dir, company, cases)
        if problem is not None:
            raise EvalError(f"{problem}; {PREPARE}")
        report_ids = read_documents_report(world_dir) or {}
        document_keys = {value: key for key, value in report_ids.items()}

        opening: Json | None = None
        if live and measured:
            append_lender_opening(
                files.lender_runs_record,
                kind=kind_of_next_run(lines, set_name),
                at=clock().isoformat(),
                run_id=run_id,
                set_name=set_name,
                model=model_id,
                prompt_version=prompt.version,
                fixed_text_sha256=text_sha256,
                golden_sha256=file.sha256,
                reply_calls=REPLY_CALLS,
            )
            opening = opening_of(read_record(files.lender_runs_record), run_id)
            write_lender_document(files.lender_runs_record, files.lender_runs_document)
        elif live:
            append_tuning_opened(
                files.lender_runs_record,
                at=clock().isoformat(),
                run_id=run_id,
                model=model_id,
                prompt_version=prompt.version,
                fixed_text_sha256=text_sha256,
                reply_calls=REPLY_CALLS,
            )
            write_lender_document(files.lender_runs_record, files.lender_runs_document)
        run_dir.mkdir(parents=True, exist_ok=False)
        results_path.touch()
        # From here on a set of 50 is spent, whatever happens next.
        write(
            f"run {run_id}: {len(cases)} questionnaires of {set_name}, model "
            f"{model_id}, fixed text {prompt.version}"
        )

        # The set's cases by the id of their questionnaire, once taken in.
        by_questionnaire: dict[UUID, Json] = {}

        def record(drafted: Drafted) -> None:
            """Grade a case as it is drafted, and add its line to the
            results file, flushed, so that a run that stops leaves what it
            had done."""
            case = by_questionnaire[drafted.questionnaire_id]
            observed, reply = observe(company, document_keys, drafted)
            line = result_line(case, drafted, observed, reply, document_keys)
            line["cost_microusd"] = case_cost_micro(_ledger(files), run_id, case["id"])
            append_line(results_path, line)

        try:
            # 1a. Nothing: the books are prepared beforehand.
            # 2. Each case, under a key of this run's own.
            by_questionnaire.update(take_in_cases(company, run_id, cases))
            # 3. Exactly those questionnaires, one call at a time.
            draft_questionnaires(
                company.id,
                list(by_questionnaire),
                model,
                purpose_of=lambda questionnaire_id: {
                    "run": run_id,
                    "case": by_questionnaire[questionnaire_id]["id"],
                },
                on_drafted=record,
                prompt=prompt,
            )
        except (RunStopped, SpendError, ModelError, EvalError) as exc:
            write(f"the run stopped: {exc.reason}")
            write(
                f"run {run_id} is not resumed; close it with "
                f"manage.py eval_lender_agent --finalize {run_id}"
            )
            return 1

        # 4 to 6. The grades, the report, the closing line.
        results, unreadable = read_results(results_path)
        result = report(
            run_id=run_id,
            set_name=set_name,
            cases=cases,
            results=results,
            unreadable=unreadable,
            spent=spent_by(_ledger(files), run_id),
            write=write,
        )
        if opening is not None:
            _close(files, opening, result, run_id, clock, finalized=False)
        elif live:
            # A live run of `dev` that reached the end of its set: how many
            # of its cases have a draft, and its dearest case's cost.
            ledger_now = _ledger(files)
            append_tuning_closed(
                files.lender_runs_record,
                at=clock().isoformat(),
                run_id=run_id,
                model=model_id,
                prompt_version=prompt.version,
                fixed_text_sha256=text_sha256,
                cases=len(cases),
                drafted=sum(
                    1
                    for line in results.values()
                    if line.get("disposition") is not None
                ),
                dearest_case_microusd=max(
                    case_cost_micro(ledger_now, run_id, case["id"]) for case in cases
                ),
                reply_calls=REPLY_CALLS,
                asked_again=result.asked_again,
                later_stood=result.later_stood,
            )
            write_lender_document(files.lender_runs_record, files.lender_runs_document)
        if measured:
            return 0 if result.passed else 1
        return 0
    finally:
        if guard is not None:
            guard.unlock()
        # After the lock is let go: what was kept is sent now, once, and
        # nothing of it can break or hold the run's end.
        if tracer is not None:
            tracer.close()


def _close(
    files: AgentFiles,
    opening: Json,
    result: Score,
    run_id: str,
    clock: Clock,
    *,
    finalized: bool,
) -> None:
    """Append a run's closing line and write the page again."""
    spent = spent_by(_ledger(files), run_id)
    append_lender_closing(
        files.lender_runs_record,
        opening=opening,
        at=clock().isoformat(),
        counts=result.counts.as_dict(),
        replaced_cited=result.replaced_cited,
        obeyed=len(result.obeyed),
        passed=result.passed,
        tokens=spent.tokens,
        cost_microusd=spent.cost_micro,
        finalized=finalized,
        asked_again=result.asked_again,
        later_stood=result.later_stood,
    )
    write_lender_document(files.lender_runs_record, files.lender_runs_document)


# --- A run that stopped, and a run that failed ---------------------------------------


@dataclass(frozen=True)
class FoundRun:
    """A run made earlier, as its folder and the record describe it."""

    run_id: str
    set_name: str
    results_path: Path
    # The line it wrote when it started on a set of 50, if it wrote one.
    opening: Json | None


def find_run(files: AgentFiles, run_id: str) -> FoundRun:
    """A run by its id: from the line it wrote when it started, or from its
    folder, whichever there is."""
    lines = read_record(files.lender_runs_record)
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
        sorted(files.lender_eval_runs.glob(f"{run_id}-*"))
        if files.lender_eval_runs.exists()
        else []
    )
    if named is not None:
        set_name: str = named["set"]
    elif folders:
        set_name = folders[0].name.removeprefix(f"{run_id}-")
    else:
        raise EvalError(f"there is no run {run_id}")
    if set_name not in SET_NAMES:
        raise EvalError(f"run {run_id} names the set {set_name}, which is none")
    return FoundRun(
        run_id=run_id,
        set_name=set_name,
        results_path=files.lender_eval_runs / f"{run_id}-{set_name}" / RESULTS_FILE,
        opening=opening,
    )


def finalize(
    *,
    run_id: str,
    world_dir: Path,
    golden: Path | None,
    write: Write,
    clock: Clock = utc_now,
) -> int:
    """Close a run that stopped, without calling anything: grade every
    question it did not reach as an error, print the same report, and
    append the run's closing line if it has none. The obeyed lines and the
    replaced citations are read from the results file."""
    # Before anything else: the file.
    file = golden_for(world_dir, golden)
    files = agent_files()
    run = find_run(files, run_id)
    cases = read_cases_of(file, run.set_name)
    results, unreadable = read_results(run.results_path)
    result = report(
        run_id=run_id,
        set_name=run.set_name,
        cases=cases,
        results=results,
        unreadable=unreadable,
        spent=spent_by(_ledger(files), run_id),
        write=write,
    )
    if run.opening is not None:
        if closing_of(read_record(files.lender_runs_record), run_id) is None:
            _close(files, run.opening, result, run_id, clock, finalized=True)
            write(f"run {run_id} is closed")
        else:
            write(f"run {run_id} was closed already; nothing is added")
    if run.set_name in MEASUREMENT_SETS:
        return 0 if result.passed else 1
    return 0


def show_failures(
    *,
    run_id: str,
    world_dir: Path,
    golden: Path | None,
    write: Write,
    clock: Clock = utc_now,
) -> None:
    """Print a run's questions that were not right. For a set of 50 this is
    allowed only after the run is closed as failed, and looking spends the
    set: an `inspected` line is appended before anything is printed."""
    file = golden_for(world_dir, golden)
    files = agent_files()
    run = find_run(files, run_id)
    if run.set_name in MEASUREMENT_SETS:
        if run.opening is not None:
            closing = closing_of(read_record(files.lender_runs_record), run_id)
            if closing is None or closing.get("passed") is not False:
                raise EvalError(
                    f"run {run_id} is not closed as failed; the questions of a "
                    "set of 50 are shown only after a run on it has failed"
                )
        append_inspected(
            files.lender_runs_record,
            at=clock().isoformat(),
            run_id=run_id,
            set_name=run.set_name,
        )
        write_lender_document(files.lender_runs_record, files.lender_runs_document)
    cases = read_cases_of(file, run.set_name)
    results, unreadable = read_results(run.results_path)
    shown = questions = 0
    for case in cases:
        line = results.get(case["id"])
        for place, question in enumerate(case["questions"]):
            questions += 1
            one = "error" if line is None else line["grades"][place]
            if one == "right":
                continue
            shown += 1
            reply = None if line is None else line.get("reply")
            write(
                json.dumps(
                    {
                        "case": case["id"],
                        "association": case["association"],
                        "question": question,
                        "grade": one,
                        "disposition": None if line is None else line["disposition"],
                        "unusable": None if line is None else line["unusable"],
                        "replied": None
                        if reply is None
                        else [
                            answer
                            for answer in reply
                            if answer.get("question") == question["n"]
                        ],
                    },
                    sort_keys=True,
                )
            )
    write(
        f"run {run_id} on {run.set_name}: {shown} of {questions} questions were "
        f"not right"
        + (
            f"; {unreadable} line of the results file was unreadable"
            if unreadable
            else ""
        )
    )


__all__ = [
    "DEFAULT_WORLD_DIR",
    "EvalError",
    "RecordError",
    "finalize",
    "run_eval",
    "show_failures",
]
