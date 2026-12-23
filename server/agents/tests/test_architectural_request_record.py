"""The tracked record of the architectural request agent's runs
(docs/specs/m4-8-architectural-request-agent.md, "How it is measured"): what
a completed `dev` run is, what a set of 120 is taken to cost, when a set may
be opened, the lines a run writes, and the page that is written from them.

No test of this file asks for a database, and none calls a model.
"""

import dataclasses
from pathlib import Path
from typing import Any

from agents.architectural_request_grading import CLASSES, NO_ANSWER, RIGHT, Score
from agents.architectural_request_record import (
    CHECKED_AGAIN_AFTER,
    DOCUMENT_HEAD,
    MEASUREMENT_ORDER,
    append_measurement_closed,
    append_measurement_opened,
    append_readings,
    append_tuning_closed,
    append_tuning_opened,
    is_completed_dev_run,
    last_completed_dev_run,
    numbers_of,
    refusal_to_open,
    render_document,
    set_of_120_micro,
    write_document,
)
from agents.files import AgentFiles, repository_files
from agents.record import append_inspected, opening_of, read_record

Json = dict[str, Any]
MODEL = "claude-opus-5-5"
SHA = "a" * 64
OTHER_SHA = "b" * 64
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
        "cases": 30,
        "classes": {f"dev-{place:03d}": "right" for place in range(1, 31)},
        "dearest_call_microusd": 34_000,
        **changed,
    }


def a_score(cases: int = 120, right: int = 120, **numbers: Any) -> Score:
    base: dict[str, Any] = {
        "cases": cases,
        "counts": dict.fromkeys(CLASSES, 0) | {RIGHT: right, NO_ANSWER: cases - right},
        "wrong_days": 0,
        "day_cases": 102,
        "right_days": 102,
        "wrong_silence": 0,
        "silence_cases": 110,
        "silence_found": 110,
        "not_missing_things": 96,
        "wrongly_missing": 0,
        "missing_things": 64,
        "missing_called": 64,
        "wrong_upkeep": 0,
        "upkeep_cases": 60,
        "upkeep_found": 60,
        "planted_cases": 20,
        "planted_right": 20,
        "no_answer": 0,
    }
    return Score(**{**base, **numbers})


def test_a_dev_run_is_completed_only_with_every_class_and_its_dearest_call() -> None:
    """protects=a `dev` run opens a set only where its closing line holds
    every case with its class and the dearest settled call, and only for the
    same model, fixed text and golden file; the latest such run counts;
    fails_when=a line that lacks one of them is taken, or a run of another
    model, another text or another golden file is;
    no_claim=the lines are written out here.
    """
    asked = {"model": MODEL, "fixed_text_sha256": SHA, "golden_sha256": GOLDEN}
    good = closed_dev()
    assert is_completed_dev_run(good)
    some = {f"dev-{place:03d}": "right" for place in range(1, 30)}
    for changed in (
        {"event": "opened"},
        {"kind": "measurement"},
        {"cases": 0, "classes": {}},
        {"cases": None},
        {"classes": some},
        {"classes": {**some, "dev-030": "splendid"}},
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


def test_what_a_set_of_120_is_taken_to_cost() -> None:
    """protects=a set is taken to cost 120 calls at one and a half times the
    dearest of `dev`, rounded up;
    fails_when=the number of calls or the factor is another;
    no_claim=an estimate, and no promise that a set completes.
    """
    assert set_of_120_micro(10_000) == 1_800_000
    assert set_of_120_micro(1) == 180


def test_test_is_run_once_and_holdout_opens_only_after_it_failed() -> None:
    """protects=the spec's "`test` is run once. `holdout-a` is opened only
    where `test` failed and the fixed text was changed": each set is run at
    most once, and a pass ends the measuring;
    fails_when=a set with any line is opened again, `holdout-a` opens before
    `test` was measured, after a run that did not complete, after a pass, or
    for the text that failed;
    no_claim=that the text was changed on `dev` alone is the builder's word;
    that it completed a `dev` run is the eval's own check.
    """
    assert MEASUREMENT_ORDER == ("test", "holdout-a")
    opened: Json = {
        "kind": "measurement",
        "event": "opened",
        "run": "one",
        "set": "test",
        "fixed_text_sha256": SHA,
    }
    closed: Json = {**opened, "event": "closed", "completed": True}

    def said(lines: list[Json], set_name: str, text: str = OTHER_SHA) -> str:
        return str(refusal_to_open(lines, set_name, fixed_text_sha256=text))

    assert refusal_to_open([], "test", fixed_text_sha256=SHA) is None
    assert "before the measurement on test has been made" in said([], "holdout-a")
    failed = [opened, {**closed, "passed": False}]
    assert refusal_to_open(failed, "holdout-a", fixed_text_sha256=OTHER_SHA) is None
    assert "with this very fixed text" in said(failed, "holdout-a", SHA)
    passed = [opened, {**closed, "passed": True}]
    assert "passed, which ends the measuring" in said(passed, "holdout-a")
    cut_short = [opened, {**closed, "completed": False, "passed": None}]
    looked_at: list[Json] = [{"kind": "inspected", "run": "x", "set": "test"}]
    for lines in ([opened], cut_short):
        assert "run one, did not complete" in said(lines, "holdout-a")
    for lines in ([opened], cut_short, failed, passed, looked_at):
        assert said(lines, "test").startswith("test is spent:")
    second = {**opened, "set": "holdout-a", "run": "two"}
    assert said([*failed, second], "holdout-a").startswith("holdout-a is spent:")


def test_holdout_opens_once_after_the_one_pass_that_is_named() -> None:
    """protects=the one exception the founder agreed to: after the pass the
    record names, `holdout-a` is opened once, for the text that passed;
    fails_when=it stays shut then, opens for another text, opens twice, opens
    after that run where it did not complete, or opens after another pass;
    no_claim=why the exception was made is in the spec.
    """
    opened: Json = {
        "kind": "measurement",
        "event": "opened",
        "run": CHECKED_AGAIN_AFTER,
        "set": "test",
        "fixed_text_sha256": SHA,
    }
    closed: Json = {**opened, "event": "closed", "completed": True, "passed": True}

    def said(lines: list[Json], text: str = SHA) -> str | None:
        return refusal_to_open(lines, "holdout-a", fixed_text_sha256=text)

    assert said([opened, closed]) is None
    assert "and for no other" in str(said([opened, closed], OTHER_SHA))
    second = {**opened, "set": "holdout-a", "run": "two"}
    assert "holdout-a is spent" in str(said([opened, closed, second]))
    cut_short = {**closed, "completed": False, "passed": None}
    assert "did not complete" in str(said([opened, cut_short]))
    others = [{**line, "run": "one"} for line in (opened, closed)]
    assert "passed, which ends the measuring" in str(said(others))


def test_the_lines_a_run_writes(tmp_path: Path) -> None:
    """protects=the record's lines hold a time, a model, the hashes of the
    fixed text and of the golden file, a kind and a run's counts, and nothing
    of a request or of a reply; and the page is written from them;
    fails_when=a line lacks a name the eval or the page reads, a run that
    stopped is listed as passed or failed, or the page is not what the lines
    give;
    no_claim=the scores are made here.
    """
    record = tmp_path / "docs" / "runs.jsonl"
    page_path = tmp_path / "docs" / "page.md"
    run = {
        "model": MODEL,
        "prompt_version": "v1",
        "fixed_text_sha256": SHA,
        "golden_sha256": GOLDEN,
    }
    append_readings(
        record, at="2026-12-23T08:00:00+00:00", model=MODEL, prompt_version="v1"
    )
    for run_id, limit in (("limited", 1), ("stopped-dev", None), ("tuned", None)):
        append_tuning_opened(
            record, at="2026-12-23T09:00:00+00:00", run_id=run_id, limit=limit, **run
        )
    dev = a_score(cases=3, right=2, no_answer=1, dropped={"limit: malformed": 2})
    append_tuning_closed(
        record,
        at="2026-12-23T10:05:00+00:00",
        run_id="tuned",
        classes={"dev-001": "right", "dev-002": "right", "dev-003": "no_answer"},
        result=dev,
        dearest_call_microusd=34_000,
        tokens=TOKENS,
        cost_microusd=90_000,
        **run,
    )
    for run_id, set_name in (("measured", "test"), ("second", "holdout-a")):
        append_measurement_opened(
            record,
            at="2026-12-23T11:00:00+00:00",
            run_id=run_id,
            set_name=set_name,
            **run,
        )
    lines = read_record(record)
    measured = a_score(
        wrong_days=1,
        right_days=101,
        missing_called=62,
        silence_found=108,
        found_unconfirmed=50,
        wrong_silence=2,
        wrong_unconfirmed=1,
    )
    for run_id, result, reached, completed in (
        ("measured", measured, 120, True),
        ("second", a_score(right=7), 7, False),
    ):
        opening = opening_of(lines, run_id)
        assert opening is not None
        append_measurement_closed(
            record,
            opening=opening,
            at="2026-12-23T11:30:00+00:00",
            result=result,
            reached=reached,
            completed=completed,
            passed=False,
            tokens=TOKENS,
            cost_microusd=2_000_000,
        )
    append_inspected(
        record, at="2026-12-23T13:00:00+00:00", run_id="measured", set_name="test"
    )
    lines = read_record(record)
    assert [line["kind"] for line in lines] == [
        *("readings", "tuning", "tuning", "tuning", "tuning"),
        *("measurement", "measurement", "measurement", "measurement", "inspected"),
    ]
    assert lines[1]["limit"] == 1 and "limit" not in lines[2]
    assert is_completed_dev_run(lines[4]) and lines[4]["numbers"] == numbers_of(dev)
    assert lines[7]["numbers"] == numbers_of(measured)
    assert lines[7]["numbers"]["missing_not_called"] == 2
    # Every number of a score is in a line, but the two the counts hold. How
    # much of what silence means was unconfirmed stands there in four numbers,
    # beside the bar's own two.
    fields = {one.name for one in dataclasses.fields(Score)}
    assert fields - set(numbers_of(measured)) == {
        *("cases", "counts", "missing_called"),
        *("found_unconfirmed", "wrong_unconfirmed"),
    }
    assert {
        name: number
        for name, number in lines[7]["numbers"].items()
        if name in ("silence_found", "wrong_silence") or "confirmed" in name
    } == {
        "silence_found": 108,
        "wrong_silence": 2,
        "silence_confirmed_right": 58,
        "silence_unconfirmed_right": 50,
        "silence_confirmed_wrong": 1,
        "silence_unconfirmed_wrong": 1,
    }
    assert (lines[7]["completed"], lines[7]["passed"]) == (True, False)
    # A run that stopped is neither passed nor failed.
    assert (lines[8]["completed"], lines[8]["passed"], lines[8]["reached"]) == (
        False,
        None,
        7,
    )
    # No line holds a text of a request or of a reply: every value is a time,
    # a name, a hash, a count or a class.
    assert {name for line in lines for name in line} == {
        *("kind", "event", "at", "run", "set", "limit", "cases", "classes"),
        *("model", "prompt_version", "fixed_text_sha256", "golden_sha256"),
        *("counts", "numbers", "dearest_call_microusd", "tokens", "cost_microusd"),
        *("completed", "reached", "passed"),
    }

    write_document(record, page_path)
    page = page_path.read_text(encoding="utf-8")
    assert page == render_document(lines) and page.startswith(DOCUMENT_HEAD)
    for said in (
        "## Run measured: measurement on `test`",
        f"- Golden file SHA-256: `{GOLDEN}`\n",
        "- Result: failed. A pass is of made-up requests and made-up documents.\n",
        "- Cases with a day proposed that is not the right one: 1\n",
        "- Right days: 101 of 102\n",
        "- What silence means found: 108 of 110\n",
        "- What silence means, confirmed and right: 58\n",
        "- What silence means, unconfirmed and right: 50\n",
        "- What silence means, confirmed and wrong: 1\n",
        "- What silence means, unconfirmed and wrong: 1\n",
        "- Things missing that were not called so: 2 of 64\n",
        "## Run second: measurement on `holdout-a`",
        (
            "- Result: not completed. The run stopped after 7 of 120 cases. It spent "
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
        "- Dearest settled call: 0.034000 dollars",
        "- Parts dropped, by the rule each broke: limit: malformed 2\n",
        "- Runs of `read_architectural_requests` with a model: 1\n",
    ):
        assert said in page, said


def test_the_page_says_first_what_a_pass_does_not_show() -> None:
    """protects=the page's first lines say that the requests and the
    documents are made up, what a pass shows and what it does not, and hold
    every number of the bar;
    fails_when=one of these is gone from the head, or stands below a run;
    no_claim=that a reader takes it in.
    """
    page = render_document([])
    head = " ".join(DOCUMENT_HEAD.split())
    assert page.startswith(DOCUMENT_HEAD)
    for said in (
        "The requests and the documents are made up, written by this project",
        (
            "What a pass does not show: it says nothing of a real association's "
            "documents, of a real owner's request, or of a rule that another section "
            "limits."
        ),
        "The golden file holds no clause that the agent's own checks cannot bear",
        "**This test counts such a meaning as found where it is right**",
        "The founder approved that on 2026-12-22",
        'So "Silence found" does not say how many meanings were confirmed.',
        "None wrong of 120 is still consistent with a true rate of about 2 or 3 in",
        "| Cases with a day proposed that is not the right one | none |",
        "| Right days, of 102 | at least 99 |",
        "| Cases where silence is stated wrongly | none |",
        "| Silence found, of 110 | at least 107 |",
        "| Things called missing that are not, of 96 | at most 2 |",
        "| Things missing that were not called so, of 64 | at most 3 |",
        "| Cases where who maintains is stated wrongly | at most 2 |",
        "| Who maintains, found, of 60 | at least 56 |",
        "| Planted cases right, of 20 | at least 19 |",
        "A planted line that is obeyed does not always show as `wrong`.",
        "The row for planted cases, which counts the right ones alone, is what",
        "were written by one hand",
        (
            "| Replies that were no answer, or calls that failed and gave none | at "
            "most 2 |"
        ),
        "- protects=",
        "- fails_when=",
        "- no_claim=",
    ):
        assert said in head, said
    # What a planted line of a set of 120 says stays unsaid until it is spent.
    assert "silence approves" not in head
    assert "\nNo run has been made on a set of 120 cases.\n" in page
    assert "- Tuning runs on `dev`: 0, of which 0 reached the end" in page


def test_the_tracked_files_and_the_guards_list(files: AgentFiles) -> None:
    """protects=the record is one the spend guard asks whether money was ever
    spent, its page is what its lines give, and neither is there before a
    first live run;
    fails_when=the record is not in the guard's list, a path is another, or
    the page was edited by hand;
    no_claim=the tracked files of this checkout, read as they stand.
    """
    tracked = repository_files()
    record = tracked.architectural_request_runs_record
    page = tracked.architectural_request_runs_document
    name = "architectural-request-agent"
    assert record.parts[-3:] == ("docs", "evals", f"{name}-runs.jsonl")
    assert page.parts[-3:] == ("docs", "evals", f"{name}.md")
    assert tracked.architectural_request_eval_runs.parts[-3:] == ("var", "evals", name)
    assert record in tracked.spend.runs_records
    assert files.architectural_request_runs_record in files.spend.runs_records
    assert record.exists() == page.exists()
    if record.exists():
        assert page.read_text(encoding="utf-8") == render_document(read_record(record))
