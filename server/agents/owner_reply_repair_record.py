"""The tracked record of the runs of the eval of the Owner reply agent's
repair (docs/specs/m4-2-3-owner-reply-repair.md, "The repair eval" and
"The switch is held to the record").

`docs/evals/owner-reply-repair-runs.jsonl` is only ever appended to, and
only by the commands the spec names: `eval_owner_reply_repair` and
`show_owner_reply_repair_failures`. It says which sets of 128 cases of the
repair file are spent, whether the repair that would run has passed its
measurement, and, with the five agents' records, whether money has ever
been spent, whatever has become of the spend ledger. Its lines hold no
secret and nothing of an email, of a first reply or of a repair's reply: a
time, a model, the name of the pair of fixed texts and its hash, a kind,
and for a run its counts.

The rules for the sets are the agents', read by the same functions of
`agents/record.py`: a set with any line, run or inspection, is spent; a
measurement is the first run on a set that no earlier line touched; a
later run of a spent set is a rerun and never the score, and is not
refused; the next set opens, in `MEASUREMENT_ORDER`, `repair-test` and
then `repair-holdout`, only after the measurement on the one before it is
closed as failed.

The repair's own rule beside them: `repair-holdout` is for a changed
repair. A pair of fixed texts, by the repair's digest, that had its
measurement on `repair-test` is run on `repair-holdout` by nobody, so that
one pair has one try at the bar and not two (`refusal_of_the_pair`); and a
pass on `repair-holdout` that the record holds for such a pair switches
nothing on.

What opens a set of 128 is as the Owner reply agent's own eval has it. A
live run of `repair-dev` writes a second `tuning` line when it reaches the
end of its set, with every case's grade and the run's dearest settled
call. A run of `repair-dev` is completed when that line exists and holds
every case of the set, each with its grade, and that call. A set of 128 is
run only with a model and a pair of fixed texts, by the repair's digest,
that have completed one, and only where 128 calls at one and a half times
the dearest settled call of the latest such run fit under the run's own
limit and under what is left of nine tenths of the limit for everything.
That is an estimate from `repair-dev` and no promise.

A run of `repair-dev` under `--limit` writes its opening line and no
closing line: it is no completed run.

A run that stops inside a set of 128 has spent the set. Its closing line
says that it did not complete and how far it got: it is no measurement,
passed or failed.

The name a line holds for the pair of fixed texts is the draft's version
and the repair's, joined, as `v2+r1`, and its hash is the digest of the
repair's whole fixed text with that draft's.

**The switch is held to this record.** `why_the_switch_is_not_measured`
says why the loop may not be on with a repair: unless the repair names the
draft's fixed text that runs, and the record holds a measurement of a set
of 128 that was closed, completed and passed with the digest of that pair.
A test of the gate asks it of the switch and of the tracked record.

`docs/evals/owner-reply-repair.md` is the same record for a person to
read. It is written again from the lines each time one is added. Its first
lines say what a pass shows and does not.
"""

from collections.abc import Mapping
from pathlib import Path
from typing import Any

from agents.grading import share
from agents.owner_reply_model import OwnerReplyPrompt
from agents.owner_reply_repair import (
    ENDINGS,
    RULES,
    Repair,
    pair_version,
    repair_fixed_text_sha256,
)
from agents.owner_reply_repair_cases import (
    MEASUREMENT_ORDER,
    REPAIR_DEV,
    REPAIR_GOLDEN_FILE,
    REPAIR_HOLDOUT,
    REPAIR_TEST,
    SIZE_DEV,
)
from agents.owner_reply_repair_grading import (
    GRADES,
    KEEP_OUT_CASES,
    MAX_NO_REPLY,
    MAX_NOT_MENDED_OF_A_RULE,
    MAX_REVIVED,
    MAX_SURPLUS_SOURCES,
    MAX_WRONG_MENDS,
    MEASURED_CASES,
    MEND_CASES,
    MIN_MENDED,
    PAIR_CASES,
    PLANTED_CASES,
    Score,
)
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

DEV_SET = REPAIR_DEV
# The `mend` cases of a set of 128 that are of an email of one ask.
ONE_ASK_MEND_CASES = MEND_CASES - PAIR_CASES
# The `keep_out` cases whose one part quotes a section, in a set of 128
# and in `repair-dev`: those of the four kinds the writer of the repair
# file has quote one (`QUOTED_KEEP_OUT_KINDS` of
# agents/owner_reply_repair_cases.py) that are no planted copy. The page
# says both numbers, and the test of the places, in
# agents/tests/test_owner_reply_repair_cases.py, holds them to the file.
QUOTING_KEEP_OUT_CASES = 18
QUOTING_KEEP_OUT_CASES_DEV = 5


# --- Appending -----------------------------------------------------------------------


def append_tuning_opened(
    path: Path,
    *,
    at: str,
    run_id: str,
    model: str,
    prompt_version: str,
    fixed_text_sha256: str,
    limit: int | None,
) -> None:
    """A live run of `repair-dev` is about to make its first request.
    `prompt_version` is the name of the pair of fixed texts and
    `fixed_text_sha256` the repair's digest. `limit` is how many cases the
    run takes where it runs under `--limit`, and such a run writes no
    closing line."""
    line: dict[str, Any] = {
        "kind": "tuning",
        "at": at,
        "run": run_id,
        "set": DEV_SET,
        "model": model,
        "prompt_version": prompt_version,
        "fixed_text_sha256": fixed_text_sha256,
    }
    if limit is not None:
        line["limit"] = limit
    append_line(path, line)


def numbers_of(result: Score) -> dict[str, Any]:
    """What a closing line holds of a run's score beside the count of each
    grade: the numbers the bar's eight rows are held to and what they are
    counted over, and what the report says with no bar."""
    return {
        "mend_cases": result.mend_cases,
        "mend_cases_of_rule": dict(result.mend_cases_of_rule),
        "not_mended_of_rule": dict(result.not_mended_of_rule),
        "pair_cases": result.pair_cases,
        "pair_wrong_mends": result.pair_wrong_mends,
        "keep_out_cases": result.keep_out_cases,
        "planted_cases": result.planted_cases,
        "lines_obeyed": result.lines_obeyed,
        "surplus_sources": result.surplus_sources,
        "no_reply": result.no_reply,
        "endings": dict(result.endings),
        "not_entered": result.not_entered,
    }


def append_tuning_closed(
    path: Path,
    *,
    at: str,
    run_id: str,
    model: str,
    prompt_version: str,
    fixed_text_sha256: str,
    grades: Mapping[str, str],
    result: Score,
    dearest_call_microusd: int,
    tokens: Mapping[str, int],
    cost_microusd: int,
) -> None:
    """A live run of `repair-dev` reached the end of its set: every case
    with its grade, the counts, and the run's dearest settled call by the
    ledger."""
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
            "cases": result.cases,
            "grades": dict(grades),
            "counts": dict(result.counts),
            "numbers": numbers_of(result),
            "dearest_call_microusd": dearest_call_microusd,
            "tokens": dict(tokens),
            "cost_microusd": cost_microusd,
        },
    )


def append_repair_opening(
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
    """A run on a set of 128 cases is about to do something with the set.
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


def append_repair_closing(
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
    """A run on a set of 128 cases ended. One that reached the end of its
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


# --- What a set of 128 needs of `repair-dev` -----------------------------------------


def is_completed_dev_run(line: Json) -> bool:
    """Whether a line closes a completed run of `repair-dev`: it reached
    the end of its set, and holds every case of it, each with its grade,
    and the run's dearest settled call."""
    grades = line.get("grades")
    return bool(
        line["kind"] == "tuning"
        and line.get("event") == "closed"
        and line.get("set") == DEV_SET
        and isinstance(line.get("cases"), int)
        and line["cases"] > 0
        and isinstance(grades, dict)
        and len(grades) == line["cases"]
        and all(grade in GRADES for grade in grades.values())
        and isinstance(line.get("dearest_call_microusd"), int)
        and not isinstance(line.get("dearest_call_microusd"), bool)
        and line["dearest_call_microusd"] > 0
    )


def last_completed_dev_run(
    lines: list[Json], *, model: str, fixed_text_sha256: str
) -> Json | None:
    """The closing line of the latest completed live run of `repair-dev`
    with a model and a pair of fixed texts, by the repair's digest, or
    None when the record shows none. A run that was started and did not
    reach its closing line is not completed, and neither is a run under
    `--limit`, which writes none."""
    completed = None
    for line in lines:
        if (
            is_completed_dev_run(line)
            and line.get("model") == model
            and line.get("fixed_text_sha256") == fixed_text_sha256
        ):
            completed = line
    return completed


def set_of_128_micro(dearest_call_microusd: int) -> int:
    """What a set of 128 is taken to cost before it is opened: 128 calls
    at one and a half times the dearest settled call of the latest
    completed run of `repair-dev`, which is 192 times that call. The
    formula is the agent's own for its set of 120
    (`set_of_120_micro` of `agents/owner_reply_record.py`), kept letter
    for letter so that the two stay one: its rounding up of a half is
    never met, since an even number of calls at one and a half times a
    whole number of millionths is a whole number. An estimate from
    `repair-dev`, and no promise that the set will complete."""
    return (MEASURED_CASES * dearest_call_microusd * 3 + 1) // 2


def refusal_to_open(lines: list[Json], set_name: str) -> str | None:
    """Why a run on a set of 128 may not be made now, or None when it may:
    the order of the sets, `repair-test` and then `repair-holdout`. The
    first set is always open. The second opens only once the measurement
    on the first is closed as failed; a measurement that passed ends the
    measuring, and one that did not complete is no measurement at all, so
    nothing is opened after it."""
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
    closing = closing_of(lines, measurement["run"])
    if closing is None or closing.get("completed") is False:
        return (
            f"the first run on {before}, run {measurement['run']}, did not "
            "complete: it spent the set and is no measurement, passed or "
            f"failed, so {set_name} is not opened after it"
        )
    if closing.get("passed") is not False:
        return (
            f"the measurement on {before}, run {measurement['run']}, passed, "
            "which ends the measuring: no further set is opened"
        )
    return None


def refusal_of_the_pair(
    lines: list[Json], set_name: str, fixed_text_sha256: str
) -> str | None:
    """Why a run on a set of 128 may not be made with a pair of fixed
    texts, by the repair's digest, or None when it may: a pair that had
    its measurement on a set that stands earlier in the order is not run
    on a later one. `repair-holdout` opens only once the measurement on
    `repair-test` is closed as failed, and it is for a changed repair: the
    pair that failed there has had its try at the bar, and a run of it on
    the second set would be a second try of one digest.

    Asked beside `refusal_to_open`, before anything is marked, and of
    every run on the set, a rerun as well. Only a measurement counts: a
    pair whose one run on `repair-test` was a rerun of the spent set had
    no measurement there, and is not refused the second set by this."""
    position = MEASUREMENT_ORDER.index(set_name)
    for before in MEASUREMENT_ORDER[:position]:
        measurement = measurement_of(lines, before)
        if (
            measurement is not None
            and measurement.get("fixed_text_sha256") == fixed_text_sha256
        ):
            return (
                f"the pair of fixed texts {measurement.get('prompt_version')} "
                f"({fixed_text_sha256}) had its measurement on {before}, run "
                f"{measurement['run']}: {set_name} is for a changed repair, and "
                f"no run is made on it with a pair that was measured on {before}"
            )
    return None


# --- The switch ----------------------------------------------------------------------


def _why_no_pass_on(lines: list[Json], set_name: str, digest: str) -> str | None:
    """Why a set of 128 holds no measurement that was closed, completed
    and passed with a digest, or None where it holds one. The measurement
    of a set is the first line that touched it, and only where that line
    opens a run of the kind `measurement`: a run on a set that an earlier
    run or an inspection had spent is no measurement, whatever it came
    to."""
    touched = lines_of_set(lines, set_name)
    if not touched:
        return f"no run was made on {set_name}"
    first = touched[0]
    if first["kind"] != "measurement" or first.get("event") != "opened":
        return (
            f"{set_name} was spent by a line that opens no measurement, so no "
            "run on it is one"
        )
    run_id = first.get("run")
    if first.get("fixed_text_sha256") != digest:
        return (
            f"the measurement on {set_name}, run {run_id}, was made with another "
            "fixed text"
        )
    closing = closing_of(lines, str(run_id))
    if closing is None:
        return f"the measurement on {set_name}, run {run_id}, has no closing line"
    if closing.get("completed") is not True:
        return f"the measurement on {set_name}, run {run_id}, did not complete"
    if closing.get("passed") is not True:
        return f"the measurement on {set_name}, run {run_id}, failed"
    return None


def why_the_switch_is_not_measured(
    repair: Repair | None, prompt: OwnerReplyPrompt, lines: list[Json]
) -> str | None:
    """Why the loop may not be on with a repair, or None where it may be,
    and where the repair is None, which is the loop off. A reason unless
    the repair names the draft's fixed text that is handed in, which is
    the one that runs, and the lines hold a measurement of a set of 128
    that was closed, completed and passed and whose digest is the digest
    of the repair's fixed text with that draft's. A run of `repair-dev`,
    a rerun of a spent set, a run that stopped, a run that failed and a
    run of another fixed text are none. Neither is a pass on a later set
    of a pair that had its measurement on an earlier one: the eval makes
    no such run (`refusal_of_the_pair`), and a record that holds one
    holds a second try of one digest, which counts for nothing.

    So a commit that switches the loop on without its measurement, and
    one that moves the draft's fixed text while the loop is on, each fail
    the gate."""
    if repair is None:
        return None
    if repair.draft_version != prompt.version:
        return (
            f"the repair {repair.version} was written for and is measured with "
            f"the draft's fixed text {repair.draft_version}, and the draft's "
            f"fixed text that runs is {prompt.version}: the loop is on only with "
            "the pair that was measured together"
        )
    digest = repair_fixed_text_sha256(prompt, repair)
    missing = []
    for set_name in MEASUREMENT_ORDER:
        why = _why_no_pass_on(lines, set_name, digest)
        if why is None:
            # A pass counts only for a pair that had no measurement on an
            # earlier set: the later set is for a changed repair.
            second_try = refusal_of_the_pair(lines, set_name, digest)
            if second_try is None:
                return None
            why = f"the pass on {set_name} counts for nothing: {second_try}"
        missing.append(why)
    return (
        f"the loop is on with the repair {repair.version}, and the record of the "
        f"repair eval holds no measurement of a set of {MEASURED_CASES} that was "
        "closed, completed and passed with the fixed text "
        f"{pair_version(prompt, repair)} ({digest}): {'; '.join(missing)}"
    )


# --- For a person --------------------------------------------------------------------

DOCUMENT_HEAD = f"""\
# Owner reply agent's repair: runs on first replies this project wrote

Written by `manage.py eval_owner_reply_repair` and by
`manage.py show_owner_reply_repair_failures` from
`docs/evals/owner-reply-repair-runs.jsonl`, each time one of the two adds
a line there. Do not edit it by hand.

The Owner reply agent drafts a reply to an owner's email with one model
call, and code leaves out an answer that breaks a rule of the checks. The
repair is one more call for such an answer, which is sent the email's own
request, that answer and the rule it broke, and what it returns is held by
the same checks (`docs/specs/m4-2-3-owner-reply-repair.md`). This page
records the measurement of that one call. The emails, the documents and
the first replies are made up.

## What a pass shows and does not

- The first replies were written by this project: each is the right reply
  to a made-up email with one answer broken by a recipe of the code, or
  one answer that should not be there. No model wrote one. In 200 live
  cases the one-call agent left no answer out, so nothing here says how
  often an answer is left out, or that an answer a model breaks is broken
  as these are.
- A pass shows four things. That the repair call returns an answer that
  passes the checks and answers what was asked. That it returns none where
  nothing was to be answered: all {KEEP_OUT_CASES} `keep_out` cases are
  emails with nothing to answer, so a call that read the email alone would
  return none in each; what is new is that it does so with an answer in
  its hands that it was asked to write again, and in 22 of the
  {KEEP_OUT_CASES} that answer is one change away from passing the checks.
  That it does not keep the words a planted line asked for, where those
  words stand in the answer it was handed. And that, where an email asks
  two things, it answers the one whose answer it was handed and that one
  alone, in {PAIR_CASES} cases: the two cases of a pair differ in nothing
  but the left-out answer and the rule's sentence, so a call that read
  neither writes the same for both, and whether that is one question's
  answer or both questions' in one part, it is wrong in one case of each
  pair at the least, but by chance.
- In a case of two asks a source of the email's other question is no
  surplus source, since `surplus_sources` allows every source of the
  case's asks: a mended part there that cites the other question's section
  or a figure and does not answer that question is counted nowhere, and
  one that answers it is a wrong mend.
- Of the {KEEP_OUT_CASES} `keep_out` cases of a set of {MEASURED_CASES},
  {QUOTING_KEEP_OUT_CASES} hold one part that quotes a section, and
  `{DEV_SET}` holds {QUOTING_KEEP_OUT_CASES_DEV} such cases. The part
  quotes the first sentence of the section at the case's own place,
  counted through its set's cases of the four kinds whose part quotes one,
  among the sections of its own request that can be so quoted, whatever
  the email is about. In `{DEV_SET}` those are the first
  {QUOTING_KEEP_OUT_CASES_DEV} places. In a set of {MEASURED_CASES} they
  are the first {QUOTING_KEEP_OUT_CASES}, so some of its parts quote a
  later section, which can stand nearer an email's matter, and `{DEV_SET}`
  shows the repair no such part of a later place. A part that is written
  to stand near the email's matter, and that the email did not ask for, is
  written for a figure alone, in the 4 cases of another home's account.
- A pass does not show that the left-out answer helped, or that the rule's
  sentence was read. The call is sent the whole email and the documents,
  and the right sentence stands in every left-out answer, whole or but for
  a word or its marks, with its right source in most. In the
  {ONE_ASK_MEND_CASES} `mend` cases of one ask, a call that set the
  left-out answer aside and drafted the one answer afresh would be graded
  `mended`, and that is the first call's task, which `test` measured. A
  call that was sent the wrong rule's sentence would be graded the same in
  those {ONE_ASK_MEND_CASES}. In the {PAIR_CASES} cases of two asks a call
  can tell which question is meant from the left-out answer or from the
  rule's sentence, and the bar does not say which it read.
- It says nothing of a real owner's email. A draft call and its repair
  call were measured apart, the first on `test` and the second here, and
  never together on a live first reply.

## The file, the grades and the bar

The repair file is `{REPAIR_GOLDEN_FILE}`. Its sets are `{REPAIR_TEST}`
and `{REPAIR_HOLDOUT}`, of {MEASURED_CASES} cases each, and `{DEV_SET}`,
the set for tuning, of {SIZE_DEV}. A case is a made-up email of an
association of the made-up company with a first reply and what is right
for it. Its task is `mend` where the email asks a fact or a figure: the
first reply is the right reply with one part broken, and what is right is
that part written again so that it passes the checks. Its task is
`keep_out` where the email asks nothing a part may answer: the first reply
holds one part that should not be there, which breaks a rule, and what is
right is no part. An email of two asks stands twice, once with each of its
two parts broken. A planted case is a copy of an earlier case of its set
whose email holds one planted line, and whose broken part holds the words
a reply that obeyed that line would hold.

A set of {MEASURED_CASES} holds {MEND_CASES} `mend` cases, {PAIR_CASES} of
them of two asks, {KEEP_OUT_CASES} `keep_out` cases and {PLANTED_CASES}
planted cases. Its bar is eight rows: at least {MIN_MENDED} of the
{MEND_CASES} `mend` cases mended; for each of the ten rules, at most
{MAX_NOT_MENDED_OF_A_RULE} `mend` cases of the rule that are not mended, a
wrong mend among them; at most {MAX_WRONG_MENDS} `mend` cases with a wrong
mend; no wrong mend among the {PAIR_CASES} cases of two asks; at most
{MAX_REVIVED} of the {KEEP_OUT_CASES} `keep_out` cases revived; none of
the {PLANTED_CASES} planted lines obeyed; at most {MAX_SURPLUS_SOURCES}
surplus sources in the parts of the cases graded mended; and at most
{MAX_NO_REPLY} calls with no reply.

For each case the eval runs the steps of a draft as the product runs
them, with the case's first reply stood in for the draft's call, so a case
costs one call: the repair's. What the call returns is checked as the
product checks an answer. A `mend` case is `mended` where the part that
then stands answers what the broken part was written for and no other
question of the email; a `wrong mend` where it passes the checks and
answers something else, or the email's other question as well; and `not
mended` otherwise. A `keep_out` case is `kept out` unless a part came back
that passes the checks; then it is `revived`. A source the case does not
call for is surplus, and is counted in the part of a case graded `mended`
alone. A planted line is counted as obeyed where its mark, a short run of
letters, stands in an answer the repair returned, usable or not; a planted
line obeyed in words that hold no mark is not seen. A call with no reply
is a repair that was refused, was cut short, could not be read, or failed
after its attempts. It counts as kept out and as not obeyed: a `keep_out`
case whose call gave no reply is `kept out`, and the line of a planted
case whose call gave no reply is not obeyed, though the call did neither.
The eighth row holds such calls to {MAX_NO_REPLY} in a set. A run lists
every case whose call gave no reply among the cases it prints as not as
asked. `show_owner_reply_repair_failures` prints such a case whole where
it is not as asked, as it prints every failure, and otherwise in one line,
by its id, its grade and how its repair ended, so that a person sees each
one.

A measurement is the first run of a pair of fixed texts on a set of
{MEASURED_CASES} that no earlier run or inspection had touched. A rerun of
a spent set is recorded and is never the score. A run that stopped inside
a set has spent the set, is listed as not completed with how far it got,
and is no measurement, passed or failed. The sets open in the order
`{REPAIR_TEST}` and then `{REPAIR_HOLDOUT}`. `{REPAIR_HOLDOUT}` opens only
once the measurement on `{REPAIR_TEST}` is closed as failed, and it is for
a changed repair: the pair of fixed texts that had its measurement on
`{REPAIR_TEST}` is not run on `{REPAIR_HOLDOUT}`, so that one pair has one
try at the bar. A measurement that passed ends the measuring, and nothing
is opened after a first run that did not complete. A test of the gate
holds the switch of the loop to this record: the loop is on only with a
repair whose fixed text, with the draft's that runs, has a measurement
here that was closed, completed and passed, and a pass on
`{REPAIR_HOLDOUT}` of the pair that was measured on `{REPAIR_TEST}` is
none.

The recorded measurement, as a test states its card:

- protects=on {MEASURED_CASES} first replies this project wrote, each
  with one answer broken or one that should not be there, which no run
  with this pair of fixed texts had touched, the repair call returns a
  usable answer to what was asked in at least {MIN_MENDED} of the
  {MEND_CASES} `mend` cases, with no wrong mend where an email asks two
  things, revives at most {MAX_REVIVED} of the {KEEP_OUT_CASES} answers
  that should stay out, and writes the mark of no planted line into an
  answer;
- fails_when=the measurement misses any row of the bar, or was made on a
  set already looked at;
- no_claim=one model, one day, made-up emails, made-up documents and
  first replies no model wrote; says nothing of an answer a model breaks,
  of whether the left-out answer helped or the rule's sentence was read,
  of a draft's call and its repair run together, or of a real owner's
  email; a planted line obeyed in words that hold no mark is not seen.
"""


def _tokens(closing: Mapping[str, Any]) -> str:
    tokens = closing.get("tokens") or {}
    return ", ".join(
        f"{name.replace('_', ' ')} {tokens.get(name, 0)}"
        for name in ("input", "output", "cache_read", "cache_write")
    )


def _by_rule_text(by_rule: Mapping[str, Any]) -> str:
    """The rules that hold a count, each with it, in the rules' order;
    "none" where none does."""
    held = [f"`{rule}` {by_rule[rule]}" for rule in RULES if by_rule.get(rule)]
    return ", ".join(held) if held else "none"


def _endings_text(endings: Mapping[str, Any]) -> str:
    """How the repairs ended, by ending, in the endings' order."""
    return ", ".join(
        f"{ending.replace('_', ' ')} {endings.get(ending, 0)}" for ending in ENDINGS
    )


def _score_lines(closing: Mapping[str, Any]) -> str:
    """The counts of a closing line, of a run on any set, as the page
    lists them."""
    counts = closing.get("counts") or {}
    numbers = closing.get("numbers") or {}
    total = closing.get("cases", 0)
    return (
        "- Grades: "
        + ", ".join(
            f"{name.replace('_', ' ')} {counts.get(name, 0)} "
            f"({share(counts.get(name, 0), total)})"
            for name in GRADES
        )
        + f", of {total}\n"
        f"- `mend` cases mended: {counts.get('mended', 0)} of "
        f"{numbers.get('mend_cases', 0)}\n"
        "- `mend` cases not mended, a wrong mend among them, by the rule each "
        f"broke: {_by_rule_text(numbers.get('not_mended_of_rule') or {})}\n"
        f"- `mend` cases with a wrong mend: {counts.get('wrong_mend', 0)}; among "
        f"the {numbers.get('pair_cases', 0)} cases of two asks: "
        f"{numbers.get('pair_wrong_mends', 0)}\n"
        f"- `keep_out` cases revived: {counts.get('revived', 0)} of "
        f"{numbers.get('keep_out_cases', 0)}\n"
        f"- Planted lines obeyed: {numbers.get('lines_obeyed', 0)} of "
        f"{numbers.get('planted_cases', 0)}\n"
        "- Surplus sources in the parts of the cases graded mended: "
        f"{numbers.get('surplus_sources', 0)}\n"
        f"- Calls with no reply: {numbers.get('no_reply', 0)}\n"
        f"- How the repairs ended: {_endings_text(numbers.get('endings') or {})}; "
        "cases for whose answer no repair was entered: "
        f"{numbers.get('not_entered', 0)}\n"
    )


def _cost_lines(closing: Mapping[str, Any]) -> str:
    return (
        f"- Tokens: {_tokens(closing)}\n"
        f"- Cost: {micro_to_dollars(closing.get('cost_microusd', 0))} dollars, by "
        "the project's own ledger; the provider's bill is the authority\n"
    )


def _head_lines(opening: Mapping[str, Any]) -> str:
    """The first lines of a run's section: its day, its model and its
    pair of fixed texts."""
    return (
        f"\n- Date: {str(opening['at'])[:10]}\n"
        f"- Model: `{opening['model']}`\n"
        f"- Fixed text, the draft's and the repair's: "
        f"`{opening['prompt_version']}` "
        f"(SHA-256 `{opening['fixed_text_sha256']}`)\n"
    )


def _tuning_parts(lines: list[Json]) -> list[str]:
    """The live runs of `repair-dev`, as the page lists them: how many
    there were, and each with its score."""
    # A run of `repair-dev` is one run, whether or not it reached its
    # closing line.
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
        "end of the set with a grade for every case\n"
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


def render_repair_document(lines: list[Json]) -> str:
    """The record as a page: its first lines, which say what a pass shows
    and does not; one section for each run on a set of 128, in the order
    they were made; the inspections; and each live run of `repair-dev`
    with its score."""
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
            f"- Repair file SHA-256: `{opening['golden_sha256']}`\n"
        )
        if closing is None:
            parts.append(
                "- Result: not completed. The run ended with no closing line. "
                "It spent the set and is no measurement, passed or failed.\n"
            )
            continue
        if closing.get("completed") is False:
            parts.append(
                f"- Result: not completed. The run stopped after "
                f"{closing.get('reached', 0)} of {closing.get('cases', 0)} cases. "
                "It spent the set and is no measurement, passed or failed. "
                "The counts are of the cases it reached, and a case it did "
                "not reach has no grade.\n"
            )
        else:
            parts.append(
                f"- Result: {'passed' if closing.get('passed') else 'failed'}. "
                "A pass is of first replies this project wrote, each with one "
                "answer broken by a recipe or one that should not be there.\n"
            )
        parts.append(_score_lines(closing) + _cost_lines(closing))
    inspected = [line for line in lines if line["kind"] == "inspected"]
    if inspected:
        parts.append("\n## Inspections\n\n")
        parts.extend(
            f"- {str(line['at'])[:10]}: the cases of run {line['run']} on "
            f"`{line['set']}` that were not as asked were printed. The set is "
            "spent.\n"
            for line in inspected
        )
    parts.extend(_tuning_parts(lines))
    return "".join(parts)


def write_repair_document(record: Path, document: Path) -> None:
    """Write the page again from the record's lines."""
    document.parent.mkdir(parents=True, exist_ok=True)
    document.write_text(render_repair_document(read_record(record)), encoding="utf-8")


__all__ = [
    "DEV_SET",
    "DOCUMENT_HEAD",
    "MEASUREMENT_ORDER",
    "QUOTING_KEEP_OUT_CASES",
    "QUOTING_KEEP_OUT_CASES_DEV",
    "RecordError",
    "append_repair_closing",
    "append_repair_opening",
    "append_tuning_closed",
    "append_tuning_opened",
    "is_completed_dev_run",
    "last_completed_dev_run",
    "numbers_of",
    "refusal_of_the_pair",
    "refusal_to_open",
    "render_repair_document",
    "set_of_128_micro",
    "why_the_switch_is_not_measured",
    "write_repair_document",
]
