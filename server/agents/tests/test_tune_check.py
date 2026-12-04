"""The check of a run's candidate (criterion T2-14 of
docs/specs/t2-a-tuning-harness.md): the starting text and the candidate
of one run, each asked once for every case of the set that is held back,
under the run's own model and under an id of the check's own. And the two
commands that start a run and a check (criterion T2-15): what a hosted
copy and an image without DSPy are told, and how each command ends.

Every request goes to a scripted transport in the provider's place:
nothing is sent, and no model is called. No test of this file asks for a
database.
"""

import dataclasses
import json
import re
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from django.conf import settings

from agents import model as model_module
from agents.evalrun import EvalError, spent_by
from agents.files import AgentFiles
from agents.inspection_grading import CLASSES, grade_case
from agents.inspection_model import (
    INSPECTION_PROMPTS,
    INSTRUCTIONS_V1,
    fixed_text_sha256,
)
from agents.record import RecordError
from agents.spend import SpendGuard, SpendLocked, read_ledger
from agents.tests.inspection_eval_support import CALL_MICRO, MODEL, USAGE
from agents.tests.support import api_error, held, jsonl, manage, message
from agents.tests.tune_support import (
    Checked,
    Ran,
    Scripted,
    TuneWorld,
    closed_after,
    lawn_only_with,
    mended,
    run_check,
    run_tune,
    with_tuning_files,
    write_tune_world,
)
from tuning import inspection as tuned
from tuning import record
from tuning.run import Ended

Json = dict[str, Any]

START = INSTRUCTIONS_V1
CANDIDATE = mended(START)
# A sentence no code of the project holds.
MARKED = "ZEBRA CROSSES THE QUIET ORCHARD AT NOON"
SENTENCE = (
    "Each text was asked once for each case. How far one text differs from "
    "itself between two passes was not measured, so a difference of a few "
    "cases may be chance."
)


@pytest.fixture
def tuning_files(files: AgentFiles, tmp_path: Path) -> Iterator[AgentFiles]:
    yield from with_tuning_files(files, tmp_path)


@pytest.fixture
def world(tmp_path: Path) -> TuneWorld:
    return write_tune_world(tmp_path / "world")


def the_run(world: TuneWorld, files: AgentFiles) -> Ran:
    """The run of T2-6: a proposal that mends the starting text is put
    forward as the candidate."""
    transport = Scripted(
        world, photographs=lawn_only_with(world), proposals=[CANDIDATE]
    )
    ran = run_tune(world, files, transport, budget="400")
    assert ran.status == 0 and "ended: full_score" in ran.said, ran.output
    assert (ran.folder / "candidate.txt").read_bytes() == CANDIDATE.encode()
    return ran


def with_a_lawn(world: TuneWorld, set_name: str) -> int:
    """How many cases of a set hold a lawn that is not kept."""
    return sum(
        1
        for case in world.of_set(set_name)
        if [one for one in world.right_answer(case)["found"] if one["kind"] == "lawn"]
    )


def test_a_check_asks_both_texts_once_for_each_case_that_was_held_back(
    world: TuneWorld,
    tuning_files: AgentFiles,
    marker_key: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=a candidate is compared with the text it came from on
    cases no run scored a text on, under the model it was chosen with,
    and what the check cost is read under the check's own id, so that
    what a run cost is not moved by its checks (T2-14, T2-12);
    fails_when=on the run of T2-6 a check asks a case of another set than
    `check`, asks a case another number of times than twice or the
    candidate before the starting text, calls another model than the
    run's though the setting names another, reserves a call under the
    run's id, moves what `spent_by` gives for the run's id, writes a
    `check_opened` or a `checked` line without a field "The records"
    names, prints the sentence in other words, ends with another status
    than 0, or changes a byte of the Inspection agent's own record;
    no_claim=a scripted transport stands in for the provider, under
    which the starting text misses each lawn that is not kept and the
    candidate finds it.
    """
    files = tuning_files
    ran = the_run(world, files)
    before = spent_by(read_ledger(files.spend_ledger), ran.run_id)
    files.inspection_runs_record.parent.mkdir(parents=True, exist_ok=True)
    files.inspection_runs_record.write_bytes(b'{"kind":"rounds"}\n')
    # The setting names another model: the check takes the run's own.
    monkeypatch.setattr(settings, "INSPECTION_AGENT_MODEL", "stand-in")
    transport = Scripted(world, photographs=lawn_only_with(world))
    checked = run_check(world, files, transport, ran.run_id)
    assert checked.status == 0, checked.output
    assert checked.check_id != ran.run_id

    # Each case of `check` twice, the starting text first, and no other.
    cases = [case["id"] for case in world.of_set("check")]
    assert len(cases) == 60 and transport.proposing == []
    asked = [
        (got.case["id"], got.instructions) for got in transport.photographed if got.case
    ]
    assert asked == [(case, text) for case in cases for text in (START, CANDIDATE)]
    assert {got.sent["model"] for got in transport.photographed} == {MODEL}
    assert files.inspection_runs_record.read_bytes() == b'{"kind":"rounds"}\n'

    # Every call under the check's own id, with the run's beside it.
    ledger = read_ledger(files.spend_ledger)
    assert spent_by(ledger, ran.run_id) == before
    of_check = ledger.of_run(checked.check_id)
    assert len(of_check) == 120 == len(ledger.attempts) - before.attempts
    for attempt in of_check:
        assert set(attempt.purpose) == {"run", "of", "case", "text", "rollout"}
        assert attempt.purpose["of"] == ran.run_id
        assert all(isinstance(value, str) for value in attempt.purpose.values())
    assert [attempt.purpose["rollout"] for attempt in of_check] == [
        str(number) for number in range(1, 121)
    ]

    # The three lines the check adds to nothing but the record's end.
    opened, _closed, check_opened, done = checked.record
    prompt = INSPECTION_PROMPTS["v1"]
    candidate_sha256 = fixed_text_sha256(
        dataclasses.replace(prompt, instructions=CANDIDATE)
    )
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT[\d:.]+\+00:00", check_opened.pop("at"))
    assert check_opened == {
        "kind": "check_opened",
        "check_id": checked.check_id,
        "run": ran.run_id,
        "model": MODEL,
        "check": "check",
        "tune_sha256": opened["tune_sha256"],
        "start_fixed_text_sha256": fixed_text_sha256(prompt),
        "candidate_fixed_text_sha256": candidate_sha256,
        "max_usd": "3",
    }
    lawns = with_a_lawn(world, "check")
    assert 0 < lawns < 60
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT[\d:.]+\+00:00", done.pop("at"))
    assert set(done["start"]) == set(done["candidate"]) == set(CLASSES)
    assert done == {
        "kind": "checked",
        "check_id": checked.check_id,
        "run": ran.run_id,
        "start": {
            "right": 60 - lawns,
            "false_finding": 0,
            "missed": lawns,
            "passed_as_clean": 0,
            "unusable": 0,
        },
        "candidate": {
            "right": 60,
            "false_finding": 0,
            "missed": 0,
            "passed_as_clean": 0,
            "unusable": 0,
        },
        "sent": 120,
        "tokens": {
            "input": 120 * USAGE["input_tokens"],
            "output": 120 * USAGE["output_tokens"],
            "cache_read": 0,
            "cache_write": 120 * USAGE["cache_creation_input_tokens"],
        },
        "cost_microusd": 120 * CALL_MICRO,
    }

    # What it prints: the two counts, and the sentence as written.
    assert checked.said[0] == (
        f"check {checked.check_id} of run {ran.run_id}: 60 cases of check, model "
        f"{MODEL}, limit 3 dollars"
    )
    assert (
        f"the starting text v1: right {60 - lawns}, false finding 0, missed {lawns}, "
        "passed as clean 0, unusable 0, of 60"
    ) in checked.said
    assert (
        "the candidate: right 60, false finding 0, missed 0, passed as clean 0, "
        "unusable 0, of 60"
    ) in checked.said
    assert record.ASKED_ONCE == SENTENCE and SENTENCE in checked.said
    assert checked.said[-1].startswith("cost: ")

    # The check's own rollouts, in the run's folder, and the page.
    lines = checked.lines
    assert [line["case"] for line in lines] == [case for case, _ in asked]
    assert {line["set"] for line in lines} == {"check"}
    assert all(line["sent"] and line["cost_microusd"] == CALL_MICRO for line in lines)
    assert files.tuning_runs_document is not None
    page = files.tuning_runs_document.read_text()
    assert page == record.render_document(checked.record)
    assert f"### Check {checked.check_id}" in page and f"- {SENTENCE}" in page
    assert f"- The starting text: right {60 - lawns}, false finding 0" in page
    # A check with an opening line and no other is shown as not closed.
    killed = record.render_document(checked.record[:-1])
    assert "- Result: not closed. The check ended with no closing line." in killed


def test_a_check_that_cannot_start_is_refused_before_the_lock(
    world: TuneWorld,
    tuning_files: AgentFiles,
    marker_key: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=a check compares the two texts a run names, on the file
    the run scored them on, and marks nothing where it cannot: what a
    person changed since the run is seen before a call is made (T2-14);
    fails_when=a check of a run that put no candidate forward, of a run
    with no closing line, of a `candidate.txt` with one character
    changed, of a starting version whose hash is no longer the opening
    line's, or of a tune file that was written again with another case
    is not refused; is refused after the lock was asked for; writes a
    line; or sends a request; or a check with no limit or no run is not
    refused;
    no_claim=the lock is held by a guard of the test's own, so a check
    that asked for it would be refused for that.
    """
    files = tuning_files
    assert files.tuning_runs_record is not None
    ran = the_run(world, files)
    # A second run, under a provider that reads every picture rightly: it
    # had nothing to tune and put nothing forward.
    nothing = run_tune(world, files, Scripted(world), budget="66")
    assert "ended: nothing_to_tune" in nothing.said
    whole = files.tuning_runs_record.read_bytes()
    assert len(ran.record) == 4
    transport = Scripted(world)
    guard = held(files)

    def refused(run_id: str | None, **named: Any) -> str:
        with pytest.raises(EvalError) as raised:
            run_check(world, files, transport, run_id, **named)
        assert files.tuning_runs_record is not None
        assert files.tuning_runs_record.read_bytes() == whole
        assert transport.got == []
        assert not list(ran.folder.glob("check-*"))
        return raised.value.reason

    path = ran.folder / "candidate.txt"
    assert refused(nothing.run_id) == f"run {nothing.run_id} put no candidate forward"
    assert refused("20260101T000000000000Z") == (
        "the record of the tuning runs holds no run 20260101T000000000000Z"
    )
    assert "--run is needed" in refused(None)
    # A run with no closing line.
    first, _, rest = whole.partition(b"\n")
    files.tuning_runs_record.write_bytes(first + b"\n")
    with pytest.raises(EvalError) as not_closed:
        run_check(world, files, transport, ran.run_id)
    assert not_closed.value.reason == (
        f"run {ran.run_id} is not closed: it put nothing forward"
    )
    assert files.tuning_runs_record.read_bytes() == first + b"\n"
    files.tuning_runs_record.write_bytes(whole)
    assert rest
    # A candidate with one character changed, and one that is gone.
    path.write_bytes(CANDIDATE.replace("grass", "Grass").encode())
    assert refused(ran.run_id) == (
        f"{path} is not the candidate run {ran.run_id} put forward"
    )
    path.write_bytes(CANDIDATE.encode() + b"\xff")
    assert refused(ran.run_id) == (
        f"{path} is not the candidate run {ran.run_id} put forward"
    )
    path.unlink()
    assert refused(ran.run_id) == f"{path} does not exist"
    path.write_bytes(CANDIDATE.encode())
    # A starting version that is no longer the run's.
    with monkeypatch.context() as changed:
        changed.setitem(
            INSPECTION_PROMPTS,
            "v1",
            dataclasses.replace(INSPECTION_PROMPTS["v1"], instructions=START + "\n"),
        )
        assert refused(ran.run_id) == (
            f"the fixed text v1 is no longer the text run {ran.run_id} started from"
        )
    # A tune file that was written again with another case.
    last = world.tune_cases[-1]
    world.write_tune([*world.tune_cases[:-1], {**last, "walked_on": "2025-06-30"}])
    assert refused(ran.run_id) == (
        f"{world.tune} is no longer the file the texts of run {ran.run_id} "
        "were scored on"
    )
    world.write_tune()
    # A limit that is none.
    assert "--max-usd is needed" in refused(ran.run_id, max_usd=None)
    assert "an amount above zero" in refused(ran.run_id, max_usd="0")
    with monkeypatch.context() as outside:
        outside.setattr(settings, "TESTING", False)
        assert refused(ran.run_id) == "--fixture is accepted only under HA_TESTING"
    # With everything as the run left it, the one thing in the way is the
    # lock; and once it is let go the check runs.
    with pytest.raises(SpendLocked):
        run_check(world, files, transport, ran.run_id)
    assert files.tuning_runs_record.read_bytes() == whole
    guard.unlock()
    checked = run_check(
        world, files, Scripted(world, photographs=lawn_only_with(world)), ran.run_id
    )
    assert checked.status == 0, checked.output


def a_second_check_runs(world: TuneWorld, files: AgentFiles, ran: Ran) -> Checked:
    """After a check that stopped: a second check of the same run takes
    the lock and runs under an id of its own."""
    checked = run_check(
        world, files, Scripted(world, photographs=lawn_only_with(world)), ran.run_id
    )
    assert checked.status == 0, checked.output
    kinds = [line["kind"] for line in checked.record]
    assert kinds == ["opened", "closed", "check_opened", "check_stopped"] + [
        "check_opened",
        "checked",
    ]
    ids = [line.get("check_id") for line in checked.record[2:]]
    assert ids[0] == ids[1] != ids[2] == ids[3] == checked.check_id
    assert len(checked.lines) == 120
    return checked


def test_a_check_that_reaches_its_own_limit_stops_and_says_why(
    world: TuneWorld, tuning_files: AgentFiles, marker_key: str
) -> None:
    """protects=a check can spend no more than a person said, and a
    check that stopped says so in the tracked record, with what it cost,
    and counts nothing for either text (T2-14);
    fails_when=a check whose calls reach its limit goes on past the call
    the guard refused, writes a `checked` line, writes no `check_stopped`
    line with the guard's own reason, the rollouts it made and what the
    ledger holds under its id, ends with status 0, prints a count for a
    text, keeps the lock, or a second check of the run cannot be made
    under an id of its own;
    no_claim=the scripted provider says each reply cost 4,000 output
    tokens, so that the limit is reached within a few calls.
    """
    files = tuning_files
    ran = the_run(world, files)
    dear = {**USAGE, "output_tokens": 4_000}
    each = 700 * 4 + 4_000 * 20 + 1_200 * 5
    transport = Scripted(
        world,
        photographs=lambda case, text: message(world.right_answer(case), usage=dear),
    )
    checked = run_check(world, files, transport, ran.run_id, max_usd="1.5")
    assert checked.status == 1, checked.output
    settled = len(transport.photographed)
    assert 0 < settled < 120
    stopped = checked.record[-1]
    assert stopped["kind"] == "check_stopped"
    assert (stopped["check_id"], stopped["run"]) == (checked.check_id, ran.run_id)
    assert re.fullmatch(
        r"an attempt that can cost \d+\.\d{6} dollars would take this run, at "
        r"\d+\.\d{6}, past its limit of 1\.500000",
        stopped["why"],
    )
    assert stopped["rollouts"] == settled + 1
    assert stopped["cost_microusd"] == settled * each
    assert stopped["tokens"]["output"] == settled * 4_000
    assert f"the check stopped: {stopped['why']}" in checked.said
    assert not [line for line in checked.said if "right " in line]
    assert SENTENCE not in checked.said
    lines = checked.lines
    assert len(lines) == settled + 1
    assert lines[-1]["class"] is None and lines[-1]["sent"] is False
    assert files.tuning_runs_document is not None
    page = files.tuning_runs_document.read_text()
    assert f"- Result: stopped ({stopped['why']}) after {settled + 1} rollouts" in page
    # A stop with a reason of the project's own keeps no error.
    assert not list(ran.folder.glob("check-*-stopped.txt"))
    a_second_check_runs(world, files, ran)


def test_a_check_that_an_error_of_no_known_class_stops_says_its_class(
    world: TuneWorld,
    tuning_files: AgentFiles,
    marker_key: str,
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
) -> None:
    """protects=a check never ends with status 0, and never without its
    closing line, after an error nobody foresaw, and tells a terminal
    nothing of the error but its class (T2-14);
    fails_when=a check in which the grading raises a `KeyError` whose
    text is a marked sentence, at its third rollout, raises out of the
    command, writes no `check_stopped` line with the reason `KeyError`,
    ends with status 0, sends a request after it, writes a word of the
    sentence to a terminal or to the record, does not write the error
    whole to a file of the run's folder, keeps the lock, or a second
    check of the run cannot be made under an id of its own;
    no_claim=the grading is made to raise for the length of the first
    check.
    """
    files = tuning_files
    ran = the_run(world, files)
    graded: list[str] = []

    def raises(case: Json, *handed: Any) -> Any:
        graded.append(case["id"])
        if len(graded) == 3:
            raise KeyError(MARKED)
        return grade_case(case, *handed)

    transport = Scripted(world, photographs=lawn_only_with(world))
    with monkeypatch.context() as broken:
        broken.setattr(tuned, "grade_case", raises)
        checked = run_check(world, files, transport, ran.run_id)
    assert checked.status == 1, checked.output
    stopped = checked.record[-1]
    assert (stopped["kind"], stopped["why"]) == ("check_stopped", "KeyError")
    assert (stopped["rollouts"], len(transport.photographed)) == (3, 3)
    assert stopped["cost_microusd"] == 3 * CALL_MICRO
    assert "the check stopped: KeyError" in checked.said
    captured = capfd.readouterr()
    assert files.tuning_runs_record is not None
    everywhere = (
        checked.output
        + captured.out
        + captured.err
        + files.tuning_runs_record.read_text()
    )
    assert not [word for word in MARKED.split() if len(word) > 4 and word in everywhere]
    # The error whole, for a person to open, in the run's folder.
    kept = ran.folder / f"check-{checked.check_id}-stopped.txt"
    assert f"the error that stopped the check is in {kept}" in checked.said
    whole = json.loads(kept.read_text(encoding="ascii"))
    assert MARKED in whole and "Traceback" in whole and "KeyError" in whole
    lines = checked.lines
    assert [line["class"] for line in lines] == [lines[0]["class"], "right", None]
    a_second_check_runs(world, files, ran)


def but_for_its_check(line: Json) -> Json:
    """A line of the record without its check's id and its time."""
    return {
        name: value for name, value in line.items() if name not in ("check_id", "at")
    }


def test_a_check_whose_close_cannot_be_printed_is_written_before_it_is_said(
    world: TuneWorld, tuning_files: AgentFiles, marker_key: str
) -> None:
    """protects=120 paid calls are not lost at a check's last step: its
    `checked` line and the page are written before a word of its close is
    printed, so that a terminal that was closed loses the words alone
    ("The check of a candidate", in a run's order);
    fails_when=a check whose printing raises `BrokenPipeError` from the
    first line of its close lacks its `checked` line, holds another one
    than the same check holds where it can print, lacks its entry of the
    page, ends with status 0, raises out of the function, or keeps the
    lock;
    no_claim=the terminal is a function of the test's own that raises; a
    scripted transport stands in for the provider.
    """
    files = tuning_files
    assert files.tuning_runs_document is not None
    ran = the_run(world, files)
    answers = lawn_only_with(world)
    whole = run_check(world, files, Scripted(world, photographs=answers), ran.run_id)
    assert whole.status == 0, whole.output
    asked = Scripted(world, photographs=answers)
    broken = run_check(world, files, asked, ran.run_id, write=closed_after(1, MARKED))
    assert broken.status == 1
    # The check did not stop; its close is not whole, and what the
    # printing raised is kept beside the check's other file.
    assert broken.ended == Ended(stopped=False, whole=False)
    unprinted = ran.folder / f"check-{broken.check_id}-close-failed.txt"
    kept = json.loads(unprinted.read_text(encoding="ascii"))
    assert "BrokenPipeError" in kept and MARKED in kept
    # Its first line was printed, and no word of its close.
    assert len(broken.said) == 1 and broken.said[0].startswith("check ")
    assert len(asked.photographed) == 120 == len(broken.lines)
    lines = broken.record
    assert [line["kind"] for line in lines[2:]] == ["check_opened", "checked"] * 2
    assert lines[5]["check_id"] == broken.check_id != whole.check_id
    assert but_for_its_check(lines[5]) == but_for_its_check(lines[3])
    assert lines[5]["candidate"]["right"] == 60 and lines[5]["sent"] == 120
    page = files.tuning_runs_document.read_text()
    assert page == record.render_document(lines)
    assert page.count("- The candidate: right 60, ") == 2 and "not closed" not in page
    held(files).unlock()


def test_a_check_whose_line_cannot_be_written_says_so_and_ends_with_1(
    world: TuneWorld,
    tuning_files: AgentFiles,
    marker_key: str,
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
) -> None:
    """protects=a check whose record cannot be written at its close does
    not end as if it had been: it says what it counted and that its close
    was not written whole, and its status is 1 ("The check of a
    candidate");
    fails_when=a check in which the appending of the `checked` line
    raises an `OSError` raises out of the function, ends with status 0,
    does not say that its close was not written whole, writes a word of
    the error's text to a terminal, or keeps the lock;
    no_claim=the record's function is made to raise for the length of
    this test.
    """
    files = tuning_files
    ran = the_run(world, files)

    def raises(*handed: Any, **named: Any) -> None:
        raise OSError(MARKED)

    monkeypatch.setattr(record, "append_checked", raises)
    transport = Scripted(world, photographs=lawn_only_with(world))
    checked = run_check(world, files, transport, ran.run_id)
    assert checked.status == 1, checked.output
    assert [line["kind"] for line in checked.record[2:]] == ["check_opened"]
    assert "the candidate: right 60, false finding 0, missed 0, " in checked.output
    assert checked.ended == Ended(stopped=False, whole=False)
    assert checked.said[-2:] == not_whole(ran, checked, "OSError")
    captured = capfd.readouterr()
    everywhere = checked.output + captured.out + captured.err
    assert not [word for word in MARKED.split() if len(word) > 4 and word in everywhere]
    held(files).unlock()


def not_whole(ran: Ran, checked: Checked, reason: str) -> list[str]:
    """The two lines a check says last of a close that was not written
    whole, where the error could be kept in the run's folder."""
    kept = ran.folder / f"check-{checked.check_id}-close-failed.txt"
    return [
        f"the close of the check was not written whole: {reason}",
        f"the error that kept it from being written is in {kept}",
    ]


def test_a_stopped_check_whose_line_cannot_be_written_says_so(
    world: TuneWorld,
    tuning_files: AgentFiles,
    marker_key: str,
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
) -> None:
    """protects=a failure of a check's close is said whatever the check
    had come to: a check that had stopped and then could not write its
    `check_stopped` line does not leave a `check_opened` line with no
    word of why ("The check of a candidate");
    fails_when=a check that reached its own limit, and whose
    `check_stopped` line then cannot be appended, raises out of the
    function, says nothing of its close, does not say why it stopped,
    does not keep the close's error whole in a file of the run's folder,
    writes a word of that error's text to a terminal, ends with status 0,
    or keeps the lock;
    no_claim=the record's function is made to raise for the length of
    this test; the scripted provider says each reply cost 4,000 output
    tokens.
    """
    files = tuning_files
    ran = the_run(world, files)

    def raises(*handed: Any, **named: Any) -> None:
        raise OSError(MARKED)

    monkeypatch.setattr(record, "append_check_stopped", raises)
    dear = {**USAGE, "output_tokens": 4_000}
    transport = Scripted(
        world,
        photographs=lambda case, text: message(world.right_answer(case), usage=dear),
    )
    checked = run_check(world, files, transport, ran.run_id, max_usd="1.5")
    assert checked.status == 1 and checked.ended == Ended(stopped=True, whole=False)
    assert [line for line in checked.said if line.startswith("the check stopped: ")]
    assert "past its limit of 1.500000" in checked.said[1]
    assert checked.said[-2:] == not_whole(ran, checked, "OSError")
    unwritten = ran.folder / f"check-{checked.check_id}-close-failed.txt"
    kept = json.loads(unwritten.read_text(encoding="ascii"))
    assert MARKED in kept and "OSError" in kept and "Traceback" in kept
    assert [line["kind"] for line in checked.record[2:]] == ["check_opened"]
    captured = capfd.readouterr()
    everywhere = checked.output + captured.out + captured.err
    assert not [word for word in MARKED.split() if len(word) > 4 and word in everywhere]
    held(files).unlock()


def test_a_record_torn_before_the_lock_gains_no_line_of_a_check(
    world: TuneWorld,
    tuning_files: AgentFiles,
    marker_key: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=a check adds no line to a record that a person must
    repair: it reads the tracked record whole under the lock, before its
    opening line, as a run does, and not only before the lock, where it
    reads it to refuse what can be refused there ("The check of a
    candidate");
    fails_when=a line of the record that is torn after the check's first
    reading and before its lock gains a `check_opened` line, or any line,
    of the check; the check sends a request or writes a file; it is
    refused with another error than the record's own; or it keeps the
    lock;
    no_claim=the torn line is written by the test, as another process
    would write it, at the moment the check asks for the lock.
    """
    files = tuning_files
    assert files.tuning_runs_record is not None
    ran = the_run(world, files)
    whole = files.tuning_runs_record.read_bytes()
    torn = b'{"kind":"check_opened","check_id":"2026'
    lock = SpendGuard.lock

    def torn_then_locked(guard: SpendGuard) -> None:
        assert files.tuning_runs_record is not None
        with files.tuning_runs_record.open("ab") as tracked:
            tracked.write(torn)
        lock(guard)

    transport = Scripted(world, photographs=lawn_only_with(world))
    with monkeypatch.context() as between:
        between.setattr(SpendGuard, "lock", torn_then_locked)
        with pytest.raises(RecordError) as refused:
            run_check(world, files, transport, ran.run_id)
    assert refused.value.reason.startswith(
        f"{files.tuning_runs_record} does not parse at line 3"
    )
    assert files.tuning_runs_record.read_bytes() == whole + torn
    assert transport.got == [] and not list(ran.folder.glob("check-*"))
    held(files).unlock()


def test_each_command_says_of_its_end_what_is_so(
    world: TuneWorld,
    tuning_files: AgentFiles,
    marker_key: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=a person is told what is so of a paid run: status 1 is of
    a run that stopped and of a close that was not written whole, and
    each command's last word says which, so that a run that put a
    candidate forward is never told that it put nothing forward (T2-15);
    fails_when=a run that ended `full_score`, wrote its candidate and its
    closing line, and could not write the page says "the run stopped, and
    put nothing forward", or does not say that its close was not written
    whole, or exits 0; a check after its `checked` line the like; a run
    or a check that stopped is not told so, or is told that its close was
    not written whole; or a check does not take the run whose page could
    not be written;
    no_claim=the page's writing is made to raise at each close for the
    first half of this test; a scripted transport stands in for the
    provider.
    """
    files = tuning_files
    assert files.tuning_runs_record is not None
    arguments = ("--dir", str(world.folder), "--fixture", "--max-usd")
    written: list[int] = []
    failing = {2, 4}
    real = record.write_document

    def at_each_close(*handed: Any) -> None:
        written.append(1)
        if len(written) in failing:
            raise OSError(MARKED)
        real(*handed)

    monkeypatch.setattr(record, "write_document", at_each_close)
    model_module.testing_transport = Scripted(
        world, photographs=lawn_only_with(world), proposals=[CANDIDATE]
    )
    a_run = manage(
        "tune_inspection_agent", *arguments, "12", "--from", "v1", "--budget", "400"
    )
    said = a_run.output.split("\n")
    assert a_run.exit_code == 1
    assert "ended: full_score" in said
    assert [line for line in said if line.startswith("candidate: ")]
    assert "the close of the run was not written whole: OSError" in said
    assert said[-1] == "the close of the run was not written whole"
    assert "stopped" not in a_run.output
    opened, closed = jsonl(files.tuning_runs_record)
    assert closed["ended"] == "full_score" and closed["candidate_fixed_text_sha256"]

    # A check takes that run; and its own page cannot be written either.
    model_module.testing_transport = Scripted(world, photographs=lawn_only_with(world))
    a_check = manage(
        "tune_check_inspection_agent", *arguments, "3", "--run", opened["run"]
    )
    said = a_check.output.split("\n")
    assert a_check.exit_code == 1
    assert [line for line in said if line.startswith("the candidate: right 60, ")]
    assert "the close of the check was not written whole: OSError" in said
    assert said[-1] == "the close of the check was not written whole"
    assert "stopped" not in a_check.output
    kinds = [line["kind"] for line in jsonl(files.tuning_runs_record)]
    assert kinds == ["opened", "closed", "check_opened", "checked"]

    # A run and a check that stopped are told that, and that alone.
    failing.clear()
    refused = api_error(401, "authentication_error")
    model_module.testing_transport = Scripted(
        world, photographs=lambda case, text: refused
    )
    stopped = manage(
        "tune_inspection_agent", *arguments, "12", "--from", "v1", "--budget", "66"
    )
    assert stopped.exit_code == 1
    assert stopped.output.split("\n")[-1] == "the run stopped, and put nothing forward"
    assert "not written whole" not in stopped.output
    a_stopped_check = manage(
        "tune_check_inspection_agent", *arguments, "3", "--run", opened["run"]
    )
    assert a_stopped_check.exit_code == 1
    assert a_stopped_check.output.split("\n")[-1] == "the check stopped"
    assert "not written whole" not in a_stopped_check.output


# --- T2-15: the two commands ------------------------------------------------------------

HOSTED = "tune: a hosted copy tunes nothing"
NO_DSPY = "tune: DSPy is not installed here; the harness runs in the `tools` service"


def nothing_marked(files: AgentFiles) -> bool:
    """Whether no lock was taken, no ledger made, no line of the tracked
    record written and no folder of a run made."""
    assert files.tuning_runs_record is not None and files.tuning_runs is not None
    return not (
        files.spend_lock.exists()
        or files.spend_ledger.exists()
        or files.tuning_runs_record.exists()
        or files.tuning_runs.exists()
    )


@pytest.mark.parametrize(
    ("command", "arguments"),
    [
        ("tune_inspection_agent", ()),
        # Arguments that would be refused: none is looked at.
        (
            "tune_inspection_agent",
            ("--from", "v9", "--budget", "many", "--max-usd", "0", "--dir", "/none"),
        ),
        ("tune_check_inspection_agent", ()),
        ("tune_check_inspection_agent", ("--run", "none", "--max-usd", "0")),
    ],
)
def test_a_hosted_copy_tunes_nothing(
    tuning_files: AgentFiles,
    monkeypatch: pytest.MonkeyPatch,
    command: str,
    arguments: tuple[str, ...],
) -> None:
    """protects=a hosted copy, which holds no key and no DSPy, starts no
    run and no check, and is told so in one line before anything of the
    harness is loaded (T2-15);
    fails_when=with `SESSION_COOKIE_SECURE` set, which is how a hosted
    copy is told, either command goes on, looks at an argument first and
    refuses that one, imports `tuning.gepa_run` or `tuning.run` before it
    refuses, takes the lock, or writes a line or a folder;
    no_claim=the setting is set by the test; the two modules are made
    impossible to import for its length, so that an import before the
    refusal would raise.
    """
    files = tuning_files
    monkeypatch.setattr(settings, "SESSION_COOKIE_SECURE", True)
    monkeypatch.setitem(sys.modules, "tuning.gepa_run", None)
    monkeypatch.setitem(sys.modules, "tuning.run", None)
    ran = manage(command, *arguments)
    assert (ran.exit_code, ran.output) == (1, HOSTED)
    assert nothing_marked(files)


def without_dspy(patch: pytest.MonkeyPatch) -> None:
    """Make the import of DSPy and of GEPA fail, and have the harness's
    one module that imports them be imported anew."""
    patch.setitem(sys.modules, "dspy", None)
    patch.setitem(sys.modules, "gepa", None)
    patch.delitem(sys.modules, "tuning.gepa_run", raising=False)


def test_where_dspy_is_not_installed_a_run_is_refused_and_a_check_runs(
    world: TuneWorld,
    tuning_files: AgentFiles,
    marker_key: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=in an image without DSPy a run is refused in one line
    that names the service to use, before the lock, the ledger and any
    line of the record; and a check, which needs no DSPy, runs there as
    it does anywhere (T2-15);
    fails_when=where the import of `dspy` fails `tune_inspection_agent`
    exits otherwise than 1 with that line, takes the lock, makes a
    ledger, writes a line or a folder, or sends a request; the same
    command, where the import works, does not run; or
    `tune_check_inspection_agent`, where the import fails, does not ask
    both texts and exit 0;
    no_claim=the import is made to fail in this interpreter, for the
    length of each of the two calls.
    """
    files = tuning_files
    arguments = ("--dir", str(world.folder), "--fixture", "--max-usd")
    a_run = (*arguments, "12", "--from", "v1", "--budget", "66")
    transport = Scripted(world)
    model_module.testing_transport = transport
    with monkeypatch.context() as patch:
        without_dspy(patch)
        refused = manage("tune_inspection_agent", *a_run)
    assert (refused.exit_code, refused.output) == (1, NO_DSPY)
    assert nothing_marked(files) and transport.got == []
    # Where the import works, the same command runs.
    ran = manage("tune_inspection_agent", *a_run)
    assert ran.exit_code == 0, ran.output
    assert "ended: nothing_to_tune\n" in ran.output and len(transport.got) == 60

    of_t2_6 = the_run(world, files)
    asked = Scripted(world, photographs=lawn_only_with(world))
    model_module.testing_transport = asked
    with monkeypatch.context() as patch:
        without_dspy(patch)
        checked = manage(
            "tune_check_inspection_agent", *arguments, "3", "--run", of_t2_6.run_id
        )
    assert checked.exit_code == 0, checked.output
    assert f"{SENTENCE}\n" in checked.output and len(asked.photographed) == 120


def test_the_commands_hand_their_options_on_and_exit_as_the_run_ended(
    world: TuneWorld, tuning_files: AgentFiles, marker_key: str
) -> None:
    """protects=a run that stopped, a check that stopped and a run that
    was refused each end with status 1 and say why in the project's own
    words, and each option reaches the run as it was typed (T2-15);
    fails_when=`tune_inspection_agent` exits 0 for a run that stopped,
    does not print the reason of a refusal, does not hand `--from`,
    `--budget`, `--max-usd`, `--model` or `--reflection-model` on, or
    takes the stand-in for one model alone; or
    `tune_check_inspection_agent` does not print the reason of a
    refusal;
    no_claim=a scripted transport stands in for the provider.
    """
    files = tuning_files
    arguments = ("--dir", str(world.folder), "--fixture")
    a_run = (*arguments, "--from", "v1", "--budget", "66", "--max-usd", "12")
    model_module.testing_transport = Scripted(
        world, photographs=lambda case, text: api_error(401, "authentication_error")
    )
    stopped = manage("tune_inspection_agent", *a_run)
    assert stopped.exit_code == 1
    assert "ended: stopped (the API answered 401 (authentication_error))\n" in (
        stopped.output
    )
    assert stopped.output.endswith("\nthe run stopped, and put nothing forward")
    assert files.tuning_runs_record is not None
    assert [line["kind"] for line in jsonl(files.tuning_runs_record)] == [
        "opened",
        "closed",
    ]

    def refused(command: str, *more: str) -> str:
        ran = manage(command, *arguments, *more)
        assert ran.exit_code == 1, ran.output
        return ran.output

    tune = "tune_inspection_agent"
    assert refused(tune, "--from", "v9", "--budget", "66", "--max-usd", "12") == (
        "--from: 'v9' is no version of the fixed text; the versions are v1, v2, v3"
    )
    assert refused(tune, "--from", "v1", "--max-usd", "12") == (
        "--budget: None is not a whole number from 66 to 2,000"
    )
    assert refused(tune, "--from", "v1", "--budget", "66") == (
        "--max-usd is needed: every run has a limit of its own"
    )
    assert refused(tune, "--from", "v1", "--budget", "66", "--max-usd", "0.00") == (
        "--max-usd: the limit of a run is an amount above zero"
    )
    for models in (
        ("--reflection-model", "stand-in"),
        ("--model", "stand-in", "--reflection-model", MODEL),
    ):
        assert "the stand-in is taken for both models or for neither" in refused(
            tune, "--from", "v1", "--budget", "66", "--max-usd", "12", *models
        )
    assert refused(
        tune, "--from", "v1", "--budget", "66", "--max-usd", "12", "--model", "none"
    ) == ("none cannot be called: the price table has no row for this model")
    # With the stand-in for the model, it is the model that proposes too.
    stand_in = manage(tune, *a_run, "--model", "stand-in")
    assert stand_in.exit_code == 0, stand_in.output
    assert "model stand-in, proposing model stand-in, budget 66 rollouts, " in (
        stand_in.output
    )

    check = "tune_check_inspection_agent"
    assert "--run is needed" in refused(check, "--max-usd", "3")
    assert refused(check, "--run", "20260101T000000000000Z", "--max-usd", "3") == (
        "the record of the tuning runs holds no run 20260101T000000000000Z"
    )
    assert len(jsonl(files.tuning_runs_record)) == 2
