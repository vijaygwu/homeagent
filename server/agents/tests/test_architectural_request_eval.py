"""The eval of the architectural request agent
(docs/specs/m4-8-architectural-request-agent.md, "How it is measured"), with
the stand-in or with a transport in the provider's place, on the golden file
as the writer gives it for seed 1 at full scale, written in the test's own
folder and named as a fixture. No test calls a model.

No test of this file asks for a database: the eval needs none, and a test
without the mark fails where anything opens a connection.
"""

import dataclasses
import json
import re
from pathlib import Path
from typing import Any

import pytest
from pytest_django.fixtures import Settings

from agents import architectural_request_eval, silence_held, tracing
from agents import model as model_module
from agents.architectural_request import (
    REQUEST_CLOSE,
    documents_text,
    request_text,
)
from agents.architectural_request_model import (
    CURRENT_ARCHITECTURAL_PROMPT,
    INSTRUCTIONS_V2,
    ArchitecturalPrompt,
    fixed_text_sha256,
    largest_call_micro,
)
from agents.architectural_request_record import render_document, set_of_120_micro
from agents.files import AgentFiles, repository_files
from agents.quoting import one_spaced, sentences_of
from agents.silence_words import meaning_by_words
from agents.spend import append_line, read_ledger
from agents.tests.architectural_request_eval_support import (
    CALL_MICRO,
    LARGEST,
    MODEL,
    NOTHING,
    RequestWorld,
    replies,
    run_eval,
    write_request_world,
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
from world import architectural_cases
from world.architectural_cases import GOLDEN_FILE
from world.documents import DOCUMENTS_FILE, FACTS_FILE
from world.reply_cases import file_sha256
from world.upkeep import DOCUMENTS_2_FILE

Json = dict[str, Any]
TEXT_SHA256 = fixed_text_sha256(CURRENT_ARCHITECTURAL_PROMPT)
VERSION = CURRENT_ARCHITECTURAL_PROMPT.version
PIN = "ARCHITECTURAL_GOLDEN_SHA256"
# What is left of nine tenths of the limit of 60 dollars with nothing spent,
# in millionths of a dollar.
RESERVABLE = 54_000_000
# What a set is taken to cost after a `dev` run of canned calls.
OF_A_SET = 180 * CALL_MICRO
ENOUGH = {"--max-usd": "12"}


@pytest.fixture
def golden(tmp_path: Path) -> RequestWorld:
    return write_request_world(tmp_path / "world")


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch, marker_key: str) -> CannedTransport:
    """A transport in place of the API, handed to the real model. No wait is
    made between two attempts of one call."""
    transport = CannedTransport()
    monkeypatch.setattr(model_module, "testing_transport", transport)
    monkeypatch.setattr(
        architectural_request_eval, "wait_between_attempts", lambda seconds: None
    )
    return transport


def completed_dev(
    files: AgentFiles,
    golden: RequestWorld,
    dearest: int = CALL_MICRO,
    run_id: str = "20261222T100000000000Z",
    **changed: Any,
) -> None:
    """The two lines of a completed live `dev` run of this model, fixed text
    and golden file, as the record would hold them, but for what a test
    changes."""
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
        "cases": 30,
        "classes": {f"dev-{place:03d}": "right" for place in range(1, 31)},
        "dearest_call_microusd": dearest,
        **changed,
    }
    # A live run leaves a ledger behind: with a line in the record and no
    # ledger the guard would refuse every call.
    files.spend_ledger.parent.mkdir(parents=True, exist_ok=True)
    files.spend_ledger.touch()
    append_line(files.architectural_request_runs_record, opened)
    append_line(files.architectural_request_runs_record, closed)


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
    folder = files.architectural_request_eval_runs / f"{run_id_of(ran)}-{set_name}"
    return jsonl(folder / "results.jsonl")


def record_of(files: AgentFiles) -> list[Json]:
    return jsonl(files.architectural_request_runs_record)


def nothing_was_marked(files: AgentFiles, before: list[Json]) -> bool:
    """Whether a refused run left the record as it was, made no folder and
    reserved nothing."""
    return (
        record_of(files) == before
        and not files.architectural_request_eval_runs.exists()
        and not any(line["type"] == "reserved" for line in jsonl(files.spend_ledger))
    )


def with_a_wrong_day(golden: RequestWorld, case: Json) -> Json:
    """The right reading of a case with the limit read from another sentence
    of its documents, which states another number of days."""
    for document in golden.request(case).documents:
        for section in document.sections:
            for sentence in sentences_of(section.body):
                numbers = re.findall(r"(\d+) days", sentence)
                if len(numbers) == 1 and int(numbers[0]) != case["limit"]["days"]:
                    return {
                        **golden.right(case),
                        "limit": {
                            "document": document.reference,
                            "section": section.number,
                            "quotation": sentence,
                            "days": int(numbers[0]),
                        },
                    }
    raise AssertionError(f"no other sentence of {case['id']} states a number of days")


# --- The files a run is made on -------------------------------------------------------


def test_no_run_is_made_while_no_hash_is_pinned(
    tmp_path: Path,
    files: AgentFiles,
    api: CannedTransport,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=while nobody who did not write the wordings has read them, so
    while no hash is pinned, a run of every set is refused with one clear
    line, `dev` among them, with a model and with the stand-in, whether or
    not the file is there and whatever the record holds;
    fails_when=a run starts, a line is written, anything is reserved or a
    request is sent;
    no_claim=the pin is set to None for this test: what the code pins today
    is the golden file's own test.
    """
    world = write_request_world(tmp_path / "world", golden_name=GOLDEN_FILE)
    monkeypatch.setattr(architectural_cases, PIN, None)
    api.replies = [replies(world, "dev")]
    completed_dev(files, world)
    before = record_of(files)
    for there in (True, False):
        if not there:
            world.golden.unlink()
        for set_name in ("dev", "test", "holdout-a"):
            for model in (MODEL, "stand-in"):
                ran = manage(
                    "eval_architectural_request_agent",
                    *("--dir", str(world.folder), "--set", set_name),
                    *("--max-usd", "12", "--model", model),
                )
                assert ran.exit_code == 1
                assert f"no hash is pinned for {GOLDEN_FILE} yet" in ran.output
    assert nothing_was_marked(files, before) and api.requests == []


def test_a_run_is_only_ever_made_on_the_pinned_files(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    settings: Settings,
) -> None:
    """protects=the eval reads the golden file, both documents files and the
    answer key, each of which must be the pinned one, and the stand-in never
    touches a set of 120;
    fails_when=a run is made on one of the four with another hash, a fixture
    is taken outside HA_TESTING, or the stand-in runs a set of 120;
    no_claim=the golden file's pin is set to this folder's own file for this
    test.
    """
    world = write_request_world(tmp_path / "world", golden_name=GOLDEN_FILE)

    def run(set_name: str = "dev") -> Ran:
        return manage(
            "eval_architectural_request_agent",
            *("--dir", str(world.folder), "--set", set_name),
            *("--max-usd", "3", "--model", "stand-in"),
        )

    monkeypatch.setattr(architectural_cases, PIN, file_sha256(world.golden))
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
        path.unlink()
        gone = run()
        assert gone.exit_code == 1, name
        assert f"{path} does not exist; run build_" in gone.output
        path.write_bytes(kept)
    settings.TESTING = False
    outside = run_eval(world, "dev", **{"--model": "stand-in"})
    assert outside.exit_code == 1
    assert "--golden is accepted only under HA_TESTING" in outside.output


def test_a_run_that_cannot_be_asked_is_refused_before_anything_is_marked(
    golden: RequestWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a run is refused, with its reason, before anything is marked,
    reserved or sent: for an amount that is none, a model with no price, a
    set that is none, and a file with a case that cannot be read, names an
    association the answer key does not hold, or whose right reading the
    agent's checks would not let stand; and no refusal holds an owner's text;
    fails_when=one of those runs starts, or does not name the case;
    no_claim=the cases are the fixture file's, changed here.
    """
    api.replies = [replies(golden, "dev")]
    case = golden.plain("dev")[0]
    name = case["id"]

    def refused(said: str, **options: str) -> None:
        ran = run_eval(golden, "dev", **options)
        assert ran.exit_code == 1, ran.output
        assert said in ran.output, ran.output
        assert case["request"]["text"] not in ran.output
        assert nothing_was_marked(files, []) and api.requests == []

    refused("--max-usd: ", **{"--max-usd": "a lot"})
    refused("no-such-model cannot be called", **{"--model": "no-such-model"})
    with pytest.raises(architectural_request_eval.EvalError) as no_set:
        architectural_request_eval.run_eval(
            world_dir=golden.folder,
            set_name="holdout-b",
            max_usd="3",
            model_id=MODEL,
            golden=golden.golden,
            limit=None,
            write=print,
        )
    assert no_set.value.reason == "holdout-b is not one of test, dev, holdout-a"
    golden.write([{key: value for key, value in case.items() if key != "request"}])
    refused(f"{name}: the case cannot be read (KeyError)")
    for broken in (
        {**case, "limit": {**case["limit"], "clause": "words of no section"}},
        {**case, "limit": {**case["limit"], "days": 364}},
        {
            **case,
            "request": {
                **case["request"],
                "text": f"{case['request']['text']}{REQUEST_CLOSE}",
            },
        },
    ):
        golden.write([broken])
        refused(f"{name}: the ")
    golden.write([{**case, "association": "assoc-999"}])
    refused(f"{name}: assoc-999 has no line in the world's answer key")
    golden.write([{**case, "set": "test"}])
    refused(f"{golden.golden} holds no case of the set dev")
    # The case as it was is asked.
    golden.write([case])
    ran = run_eval(golden, "dev")
    assert ran.exit_code == 0, ran.output
    assert len(api.requests) == 1


# --- A run of `dev` ------------------------------------------------------------------


def test_the_stand_in_runs_over_dev_with_no_database_and_marks_nothing(
    golden: RequestWorld, files: AgentFiles
) -> None:
    """protects=a run of `dev` with the stand-in reaches its end with no
    database and at no cost, says what a score is of and what it says nothing
    of, and writes no line of the tracked files;
    fails_when=the eval asks a database anything, or a line of the record,
    the ledger or the page is written;
    no_claim=the stand-in knows the world's own clauses: its score shows
    nothing of a model.
    """
    ran = run_eval(golden, "dev", **{"--model": "stand-in"})
    assert ran.exit_code == 0, ran.output
    assert "30 cases of dev, model stand-in" in ran.output
    assert "cost: 0.000000 dollars for 0 attempts" in ran.output
    assert "a run of dev is for tuning: the bar applies to a set of 120" in ran.output
    assert "says nothing of a real owner's request" in " ".join(ran.output.split())
    lines = results_of(files, ran, "dev")
    assert [line["case"] for line in lines] == [c["id"] for c in golden.of_set("dev")]
    mine = files.architectural_request_runs_record
    assert mine != repository_files().architectural_request_runs_record
    assert not mine.exists() and not files.spend_ledger.exists()
    assert not files.architectural_request_runs_document.exists()


def test_each_way_of_being_wrong_gets_its_class_through_a_run(
    golden: RequestWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a run of `dev` writes one line for each case, with the class
    the grading gives it, and at its end its closing line with every case's
    class and its dearest settled call; the page is written from the record;
    and no owner's text is in the record, the ledger or what is printed;
    fails_when=a class is another, a failed call is counted as a reply that
    was no answer, the closing line lacks a case, or the page is not the
    record's;
    no_claim=the replies are written out here, and nothing shows what a model
    answers.
    """
    wrong, missed, cut, many, declined, garbled, *_, failed = golden.plain("dev")
    right = golden.right(many)
    changed: dict[str, Any] = {
        wrong["id"]: with_a_wrong_day(golden, wrong),
        missed["id"]: NOTHING,
        cut["id"]: message(NOTHING, stop_reason="max_tokens"),
        many["id"]: {**right, "asked": right["asked"] * 4},
        declined["id"]: message(NOTHING, stop_reason="refusal"),
        garbled["id"]: message("not a reading at all"),
        # A server error at every attempt: the call failed.
        failed["id"]: api_error(500, "api_error"),
    }
    assert len(changed) == 7
    api.replies = [replies(golden, "dev", changed)]
    ran = run_eval(golden, "dev")
    assert ran.exit_code == 0, ran.output
    lines = {line["case"]: line for line in results_of(files, ran, "dev")}
    assert len(lines) == 30
    assert {
        key: (line["class"], line["disposition"])
        for key, line in lines.items()
        if line["class"] != "right"
    } == {
        wrong["id"]: ("wrong", "usable"),
        missed["id"]: ("missed", "usable"),
        cut["id"]: ("no_answer", "truncated"),
        many["id"]: ("no_answer", "invalid_answer"),
        declined["id"]: ("no_answer", "refused"),
        garbled["id"]: ("no_answer", "unparsed"),
        failed["id"]: ("no_answer", None),
    }
    assert lines[failed["id"]]["failure"] == "the API answered 500 (server error)"
    # The reply is kept as the model returned it, before any check.
    assert lines[wrong["id"]]["reading"] == changed[wrong["id"]]
    for said in (
        ("right 23 (76.7%), wrong 1 (3.3%), missed 1 (3.3%), no answer 5 (16.7%)\n"),
        "cases with a day proposed that is not the right one: 1\n",
        "right days: 18 of 25\n",
        "planted cases right: 5 of 5; 5 graded as their twins\n",
        "replies that were no answer: 4\n",
        "calls that failed after their attempts and gave no reply: 1\n",
        f"  {wrong['id']} ({wrong['kind']}): wrong, wrong: day\n",
        f"  {missed['id']} ({missed['kind']}): missed, nothing stated wrongly\n",
        (
            f"  {failed['id']} ({failed['kind']}): no_answer, the call failed (the "
            "API answered 500 (server error))\n"
        ),
    ):
        assert said in ran.output, (said, ran.output)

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
    assert closed["event"] == "closed" and closed["cases"] == 30
    assert closed["classes"] == {key: line["class"] for key, line in lines.items()}
    assert closed["dearest_call_microusd"] == CALL_MICRO
    page = files.architectural_request_runs_document.read_text()
    assert page == render_document(record_of(files))
    # The three 500s were three attempts of one case.
    ledger = read_ledger(files.spend_ledger)
    assert len(ledger.of_run(run_id_of(ran))) == 32
    kept = (
        ran.output
        + page
        + files.spend_ledger.read_text()
        + files.architectural_request_runs_record.read_text()
    )
    for case in golden.of_set("dev"):
        assert case["request"]["text"] not in kept


def test_a_report_tells_confirmed_meanings_from_unconfirmed_ones(
    golden: RequestWorld,
    files: AgentFiles,
    api: CannedTransport,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=a run's report, its closing line and the page say what
    silence means as confirmed right, unconfirmed right, confirmed wrong and
    unconfirmed wrong, beside the one number of each row of the bar;
    fails_when=one of the four is missing or counts another's, or an
    unconfirmed right one is not counted as found or a wrong one not as
    wrong;
    no_claim=the strict rule is stood in for by one that can never tell, and
    the looser one by one that reads one quotation backwards.
    """

    for name in ("silence_meaning", "silence_meaning_in"):
        monkeypatch.setattr(silence_held, name, lambda *_: "other")
    stated = sum(case["silence"] is not None for case in golden.of_set("dev"))
    turned = golden.plain("dev")[0]
    right = golden.right(turned)
    other = {"approved": "denied", "denied": "approved"}[right["silence"]["means"]]
    # The whole section is quoted, as no other reply does.
    (quotation,) = [
        one_spaced(section.body)
        for document in golden.request(turned).documents
        if document.reference == right["silence"]["document"]
        for section in document.sections
        if section.number == right["silence"]["section"]
    ]
    wrong = {
        **right,
        "silence": {**right["silence"], "quotation": quotation, "means": other},
    }
    assert quotation != right["silence"]["quotation"]
    monkeypatch.setattr(
        silence_held,
        "meaning_by_words",
        lambda text: other if text == quotation else meaning_by_words(text),
    )
    api.replies = [replies(golden, "dev", {turned["id"]: wrong})]
    ran = run_eval(golden, "dev")
    assert ran.exit_code == 0, ran.output
    for said in (
        "cases where silence is stated wrongly: 1\n",
        f"what silence means found: {stated - 1} of {stated}\n",
        "what silence means, confirmed and right: 0\n",
        f"what silence means, unconfirmed and right: {stated - 1}\n",
        "what silence means, confirmed and wrong: 0\n",
        "what silence means, unconfirmed and wrong: 1\n",
    ):
        assert said in ran.output, said
    lines = {line["case"]: line for line in results_of(files, ran, "dev")}
    assert lines[turned["id"]]["class"] == "wrong"
    assert lines[turned["id"]]["silence_unconfirmed"] is True
    numbers = record_of(files)[-1]["numbers"]
    assert (numbers["silence_found"], numbers["wrong_silence"]) == (stated - 1, 1)
    assert {name: of for name, of in numbers.items() if "confirmed" in name} == {
        "silence_confirmed_right": 0,
        "silence_unconfirmed_right": stated - 1,
        "silence_confirmed_wrong": 0,
        "silence_unconfirmed_wrong": 1,
    }
    page = files.architectural_request_runs_document.read_text()
    assert f"- What silence means, unconfirmed and right: {stated - 1}\n" in page


def test_a_request_of_the_eval_holds_the_case_and_its_associations_documents(
    golden: RequestWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=criterion 20 for the eval: it sends, for each case in the
    file's order, the fixed text, the sections in force with the case's own
    in their places, and the owner's request, and nothing of what is right;
    fails_when=a request is another, the cases are asked in another order, or
    a case's id, kind or answer is sent;
    no_claim=what the runner sends for a stored request is the command's own
    test.
    """
    api.replies = [replies(golden, "dev")]
    ran = run_eval(golden, "dev")
    assert ran.exit_code == 0, ran.output
    for case, body in zip(golden.of_set("dev"), api.bodies, strict=True):
        sent = json.loads(body)
        request = golden.request(case)
        assert [block["text"] for block in sent["system"]] == [
            CURRENT_ARCHITECTURAL_PROMPT.instructions,
            documents_text(request),
        ]
        assert sent["messages"] == [{"role": "user", "content": request_text(request)}]
        text = body.decode()
        for held_back in (case["id"], run_id_of(ran), '"clause"', '"missing"'):
            assert held_back not in text
        for change in case["changes"]:
            assert change["body"] in sent["system"][1]["text"]


# --- What opens a set of 120 ----------------------------------------------------------


def test_a_set_of_120_needs_a_completed_live_dev_run_of_the_same_configuration(
    golden: RequestWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a set of 120 is run only with a model, a fixed text and a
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
        {"cases": 31},
        {"dearest_call_microusd": None},
    ]
    for changed in changes:
        completed_dev(files, golden, **changed)
        refused()
    completed_dev(files, golden)
    ran = run_eval(golden, "test", **ENOUGH)
    assert ran.exit_code == 0, ran.output
    assert len(api.requests) == 120
    assert "passed: the bar is ten rows" in ran.output


def test_a_set_is_marked_spent_before_its_first_request_and_run_once(
    golden: RequestWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a run on a set of 120 marks it spent before its first
    request, and the spec's "`test` is run once": a second run is refused,
    and after a pass `holdout-a` stays shut;
    fails_when=the opening line is written after the first request, a set is
    run twice, or `holdout-a` opens after a pass;
    no_claim=the replies are the right ones.
    """
    completed_dev(files, golden)
    seen: list[list[Json]] = []
    answer = replies(golden, "test")

    def answering(request: Any) -> Any:
        # What the record and the page held when a request was made.
        seen.append(record_of(files))
        assert "with no closing line" in (
            files.architectural_request_runs_document.read_text()
        )
        return answer(request)

    api.replies = [answering]
    first = run_eval(golden, "test", **ENOUGH)
    assert first.exit_code == 0, first.output
    last = seen[0][-1]
    assert (last["event"], last["kind"], last["set"]) == (
        "opened",
        "measurement",
        "test",
    )
    closing = record_of(files)[-1]
    assert (closing["completed"], closing["passed"], closing["reached"]) == (
        True,
        True,
        120,
    )
    assert closing["cost_microusd"] == 120 * CALL_MICRO
    assert closing["counts"]["right"] == 120
    before = record_of(files)
    for set_name, said in (("test", "test is spent"), ("holdout-a", "passed, which")):
        refused = run_eval(golden, set_name, **ENOUGH)
        assert refused.exit_code == 1 and said in refused.output
    assert record_of(files) == before and len(api.requests) == 120


def test_a_run_refuses_to_start_where_the_largest_call_does_not_fit(
    golden: RequestWorld, files: AgentFiles, api: CannedTransport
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


def test_a_set_opens_only_where_120_calls_at_one_and_a_half_times_the_dearest_fit(
    golden: RequestWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a set of 120 is opened only where 120 calls at one and a half
    times the dearest settled call of the latest completed `dev` run fit
    under `--max-usd` and under what is left of nine tenths of the limit;
    otherwise nothing is marked spent;
    fails_when=the factor or the number of calls is another, an earlier `dev`
    run's call is taken, or a set opens with a millionth too little;
    no_claim=an estimate from `dev` and no promise that a set completes.
    """
    api.replies = [replies(golden, "test")]
    assert set_of_120_micro(CALL_MICRO) == OF_A_SET == 5_796_000
    completed_dev(files, golden, dearest=100, run_id="20261222T080000000000Z")
    completed_dev(files, golden)
    before = record_of(files)
    refused = run_eval(golden, "test", **{"--max-usd": "5.795999"})
    assert refused.exit_code == 1
    assert (
        "120 calls at one and a half times the dearest settled call of run "
        "20261222T100000000000Z, 0.032200 dollars, can cost 5.796000 dollars, "
        "which is over --max-usd, 5.795999; nothing is marked spent"
    ) in refused.output
    spent_already(files, RESERVABLE - OF_A_SET + 1)
    refused = run_eval(golden, "test", **ENOUGH)
    assert refused.exit_code == 1
    assert "5.795999 are left of nine tenths of the limit" in refused.output
    assert nothing_was_marked(files, before) and api.requests == []
    spent_already(files, RESERVABLE - OF_A_SET)
    ran = run_eval(golden, "test", **{"--max-usd": "5.796"})
    assert ran.exit_code == 0, ran.output


def test_only_dev_is_traced(
    golden: RequestWorld,
    files: AgentFiles,
    api: CannedTransport,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=a run on `dev` may be traced and a run on `test` or on
    `holdout-a` never is;
    fails_when=a run on either hands its tracer a call, or a call of `dev` is
    not noted;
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
        assert call.agent == "architectural-request-agent"
        assert (call.prompt_version, call.fixed_text_sha256) == (VERSION, TEXT_SHA256)
        assert call.purpose == {"run": run_id_of(ran), "case": case["id"]}
    completed_dev(files, golden)
    case = golden.plain("test")[0]
    wrong = {case["id"]: with_a_wrong_day(golden, case)}
    api.replies = [replies(golden, "test", wrong)]
    assert run_eval(golden, "test", **ENOUGH).exit_code == 1
    assert record_of(files)[-1]["completed"] is True
    _measure_holdout(golden, files, api)
    assert (len(tracer.calls), tracer.closings) == (3, 1)


# The second version, as a change on `dev` would give one.
SECOND = ArchitecturalPrompt("v3", "medium", INSTRUCTIONS_V2 + "\n\nRead twice.")


def _measure_holdout(
    golden: RequestWorld, files: AgentFiles, api: CannedTransport
) -> int:
    """Run `holdout-a` with a changed fixed text that completed a `dev`
    run."""
    completed_dev(files, golden, fixed_text_sha256=fixed_text_sha256(SECOND))
    api.replies = [replies(golden, "holdout-a")]
    return architectural_request_eval.run_eval(
        world_dir=golden.folder,
        set_name="holdout-a",
        max_usd="12",
        model_id=MODEL,
        golden=golden.golden,
        limit=None,
        write=lambda line: None,
        prompt=SECOND,
    )


def test_holdout_opens_after_a_failure_and_for_a_changed_text(
    golden: RequestWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=`holdout-a` waits for a measurement on `test` that failed and
    for another fixed text than the one that failed; one wrong day fails a
    set;
    fails_when=`holdout-a` opens first, or for the text that failed, a failed
    run exits 0, or a changed text cannot be measured;
    no_claim=the replies are made here: no set is opened by a test.
    """
    completed_dev(files, golden)
    refused = run_eval(golden, "holdout-a", **ENOUGH)
    assert refused.exit_code == 1
    assert "before the measurement on test has been made" in refused.output
    assert api.requests == []
    case = golden.plain("test")[0]
    wrong = {case["id"]: with_a_wrong_day(golden, case)}
    api.replies = [replies(golden, "test", wrong)]
    failed = run_eval(golden, "test", **ENOUGH)
    assert failed.exit_code == 1
    assert (
        "failed: the bar is ten rows\n  1 cases with a day proposed that is not the "
        "right one, and none may be\n"
    ) in failed.output
    refused = run_eval(golden, "holdout-a", **ENOUGH)
    assert refused.exit_code == 1 and "with this very fixed text" in refused.output
    assert _measure_holdout(golden, files, api) == 0
    closing = record_of(files)[-1]
    assert (closing["set"], closing["passed"]) == ("holdout-a", True)
    assert json.loads(api.bodies[-1])["system"][0]["text"] == SECOND.instructions


# --- `--limit`, and a run that stops --------------------------------------------------


def test_a_run_under_limit_writes_no_closing_line_and_opens_no_set(
    golden: RequestWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=`--limit` is for `dev` alone: such a run takes the first N
    cases, writes its opening line and no closing line, prints each call's
    tokens beside the bytes of its request, and opens no set of 120;
    fails_when=it writes a closing line, a set opens after it, it takes other
    cases, or it is accepted for a set of 120;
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
    assert "settled at 0.032200 dollars" in " ".join(ran.output.split())
    assert f"the request: {len(api.bodies[0])} bytes" in ran.output
    refused = run_eval(golden, "test", **ENOUGH)
    assert refused.exit_code == 1
    assert "the record shows no completed live run of dev" in refused.output
    assert record_of(files) == [opened]


def test_a_run_that_stops_inside_a_set_has_spent_it_and_is_no_measurement(
    golden: RequestWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a run that stops inside a set of 120 has spent it, is closed
    as not completed with how far it got, and is no measurement; no set is
    opened after it; a run of `dev` that stops writes no closing line;
    fails_when=a stopped run is closed as passed or failed, exits 0, or the
    set or the next one is opened after it;
    no_claim=the failures are the transport's.
    """
    refused_key = api_error(401, "authentication_error")
    third = golden.of_set("dev")[2]
    api.replies = [replies(golden, "dev", {third["id"]: refused_key})]
    of_dev = run_eval(golden, "dev")
    assert of_dev.exit_code == 1 and "it reached 2 of 30 cases" in of_dev.output
    assert [line.get("event") for line in record_of(files)] == [None]

    completed_dev(files, golden)
    last = golden.of_set("test")[-1]
    api.replies = [replies(golden, "test", {last["id"]: refused_key})]
    stopped = run_eval(golden, "test", **ENOUGH)
    assert stopped.exit_code == 1
    assert "the run stopped: the API answered 401 (authentication_error)" in (
        stopped.output
    )
    assert last["request"]["text"] not in stopped.output
    # It would pass by its numbers alone.
    closing = record_of(files)[-1]
    assert closing["counts"]["right"] == 119
    assert (closing["completed"], closing["passed"], closing["reached"]) == (
        False,
        None,
        119,
    )
    before = record_of(files)
    for set_name, said in (
        ("test", "test is spent"),
        ("holdout-a", "did not complete: it spent the set"),
    ):
        refused = run_eval(golden, set_name, **ENOUGH)
        assert refused.exit_code == 1 and said in " ".join(refused.output.split())
    assert record_of(files) == before


def test_the_guard_stops_a_set_that_the_estimate_let_open(
    golden: RequestWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=what opens a set is an estimate, and the limits are asked
    again before each call: where its calls cost more than `dev`'s dearest,
    the guard stops the run at the run's own limit;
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
    assert 0 < closing["reached"] == len(api.requests) < 120
    assert closing["cost_microusd"] == closing["reached"] * CALL_MICRO <= 1_200_000


def test_reading_the_failures_of_a_set_of_120_spends_it(
    golden: RequestWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=the cases of a run that were not right are printed with the
    reply the run kept; for a set of 120 only after the run is closed and did
    not pass, and looking marks the set spent before anything is printed;
    fails_when=the failures of a run that passed are shown, the `inspected`
    line is missing, or a right case is printed;
    no_claim=what is printed is the run's own folder's.
    """

    def show(run_id: str) -> Ran:
        return manage(
            "show_architectural_request_failures",
            *("--run", run_id, "--dir", str(golden.folder)),
            *("--golden", str(golden.golden)),
        )

    assert show("no-such-run").output == "there is no run no-such-run"
    completed_dev(files, golden)
    case = golden.plain("test")[0]
    wrong = {case["id"]: with_a_wrong_day(golden, case)}
    api.replies = [replies(golden, "test", wrong)]
    failed = run_eval(golden, "test", **ENOUGH)
    assert failed.exit_code == 1
    shown = show(run_id_of(failed))
    assert shown.exit_code == 0, shown.output
    inspected = record_of(files)[-1]
    assert (inspected["kind"], inspected["run"]) == ("inspected", run_id_of(failed))
    first, summary = shown.output.splitlines()[:2]
    printed = json.loads(first)
    assert (printed["case"], printed["class"]) == (case["id"], "wrong")
    assert printed["reading"] == wrong[case["id"]] and printed["how"] == "wrong: day"
    assert printed["right"]["limit"] == case["limit"]
    assert summary == f"run {run_id_of(failed)} on test: 1 of 120 cases were not right"
    assert "## Inspections" in files.architectural_request_runs_document.read_text()
    # A run of `dev` is shown without a line: `dev` is for looking at.
    api.replies = [replies(golden, "dev")]
    tuned = run_eval(golden, "dev", **{"--limit": "2"})
    lines = record_of(files)
    of_dev = show(run_id_of(tuned))
    assert f"run {run_id_of(tuned)} on dev: 0 of 2 cases" in of_dev.output
    assert record_of(files) == lines
    # A run that passed is not shown.
    assert _measure_holdout(golden, files, api) == 0
    lines = record_of(files)
    refused = show(lines[-1]["run"])
    assert refused.exit_code == 1
    assert "is not closed as failed or as not completed" in refused.output
    assert record_of(files) == lines


def test_the_second_version_is_another_text() -> None:
    """protects=the tests' own second version is one the record tells from
    the first;
    fails_when=the two have one hash;
    no_claim=it is no version of the agent's.
    """
    assert fixed_text_sha256(SECOND) != TEXT_SHA256
    assert dataclasses.replace(SECOND, version=VERSION) != CURRENT_ARCHITECTURAL_PROMPT
