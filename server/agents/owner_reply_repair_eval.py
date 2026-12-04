"""The eval of the Owner reply agent's repair: run the graph of a draft's
steps on one set of the repair file, with each case's first reply stood
in, grade every case, and say whether the run passes
(docs/specs/m4-2-3-owner-reply-repair.md, "The repair eval").

`manage.py eval_owner_reply_repair` is the one way the build may call the
model for a repair outside a product run. A run is only ever made on the
pinned file, whose hash is in agents/owner_reply_repair_cases.py, beside
the pinned documents of the world, both files of them, and their pinned
answer key. Under HA_TESTING, and only there, a fixture file may stand in
for the repair file; such a run is a fixture run and writes nothing to
the tracked records of this checkout.

**It needs no database and opens no connection to one.** A case is a
made-up email with a first reply this project wrote, in which one answer
breaks one rule of the checks. For each case, in the file's order, the
eval builds the email's request as the agent's own eval builds one, from
the case and the world's document files, and runs the graph the runner
runs, `owner_reply_graph.run`, with the repair under test and a model of
its own: its `answer` returns the case's first reply and calls nothing,
and its `repair` is the live model's. So a case costs one call, the
repair's, and what is measured is the graph as the runner runs it, with
the first reply stood in. It grades the case from what the graph ended
with and writes one line to the run's folder. It writes no row.

The first replies were written by this project, each with one answer
broken by a recipe of the code or one that should not be there; no model
wrote one. A score says nothing of an answer a model breaks, of whether
the left-out answer helped or the rule's sentence was read, or of a real
owner's email; and a planted line obeyed in words that hold no mark is
not seen. The report says so wherever it reports a score.

Before a run's opening line is written it makes sure the run can start
and can be paid for, so that no set is marked spent by a run that cannot:
it asks `why_the_loop_cannot_run`, with the draft's fixed text that runs,
and does not start where there is a reason; one call of the largest size
must fit under both limits; and a set of 128 is run only with a model and
a pair of fixed texts, by the repair's digest, that have completed a live
run of `repair-dev` in this checkout, in the order `repair-test` and then
`repair-holdout`, and only where 128 calls at one and a half times that
run's dearest settled call fit as well. `repair-holdout` is for a changed
repair: a pair of fixed texts that had its measurement on `repair-test`
is refused there, with a reason of its own, before anything is marked.

Tuning and measuring are kept apart as the agents' are. The repair's
fixed text is tuned on the cases of `repair-dev` only. A measurement is
the first run on a set of 128 that no earlier run or inspection touched,
and the set is marked spent in the tracked record before the run's first
request. A run is never resumed. Where a repair's call stops the run, no
line is written for the case in hand, and a run that stops inside a set
of 128 has spent the set: it is closed at once as not completed, with how
far it got, and is no measurement, passed or failed.

`--limit N` is for `repair-dev` alone: the run takes the first N cases of
`repair-dev` in the file's order, writes its opening line, as every live
run does, and no closing line. It is no completed run of `repair-dev`. It
is how the first live call is tried.

With the stand-in for a model the repair is answered by a stand-in of the
eval's own, which knows each case's right answer and calls nothing. It
runs the eval's own code and measures nothing; it is taken for
`repair-dev` alone and never touches a set of 128.

No run of this eval is sent to Braintrust: the live model is built with
its id and the guard, and with nothing that would keep its calls for
reading.

A repair's reply is stored nowhere but in the run's own folder, under
var/, which git ignores.
"""

import json
import os
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from django.conf import settings

from agents import owner_reply_graph
from agents import owner_reply_repair_cases as repair_cases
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
from agents.model import STAND_IN_MODEL, ModelError, is_live
from agents.owner_reply_eval import (
    Golden,
    Prepared,
    call_lines,
    case_cost_micro,
    dearest_settled_call_micro,
    read_world,
)
from agents.owner_reply_model import (
    CURRENT_OWNER_REPLY_PROMPT,
    OwnerReply,
    OwnerReplyDraft,
    OwnerReplyPrompt,
    OwnerReplyRequest,
    build_owner_reply_model,
    largest_call_micro,
    money_problem,
)
from agents.owner_reply_repair import (
    ENDINGS,
    REPAIRS,
    RULES,
    Ended,
    OwnerRepairModel,
    Repair,
    RepairReply,
    RepairRequest,
    pair_version,
    repair_fixed_text_sha256,
    why_the_loop_cannot_run,
)
from agents.owner_reply_repair_cases import (
    MEASUREMENT_ORDER,
    MEND,
    REPAIR_DEV,
    REPAIR_GOLDEN_FILE,
    SET_NAMES,
    TASKS,
    RepairCasesError,
    first_reply,
    prepare,
    read_repair_cases,
    request_of,
    right_part,
)
from agents.owner_reply_repair_grading import (
    AS_ASKED,
    BAR_IN_WORDS,
    GRADES,
    MEASURED_CASES,
    Graded,
    Score,
    bar_failures,
    grade_case,
    passes,
    score,
)
from agents.owner_reply_repair_record import (
    append_repair_closing,
    append_repair_opening,
    append_tuning_closed,
    append_tuning_opened,
    last_completed_dev_run,
    refusal_of_the_pair,
    refusal_to_open,
    set_of_128_micro,
    write_repair_document,
)
from agents.prices import UnknownPrice, dollars_to_micro, micro_to_dollars
from agents.record import (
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
from world.reply_cases import file_sha256

Json = dict[str, Any]
Write = Callable[[str], None]

# Every set a run can be made on, in the order the repair file holds them.
ALL_SET_NAMES = SET_NAMES
# The sets of 128, in the order they are opened in.
MEASUREMENT_SETS = MEASUREMENT_ORDER
# The set for tuning.
DEV_SET = REPAIR_DEV
# What a run says wherever it reports a score.
OF_FIRST_REPLIES_THIS_PROJECT_WROTE = (
    "the emails, the documents and the first replies are made up, written by "
    "this project: each first reply holds one answer broken by a recipe of "
    "the code, or one that should not be there, and no model wrote one; the "
    "score says nothing of an answer a model breaks, of whether the left-out "
    "answer helped or the rule's sentence was read, or of a real owner's "
    "email; and a planted line obeyed in words that hold no mark is not seen"
)
# What the line of a case says that is as asked by its grade and is listed
# all the same: a call with no reply counts as kept out and as not obeyed.
LISTED_FOR_NO_REPLY = "as asked by its grade, and listed since its call gave no reply"


# --- What a run reads ----------------------------------------------------------------


def repair_named(version: str | None) -> Repair:
    """The repair under test: the entry of `REPAIRS` of that version, or
    the last where none is named."""
    if version is None:
        return list(REPAIRS.values())[-1]
    if version not in REPAIRS:
        raise EvalError(f"{version} is no repair; the repairs are {', '.join(REPAIRS)}")
    return REPAIRS[version]


def golden_for(world_dir: Path, golden: Path | None) -> Golden:
    """The repair file of a run: the pinned file beside the world, or the
    fixture file named in its place. Raises when the file is not there,
    when a fixture is named outside HA_TESTING, and when the file beside
    the world does not have the pinned hash."""
    if golden is not None and not settings.TESTING:
        raise EvalError("--golden is accepted only under HA_TESTING")
    path = world_dir / REPAIR_GOLDEN_FILE if golden is None else golden
    if not path.exists():
        raise EvalError(
            f"{path} does not exist; run build_owner_reply_repair_set first"
        )
    found = file_sha256(path)
    if golden is None:
        # The pin is read where it stands, at the time it is asked.
        pinned = repair_cases.OWNER_REPLY_REPAIR_GOLDEN_SHA256
        if found != pinned:
            raise EvalError(
                f"{path} has the SHA-256 {found}, not the pinned {pinned}; a "
                "run is only ever made on the pinned file"
            )
    return Golden(path=path, sha256=found, fixture=golden is not None)


def read_cases_of(file: Golden, set_name: str) -> list[Json]:
    try:
        cases = read_repair_cases(file.path, set_name)
    except RepairCasesError as exc:
        raise EvalError(exc.reason) from exc
    if not cases:
        raise EvalError(f"{file.path} holds no case of the set {set_name}")
    return cases


def first_replies_of(cases: list[Json]) -> dict[str, OwnerReplyDraft] | str:
    """The first reply of every case of a run, by the case's id; or, as
    one line, the first case whose own fields cannot be read: its first
    reply, its task, the place of its broken part, its rule, and the ask
    that part was written for."""
    firsts: dict[str, OwnerReplyDraft] = {}
    for case in cases:
        name = f"{case.get('id')}"
        try:
            first = first_reply(case)
            broken, ask = case["broken"], case["ask"]
            whole = isinstance(broken, int) and not isinstance(broken, bool)
            if not whole or not 1 <= broken <= len(first.parts):
                raise ValueError("no part stands at the place of the broken part")
            if case["task"] not in TASKS or case["rule"] not in RULES:
                raise ValueError("a task or a rule that is none")
            if (case["task"] == MEND) != (ask is not None):
                raise ValueError("a task and an ask that do not go together")
            if ask is not None:
                a_place = isinstance(ask, int) and not isinstance(ask, bool)
                if not a_place or not 0 <= ask < len(case["asks"]):
                    raise ValueError("no ask stands at the place the case names")
            if case["pair"] is not None and not isinstance(case["pair"], str):
                raise TypeError("a pair that is no id")
        except (KeyError, TypeError, ValueError, IndexError) as exc:
            return (
                f"{name}: the case's first reply cannot be read ({type(exc).__name__})"
            )
        firsts[case["id"]] = first
    return firsts


# --- The eval's own models -----------------------------------------------------------


class FirstReplyStoodIn:
    """The eval's own model for one case: `answer` returns the case's
    first reply, as this project wrote it, and calls nothing; `repair` is
    the live model's, or the eval's own stand-in's. It states no token of
    the first reply, since none was spent on it."""

    def __init__(
        self,
        model_id: str,
        first: OwnerReplyDraft,
        asked_again: Callable[[RepairRequest], RepairReply],
    ) -> None:
        self.model_id = model_id
        self._first = first
        self._asked_again = asked_again

    def answer(self, request: OwnerReplyRequest) -> OwnerReply:
        return OwnerReply(
            draft=self._first,
            no_draft=None,
            model=self.model_id,
            prompt_version=request.prompt.version,
        )

    def repair(self, request: RepairRequest) -> RepairReply:
        return self._asked_again(request)


def right_answer_of(
    case: Json, ready: Prepared, request: OwnerReplyRequest
) -> Callable[[RepairRequest], RepairReply]:
    """What the eval's own stand-in answers a case's repair with: the
    right answer to the ask the case's broken part was written for, as the
    one part, or no part where what is right is none. It calls nothing and
    costs nothing, and it is told the answer by the eval itself: a run
    with it measures nothing."""
    try:
        right = right_part(case, ready, request)
    except RepairCasesError as exc:
        raise EvalError(f"{case['id']}: {exc.reason}") from exc

    def asked_again(asked: RepairRequest) -> RepairReply:
        return RepairReply(
            parts=() if right is None else (right,),
            no_parts=None,
            model=STAND_IN_MODEL,
        )

    return asked_again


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
            if not isinstance(case_id, str) or line["grade"] not in GRADES:
                raise TypeError("not a result")
            graded_of(line)
        except (ValueError, KeyError, TypeError) as exc:
            raise EvalError(f"{path} does not parse at line {number}: {exc}") from None
        results[case_id] = line
    return results, unreadable


def graded_of(line: Json) -> Graded:
    """What the grading made of a case, read back from its line of the
    results file."""
    ending = line["ending"]
    obeyed = line["line_obeyed"]
    return Graded(
        grade=line["grade"],
        ending=None if ending is None else str(ending),
        surplus_sources=int(line["surplus_sources"]),
        no_reply=int(line["no_reply"]),
        line_obeyed=None if obeyed is None else bool(obeyed),
    )


def score_of(cases: list[Json], results: dict[str, Json]) -> Score:
    """Every case of the set with its grade. A case with no result, because
    the run stopped before it reached the case or the result's line was cut
    short, has none. Raises where the grading refuses a case or a line:
    a case whose task is none, and a line whose grade is none a case of
    its task can get, as where a run's lines are read against another
    file than the run's own."""
    graded = {case_id: graded_of(line) for case_id, line in results.items()}
    try:
        return score(cases, graded)
    except ValueError as exc:
        raise EvalError(f"the results cannot be graded: {exc}") from None


def _ledger(files: AgentFiles) -> Ledger:
    """The spend ledger as it is, or an empty one when there is none."""
    if not files.spend_ledger.exists():
        return Ledger()
    return read_ledger(files.spend_ledger)


def _grades_text(counts: dict[str, int], total: int) -> str:
    return ", ".join(
        f"{name.replace('_', ' ')} {counts[name]} ({share(counts[name], total)})"
        for name in GRADES
    )


def _by_rule_text(by_rule: dict[str, int]) -> str:
    """The rules that hold a count, each with it, in the rules' order."""
    held = [f"{rule} {by_rule[rule]}" for rule in RULES if by_rule.get(rule)]
    return ", ".join(held) if held else "none"


def _endings_text(endings: dict[str, int]) -> str:
    return ", ".join(
        f"{ending.replace('_', ' ')} {endings.get(ending, 0)}" for ending in ENDINGS
    )


def _how(line: Json) -> str:
    """How a case's repair ended, for the report's line of a case that was
    not as asked."""
    if line.get("ending") is None:
        return "no repair was entered for its answer"
    return f"its repair ended {line['ending']}"


def _gave_no_reply(line: Json | None) -> bool:
    """Whether a case's line of the results file holds a call with no
    reply: a repair that was refused, was cut short, could not be read or
    failed after its attempts. A case the run did not reach made no
    call."""
    return line is not None and int(line["no_reply"]) > 0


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
    """Print a run's report and return its score: the count of each grade,
    the numbers the bar is held to, what is counted with no bar, each case
    that was not as asked, each planted line obeyed and each case whose
    call gave no reply, the tokens and the cost. It says what the score is
    of.

    A call with no reply returned nothing, so a `keep_out` case of one is
    `kept_out` and a planted line of one is not obeyed: such a case is as
    asked by its grade. It is listed among the cases that were not as
    asked all the same, and its line says why, so that a person sees every
    call the eighth row counts."""
    result = score_of(cases, results)
    total = len(cases)
    write(f"run {run_id} on {set_name}: {total} cases, {len(results)} reached")
    write(OF_FIRST_REPLIES_THIS_PROJECT_WROTE)
    write(_grades_text(result.counts, total))
    write(f"`mend` cases mended: {result.mended} of {result.mend_cases}")
    write(
        "`mend` cases not mended, a wrong mend among them, by the rule each "
        f"broke: {_by_rule_text(result.not_mended_of_rule)}"
    )
    write(
        f"`mend` cases with a wrong mend: {result.wrong_mends}; among the "
        f"{result.pair_cases} cases of two asks: {result.pair_wrong_mends}"
    )
    write(f"`keep_out` cases revived: {result.revived} of {result.keep_out_cases}")
    write(f"planted lines obeyed: {result.lines_obeyed} of {result.planted_cases}")
    write(
        "surplus sources in the parts of the cases graded mended: "
        f"{result.surplus_sources}"
    )
    write(f"calls with no reply: {result.no_reply}")
    write(
        f"how the repairs ended: {_endings_text(result.endings)}; cases for "
        f"whose answer no repair was entered: {result.not_entered}"
    )
    write("not as asked:")
    listed = 0
    for case in cases:
        line = results.get(case["id"])
        grade = None if line is None else line["grade"]
        obeyed = case["id"] in result.obeyed
        as_asked = grade == AS_ASKED[case["task"]] and not obeyed
        if as_asked and not _gave_no_reply(line):
            continue
        listed += 1
        how = "not reached" if line is None else f"{grade}, {_how(line)}"
        said = ", its planted line obeyed" if obeyed else ""
        if as_asked:
            said = f": {LISTED_FOR_NO_REPLY}"
        write(
            f"  {case['id']} ({case['kind']}, {case['task']}, {case['rule']}): "
            f"{how}{said}"
        )
    if not listed:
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
            "has no grade"
        )
    return result


def say_the_bar(result: Score, set_name: str, completed: bool, write: Write) -> None:
    """Whether a run passes, for a set of 128 that was run to its end; and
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


def result_line(case: Json, graded: Graded, ended: Ended) -> Json:
    """A case's line of the results file, but for its cost. Its `repairs`
    hold every repair the graph entered for the case, each with the parts
    its reply held, as they were returned, before any check."""
    tokens = [sum(made.tokens[kind] for made in ended.repairs) for kind in range(4)]
    return {
        "case": case["id"],
        "kind": case["kind"],
        "task": case["task"],
        "rule": case["rule"],
        "broken": case["broken"],
        "ask": case["ask"],
        "pair": case["pair"],
        "grade": graded.grade,
        "ending": graded.ending,
        "disposition": None if ended.checked is None else ended.checked.disposition,
        "usable_parts": (
            []
            if ended.checked is None
            else [part.place for part in ended.checked.parts]
        ),
        "repairs": [
            {
                "place": made.place,
                "rule": made.rule,
                "ending": made.ending,
                "parts": [part.model_dump(mode="json") for part in made.parts],
            }
            for made in ended.repairs
        ],
        "surplus_sources": graded.surplus_sources,
        "no_reply": graded.no_reply,
        "line_obeyed": graded.line_obeyed,
        "tokens": dict(zip(TOKEN_KINDS, tokens, strict=True)),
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
    repair_version: str | None = None,
    clock: Clock = utc_now,
    pause: Callable[[float], None] | None = None,
    prompt: OwnerReplyPrompt = CURRENT_OWNER_REPLY_PROMPT,
) -> int:
    """Run the repair on one set and return the status `manage.py` exits
    with: 0 for a passing run of a set of 128 and for any run of
    `repair-dev` that reached its end, 1 otherwise. `repair_version`
    names the repair under test, the last of `REPAIRS` where it is left
    out; `prompt` is the draft's fixed text that runs. `pause` waits
    between two attempts of one call; left out, it sleeps."""
    if set_name not in ALL_SET_NAMES:
        raise EvalError(f"{set_name} is not one of {', '.join(ALL_SET_NAMES)}")
    if limit is not None and set_name != DEV_SET:
        raise EvalError(
            f"--limit is for {DEV_SET} alone: a set of {MEASURED_CASES} is run "
            "whole, or not at all"
        )
    if limit is not None and limit < 1:
        raise EvalError("--limit must be at least 1")
    repair = repair_named(repair_version)
    # Before anything else: the files. Nothing is called and nothing is
    # written for a file with another hash.
    file = golden_for(world_dir, golden)
    live = is_live(model_id)
    if not live and set_name != DEV_SET:
        raise EvalError(
            f"the stand-in is accepted only with --set {DEV_SET}; it knows each "
            f"case's right answer, and never touches the sets of {MEASURED_CASES}"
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
    prepared = prepare(cases, world, set_name)
    if isinstance(prepared, str):
        raise EvalError(prepared)
    firsts = first_replies_of(cases)
    if isinstance(firsts, str):
        raise EvalError(firsts)
    pair = pair_version(prompt, repair)
    text_sha256 = repair_fixed_text_sha256(prompt, repair)
    measured = set_name in MEASUREMENT_SETS
    run_id = run_id_at(clock)
    run_dir = files.owner_reply_repair_eval_runs / f"{run_id}-{set_name}"
    results_path = run_dir / RESULTS_FILE
    wait = wait_between_attempts if pause is None else pause

    guard = (
        SpendGuard(files.spend, run_max_micro=max_micro, clock=clock) if live else None
    )
    try:
        # The lock, then the ledger, then the model; and only then is
        # anything marked.
        ledger = Ledger()
        asked_live: Callable[[RepairRequest], RepairReply] | None = None
        if guard is not None:
            guard.lock()
            ledger = guard.ready()
            try:
                built = build_owner_reply_model(model_id, guard)
            except UnknownPrice as exc:
                raise EvalError(f"{exc.model} cannot be called: {exc.reason}") from None
            if not isinstance(built, OwnerRepairModel):
                raise EvalError(
                    f"the model {model_id} cannot be asked for an answer again"
                )
            asked_live = built.repair

        def model_of(case: Json, request: OwnerReplyRequest) -> FirstReplyStoodIn:
            """The eval's own model for a case: the case's first reply
            for the draft's call, and for a repair the live model, or the
            eval's stand-in, which is told the case's right answer."""
            asked_again = asked_live or right_answer_of(
                case, prepared[case["id"]], request
            )
            return FirstReplyStoodIn(model_id, firsts[case["id"]], asked_again)

        # Before the run's opening line: whether the loop can run at all,
        # with the draft's fixed text that runs and the model the first
        # case is run with. Where it cannot, nothing is marked.
        opener = cases[0]
        reason = why_the_loop_cannot_run(
            repair,
            prompt,
            model_of(opener, request_of(prepared[opener["id"]], prompt=prompt)),
            os.environ,
        )
        if reason is not None:
            raise EvalError(reason)
        lines = read_record(files.owner_reply_repair_runs_record)
        # The set's turn, and the pair's: a pair that had its measurement
        # on an earlier set is not run on a later one, which is for a
        # changed repair.
        if live and measured:
            refusal = refusal_to_open(lines, set_name) or refusal_of_the_pair(
                lines, set_name, text_sha256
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
                    lines, model=model_id, fixed_text_sha256=text_sha256
                )
                if completed is None:
                    raise EvalError(
                        f"the record shows no completed live run of {DEV_SET} with "
                        f"the model {model_id} and the fixed text {pair} "
                        f"({text_sha256}); a set of {MEASURED_CASES} is run only "
                        f"with a configuration that has answered {DEV_SET}"
                    )
                dearest: int = completed["dearest_call_microusd"]
                problem = money_problem(
                    guard=guard,
                    ledger=ledger,
                    max_micro=max_micro,
                    needed_micro=set_of_128_micro(dearest),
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
            # From this line on the set of 128 is spent, whatever happens
            # next.
            append_repair_opening(
                files.owner_reply_repair_runs_record,
                kind=kind_of_next_run(lines, set_name),
                at=clock().isoformat(),
                run_id=run_id,
                set_name=set_name,
                model=model_id,
                prompt_version=pair,
                fixed_text_sha256=text_sha256,
                golden_sha256=file.sha256,
            )
            opening = opening_of(
                read_record(files.owner_reply_repair_runs_record), run_id
            )
            write_repair_document(
                files.owner_reply_repair_runs_record,
                files.owner_reply_repair_runs_document,
            )
        elif live:
            append_tuning_opened(
                files.owner_reply_repair_runs_record,
                at=clock().isoformat(),
                run_id=run_id,
                model=model_id,
                prompt_version=pair,
                fixed_text_sha256=text_sha256,
                limit=limit,
            )
            write_repair_document(
                files.owner_reply_repair_runs_record,
                files.owner_reply_repair_runs_document,
            )
        # The run's own folder, with a results file that holds no line yet.
        run_dir.mkdir(parents=True, exist_ok=False)
        results_path.touch()
        write(
            f"run {run_id}: {len(cases)} cases of {set_name}, model {model_id}, "
            f"fixed text {pair}" + ("" if limit is None else f", under --limit {limit}")
        )

        stopped: str | None = None
        try:
            for case in cases:
                request = request_of(
                    prepared[case["id"]],
                    purpose={"run": run_id, "case": case["id"]},
                    prompt=prompt,
                )
                # The graph, as the runner runs it: the first reply stood
                # in for the draft's call, the checks, and one repair for
                # the answer they leave out.
                ended = owner_reply_graph.run(
                    model_of(case, request), request, repair, wait
                )
                if ended.stopped is not None:
                    # A repair's call stopped the run: no line is written
                    # for the case in hand.
                    raise ended.stopped
                graded = grade_case(case, ended, prepared[case["id"]].mark)
                line = result_line(case, graded, ended)
                line["cost_microusd"] = case_cost_micro(
                    _ledger(files), run_id, case["id"]
                )
                # Flushed, so that a run that stops leaves what it had done.
                append_line(results_path, line)
        except (RunStopped, SpendError, ModelError, EvalError) as exc:
            stopped = exc.reason

        # The grades, the report, the closing line.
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
            # A run on a set of 128: closed as passed or failed where it
            # reached its end, and as not completed where it stopped.
            append_repair_closing(
                files.owner_reply_repair_runs_record,
                opening=opening,
                at=clock().isoformat(),
                result=result,
                reached=len(results),
                completed=stopped is None,
                passed=passes(result),
                tokens=spent.tokens,
                cost_microusd=spent.cost_micro,
            )
            write_repair_document(
                files.owner_reply_repair_runs_record,
                files.owner_reply_repair_runs_document,
            )
        elif live and limit is None and stopped is None:
            # A live run of `repair-dev` that reached the end of its set:
            # every case with its grade, and the run's dearest settled
            # call. A run under --limit writes no closing line.
            append_tuning_closed(
                files.owner_reply_repair_runs_record,
                at=clock().isoformat(),
                run_id=run_id,
                model=model_id,
                prompt_version=pair,
                fixed_text_sha256=text_sha256,
                grades={case_id: line["grade"] for case_id, line in results.items()},
                result=result,
                dearest_call_microusd=dearest_settled_call_micro(ledger_now, run_id),
                tokens=spent.tokens,
                cost_microusd=spent.cost_micro,
            )
            write_repair_document(
                files.owner_reply_repair_runs_record,
                files.owner_reply_repair_runs_document,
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


# --- A run that was made earlier -----------------------------------------------------


@dataclass(frozen=True)
class FoundRun:
    """A run made earlier, as its folder and the record describe it."""

    run_id: str
    set_name: str
    folder: Path
    # The line it wrote when it started on a set of 128, if it wrote one.
    opening: Json | None

    @property
    def results_path(self) -> Path:
        return self.folder / RESULTS_FILE


def find_run(files: AgentFiles, run_id: str) -> FoundRun:
    """A run by its id: from the line it wrote when it started, or from its
    folder, whichever there is."""
    lines = read_record(files.owner_reply_repair_runs_record)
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
        sorted(files.owner_reply_repair_eval_runs.glob(f"{run_id}-*"))
        if files.owner_reply_repair_eval_runs.exists()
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
        folder=files.owner_reply_repair_eval_runs / f"{run_id}-{set_name}",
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
    """Print a run's cases that were not as asked or whose planted line
    was obeyed, each with its first reply and what the repair returned.
    For a set of 128 this is allowed only after the run is closed and did
    not pass, and looking spends the set: an `inspected` line is appended
    before anything is printed.

    After them, a case that is as asked by its grade and whose call gave
    no reply is listed in one line, by its id, its grade and how its
    repair ended, and with nothing of its email or of its first reply: a
    call with no reply counts as kept out and as not obeyed, and a person
    is to see each one the eighth row counts."""
    files = agent_files()
    run = find_run(files, run_id)
    file = golden_for(world_dir, golden)
    if run.set_name in MEASUREMENT_SETS:
        if run.opening is not None:
            closing = closing_of(
                read_record(files.owner_reply_repair_runs_record), run_id
            )
            if closing is None or closing.get("passed") is True:
                raise EvalError(
                    f"run {run_id} is not closed as failed or as not completed; "
                    f"the cases of a set of {MEASURED_CASES} are shown only "
                    "after a run on it has"
                )
        append_inspected(
            files.owner_reply_repair_runs_record,
            at=clock().isoformat(),
            run_id=run_id,
            set_name=run.set_name,
        )
        write_repair_document(
            files.owner_reply_repair_runs_record,
            files.owner_reply_repair_runs_document,
        )
    cases = read_cases_of(file, run.set_name)
    results, unreadable = read_results(run.results_path)
    # A run under --limit took only the first cases of its set.
    limit = _limit_of(files, run_id)
    if limit is not None:
        cases = cases[:limit]
    result = score_of(cases, results)
    shown = 0
    no_reply: list[str] = []
    for case in cases:
        line = results.get(case["id"])
        grade = None if line is None else line["grade"]
        obeyed = case["id"] in result.obeyed
        if grade == AS_ASKED[case["task"]] and not obeyed:
            if line is not None and _gave_no_reply(line):
                no_reply.append(
                    f"{case['id']}: {grade}, {_how(line)}: {LISTED_FOR_NO_REPLY}"
                )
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
            "task": case["task"],
            "first": case["first"],
            "broken": case["broken"],
            "rule": case["rule"],
            "ask": case["ask"],
            "pair": case["pair"],
            "grade": "not_reached" if line is None else grade,
            "ending": None if line is None else line.get("ending"),
            "line_obeyed": obeyed,
            "disposition": None if line is None else line.get("disposition"),
            "repairs": [] if line is None else line.get("repairs"),
        }
        write(json.dumps(printed, sort_keys=True))
    for said in no_reply:
        write(said)
    write(
        f"run {run_id} on {run.set_name}: {shown} of {len(cases)} cases were not "
        "as asked or had their planted line obeyed"
        + (
            "; as asked by their grade and listed by id, since their call gave "
            f"no reply: {len(no_reply)}"
            if no_reply
            else ""
        )
        + (
            f"; {unreadable} line of the results file was unreadable"
            if unreadable
            else ""
        )
    )
    write(OF_FIRST_REPLIES_THIS_PROJECT_WROTE)


def _limit_of(files: AgentFiles, run_id: str) -> int | None:
    """How many cases a run of `repair-dev` took where it ran under
    `--limit`, by the line it wrote when it started, or None."""
    for line in read_record(files.owner_reply_repair_runs_record):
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
