"""The check of a run's candidate (criterion T2-14 of
docs/specs/t2-a-tuning-harness.md): the starting text and the candidate
of one run, each asked once for every case of the set that is held back,
under the run's own model and under an id of the check's own.

Every request goes to a scripted transport in the provider's place:
nothing is sent, and no model is called. No test of this file asks for a
database.
"""

import dataclasses
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from django.conf import settings

from agents.evalrun import EvalError, spent_by
from agents.files import AgentFiles
from agents.inspection_grading import CLASSES, grade_case
from agents.inspection_model import (
    INSPECTION_PROMPTS,
    INSTRUCTIONS_V1,
    fixed_text_sha256,
)
from agents.spend import SpendLocked, read_ledger
from agents.tests.inspection_eval_support import CALL_MICRO, MODEL, USAGE
from agents.tests.support import held, message
from agents.tests.tune_support import (
    Checked,
    Ran,
    Scripted,
    TuneWorld,
    lawn_only_with,
    mended,
    run_check,
    run_tune,
    with_tuning_files,
    write_tune_world,
)
from tuning import inspection as tuned
from tuning import record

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
    sentence to a terminal or to the record, keeps the lock, or a second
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
    lines = checked.lines
    assert [line["class"] for line in lines] == [lines[0]["class"], "right", None]
    a_second_check_runs(world, files, ran)
