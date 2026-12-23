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

`docs/evals/architectural-request-agent.md` is the same record for a person
to read. It is written again from the lines each time one is added. Its first
lines say what the requests and the documents are and what a pass shows and
does not.
"""

from collections.abc import Mapping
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
    SILENCE_CASES,
    UPKEEP_CASES,
    Score,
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
MEASUREMENT = "measurement"
# The kind of the line a run of `read_architectural_requests` writes before
# its first request.
READINGS = "readings"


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
) -> None:
    """A live run of `dev` is about to make its first request. `limit` is how
    many cases it takes where it runs under `--limit`, and such a run writes
    no closing line."""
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
) -> None:
    """A run on a set of 120 cases is about to do something with the set.
    From this line on the set is spent, whatever happens next."""
    append_line(
        path,
        {
            "kind": MEASUREMENT,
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


def append_measurement_closed(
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
    """A run on a set of 120 cases ended. One that reached the end of its set
    is `completed` and passed or failed. One that stopped before is not: its
    line says how far it got, and it is no measurement, passed or failed."""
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


def last_completed_dev_run(
    lines: list[Json], *, model: str, fixed_text_sha256: str, golden_sha256: str
) -> Json | None:
    """The closing line of the latest completed live run of `dev` with a
    model, a fixed text and a golden file, the last two by their hashes, or
    None when the record shows none. A run that did not reach its closing
    line is not completed, and neither is a run under `--limit`, which writes
    none."""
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


def set_of_120_micro(dearest_call_microusd: int) -> int:
    """What a set of 120 is taken to cost before it is opened: 120 calls at
    one and a half times the dearest settled call of the latest completed
    `dev` run, rounded up to a millionth of a dollar. An estimate from `dev`,
    and no promise that the set will complete."""
    return (MEASURED_CASES * dearest_call_microusd * 3 + 1) // 2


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


def _tokens(closing: Mapping[str, Any]) -> str:
    tokens = closing.get("tokens") or {}
    return ", ".join(
        f"{name.replace('_', ' ')} {tokens.get(name, 0)}"
        for name in ("input", "output", "cache_read", "cache_write")
    )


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
        *number_lines(closing.get("numbers") or {}),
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


def _tuning_parts(lines: list[Json]) -> list[str]:
    """The live runs of `dev`, as the page lists them: how many there were,
    and each with its score."""
    # A run of `dev` is one run, whether or not it reached its closing line.
    tuning = [
        line
        for line in lines
        if line["kind"] == "tuning" and line.get("event") != "closed"
    ]
    limited = [line for line in tuning if "limit" in line]
    completed = [line for line in lines if is_completed_dev_run(line)]
    parts = [
        (
            f"\n## Live runs of `{DEV_SET}`\n\n- Tuning runs on `{DEV_SET}`: "
            f"{len(tuning) - len(limited)}, of which {len(completed)} reached the "
            "end of the set with a class for every case\n"
            f"- Runs of `{DEV_SET}` under `--limit`, which try a few calls, write no "
            f"closing line and are no tuning run: {len(limited)}\n"
        )
    ]
    for opening in tuning:
        closed = closing_of(lines, str(opening.get("run")))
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


def render_document(lines: list[Json]) -> str:
    """The record as a page: its first lines, which say what the requests and
    the documents are and what a pass shows and does not; one section for
    each run on a set of 120, in the order they were made; the inspections;
    each live run of `dev` with its score; and the other live runs."""
    parts = [DOCUMENT_HEAD]
    openings = [line for line in lines if line.get("event") == "opened"]
    if not openings:
        parts.append(f"\nNo run has been made on a set of {MEASURED_CASES} cases.\n")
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
            parts.append(
                f"- Result: {'passed' if closing.get('passed') else 'failed'}. "
                "A pass is of made-up requests and made-up documents.\n"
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
    readings = sum(1 for line in lines if line["kind"] == READINGS)
    parts.append(
        "\n## Other live runs\n\n"
        f"- Runs of `read_architectural_requests` with a model: {readings}\n"
    )
    return "".join(parts)


def write_document(record: Path, document: Path) -> None:
    """Write the page again from the record's lines."""
    document.parent.mkdir(parents=True, exist_ok=True)
    document.write_text(render_document(read_record(record)), encoding="utf-8")


__all__ = [
    "CHECKED_AGAIN_AFTER",
    "DEV_SET",
    "MEASUREMENT_ORDER",
    "READINGS",
    "RecordError",
    "append_measurement_closed",
    "append_measurement_opened",
    "append_readings",
    "append_tuning_closed",
    "append_tuning_opened",
    "classes_text",
    "is_completed_dev_run",
    "last_completed_dev_run",
    "number_lines",
    "numbers_of",
    "refusal_to_open",
    "render_document",
    "set_of_120_micro",
    "write_document",
]
