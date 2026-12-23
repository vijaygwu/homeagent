"""The tracked record of the architectural request agent with a second golden file
(docs/specs/m4-8-4-instructions-after-the-trial.md, sections 4 and 5): the order
its sets are opened in, the two rules by which the builder stops after `dev-2`, the
lines its runs write, and that the record as it stands still reads and means what
it did.

No test of this file asks for a database, and none calls a model.
"""

from pathlib import Path
from typing import Any

import pytest

from agents.architectural_request_grading import MISSED, RIGHT
from agents.architectural_request_grading_2 import Comparison, score_2
from agents.architectural_request_model import (
    ARCHITECTURAL_PROMPTS,
    CURRENT_ARCHITECTURAL_PROMPT,
    fixed_text_sha256,
)
from agents.architectural_request_record import (
    DOCUMENT_HEAD_2,
    SWITCHED_AFTER,
    WHAT_CAME_OF_IT,
    append_measurement_closed,
    append_measurement_opened,
    append_tuning_closed,
    append_tuning_opened,
    comparison_lines,
    comparison_of,
    comparison_of_run,
    dev_set_of,
    last_completed_dev_run,
    refusal_to_open,
    refusal_to_open_2,
    render_document,
    set_micro,
    set_of_120_micro,
    why_nothing_is_settled,
    why_to_stop_after_dev_2,
)
from agents.files import repository_files
from agents.record import measurement_of, opening_of, read_record
from agents.tests.architectural_second_support import graded_rightly, measured_cases

Json = dict[str, Any]
MODEL = "claude-opus-5-5"
V2, V3, V4 = "a" * 64, "b" * 64, "c" * 64
GOLDEN, OTHER_GOLDEN = "d" * 64, "e" * 64
CHECKS, OTHER_CHECKS = "1" * 64, "2" * 64
TOKENS = {"input": 1, "output": 2, "cache_read": 3, "cache_write": 4}


def dev_2(sha: str = V2, right: int = 20, **changed: Any) -> Json:
    """The closing line of a completed live run of `dev-2`."""
    return {
        "kind": "tuning",
        "event": "closed",
        "run": f"dev-2-of-{sha[0]}",
        "set": "dev-2",
        "model": MODEL,
        "fixed_text_sha256": sha,
        "golden_sha256": GOLDEN,
        "cases": 30,
        "classes": {
            f"dev-2-{at:03d}": RIGHT if at <= right else MISSED for at in range(1, 31)
        },
        "dearest_call_microusd": 50_000,
        "checks_sha256": CHECKS,
        "failed_calls": [],
        **changed,
    }


def measured(passed: bool | None = True, **changed: Any) -> list[Json]:
    """The two lines of a run of `test-2` with version 3."""
    opened = {
        "kind": "measurement",
        "event": "opened",
        "run": "one",
        "set": "test-2",
        "model": MODEL,
        "fixed_text_sha256": V3,
        "golden_sha256": GOLDEN,
        "checks_sha256": CHECKS,
    }
    closed = {
        **opened,
        "event": "closed",
        "completed": passed is not None,
        "passed": passed,
        "classes": {f"test-2-{at:03d}": RIGHT for at in range(1, 121)},
        "failed_calls": [],
        **changed,
    }
    return [opened, closed]


def said(lines: list[Json], set_name: str, sha: str, **changed: str) -> str | None:
    asked = {
        "model": MODEL,
        "fixed_text_sha256": sha,
        "golden_sha256": GOLDEN,
        "baseline_sha256": V2,
        "checks_sha256": CHECKS,
        **changed,
    }
    return refusal_to_open_2(lines, set_name, **asked)


def test_test_2_is_run_once_with_a_later_text_after_version_2_on_dev_2() -> None:
    """protects=`test-2` is the one measurement of a later text: it opens once, not
    for version 2, and only after version 2 has completed a run of `dev-2` on the
    same file with the same model;
    fails_when=it opens twice, for version 2, or where nothing says whether the
    cases are hard enough;
    no_claim=that the later text itself completed a run of `dev-2` is asked by the
    eval, as it is for the first file.
    """
    tuned = [dev_2(), dev_2(V3, 28)]
    assert said(tuned, "test-2", V3) is None
    assert said(tuned, "test-2", V4) is None
    assert "version 2 is not run on it" in str(said(tuned, "test-2", V2))
    without: list[list[Json]] = [
        [],
        [dev_2(V3, 28)],
        [dev_2(event="opened")],
        [dev_2(set="dev")],
        [dev_2(model="another")],
        [dev_2(golden_sha256=OTHER_GOLDEN)],
    ]
    for lines in without:
        assert "no completed live run of dev-2 with version 2" in str(
            said(lines, "test-2", V3)
        )
    for spent in (measured(), measured()[:1], measured(False), measured(None)):
        assert "test-2 is spent" in str(said([*tuned, *spent], "test-2", V3))
        assert "test-2 is spent" in str(said([*tuned, *spent], "test-2", V4))


@pytest.mark.parametrize(("right", "is_open"), [(26, True), (27, False), (30, False)])
def test_cases_that_are_too_easy_close_test_2(right: int, is_open: bool) -> None:
    """protects="if version 2 already has 27 or more of the 30 of `dev-2` right,
    nothing more is spent until the founder has seen it": the run says so plainly
    and `test-2` is refused, whatever a later run of version 2 has;
    fails_when=27 opens it, 26 does not, a later text's 27 closes it, or another
    try undoes what one has said;
    no_claim=the founder's word is no line of the record: it is a change of code.
    """
    lines = [dev_2(right=right), dev_2(V3, 30)]
    stop = why_to_stop_after_dev_2(lines[0], baseline_sha256=V2)
    assert (stop == []) is is_open
    assert (said(lines, "test-2", V3) is None) is is_open
    if not is_open:
        assert f"version 2 has {right} of the 30 cases of dev-2 right" in stop[0]
        assert "until the founder has seen it" in stop[0]
        assert said([*lines, dev_2(right=3)], "test-2", V3) == stop[0]
    assert why_to_stop_after_dev_2(lines[1], baseline_sha256=V2) == []


@pytest.mark.parametrize(
    ("right", "failed", "is_open"), [(24, 2, True), (24, 3, False), (0, 27, False)]
)
def test_failed_calls_of_version_2_leave_it_unsettled(
    right: int, failed: int, is_open: bool
) -> None:
    """protects=a run of version 2 that might have had 27 right but for calls that
    failed settles nothing: a later text stays refused until a run of version 2
    without that doubt, which opens the way whichever came first;
    fails_when=errors of the provider make the cases look hard, or close `test-2`
    for good, or 26 with the failed calls is in doubt;
    no_claim=a reply that was no answer counts as not right.
    """
    ids = [f"dev-2-{at:03d}" for at in range(31 - failed, 31)]
    first = dev_2(right=right, failed_calls=ids)
    later = dev_2(V3, 24, failed_calls=ids)
    for set_name in ("dev-2", "test-2"):
        refused = said([first, later], set_name, V3)
        assert (refused is None) is is_open
        if not is_open:
            assert f"the calls of {failed} more failed" in str(refused)
        for lines in ([first, dev_2(right=26)], [dev_2(right=26), first]):
            assert said(lines, set_name, V3) is None
        # A run with other checks settles nothing for the code of now.
        old = dev_2(right=20, checks_sha256=OTHER_CHECKS)
        assert (said([first, old], set_name, V3) is None) is is_open
        # 27 that are truly right close it for good, before or after.
        for lines in ([first, dev_2(right=27)], [dev_2(right=27), first, dev_2()]):
            assert "too easy" in str(said(lines, set_name, V3))
    assert why_to_stop_after_dev_2(first, baseline_sha256=V2) == []
    doubt = why_nothing_is_settled(first, baseline_sha256=V2)
    assert (doubt is None) is is_open
    assert why_nothing_is_settled(later, baseline_sha256=V2) is None
    sure = dev_2(right=27, failed_calls=ids[:3])
    assert why_nothing_is_settled(sure, baseline_sha256=V2) is None


def test_a_later_text_waits_for_version_2_and_for_the_same_checks() -> None:
    """protects=on `dev-2` version 2 is always open, and a later text waits for a
    completed run of it with the checks of now that says nothing against it; and
    `compare-2` asks for the checks `test-2` was made with;
    fails_when=the order can be turned round, or another code is measured;
    no_claim=that the later text's own run had these checks is asked by the eval.
    """
    ended = dev_2(event="ended", dearest_call_microusd=70_001)
    for lines in ([], [ended], [dev_2(right=30)]):
        assert said(lines, "dev-2", V2) is None
        assert said(lines, "dev-2", V3) is not None
    assert said([dev_2()], "dev-2", V3) is None
    assert "more than the 0.070000" in str(said([dev_2(), ended], "dev-2", V3))
    # A run with no digest is a run with other checks.
    for own in (OTHER_CHECKS, None):
        for set_name in ("dev-2", "test-2"):
            refused = said([dev_2(checks_sha256=own)], set_name, V3)
            assert "only with other checks" in str(refused)
    refused = said(measured(), "compare-2", V2, checks_sha256=OTHER_CHECKS)
    assert "was made with other checks" in str(refused)
    refused = said(measured(failed_calls=None), "compare-2", V2)
    assert "which of its calls failed" in str(refused)


@pytest.mark.parametrize("sha", [V2, V3])
def test_a_call_dearer_than_seven_cents_closes_test_2(sha: str) -> None:
    """protects=a call of `dev-2` over 7 cents, with either version, asks for a new
    price: the run says so and `test-2` is refused;
    fails_when=7 cents and a millionth opens it, or 7 cents does not;
    no_claim=what a run that did not reach its end writes is the eval's test.
    """
    for dearest, is_open in ((70_000, True), (70_001, False)):
        lines = [dev_2(), dev_2(V3, 28)]
        lines.append(dev_2(sha, 20, dearest_call_microusd=dearest))
        stop = why_to_stop_after_dev_2(lines[-1], baseline_sha256=V2)
        assert (stop == []) is is_open
        refused = said(lines, "test-2", V3)
        assert (refused is None) is is_open
        if not is_open:
            assert "0.070001 dollars, more than the 0.070000" in stop[0]
            assert refused == stop[0]


def test_compare_2_opens_once_after_a_pass_and_for_version_2_alone() -> None:
    """protects=`compare-2` opens only after a completed pass of `test-2`, for
    another text than the one that passed, and once; and only the instructions
    differ between the two runs;
    fails_when=a record with a failed, a stopped or a missing run opens it, or it
    opens for the text that passed, for a third text, with another model or file,
    or where the classes to compare with are not there;
    no_claim=that version 2 completed a run of `dev-2` is asked by the eval.
    """
    assert said(measured(), "compare-2", V2) is None
    for lines, words in (
        ([], "before the measurement on test-2 has been made and passed"),
        (measured()[:1], "did not complete"),
        (measured(None), "did not complete"),
        (measured(False), "failed, which ends the measuring"),
        (measured(classes=None), "does not hold the class of every case"),
        (measured(classes={"test-2-001": RIGHT}), "does not hold the class"),
    ):
        assert words in str(said(lines, "compare-2", V2)), words
    assert "with this very fixed text" in str(said(measured(), "compare-2", V3))
    assert "for version 2 alone" in str(said(measured(), "compare-2", V4))
    other = said(measured(), "compare-2", V2, model="another")
    assert "another model" in str(other)
    other = said(measured(), "compare-2", V2, golden_sha256=OTHER_GOLDEN)
    assert "another golden file" in str(other)
    again: Json = {"kind": "measurement", "event": "opened", "set": "compare-2"}
    assert "compare-2 is spent" in str(said([*measured(), again], "compare-2", V2))


def test_a_run_of_one_files_tuning_set_opens_nothing_of_the_other() -> None:
    """protects=`dev-2` opens no set of the first file, nor `dev` one of the second,
    and a line that names no set is of `dev`, as before there was a second;
    fails_when=a run of the one stands for a run of the other, or a run of `test-2`
    moves what the first file's order says;
    no_claim=none.
    """
    asked: Json = {
        "model": MODEL,
        "fixed_text_sha256": V2,
        "golden_sha256": GOLDEN,
    }
    of_2, of_1 = dev_2(), dev_2(set="dev")
    unnamed = {key: value for key, value in of_1.items() if key != "set"}
    assert last_completed_dev_run([of_2], **asked) is None
    assert last_completed_dev_run([of_2], **asked, dev_set="dev-2") == of_2
    for line in (of_1, unnamed):
        assert last_completed_dev_run([line], **asked) == line
        assert last_completed_dev_run([line], **asked, dev_set="dev-2") is None
    names = ("dev", "test", "holdout-a", "dev-2", "test-2", "compare-2")
    assert [dev_set_of(name) for name in names] == ["dev"] * 3 + ["dev-2"] * 3
    for lines in ([], measured(), measured(False)):
        assert refusal_to_open(lines, "test", fixed_text_sha256=V2) is None
        assert "before the measurement on test has" in str(
            refusal_to_open(lines, "holdout-a", fixed_text_sha256=V2)
        )


def test_what_the_second_files_sets_are_taken_to_cost() -> None:
    """protects=the spec's price table: 180 times the dearest call for `test-2` and
    102 times for the 68 cases of `compare-2`;
    fails_when=the number of calls or the factor is another;
    no_claim=an estimate, and no promise that a set completes.
    """
    for dearest, of_120, of_68 in (
        (40_000, 7_200_000, 4_080_000),
        (56_000, 10_080_000, 5_712_000),
        (70_000, 12_600_000, 7_140_000),
    ):
        assert set_micro(120, dearest) == set_of_120_micro(dearest) == of_120
        assert set_micro(68, dearest) == of_68


def test_the_committed_record_reads_and_means_the_same() -> None:
    """protects=the runs made before there was a second file: both measurements
    stand as passed, `test` and `holdout-a` are spent, version 2's text is the one
    that passed, and the page made from the record has nothing of the second file
    until a run of it is recorded;
    fails_when=a line is read otherwise, or the page of the first file's runs moves
    when a line of the second is added;
    no_claim=the lines after the first ten are not looked at.
    """
    lines = read_record(repository_files().architectural_request_runs_record)[:10]
    v2 = fixed_text_sha256(ARCHITECTURAL_PROMPTS["v2"])
    for set_name in ("test", "holdout-a"):
        opened = measurement_of(lines, set_name)
        assert opened is not None and opened["fixed_text_sha256"] == v2
        refused = refusal_to_open(lines, set_name, fixed_text_sha256=v2)
        assert refused is not None and f"{set_name} is spent" in refused
    page = render_document(lines)
    assert page.count("- Result: passed. A pass is of made-up requests") == 2
    assert "The second golden file" not in page and "-2`" not in page
    later = [{**dev_2(v2), "at": "2026-12-23T10:00:00+00:00", "prompt_version": "v2"}]
    longer = render_document([*lines, *later])
    assert longer.startswith(page + DOCUMENT_HEAD_2)
    # A run of `dev-2` opens nothing of the first file, and closes nothing.
    assert last_completed_dev_run(
        lines,
        model=MODEL,
        fixed_text_sha256=v2,
        golden_sha256=str(lines[3]["golden_sha256"]),
    )


def test_the_page_says_what_came_of_the_second_file_as_the_record_has_it() -> None:
    """protects=what the page says of the switch to version 4 is what the record holds,
    its limits among it, and a record without that run says nothing of a switch;
    fails_when=a figure of the paragraph is not the record's, version 2 is said to have
    made no mistake it made, or another version than the one that passed is in use;
    no_claim=what was seen on real declarations is told in the trial's own document.
    """
    lines = read_record(repository_files().architectural_request_runs_record)
    (old,) = [
        line
        for line in lines
        if line.get("run") == SWITCHED_AFTER and "numbers" in line
    ]
    told = old["comparison"]
    (new,) = [
        line for line in lines if line.get("run") == told["with"] and "numbers" in line
    ]
    opened = opening_of(lines, new["run"])
    assert opened is not None
    assert opened["prompt_version"] == CURRENT_ARCHITECTURAL_PROMPT.version == "v4"
    assert (new["passed"], new["counts"]["right"], new["counts"]["wrong"]) == (
        True,
        116,
        0,
    )
    assert told["better"] is True
    counts = ("both", "only_new", "only_old", "neither")
    for name, four in (
        ("all", (51, 13, 1, 3)),
        ("first_planned", (41, 0, 0, 1)),
        ("added", (10, 13, 1, 2)),
    ):
        assert tuple(told[name][count] for count in counts) == four, name
    of_old = old["numbers"]
    assert (of_old["wrong_lists"], of_old["other_kind_used"]) == (0, 0)
    assert (of_old["upkeep_found"], of_old["upkeep_cases"]) == (36, 37)
    for line in (old, new):
        assert line["numbers"]["silence_confirmed_right"] == 0
    assert DOCUMENT_HEAD_2 + WHAT_CAME_OF_IT in render_document(lines)
    before = [line for line in lines if line.get("run") != SWITCHED_AFTER]
    assert "What came of it" not in render_document(before)


def test_the_lines_and_the_page_of_the_second_files_runs(tmp_path: Path) -> None:
    """protects=what the runs of the second file leave: each line names its set and
    holds the numbers of the 14 marks, a measured run every case's class, and
    `compare-2` its comparison and neither a pass nor a failure; and the page
    says each of them, below the first file's;
    fails_when=a number of the marks is in no line, `compare-2` is listed as passed
    or failed, or a stopped run holds a comparison;
    no_claim=the scores are made here.
    """
    record = tmp_path / "runs.jsonl"
    run: Json = {
        "model": MODEL,
        "prompt_version": "v3",
        "fixed_text_sha256": V3,
        "golden_sha256": GOLDEN,
        "at": "2026-12-23T10:00:00+00:00",
    }
    cases = measured_cases()
    graded = graded_rightly(cases)
    result = score_2(cases, graded)
    classes = {name: one.grade for name, one in graded.items()}
    append_tuning_opened(record, run_id="tuned", limit=None, set_name="dev-2", **run)
    append_tuning_closed(
        record,
        run_id="tuned",
        set_name="dev-2",
        classes=classes,
        result=result,
        dearest_call_microusd=50_000,
        tokens=TOKENS,
        cost_microusd=1,
        **run,
    )
    comparison = comparison_of(
        Comparison(both=56, only_new=8, only_old=1, neither=3),
        Comparison(both=54, only_new=6, only_old=1, neither=2),
        parts={
            "first_planned": Comparison(both=37, only_new=3, only_old=1, neither=1),
            "added": Comparison(both=19, only_new=5, only_old=0, neither=2),
        },
        new_run="measured",
    )
    for run_id, set_name, completed in (
        ("measured", "test-2", True),
        ("compared", "compare-2", True),
        ("stopped", "compare-2", False),
    ):
        append_measurement_opened(record, run_id=run_id, set_name=set_name, **run)
        opening = opening_of(read_record(record), run_id)
        assert opening is not None
        append_measurement_closed(
            record,
            opening=opening,
            at=run["at"],
            result=result,
            reached=120,
            completed=completed,
            passed=True if set_name == "test-2" else None,
            tokens=TOKENS,
            cost_microusd=1,
            classes=classes,
            comparison=comparison if set_name == "compare-2" else None,
        )
    lines = read_record(record)
    assert [line["set"] for line in lines] == [
        *("dev-2", "dev-2", "test-2", "test-2"),
        *("compare-2",) * 4,
    ]
    _, tuned, _, measured_line, _, compared, _, stopped = lines
    assert tuned["numbers"] == measured_line["numbers"]
    assert measured_line["classes"] == classes and measured_line["passed"] is True
    assert compared["passed"] is None and compared["completed"] is True
    assert compared["comparison"]["better"] is True
    assert "comparison" not in stopped and "comparison" not in measured_line
    # No line holds a word of a case but its id, its kind and a section's name.
    text = record.read_text()
    assert "Committee" not in text and "ochre" not in text
    page = render_document(lines)
    below = page[page.index("# The second golden file") :]
    for words in (
        "| 5 | Lists of what to hand in with a thing that is not asked for | at most 4 |",
        "| 10 | Right abstentions with the sentence shown, of 22 | at least 19 |",
        "was suggested after the practice results on `dev-2`",
        "and before `test-2` was opened, and was approved by the founder on 2026-12-23",
        "## Run measured: measurement on `test-2`",
        "- Result: passed. A pass is of made-up requests",
        "- Right days: 98 of 98\n",
        "- Lists of what to hand in that are exactly right: 100 of 100\n",
        "- Who maintains by a general rule, found: 20 of 20\n",
        "- Right abstentions with the sentence shown: 22 of 22\n",
        "- Right cases, by kind: general_upkeep 14 of 14, long 42 of 42, one_kind 18",
        (
            "- Result: compared with run measured on test-2, 68 cases: both right 56, "
            "only the later version right 8, only version 2 right 1, neither right 3\n"
        ),
        (
            "- The later version is better: with 1 that version 2 alone has right, at "
            "least 7 are asked\n"
        ),
        "- Without the cases that ask for elevations, which decides nothing, 63 cases",
        (
            "- Of the cases first planned alone (one_kind, general_upkeep, spread), "
            "which decides nothing, 42 cases: both right 37, only the later version "
            "right 3, only version 2 right 1, neither right 1\n"
        ),
        (
            "- Of the cases added on 2026-12-23 alone (titles, second_number), which "
            "decides nothing, 26 cases: both right 19, only the later version right 5, "
            "only version 2 right 0, neither right 2\n"
        ),
        "**Those two decide nothing: the verdict is of",
        "- Result: not completed.",
        "## Live runs of `dev-2`",
    ):
        assert words in below, words
    assert "No run has been made on a set of 120 cases." in page


@pytest.mark.parametrize(
    ("missed_by_old", "missed_by_new", "failed_old", "better", "planned", "added"),
    [
        # Only the added kinds show it, and then the first planned: the verdict is
        # the same, and the parts say which it rests on.
        (range(43, 50), (), (), True, (0, 0), (7, 0)),
        (range(1, 8), (), (), True, (7, 0), (0, 0)),
        # Enough in one part by itself, and not in all 68.
        (range(43, 48), (1,), (), False, (0, 1), (5, 0)),
        # A failed call of version 2 counts as right for it, in its part too.
        (range(43, 50), (), (43, 44, 45), False, (0, 0), (4, 0)),
    ],
)
def test_the_two_parts_are_told_and_decide_nothing(
    missed_by_old: Any,
    missed_by_new: Any,
    failed_old: Any,
    better: bool,
    planned: tuple[int, int],
    added: tuple[int, int],
) -> None:
    """protects=the comparison is told for the 42 cases first planned and for the 26
    added, each by its own kinds, and the verdict is of all 68 alone;
    fails_when=a part decides, a case is counted in the other part or in none, or a
    failed call speaks for the later version in a part;
    no_claim=the classes are made here.
    """
    cases = [
        {**case, "id": f"compare-2-{at:03d}", "twin": case["id"]}
        for at, case in enumerate(measured_cases()[:68], 1)
    ]
    told = comparison_of_run(
        cases,
        new_run="measured",
        new={
            case["twin"]: MISSED if at in missed_by_new else RIGHT
            for at, case in enumerate(cases, 1)
        },
        old={
            case["id"]: MISSED if at in missed_by_old else RIGHT
            for at, case in enumerate(cases, 1)
        },
        old_failed=[f"compare-2-{at:03d}" for at in failed_old],
    )
    assert told["better"] is better
    assert (told["first_planned"]["cases"], told["added"]["cases"]) == (42, 26)
    for name, counts in (("first_planned", planned), ("added", added)):
        assert (told[name]["only_new"], told[name]["only_old"]) == counts, name
        assert "better" not in told[name]
    for count in ("both", "only_new", "only_old", "neither", "failed_old"):
        assert told["all"][count] == (
            told["first_planned"][count] + told["added"][count]
        ), count
    verdicts = [text for text in comparison_lines(told) if "later version is" in text]
    assert len(verdicts) == 1
