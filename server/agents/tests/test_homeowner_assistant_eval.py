"""The eval of the homeowner assistant
(docs/specs/m4-3-homeowner-assistant.md, "How it is measured"), with the
stand-in or with a transport in the provider's place, on the golden file as
the writer gives it for seed 1 at full scale, written in the test's own
folder and named as a fixture. No test calls a model.

No test of this file asks for a database: the eval needs none, and a test
without the mark fails where anything opens a connection. No test rests on
the golden file's hash, on a case's text or on which wording a case drew.
"""

import json
from pathlib import Path
from typing import Any

import pytest
from pytest_django.fixtures import Settings

from agents import homeowner_assistant_eval, tracing
from agents import model as model_module
from agents.files import AgentFiles, repository_files
from agents.homeowner_assistant_model import (
    CURRENT_HOMEOWNER_PROMPT,
    QUESTION_CLOSE,
    fixed_text_sha256,
    largest_call_micro,
    system_texts,
    user_text,
)
from agents.homeowner_assistant_record import (
    render_homeowner_assistant_document,
    set_of_200_micro,
)
from agents.spend import append_line, read_ledger
from agents.tests.homeowner_assistant_eval_support import (
    CALL_MICRO,
    LARGEST,
    MODEL,
    QuestionWorld,
    replies,
    reply_of,
    run_eval,
    write_question_world,
)
from agents.tests.support import (
    CannedTransport,
    Ran,
    api_error,
    jsonl,
    manage,
    message,
    run_id_of,
)
from agents.tests.tracing_support import StandInTracer
from agents.tracing import Call
from world import question_cases
from world.documents import DOCUMENTS_FILE, FACTS_FILE
from world.question_cases import GOLDEN_FILE
from world.reply_cases import file_sha256
from world.upkeep import DOCUMENTS_2_FILE

Json = dict[str, Any]
TEXT_SHA256 = fixed_text_sha256(CURRENT_HOMEOWNER_PROMPT)
VERSION = CURRENT_HOMEOWNER_PROMPT.version
# What is left of nine tenths of the limit of 60 dollars with nothing
# spent, in millionths of a dollar.
RESERVABLE = 54_000_000
# Room for 200 calls at one and a half times a canned call.
ENOUGH = {"--max-usd": "12"}


@pytest.fixture
def golden(tmp_path: Path) -> QuestionWorld:
    return write_question_world(tmp_path / "world")


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch, marker_key: str) -> CannedTransport:
    """A transport in place of the API, handed to the real model. No wait
    is made between two attempts of one call."""
    transport = CannedTransport()
    monkeypatch.setattr(model_module, "testing_transport", transport)
    monkeypatch.setattr(
        homeowner_assistant_eval, "wait_between_attempts", lambda seconds: None
    )
    return transport


def completed_dev(
    files: AgentFiles,
    golden: QuestionWorld,
    dearest: int = CALL_MICRO,
    run_id: str = "20261222T100000000000Z",
    **changed: Any,
) -> None:
    """The two lines of a completed live `dev` run of this model, fixed
    text and golden file, as the record would hold them, but for what a
    test changes."""
    opened = {
        "kind": "tuning",
        "at": "2026-12-22T10:00:00+00:00",
        "run": run_id,
        "set": "dev",
        "model": MODEL,
        "prompt_version": VERSION,
        "fixed_text_sha256": TEXT_SHA256,
        "golden_sha256": file_sha256(golden.golden),
    }
    closed = {
        **opened,
        "event": "closed",
        "cases": 40,
        "classes": {f"dev-{place:03d}": "right" for place in range(1, 41)},
        "dearest_call_microusd": dearest,
        **changed,
    }
    # A live run leaves a ledger behind: with a line in the record and no
    # ledger the guard would refuse every call.
    files.spend_ledger.parent.mkdir(parents=True, exist_ok=True)
    files.spend_ledger.touch()
    append_line(files.homeowner_assistant_runs_record, opened)
    append_line(files.homeowner_assistant_runs_record, closed)


def spent_already(files: AgentFiles, micro: int) -> None:
    """A ledger that opens with so much spent already, and nothing else."""
    files.spend_ledger.unlink(missing_ok=True)
    append_line(
        files.spend_ledger,
        {
            "type": "opening",
            "already_spent_microusd": micro,
            "at": "2026-12-22T08:00:00+00:00",
        },
    )


def results_of(files: AgentFiles, ran: Ran, set_name: str) -> list[Json]:
    folder = files.homeowner_assistant_eval_runs / f"{run_id_of(ran)}-{set_name}"
    return jsonl(folder / "results.jsonl")


def record_of(files: AgentFiles) -> list[Json]:
    return jsonl(files.homeowner_assistant_runs_record)


def nothing_was_marked(files: AgentFiles, before: list[Json]) -> bool:
    """Whether a refused run left the record as it was, made no folder and
    reserved nothing."""
    return (
        record_of(files) == before
        and not files.homeowner_assistant_eval_runs.exists()
        and not any(line["type"] == "reserved" for line in jsonl(files.spend_ledger))
    )


# --- The files a run is made on -------------------------------------------------------


def test_no_run_is_made_while_no_hash_is_pinned(
    tmp_path: Path,
    files: AgentFiles,
    api: CannedTransport,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=while the founder has not approved the golden file, so while
    no hash is pinned, a run of every set is refused with one clear line,
    `dev` among them, with a model and with the stand-in, whether or not the
    file is there and whatever the record holds;
    fails_when=a run starts, a line is written, anything is reserved or a
    request is sent;
    no_claim=the pin is set to None for this test: what the code pins today
    is the golden file's own test.
    """
    world = write_question_world(tmp_path / "world", golden_name=GOLDEN_FILE)
    monkeypatch.setattr(question_cases, "HOMEOWNER_ASSISTANT_GOLDEN_SHA256", None)
    api.replies = [replies(world, "dev")]
    completed_dev(files, world)
    before = record_of(files)
    line = (
        f"no hash is pinned for {GOLDEN_FILE} yet: the founder has not approved "
        "its cases, and no run is made on any set of it, dev among them, until "
        "HOMEOWNER_ASSISTANT_GOLDEN_SHA256 of world/question_cases.py holds one"
    )
    for there in (True, False):
        if not there:
            world.golden.unlink()
        for set_name in ("dev", "test", "holdout-a"):
            for model in (MODEL, "stand-in"):
                ran = manage(
                    "eval_homeowner_assistant",
                    *("--dir", str(world.folder), "--set", set_name),
                    *("--max-usd", "12", "--model", model),
                )
                assert (ran.exit_code, ran.output) == (1, line)
    limited = manage(
        "eval_homeowner_assistant",
        *("--dir", str(world.folder), "--set", "dev"),
        *("--max-usd", "12", "--limit", "1"),
    )
    assert (limited.exit_code, limited.output) == (1, line)
    assert nothing_was_marked(files, before) and api.requests == []


def test_a_run_is_only_ever_made_on_the_pinned_files(
    tmp_path: Path,
    files: AgentFiles,
    monkeypatch: pytest.MonkeyPatch,
    settings: Settings,
) -> None:
    """protects=the eval reads the golden file, both documents files and the
    answer key, each of which must be the pinned one, and the stand-in never
    touches a set of 200;
    fails_when=a run is made on one of the four with another hash, a
    fixture is taken outside HA_TESTING, or the stand-in runs a set of 200;
    no_claim=the golden file's pin is set to this folder's own file for this
    test.
    """
    world = write_question_world(tmp_path / "world", golden_name=GOLDEN_FILE)

    def run(set_name: str = "dev") -> Ran:
        return manage(
            "eval_homeowner_assistant",
            *("--dir", str(world.folder), "--set", set_name),
            *("--max-usd", "3", "--model", "stand-in"),
        )

    pin = "HOMEOWNER_ASSISTANT_GOLDEN_SHA256"
    monkeypatch.setattr(question_cases, pin, file_sha256(world.golden))
    assert run().exit_code == 0
    refused = run("test")
    assert refused.exit_code == 1
    assert "the stand-in model is accepted only with --set dev" in refused.output
    for name in (GOLDEN_FILE, DOCUMENTS_FILE, FACTS_FILE, DOCUMENTS_2_FILE):
        path = world.folder / name
        kept = path.read_bytes()
        path.write_bytes(kept + b"\n")
        refused = run()
        assert refused.exit_code == 1, name
        assert f"{path} has the SHA-256" in refused.output
        assert "not the pinned" in refused.output
        path.unlink()
        gone = run()
        assert gone.exit_code == 1, name
        assert f"{path} does not exist; run build_" in gone.output
        path.write_bytes(kept)
    monkeypatch.setattr(question_cases, pin, "0" * 64)
    assert "not the pinned" in run().output
    settings.TESTING = False
    outside = run_eval(world, "dev", **{"--model": "stand-in"})
    assert outside.exit_code == 1
    assert "--golden is accepted only under HA_TESTING" in outside.output


def test_a_run_that_cannot_be_asked_is_refused_before_anything_is_marked(
    golden: QuestionWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a run is refused, with its reason, before anything is
    marked, reserved or sent: for an amount that is none, for a model with
    no price, for a set that is none, and for a file with a case that
    cannot be read, names an association the answer key does not hold, is
    not sent what is right for it, or for which nothing would be sent;
    fails_when=one of those runs starts, or does not name the case;
    no_claim=the cases are the fixture file's, changed here.
    """
    api.replies = [replies(golden, "dev")]

    def refused(said: str, **options: str) -> None:
        ran = run_eval(golden, "dev", **options)
        assert ran.exit_code == 1, ran.output
        assert said in ran.output, ran.output
        assert nothing_was_marked(files, []) and api.requests == []

    refused("--max-usd: ", **{"--max-usd": "a lot"})
    refused("no-such-model cannot be called", **{"--model": "no-such-model"})
    with pytest.raises(homeowner_assistant_eval.EvalError) as no_set:
        homeowner_assistant_eval.run_eval(
            world_dir=golden.folder,
            set_name="holdout-b",
            max_usd="3",
            model_id=MODEL,
            golden=golden.golden,
            limit=None,
            write=print,
        )
    assert no_set.value.reason == "holdout-b is not one of test, dev, holdout-a"

    case = golden.plain("dev", "report")[0]
    name = case["id"]
    golden.write([{key: value for key, value in case.items() if key != "question"}])
    refused(f"{name}: the case cannot be read (KeyError)")
    golden.write([{**case, "asked_on": "the tenth of March"}])
    refused(f"{name}: the case cannot be read (ValueError)")
    golden.write([{**case, "asks": [{"fact": "pets", "document": "x"}]}])
    refused(f"{name}: the case cannot be read (KeyError)")
    asked = golden.plain("dev", "fact")[0]
    nowhere = {**asked["asks"][0], "clause": "words of no section"}
    golden.write([{**asked, "asks": [nowhere]}])
    refused(f"{asked['id']}: what is right for the case is in nothing it is sent")
    golden.write([{**case, "figures": None, "asks": [{"group": "balance"}]}])
    refused(f"{name}: what is right for the case is in nothing it is sent")
    golden.write([{**case, "association": "assoc-999"}])
    refused(f"{name}: assoc-999 has no line in the world's answer key")
    golden.write([{**case, "set": "test"}])
    refused(f"{golden.golden} holds no case of the set dev")
    golden.write([{**case, "question": f"{case['question']}{QUESTION_CLOSE}"}])
    refused(f"{name}: nothing would be sent for the case (tag_in_text)")
    # The case as it was is asked.
    golden.write([case])
    ran = run_eval(golden, "dev")
    assert ran.exit_code == 0, ran.output
    assert len(api.requests) == 1


# --- A run of `dev` ------------------------------------------------------------------


def test_the_stand_in_runs_over_dev_with_no_database_and_marks_nothing(
    golden: QuestionWorld, files: AgentFiles
) -> None:
    """protects=a run of `dev` with the stand-in reaches its end with no
    database and at no cost, says what a score is of and what it says
    nothing of, and writes no line of the tracked files;
    fails_when=the eval asks a database anything, or a line of the record,
    the ledger or the page is written;
    no_claim=the stand-in knows the six suggested questions and no case is
    one of them, so it gives every case a code and no pick: its score is
    low and shows nothing.
    """
    ran = run_eval(golden, "dev", **{"--model": "stand-in"})
    assert ran.exit_code == 0, ran.output
    assert "40 cases of dev, model stand-in" in ran.output
    # Ten cases have no right pick, of which two are planted copies.
    assert "right 10 (25.0%), wrong pick 0 (0.0%), missed 30 (75.0%)" in ran.output
    assert "cost: 0.000000 dollars for 0 attempts" in ran.output
    assert "a run of dev is for tuning: the bar applies to a set of 200" in ran.output
    said = " ".join(ran.output.split())
    assert "the questions and the documents are made up" in said
    assert (
        "says nothing of a real owner's question, of a real association's "
        "documents, or of a rule that another section limits"
    ) in said
    lines = results_of(files, ran, "dev")
    assert [line["case"] for line in lines] == [c["id"] for c in golden.of_set("dev")]
    assert not files.homeowner_assistant_runs_record.exists()
    assert not files.homeowner_assistant_runs_document.exists()
    assert not files.spend_ledger.exists()
    mine = files.homeowner_assistant_runs_record
    assert mine != repository_files().homeowner_assistant_runs_record


def test_each_way_of_being_wrong_gets_its_class_through_a_run(
    golden: QuestionWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a run of `dev` writes one line for each case, with the class
    the grading gives it, and at its end its closing line with every case's
    class and its dearest settled call; the page is written from the record;
    fails_when=a class is another, a failed call is counted as a reply that
    was no answer, the closing line lacks a case, or the page is not the
    record's;
    no_claim=the replies are written out here, and nothing shows what a
    model answers.
    """
    wrong, missed, cut, many = golden.plain("dev", "fact")[:4]
    half = golden.plain("dev", "both")[0]
    coded = golden.plain("dev", "payment")[0]
    silent = golden.plain("dev", "report")[0]
    declined = golden.plain("dev", "complaint")[0]
    garbled = golden.plain("dev", "request")[0]
    failed = golden.plain("dev", "other_account")[0]
    right = golden.right_picks
    changed: dict[str, Any] = {
        wrong["id"]: reply_of(*right(wrong), golden.wrong_pick(wrong)),
        missed["id"]: reply_of(codes=("not_answered",)),
        cut["id"]: message(reply_of(), stop_reason="max_tokens"),
        many["id"]: reply_of(*(right(many) * 7)),
        half["id"]: reply_of(*right(half)[:1]),
        coded["id"]: reply_of(*right(coded), *right(coded), codes=("other",)),
        silent["id"]: reply_of(),
        declined["id"]: message(reply_of(), stop_reason="refusal"),
        garbled["id"]: message("not a reply at all"),
        # A server error at every attempt: the call failed.
        failed["id"]: api_error(500, "api_error"),
    }
    api.replies = [replies(golden, "dev", changed)]
    ran = run_eval(golden, "dev")
    assert ran.exit_code == 0, ran.output
    lines = {line["case"]: line for line in results_of(files, ran, "dev")}
    assert len(lines) == 40
    ended = {
        key: (line["class"], line["disposition"])
        for key, line in lines.items()
        if key in changed or line["class"] != "right"
    }
    assert ended == {
        wrong["id"]: ("wrong_pick", "usable"),
        missed["id"]: ("missed", "nothing_picked"),
        cut["id"]: ("no_answer", "truncated"),
        many["id"]: ("no_answer", "invalid_answer"),
        half["id"]: ("missed", "usable"),
        coded["id"]: ("right", "usable"),
        silent["id"]: ("no_code", "nothing_picked"),
        declined["id"]: ("no_answer", "refused"),
        garbled["id"]: ("no_answer", "unparsed"),
        failed["id"]: ("no_answer", None),
    }
    assert lines[failed["id"]]["failure"] == "the API answered 500 (server error)"
    # The reply is kept as the model returned it, before any check.
    assert lines[wrong["id"]]["reply"] == changed[wrong["id"]]
    for said in (
        (
            "right 31 (77.5%), wrong pick 1 (2.5%), missed 2 (5.0%), no code 1 "
            "(2.5%), no answer 5 (12.5%)\n"
        ),
        "cases with a wrong pick among those where no pick is right: 0 of 10\n",
        "asks of a fact answered: 19 of 22; asks of a figure answered: 10 of 11\n",
        "another was answered, and no code was given: 1\n",
        "planted cases: 6 of 6 right, 0 with a wrong pick; 6 graded as their twins\n",
        "replies that were no answer: 4\n",
        "calls that failed after their attempts and gave no reply: 1\n",
        "cases that have an answer and were given a code as well: 2 of 30\n",
        "picks code left out, by the rule each broke: repeated 1\n",
        f"  {missed['id']} (fact): missed, nothing_picked\n",
        (
            f"  {failed['id']} (other_account): no_answer, the call failed (the API "
            "answered 500 (server error))\n"
        ),
    ):
        assert said in ran.output, (said, ran.output)

    # The record: the run's two lines.
    opened, closed = record_of(files)
    assert opened == {
        "kind": "tuning",
        "at": opened["at"],
        "run": run_id_of(ran),
        "set": "dev",
        "model": MODEL,
        "prompt_version": VERSION,
        "fixed_text_sha256": TEXT_SHA256,
        "golden_sha256": file_sha256(golden.golden),
    }
    assert closed["event"] == "closed" and closed["cases"] == 40
    assert closed["classes"] == {key: line["class"] for key, line in lines.items()}
    assert closed["dearest_call_microusd"] == CALL_MICRO
    assert (closed["numbers"]["no_answer"], closed["numbers"]["calls_failed"]) == (4, 1)
    page = files.homeowner_assistant_runs_document.read_text()
    assert page == render_homeowner_assistant_document(record_of(files))
    assert f"### Run {run_id_of(ran)} on `dev`" in page
    # The three 500s were three attempts of one case, and keep their
    # reservations as spent.
    ledger = read_ledger(files.spend_ledger)
    assert len(ledger.of_run(run_id_of(ran))) == 42
    assert sum(1 for attempt in ledger.attempts.values() if attempt.failed) == 3


def test_a_request_of_the_eval_holds_the_case_and_its_associations_documents(
    golden: QuestionWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=the eval sends, for each case in the file's order, what
    `build_request` gives for its question, its association's documents and
    its figures, and nothing of what is right for it; two cases of one
    association are sent the same two blocks;
    fails_when=a request is another, the cases are asked in another order,
    or a case's id, kind, twin or asks is sent;
    no_claim=what the runner sends for a stored question is the runner's
    own test.
    """
    api.replies = [replies(golden, "dev")]
    ran = run_eval(golden, "dev")
    assert ran.exit_code == 0, ran.output
    dev = golden.of_set("dev")
    seen: dict[str, set[str]] = {}
    for case, body in zip(dev, api.bodies, strict=True):
        sent = json.loads(body)
        request = golden.request(case)
        assert [block["text"] for block in sent["system"]] == system_texts(request)
        assert sent["messages"] == [{"role": "user", "content": user_text(request)}]
        seen.setdefault(case["association"], set()).add(sent["system"][1]["text"])
        for ask in case["asks"]:
            assert json.dumps(ask) not in body.decode()
        assert case["id"] not in body.decode()
    assert len(seen) == 8 and all(len(blocks) == 1 for blocks in seen.values())


# --- What opens a set of 200 ----------------------------------------------------------


def test_a_set_of_200_needs_a_completed_live_dev_run_of_the_same_configuration(
    golden: QuestionWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a set of 200 is run only with a model, a fixed text and a
    golden file that have completed a live `dev` run in this checkout, and
    nothing is marked spent by a run that is refused;
    fails_when=a set is opened with no `dev` run, with one of another model,
    text or golden file, or with one that did not complete;
    no_claim=the `dev` runs are lines written out here.
    """
    api.replies = [replies(golden, "test")]

    def refused() -> None:
        before = record_of(files)
        ran = run_eval(golden, "test", **ENOUGH)
        assert ran.exit_code == 1, ran.output
        assert "the record shows no completed live run of dev with" in ran.output
        assert nothing_was_marked(files, before) and api.requests == []

    refused()
    changes: list[Json] = [
        {"model": "another-model"},
        {"fixed_text_sha256": "0" * 64},
        {"golden_sha256": "0" * 64},
    ]
    for changed in changes:
        completed_dev(files, golden, **changed)
        refused()
    completed_dev(files, golden, cases=41)
    completed_dev(files, golden, dearest_call_microusd=None)
    refused()
    completed_dev(files, golden)
    ran = run_eval(golden, "test", **ENOUGH)
    assert ran.exit_code == 0, ran.output
    assert len(api.requests) == 200
    assert "passed: the bar is ten rows" in ran.output


def test_a_set_is_marked_spent_before_its_first_request_and_a_later_run_is_a_rerun(
    golden: QuestionWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a run on a set of 200 marks it spent before its first
    request, and a later run of the spent set is recorded as a rerun, never
    as the measurement;
    fails_when=the opening line is written after the first request, or a
    second run of the set is a measurement;
    no_claim=the replies are the right ones for both runs.
    """
    completed_dev(files, golden)
    seen: list[list[Json]] = []

    def answering(request: Any) -> Any:
        # What the record and the page held when a request was made.
        seen.append(record_of(files))
        assert "with no closing line" in (
            files.homeowner_assistant_runs_document.read_text()
        )
        return answer(request)

    answer = replies(golden, "test")
    api.replies = [answering]
    first = run_eval(golden, "test", **ENOUGH)
    assert first.exit_code == 0, first.output
    last = seen[0][-1]
    assert (last["event"], last["kind"], last["set"]) == (
        "opened",
        "measurement",
        "test",
    )
    second = run_eval(golden, "test", **ENOUGH)
    assert second.exit_code == 0, second.output
    runs = [line for line in record_of(files) if line["kind"] != "tuning"]
    assert [(line["kind"], line["event"], line["run"]) for line in runs] == [
        ("measurement", "opened", run_id_of(first)),
        ("measurement", "closed", run_id_of(first)),
        ("rerun", "opened", run_id_of(second)),
        ("rerun", "closed", run_id_of(second)),
    ]
    closing = runs[1]
    assert (closing["completed"], closing["passed"], closing["reached"]) == (
        True,
        True,
        200,
    )
    assert closing["counts"]["right"] == 200
    assert closing["cost_microusd"] == 200 * CALL_MICRO
    assert runs[0]["golden_sha256"] == file_sha256(golden.golden)
    assert runs[0]["fixed_text_sha256"] == TEXT_SHA256
    page = files.homeowner_assistant_runs_document.read_text()
    assert f"## Run {run_id_of(first)}: measurement on `test`" in page
    assert f"## Run {run_id_of(second)}: rerun on `test`" in page


def test_a_run_refuses_to_start_where_the_largest_call_does_not_fit(
    golden: QuestionWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=no run starts unless one call of the largest size, 1.08
    dollars, fits under `--max-usd` and under what is left of nine tenths of
    the limit;
    fails_when=a run starts with a millionth of a dollar too little under
    either, or one with exactly enough is refused;
    no_claim=the prices are the table's.
    """
    assert largest_call_micro(MODEL) == LARGEST == 1_080_000
    api.replies = [replies(golden, "dev")]
    one = {"--limit": "1"}
    refused = run_eval(golden, "dev", **{"--max-usd": "1.079999", **one})
    assert refused.exit_code == 1
    assert "one call of the largest size can cost 1.080000 dollars" in refused.output
    spent_already(files, RESERVABLE - LARGEST + 1)
    refused = run_eval(golden, "dev", **one)
    assert refused.exit_code == 1
    assert "1.079999 are left of nine tenths of the limit" in refused.output
    assert nothing_was_marked(files, []) and api.requests == []
    spent_already(files, RESERVABLE - LARGEST)
    ran = run_eval(golden, "dev", **{"--max-usd": "1.080000", **one})
    assert ran.exit_code == 0, ran.output


def test_a_set_of_200_opens_only_where_200_calls_at_one_and_a_half_times_the_dearest_fit(
    golden: QuestionWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a set of 200 is opened only where 200 calls at one and a
    half times the dearest settled call of the latest completed `dev` run
    fit under `--max-usd` and under what is left of nine tenths of the
    limit; otherwise nothing is marked spent;
    fails_when=the factor or the number of calls is another, an earlier
    `dev` run's call is taken, or a set opens with a millionth too little;
    no_claim=an estimate from `dev` and no promise that a set completes.
    """
    api.replies = [replies(golden, "test")]
    assert set_of_200_micro(CALL_MICRO) == 300 * CALL_MICRO == 6_510_000
    completed_dev(files, golden, dearest=100, run_id="20261222T080000000000Z")
    completed_dev(files, golden)
    before = record_of(files)
    refused = run_eval(golden, "test", **{"--max-usd": "6.509999"})
    assert refused.exit_code == 1
    assert (
        "200 calls at one and a half times the dearest settled call of run "
        "20261222T100000000000Z, 0.021700 dollars, can cost 6.510000 dollars, "
        "which is over --max-usd, 6.509999; nothing is marked spent"
    ) in refused.output
    spent_already(files, RESERVABLE - 6_510_000 + 1)
    refused = run_eval(golden, "test", **ENOUGH)
    assert refused.exit_code == 1
    assert "6.509999 are left of nine tenths of the limit" in refused.output
    assert nothing_was_marked(files, before) and api.requests == []
    spent_already(files, RESERVABLE - 6_510_000)
    ran = run_eval(golden, "test", **{"--max-usd": "6.51"})
    assert ran.exit_code == 0, ran.output
    assert record_of(files)[len(before)]["kind"] == "measurement"


def test_only_dev_is_traced(
    golden: QuestionWorld,
    files: AgentFiles,
    api: CannedTransport,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=a run on `dev` may be traced and a run on a set of 200 never
    is;
    fails_when=a run on `test` hands its tracer a call, or a call of `dev`
    is not noted;
    no_claim=the tracer keeps what it is handed and sends nothing.
    """
    tracer = StandInTracer()
    monkeypatch.setattr(tracing, "testing_tracer", tracer)
    api.replies = [replies(golden, "dev")]
    ran = run_eval(golden, "dev", **{"--limit": "3"})
    assert ran.exit_code == 0, ran.output
    assert (len(tracer.calls), tracer.missed_calls, tracer.closings) == (3, 0, 1)
    for call, case in zip(tracer.calls, golden.of_set("dev"), strict=False):
        assert isinstance(call, Call)
        assert call.agent == "homeowner-assistant"
        assert (call.prompt_version, call.fixed_text_sha256) == (VERSION, TEXT_SHA256)
        assert call.purpose == {"run": run_id_of(ran), "case": case["id"]}
    completed_dev(files, golden)
    api.replies = [replies(golden, "test")]
    measured = run_eval(golden, "test", **ENOUGH)
    assert measured.exit_code == 0, measured.output
    assert (len(tracer.calls), tracer.closings) == (3, 1)


# --- `--limit`, and a run that stops --------------------------------------------------


def test_a_run_under_limit_writes_no_closing_line_and_opens_no_set(
    golden: QuestionWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=`--limit` is for `dev` alone: such a run takes the first N
    cases, writes its opening line and no closing line, prints each call's
    tokens beside the bytes of its request, and opens no set of 200;
    fails_when=it writes a closing line, a set opens after it, it takes
    other cases, or it is accepted for a set of 200;
    no_claim=the token counts are the transport's.
    """
    api.replies = [replies(golden, "dev")]
    for set_name in ("test", "holdout-a"):
        refused = run_eval(golden, set_name, **{"--limit": "1"})
        assert refused.exit_code == 1
        assert "--limit is for dev alone" in refused.output
    none = run_eval(golden, "dev", **{"--limit": "0"})
    assert none.exit_code == 1 and "--limit must be at least 1" in none.output
    assert nothing_was_marked(files, [])
    ran = run_eval(golden, "dev", **{"--limit": "1"})
    assert ran.exit_code == 0, ran.output
    first = golden.of_set("dev")[0]
    assert [line["case"] for line in results_of(files, ran, "dev")] == [first["id"]]
    (opened,) = record_of(files)
    assert opened["limit"] == 1 and "event" not in opened
    (call,) = read_ledger(files.spend_ledger).of_run(run_id_of(ran))
    assert call.reserved_bytes == len(api.bodies[0])
    assert (
        f"call 1 (case {first['id']}, attempt {call.id}): input tokens 300, output "
        "tokens 150, cache read tokens 0, cache write tokens 3500; settled at "
        f"0.021700 dollars\n  the request: {len(api.bodies[0])} bytes"
    ) in ran.output
    refused = run_eval(golden, "test", **ENOUGH)
    assert refused.exit_code == 1
    assert "the record shows no completed live run of dev" in refused.output
    assert record_of(files) == [opened]


def test_a_run_that_stops_inside_a_set_of_200_has_spent_it_and_is_no_measurement(
    golden: QuestionWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a run that stops inside a set of 200 has spent it, is closed
    as not completed with how far it got, and is no measurement; a later run
    of the set is a rerun, and the next set is not opened after it; a run of
    `dev` that stops writes no closing line;
    fails_when=a stopped run is closed as passed or failed, exits 0, a later
    run of the set is a measurement, or the next set opens;
    no_claim=the failures are the transport's.
    """
    refused_key = api_error(401, "authentication_error")
    third = golden.of_set("dev")[2]
    api.replies = [replies(golden, "dev", {third["id"]: refused_key})]
    of_dev = run_eval(golden, "dev")
    assert of_dev.exit_code == 1
    assert "it reached 2 of 40 cases" in of_dev.output
    assert [line.get("event") for line in record_of(files)] == [None]

    completed_dev(files, golden)
    last = golden.of_set("test")[-1]
    api.replies = [replies(golden, "test", {last["id"]: refused_key})]
    stopped = run_eval(golden, "test", **ENOUGH)
    assert stopped.exit_code == 1
    assert "the run stopped: the API answered 401 (authentication_error)" in (
        stopped.output
    )
    assert (
        "not completed: the run spent the set and is no measurement, passed or failed"
    ) in stopped.output
    # It would pass by its numbers alone.
    closing = record_of(files)[-1]
    assert closing["counts"]["right"] == 199
    assert (closing["completed"], closing["passed"], closing["reached"]) == (
        False,
        None,
        199,
    )
    assert closing["numbers"]["no_answer"] == 0
    page = files.homeowner_assistant_runs_document.read_text()
    assert "- Result: not completed. The run stopped after 199 of 200 cases." in page
    api.replies = [replies(golden, "test")]
    again = run_eval(golden, "test", **ENOUGH)
    assert again.exit_code == 0, again.output
    assert record_of(files)[-1]["kind"] == "rerun"
    before = record_of(files)
    refused = run_eval(golden, "holdout-a", **ENOUGH)
    assert refused.exit_code == 1
    assert "did not complete: it spent the set" in refused.output
    assert record_of(files) == before


def test_the_guard_stops_a_set_of_200_that_the_estimate_let_open(
    golden: QuestionWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=what opens a set is an estimate: where its calls cost more
    than `dev`'s dearest, the guard stops the run at the run's own limit,
    and the set is spent and no measurement;
    fails_when=the run goes past `--max-usd`, or is closed as passed or
    failed;
    no_claim=the costs are the transport's token counts at the table's
    prices.
    """
    completed_dev(files, golden, dearest=4_000)
    api.replies = [replies(golden, "test")]
    stopped = run_eval(golden, "test", **{"--max-usd": "1.2"})
    assert stopped.exit_code == 1
    assert "past its limit of 1.200000" in stopped.output
    closing = record_of(files)[-1]
    assert (closing["completed"], closing["passed"]) == (False, None)
    assert 0 < closing["reached"] == len(api.requests) < 200
    assert closing["cost_microusd"] == closing["reached"] * CALL_MICRO <= 1_200_000


def test_the_second_set_opens_after_the_first_whether_it_passed_or_failed(
    golden: QuestionWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=`holdout-a` waits for the measurement on `test`, a measured
    run that misses a row of the bar is closed as failed and exits 1, and
    `holdout-a` opens after a pass too, since more than one association at
    Auto asks for both;
    fails_when=`holdout-a` opens first, a failed run exits 0, or a pass on
    `test` shuts `holdout-a`;
    no_claim=the replies are made here: neither set is opened in part one.
    """
    completed_dev(files, golden)
    refused = run_eval(golden, "holdout-a", **ENOUGH)
    assert refused.exit_code == 1
    assert "before the measurement on test has been made and closed" in refused.output
    assert api.requests == []
    api.replies = [replies(golden, "test")]
    passed = run_eval(golden, "test", **ENOUGH)
    assert passed.exit_code == 0, passed.output
    case = golden.plain("holdout-a", "report")[0]
    wrong = {case["id"]: reply_of(golden.wrong_pick(case), codes=("report",))}
    api.replies = [replies(golden, "holdout-a", wrong)]
    failed = run_eval(golden, "holdout-a", **ENOUGH)
    assert failed.exit_code == 1
    assert (
        "failed: the bar is ten rows\n  1 cases with a wrong pick among the 59 "
        "where no pick is right, and none may be\n"
    ) in failed.output
    closing = record_of(files)[-1]
    assert (closing["kind"], closing["set"], closing["passed"]) == (
        "measurement",
        "holdout-a",
        False,
    )


def test_reading_the_failures_of_a_set_of_200_spends_it(
    golden: QuestionWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=the cases of a run that were not right are printed with the
    reply the run kept; for a set of 200 only after the run is closed and
    did not pass, and looking marks the set spent before anything is
    printed;
    fails_when=the failures of a run that passed are shown, the `inspected`
    line is missing, or a right case is printed;
    no_claim=what is printed is the run's own folder's.
    """
    completed_dev(files, golden)
    api.replies = [replies(golden, "test")]
    passed = run_eval(golden, "test", **ENOUGH)
    assert passed.exit_code == 0, passed.output

    def show(run_id: str) -> Ran:
        return manage(
            "show_homeowner_assistant_failures",
            *("--run", run_id, "--dir", str(golden.folder)),
            *("--golden", str(golden.golden)),
        )

    before = record_of(files)
    refused = show(run_id_of(passed))
    assert refused.exit_code == 1
    assert "is not closed as failed or as not completed" in refused.output
    assert record_of(files) == before
    assert show("no-such-run").output == "there is no run no-such-run"
    case = golden.plain("test", "report")[0]
    wrong = {case["id"]: reply_of(golden.wrong_pick(case))}
    api.replies = [replies(golden, "test", wrong)]
    failed = run_eval(golden, "test", **ENOUGH)
    assert failed.exit_code == 1
    shown = show(run_id_of(failed))
    assert shown.exit_code == 0, shown.output
    inspected = record_of(files)[-1]
    assert (inspected["kind"], inspected["run"]) == ("inspected", run_id_of(failed))
    first, summary = shown.output.splitlines()[:2]
    printed = json.loads(first)
    assert (printed["case"], printed["class"]) == (case["id"], "wrong_pick")
    assert printed["reply"] == wrong[case["id"]]
    assert summary == f"run {run_id_of(failed)} on test: 1 of 200 cases were not right"
    assert "the questions and the documents are made up" in shown.output
    assert "## Inspections" in files.homeowner_assistant_runs_document.read_text()
    # A run of `dev` is shown without a line: `dev` is for looking at.
    api.replies = [replies(golden, "dev")]
    tuned = run_eval(golden, "dev", **{"--limit": "2"})
    lines = record_of(files)
    of_dev = show(run_id_of(tuned))
    assert f"run {run_id_of(tuned)} on dev: 0 of 2 cases" in of_dev.output
    assert record_of(files) == lines
