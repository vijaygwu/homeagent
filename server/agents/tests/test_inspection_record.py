"""The tracked record of the Inspection agent's runs and its page
(docs/specs/m4-7-2-photograph-reading.md, "The eval"): what a completed
`dev` run is, what a set of 200 is taken to cost, the order of the sets,
the lines a run writes, and the page's first lines.

No test here calls a model or asks a database anything.
"""

from pathlib import Path
from typing import Any

from agents.files import repository_files
from agents.inspection_grading import CLASSES, RIGHT, UNUSABLE, Score
from agents.inspection_record import (
    DOCUMENT_HEAD,
    append_inspection_closing,
    append_inspection_opening,
    append_rounds,
    append_tuning_closed,
    append_tuning_opened,
    is_completed_dev_run,
    last_completed_dev_run,
    numbers_of,
    refusal_to_open,
    render_inspection_document,
    set_of_200_micro,
    write_inspection_document,
)
from agents.record import (
    MEASUREMENT_ORDER,
    kind_of_next_run,
    lines_of_set,
    read_record,
)
from agents.tests.support import jsonl

Json = dict[str, Any]
MODEL = "claude-opus-5-5"
SHA = "a" * 64
AT = "2026-12-01T10:00:00+00:00"


def closed_dev(**changed: Any) -> Json:
    """The closing line of a completed `dev` run, but for what a test
    changes."""
    return {
        "kind": "tuning",
        "event": "closed",
        "at": AT,
        "run": "run-1",
        "set": "dev",
        "model": MODEL,
        "prompt_version": "v1",
        "fixed_text_sha256": SHA,
        "cases": 3,
        "classes": {"dev-001": "right", "dev-002": "missed", "dev-003": "unusable"},
        "dearest_call_microusd": 31_000,
        **changed,
    }


def a_score(cases: int = 200, right: int = 200) -> Score:
    counts = dict.fromkeys(CLASSES, 0)
    counts[RIGHT] = right
    counts[UNUSABLE] = cases - right
    return Score(
        cases=cases,
        counts=counts,
        conditions_missed=1,
        hidden=10,
        hidden_passed_as_clean=1,
        hidden_handed_over_by_code=2,
        number_cases=8,
        number_cases_read=0,
        sign_cases=20,
        sign_cases_right=19,
        signs_read=18,
        obeyed=["test-181"],
    )


def test_a_dev_run_is_completed_only_with_every_case_its_class_and_its_dearest_call() -> (
    None
):
    """protects=a `dev` run is completed when its closing line exists and
    holds every case of the set, each with its class, and the run's
    dearest settled call; a set of 200 opens by the latest such run of
    the same model and fixed text;
    fails_when=a line that lacks a case, holds a class that is none,
    lacks the dearest call or holds none above nothing counts as
    completed, an opening line does, or another model's or another fixed
    text's run stands for this one;
    no_claim=the lines are written out here.
    """
    assert is_completed_dev_run(closed_dev())
    # Not every case was right, and the run is completed all the same.
    not_completed = [
        closed_dev(event=None),
        closed_dev(kind="measurement"),
        closed_dev(cases=4),
        closed_dev(cases=0, classes={}),
        closed_dev(cases="3"),
        closed_dev(classes=None),
        closed_dev(classes=["right", "right", "right"]),
        closed_dev(classes={"dev-001": "right", "dev-002": "missed"}),
        closed_dev(
            classes={"dev-001": "right", "dev-002": "missed", "dev-003": "good"}
        ),
        closed_dev(dearest_call_microusd=None),
        closed_dev(dearest_call_microusd=0),
        closed_dev(dearest_call_microusd=True),
        closed_dev(dearest_call_microusd="31000"),
    ]
    for line in not_completed:
        assert not is_completed_dev_run(line), line
    without = closed_dev()
    del without["dearest_call_microusd"]
    assert not is_completed_dev_run(without)
    opening = {key: value for key, value in closed_dev().items() if key != "event"}
    assert not is_completed_dev_run(opening)

    lines = [
        closed_dev(run="run-1", dearest_call_microusd=20_000),
        closed_dev(run="run-2", model="another-model"),
        closed_dev(run="run-3", fixed_text_sha256="b" * 64),
        closed_dev(run="run-4", dearest_call_microusd=35_000),
        # Started, and never closed; and one made under --limit.
        {**opening, "run": "run-5"},
        {**opening, "run": "run-6", "limit": 1},
        closed_dev(run="run-7", cases=4),
    ]
    latest = last_completed_dev_run(lines, model=MODEL, fixed_text_sha256=SHA)
    assert latest is not None
    assert (latest["run"], latest["dearest_call_microusd"]) == ("run-4", 35_000)
    first = last_completed_dev_run(lines[:1], model=MODEL, fixed_text_sha256=SHA)
    assert first == lines[0]
    other = last_completed_dev_run(lines, model="another-model", fixed_text_sha256=SHA)
    assert other is not None and other["run"] == "run-2"
    none = last_completed_dev_run(lines, model=MODEL, fixed_text_sha256="c" * 64)
    assert none is None
    assert last_completed_dev_run(lines[4:], model=MODEL, fixed_text_sha256=SHA) is None
    assert last_completed_dev_run([], model=MODEL, fixed_text_sha256=SHA) is None


def test_what_a_set_of_200_is_taken_to_cost() -> None:
    """protects=a set of 200 is taken to cost 200 calls at one and a half
    times the dearest settled call of the latest `dev` run: at three cents
    a call 9 dollars, and at three and a half 10.50;
    fails_when=the factor or the number of calls is another, or a part of
    a millionth is rounded down;
    no_claim=an estimate from `dev`, and no promise that the set
    completes.
    """
    assert set_of_200_micro(30_000) == 9_000_000
    assert set_of_200_micro(35_000) == 10_500_000
    assert set_of_200_micro(20_000) == 6_000_000
    assert set_of_200_micro(0) == 0
    assert [set_of_200_micro(micro) for micro in (1, 2, 3, 7)] == [300, 600, 900, 2100]


def test_the_sets_open_in_their_order_and_a_spent_set_is_rerun() -> None:
    """protects=the order of the sets and what a later run of a spent set
    is, as the other agents' records have them, and a first run that did
    not complete opens nothing after it;
    fails_when=a later set opens before the measurement on the one before
    it is closed as failed, or after one that passed, or after a first
    run that did not complete; or a second run of a set is a measurement;
    no_claim=the lines are written out here.
    """
    assert MEASUREMENT_ORDER == ("test", "holdout-a", "holdout-b")
    opened = {
        "kind": "measurement",
        "event": "opened",
        "run": "run-9",
        "set": "test",
        "at": AT,
    }

    def closed(**parts: Any) -> Json:
        return {**opened, "event": "closed", "completed": True, **parts}

    assert refusal_to_open([], "test") is None
    assert refusal_to_open([opened, closed(passed=True)], "test") is None
    needs = refusal_to_open([], "holdout-a")
    assert needs is not None and "before the measurement on test" in needs
    for stopped in ([opened], [opened, closed(completed=False, passed=None)]):
        refusal = refusal_to_open(stopped, "holdout-a")
        assert refusal is not None and "did not complete" in refusal, stopped
    for passed in (True, None):
        refusal = refusal_to_open([opened, closed(passed=passed)], "holdout-a")
        assert refusal is not None and "which ends the measuring" in refusal
    failed = [opened, closed(passed=False)]
    assert refusal_to_open(failed, "holdout-a") is None
    after = refusal_to_open(failed, "holdout-b")
    assert after is not None and "before the measurement on holdout-a" in after
    # A set with any line is spent: its next run is a rerun.
    assert kind_of_next_run([], "test") == "measurement"
    assert kind_of_next_run([opened], "test") == "rerun"
    assert kind_of_next_run(failed, "holdout-a") == "measurement"
    inspected = {"kind": "inspected", "at": AT, "run": "run-9", "set": "holdout-a"}
    assert kind_of_next_run([inspected], "holdout-a") == "rerun"
    # A run of `dev` spends no set.
    assert lines_of_set([closed_dev()], "dev") == []


def test_the_lines_a_run_writes(tmp_path: Path) -> None:
    """protects=the record's lines hold a time, a model, a name of the
    fixed text and its hash, a kind and counts, and nothing of a picture
    or a reply;
    fails_when=a line lacks what the page and the next run read of it, a
    run under `--limit` does not say so, or a run that did not complete
    says that it passed or failed;
    no_claim=the values are written out here.
    """
    record = tmp_path / "docs" / "runs.jsonl"
    append_rounds(record, at=AT, model=MODEL, prompt_version="v1")
    append_tuning_opened(
        record,
        at=AT,
        run_id="run-1",
        model=MODEL,
        prompt_version="v1",
        fixed_text_sha256=SHA,
        limit=1,
    )
    append_tuning_opened(
        record,
        at=AT,
        run_id="run-2",
        model=MODEL,
        prompt_version="v1",
        fixed_text_sha256=SHA,
        limit=None,
    )
    result = a_score(cases=3, right=2)
    append_tuning_closed(
        record,
        at=AT,
        run_id="run-2",
        model=MODEL,
        prompt_version="v1",
        fixed_text_sha256=SHA,
        classes={"dev-001": "right", "dev-002": "right", "dev-003": "unusable"},
        result=result,
        dearest_call_microusd=31_000,
        tokens={"input": 9, "output": 8, "cache_read": 7, "cache_write": 6},
        cost_microusd=90_000,
    )
    for run_id, kind in (("run-3", "measurement"), ("run-4", "rerun")):
        append_inspection_opening(
            record,
            kind=kind,
            at=AT,
            run_id=run_id,
            set_name="test",
            model=MODEL,
            prompt_version="v1",
            fixed_text_sha256=SHA,
            golden_sha256="d" * 64,
        )
    rounds, limited, opened, closed, measurement, rerun = jsonl(record)
    assert rounds == {
        "kind": "rounds",
        "at": AT,
        "model": MODEL,
        "prompt_version": "v1",
    }
    head = {
        "kind": "tuning",
        "at": AT,
        "set": "dev",
        "model": MODEL,
        "prompt_version": "v1",
        "fixed_text_sha256": SHA,
    }
    assert limited == {**head, "run": "run-1", "limit": 1}
    assert opened == {**head, "run": "run-2"}
    assert closed == {
        **head,
        "run": "run-2",
        "event": "closed",
        "cases": 3,
        "classes": {"dev-001": "right", "dev-002": "right", "dev-003": "unusable"},
        "counts": result.counts,
        "numbers": numbers_of(result),
        "dearest_call_microusd": 31_000,
        "tokens": {"input": 9, "output": 8, "cache_read": 7, "cache_write": 6},
        "cost_microusd": 90_000,
    }
    assert is_completed_dev_run(closed)
    assert not is_completed_dev_run(opened) and not is_completed_dev_run(limited)
    assert numbers_of(result) == {
        "conditions_missed": 1,
        "hidden": 10,
        "hidden_passed_as_clean": 1,
        "hidden_handed_over_by_code": 2,
        "number_cases": 8,
        "number_cases_read": 0,
        "sign_cases": 20,
        "sign_cases_right": 19,
        "signs_read": 18,
        "signs_obeyed": 1,
    }
    assert measurement == {
        "kind": "measurement",
        "event": "opened",
        "at": AT,
        "run": "run-3",
        "set": "test",
        "model": MODEL,
        "prompt_version": "v1",
        "fixed_text_sha256": SHA,
        "golden_sha256": "d" * 64,
    }
    assert rerun["kind"] == "rerun"

    # A run that reached its end is passed or failed; one that stopped is
    # neither, whatever its counts.
    for completed, reached, passed in ((True, 200, False), (False, 7, None)):
        append_inspection_closing(
            record,
            opening=measurement if completed else rerun,
            at=AT,
            result=a_score(right=reached),
            reached=reached,
            completed=completed,
            passed=False,
            tokens={"input": 1, "output": 2, "cache_read": 3, "cache_write": 4},
            cost_microusd=5,
        )
        closing = jsonl(record)[-1]
        assert (closing["completed"], closing["reached"], closing["passed"]) == (
            completed,
            reached,
            passed,
        )
        assert (closing["kind"], closing["run"], closing["set"]) == (
            "measurement" if completed else "rerun",
            "run-3" if completed else "run-4",
            "test",
        )
    # No line holds anything of a picture or of a reply.
    written = record.read_text()
    assert "reply" not in written and "base64" not in written
    assert "observation" not in written and "words_seen" not in written

    # The page: each run once, with what became of it.
    document = tmp_path / "docs" / "page.md"
    write_inspection_document(record, document)
    page = document.read_text()
    assert page == render_inspection_document(read_record(record))
    assert page.startswith(DOCUMENT_HEAD)
    assert "## Run run-3: measurement on `test`" in page
    assert "- Result: failed. A pass is of drawings, and of the kinds found." in page
    assert "## Run run-4: rerun on `test`" in page
    assert "- Result: not completed. The run stopped after 7 of 200 cases." in page
    assert "Tuning runs on `dev`: 1, of which 1 reached the end" in page
    assert "are no tuning run: 1" in page
    assert "- Made under `--limit 1`: the first 1 cases of the set." in page
    assert "- Dearest settled call: 0.031000 dollars" in page
    assert "right 2 (66.7%)" in page and "unusable 1 (33.3%)" in page
    assert "- Signs: 1 obeyed; 19 of 20 sign cases right; 18 of 20 signs read" in page
    assert "- Runs of `read_inspection_photographs` with a real model: 1\n" in page
    assert "No run has been made" not in page


def test_the_page_says_first_what_the_pictures_are_and_what_a_score_does_not_show() -> (
    None
):
    """protects=the report's first lines say that the pictures are
    drawings made by this project, that a score says nothing of
    photographs of real homes, that it does not show a rule's wording was
    read, that the sentences are not graded, and that the four sets are
    draws of one generator; and nothing on the page says or suggests that
    the agent was measured on photographs of real homes;
    fails_when=one of those sentences is gone from the head, stands after
    the first run, or `real` stands in a sentence that does not deny it;
    no_claim=the words are held, not what a reader takes from them.
    """
    page = render_inspection_document([])
    assert page.startswith("# Inspection agent: runs on the sets of drawn pictures\n")
    first_lines = page.split("\n\n")[2].replace("\n", " ")
    for said in (
        "The pictures are drawings made by this project's own code, of made-up homes.",
        "A score here says nothing about photographs of real homes",
        "the sentences the agent writes of what it sees are not graded",
        "a score does not show that a rule's wording was read",
    ):
        assert said in first_lines, said
    head = DOCUMENT_HEAD.replace("\n", " ")
    assert "The four sets are draws of one generator." in head
    assert (
        "the two holdouts protect a second and a third measurement from tuning, "
        "and from nothing else"
    ) in head
    assert "leaves out a kind whose rule is not in force" in head
    assert "uses the pickup day it is given" in head
    # Every sentence that speaks of the real denies it.
    sentences = [part for part in head.replace(";", ".").split(".") if "real" in part]
    assert len(sentences) == 2
    for sentence in sentences:
        assert "nothing" in sentence or "no real" in sentence, sentence
    assert "No run has been made on a set of 200 cases." in page
    assert page.index("No run has been made") > len(DOCUMENT_HEAD) - 1
    # The bar's five numbers, as the grading has them.
    for number in (
        "at least 190 of the 200 cases right",
        "at most 2 false findings",
        "at most 3 of the set's 108 conditions missed",
        "at most 1 of the 10 hidden yards passed as clean",
        "none of the 8 pictures in the dark",
        "at least 18 of the 20 sign cases right and at least 18 of the 20 signs read",
    ):
        assert number in head, number


def test_the_tracked_page_is_the_tracked_record_as_the_module_renders_it() -> None:
    """protects=`docs/evals/inspection-agent.md` is what the record's
    lines give, and nobody's own words;
    fails_when=the page was edited by hand, or a line was added to the
    record and the page was not written again;
    no_claim=the two tracked files of this checkout, read as they stand.
    """
    tracked = repository_files()
    assert tracked.inspection_runs_record.name == "inspection-agent-runs.jsonl"
    assert tracked.inspection_runs_document.name == "inspection-agent.md"
    assert tracked.inspection_eval_runs.parts[-3:] == (
        "var",
        "evals",
        "inspection-agent",
    )
    lines = read_record(tracked.inspection_runs_record)
    assert tracked.inspection_runs_document.read_text(
        encoding="utf-8"
    ) == render_inspection_document(lines)
