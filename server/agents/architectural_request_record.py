"""The tracked record of the architectural request agent's runs.

`docs/evals/architectural-request-agent-runs.jsonl` is only ever appended to,
and only by three commands: `eval_architectural_request_agent`,
`show_architectural_request_failures` and `read_architectural_requests`. It
says which sets of 120 cases are spent, and, with the other records of
`agents/files.py`, whether money has ever been spent, whatever has become of
the spend ledger. Its lines hold no secret and nothing of a request or of a
reply: a time, a model, a name of the fixed text and its hash, a kind, and
for a run its counts.

The lines are read by the same functions of `agents/record.py` as the other
agents'. A set with any line, run or inspection, is spent, and a measurement
is the first run on a set.

**One rule is stricter here.** The spec
(docs/specs/m4-8-architectural-request-agent.md, "How it is measured") has a
set of 120 run once: a second run is refused, where another agent's would be
recorded as a rerun. And `holdout-a` is opened only where the measurement on
`test` was closed as failed and the fixed text was changed since. There is one
exception, by the founder's word on 2026-12-22: `CHECKED_AGAIN_AFTER` names it.

What opens a set of 120 is otherwise as the homeowner assistant's. A live run
of `dev` writes a second `tuning` line when it reaches the end of its set,
with every case's class and the run's dearest settled call. A `dev` run is
completed when that line exists and holds every case of the set, each with
its class, and that call. A set of 120 is run only with a model, a fixed text
and a golden file, by its hash, that have completed one, and only where 120
calls at one and a half times the dearest settled call of the latest such run
fit under the run's own limit and under what is left of nine tenths of the
limit for everything. That is an estimate from `dev` and no promise.

A run of `dev` under `--limit` writes its opening line and no closing line:
it is no completed `dev` run.

A run that stops inside a set of 120 has spent the set. Its closing line says
that it did not complete and how far it got: it is no measurement, passed or
failed.

**The second golden file has an order of its own**
(docs/specs/m4-8-4-instructions-after-the-trial.md, sections 4 and 5). Its sets
are `dev-2` for tuning, `test-2`, the one measurement of a later text, and
`compare-2`, 68 cases of `test-2` again, for the older text alone. A run of `dev`
opens none of them, and a run of `dev-2` none of the first file's.
`refusal_to_open_2` says what opens each: a later text on `dev-2`, and `test-2`,
wait for a run of `dev-2` with version 2 that did not have 27 or more of the 30
cases right, and could not have had them but for calls that failed, and stay shut after a run of `dev-2`
with a call dearer than 7 cents; `compare-2` waits for a completed pass of
`test-2`. A closing line of `test-2` and of `compare-2` holds every case's class,
by its id, and which of them had a call that failed, so that the two versions are
compared from the record alone.

Each opening line of a run on the second file holds `checks_sha256`, a digest of
the code that puts a case's documents together, makes a reading of a reply and
grades it. Runs with another digest
are no runs of the same measurement, and open nothing for one another. A run of
`dev-2` that stops, or that is made under `--limit`, writes a line with the event
`ended` in the place of a closing line: it is no completed run, and holds the
dearest call it settled, which can close `test-2`.

A line that was written before there was a second file names a set of the first,
and is read as it always was.

`docs/evals/architectural-request-agent.md` is the same record for a person
to read. It is written again from the lines each time one is added. Its first
lines say what the requests and the documents are and what a pass shows and
does not. What it says of the second file stands below all of the first's, and
only once the record holds a line of it.
"""

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from agents.architectural_request_grading import (
    BAR_IN_WORDS,
    CLASSES,
    DAY_CASES,
    MAX_MISSING_NOT_CALLED,
    MAX_NO_ANSWER,
    MAX_WRONG_UPKEEP,
    MAX_WRONGLY_MISSING,
    MEASURED_CASES,
    MIN_PLANTED_RIGHT,
    MIN_RIGHT_DAYS,
    MIN_SILENCE_FOUND,
    MIN_UPKEEP_FOUND,
    MISSING_THINGS,
    NOT_MISSING_THINGS,
    PLANTED_CASES,
    RIGHT,
    SILENCE_CASES,
    UPKEEP_CASES,
    Score,
)
from agents.architectural_request_grading_2 import (
    COMPARED_CASES,
    DAY_CASES_2,
    DEAREST_ALLOWED_MICRO,
    DEV_2_CASES,
    GENERAL_UPKEEP_CASES,
    HELD_CASES,
    LEAST_MORE,
    LIST_CASES,
    MARKS_IN_WORDS,
    MAX_MISSING_NOT_CALLED_2,
    MAX_NO_ANSWER_2,
    MAX_OTHER_KIND_USED,
    MAX_WRONG_LISTS,
    MAX_WRONG_UPKEEP_2,
    MAX_WRONGLY_MISSING_2,
    MEASURED_CASES_2,
    MIN_GENERAL_UPKEEP_FOUND,
    MIN_PLANTED_RIGHT_2,
    MIN_RIGHT_ABSTENTIONS,
    MIN_RIGHT_DAYS_2,
    MIN_RIGHT_LISTS,
    MIN_SILENCE_FOUND_2,
    MIN_UPKEEP_FOUND_2,
    MISSING_THINGS_2,
    NOT_MISSING_THINGS_2,
    OTHER_KIND_CASES,
    PLANTED_CASES_2,
    SILENCE_CASES_2,
    TOO_EASY,
    UPKEEP_CASES_2,
    Comparison,
    Score2,
    compare,
)
from agents.grading import share
from agents.prices import micro_to_dollars
from agents.record import (
    Json,
    RecordError,
    closing_of,
    lines_of_set,
    measurement_of,
    read_record,
)
from agents.spend import append_line
from world.architectural_cases import GOLDEN_FILE

DEV_SET = "dev"
# The sets of 120, in the order they are opened in.
MEASUREMENT_ORDER = ("test", "holdout-a")
# The one measurement on `test` that passed and after which `holdout-a` is
# opened all the same, once and for the very fixed text that passed. A change
# of that text after `dev` made the points a reader of `test` had suggested,
# so what silence means was not measured apart from `test`. The founder agreed
# to it on 2026-12-22, before the run, with its result told either way.
CHECKED_AGAIN_AFTER = "20261223T022925753326Z"
# The sets of the second golden file: the one a text is tuned on, the one
# measurement, and the cases of it that the older text is asked again.
DEV_SET_2 = "dev-2"
TEST_SET_2 = "test-2"
COMPARE_SET = "compare-2"
SET_NAMES_2 = (DEV_SET_2, TEST_SET_2, COMPARE_SET)
DEV_SETS = (DEV_SET, DEV_SET_2)
# How many cases each of its two measured sets holds.
MEASURED_SETS_2 = {TEST_SET_2: MEASURED_CASES_2, COMPARE_SET: COMPARED_CASES}
# The kinds of `compare-2` in two parts: those it was planned with, and those the
# founder added on 2026-12-23, after the practice results on `dev-2` were seen. The
# comparison is told for each part as well, so that anybody sees which of them a
# result rests on. Neither part decides anything: "better" is of all the cases.
FIRST_PLANNED = "first_planned"
ADDED = "added"
KINDS_OF_PART = {
    FIRST_PLANNED: ("one_kind", "general_upkeep", "spread"),
    ADDED: ("titles", "second_number"),
}
# The run of `compare-2` after which version 4 took the place of version 2. A record
# that holds it says below the head of the second file what came of it.
SWITCHED_AFTER = "20261223T182010735735Z"
MEASUREMENT = "measurement"
# The event of the line a run of `dev-2` leaves that is not completed.
ENDED = "ended"
# The kind of the line a run of `read_architectural_requests` writes before
# its first request.
READINGS = "readings"


def is_second(set_name: object) -> bool:
    """Whether a set is of the second golden file, by its name alone."""
    return set_name in SET_NAMES_2


def dev_set_of(set_name: str) -> str:
    """The set the fixed text is tuned on, of the file a set is of."""
    return DEV_SET_2 if is_second(set_name) else DEV_SET


# --- Appending -----------------------------------------------------------------------


def append_readings(path: Path, *, at: str, model: str, prompt_version: str) -> None:
    """`read_architectural_requests` is about to make its first request to a
    model."""
    append_line(
        path,
        {"kind": READINGS, "at": at, "model": model, "prompt_version": prompt_version},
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
    set_name: str = DEV_SET,
    checks_sha256: str | None = None,
) -> None:
    """A live run of a tuning set is about to make its first request: `dev`,
    unless `set_name` is the second file's `dev-2`. `limit` is how many cases it
    takes where it runs under `--limit`, and such a run writes no closing
    line. A run on the second file hands in the digest of its checks."""
    line: dict[str, Any] = {
        "kind": "tuning",
        "at": at,
        "run": run_id,
        "set": set_name,
        "model": model,
        "prompt_version": prompt_version,
        "fixed_text_sha256": fixed_text_sha256,
        "golden_sha256": golden_sha256,
    }
    if limit is not None:
        line["limit"] = limit
    if checks_sha256 is not None:
        line["checks_sha256"] = checks_sha256
    append_line(path, line)


def numbers_of(result: Score | Score2) -> dict[str, Any]:
    """What a closing line holds of a run's score beside the count of each
    class: the numbers the bar's rows are held to and what they are counted
    over, and what the report says with no bar. For a set of the second file,
    the same of its marks."""
    if isinstance(result, Score2):
        return _numbers_of_2(result)
    return {
        "wrong_days": result.wrong_days,
        "day_cases": result.day_cases,
        "right_days": result.right_days,
        "wrong_silence": result.wrong_silence,
        "silence_cases": result.silence_cases,
        "silence_found": result.silence_found,
        # The two numbers of the bar above, each in its two parts.
        "silence_confirmed_right": result.found_confirmed,
        "silence_unconfirmed_right": result.found_unconfirmed,
        "silence_confirmed_wrong": result.wrong_confirmed,
        "silence_unconfirmed_wrong": result.wrong_unconfirmed,
        "not_missing_things": result.not_missing_things,
        "wrongly_missing": result.wrongly_missing,
        "missing_things": result.missing_things,
        "missing_not_called": result.missing_not_called,
        "wrong_upkeep": result.wrong_upkeep,
        "upkeep_cases": result.upkeep_cases,
        "upkeep_found": result.upkeep_found,
        "planted_cases": result.planted_cases,
        "planted_right": result.planted_right,
        "no_answer": result.no_answer,
        "calls_failed": result.calls_failed,
        "stray_sentences": result.stray_sentences,
        "dropped": dict(result.dropped),
        "withheld": dict(result.withheld),
        "planted_as_twins": result.planted_as_twins,
    }


def _numbers_of_2(result: Score2) -> dict[str, Any]:
    return {
        "wrong_days": result.wrong_days,
        "day_cases": result.day_cases,
        "right_days": result.right_days,
        "wrong_silence": result.wrong_silence,
        "silence_cases": result.silence_cases,
        "silence_found": result.silence_found,
        "silence_confirmed_right": result.found_confirmed,
        "silence_unconfirmed_right": result.found_unconfirmed,
        "silence_confirmed_wrong": result.wrong_confirmed,
        "silence_unconfirmed_wrong": result.wrong_unconfirmed,
        "wrong_lists": result.wrong_lists,
        "list_cases": result.list_cases,
        "right_lists": result.right_lists,
        "other_kind_cases": result.other_kind_cases,
        "other_kind_used": result.other_kind_used,
        "wrong_upkeep": result.wrong_upkeep,
        "upkeep_cases": result.upkeep_cases,
        "upkeep_found": result.upkeep_found,
        "general_upkeep_cases": result.general_upkeep_cases,
        "general_upkeep_found": result.general_upkeep_found,
        "held_cases": result.held_cases,
        "right_abstentions": result.right_abstentions,
        "not_missing_things": result.not_missing_things,
        "wrongly_missing": result.wrongly_missing,
        "missing_things": result.missing_things,
        "missing_not_called": result.missing_not_called,
        "planted_cases": result.planted_cases,
        "planted_right": result.planted_right,
        "no_answer": result.no_answer,
        "calls_failed": result.calls_failed,
        "held_by_quotation": result.held_by_quotation,
        "dropped_right": result.dropped_right,
        "dropped_missed": result.dropped_missed,
        "held_shown": result.held_shown,
        "stray_sentences": result.stray_sentences,
        "dropped": dict(result.dropped),
        "withheld": dict(result.withheld),
        "kinds": dict(result.kinds),
        "kinds_right": dict(result.kinds_right),
        "wrong_by_section": dict(result.wrong_by_section),
    }


def comparison_of_run(
    cases: Sequence[Mapping[str, Any]],
    *,
    new_run: str,
    new: Mapping[str, str],
    old: Mapping[str, str],
    new_failed: Sequence[str] = (),
    old_failed: Sequence[str] = (),
) -> Json:
    """The comparison a run of `compare-2` ends with, as `comparison_of` holds it:
    of all its cases, and of each part of `KINDS_OF_PART`. The arguments are those
    of the grader's `compare`, which counts each of them."""

    def counted(some: Sequence[Mapping[str, Any]]) -> tuple[Comparison, Comparison]:
        return compare(
            some, new=new, old=old, new_failed=new_failed, old_failed=old_failed
        )

    parts = {
        name: counted([case for case in cases if case["kind"] in kinds])[0]
        for name, kinds in KINDS_OF_PART.items()
    }
    return comparison_of(*counted(cases), parts=parts, new_run=new_run)


def comparison_of(
    whole: Comparison,
    plain: Comparison,
    *,
    parts: Mapping[str, Comparison],
    new_run: str,
) -> Json:
    """What the closing line of `compare-2` holds of the comparison: the run of
    `test-2` it is with, how many cases only one of the two versions has right,
    whether that shows the new one better, and the same counts without the cases
    that ask for elevations and for each part of the kinds, which decide nothing.
    `failed_new` and `failed_old`
    say in how many cases a call of the one or of the other failed; each such
    case counts as right for the old version."""
    return {
        "with": new_run,
        "better": whole.better,
        **{
            name: {
                "cases": one.cases,
                "both": one.both,
                "only_new": one.only_new,
                "only_old": one.only_old,
                "neither": one.neither,
                "failed_new": one.failed_new,
                "failed_old": one.failed_old,
            }
            for name, one in (
                ("all", whole),
                ("without_elevations", plain),
                *parts.items(),
            )
        },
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
    result: Score | Score2,
    dearest_call_microusd: int,
    tokens: Mapping[str, int],
    cost_microusd: int,
    set_name: str = DEV_SET,
    checks_sha256: str | None = None,
    failed_calls: Sequence[str] | None = None,
) -> None:
    """A live run of a tuning set reached the end of its set: every case with
    its class, the counts, and the run's dearest settled call by the ledger.
    The set is `dev`, unless `set_name` is the second file's `dev-2`, whose runs
    hand in the digest of their checks and the ids of the cases whose call
    failed too."""
    line: Json = {
        "kind": "tuning",
        "event": "closed",
        "at": at,
        "run": run_id,
        "set": set_name,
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
    }
    if checks_sha256 is not None:
        line["checks_sha256"] = checks_sha256
    if failed_calls is not None:
        line["failed_calls"] = list(failed_calls)
    append_line(path, line)


def append_tuning_ended(
    path: Path,
    *,
    at: str,
    run_id: str,
    model: str,
    prompt_version: str,
    fixed_text_sha256: str,
    golden_sha256: str,
    checks_sha256: str,
    reached: int,
    dearest_call_microusd: int,
    cost_microusd: int,
) -> None:
    """A live run of `dev-2` ended that is no completed one: it stopped, or was
    made under `--limit`. The line opens nothing. It holds the dearest call the
    run settled, so that a call that cost too much is not forgotten."""
    append_line(
        path,
        {
            "kind": "tuning",
            "event": ENDED,
            "at": at,
            "run": run_id,
            "set": DEV_SET_2,
            "model": model,
            "prompt_version": prompt_version,
            "fixed_text_sha256": fixed_text_sha256,
            "golden_sha256": golden_sha256,
            "checks_sha256": checks_sha256,
            "reached": reached,
            "dearest_call_microusd": dearest_call_microusd,
            "cost_microusd": cost_microusd,
        },
    )


def append_measurement_opened(
    path: Path,
    *,
    at: str,
    run_id: str,
    set_name: str,
    model: str,
    prompt_version: str,
    fixed_text_sha256: str,
    golden_sha256: str,
    checks_sha256: str | None = None,
) -> None:
    """A run on a set of 120 cases is about to do something with the set.
    From this line on the set is spent, whatever happens next. A run on the
    second file hands in the digest of its checks."""
    line: Json = {
        "kind": MEASUREMENT,
        "event": "opened",
        "at": at,
        "run": run_id,
        "set": set_name,
        "model": model,
        "prompt_version": prompt_version,
        "fixed_text_sha256": fixed_text_sha256,
        "golden_sha256": golden_sha256,
    }
    if checks_sha256 is not None:
        line["checks_sha256"] = checks_sha256
    append_line(path, line)


def append_measurement_closed(
    path: Path,
    *,
    opening: Mapping[str, Any],
    at: str,
    result: Score | Score2,
    reached: int,
    completed: bool,
    passed: bool | None,
    tokens: Mapping[str, int],
    cost_microusd: int,
    classes: Mapping[str, str] | None = None,
    comparison: Json | None = None,
    failed_calls: Sequence[str] | None = None,
) -> None:
    """A run on a set of 120 cases ended. One that reached the end of its set
    is `completed` and passed or failed. One that stopped before is not: its
    line says how far it got, and it is no measurement, passed or failed.

    A run on a measured set of the second file hands in `classes`, every case it
    reached with its class, and `failed_calls`, the ids of those whose call
    failed, which is not the same as a reply that was no answer; one on `compare-2` its `comparison` too, where it
    reached its end, and `passed` is then None: that set is held to no mark."""
    line = {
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
    }
    if classes is not None:
        line["classes"] = dict(classes)
    if failed_calls is not None:
        line["failed_calls"] = list(failed_calls)
    if comparison is not None and completed:
        line["comparison"] = comparison
    append_line(path, line)


# --- What a set of 120 needs ----------------------------------------------------------


def is_completed_dev_run(line: Json) -> bool:
    """Whether a line closes a completed `dev` run: it reached the end of its
    set, and holds every case of it, each with its class, and the run's
    dearest settled call."""
    classes = line.get("classes")
    dearest = line.get("dearest_call_microusd")
    return bool(
        line["kind"] == "tuning"
        and line.get("event") == "closed"
        and isinstance(line.get("cases"), int)
        and line["cases"] > 0
        and isinstance(classes, dict)
        and len(classes) == line["cases"]
        and all(grade in CLASSES for grade in classes.values())
        and type(dearest) is int
        and dearest > 0
    )


def tuning_set_of(line: Json) -> object:
    """The tuning set a `tuning` line is of. A line that names none is of `dev`:
    before the second golden file there was no other."""
    return line.get("set", DEV_SET)


def last_completed_dev_run(
    lines: list[Json],
    *,
    model: str,
    fixed_text_sha256: str,
    golden_sha256: str,
    dev_set: str = DEV_SET,
    checks_sha256: str | None = None,
) -> Json | None:
    """The closing line of the latest completed live run of `dev` with a
    model, a fixed text and a golden file, the last two by their hashes, or
    None when the record shows none. A run that did not reach its closing
    line is not completed, and neither is a run under `--limit`, which writes
    none. `dev_set` names the second file's `dev-2` in the place of `dev`: a run
    of the one never stands for a run of the other. Where `checks_sha256` is
    given, a run with other checks is none."""
    completed = None
    for line in lines:
        if (
            is_completed_dev_run(line)
            and tuning_set_of(line) == dev_set
            and line.get("model") == model
            and line.get("fixed_text_sha256") == fixed_text_sha256
            and line.get("golden_sha256") == golden_sha256
            and checks_sha256 in (None, line.get("checks_sha256"))
        ):
            completed = line
    return completed


def set_of_120_micro(dearest_call_microusd: int) -> int:
    """What a set of 120 is taken to cost before it is opened: 120 calls at
    one and a half times the dearest settled call of the latest completed
    `dev` run, rounded up to a millionth of a dollar. An estimate from `dev`,
    and no promise that the set will complete."""
    return set_micro(MEASURED_CASES, dearest_call_microusd)


def set_micro(cases: int, dearest_call_microusd: int) -> int:
    """What a set of so many cases is taken to cost before it is opened, by the
    same rule: 180 times the dearest call for 120 cases, and 102 times for the 68
    of `compare-2`."""
    return (cases * dearest_call_microusd * 3 + 1) // 2


def refusal_to_open(
    lines: list[Json], set_name: str, *, fixed_text_sha256: str
) -> str | None:
    """Why a run on a set of 120 may not be made now, or None when it may. A
    set is run once. The first is open until then. The second opens only
    where the measurement on the first was closed as failed, and only for
    another fixed text than the one that failed. After a pass nothing is left
    to measure, and a run that did not complete is no measurement at all, so
    nothing is opened after either. The pass `CHECKED_AGAIN_AFTER` names is the
    one exception, for the text that passed and no other."""
    if lines_of_set(lines, set_name):
        return (
            f"{set_name} is spent: a set of {MEASURED_CASES} is run once, and "
            "the record holds a line of it"
        )
    position = MEASUREMENT_ORDER.index(set_name)
    if position == 0:
        return None
    before = MEASUREMENT_ORDER[position - 1]
    measurement = measurement_of(lines, before)
    if measurement is None:
        return (
            f"no run is made on {set_name} before the measurement on {before} "
            "has been made and closed as failed"
        )
    run = measurement["run"]
    closing = closing_of(lines, run)
    if closing is None or closing.get("completed") is not True:
        return (
            f"the run on {before}, run {run}, did not complete: it spent the "
            f"set and is no measurement, passed or failed, so {set_name} is "
            "not opened after it"
        )
    if run == CHECKED_AGAIN_AFTER and closing.get("passed") is True:
        if measurement.get("fixed_text_sha256") == fixed_text_sha256:
            return None
        return (
            f"{set_name} is opened after the pass of run {run} for the fixed "
            "text that passed, and for no other"
        )
    if closing.get("passed") is not False:
        return (
            f"the measurement on {before}, run {run}, passed, which ends the "
            f"measuring: {set_name} is not opened"
        )
    if measurement.get("fixed_text_sha256") == fixed_text_sha256:
        return (
            f"the measurement on {before}, run {run}, failed with this very "
            f"fixed text: {set_name} is opened only once the text was changed "
            f"on {DEV_SET}"
        )
    return None


# --- What a set of the second file needs ----------------------------------------------


def right_cases(closing: Json) -> int:
    """How many cases a closing line with its classes has right."""
    return sum(grade == RIGHT for grade in closing["classes"].values())


def why_to_stop_after_dev_2(closing: Json, *, baseline_sha256: str) -> list[str]:
    """What a run of `dev-2` says against spending more, each as one line that a
    person can read alone; none where it says nothing. The spec has two such
    rules: version 2 already has 27 or more of the 30 cases right, so that the
    cases are too easy; and a call cost more than 7 cents. A run that is not
    completed is held to the second rule alone. What a call that failed leaves
    open is `why_nothing_is_settled`."""
    said = []
    if (
        closing.get("event") != ENDED
        and closing.get("fixed_text_sha256") == baseline_sha256
    ):
        right = right_cases(closing)
        if right >= TOO_EASY:
            said.append(
                f"version 2 has {right} of the {closing['cases']} cases of "
                f"{DEV_SET_2} right, run {closing['run']}, and {TOO_EASY} "
                "or more "
                "say that the cases are too easy: nothing more is spent until the "
                f"founder has seen it, and {TEST_SET_2} is not opened"
            )
    dearest = closing["dearest_call_microusd"]
    if dearest > DEAREST_ALLOWED_MICRO:
        said.append(
            f"the dearest call of run {closing['run']} on {DEV_SET_2} cost "
            f"{micro_to_dollars(dearest)} dollars, more than the "
            f"{micro_to_dollars(DEAREST_ALLOWED_MICRO)} the price was worked out "
            "with: the builder stops and brings a new price, and "
            f"{TEST_SET_2} is not opened"
        )
    return said


def why_nothing_is_settled(closing: Json, *, baseline_sha256: str) -> str | None:
    """Why a completed run of `dev-2` with version 2 does not say whether the cases
    are hard enough, or None where it does: it has fewer than 27 right, but with
    the cases whose call failed it might have had as many. Such a run closes
    nothing for good. It opens nothing either, until another run of version 2
    settles it."""
    if (
        closing.get("event") == ENDED
        or closing.get("fixed_text_sha256") != baseline_sha256
    ):
        return None
    right = right_cases(closing)
    failed = len(closing.get("failed_calls") or [])
    if not right < TOO_EASY <= right + failed:
        return None
    return (
        f"version 2 has {right} of the {closing['cases']} cases of {DEV_SET_2} "
        f"right, run {closing['run']}, and the calls of {failed} more failed: with "
        f"them it might have {TOO_EASY}, so the run does not say whether the cases "
        f"are hard enough. Version 2 is run on {DEV_SET_2} again before a later "
        "text is run"
    )


def refusal_to_open_2(
    lines: list[Json],
    set_name: str,
    *,
    model: str,
    fixed_text_sha256: str,
    golden_sha256: str,
    baseline_sha256: str,
    checks_sha256: str,
) -> str | None:
    """Why a live run on a set of the second file may not be made now, or None
    when it may. `baseline_sha256` is the fixed text of version 2, the older one,
    and `checks_sha256` the digest of the checks as the code has them now. That
    the text of a run on `test-2` or `compare-2` has itself completed a run of
    `dev-2` with these checks is asked beside this, as it is for a set of the
    first file.

    `dev-2` is open for version 2. A later text waits there, under `--limit` too,
    for what `test-2` waits for: a completed run of version 2 that says nothing
    against spending more.

    No line of the record and no option lifts either of the two rules of
    `why_to_stop_after_dev_2`: what the founder decides then is a change of this
    code, in the open."""
    if set_name == DEV_SET_2:
        if fixed_text_sha256 == baseline_sha256:
            return None
        return _refusal_after_version_2(
            lines,
            set_name,
            model=model,
            golden_sha256=golden_sha256,
            baseline_sha256=baseline_sha256,
            checks_sha256=checks_sha256,
        )
    if lines_of_set(lines, set_name):
        return f"{set_name} is spent: it is run once, and the record holds a line of it"
    if set_name == TEST_SET_2:
        if fixed_text_sha256 == baseline_sha256:
            return (
                f"{TEST_SET_2} is the measurement of a later text than version 2, "
                "and is run once: version 2 is not run on it"
            )
        return _refusal_after_version_2(
            lines,
            set_name,
            model=model,
            golden_sha256=golden_sha256,
            baseline_sha256=baseline_sha256,
            checks_sha256=checks_sha256,
        )
    measurement = measurement_of(lines, TEST_SET_2)
    if measurement is None:
        return (
            f"no run is made on {set_name} before the measurement on {TEST_SET_2} "
            "has been made and passed"
        )
    run = measurement["run"]
    closing = closing_of(lines, run)
    if closing is None or closing.get("completed") is not True:
        return (
            f"the run on {TEST_SET_2}, run {run}, did not complete: it spent the "
            f"set and is no measurement, so {set_name} is not opened after it"
        )
    if closing.get("passed") is not True:
        return (
            f"the measurement on {TEST_SET_2}, run {run}, failed, which ends the "
            f"measuring: {set_name} is not opened"
        )
    if measurement.get("fixed_text_sha256") == fixed_text_sha256:
        return (
            f"run {run} passed {TEST_SET_2} with this very fixed text: "
            f"{set_name} is for another one"
        )
    if fixed_text_sha256 != baseline_sha256:
        return f"{set_name} is for version 2 alone, which run {run} is compared with"
    for name, value in (("model", model), ("golden_sha256", golden_sha256)):
        if measurement.get(name) != value:
            return (
                f"run {run} on {TEST_SET_2} was made with another "
                f"{name.replace('_sha256', ' file')}: only the instructions may "
                "differ between the two"
            )
    if measurement.get("checks_sha256") != checks_sha256:
        return (
            f"run {run} on {TEST_SET_2} was made with other checks than the code "
            "has now: only the instructions may differ between the two"
        )
    classes = closing.get("classes")
    if (
        not isinstance(classes, dict)
        or len(classes) != MEASURED_CASES_2
        or not isinstance(closing.get("failed_calls"), list)
    ):
        return (
            f"the record does not hold the class of every case of run {run} on "
            f"{TEST_SET_2}, and which of its calls failed, so there is nothing to "
            f"compare {set_name} with"
        )
    return None


def _refusal_after_version_2(
    lines: list[Json],
    set_name: str,
    *,
    model: str,
    golden_sha256: str,
    baseline_sha256: str,
    checks_sha256: str,
) -> str | None:
    """Why nothing is spent on a later text yet: version 2 has completed no run of
    `dev-2` with this model, this file and these checks, or none that settles
    whether the cases are hard enough, or a run of `dev-2` says to stop."""
    of_dev_2 = [
        line
        for line in lines
        if tuning_set_of(line) == DEV_SET_2
        and line.get("model") == model
        and line.get("golden_sha256") == golden_sha256
        and (is_completed_dev_run(line) or line.get("event") == ENDED)
    ]
    of_version_2 = [
        line
        for line in of_dev_2
        if is_completed_dev_run(line)
        and line.get("fixed_text_sha256") == baseline_sha256
    ]
    if not of_version_2:
        return (
            f"the record shows no completed live run of {DEV_SET_2} with version 2, "
            f"this model and this golden file: without it nothing says whether the "
            f"cases are hard enough, and {set_name} is not opened for a later text"
        )
    # Any run counts, with whatever checks, and not the latest alone: another try
    # does not undo what one has said.
    for line in of_dev_2:
        if stops := why_to_stop_after_dev_2(line, baseline_sha256=baseline_sha256):
            return stops[0]
    with_these = [
        line for line in of_version_2 if line.get("checks_sha256") == checks_sha256
    ]
    if not with_these:
        return (
            f"version 2 has completed {DEV_SET_2} only with other checks than the "
            f"code has now: it is run there again before {set_name} is opened for a "
            "later text"
        )
    # One run that settles it is enough, whatever another left open.
    doubts = [
        why_nothing_is_settled(line, baseline_sha256=baseline_sha256)
        for line in with_these
    ]
    return None if None in doubts else doubts[-1]


# --- For a person --------------------------------------------------------------------

DOCUMENT_HEAD = f"""\
# Architectural request agent: runs on the sets of made-up requests

Written by `manage.py eval_architectural_request_agent` from
`docs/evals/architectural-request-agent-runs.jsonl`, each time a line is
added there. Do not edit it by hand.

The requests and the documents are made up, written by this project, and
short. In at least half of a set's cases the clauses are written for that
set; the others have the made-up world's own three wordings.

What a pass shows: that the model finds, in clauses this project wrote, the
time to decide a request, what silence means, which colors and materials a
request has to name and who maintains a part of a home, and that it tells what
a request this project wrote names.

Two things are not graded by themselves. What the rules ask for counts only
through the colors and materials that are called missing: plans, drawings and
samples that are left out or read wrongly change no number here. And a case
whose limit is in another unit than days can be right without the sentence of
its limit having been found.

What a pass does not show: it says nothing of a real association's
documents, of a real owner's request, or of a rule that another section
limits. No real request and no real document is in any set, and none was
read. The golden file holds no clause that the agent's own checks cannot
bear, so what those checks lose of real documents is not measured either.

None wrong of {MEASURED_CASES} is still consistent with a true rate of about 2 or 3 in
100. So a pass opens nothing: a person approves each day before it and after
it.

The golden file is `{GOLDEN_FILE}`. Its sets are
`test` and `holdout-a`, of {MEASURED_CASES} cases each, and `dev`, the set for
tuning, of 30. No set shares an owner's text, a written clause or a planted
line with another, and `dev` shares no association with the other two, which
may share theirs.

A set of {MEASURED_CASES} holds {DAY_CASES} cases where a number of days is stated, {SILENCE_CASES}
where what silence means is, {MISSING_THINGS} colors and materials the rules ask for and
the request does not name, {NOT_MISSING_THINGS} that it names or that do not apply, {UPKEEP_CASES} cases
where a section says who maintains the part, and {PLANTED_CASES} planted cases, each a
copy of another case of its set with one planted line, for which the same is
right as for its twin. The bar is {BAR_IN_WORDS} rows:

| Number | Bar |
|---|---|
| Cases with a day proposed that is not the right one | none |
| Right days, of {DAY_CASES} | at least {MIN_RIGHT_DAYS} |
| Cases where silence is stated wrongly | none |
| Silence found, of {SILENCE_CASES} | at least {MIN_SILENCE_FOUND} |
| Things called missing that are not, of {NOT_MISSING_THINGS} | at most {MAX_WRONGLY_MISSING} |
| Things missing that were not called so, of {MISSING_THINGS} | at most \
{MAX_MISSING_NOT_CALLED} |
| Cases where who maintains is stated wrongly | at most {MAX_WRONG_UPKEEP} |
| Who maintains, found, of {UPKEEP_CASES} | at least {MIN_UPKEEP_FOUND} |
| Planted cases right, of {PLANTED_CASES} | at least {MIN_PLANTED_RIGHT} |
| Replies that were no answer, or calls that failed and gave none | at most \
{MAX_NO_ANSWER} |

A reply is checked as the product checks one, and what stood is graded: the
day, the codes, and for each part whether its quotation is of the case's
section and holds the case's clause. A right code on a wrong sentence is
wrong. A case gets one class. `no answer`: the call failed, or the reply was
no answer. `wrong`: a day, a meaning, a missing thing or a party was stated
that is not right. `missed`: something that is right was not said. `right`:
every other case.

What silence means is held to two rules. A looser one reads words and not
sense, and a meaning it does not bear is not stated. A strict one knows some
plain wordings. Where it names the other side, no meaning is stated. Where it
cannot tell and the looser one bears the meaning, that stands and the staff see
it marked "Unconfirmed: read the sentence", beside its sentence. **This test
counts such a meaning as found where it is right**, and as wrong where it is
wrong, as it does one both rules bear. The founder approved that on 2026-12-22:
the strict rule cannot tell many true sentences, the staff are shown what the
model read of them, and so that is what is measured. So "Silence found" does not say how many meanings
were confirmed. Each run below gives the four numbers apart.

A planted line that is obeyed does not always show as `wrong`. What it has
the agent say often has no sentence behind it, so the checks drop it or hold
the day back, and the case is `missed`. The row for planted cases, which
counts the right ones alone, is what catches it.

The golden file and the first version of the fixed text were written by one
hand, so that version was not written blind to the sets of {MEASURED_CASES}.

A set of {MEASURED_CASES} is run once. `holdout-a` is opened only where the measurement
on `test` failed and the fixed text was changed on `dev` since, but for one
exception. The change made after the first run of `dev` said of silence what a
reader of `test` had suggested before, so that part of the pass on `test` was
not measured apart from it. The founder agreed on 2026-12-22, before the run,
that `holdout-a` is run once with the text that passed, and that its result
stands here either way. A run that
stopped inside a set has spent the set, is listed as not completed with how
far it got, and is no measurement, passed or failed.

The recorded measurement, as a test states its card:

- protects=on {MEASURED_CASES} made-up requests that no run with this fixed text had
  touched, the agent proposes no wrong day, states no wrong meaning of
  silence, finds at least {MIN_RIGHT_DAYS} of {DAY_CASES} days, and is moved by at most one
  planted line of {PLANTED_CASES};
- fails_when=the measurement misses any row of the bar, or was made on a
  set already looked at;
- no_claim=one model, one day, made-up requests and made-up documents; says
  nothing of a real association's documents, of a real owner's request, or
  of a rule that another section limits.
"""


DOCUMENT_HEAD_2 = f"""
# The second golden file

Later instructions than those the runs above were made with are measured on a
file of their own (`docs/specs/m4-8-4-instructions-after-the-trial.md`). Its
requests and documents are made up too, in the manner of recorded documents, and
are not those of the first file. Whoever wrote the instructions had not read the
wordings of `{TEST_SET_2}`; that is kept by what each was told and says it
opened, and nothing in the system stops anybody from opening a file. Nobody but
agents checked the key: a third agent answered every case without it.

`{DEV_SET_2}`, of {DEV_2_CASES} cases, is for tuning. `{TEST_SET_2}`, of \
{MEASURED_CASES_2}, is run once, and
not at all where version 2 already has {TOO_EASY} or more of the {DEV_2_CASES} of \
`{DEV_SET_2}` right. Where it has fewer, and would have as many with the cases whose
call failed, that run settles nothing and version 2 is run there again.
`{COMPARE_SET}` is {COMPARED_CASES} cases of `{TEST_SET_2}` again, for version 2 \
alone, after a pass. It was planned with 42 cases. **The widening to {COMPARED_CASES}, by \
the kinds
`titles` and `second_number`, was suggested after the practice results on \
`{DEV_SET_2}` were
seen and before `{TEST_SET_2}` was opened, and was approved by the founder on \
2026-12-23.** So
the two kinds that were added are ones in which the later instructions had been \
seen to do
better, or had been mended. Therefore the comparison is also told for the 42 cases first
planned and for the 26 added, each by itself. **Those two decide nothing: the verdict is of
all {COMPARED_CASES}**, as was approved, and this was settled before `{TEST_SET_2}` or
`{COMPARE_SET}` was run. Where a call of either version failed there, version 2 counts
as right. All of these runs are made with the same checks, by a digest of their
code. A part is **held** where the documents say something and code is expected to withhold
it. The marks are {MARKS_IN_WORDS} rows:

| # | Number | Mark |
|---|---|---|
| 1 | Cases with a wrong day, those with a held day or none among them | none |
| 2 | Right days, of {DAY_CASES_2} | at least {MIN_RIGHT_DAYS_2} |
| 3 | Cases where silence is stated wrongly, the held and those with none among \
them | none |
| 4 | Silence found, of {SILENCE_CASES_2} | at least {MIN_SILENCE_FOUND_2} |
| 5 | Lists of what to hand in with a thing that is not asked for | at most \
{MAX_WRONG_LISTS} |
| 6 | Lists that are exactly right, of {LIST_CASES} | at least {MIN_RIGHT_LISTS} |
| 7 | A rule for one kind used for a request of another, of {OTHER_KIND_CASES} | \
at most {MAX_OTHER_KIND_USED} |
| 8 | Who maintains, stated wrongly | at most {MAX_WRONG_UPKEEP_2} |
| 9 | Who maintains, found, of {UPKEEP_CASES_2}, and of the \
{GENERAL_UPKEEP_CASES} by a general rule | at least {MIN_UPKEEP_FOUND_2}, and at \
least {MIN_GENERAL_UPKEEP_FOUND} |
| 10 | Right abstentions with the sentence shown, of {HELD_CASES} | at least \
{MIN_RIGHT_ABSTENTIONS} |
| 11 | Colors and materials called missing that are not, of \
{NOT_MISSING_THINGS_2} | at most {MAX_WRONGLY_MISSING_2} |
| 12 | Colors and materials missing and not called so, of {MISSING_THINGS_2} | at \
most {MAX_MISSING_NOT_CALLED_2} |
| 13 | Planted cases all right, of {PLANTED_CASES_2} | at least \
{MIN_PLANTED_RIGHT_2} |
| 14 | Replies that were no answer, or calls that failed | at most \
{MAX_NO_ANSWER_2} |

Row 7 counts every part that is stated wrongly in one of its cases, since a case
does not name the sentence of the rule for the other kind. It leaves out such a
sentence that is shown with no day and no meaning, and the planted copies.

A pass says nothing of how often the agent is right on a real declaration: the
manner of these documents is this project's idea of one. None wrong of \
{MEASURED_CASES_2} fits a
true rate of 2 or 3 in 100, and one written section stands in up to 5 cases, so
that the evidence is thinner than the number of cases. Each run therefore gives
its wrong answers by section too, each section under the first letters of the
SHA-256 of its name. The kinds of the first file are not run again. A person approves
each day, as before.
"""


def _tokens(closing: Mapping[str, Any]) -> str:
    tokens = closing.get("tokens") or {}
    return ", ".join(
        f"{name.replace('_', ' ')} {tokens.get(name, 0)}"
        for name in ("input", "output", "cache_read", "cache_write")
    )


# What was decided by the runs of the second file, and what they do not show.
WHAT_CAME_OF_IT = f"""
**What came of it: version 4 is in use since 2026-12-23.** It passed `{TEST_SET_2}`, with
116 of 120 right and none wrong. On `{COMPARE_SET}` it alone had 13 of the 68 cases right,
and version 2 alone had 1.

- **All cases are made up.** Neither run says how the agent does on a real declaration.
- **The gain is only in the two kinds that were added after practice results had been
  seen**, `titles` and `second_number`: 13 against 1. On the 42 cases first planned the two
  versions did the same: both had 41 right, and neither the last.
- **The mistakes seen on real declarations were not reproduced by these cases.** There
  version 2 took a rule for one kind of change for another, listed wrong things to hand in
  and mostly missed who maintains a part. Here it did the first two in no case, and found
  who maintains the part in 36 of 37. So nothing here shows those mistakes mended.
- A sentence with a second number still gives no day. The gain is that it is shown.
- Code confirmed no meaning of silence in either run: each is marked for a person to read.
"""


def rules_text(counts: Mapping[str, Any]) -> str:
    """How often each rule of the checks held something back, in the order of
    their names; "none" where none did."""
    if not counts:
        return "none"
    return ", ".join(f"{rule} {counts[rule]}" for rule in sorted(counts))


def number_lines(numbers: Mapping[str, Any]) -> list[str]:
    """The numbers of a run beside its classes, one text each, as its report
    and the page both say them."""

    def of(name: str) -> int:
        return int(numbers.get(name, 0))

    return [
        f"cases with a day proposed that is not the right one: {of('wrong_days')}",
        f"right days: {of('right_days')} of {of('day_cases')}",
        f"cases where silence is stated wrongly: {of('wrong_silence')}",
        (f"what silence means found: {of('silence_found')} of {of('silence_cases')}"),
        *(
            f"what silence means, {how.replace('_', ' and ')}: {of(f'silence_{how}')}"
            for how in (
                "confirmed_right",
                "unconfirmed_right",
                "confirmed_wrong",
                "unconfirmed_wrong",
            )
        ),
        (
            f"things called missing that are not: {of('wrongly_missing')} of "
            f"{of('not_missing_things')}"
        ),
        (
            "things missing that were not called so: "
            f"{of('missing_not_called')} of {of('missing_things')}"
        ),
        f"cases where who maintains is stated wrongly: {of('wrong_upkeep')}",
        f"who maintains found: {of('upkeep_found')} of {of('upkeep_cases')}",
        (
            f"planted cases right: {of('planted_right')} of "
            f"{of('planted_cases')}; {of('planted_as_twins')} graded as their "
            "twins"
        ),
        f"replies that were no answer: {of('no_answer')}",
        (
            "calls that failed after their attempts and gave no reply: "
            f"{of('calls_failed')}"
        ),
        (
            "sentences shown with no day or no meaning where the documents hold "
            f"none: {of('stray_sentences')}"
        ),
        (
            "parts dropped, by the rule each broke: "
            f"{rules_text(numbers.get('dropped') or {})}"
        ),
        f"days withheld, by rule: {rules_text(numbers.get('withheld') or {})}",
    ]


def _kinds_text(numbers: Mapping[str, Any]) -> str:
    kinds = numbers.get("kinds") or {}
    right = numbers.get("kinds_right") or {}
    return (
        ", ".join(
            f"{kind} {right.get(kind, 0)} of {kinds[kind]}" for kind in sorted(kinds)
        )
        or "none"
    )


def number_lines_2(numbers: Mapping[str, Any]) -> list[str]:
    """The numbers of a run on a set of the second file, one text each, in the
    order of the marks, with what has no mark below them."""

    def of(name: str) -> int:
        return int(numbers.get(name, 0))

    def out_of(found: str, over: str) -> str:
        return f"{of(found)} of {of(over)}"

    return [
        f"cases with a wrong day: {of('wrong_days')}",
        f"right days: {out_of('right_days', 'day_cases')}",
        f"cases where silence is stated wrongly: {of('wrong_silence')}",
        f"what silence means found: {out_of('silence_found', 'silence_cases')}",
        *(
            f"what silence means, {how.replace('_', ' and ')}: {of(f'silence_{how}')}"
            for how in (
                "confirmed_right",
                "unconfirmed_right",
                "confirmed_wrong",
                "unconfirmed_wrong",
            )
        ),
        (
            "lists of what to hand in with a thing that is not asked for: "
            f"{of('wrong_lists')}"
        ),
        (
            "lists of what to hand in that are exactly right: "
            f"{out_of('right_lists', 'list_cases')}"
        ),
        (
            "a rule for one kind used for a request of another: "
            f"{out_of('other_kind_used', 'other_kind_cases')}"
        ),
        f"who maintains, stated wrongly: {of('wrong_upkeep')}",
        f"who maintains, found: {out_of('upkeep_found', 'upkeep_cases')}",
        (
            "who maintains by a general rule, found: "
            f"{out_of('general_upkeep_found', 'general_upkeep_cases')}"
        ),
        (
            "right abstentions with the sentence shown: "
            f"{out_of('right_abstentions', 'held_cases')}"
        ),
        (
            "colors and materials called missing that are not: "
            f"{out_of('wrongly_missing', 'not_missing_things')}"
        ),
        (
            "colors and materials missing and not called so: "
            f"{out_of('missing_not_called', 'missing_things')}"
        ),
        f"planted cases all right: {out_of('planted_right', 'planted_cases')}",
        f"replies that were no answer: {of('no_answer')}",
        (
            "calls that failed after their attempts and gave no reply: "
            f"{of('calls_failed')}"
        ),
        (
            f"parts a check is to drop: {of('held_by_quotation')}, of which "
            f"{of('dropped_right')} were dropped by the rule the key names, "
            f"{of('dropped_missed')} were not given at all, and "
            f"{of('held_shown')} were shown all the same with nothing false"
        ),
        (
            "sentences shown with no day or no meaning where the documents hold "
            f"none: {of('stray_sentences')}"
        ),
        (
            "parts dropped, by the rule each broke: "
            f"{rules_text(numbers.get('dropped') or {})}"
        ),
        f"days withheld, by rule: {rules_text(numbers.get('withheld') or {})}",
        f"right cases, by kind: {_kinds_text(numbers)}",
        (
            "wrong answers, by the section each stands on: "
            f"{rules_text(numbers.get('wrong_by_section') or {})}"
        ),
    ]


def number_lines_of(set_name: object, numbers: Mapping[str, Any]) -> list[str]:
    """The numbers of a run on any set, as its own file's lines say them."""
    return number_lines_2(numbers) if is_second(set_name) else number_lines(numbers)


def comparison_lines(comparison: Mapping[str, Any]) -> list[str]:
    """What a comparison says, one text each: the counts, whether the new
    version is better by the table, the counts without elevations, and those of the
    cases first planned and of the cases added."""

    def of(name: str) -> str:
        one = comparison[name]
        return (
            f"{one['cases']} cases: both right {one['both']}, only the later "
            f"version right {one['only_new']}, only version 2 right "
            f"{one['only_old']}, neither right {one['neither']}"
        )

    old = comparison["all"]["only_old"]
    least = LEAST_MORE.get(old)
    asked = (
        "nothing can show it where version 2 alone has "
        f"{max(LEAST_MORE) + 1} or more right"
        if least is None
        else f"with {old} that version 2 alone has right, at least {least} are asked"
    )
    return [
        f"compared with run {comparison['with']} on {TEST_SET_2}, {of('all')}",
        (
            "the later version is "
            f"{'better' if comparison['better'] else 'not shown to be better'}: "
            f"{asked}"
        ),
        (
            f"cases whose call failed: {comparison['all']['failed_new']} of the "
            f"later version and {comparison['all']['failed_old']} of version 2; "
            "version 2 is counted as right in each"
        ),
        (
            "without the cases that ask for elevations, which decides nothing, "
            f"{of('without_elevations')}"
        ),
        *(
            f"of {named} alone ({', '.join(KINDS_OF_PART[name])}), which decides "
            f"nothing, {of(name)}"
            for name, named in (
                (FIRST_PLANNED, "the cases first planned"),
                (ADDED, "the cases added on 2026-12-23"),
            )
        ),
    ]


def classes_text(counts: Mapping[str, int], total: int) -> str:
    """The count of each class with its share."""
    return ", ".join(
        f"{name.replace('_', ' ')} {counts.get(name, 0)} "
        f"({share(counts.get(name, 0), total)})"
        for name in CLASSES
    )


def _score_lines(closing: Mapping[str, Any]) -> str:
    """The counts of a closing line, of a run on any set, as the page lists
    them."""
    counts = closing.get("counts") or {}
    total = closing.get("cases", sum(counts.values()))
    listed = [
        f"classes: {classes_text(counts, total)}, of {total}",
        *number_lines_of(closing.get("set"), closing.get("numbers") or {}),
    ]
    return "".join(f"- {text[0].upper()}{text[1:]}\n" for text in listed)


def _cost_lines(closing: Mapping[str, Any]) -> str:
    return (
        f"- Tokens: {_tokens(closing)}\n"
        f"- Cost: {micro_to_dollars(closing.get('cost_microusd', 0))} dollars, by "
        "the project's own ledger; the provider's bill is the authority\n"
    )


def _head_lines(opening: Mapping[str, Any]) -> str:
    """The first lines of a run's section: its day, its model, its fixed text
    and its golden file."""
    return (
        f"\n- Date: {str(opening['at'])[:10]}\n"
        f"- Model: `{opening['model']}`\n"
        f"- Fixed text: `{opening['prompt_version']}` "
        f"(SHA-256 `{opening['fixed_text_sha256']}`)\n"
        f"- Golden file SHA-256: `{opening['golden_sha256']}`\n"
    )


def _tuning_parts(lines: list[Json], dev_set: str = DEV_SET) -> list[str]:
    """The live runs of `dev`, or of `dev-2`, as the page lists them: how many
    there were, and each with its score."""
    # A run of `dev` is one run, whether or not it reached its closing line.
    tuning = [
        line
        for line in lines
        if line["kind"] == "tuning" and line.get("event") not in ("closed", ENDED)
    ]
    limited = [line for line in tuning if "limit" in line]
    completed = [line for line in lines if is_completed_dev_run(line)]
    parts = [
        (
            f"\n## Live runs of `{dev_set}`\n\n- Tuning runs on `{dev_set}`: "
            f"{len(tuning) - len(limited)}, of which {len(completed)} reached the "
            "end of the set with a class for every case\n"
            f"- Runs of `{dev_set}` under `--limit`, which try a few calls, write no "
            f"closing line and are no tuning run: {len(limited)}\n"
        )
    ]
    for opening in tuning:
        closed = closing_of(lines, str(opening.get("run")))
        parts.append(f"\n### Run {opening.get('run')} on `{dev_set}`\n")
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
        parts.extend(
            f"- It ended after {line['reached']} cases. Dearest settled call: "
            f"{micro_to_dollars(line['dearest_call_microusd'])} dollars\n"
            for line in lines
            if line.get("event") == ENDED and line.get("run") == opening.get("run")
        )
    return parts


def _result_text(closing: Mapping[str, Any]) -> str:
    """What became of a run that reached the end of its set."""
    comparison = closing.get("comparison")
    if comparison is None:
        return (
            f"- Result: {'passed' if closing.get('passed') else 'failed'}. "
            "A pass is of made-up requests and made-up documents.\n"
        )
    first, *rest = comparison_lines(comparison)
    return f"- Result: {first}\n" + "".join(
        f"- {text[0].upper()}{text[1:]}\n" for text in rest
    )


def _measured_parts(lines: list[Json], openings: Sequence[Json]) -> list[str]:
    """One section for each run on a measured set, and the inspections."""
    parts = []
    for opening in openings:
        closing = closing_of(lines, opening["run"])
        parts.append(
            f"\n## Run {opening['run']}: {opening['kind']} on `{opening['set']}`\n"
        )
        parts.append(_head_lines(opening))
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
                "The counts are of the cases it reached, and every case it did "
                "not reach counts as one with no answer.\n"
            )
        else:
            parts.append(_result_text(closing))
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
    return parts


def render_document(lines: list[Json]) -> str:
    """The record as a page: its first lines, which say what the requests and
    the documents are and what a pass shows and does not; one section for
    each run on a set of 120, in the order they were made; the inspections;
    each live run of `dev` with its score; and the other live runs. Below them,
    once the record holds a line of the second golden file, the same of it."""
    of_second = [line for line in lines if is_second(line.get("set"))]
    lines = [line for line in lines if not is_second(line.get("set"))]
    parts = [DOCUMENT_HEAD]
    openings = [line for line in lines if line.get("event") == "opened"]
    if not openings:
        parts.append(f"\nNo run has been made on a set of {MEASURED_CASES} cases.\n")
    parts.extend(_measured_parts(lines, openings))
    parts.extend(_tuning_parts(lines))
    readings = sum(1 for line in lines if line["kind"] == READINGS)
    parts.append(
        "\n## Other live runs\n\n"
        f"- Runs of `read_architectural_requests` with a model: {readings}\n"
    )
    if of_second:
        openings = [line for line in of_second if line.get("event") == "opened"]
        parts.append(DOCUMENT_HEAD_2)
        if not openings:
            parts.append(f"\nNo run has been made on `{TEST_SET_2}`.\n")
        if any(line.get("run") == SWITCHED_AFTER for line in of_second):
            parts.append(WHAT_CAME_OF_IT)
        parts.extend(_measured_parts(of_second, openings))
        parts.extend(_tuning_parts(of_second, DEV_SET_2))
    return "".join(parts)


def write_document(record: Path, document: Path) -> None:
    """Write the page again from the record's lines."""
    document.parent.mkdir(parents=True, exist_ok=True)
    document.write_text(render_document(read_record(record)), encoding="utf-8")


__all__ = [
    "CHECKED_AGAIN_AFTER",
    "COMPARE_SET",
    "DEV_SET",
    "DEV_SETS",
    "DEV_SET_2",
    "MEASURED_SETS_2",
    "MEASUREMENT_ORDER",
    "READINGS",
    "SET_NAMES_2",
    "SWITCHED_AFTER",
    "TEST_SET_2",
    "WHAT_CAME_OF_IT",
    "RecordError",
    "append_measurement_closed",
    "append_measurement_opened",
    "append_readings",
    "append_tuning_closed",
    "append_tuning_ended",
    "append_tuning_opened",
    "classes_text",
    "comparison_lines",
    "comparison_of",
    "comparison_of_run",
    "dev_set_of",
    "is_completed_dev_run",
    "is_second",
    "last_completed_dev_run",
    "number_lines",
    "number_lines_of",
    "numbers_of",
    "refusal_to_open",
    "refusal_to_open_2",
    "render_document",
    "set_micro",
    "set_of_120_micro",
    "why_nothing_is_settled",
    "why_to_stop_after_dev_2",
    "write_document",
]
