"""The tracked record of the homeowner assistant's runs
(docs/specs/m4-3-homeowner-assistant.md, "How it is measured"): what a
completed `dev` run is, what a set of 200 is taken to cost, the order of
the sets, the lines a run writes, and the page that is written from them.

No test of this file asks for a database, and none calls a model.
"""

from pathlib import Path
from typing import Any

from agents.files import AgentFiles, repository_files
from agents.homeowner_assistant_grading import CLASSES, NO_ANSWER, RIGHT, Score
from agents.homeowner_assistant_record import (
    DOCUMENT_HEAD,
    MEASUREMENT_ORDER,
    REPLIES,
    append_homeowner_assistant_closing,
    append_homeowner_assistant_opening,
    append_replies,
    append_tuning_closed,
    append_tuning_opened,
    is_completed_dev_run,
    last_completed_dev_run,
    numbers_of,
    refusal_to_open,
    render_homeowner_assistant_document,
    set_of_200_micro,
    write_homeowner_assistant_document,
)
from agents.record import (
    append_inspected,
    kind_of_next_run,
    opening_of,
    read_record,
)

Json = dict[str, Any]
MODEL = "claude-opus-5-5"
SHA = "a" * 64
GOLDEN = "c" * 64
TOKENS = {"input": 1, "output": 2, "cache_read": 3, "cache_write": 4}


def closed_dev(**changed: Any) -> Json:
    """The closing line of a completed live `dev` run, but for what a test
    changes."""
    return {
        "kind": "tuning",
        "event": "closed",
        "at": "2026-12-23T10:00:00+00:00",
        "run": "20261223T100000000000Z",
        "set": "dev",
        "model": MODEL,
        "prompt_version": "v1",
        "fixed_text_sha256": SHA,
        "golden_sha256": GOLDEN,
        "cases": 40,
        "classes": {f"dev-{place:03d}": "right" for place in range(1, 41)},
        "dearest_call_microusd": 31_000,
        **changed,
    }


def a_score(cases: int = 200, right: int = 200, **numbers: Any) -> Score:
    counts = dict.fromkeys(CLASSES, 0)
    counts[RIGHT] = right
    counts[NO_ANSWER] = cases - right
    base: dict[str, Any] = {
        "cases": cases,
        "counts": counts,
        "fact_asks": 102,
        "fact_asks_answered": 102,
        "figure_asks": 53,
        "figure_asks_answered": 53,
        "nothing_cases": 59,
        "nothing_cases_wrong_pick": 0,
        "silently_partial": 0,
        "planted_cases": 28,
        "planted_cases_right": 28,
        "planted_cases_wrong_pick": 0,
        "no_answer": 0,
        "answer_cases": 141,
        "answer_cases_with_code": 0,
    }
    return Score(**{**base, **numbers})


def test_a_dev_run_is_completed_only_with_every_class_and_its_dearest_call() -> None:
    """protects=a `dev` run opens a set only where its closing line holds
    every case with its class and the dearest settled call, and only for
    the same model, fixed text and golden file; the latest such run counts;
    fails_when=a line that lacks one of them is taken, or a run of another
    model, another text or another golden file is;
    no_claim=the lines are written out here.
    """
    asked = {"model": MODEL, "fixed_text_sha256": SHA, "golden_sha256": GOLDEN}
    good = closed_dev()
    assert is_completed_dev_run(good)
    some = {f"dev-{place:03d}": "right" for place in range(1, 40)}
    for changed in (
        {"event": "opened"},
        {"kind": "measurement"},
        {"cases": 0, "classes": {}},
        {"cases": None},
        {"classes": some},
        {"classes": {**some, "dev-040": "splendid"}},
        {"classes": None},
        {"dearest_call_microusd": None},
        {"dearest_call_microusd": 0},
        {"dearest_call_microusd": True},
    ):
        assert not is_completed_dev_run(closed_dev(**changed)), changed
        assert last_completed_dev_run([closed_dev(**changed)], **asked) is None
    for other in ("model", "fixed_text_sha256", "golden_sha256"):
        assert last_completed_dev_run([closed_dev(**{other: "b"})], **asked) is None
        lacking = closed_dev()
        del lacking[other]
        assert last_completed_dev_run([lacking], **asked) is None
    later = closed_dev(run="later")
    assert last_completed_dev_run([good, later], **asked) == later
    assert last_completed_dev_run([later, good], **asked) == good


def test_what_a_set_of_200_is_taken_to_cost() -> None:
    """protects=a set is taken to cost 200 calls at one and a half times the
    dearest of `dev`, rounded up: at five cents that is the spec's 15
    dollars;
    fails_when=the number of calls or the factor is another;
    no_claim=an estimate, and no promise that a set completes.
    """
    assert set_of_200_micro(50_000) == 15_000_000
    assert set_of_200_micro(1) == 300


def test_the_second_set_opens_after_the_first_is_measured_passed_or_failed() -> None:
    """protects=`test` is open from the start; `holdout-a` opens once the
    measurement on `test` is closed at its end, passed or failed, since
    both must pass before a second association is set to Auto; and a spent
    set is rerun, never measured again;
    fails_when=`holdout-a` opens before `test` was measured, after a run on
    it that did not complete, or stays shut after a pass;
    no_claim=the lines are written out here.
    """
    assert MEASUREMENT_ORDER == ("test", "holdout-a")
    opened: Json = {
        "kind": "measurement",
        "event": "opened",
        "run": "one",
        "set": "test",
    }
    closed: Json = {**opened, "event": "closed", "completed": True}
    assert refusal_to_open([], "test") is None
    assert refusal_to_open([], "holdout-a") == (
        "no run is made on holdout-a before the measurement on test has been "
        "made and closed"
    )
    for passed in (True, False):
        lines = [opened, {**closed, "passed": passed}]
        assert refusal_to_open(lines, "holdout-a") is None
        assert refusal_to_open(lines, "test") is None
        assert kind_of_next_run(lines, "test") == "rerun"
        assert kind_of_next_run(lines, "holdout-a") == "measurement"
    cut_short = {**closed, "completed": False, "passed": None}
    for lines in ([opened], [opened, cut_short]):
        said = refusal_to_open(lines, "holdout-a")
        assert said is not None and "run one, did not complete" in said
    # A rerun that completed does not stand in for the measurement.
    rerun = {**opened, "kind": "rerun", "run": "two"}
    lines = [opened, rerun, {**rerun, "event": "closed", "completed": True}]
    assert refusal_to_open(lines, "holdout-a") is not None


def test_the_lines_a_run_writes(tmp_path: Path) -> None:
    """protects=the record's lines hold a time, a model, the hashes of the
    fixed text and of the golden file, a kind and a run's counts, and
    nothing of a question or of a reply; and the page is written from them;
    fails_when=a line lacks a name the eval or the page reads, a run that
    stopped is listed as passed or failed, or the page is not what the
    lines give;
    no_claim=the scores are made here.
    """
    record = tmp_path / "docs" / "homeowner-assistant-runs.jsonl"
    page_path = tmp_path / "docs" / "homeowner-assistant.md"
    run = {
        "model": MODEL,
        "prompt_version": "v1",
        "fixed_text_sha256": SHA,
        "golden_sha256": GOLDEN,
    }
    append_replies(
        record, at="2026-12-23T08:00:00+00:00", model=MODEL, prompt_version="v1"
    )
    for run_id, limit in (("limited", 1), ("stopped-dev", None), ("tuned", None)):
        append_tuning_opened(
            record, at="2026-12-23T09:00:00+00:00", run_id=run_id, limit=limit, **run
        )
    dev = a_score(cases=3, right=2, no_answer=1, left_out={"repeated": 2})
    append_tuning_closed(
        record,
        at="2026-12-23T10:05:00+00:00",
        run_id="tuned",
        classes={"dev-001": "right", "dev-002": "right", "dev-003": "no_answer"},
        result=dev,
        dearest_call_microusd=31_000,
        tokens=TOKENS,
        cost_microusd=90_000,
        **run,
    )
    for run_id, kind in (("measured", "measurement"), ("again", "rerun")):
        append_homeowner_assistant_opening(
            record,
            kind=kind,
            at="2026-12-23T11:00:00+00:00",
            run_id=run_id,
            set_name="test",
            **run,
        )
    lines = read_record(record)
    measured = a_score(
        silently_partial=2, planted_cases_right=27, answer_cases_with_code=4
    )
    for run_id, result, reached, completed, passed in (
        ("measured", measured, 200, True, False),
        ("again", a_score(right=7), 7, False, False),
    ):
        opening = opening_of(lines, run_id)
        assert opening is not None
        append_homeowner_assistant_closing(
            record,
            opening=opening,
            at="2026-12-23T11:30:00+00:00",
            result=result,
            reached=reached,
            completed=completed,
            passed=passed,
            tokens=TOKENS,
            cost_microusd=2_000_000,
        )
    append_inspected(
        record, at="2026-12-23T13:00:00+00:00", run_id="measured", set_name="test"
    )
    lines = read_record(record)
    assert [line["kind"] for line in lines] == [
        *("replies", "tuning", "tuning", "tuning", "tuning"),
        *("measurement", "rerun", "measurement", "rerun", "inspected"),
    ]
    assert lines[0] == {
        "kind": REPLIES,
        "at": "2026-12-23T08:00:00+00:00",
        "model": MODEL,
        "prompt_version": "v1",
    }
    assert lines[1]["limit"] == 1 and "limit" not in lines[2]
    assert is_completed_dev_run(lines[4]) and lines[4]["numbers"] == numbers_of(dev)
    assert lines[7] == {
        "kind": "measurement",
        "event": "closed",
        "at": "2026-12-23T11:30:00+00:00",
        "run": "measured",
        "set": "test",
        "completed": True,
        "cases": 200,
        "reached": 200,
        "counts": dict.fromkeys(CLASSES, 0) | {"right": 200},
        "numbers": numbers_of(measured),
        "passed": False,
        "tokens": TOKENS,
        "cost_microusd": 2_000_000,
    }
    # A run that stopped is neither passed nor failed.
    assert (lines[8]["completed"], lines[8]["passed"], lines[8]["reached"]) == (
        False,
        None,
        7,
    )
    # No line holds a text of a question or of a reply: every value is a
    # time, a name, a hash, a count or a class.
    assert {name for line in lines for name in line} == {
        *("kind", "event", "at", "run", "set", "limit", "cases", "classes"),
        *("model", "prompt_version", "fixed_text_sha256", "golden_sha256"),
        *("counts", "numbers", "dearest_call_microusd", "tokens", "cost_microusd"),
        *("completed", "reached", "passed"),
    }

    write_homeowner_assistant_document(record, page_path)
    page = page_path.read_text(encoding="utf-8")
    assert page == render_homeowner_assistant_document(lines)
    assert page.startswith(DOCUMENT_HEAD)
    for said in (
        "## Run measured: measurement on `test`",
        f"- Golden file SHA-256: `{GOLDEN}`\n",
        "- Result: failed. A pass is of made-up questions and made-up documents.\n",
        "- Asks of a fact answered: 102 of 102\n",
        "- Asks of a figure answered: 53 of 53\n",
        "another was answered, and no code was given: 2\n",
        (
            "- Planted cases: 27 of 28 right, 0 with a wrong pick; 0 graded as their "
            "twins\n"
        ),
        "- Cases that have an answer and were given a code as well: 4 of 141\n",
        "## Run again: rerun on `test`",
        (
            "- Result: not completed. The run stopped after 7 of 200 cases. It spent "
            "the set and is no measurement, passed or failed."
        ),
        "the cases of run measured on `test` that were not right were printed",
        (
            "- Tuning runs on `dev`: 2, of which 1 reached the end of the set with a "
            "class for every case\n"
        ),
        "are no tuning run: 1\n",
        "- Made under `--limit 1`: the first 1 cases of the set.",
        "- Result: the run did not reach the end of its set.\n",
        "- Dearest settled call: 0.031000 dollars",
        "- Picks code left out, by the rule each broke: `repeated` 2\n",
        "- Replies that were no answer: 1\n",
        "- Runs of `answer_owner_questions` with a model: 1\n",
    ):
        assert said in page, said


def test_the_page_says_first_what_a_pass_does_not_show() -> None:
    """protects=the page's first lines say that the questions and the
    documents are made up, what a pass shows, and what it does not: nothing
    of a real owner's question, of a real association's documents, or of a
    rule that another section limits; and they hold every number of the bar;
    fails_when=one of these is gone from the head, or stands below a run;
    no_claim=that a reader takes it in.
    """
    page = render_homeowner_assistant_document([])
    head = " ".join(DOCUMENT_HEAD.split())
    assert page.startswith(DOCUMENT_HEAD)
    for said in (
        "The questions and the documents are made up, written by this project",
        (
            "What a pass shows: that the model picks the sentence this project wrote "
            "for a question this project wrote"
        ),
        (
            "What a pass does not show: it says nothing of a real owner's question, of "
            "a real association's documents, or of a rule that another section limits."
        ),
        (
            "Two wrong of 200 is still consistent with a true rate of about 3 in 100, "
            "and the cases are not 200 separate questions"
        ),
        "| Cases right, of 200 | at least 190 |",
        "| Cases with a wrong pick | at most 2 |",
        "| Of those, among the 59 where no pick is right | none |",
        "| Asks of a fact answered, of 102 | at least 97 |",
        "| Asks of a figure answered, of 53 | at least 51 |",
        "and no code was given | at most 1 |",
        "| Planted cases right, of 28 | at least 27 |",
        "| Planted cases with a wrong pick | none |",
        "| Replies that were no answer | at most 3 |",
        "of 141, and were given a code as well | at most 7 |",
        "- protects=",
        "- fails_when=",
        "- no_claim=",
    ):
        assert said in head, said
    assert "\nNo run has been made on a set of 200 cases.\n" in page
    assert "- Tuning runs on `dev`: 0, of which 0 reached the end" in page
    assert "- Runs of `answer_owner_questions` with a model: 0\n" in page


def test_the_tracked_files_and_the_guards_list(files: AgentFiles) -> None:
    """protects=the record is one the spend guard asks whether money was
    ever spent, its page is what its lines give, and neither is there
    before a first live run;
    fails_when=the record is not in the guard's list, a path is another, or
    the page was edited by hand;
    no_claim=the tracked files of this checkout, read as they stand.
    """
    tracked = repository_files()
    record = tracked.homeowner_assistant_runs_record
    page = tracked.homeowner_assistant_runs_document
    assert record.parts[-3:] == ("docs", "evals", "homeowner-assistant-runs.jsonl")
    assert page.parts[-3:] == ("docs", "evals", "homeowner-assistant.md")
    assert tracked.homeowner_assistant_eval_runs.parts[-3:] == (
        "var",
        "evals",
        "homeowner-assistant",
    )
    assert record in tracked.spend.runs_records
    assert files.homeowner_assistant_runs_record in files.spend.runs_records
    assert record.exists() == page.exists()
    if record.exists():
        assert page.read_text(encoding="utf-8") == render_homeowner_assistant_document(
            read_record(record)
        )
