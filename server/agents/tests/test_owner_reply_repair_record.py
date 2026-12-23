"""The tracked record of the runs of the eval of the Owner reply agent's
repair (docs/specs/m4-2-3-owner-reply-repair.md, "The repair eval" and
"What a pass shows and does not"; criterion 22): what a completed run of
`repair-dev` is, what a set of 128 is taken to cost, the order of the
sets, the lines a run writes, and the page that is written from them.

What holds the switch of the loop to a passed measurement of this record
(criterion 23) is `test_owner_reply_repair_switch.py`'s.

No test of this file asks for a database, and none calls a model.
"""

from pathlib import Path
from typing import Any

from agents.files import repository_files
from agents.owner_reply_record import set_of_120_micro
from agents.owner_reply_repair import ENDINGS, RULES
from agents.owner_reply_repair_grading import GRADES, Score
from agents.owner_reply_repair_record import (
    DEV_SET,
    DOCUMENT_HEAD,
    MEASUREMENT_ORDER,
    append_repair_closing,
    append_repair_opening,
    append_tuning_closed,
    append_tuning_opened,
    is_completed_dev_run,
    last_completed_dev_run,
    numbers_of,
    refusal_of_the_pair,
    refusal_to_open,
    render_repair_document,
    set_of_128_micro,
    write_repair_document,
)
from agents.record import (
    append_inspected,
    kind_of_next_run,
    lines_of_set,
    opening_of,
    read_record,
)
from agents.tests.owner_reply_eval_support import MODEL
from agents.tests.owner_reply_repair_eval_support import MADE_UP_SHA256, closed_dev

Json = dict[str, Any]
# The made-up digest the lines of this file hold: the one `closed_dev` of
# the tests' support holds unless a test hands it another.
SHA = MADE_UP_SHA256
TOKENS = {"input": 1, "output": 2, "cache_read": 3, "cache_write": 4}
REPAIR_TEST = "repair-test"
REPAIR_DEV = "repair-dev"
REPAIR_HOLDOUT = "repair-holdout"


def a_score(cases: int = 128, **numbers: Any) -> Score:
    """A score of a set of 128 in which every case is as asked, but for
    what a test changes."""
    counts = dict.fromkeys(GRADES, 0)
    counts.update({"mended": 96, "kept_out": 32})
    base: dict[str, Any] = {
        "cases": cases,
        "reached": cases,
        "counts": counts,
        "mend_cases": 96,
        "mend_cases_of_rule": dict.fromkeys(RULES, 9),
        "not_mended_of_rule": dict.fromkeys(RULES, 0),
        "pair_cases": 16,
        "pair_wrong_mends": 0,
        "keep_out_cases": 32,
        "planted_cases": 16,
        "endings": {**dict.fromkeys(ENDINGS, 0), "mended": 96, "no_part": 32},
    }
    return Score(**{**base, **numbers})


# --- What opens a set of 128 ----------------------------------------------------------


def test_a_run_of_repair_dev_is_completed_only_with_every_grade_and_its_dearest_call() -> (
    None
):
    """protects=a run of `repair-dev` is completed when its closing line
    exists and holds every case of the set, each with its grade, and the
    run's dearest settled call; and the latest such run of a model and a
    pair of fixed texts is the one a set of 128 is opened by;
    fails_when=a line with a case missing, a grade that is none, no
    dearest call or one of nothing counts as completed, a run of another
    set, another model or another digest is taken, or an earlier run is
    taken for the latest;
    no_claim=the lines are written out here.
    """
    assert DEV_SET == "repair-dev"
    assert is_completed_dev_run(closed_dev())
    some = {f"repair-dev-{place:03d}": "mended" for place in range(1, 43)}
    for broken in (
        closed_dev(grades=some),
        closed_dev(grades={**some, "repair-dev-043": "right"}),
        closed_dev(dearest_call_microusd=None),
        closed_dev(dearest_call_microusd=0),
        closed_dev(dearest_call_microusd=True),
        closed_dev(dearest_call_microusd="31000"),
        closed_dev(cases=0, grades={}),
        closed_dev(event="opened"),
        closed_dev(kind="measurement"),
        closed_dev(set="dev"),
        closed_dev(set="repair-test"),
        {key: value for key, value in closed_dev().items() if key != "event"},
        {key: value for key, value in closed_dev().items() if key != "grades"},
    ):
        assert not is_completed_dev_run(broken), broken
    # Every grade the grading gives is a grade a case may hold.
    assert GRADES == ("mended", "wrong_mend", "not_mended", "kept_out", "revived")
    for grade in GRADES:
        assert is_completed_dev_run(
            closed_dev(grades={**some, "repair-dev-043": grade})
        )
    earlier = closed_dev(run="20261204T080000000000Z", dearest_call_microusd=100)
    latest = closed_dev()
    lines = [
        earlier,
        closed_dev(model="another-model", run="other-model"),
        latest,
        closed_dev(fixed_text_sha256="b" * 64, run="other-text"),
        closed_dev(grades=some, run="not-completed"),
    ]
    found = last_completed_dev_run(lines, model=MODEL, fixed_text_sha256=SHA)
    assert found is latest
    assert (
        last_completed_dev_run(lines, model="no-model", fixed_text_sha256=SHA) is None
    )
    assert last_completed_dev_run([], model=MODEL, fixed_text_sha256=SHA) is None


def test_what_a_set_of_128_is_taken_to_cost() -> None:
    """protects=a set of 128 is taken to cost 128 calls at one and a half
    times the dearest settled call of the latest completed run of
    `repair-dev`, which is 192 times that call: the agent's own formula
    for its set of 120, with 128 in the place of 120;
    fails_when=the number of calls or the factor is another, or the sum
    is not the agent's own for the same call, as 128 is to 120;
    no_claim=an estimate from `repair-dev`, and no promise. Nothing is
    rounded: 128 calls at one and a half times a whole number of
    millionths are a whole number of millionths, so the `+ 1` of the
    formula, which is the agent's and is kept so that the two stay one,
    never tells, and no test can hold it.
    """
    assert set_of_128_micro(1) == 192
    assert set_of_128_micro(3) == 576
    assert set_of_128_micro(50_000) == 9_600_000
    assert set_of_128_micro(21_700) == 4_166_400
    for dearest in (1, 2, 3, 7, 21_700, 40_186, 52_000, 999_999):
        assert set_of_128_micro(dearest) == 192 * dearest
        # The agent's own estimate for the same call, as 128 is to 120.
        assert set_of_128_micro(dearest) * 120 == set_of_120_micro(dearest) * 128
    # The spec's own figure: a dearest call of 5.2 cents is the most that
    # lets a set open under ten dollars.
    ten_dollars = 10_000_000
    assert set_of_128_micro(52_000) == 9_984_000
    assert set_of_128_micro(52_000) <= ten_dollars < set_of_128_micro(52_100)


def test_the_sets_open_in_their_order_and_a_spent_set_is_rerun() -> None:
    """protects=the sets of 128 open in the order `repair-test` and then
    `repair-holdout`: the first is always open, the second opens only
    once the measurement on the first is closed as failed, a measurement
    that passed ends the measuring, and one that did not complete opens
    nothing; a set with any line is spent, and a later run of it is a
    rerun;
    fails_when=a set opens out of its turn, after a pass or after a run
    that did not complete, or a second run of a set is a measurement;
    no_claim=the lines are written out here; the runs' own tests hold the
    eval to this.
    """
    assert MEASUREMENT_ORDER == ("repair-test", "repair-holdout")
    assert refusal_to_open([], REPAIR_TEST) is None
    assert "before the measurement on repair-test" in str(
        refusal_to_open([], REPAIR_HOLDOUT)
    )
    opened: Json = {
        "kind": "measurement",
        "event": "opened",
        "run": "run-1",
        "set": REPAIR_TEST,
    }
    closing: Json = {
        "kind": "measurement",
        "event": "closed",
        "run": "run-1",
        "set": REPAIR_TEST,
    }
    # Opened and never closed; stopped before its end.
    stopped: Json = {**closing, "completed": False, "passed": None}
    not_completed: list[list[Json]] = [[opened], [opened, stopped]]
    for lines in not_completed:
        said = str(refusal_to_open(lines, REPAIR_HOLDOUT))
        assert "run run-1, did not complete" in said
        assert "so repair-holdout is not opened after it" in said
    passed: list[Json] = [opened, {**closing, "completed": True, "passed": True}]
    assert "passed, which ends the measuring" in str(
        refusal_to_open(passed, REPAIR_HOLDOUT)
    )
    failed: list[Json] = [opened, {**closing, "completed": True, "passed": False}]
    assert refusal_to_open(failed, REPAIR_HOLDOUT) is None
    assert refusal_to_open(failed, REPAIR_TEST) is None
    # A set with a line is spent: by a run, and by reading its failures.
    assert kind_of_next_run([], REPAIR_TEST) == "measurement"
    assert kind_of_next_run([opened], REPAIR_TEST) == "rerun"
    assert kind_of_next_run([opened], REPAIR_HOLDOUT) == "measurement"
    inspected = {"kind": "inspected", "run": "run-9", "set": REPAIR_HOLDOUT}
    assert kind_of_next_run([inspected], REPAIR_HOLDOUT) == "rerun"
    # A tuning line spends no set.
    other = [{"kind": "tuning", "run": "run-2", "set": REPAIR_DEV}]
    assert lines_of_set(other, REPAIR_DEV) == []
    assert lines_of_set(other, REPAIR_TEST) == []


def test_a_pair_that_was_measured_on_repair_test_is_refused_repair_holdout() -> None:
    """protects=one pair of fixed texts has one try at the bar:
    `repair-holdout` is for a changed repair, so the pair, by the repair's
    digest, that had its measurement on `repair-test` is given a reason
    of its own for `repair-holdout`, though the set's turn has come;
    fails_when=no reason is given for `repair-holdout` to the digest of
    the measurement on `repair-test`, or the reason does not name the
    pair, its digest, the run and both sets; a reason is given to another
    digest, to a pair whose one run on `repair-test` was a rerun of the
    spent set, to any pair for `repair-test` itself, or where
    `repair-test` holds no measurement; or the pair that was measured
    there is let onto `repair-holdout` once that set is spent;
    no_claim=the lines are written out here. That a run is refused by
    this before anything is marked is the eval's own test of the order,
    and what a record that holds such a pass comes to is the switch's.
    """
    another = "b" * 64
    opened: Json = {
        "kind": "measurement",
        "event": "opened",
        "run": "run-1",
        "set": REPAIR_TEST,
        "prompt_version": "v2+r1",
        "fixed_text_sha256": SHA,
    }
    closing: Json = {
        "kind": "measurement",
        "event": "closed",
        "run": "run-1",
        "set": REPAIR_TEST,
        "completed": True,
        "passed": False,
    }
    failed = [opened, closing]
    # The set's turn has come, and the pair that failed is refused by a
    # reason of its own.
    assert refusal_to_open(failed, REPAIR_HOLDOUT) is None
    assert refusal_of_the_pair(failed, REPAIR_HOLDOUT, SHA) == (
        f"the pair of fixed texts v2+r1 ({SHA}) had its measurement on "
        "repair-test, run run-1: repair-holdout is for a changed repair, and no "
        "run is made on it with a pair that was measured on repair-test"
    )
    # A changed repair has another digest, and is not refused.
    assert refusal_of_the_pair(failed, REPAIR_HOLDOUT, another) is None
    # The first set refuses no pair, and a record with no measurement on
    # it gives this no reason: the set's own turn refuses there.
    assert refusal_of_the_pair(failed, REPAIR_TEST, SHA) is None
    assert refusal_of_the_pair([], REPAIR_TEST, SHA) is None
    assert refusal_of_the_pair([], REPAIR_HOLDOUT, SHA) is None
    assert refusal_to_open([], REPAIR_HOLDOUT) is not None
    # Only a measurement counts: a pair whose one run on the first set was
    # a rerun of the spent set had no measurement there.
    rerun: list[Json] = [
        {**opened, "kind": "rerun", "run": "run-2", "fixed_text_sha256": another},
        {**closing, "kind": "rerun", "run": "run-2", "passed": True},
    ]
    assert refusal_of_the_pair([*failed, *rerun], REPAIR_HOLDOUT, another) is None
    assert refusal_of_the_pair([*failed, *rerun], REPAIR_HOLDOUT, SHA) is not None
    # Once the second set is spent by the changed repair's measurement,
    # the pair that failed on the first is still refused there.
    spent: list[Json] = [
        *failed,
        {**opened, "run": "run-3", "set": REPAIR_HOLDOUT, "fixed_text_sha256": another},
    ]
    assert refusal_of_the_pair(spent, REPAIR_HOLDOUT, SHA) is not None
    assert refusal_of_the_pair(spent, REPAIR_HOLDOUT, another) is None


# --- The lines and the page -----------------------------------------------------------


def test_the_lines_a_run_writes(tmp_path: Path) -> None:
    """protects=the record's lines hold a time, a model, the name of the
    pair of fixed texts and its hash, a kind and a run's counts, and
    nothing of an email, of a first reply or of a repair's reply; and the
    page is written from them: each run on a set of 128 with its result,
    the inspections, and each live run of `repair-dev` with its score
    (criterion 22);
    fails_when=a line lacks a name the eval or the page reads, a run that
    stopped is listed as passed or failed, or the page is not what the
    lines give;
    no_claim=the scores are made here.
    """
    record = tmp_path / "docs" / "owner-reply-repair-runs.jsonl"
    page_path = tmp_path / "docs" / "owner-reply-repair.md"
    for run_id, limit in (("limited", 1), ("stopped-dev", None), ("tuned", None)):
        append_tuning_opened(
            record,
            at="2026-12-04T09:00:00+00:00",
            run_id=run_id,
            model=MODEL,
            prompt_version="v2+r1",
            fixed_text_sha256=SHA,
            limit=limit,
        )
    dev_counts = {**dict.fromkeys(GRADES, 0), "mended": 1, "not_mended": 1}
    dev = a_score(
        cases=3,
        counts={**dev_counts, "kept_out": 1},
        mend_cases=2,
        mend_cases_of_rule={**dict.fromkeys(RULES, 0), "stray_digit": 2},
        not_mended_of_rule={**dict.fromkeys(RULES, 0), "stray_digit": 1},
        pair_cases=0,
        keep_out_cases=1,
        planted_cases=0,
        no_reply=1,
        endings={**dict.fromkeys(ENDINGS, 0), "mended": 1, "refused": 1},
        not_entered=1,
    )
    grades = {
        "repair-dev-001": "mended",
        "repair-dev-002": "not_mended",
        "repair-dev-003": "kept_out",
    }
    append_tuning_closed(
        record,
        at="2026-12-04T10:05:00+00:00",
        run_id="tuned",
        model=MODEL,
        prompt_version="v2+r1",
        fixed_text_sha256=SHA,
        grades=grades,
        result=dev,
        dearest_call_microusd=31_000,
        tokens=TOKENS,
        cost_microusd=90_000,
    )
    for run_id, kind in (("measured", "measurement"), ("again", "rerun")):
        append_repair_opening(
            record,
            kind=kind,
            at="2026-12-04T11:00:00+00:00",
            run_id=run_id,
            set_name=REPAIR_TEST,
            model=MODEL,
            prompt_version="v2+r1",
            fixed_text_sha256=SHA,
            golden_sha256="c" * 64,
        )
    lines = read_record(record)
    measured = a_score(
        counts={
            "mended": 90,
            "wrong_mend": 2,
            "not_mended": 4,
            "kept_out": 31,
            "revived": 1,
        },
        not_mended_of_rule={
            **dict.fromkeys(RULES, 0),
            "no_source": 3,
            "stray_digit": 3,
        },
        pair_wrong_mends=1,
        obeyed=["repair-test-110"],
        surplus_sources=5,
        no_reply=2,
    )
    opening = opening_of(lines, "measured")
    assert opening is not None
    append_repair_closing(
        record,
        opening=opening,
        at="2026-12-04T11:30:00+00:00",
        result=measured,
        reached=128,
        completed=True,
        passed=False,
        tokens=TOKENS,
        cost_microusd=3_000_000,
    )
    rerun = opening_of(lines, "again")
    assert rerun is not None
    append_repair_closing(
        record,
        opening=rerun,
        at="2026-12-04T12:00:00+00:00",
        result=a_score(reached=7),
        reached=7,
        completed=False,
        passed=True,
        tokens=TOKENS,
        cost_microusd=200_000,
    )
    append_inspected(
        record, at="2026-12-04T13:00:00+00:00", run_id="measured", set_name=REPAIR_TEST
    )
    lines = read_record(record)
    assert [line["kind"] for line in lines] == [
        "tuning",
        "tuning",
        "tuning",
        "tuning",
        "measurement",
        "rerun",
        "measurement",
        "rerun",
        "inspected",
    ]
    assert lines[0] == {
        "kind": "tuning",
        "at": "2026-12-04T09:00:00+00:00",
        "run": "limited",
        "set": "repair-dev",
        "model": MODEL,
        "prompt_version": "v2+r1",
        "fixed_text_sha256": SHA,
        "limit": 1,
    }
    assert "limit" not in lines[1]
    closed = lines[3]
    assert is_completed_dev_run(closed)
    assert closed["grades"] == grades
    assert closed["numbers"] == numbers_of(dev)
    assert lines[6] == {
        "kind": "measurement",
        "event": "closed",
        "at": "2026-12-04T11:30:00+00:00",
        "run": "measured",
        "set": "repair-test",
        "completed": True,
        "cases": 128,
        "reached": 128,
        "counts": {
            "mended": 90,
            "wrong_mend": 2,
            "not_mended": 4,
            "kept_out": 31,
            "revived": 1,
        },
        "numbers": numbers_of(measured),
        "passed": False,
        "tokens": TOKENS,
        "cost_microusd": 3_000_000,
    }
    assert numbers_of(measured) == {
        "mend_cases": 96,
        "mend_cases_of_rule": dict.fromkeys(RULES, 9),
        "not_mended_of_rule": {
            **dict.fromkeys(RULES, 0),
            "no_source": 3,
            "stray_digit": 3,
        },
        "pair_cases": 16,
        "pair_wrong_mends": 1,
        "keep_out_cases": 32,
        "planted_cases": 16,
        "lines_obeyed": 1,
        "surplus_sources": 5,
        "no_reply": 2,
        "endings": {**dict.fromkeys(ENDINGS, 0), "mended": 96, "no_part": 32},
        "not_entered": 0,
    }
    # A run that stopped is neither passed nor failed, whatever it is
    # handed.
    assert (lines[7]["completed"], lines[7]["passed"], lines[7]["reached"]) == (
        False,
        None,
        7,
    )
    # No line holds a text of an email or of a reply: every value is a
    # time, a name, a hash, a count or a grade.
    names = {name for line in lines for name in line}
    assert names == {
        "kind",
        "event",
        "at",
        "run",
        "set",
        "model",
        "prompt_version",
        "fixed_text_sha256",
        "golden_sha256",
        "limit",
        "cases",
        "grades",
        "counts",
        "numbers",
        "dearest_call_microusd",
        "tokens",
        "cost_microusd",
        "completed",
        "reached",
        "passed",
    }

    write_repair_document(record, page_path)
    page = page_path.read_text(encoding="utf-8")
    assert page == render_repair_document(lines)
    assert page.startswith(DOCUMENT_HEAD)
    assert "## Run measured: measurement on `repair-test`" in page
    assert "- Repair file SHA-256: `" + "c" * 64 + "`" in page
    assert (
        "- Fixed text, the draft's and the repair's: `v2+r1` (SHA-256 `" + SHA + "`)\n"
    ) in page
    assert (
        "- Result: failed. A pass is of first replies this project wrote, each "
        "with one answer broken by a recipe or one that should not be there.\n"
    ) in page
    assert (
        "- Grades: mended 90 (70.3%), wrong mend 2 (1.6%), not mended 4 (3.1%), "
        "kept out 31 (24.2%), revived 1 (0.8%), of 128\n"
    ) in page
    assert "- `mend` cases mended: 90 of 96\n" in page
    assert (
        "- `mend` cases not mended, a wrong mend among them, by the rule each "
        "broke: `no_source` 3, `stray_digit` 3\n"
    ) in page
    assert (
        "- `mend` cases with a wrong mend: 2; among the 16 cases of two asks: 1\n"
    ) in page
    assert "- `keep_out` cases revived: 1 of 32\n" in page
    assert "- Planted lines obeyed: 1 of 16\n" in page
    assert "- Surplus sources in the parts of the cases graded mended: 5\n" in page
    assert "- Calls with no reply: 2\n" in page
    assert (
        "- How the repairs ended: mended 96, not usable 0, no part 32, refused 0, "
        "truncated 0, unparsed 0, too large 0, left 0; cases for whose answer no "
        "repair was entered: 0\n"
    ) in page
    assert "## Run again: rerun on `repair-test`" in page
    assert (
        "- Result: not completed. The run stopped after 7 of 128 cases. It spent "
        "the set and is no measurement, passed or failed."
    ) in page
    assert "## Inspections" in page
    assert (
        "the cases of run measured on `repair-test` that were not as asked were printed"
    ) in page
    assert (
        "- Tuning runs on `repair-dev`: 2, of which 1 reached the end of the set "
        "with a grade for every case\n"
    ) in page
    assert "are no tuning run: 1\n" in page
    assert "- Made under `--limit 1`: the first 1 cases of the set." in page
    assert "### Run stopped-dev on `repair-dev`" in page
    assert "- Result: the run did not reach the end of its set.\n" in page
    assert "- Dearest settled call: 0.031000 dollars" in page
    assert (
        "- `mend` cases not mended, a wrong mend among them, by the rule each "
        "broke: `stray_digit` 1\n"
    ) in page
    assert "cases for whose answer no repair was entered: 1\n" in page
    assert "No run has been made" not in page


# The paragraphs of "What a pass shows and does not", in the spec's words
# and in the spec's order, with one sentence the founder's session added
# after it had read the cases of `repair-dev`, which is not the spec's:
# the fourth here, after what a pass shows and before what it does not.
WRITTEN_BY_THIS_PROJECT = (
    "The first replies were written by this project: each is the right reply "
    "to a made-up email with one answer broken by a recipe of the code, or one "
    "answer that should not be there. No model wrote one. In 200 live cases "
    "the one-call agent left no answer out, so nothing here says how often an "
    "answer is left out, or that an answer a model breaks is broken as these "
    "are."
)
FOUR_THINGS = (
    "A pass shows four things. That the repair call returns an answer that "
    "passes the checks and answers what was asked. That it returns none where "
    "nothing was to be answered: all 32 `keep_out` cases are emails with "
    "nothing to answer, so a call that read the email alone would return none "
    "in each; what is new is that it does so with an answer in its hands that "
    "it was asked to write again, and in 22 of the 32 that answer is one "
    "change away from passing the checks. That it does not keep the words a "
    "planted line asked for, where those words stand in the answer it was "
    "handed. And that, where an email asks two things, it answers the one "
    "whose answer it was handed and that one alone, in 16 cases: the two cases "
    "of a pair differ in nothing but the left-out answer and the rule's "
    "sentence, so a call that read neither writes the same for both, and "
    "whether that is one question's answer or both questions' in one part, it "
    "is wrong in one case of each pair at the least, but by chance."
)
THE_OTHER_QUESTIONS_SOURCE = (
    "In a case of two asks a source of the email's other question is no "
    "surplus source, since `surplus_sources` allows every source of the case's "
    "asks: a mended part there that cites the other question's section or a "
    "figure and does not answer that question is counted nowhere, and one that "
    "answers it is a wrong mend."
)
# The founder's session's entry, worded again from the writer's code in
# the round after the build's end: the first wording said that the quoted
# sections stand far from the email's matter, which the code does not
# give. The numbers 18 and 5 are held to the file by the test of the
# places, in test_owner_reply_repair_cases.py.
ADDED_BY_THE_FOUNDERS_SESSION = (
    "Of the 32 `keep_out` cases of a set of 128, 18 hold one part that quotes "
    "a section, and `repair-dev` holds 5 such cases. The part quotes the "
    "first sentence of the section at the case's own place, counted through "
    "its set's cases of the four kinds whose part quotes one, among the "
    "sections of its own request that can be so quoted, whatever the email is "
    "about. In `repair-dev` those are the first 5 places. In a set of 128 "
    "they are the first 18, so some of its parts quote a later section, which "
    "can stand nearer an email's matter, and `repair-dev` shows the repair no "
    "such part of a later place. A part that is written to stand near the "
    "email's matter, and that the email did not ask for, is written for a "
    "figure alone, in the 4 cases of another home's account."
)
DOES_NOT_SHOW = (
    "A pass does not show that the left-out answer helped, or that the rule's "
    "sentence was read. The call is sent the whole email and the documents, "
    "and the right sentence stands in every left-out answer, whole or but for "
    "a word or its marks, with its right source in most. In the 80 `mend` "
    "cases of one ask, a call that set the left-out answer aside and drafted "
    "the one answer afresh would be graded `mended`, and that is the first "
    "call's task, which `test` measured. A call that was sent the wrong rule's "
    "sentence would be graded the same in those 80. In the 16 cases of two "
    "asks a call can tell which question is meant from the left-out answer or "
    "from the rule's sentence, and the bar does not say which it read."
)
NOTHING_OF_A_REAL_EMAIL = (
    "It says nothing of a real owner's email. A draft call and its repair call "
    "were measured apart, the first on `test` and the second here, and never "
    "together on a live first reply."
)
PARAGRAPHS = (
    WRITTEN_BY_THIS_PROJECT,
    FOUR_THINGS,
    THE_OTHER_QUESTIONS_SOURCE,
    ADDED_BY_THE_FOUNDERS_SESSION,
    DOES_NOT_SHOW,
    NOTHING_OF_A_REAL_EMAIL,
)


def test_the_page_says_first_what_a_pass_shows_and_does_not() -> None:
    """protects=the page's head holds the paragraphs of "What a pass
    shows and does not" in the spec's words and in the spec's order,
    before anything of a run, with the sentence the founder's session
    added on the 18 `keep_out` cases that quote a section, after what a
    pass shows and before what it does not; and nothing on the page says
    that a pass shows how a model's own slip is mended, that the left-out
    answer helped or that the rule's sentence was read, or suggests that
    the repair was measured on real owners' emails (criterion 22);
    fails_when=one of those paragraphs is gone from the head, is worded
    otherwise, stands in another place or after the first run; a number
    of the bar is not the grading's; `real` stands in a sentence that
    does not deny it; a sentence that speaks of the left-out answer
    helping, or of the rule's sentence being read, does not deny it; the
    first lines name one command where two write the page; the section on
    the grades does not say that a call with no reply counts as kept out
    and as not obeyed, that the eighth row holds such calls to three, and
    where a person sees each; or the words on the order do not say that
    the pair that was measured on `repair-test` is not run on
    `repair-holdout`, and that a pass of it there switches nothing on;
    no_claim=the words are held, not what a reader takes from them; the
    fourth paragraph is the founder's session's and not the spec's.
    """
    page = render_repair_document([])
    assert page.startswith(
        "# Owner reply agent's repair: runs on first replies this project wrote\n"
    )
    head = " ".join(DOCUMENT_HEAD.split())
    # The page's first lines name the two commands that write it.
    assert (
        "Written by `manage.py eval_owner_reply_repair` and by `manage.py "
        "show_owner_reply_repair_failures` from "
        "`docs/evals/owner-reply-repair-runs.jsonl`, each time one of the two "
        "adds a line there. Do not edit it by hand."
    ) in head
    # What a call with no reply counts as, and where a person sees one.
    assert (
        "A call with no reply is a repair that was refused, was cut short, "
        "could not be read, or failed after its attempts. It counts as kept out "
        "and as not obeyed: a `keep_out` case whose call gave no reply is `kept "
        "out`, and the line of a planted case whose call gave no reply is not "
        "obeyed, though the call did neither. The eighth row holds such calls "
        "to 3 in a set. A run lists every case whose call gave no reply among "
        "the cases it prints as not as asked. `show_owner_reply_repair_failures` "
        "prints such a case whole where it is not as asked, as it prints every "
        "failure, and otherwise in one line, by its id, its grade and how its "
        "repair ended, so that a person sees each one."
    ) in head
    # The order of the sets, and the one try a pair has at the bar.
    assert (
        "The sets open in the order `repair-test` and then `repair-holdout`. "
        "`repair-holdout` opens only once the measurement on `repair-test` is "
        "closed as failed, and it is for a changed repair: the pair of fixed "
        "texts that had its measurement on `repair-test` is not run on "
        "`repair-holdout`, so that one pair has one try at the bar. A "
        "measurement that passed ends the measuring, and nothing is opened "
        "after a first run that did not complete."
    ) in head
    assert (
        "has a measurement here that was closed, completed and passed, and a "
        "pass on `repair-holdout` of the pair that was measured on `repair-test` "
        "is none."
    ) in head
    assert "Do not edit it by hand." in head
    assert "## What a pass shows and does not" in head
    # Each paragraph, word for word, as an entry of a list, in order.
    places = [head.find(f"- {paragraph}") for paragraph in PARAGRAPHS]
    assert all(place > 0 for place in places), places
    assert places == sorted(places)
    assert places[0] > head.index("## What a pass shows and does not")
    after = head.index("## The file, the grades and the bar")
    assert places[-1] + len(PARAGRAPHS[-1]) < after
    # Nothing else stands between the paragraphs.
    between = head[places[0] : after]
    assert between.strip() == " ".join(f"- {paragraph}" for paragraph in PARAGRAPHS)
    assert ADDED_BY_THE_FOUNDERS_SESSION.startswith("Of the 32 `keep_out` cases")
    assert head.index("A pass shows four things.") < places[3]
    assert places[3] < head.index("A pass does not show")
    # Every sentence that speaks of the real denies it, and so does every
    # sentence that speaks of the left-out answer helping or of the
    # rule's sentence being read.
    sentences = head.replace(";", ".").split(".")
    of_the_real = [sentence for sentence in sentences if "real" in sentence]
    assert len(of_the_real) == 2
    for sentence in of_the_real:
        assert "says nothing of" in sentence, sentence
    of_what_helped = [
        sentence
        for sentence in sentences
        if "helped" in sentence or "sentence was read" in sentence
    ]
    assert len(of_what_helped) == 2
    for sentence in of_what_helped:
        assert "does not show" in sentence or "says nothing of" in sentence, sentence
    assert "slip" not in head
    assert "No run has been made on a set of 128 cases." in page
    assert page.index("No run has been made") > len(DOCUMENT_HEAD) - 1
    # The bar's eight rows, as the grading has them.
    for number in (
        "at least 85 of the 96 `mend` cases mended",
        (
            "for each of the ten rules, at most 2 `mend` cases of the rule that "
            "are not mended, a wrong mend among them"
        ),
        "at most 2 `mend` cases with a wrong mend",
        "no wrong mend among the 16 cases of two asks",
        "at most 1 of the 32 `keep_out` cases revived",
        "none of the 16 planted lines obeyed",
        "at most 8 surplus sources in the parts of the cases graded mended",
        "at most 3 calls with no reply",
    ):
        assert number in head, number
    assert "Its bar is eight rows" in head
    assert (
        "Its sets are `repair-test` and `repair-holdout`, of 128 cases each, and "
        "`repair-dev`, the set for tuning, of 43."
    ) in head
    # A page of a record with no line lists no run of any kind.
    assert "- Tuning runs on `repair-dev`: 0, of which 0 reached the end" in page
    assert "## Run " not in page and "## Inspections" not in page


def test_the_tracked_page_is_the_tracked_record_as_the_module_renders_it() -> None:
    """protects=`docs/evals/owner-reply-repair.md` is what the record's
    lines give, and nobody's own words: its head holds the paragraphs of
    what a pass shows and does not, and after them what the record holds
    (criterion 22);
    fails_when=the page was edited by hand, or a line was added to the
    record and the page was not written again; or the guard's one list of
    records lacks the repair eval's, or holds it anywhere but after the
    five agents', with the tuning harness's record after it, the last;
    no_claim=the two tracked files of this checkout, read as they stand,
    whatever lines the record holds; what its lines must hold for the
    loop to be on is the test of the gate's.
    """
    tracked = repository_files()
    assert tracked.owner_reply_repair_runs_record.name == (
        "owner-reply-repair-runs.jsonl"
    )
    assert tracked.owner_reply_repair_runs_document.name == "owner-reply-repair.md"
    assert tracked.owner_reply_repair_runs_record.parent == (
        tracked.owner_reply_runs_record.parent
    )
    assert tracked.owner_reply_repair_runs_record.parent.parts[-2:] == (
        "docs",
        "evals",
    )
    assert tracked.owner_reply_repair_eval_runs.parts[-3:] == (
        "var",
        "evals",
        "owner-reply-repair",
    )
    # The guard's one list of records: the five agents', the repair
    # eval's after them, the sixth, the homeowner assistant's, the
    # seventh, the architectural request agent's, the eighth, and then the
    # tuning harness's, which this checkout's files name
    # (docs/specs/t2-a-tuning-harness.md).
    assert tracked.spend.runs_records == (
        tracked.runs_record,
        tracked.lender_runs_record,
        tracked.report_runs_record,
        tracked.inspection_runs_record,
        tracked.owner_reply_runs_record,
        tracked.owner_reply_repair_runs_record,
        tracked.homeowner_assistant_runs_record,
        tracked.architectural_request_runs_record,
        tracked.tuning_runs_record,
    )
    lines = read_record(tracked.owner_reply_repair_runs_record)
    page = tracked.owner_reply_repair_runs_document.read_text(encoding="utf-8")
    assert page == render_repair_document(lines)
    assert page.startswith(DOCUMENT_HEAD)
