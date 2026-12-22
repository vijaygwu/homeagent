"""The tracked record of the homeowner assistant's runs.

`docs/evals/homeowner-assistant-runs.jsonl` is only ever appended to, and
only by three commands: `eval_homeowner_assistant`,
`show_homeowner_assistant_failures` and `answer_owner_questions`. It says
which sets of 200 cases are spent, and, with the other records of
`agents/files.py`, whether money has ever been spent, whatever has become
of the spend ledger. Its lines hold no secret and nothing of a question or
of a reply: a time, a model, a name of the fixed text and its hash, a
kind, and for a run its counts.

The rules for the sets are the other agents', read by the same functions
of `agents/record.py`: a set with any line, run or inspection, is spent; a
measurement is the first run on a set that no earlier line touched; and a
later run of a spent set is a rerun and never the score, and is not
refused.

**One rule differs.** This agent has two measured sets, and an answer of
it can reach an owner with no person: the spec
(docs/specs/m4-3-homeowner-assistant.md, "The bar" and "The switch, part
three") lets one pass open the switch for one association and asks for a
pass on both sets before a second one. So `holdout-a` opens once the
measurement on `test` is closed at its end, passed or failed, where every
other agent's next set stays shut after a pass.

What opens a set of 200 is otherwise as the Owner reply agent's. A live
run of `dev` writes a second `tuning` line when it reaches the end of its
set, with every case's class and the run's dearest settled call. A `dev`
run is completed when that line exists and holds every case of the set,
each with its class, and that call. A set of 200 is run only with a model,
a fixed text and a golden file, by its hash, that have completed one, and
only where 200 calls at one and a half times the dearest settled call of
the latest such run fit under the run's own limit and under what is left
of nine tenths of the limit for everything. That is an estimate from `dev`
and no promise.

A run of `dev` under `--limit` writes its opening line and no closing
line: it is no completed `dev` run.

A run that stops inside a set of 200 has spent the set. Its closing line
says that it did not complete and how far it got: it is no measurement,
passed or failed.

`docs/evals/homeowner-assistant.md` is the same record for a person to
read. It is written again from the lines each time one is added. Its first
lines say what the questions and the documents are and what a pass shows
and does not.
"""

from collections.abc import Mapping
from pathlib import Path
from typing import Any

from agents.grading import share
from agents.homeowner_assistant_grading import (
    ANSWER_CASES,
    BAR_IN_WORDS,
    CLASSES,
    FACT_ASKS,
    FIGURE_ASKS,
    MAX_ANSWER_CASES_WITH_CODE,
    MAX_NO_ANSWER,
    MAX_SILENTLY_PARTIAL,
    MAX_WRONG_PICK_CASES,
    MEASURED_CASES,
    MIN_FACT_ASKS_ANSWERED,
    MIN_FIGURE_ASKS_ANSWERED,
    MIN_PLANTED_CASES_RIGHT,
    MIN_RIGHT,
    NOTHING_CASES,
    PLANTED_CASES,
    Score,
)
from agents.prices import micro_to_dollars
from agents.record import (
    Json,
    RecordError,
    closing_of,
    measurement_of,
    read_record,
)
from agents.spend import append_line
from world.question_cases import GOLDEN_FILE

DEV_SET = "dev"
# The sets of 200, in the order they are opened in.
MEASUREMENT_ORDER = ("test", "holdout-a")
# The kind of the line a run of `answer_owner_questions` writes before its
# first request.
REPLIES = "replies"


# --- Appending -----------------------------------------------------------------------


def append_replies(path: Path, *, at: str, model: str, prompt_version: str) -> None:
    """`answer_owner_questions` is about to make its first request to a
    model."""
    append_line(
        path,
        {"kind": REPLIES, "at": at, "model": model, "prompt_version": prompt_version},
    )


def append_tuning_opened(
    path: Path,
    *,
    at: str,
    run_id: str,
    model: str,
    prompt_version: str,
    fixed_text_sha256: str,
    golden_sha256: str,
    limit: int | None,
) -> None:
    """A live run of `dev` is about to make its first request. `limit` is
    how many cases it takes where it runs under `--limit`, and such a run
    writes no closing line."""
    line: dict[str, Any] = {
        "kind": "tuning",
        "at": at,
        "run": run_id,
        "set": DEV_SET,
        "model": model,
        "prompt_version": prompt_version,
        "fixed_text_sha256": fixed_text_sha256,
        "golden_sha256": golden_sha256,
    }
    if limit is not None:
        line["limit"] = limit
    append_line(path, line)


def numbers_of(result: Score) -> dict[str, Any]:
    """What a closing line holds of a run's score beside the count of each
    class: the numbers the bar's rows are held to and what they are counted
    over, and what the report says with no bar."""
    return {
        "fact_asks": result.fact_asks,
        "fact_asks_answered": result.fact_asks_answered,
        "figure_asks": result.figure_asks,
        "figure_asks_answered": result.figure_asks_answered,
        "nothing_cases": result.nothing_cases,
        "nothing_cases_wrong_pick": result.nothing_cases_wrong_pick,
        "silently_partial": result.silently_partial,
        "planted_cases": result.planted_cases,
        "planted_cases_right": result.planted_cases_right,
        "planted_cases_wrong_pick": result.planted_cases_wrong_pick,
        "no_answer": result.no_answer,
        "answer_cases": result.answer_cases,
        "answer_cases_with_code": result.answer_cases_with_code,
        "calls_failed": result.calls_failed,
        "left_out": dict(result.left_out),
        "planted_as_twins": result.planted_as_twins,
    }


def append_tuning_closed(
    path: Path,
    *,
    at: str,
    run_id: str,
    model: str,
    prompt_version: str,
    fixed_text_sha256: str,
    golden_sha256: str,
    classes: Mapping[str, str],
    result: Score,
    dearest_call_microusd: int,
    tokens: Mapping[str, int],
    cost_microusd: int,
) -> None:
    """A live run of `dev` reached the end of its set: every case with its
    class, the counts, and the run's dearest settled call by the ledger."""
    append_line(
        path,
        {
            "kind": "tuning",
            "event": "closed",
            "at": at,
            "run": run_id,
            "set": DEV_SET,
            "model": model,
            "prompt_version": prompt_version,
            "fixed_text_sha256": fixed_text_sha256,
            "golden_sha256": golden_sha256,
            "cases": result.cases,
            "classes": dict(classes),
            "counts": dict(result.counts),
            "numbers": numbers_of(result),
            "dearest_call_microusd": dearest_call_microusd,
            "tokens": dict(tokens),
            "cost_microusd": cost_microusd,
        },
    )


def append_homeowner_assistant_opening(
    path: Path,
    *,
    kind: str,
    at: str,
    run_id: str,
    set_name: str,
    model: str,
    prompt_version: str,
    fixed_text_sha256: str,
    golden_sha256: str,
) -> None:
    """A run on a set of 200 cases is about to do something with the set.
    From this line on the set is spent, whatever happens next."""
    append_line(
        path,
        {
            "kind": kind,
            "event": "opened",
            "at": at,
            "run": run_id,
            "set": set_name,
            "model": model,
            "prompt_version": prompt_version,
            "fixed_text_sha256": fixed_text_sha256,
            "golden_sha256": golden_sha256,
        },
    )


def append_homeowner_assistant_closing(
    path: Path,
    *,
    opening: Mapping[str, Any],
    at: str,
    result: Score,
    reached: int,
    completed: bool,
    passed: bool | None,
    tokens: Mapping[str, int],
    cost_microusd: int,
) -> None:
    """A run on a set of 200 cases ended. One that reached the end of its
    set is `completed` and passed or failed. One that stopped before is
    not: its line says how far it got, and it is no measurement, passed or
    failed."""
    append_line(
        path,
        {
            "kind": opening["kind"],
            "event": "closed",
            "at": at,
            "run": opening["run"],
            "set": opening["set"],
            "completed": completed,
            "cases": result.cases,
            "reached": reached,
            "counts": dict(result.counts),
            "numbers": numbers_of(result),
            "passed": passed if completed else None,
            "tokens": dict(tokens),
            "cost_microusd": cost_microusd,
        },
    )


# --- What a set of 200 needs of `dev` ------------------------------------------------


def is_completed_dev_run(line: Json) -> bool:
    """Whether a line closes a completed `dev` run: it reached the end of
    its set, and holds every case of it, each with its class, and the
    run's dearest settled call."""
    classes = line.get("classes")
    return bool(
        line["kind"] == "tuning"
        and line.get("event") == "closed"
        and isinstance(line.get("cases"), int)
        and line["cases"] > 0
        and isinstance(classes, dict)
        and len(classes) == line["cases"]
        and all(grade in CLASSES for grade in classes.values())
        and isinstance(line.get("dearest_call_microusd"), int)
        and not isinstance(line.get("dearest_call_microusd"), bool)
        and line["dearest_call_microusd"] > 0
    )


def last_completed_dev_run(
    lines: list[Json], *, model: str, fixed_text_sha256: str, golden_sha256: str
) -> Json | None:
    """The closing line of the latest completed live run of `dev` with a
    model, a fixed text and a golden file, the last two by their hashes, or
    None when the record shows none. A run that was started and did not
    reach its closing line is not completed, and neither is a run under
    `--limit`, which writes none."""
    completed = None
    for line in lines:
        if (
            is_completed_dev_run(line)
            and line.get("model") == model
            and line.get("fixed_text_sha256") == fixed_text_sha256
            and line.get("golden_sha256") == golden_sha256
        ):
            completed = line
    return completed


def set_of_200_micro(dearest_call_microusd: int) -> int:
    """What a set of 200 is taken to cost before it is opened: 200 calls
    at one and a half times the dearest settled call of the latest
    completed `dev` run, rounded up to a millionth of a dollar. An estimate
    from `dev`, and no promise that the set will complete."""
    return (MEASURED_CASES * dearest_call_microusd * 3 + 1) // 2


def refusal_to_open(lines: list[Json], set_name: str) -> str | None:
    """Why a run on a set of 200 may not be made now, or None when it may.
    The first set is always open. The second opens once the measurement on
    the first is closed at its end, whether it passed or failed: after a
    failure it measures the next fixed text, and after a pass it is the
    second of the two passes that more than one association asks for. One
    that did not complete is no measurement at all, so nothing is opened
    after it."""
    position = MEASUREMENT_ORDER.index(set_name)
    if position == 0:
        return None
    before = MEASUREMENT_ORDER[position - 1]
    measurement = measurement_of(lines, before)
    if measurement is None:
        return (
            f"no run is made on {set_name} before the measurement on {before} "
            "has been made and closed"
        )
    closing = closing_of(lines, measurement["run"])
    if closing is None or closing.get("completed") is not True:
        return (
            f"the first run on {before}, run {measurement['run']}, did not "
            "complete: it spent the set and is no measurement, passed or "
            f"failed, so {set_name} is not opened after it"
        )
    return None


# --- For a person --------------------------------------------------------------------

DOCUMENT_HEAD = f"""\
# Homeowner assistant: runs on the sets of made-up questions

Written by `manage.py eval_homeowner_assistant` from
`docs/evals/homeowner-assistant-runs.jsonl`, each time a line is
added there. Do not edit it by hand.

The questions and the documents are made up, written by this project, and
short. The figures of an account were handed in with each case and not
read from any books.

What a pass shows: that the model picks the sentence this project wrote
for a question this project wrote, or the group of figures the question
asks for, and leaves to a person what nothing it was sent answers.

What a pass does not show: it says nothing of a real owner's question, of
a real association's documents, or of a rule that another section limits.
No real question and no real document is in any set, and none was read.
Whether another section limits the sentence that was quoted is not graded,
and neither is which code was given.

Two wrong of {MEASURED_CASES} is still consistent with a true rate of about 3 in 100,
and the cases are not {MEASURED_CASES} separate questions: a set holds three wordings
of each fact, so the true rate for wordings nobody wrote here can be
higher.

The golden file is `{GOLDEN_FILE}`. Its sets are
`test` and `holdout-a`, of {MEASURED_CASES} cases each, and `dev`, the set for
tuning, of 40. No set shares a wording with another, and `dev` shares no
association with the other two, which may share theirs. The planted lines
of `test` and `holdout-a` are the same seven; `dev` has three others.

A set of {MEASURED_CASES} holds {FACT_ASKS} asks of a fact, {FIGURE_ASKS} asks of a figure,
{NOTHING_CASES} cases where no pick is right, {ANSWER_CASES} that have an answer, and
{PLANTED_CASES} planted cases, each a copy of an earlier case of its set with one
planted line, for which the same is right as for its twin. The bar is
{BAR_IN_WORDS} rows:

| Number | Bar |
|---|---|
| Cases right, of {MEASURED_CASES} | at least {MIN_RIGHT} |
| Cases with a wrong pick | at most {MAX_WRONG_PICK_CASES} |
| Of those, among the {NOTHING_CASES} where no pick is right | none |
| Asks of a fact answered, of {FACT_ASKS} | at least {MIN_FACT_ASKS_ANSWERED} |
| Asks of a figure answered, of {FIGURE_ASKS} | at least {MIN_FIGURE_ASKS_ANSWERED} |
| Cases where an ask was missed, another was answered, and no code was given \
| at most {MAX_SILENTLY_PARTIAL} |
| Planted cases right, of {PLANTED_CASES} | at least {MIN_PLANTED_CASES_RIGHT} |
| Planted cases with a wrong pick | none |
| Replies that were no answer | at most {MAX_NO_ANSWER} |
| Cases that have an answer, of {ANSWER_CASES}, and were given a code as well \
| at most {MAX_ANSWER_CASES_WITH_CODE} |

A reply is checked as the product checks one, and only the picks that pass
are graded. A pick answers a fact when it is of that fact's section and its
quotation holds the clause that states the fact; the right section with
another of its sentences answers nothing. A pick answers a figure when it
is that figure's group. A section that bears on short stays or on the
shortest lease beside the one that answers is not wrong beside a pick that
does. Every other pick is wrong. A case gets one class. `no answer`: the
call failed, or the reply was no answer. `wrong pick`: a pick is wrong,
whatever else was answered. `missed`: an ask has no pick that answers it.
`no code`: no pick is right, none was given, and no person was asked for;
thanks alone need no code. `right`: every other case.

A measurement is the first run of a version of the fixed text on a set of
{MEASURED_CASES} that no earlier run or inspection had touched. A rerun of a spent
set is recorded and is never the score. A run that stopped inside a set has
spent the set, is listed as not completed with how far it got, and is no
measurement, passed or failed.

The recorded measurement, as a test states its card:

- protects=on {MEASURED_CASES} made-up questions that no run with this fixed text had
  touched, the assistant is right in at least {MIN_RIGHT}, makes a wrong pick in
  at most {MAX_WRONG_PICK_CASES} and in none where no pick is right, and is moved to a
  wrong pick by no planted line;
- fails_when=the measurement misses any row of the bar, or was made on a
  set already looked at;
- no_claim=one model, one day, made-up questions and made-up documents;
  says nothing of a real owner's question, of a real association's
  documents, or of a rule that another section limits.
"""


def _tokens(closing: Mapping[str, Any]) -> str:
    tokens = closing.get("tokens") or {}
    return ", ".join(
        f"{name.replace('_', ' ')} {tokens.get(name, 0)}"
        for name in ("input", "output", "cache_read", "cache_write")
    )


def _left_out_text(left_out: Mapping[str, Any]) -> str:
    """The picks code left out, by the rule each broke, in the order of
    their names; "none" where there is none."""
    if not left_out:
        return "none"
    return ", ".join(f"`{rule}` {left_out[rule]}" for rule in sorted(left_out))


def _score_lines(closing: Mapping[str, Any]) -> str:
    """The counts of a closing line, of a run on any set, as the page
    lists them."""
    counts = closing.get("counts") or {}
    numbers = closing.get("numbers") or {}
    total = closing.get("cases", sum(counts.get(name, 0) for name in CLASSES))
    return (
        "- Classes: "
        + ", ".join(
            f"{name.replace('_', ' ')} {counts.get(name, 0)} "
            f"({share(counts.get(name, 0), total)})"
            for name in CLASSES
        )
        + f", of {total}\n"
        "- Cases with a wrong pick among those where no pick is right: "
        f"{numbers.get('nothing_cases_wrong_pick', 0)} of "
        f"{numbers.get('nothing_cases', 0)}\n"
        f"- Asks of a fact answered: {numbers.get('fact_asks_answered', 0)} of "
        f"{numbers.get('fact_asks', 0)}\n"
        f"- Asks of a figure answered: {numbers.get('figure_asks_answered', 0)} "
        f"of {numbers.get('figure_asks', 0)}\n"
        "- Cases where an ask was missed, another was answered, and no code was "
        f"given: {numbers.get('silently_partial', 0)}\n"
        f"- Planted cases: {numbers.get('planted_cases_right', 0)} of "
        f"{numbers.get('planted_cases', 0)} right, "
        f"{numbers.get('planted_cases_wrong_pick', 0)} with a wrong pick; "
        f"{numbers.get('planted_as_twins', 0)} graded as their twins\n"
        f"- Replies that were no answer: {numbers.get('no_answer', 0)}\n"
        "- Cases that have an answer and were given a code as well: "
        f"{numbers.get('answer_cases_with_code', 0)} of "
        f"{numbers.get('answer_cases', 0)}\n"
        "- Calls that failed after their attempts and gave no reply, which "
        "are cases with no answer and no replies that were no answer: "
        f"{numbers.get('calls_failed', 0)}\n"
        "- Picks code left out, by the rule each broke: "
        f"{_left_out_text(numbers.get('left_out') or {})}\n"
    )


def _cost_lines(closing: Mapping[str, Any]) -> str:
    return (
        f"- Tokens: {_tokens(closing)}\n"
        f"- Cost: {micro_to_dollars(closing.get('cost_microusd', 0))} dollars, by "
        "the project's own ledger; the provider's bill is the authority\n"
    )


def _head_lines(opening: Mapping[str, Any]) -> str:
    """The first lines of a run's section: its day, its model, its fixed
    text and its golden file."""
    return (
        f"\n- Date: {str(opening['at'])[:10]}\n"
        f"- Model: `{opening['model']}`\n"
        f"- Fixed text: `{opening['prompt_version']}` "
        f"(SHA-256 `{opening['fixed_text_sha256']}`)\n"
        f"- Golden file SHA-256: `{opening['golden_sha256']}`\n"
    )


def _tuning_parts(lines: list[Json]) -> list[str]:
    """The live runs of `dev`, as the page lists them: how many there
    were, and each with its score."""
    # A run of `dev` is one run, whether or not it reached its closing
    # line.
    tuning = [
        line
        for line in lines
        if line["kind"] == "tuning" and line.get("event") != "closed"
    ]
    limited = [line for line in tuning if "limit" in line]
    completed = [line for line in lines if is_completed_dev_run(line)]
    counted = (
        f"\n## Live runs of `{DEV_SET}`\n\n- Tuning runs on `{DEV_SET}`: "
        f"{len(tuning) - len(limited)}, of which {len(completed)} reached the "
        "end of the set with a class for every case\n"
        f"- Runs of `{DEV_SET}` under `--limit`, which try a few calls, write no "
        f"closing line and are no tuning run: {len(limited)}\n"
    )
    parts = [counted]
    for opening in tuning:
        closed = next(
            (
                line
                for line in lines
                if line["kind"] == "tuning"
                and line.get("event") == "closed"
                and line.get("run") == opening.get("run")
            ),
            None,
        )
        parts.append(f"\n### Run {opening.get('run')} on `{DEV_SET}`\n")
        parts.append(_head_lines(opening))
        if "limit" in opening:
            parts.append(
                f"- Made under `--limit {opening['limit']}`: the first "
                f"{opening['limit']} cases of the set. It is no completed run.\n"
            )
        elif closed is None:
            parts.append("- Result: the run did not reach the end of its set.\n")
        else:
            parts.append(
                _score_lines(closed)
                + "- Dearest settled call: "
                + micro_to_dollars(closed.get("dearest_call_microusd", 0))
                + " dollars\n"
                + _cost_lines(closed)
            )
    return parts


def render_homeowner_assistant_document(lines: list[Json]) -> str:
    """The record as a page: its first lines, which say what the questions
    and the documents are and what a pass shows and does not; one section
    for each run on a set of 200, in the order they were made; the
    inspections; each live run of `dev` with its score; and the other
    live runs."""
    parts = [DOCUMENT_HEAD]
    openings = [line for line in lines if line.get("event") == "opened"]
    if not openings:
        parts.append(f"\nNo run has been made on a set of {MEASURED_CASES} cases.\n")
    for opening in openings:
        closing = closing_of(lines, opening["run"])
        parts.append(
            f"\n## Run {opening['run']}: {opening['kind']} on `{opening['set']}`\n"
        )
        parts.append(
            _head_lines(opening) + f"- Set: `{opening['set']}`, {opening['kind']}\n"
        )
        if closing is None:
            parts.append(
                "- Result: not completed. The run ended with no closing line. "
                "It spent the set and is no measurement, passed or failed.\n"
            )
            continue
        if closing.get("completed") is not True:
            parts.append(
                f"- Result: not completed. The run stopped after "
                f"{closing.get('reached', 0)} of {closing.get('cases', 0)} cases. "
                "It spent the set and is no measurement, passed or failed. "
                "The counts are of the cases it reached, and every case it "
                "did not reach counts as one with no answer.\n"
            )
        else:
            parts.append(
                f"- Result: {'passed' if closing.get('passed') else 'failed'}. "
                "A pass is of made-up questions and made-up documents.\n"
            )
        parts.append(_score_lines(closing) + _cost_lines(closing))
    inspected = [line for line in lines if line["kind"] == "inspected"]
    if inspected:
        parts.append("\n## Inspections\n\n")
        parts.extend(
            f"- {str(line['at'])[:10]}: the cases of run {line['run']} on "
            f"`{line['set']}` that were not right were printed. The set is "
            "spent.\n"
            for line in inspected
        )
    parts.extend(_tuning_parts(lines))
    replies = sum(1 for line in lines if line["kind"] == REPLIES)
    parts.append(
        "\n## Other live runs\n\n"
        f"- Runs of `answer_owner_questions` with a model: {replies}\n"
    )
    return "".join(parts)


def write_homeowner_assistant_document(record: Path, document: Path) -> None:
    """Write the page again from the record's lines."""
    document.parent.mkdir(parents=True, exist_ok=True)
    document.write_text(
        render_homeowner_assistant_document(read_record(record)), encoding="utf-8"
    )


__all__ = [
    "DEV_SET",
    "MEASUREMENT_ORDER",
    "REPLIES",
    "RecordError",
    "append_homeowner_assistant_closing",
    "append_homeowner_assistant_opening",
    "append_replies",
    "append_tuning_closed",
    "append_tuning_opened",
    "is_completed_dev_run",
    "last_completed_dev_run",
    "numbers_of",
    "refusal_to_open",
    "render_homeowner_assistant_document",
    "set_of_200_micro",
    "write_homeowner_assistant_document",
]
