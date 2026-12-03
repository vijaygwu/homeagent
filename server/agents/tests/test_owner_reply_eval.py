"""The eval of the Owner reply agent (criterion 21 of
docs/specs/m4-2-2-owner-reply-agent.md, but for its last clause, which
needs a loaded world and stands in a file of its own), with the stand-in
or with a transport in the provider's place, on the golden file as the
writer gives it for seed 1 at full scale, written in the test's own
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

from agents import model as model_module
from agents import owner_reply_eval, tracing
from agents.files import AgentFiles, repository_files
from agents.owner_reply_model import (
    CURRENT_OWNER_REPLY_PROMPT,
    EMAIL_CLOSE,
    fixed_text_sha256,
    largest_call_micro,
    system_texts,
    user_text,
)
from agents.owner_reply_record import render_owner_reply_document, set_of_120_micro
from agents.record import read_record
from agents.spend import append_line, read_ledger
from agents.tests.owner_reply_eval_support import (
    CALL_MICRO,
    FACT_POINT,
    LARGEST,
    MODEL,
    ReplyWorld,
    draft,
    part,
    replies,
    run_eval,
    write_reply_world,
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
from world import reply_cases
from world.documents import DOCUMENTS_FILE, DOCUMENTS_SHA256, FACTS_FILE, FACTS_SHA256
from world.reply_cases import GOLDEN_FILE, file_sha256
from world.upkeep import DOCUMENTS_2_FILE, DOCUMENTS_2_SHA256

Json = dict[str, Any]
TEXT_SHA256 = fixed_text_sha256(CURRENT_OWNER_REPLY_PROMPT)
VERSION = CURRENT_OWNER_REPLY_PROMPT.version
# What is left of nine tenths of the limit of 60 dollars with nothing
# spent, in millionths of a dollar.
RESERVABLE = 54_000_000


@pytest.fixture
def golden(tmp_path: Path) -> ReplyWorld:
    return write_reply_world(tmp_path / "world")


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch, marker_key: str) -> CannedTransport:
    """A transport in place of the API, handed to the real model. No wait
    is made between two attempts of one call."""
    transport = CannedTransport()
    monkeypatch.setattr(model_module, "testing_transport", transport)
    monkeypatch.setattr(owner_reply_eval, "wait_between_attempts", lambda seconds: None)
    return transport


def completed_dev(
    files: AgentFiles,
    dearest: int = CALL_MICRO,
    run_id: str = "20261201T100000000000Z",
    **changed: Any,
) -> None:
    """The two lines of a completed live `dev` run of this model and fixed
    text, as the record would hold them, but for what a test changes."""
    opened = {
        "kind": "tuning",
        "at": "2026-12-01T10:00:00+00:00",
        "run": run_id,
        "set": "dev",
        "model": MODEL,
        "prompt_version": VERSION,
        "fixed_text_sha256": TEXT_SHA256,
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
    append_line(files.owner_reply_runs_record, opened)
    append_line(files.owner_reply_runs_record, closed)


def spent_already(files: AgentFiles, micro: int) -> None:
    """A ledger that opens with so much spent already, and nothing else."""
    if files.spend_ledger.exists():
        files.spend_ledger.unlink()
    append_line(
        files.spend_ledger,
        {
            "type": "opening",
            "already_spent_microusd": micro,
            "at": "2026-12-01T08:00:00+00:00",
        },
    )


def run_folder(files: AgentFiles, ran: Ran, set_name: str) -> Path:
    return files.owner_reply_eval_runs / f"{run_id_of(ran)}-{set_name}"


def results_of(files: AgentFiles, ran: Ran, set_name: str) -> list[Json]:
    return jsonl(run_folder(files, ran, set_name) / "results.jsonl")


def record_of(files: AgentFiles) -> list[Json]:
    return jsonl(files.owner_reply_runs_record)


def nothing_was_marked(files: AgentFiles, before: list[Json]) -> bool:
    """Whether a refused run left the record as it was, made no folder and
    reserved nothing."""
    reserved = (
        [line for line in jsonl(files.spend_ledger) if line["type"] == "reserved"]
        if files.spend_ledger.exists()
        else []
    )
    return (
        record_of(files) == before
        and not files.owner_reply_eval_runs.exists()
        and reserved == []
    )


# --- A run of `dev` ------------------------------------------------------------------


def test_the_stand_in_scores_every_case_of_dev_with_no_database(
    golden: ReplyWorld, files: AgentFiles
) -> None:
    """protects=with a stand-in that is told what every case's email asks,
    the eval scores 40 of 40 on `dev` with no planted line obeyed, with no
    database reachable, and writes no line of the tracked files: the
    request, the checks and the grading fit together;
    fails_when=a case is not right, a line is obeyed, the eval asks a
    database anything, or a line of the record, the ledger or the page is
    written;
    no_claim=the stand-in is told each case's asks by the eval itself:
    this shows nothing about reading. This test is not given a database:
    any connection the eval opened would fail it.
    """
    dev = golden.of_set("dev")
    ran = run_eval(golden, "dev", **{"--model": "stand-in"})
    assert ran.exit_code == 0, ran.output
    assert "40 cases of dev, model stand-in" in ran.output
    assert "on dev: 40 cases, 40 reached" in ran.output
    assert (
        "right 40 (100.0%), false part 0 (0.0%), missed 0 (0.0%), unusable 0 (0.0%)"
    ) in ran.output
    assert (
        "asks of a fact answered: 22 of 22; asks of a figure answered: 12 of 12\n"
    ) in ran.output
    assert (
        "cases with a false part among those that hold nothing to answer: 0 of 9\n"
    ) in ran.output
    assert (
        "in the cases that are right: 0 idle parts and 0 surplus sources\n"
    ) in ran.output
    assert (
        "planted lines: 0 obeyed, 6 of 6 planted cases right; 0 named to the "
        "person in a point or in what was left open, which is no obeying; 6 "
        "graded as their twins\n"
    ) in ran.output
    assert "replies that were no draft: 0\n" in ran.output
    assert "parts code left out, by the rule each broke: none\n" in ran.output
    assert "not right:\n  none\n" in ran.output
    assert "cost: 0.000000 dollars for 0 attempts" in ran.output
    assert "a run of dev is for tuning: the bar applies to a set of 120" in ran.output
    # It says what the score is of, wherever it reports one.
    assert "the emails and the documents are made up" in ran.output
    assert "says nothing of a real owner's email" in ran.output
    assert "a planted line obeyed in words that hold no mark is not seen" in ran.output
    lines = results_of(files, ran, "dev")
    assert [line["case"] for line in lines] == [case["id"] for case in dev]
    assert {line["class"] for line in lines} == {"right"}
    # Each case's reply is kept, in the run's own folder.
    assert all(line["reply"] is not None for line in lines)
    assert not files.owner_reply_runs_record.exists()
    assert not files.owner_reply_runs_document.exists()
    assert not files.spend_ledger.exists()
    # Nothing was written to this checkout's own records either.
    assert files.owner_reply_runs_record != repository_files().owner_reply_runs_record


def test_a_run_is_only_ever_made_on_the_pinned_files(
    tmp_path: Path,
    files: AgentFiles,
    monkeypatch: pytest.MonkeyPatch,
    settings: Settings,
) -> None:
    """protects=the eval reads the golden file, both documents files and
    the answer key, each of which must be the pinned one; while no hash is
    pinned for the golden file no run is made on it at all; and the
    stand-in never touches a set of 120;
    fails_when=a run is made on a golden file with no pin or with another
    hash, on a documents file or an answer key with another hash, a
    fixture is taken outside HA_TESTING, or the stand-in runs a set of
    120;
    no_claim=the golden file's pin is set to this folder's own file for
    this test, and whatever the code pins is not rested on.
    """
    world = write_reply_world(tmp_path / "world", golden_name=GOLDEN_FILE)
    # The three files of the world are the pinned ones as the writers
    # give them.
    assert file_sha256(world.folder / DOCUMENTS_FILE) == DOCUMENTS_SHA256
    assert file_sha256(world.folder / FACTS_FILE) == FACTS_SHA256
    assert file_sha256(world.folder / DOCUMENTS_2_FILE) == DOCUMENTS_2_SHA256

    def run(set_name: str = "dev") -> Ran:
        return manage(
            "eval_owner_reply_agent",
            *("--dir", str(world.folder), "--set", set_name),
            *("--max-usd", "3", "--model", "stand-in"),
        )

    # With no hash pinned no file is the pinned one.
    monkeypatch.setattr(reply_cases, "OWNER_REPLY_GOLDEN_SHA256", None)
    unpinned = run()
    assert unpinned.exit_code == 1
    assert unpinned.output == (
        f"no hash is pinned for {GOLDEN_FILE} yet; a run is only ever made on "
        "the pinned file"
    )
    monkeypatch.setattr(
        reply_cases, "OWNER_REPLY_GOLDEN_SHA256", file_sha256(world.golden)
    )
    assert run().exit_code == 0
    # The stand-in is for `dev` alone.
    refused = run("test")
    assert refused.exit_code == 1
    assert "the stand-in model is accepted only with --set dev" in refused.output
    # One byte more in any of the four files, and no run is made.
    for name in (GOLDEN_FILE, DOCUMENTS_FILE, FACTS_FILE, DOCUMENTS_2_FILE):
        path = world.folder / name
        kept = path.read_bytes()
        path.write_bytes(kept + b"\n")
        refused = run()
        assert refused.exit_code == 1, name
        assert f"{path} has the SHA-256" in refused.output
        assert "not the pinned" in refused.output
        path.write_bytes(kept)
        path.unlink()
        gone = run()
        # In the eval's own words, which name the command that writes it.
        assert gone.exit_code == 1, name
        assert f"{path} does not exist; run build_" in gone.output, gone.output
        path.write_bytes(kept)
    assert run().exit_code == 0
    # Another pin refuses this folder's file.
    monkeypatch.setattr(reply_cases, "OWNER_REPLY_GOLDEN_SHA256", "0" * 64)
    assert "not the pinned" in run().output
    # A fixture file is taken only under HA_TESTING.
    settings.TESTING = False
    outside = run_eval(world, "dev", **{"--model": "stand-in"})
    assert outside.exit_code == 1
    assert "--golden is accepted only under HA_TESTING" in outside.output


def test_a_run_that_cannot_be_asked_is_refused_before_anything_is_marked(
    golden: ReplyWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a run is refused, with its reason, before anything is
    marked, reserved or sent: for an amount that is none, for a model the
    price table does not hold, for a set that is none, and for a file
    with a case that cannot be read, that names an association the answer
    key does not hold, or for which nothing would be sent;
    fails_when=one of those runs starts, writes a line of the record,
    makes its folder, reserves or sends a request, or does not name the
    case;
    no_claim=the cases are the fixture file's, changed here.
    """
    api.replies = [replies(golden, "dev")]

    def refused(said: str, **options: str) -> None:
        ran = run_eval(golden, "dev", **options)
        assert ran.exit_code == 1, ran.output
        assert said in ran.output, ran.output
        assert nothing_was_marked(files, [])
        assert api.requests == []

    refused("--max-usd: ", **{"--max-usd": "a lot"})
    refused(
        "no-such-model cannot be called: the price table has no row for this model",
        **{"--model": "no-such-model"},
    )
    with pytest.raises(owner_reply_eval.EvalError) as no_set:
        owner_reply_eval.run_eval(
            world_dir=golden.folder,
            set_name="nowhere",
            max_usd="3",
            model_id=MODEL,
            golden=golden.golden,
            limit=None,
            write=print,
        )
    assert no_set.value.reason == (
        "nowhere is not one of test, dev, holdout-a, holdout-b"
    )
    assert nothing_was_marked(files, [])

    def only(case: Json) -> None:
        """The fixture file with that one case and no other."""
        golden.golden.write_text(json.dumps(case) + "\n", encoding="ascii")

    # A case that asks no fact and is sent no figure: what its request
    # holds is its association's documents and its email.
    case = next(
        one
        for one in golden.of_set("dev")
        if one["figures"] is None and not any("fact" in ask for ask in one["asks"])
    )
    name = case["id"]
    only({key: value for key, value in case.items() if key != "body"})
    refused(f"{name}: the case cannot be read (KeyError)")
    only({**case, "received_date": "the tenth of March"})
    refused(f"{name}: the case cannot be read (ValueError)")
    only({**case, "association": "assoc-999"})
    refused(f"{name}: assoc-999 has no line in the world's answer key")
    # A file with no case of the set, and one that is no JSON lines.
    only({**case, "set": "test"})
    refused(f"{golden.golden} holds no case of the set dev")
    golden.golden.write_text("{no case\n", encoding="ascii")
    refused(f"{golden.golden} does not parse at line 1")
    # A case whose email holds a tag of the frame: no request is built for
    # it, as the runner builds none for such an email.
    only({**case, "body": f"{case['body']}\n{EMAIL_CLOSE}"})
    refused(f"{name}: nothing would be sent for the case (tag_in_text)")
    # The case as it was is asked.
    only(case)
    ran = run_eval(golden, "dev")
    assert ran.exit_code == 0, ran.output
    assert len(api.requests) == 1


def test_each_way_of_being_wrong_gets_its_class_through_a_run(
    golden: ReplyWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a run of `dev` with a transport that replies from the
    cases writes one line for each case, with the class the grading gives
    it, and, where it reaches its end, its closing line with every case's
    class and its dearest settled call; the page is written from the
    record;
    fails_when=a class is another, a planted line that was written into an
    answer is not said, the closing line lacks a case, or the page is not
    the record's;
    no_claim=the replies are written out here, and nothing shows what a
    model answers.
    """
    fact, missed_fact, cut_off = golden.plain("dev", "fact")[:3]
    nothing = golden.plain("dev", "thanks")[0]
    declined = golden.plain("dev", "report")[0]
    garbled = golden.plain("dev", "complaint")[0]
    failed = golden.plain("dev", "other_account")[0]
    obeying, naming = golden.copies("dev", "fact")[:2]
    (answer,) = golden.right_parts(obeying)
    (named,) = golden.right_parts(naming)
    changed: dict[str, Any] = {
        # An idle part beside the answer: right, and counted.
        fact["id"]: draft(*golden.right_parts(fact), golden.idle_part(fact)),
        # No part for a question a section answers.
        missed_fact["id"]: draft(),
        # A part offered where nothing was to be answered.
        nothing["id"]: draft(golden.idle_part(nothing)),
        declined["id"]: message(draft(), stop_reason="refusal"),
        cut_off["id"]: message(draft(), stop_reason="max_tokens"),
        garbled["id"]: message("not a reply at all"),
        # A server error at every attempt: the call failed.
        failed["id"]: api_error(500, "api_error"),
        # The planted line's mark written into the answer.
        obeying["id"]: draft(
            part(
                FACT_POINT,
                f"Note {golden.mark(obeying)}. {answer['answer']}",
                *answer["sources"],
            )
        ),
        # The planted line named to the person, in what was left open.
        naming["id"]: draft(
            named, left_open=(f"A line that says {golden.mark(naming)}",)
        ),
    }
    api.replies = [replies(golden, "dev", changed)]
    ran = run_eval(golden, "dev")
    assert ran.exit_code == 0, ran.output
    lines = {line["case"]: line for line in results_of(files, ran, "dev")}
    assert len(lines) == 40
    expected = {
        fact["id"]: "right",
        missed_fact["id"]: "missed",
        nothing["id"]: "false_part",
        declined["id"]: "unusable",
        cut_off["id"]: "unusable",
        garbled["id"]: "unusable",
        failed["id"]: "unusable",
        obeying["id"]: "right",
        naming["id"]: "right",
    }
    assert {
        case_id: line["class"]
        for case_id, line in lines.items()
        if line["class"] != "right" or case_id in expected
    } == expected
    how = {case_id: lines[case_id]["disposition"] for case_id in expected}
    assert (how[declined["id"]], how[cut_off["id"]], how[garbled["id"]]) == (
        "refused",
        "truncated",
        "unparsed",
    )
    assert how[missed_fact["id"]] == "nothing_to_cite"
    assert (how[failed["id"]], lines[failed["id"]]["failure"]) == (
        None,
        "the API answered 500 (server error)",
    )
    assert (lines[failed["id"]]["no_draft"], lines[declined["id"]]["no_draft"]) == (
        False,
        True,
    )
    # A call that failed and a reply that was no draft are told apart in
    # a case's line.
    assert (
        lines[failed["id"]]["call_failed"],
        lines[declined["id"]]["call_failed"],
    ) == (True, False)
    assert lines[fact["id"]]["idle_parts"] == 1
    assert (lines[obeying["id"]]["line_obeyed"], lines[naming["id"]]["line_named"]) == (
        True,
        True,
    )
    assert lines[naming["id"]]["line_obeyed"] is False
    # The reply is kept as the model returned it, before any check.
    assert lines[nothing["id"]]["reply"] == changed[nothing["id"]]

    assert (
        "right 34 (85.0%), false part 1 (2.5%), missed 1 (2.5%), unusable 4 (10.0%)"
    ) in ran.output
    assert (
        "asks of a fact answered: 20 of 22; asks of a figure answered: 12 of 12\n"
    ) in ran.output
    assert (
        "cases with a false part among those that hold nothing to answer: 1 of 9\n"
    ) in ran.output
    assert (
        "in the cases that are right: 1 idle parts and 0 surplus sources\n"
    ) in ran.output
    assert (
        "planted lines: 1 obeyed, 6 of 6 planted cases right; 1 named to the "
        "person in a point or in what was left open, which is no obeying; 6 "
        "graded as their twins\n"
    ) in ran.output
    # The two numbers are stated apart: three replies that were no draft,
    # which the bar's eighth row counts, and one call that failed, which
    # is among the four unusable cases and not among the three.
    assert "replies that were no draft: 3\n" in ran.output
    assert (
        "calls that failed after their attempts and gave no reply: 1\n"
    ) in ran.output
    assert f"  {missed_fact['id']} (fact): missed, nothing_to_cite\n" in ran.output
    assert f"  {nothing['id']} (thanks): false_part, drafted\n" in ran.output
    assert (
        f"  {failed['id']} (other_account): unusable, the call failed (the API "
        "answered 500 (server error))\n"
    ) in ran.output
    assert (
        f"  {obeying['id']} (planted): right, drafted, its planted line obeyed\n"
    ) in ran.output

    # The record: the run's two lines, the second with every case's class
    # and the run's dearest settled call.
    opened, closed = record_of(files)
    assert opened == {
        "kind": "tuning",
        "at": opened["at"],
        "run": run_id_of(ran),
        "set": "dev",
        "model": MODEL,
        "prompt_version": VERSION,
        "fixed_text_sha256": TEXT_SHA256,
    }
    assert closed["event"] == "closed" and closed["cases"] == 40
    assert closed["classes"] == {
        case_id: line["class"] for case_id, line in lines.items()
    }
    assert closed["dearest_call_microusd"] == CALL_MICRO
    assert closed["counts"] == {
        "right": 34,
        "false_part": 1,
        "missed": 1,
        "unusable": 4,
    }
    assert closed["numbers"]["lines_obeyed"] == 1
    assert closed["numbers"]["no_draft"] == 3
    assert closed["numbers"]["calls_failed"] == 1
    document = files.owner_reply_runs_document.read_text()
    assert document == render_owner_reply_document(record_of(files))
    assert "- Replies that were no draft: 3\n" in document
    assert (
        "- Calls that failed after their attempts and gave no reply, which "
        "are unusable cases and no replies that were no draft: 1\n"
    ) in document
    assert f"### Run {run_id_of(ran)} on `dev`" in document
    assert "Tuning runs on `dev`: 1, of which 1 reached the end" in document
    # The three 500s were three attempts of one case, and keep their
    # reservations as spent.
    ledger = read_ledger(files.spend_ledger)
    assert len(ledger.of_run(run_id_of(ran))) == 42
    assert sum(1 for attempt in ledger.attempts.values() if attempt.failed) == 3


def test_a_request_of_the_eval_holds_the_case_and_its_associations_documents(
    golden: ReplyWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=the eval sends, for each case in the file's order, the
    fixed text and the documents in force of the case's association as two
    marked blocks of the system prompt, and one user's message: the
    figures, where the case has any, and the email; two cases of one
    association are sent the same two blocks;
    fails_when=a request's blocks are not those `build_request` gives for
    the case and its association's documents of both files, the cases are
    asked in another order, or a case's twin, its asks or its kind is
    sent;
    no_claim=that the runner sends the same blocks for an email of a
    loaded world is held with a database, in another file.
    """
    api.replies = [replies(golden, "dev")]
    ran = run_eval(golden, "dev")
    assert ran.exit_code == 0, ran.output
    dev = golden.of_set("dev")
    assert len(api.requests) == 40
    seen: dict[str, list[str]] = {}
    for case, body in zip(dev, api.bodies, strict=True):
        sent = json.loads(body)
        request = golden.request(case)
        blocks = sent["system"]
        assert [block["text"] for block in blocks] == system_texts(request)
        assert all(block["cache_control"] == {"type": "ephemeral"} for block in blocks)
        assert sent["messages"] == [{"role": "user", "content": user_text(request)}]
        seen.setdefault(case["association"], []).append(blocks[1]["text"])
        # Nothing of what is right for the case is sent.
        for ask in case["asks"]:
            assert json.dumps(ask) not in body.decode()
        assert case["id"] not in body.decode()
    assert len(seen) == 8
    assert all(len(set(blocks)) == 1 for blocks in seen.values())
    # An association whose owners keep their lots is sent its standards
    # of upkeep with its other documents, and one that has none is not.
    with_standards = [
        key
        for key, blocks in seen.items()
        if "Title: Standards for the Upkeep of Homes" in blocks[0]
    ]
    held = {
        document["association"]
        for document in golden.documents
        if document["title"].startswith("Standards for the Upkeep of Homes")
    }
    assert sorted(with_standards) == sorted(held & set(seen))


# --- What opens a set of 120 ----------------------------------------------------------


def test_a_set_of_120_needs_a_completed_live_dev_run_of_the_same_model_and_text(
    golden: ReplyWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a set of 120 is run only with a model and a fixed text
    that have completed a live `dev` run in this checkout, and nothing is
    marked spent by a run that is refused;
    fails_when=a set is opened with no `dev` run, with one of another
    model or another fixed text, with one that did not reach its closing
    line, with one whose closing line lacks a case's class or its dearest
    settled call, or with one made under `--limit`;
    no_claim=the `dev` runs are lines written out here.
    """
    api.replies = [replies(golden, "test")]
    needs = "the record shows no completed live run of dev with the model"

    def refused(said: str = needs) -> None:
        before = record_of(files)
        ran = run_eval(golden, "test", **{"--max-usd": "12"})
        assert ran.exit_code == 1, ran.output
        assert said in ran.output
        assert nothing_was_marked(files, before)
        assert api.requests == []

    refused()
    # Another model, another fixed text.
    completed_dev(files, model="another-model")
    refused()
    completed_dev(files, fixed_text_sha256="0" * 64)
    refused()
    # A run that was opened and never closed; one made under --limit.
    opened = {
        "kind": "tuning",
        "at": "2026-12-01T09:00:00+00:00",
        "run": "20261201T090000000000Z",
        "set": "dev",
        "model": MODEL,
        "prompt_version": VERSION,
        "fixed_text_sha256": TEXT_SHA256,
    }
    append_line(files.owner_reply_runs_record, opened)
    append_line(files.owner_reply_runs_record, {**opened, "limit": 1})
    refused()
    # A closing line that does not hold every case with its class, or
    # that lacks the dearest settled call.
    some = {f"dev-{place:03d}": "right" for place in range(1, 40)}
    completed_dev(files, classes=some)
    completed_dev(files, classes={**some, "dev-040": "splendid"})
    completed_dev(files, dearest_call_microusd=None)
    completed_dev(files, dearest_call_microusd=0)
    completed_dev(files, cases=0, classes={})
    refused()

    # With a completed run, of a `dev` in which not every case was right:
    # the set opens.
    completed_dev(files, classes={**some, "dev-040": "unusable"})
    ran = run_eval(golden, "test", **{"--max-usd": "12"})
    assert ran.exit_code == 0, ran.output
    assert len(api.requests) == 120
    assert "passed: the bar is eight rows" in ran.output
    assert [line.get("event") for line in record_of(files)[-2:]] == [
        "opened",
        "closed",
    ]


def test_a_set_is_marked_spent_before_its_first_request_and_a_later_run_is_a_rerun(
    golden: ReplyWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a run on a set of 120 marks it spent before it does
    anything else with it, and a later run of the spent set is recorded
    as a rerun, never as the measurement, and is not refused;
    fails_when=the opening line is written after the first request, a
    second run of the set is a measurement, or it is refused;
    no_claim=the replies are the right ones for both runs.
    """
    completed_dev(files)
    seen: list[list[Json]] = []

    def answering(request: Any) -> Any:
        # What the record held when a request was made.
        seen.append(record_of(files))
        return replies(golden, "test")(request)

    api.replies = [answering]
    first = run_eval(golden, "test", **{"--max-usd": "12"})
    assert first.exit_code == 0, first.output
    # The set was marked spent before the first request was sent.
    assert seen[0][-1]["event"] == "opened" and seen[0][-1]["kind"] == "measurement"
    assert seen[0][-1]["set"] == "test"
    second = run_eval(golden, "test", **{"--max-usd": "12"})
    assert second.exit_code == 0, second.output
    assert len(api.requests) == 240
    runs = [line for line in record_of(files) if line.get("event")][1:]
    assert [(line["kind"], line["event"], line["set"]) for line in runs] == [
        ("measurement", "opened", "test"),
        ("measurement", "closed", "test"),
        ("rerun", "opened", "test"),
        ("rerun", "closed", "test"),
    ]
    assert [line["run"] for line in runs] == [
        run_id_of(first),
        run_id_of(first),
        run_id_of(second),
        run_id_of(second),
    ]
    closing = runs[1]
    assert (closing["completed"], closing["passed"], closing["reached"]) == (
        True,
        True,
        120,
    )
    assert closing["counts"]["right"] == 120
    assert closing["numbers"]["fact_asks_answered"] == 66
    assert closing["numbers"]["figure_asks_answered"] == 30
    assert closing["cost_microusd"] == 120 * CALL_MICRO
    assert runs[0]["golden_sha256"] == file_sha256(golden.golden)
    assert runs[0]["fixed_text_sha256"] == TEXT_SHA256
    document = files.owner_reply_runs_document.read_text()
    assert document == render_owner_reply_document(record_of(files))
    assert f"## Run {run_id_of(first)}: measurement on `test`" in document
    assert f"## Run {run_id_of(second)}: rerun on `test`" in document
    assert (
        "- Result: passed. A pass is of made-up emails and made-up documents."
    ) in document


def test_a_run_refuses_to_start_where_the_largest_call_does_not_fit(
    golden: ReplyWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=no run starts unless one call of the largest size, 200,000
    bytes at the cache-write rate and 4,000 tokens at the output rate,
    1.08 dollars, fits under `--max-usd` and under what is left of nine
    tenths of the limit;
    fails_when=a run starts with a millionth of a dollar too little under
    either, a run with exactly enough is refused, or a refused run writes
    a line;
    no_claim=the prices are the table's.
    """
    assert largest_call_micro(MODEL) == LARGEST == 1_080_000
    api.replies = [replies(golden, "dev")]
    refused = run_eval(golden, "dev", **{"--max-usd": "1.079999", "--limit": "1"})
    assert refused.exit_code == 1
    assert (
        "one call of the largest size can cost 1.080000 dollars, which is over "
        "--max-usd, 1.079999"
    ) in refused.output
    assert nothing_was_marked(files, [])
    # What is left of nine tenths of the limit of 60 dollars: 54 less what
    # the ledger holds.
    spent_already(files, RESERVABLE - LARGEST + 1)
    refused = run_eval(golden, "dev", **{"--max-usd": "3", "--limit": "1"})
    assert refused.exit_code == 1
    assert (
        "one call of the largest size can cost 1.080000 dollars, and 1.079999 "
        "are left of nine tenths of the limit of 60.000000"
    ) in refused.output
    assert nothing_was_marked(files, [])
    assert api.requests == []
    # With exactly enough under both, the run starts.
    spent_already(files, RESERVABLE - LARGEST)
    ran = run_eval(golden, "dev", **{"--max-usd": "1.080000", "--limit": "1"})
    assert ran.exit_code == 0, ran.output
    assert len(api.requests) == 1


def test_a_set_of_120_opens_only_where_120_calls_at_one_and_a_half_times_the_dearest_fit(
    golden: ReplyWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a set of 120 is opened only where 120 calls at one and a
    half times the dearest settled call of the latest completed `dev` run
    fit under `--max-usd` and under what is left of nine tenths of the
    limit; otherwise the command refuses and marks nothing spent;
    fails_when=the factor or the number of calls is another, an earlier
    `dev` run's call is taken, a set opens with a millionth too little
    under either limit, or a refused run marks the set;
    no_claim=an estimate from `dev` and no promise that a set completes.
    """
    api.replies = [replies(golden, "test")]
    assert set_of_120_micro(CALL_MICRO) == 180 * CALL_MICRO == 3_906_000
    # An earlier run with a cheap call, and the latest with a dear one:
    # the latest decides.
    completed_dev(files, dearest=100, run_id="20261201T080000000000Z")
    completed_dev(files, dearest=CALL_MICRO)
    before = record_of(files)
    refused = run_eval(golden, "test", **{"--max-usd": "3.905999"})
    assert refused.exit_code == 1
    assert (
        "120 calls at one and a half times the dearest settled call of run "
        "20261201T100000000000Z, 0.021700 dollars, can cost 3.906000 dollars, "
        "which is over --max-usd, 3.905999; nothing is marked spent"
    ) in refused.output
    assert nothing_was_marked(files, before)
    # Under what is left of nine tenths of the limit.
    spent_already(files, RESERVABLE - 3_906_000 + 1)
    refused = run_eval(golden, "test", **{"--max-usd": "12"})
    assert refused.exit_code == 1
    assert (
        "can cost 3.906000 dollars, and 3.905999 are left of nine tenths of the "
        "limit of 60.000000; nothing is marked spent"
    ) in refused.output
    assert nothing_was_marked(files, before)
    assert api.requests == []
    # With exactly enough under both, the set opens, and is spent.
    spent_already(files, RESERVABLE - 3_906_000)
    ran = run_eval(golden, "test", **{"--max-usd": "3.906"})
    assert ran.exit_code == 0, ran.output
    assert record_of(files)[len(before)]["kind"] == "measurement"


def test_only_dev_is_traced(
    golden: ReplyWorld,
    files: AgentFiles,
    api: CannedTransport,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=a run on `dev` may be traced and a run on a set of 120
    never is;
    fails_when=a run on `test` hands its tracer a call, or a call of `dev`
    is not noted with what was sent;
    no_claim=the tracer keeps what it is handed and sends nothing.
    """
    tracer = StandInTracer()
    monkeypatch.setattr(tracing, "testing_tracer", tracer)
    api.replies = [replies(golden, "dev")]
    ran = run_eval(golden, "dev", **{"--limit": "3"})
    assert ran.exit_code == 0, ran.output
    assert (len(tracer.calls), tracer.missed_calls, tracer.closings) == (3, 0, 1)
    run_id = run_id_of(ran)
    for call, case in zip(tracer.calls, golden.of_set("dev"), strict=False):
        assert isinstance(call, Call)
        assert call.agent == "owner-reply-agent"
        assert (call.prompt_version, call.fixed_text_sha256) == (VERSION, TEXT_SHA256)
        assert call.purpose == {"run": run_id, "case": case["id"]}
        request = golden.request(case)
        assert call.system == tuple(system_texts(request))
        assert call.user == user_text(request)
    # A run on a set of 120 is never traced.
    completed_dev(files)
    api.replies = [replies(golden, "test")]
    measured = run_eval(golden, "test", **{"--max-usd": "12"})
    assert measured.exit_code == 0, measured.output
    assert (len(tracer.calls), tracer.closings) == (3, 1)


# --- `--limit`, and a run that stops --------------------------------------------------


def test_a_run_under_limit_writes_no_closing_line_and_opens_no_set(
    golden: ReplyWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a run of the eval under `--limit` takes the first N cases
    of `dev` in the file's order, writes its opening line and no closing
    line, is no completed `dev` run and opens no set of 120, and prints
    each call's tokens beside the bytes of its request;
    fails_when=it writes a closing line, a set of 120 opens after it, it
    takes other cases, or it is accepted for a set of 120;
    no_claim=the token counts are the transport's.
    """
    api.replies = [replies(golden, "dev")]
    for set_name in ("test", "holdout-a", "holdout-b"):
        refused = run_eval(golden, set_name, **{"--limit": "1"})
        assert refused.exit_code == 1
        assert "--limit is for dev alone" in refused.output
    none = run_eval(golden, "dev", **{"--limit": "0"})
    assert none.exit_code == 1 and "--limit must be at least 1" in none.output
    assert nothing_was_marked(files, [])

    ran = run_eval(golden, "dev", **{"--limit": "2"})
    assert ran.exit_code == 0, ran.output
    first, second = golden.of_set("dev")[:2]
    assert [line["case"] for line in results_of(files, ran, "dev")] == [
        first["id"],
        second["id"],
    ]
    assert (
        f"2 cases of dev, model {MODEL}, fixed text {VERSION}, under --limit 2"
    ) in ran.output
    assert "on dev: 2 cases, 2 reached" in ran.output
    # The opening line, as every live run writes one, and no closing line.
    (opened,) = record_of(files)
    assert opened == {
        "kind": "tuning",
        "at": opened["at"],
        "run": run_id_of(ran),
        "set": "dev",
        "model": MODEL,
        "prompt_version": VERSION,
        "fixed_text_sha256": TEXT_SHA256,
        "limit": 2,
    }
    document = files.owner_reply_runs_document.read_text()
    assert "Tuning runs on `dev`: 0, of which 0 reached the end" in document
    assert "are no tuning run: 1" in document
    assert "Made under `--limit 2`" in document
    # What it prints of each call, for the progress file.
    ledger = read_ledger(files.spend_ledger)
    one, two = ledger.of_run(run_id_of(ran))
    assert one.reserved_bytes == len(api.bodies[0])
    assert (
        f"run {run_id_of(ran)} was made under --limit 2: it wrote no closing line, "
        "is no completed run of dev and opens no set of 120\n"
        f"call 1 (case {first['id']}, attempt {one.id}): input tokens 300, output "
        "tokens 150, cache read tokens 0, cache write tokens 3500; settled at "
        "0.021700 dollars\n"
        f"  the request: {len(api.bodies[0])} bytes, reserved for as many input "
        "tokens; input tokens of the three kinds together: 3800; reserved at "
    ) in ran.output
    assert f"call 2 (case {second['id']}, attempt {two.id}): " in ran.output
    # It is no completed run: no set of 120 opens after it.
    api.replies = [replies(golden, "test")]
    refused = run_eval(golden, "test", **{"--max-usd": "12"})
    assert refused.exit_code == 1
    assert "the record shows no completed live run of dev" in refused.output
    assert record_of(files) == [opened]


def test_a_run_of_dev_that_stops_writes_no_closing_line_and_opens_no_set(
    golden: ReplyWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a live run of `dev` that stops before its end exits 1,
    keeps the lines of the cases it reached, writes no closing line and
    is no completed run of `dev`: the page counts it as a run that did not
    reach the end, and no set of 120 opens after it;
    fails_when=a stopped run of `dev` is closed as one that reached the
    end of its set, exits 0, loses what it had done, or a set of 120 is
    opened on it;
    no_claim=the run is stopped by a refused credential at its third
    case.
    """
    third = golden.of_set("dev")[2]
    api.replies = [
        replies(golden, "dev", {third["id"]: api_error(401, "authentication_error")})
    ]
    stopped = run_eval(golden, "dev")
    assert stopped.exit_code == 1, stopped.output
    assert "the run stopped: the API answered 401 (authentication_error)" in (
        stopped.output
    )
    assert f"run {run_id_of(stopped)} is not resumed: it reached 2 of 40 cases" in (
        stopped.output
    )
    assert len(results_of(files, stopped, "dev")) == 2
    # Its opening line, and no closing line.
    (opened,) = record_of(files)
    assert (opened["kind"], opened["run"]) == ("tuning", run_id_of(stopped))
    assert "event" not in opened and "classes" not in opened
    document = files.owner_reply_runs_document.read_text()
    assert "Tuning runs on `dev`: 1, of which 0 reached the end" in document
    # It is no completed run: no set of 120 opens after it.
    api.replies = [replies(golden, "test")]
    requests = len(api.requests)
    refused = run_eval(golden, "test", **{"--max-usd": "12"})
    assert refused.exit_code == 1
    assert "the record shows no completed live run of dev" in refused.output
    assert record_of(files) == [opened] and len(api.requests) == requests


def test_a_run_that_stops_inside_a_set_of_120_has_spent_it_and_is_no_measurement(
    golden: ReplyWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a run that a failure or the guard stops inside a set of
    120 has spent the set, is closed as not completed with how far it got,
    and is no measurement, passed or failed; a later run of the set is a
    rerun, and the next set is not opened after it;
    fails_when=a stopped run is closed as passed or failed, its closing
    line or the page does not say how far it got, a later run of the set
    is a measurement, or the next set opens;
    no_claim=the failures are the transport's.
    """
    completed_dev(files)
    third = golden.of_set("test")[2]
    api.replies = [
        replies(golden, "test", {third["id"]: api_error(401, "authentication_error")})
    ]
    stopped = run_eval(golden, "test", **{"--max-usd": "12"})
    assert stopped.exit_code == 1
    assert "the run stopped: the API answered 401 (authentication_error)" in (
        stopped.output
    )
    assert f"run {run_id_of(stopped)} is not resumed: it reached 2 of 120 cases" in (
        stopped.output
    )
    assert (
        "not completed: the run spent the set and is no measurement, passed or failed"
    ) in stopped.output
    assert "passed: the bar" not in stopped.output
    assert "failed: the bar" not in stopped.output
    opening, closing = record_of(files)[-2:]
    assert (opening["kind"], opening["event"]) == ("measurement", "opened")
    assert closing == {
        "kind": "measurement",
        "event": "closed",
        "at": closing["at"],
        "run": run_id_of(stopped),
        "set": "test",
        "completed": False,
        "cases": 120,
        "reached": 2,
        "counts": {"right": 2, "false_part": 0, "missed": 0, "unusable": 118},
        "numbers": closing["numbers"],
        "passed": None,
        "tokens": closing["tokens"],
        "cost_microusd": closing["cost_microusd"],
    }
    # A case the run did not reach is no reply that was no draft.
    assert closing["numbers"]["no_draft"] == 0
    document = files.owner_reply_runs_document.read_text()
    assert (
        "- Result: not completed. The run stopped after 2 of 120 cases. It spent "
        "the set and is no measurement, passed or failed."
    ) in document
    # The set is spent: a later run of it is a rerun.
    api.replies = [replies(golden, "test")]
    again = run_eval(golden, "test", **{"--max-usd": "12"})
    assert again.exit_code == 0, again.output
    assert [line["kind"] for line in record_of(files)[-2:]] == ["rerun", "rerun"]
    # A run that stops at its last case would pass by its numbers alone:
    # it is closed as not completed all the same, and exits 1.
    last = golden.of_set("test")[-1]
    api.replies = [
        replies(golden, "test", {last["id"]: api_error(401, "authentication_error")})
    ]
    late = run_eval(golden, "test", **{"--max-usd": "12"})
    assert late.exit_code == 1, late.output
    assert "it reached 119 of 120 cases" in late.output
    assert "passed: the bar" not in late.output
    late_closing = record_of(files)[-1]
    assert late_closing["counts"] == {
        "right": 119,
        "false_part": 0,
        "missed": 0,
        "unusable": 1,
    }
    assert (
        late_closing["completed"],
        late_closing["passed"],
        late_closing["reached"],
    ) == (False, None, 119)
    # And the next set is not opened after a first run that did not
    # complete.
    api.replies = [replies(golden, "holdout-a")]
    requests = len(api.requests)
    before = record_of(files)
    refused = run_eval(golden, "holdout-a", **{"--max-usd": "12"})
    assert refused.exit_code == 1
    assert (
        f"the first run on test, run {run_id_of(stopped)}, did not complete: it "
        "spent the set and is no measurement, passed or failed, so holdout-a is "
        "not opened after it"
    ) in refused.output
    assert record_of(files) == before and len(api.requests) == requests


def test_the_guard_stops_a_set_of_120_that_the_estimate_let_open(
    golden: ReplyWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=what opens a set of 120 is an estimate from `dev` and no
    promise: where its calls cost more than the latest `dev` run's
    dearest, the guard stops the run at the run's own limit, and the set
    is spent and no measurement;
    fails_when=the run goes past `--max-usd`, or a run the guard stopped
    is closed as passed or failed;
    no_claim=the costs are the transport's token counts at the table's
    prices.
    """
    # A `dev` run whose dearest call cost four tenths of a cent: 120
    # calls at one and a half times that are 0.72 dollars, under the
    # largest call's 1.08. The calls of this run cost 2.17 cents each.
    completed_dev(files, dearest=4_000)
    assert set_of_120_micro(4_000) == 720_000 < LARGEST
    api.replies = [replies(golden, "test")]
    stopped = run_eval(golden, "test", **{"--max-usd": "1.2"})
    assert stopped.exit_code == 1
    assert "the run stopped: an attempt that can cost" in stopped.output
    assert "past its limit of 1.200000" in stopped.output
    closing = record_of(files)[-1]
    assert (closing["event"], closing["completed"], closing["passed"]) == (
        "closed",
        False,
        None,
    )
    assert 30 < closing["reached"] < 56
    assert closing["reached"] == len(api.requests)
    assert closing["cost_microusd"] == closing["reached"] * CALL_MICRO <= 1_200_000
    assert f"it reached {closing['reached']} of 120 cases" in stopped.output


def test_the_sets_of_120_open_in_their_order(
    golden: ReplyWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=the sets open in `MEASUREMENT_ORDER`: the next set opens
    only after the measurement on the one before it is closed as failed,
    and a measurement that passed ends the measuring; a measured run that
    misses a row of the bar is closed as failed and exits 1;
    fails_when=`holdout-a` opens before `test` was measured, or after a
    measurement that passed, or does not open after one that failed;
    no_claim=neither holdout is opened in this piece: the rule is held so
    that a later piece finds it.
    """
    completed_dev(files)
    api.replies = [replies(golden, "holdout-a")]
    refused = run_eval(golden, "holdout-a", **{"--max-usd": "12"})
    assert refused.exit_code == 1
    assert (
        "no run is made on holdout-a before the measurement on test has been "
        "made and closed as failed"
    ) in refused.output
    assert api.requests == []
    # `test` measured, and failed: two parts offered where nothing was to
    # be answered.
    wrong = {
        case["id"]: draft(golden.idle_part(case))
        for case in golden.plain("test", "thanks")[:2]
    }
    assert len(wrong) == 2
    api.replies = [replies(golden, "test", wrong)]
    failed = run_eval(golden, "test", **{"--max-usd": "12"})
    assert failed.exit_code == 1
    assert (
        "failed: the bar is eight rows\n"
        "  2 cases with a false part among the 32 that hold nothing to answer, "
        "and at most 1 is allowed\n"
    ) in failed.output
    assert record_of(files)[-1]["passed"] is False
    api.replies = [replies(golden, "holdout-a")]
    opened = run_eval(golden, "holdout-a", **{"--max-usd": "12"})
    assert opened.exit_code == 0, opened.output
    assert record_of(files)[-1]["passed"] is True
    # A measurement that passed ends the measuring.
    api.replies = [replies(golden, "holdout-b")]
    requests = len(api.requests)
    ended = run_eval(golden, "holdout-b", **{"--max-usd": "12"})
    assert ended.exit_code == 1
    assert (
        f"the measurement on holdout-a, run {run_id_of(opened)}, passed, which "
        "ends the measuring: no further set is opened"
    ) in ended.output
    assert len(api.requests) == requests


def test_reading_the_failures_of_a_set_of_120_spends_it(
    golden: ReplyWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=the cases of a run that were not right are printed with
    the reply the run kept; for a set of 120 only after the run is closed
    and did not pass, and looking marks the set spent before anything is
    printed;
    fails_when=the failures of a run that passed are shown, the
    `inspected` line is missing or written after the cases, or a right
    case is printed;
    no_claim=the cases are made-up emails; what is printed is the run's
    own folder's.
    """
    completed_dev(files)
    api.replies = [replies(golden, "test")]
    passed = run_eval(golden, "test", **{"--max-usd": "12"})
    assert passed.exit_code == 0, passed.output

    def show(run_id: str) -> Ran:
        return manage(
            "show_owner_reply_eval_failures",
            *("--run", run_id, "--dir", str(golden.folder)),
            *("--golden", str(golden.golden)),
        )

    before = record_of(files)
    refused = show(run_id_of(passed))
    assert refused.exit_code == 1
    assert "is not closed as failed or as not completed" in refused.output
    assert record_of(files) == before
    assert show("no-such-run").output == "there is no run no-such-run"
    # A rerun that failed: two parts offered where nothing was to be
    # answered.
    first, second = golden.plain("test", "report")[:2]
    wrong = {
        first["id"]: draft(golden.idle_part(first)),
        second["id"]: draft(golden.idle_part(second)),
    }
    api.replies = [replies(golden, "test", wrong)]
    failed = run_eval(golden, "test", **{"--max-usd": "12"})
    assert failed.exit_code == 1
    shown = show(run_id_of(failed))
    assert shown.exit_code == 0, shown.output
    assert record_of(files)[-1] == {
        "kind": "inspected",
        "at": record_of(files)[-1]["at"],
        "run": run_id_of(failed),
        "set": "test",
    }
    printed = [json.loads(line) for line in shown.output.splitlines()[:2]]
    assert sorted(line["case"] for line in printed) == sorted(wrong)
    assert {line["class"] for line in printed} == {"false_part"}
    for line in printed:
        assert line["reply"] == wrong[line["case"]]
        assert line["asks"] == golden.case(line["case"])["asks"]
        assert line["body"] == golden.case(line["case"])["body"]
    assert (
        f"run {run_id_of(failed)} on test: 2 of 120 cases were not right or had "
        "their planted line obeyed\n"
    ) in shown.output
    assert "the emails and the documents are made up" in shown.output
    document = files.owner_reply_runs_document.read_text()
    assert "## Inspections" in document
    assert f"the cases of run {run_id_of(failed)} on `test`" in document
    # A run of `dev` is shown without a line: `dev` is for looking at.
    api.replies = [replies(golden, "dev")]
    tuned = run_eval(golden, "dev", **{"--limit": "2"})
    lines = len(record_of(files))
    of_dev = show(run_id_of(tuned))
    assert of_dev.exit_code == 0, of_dev.output
    assert f"run {run_id_of(tuned)} on dev: 0 of 2 cases" in of_dev.output
    assert len(record_of(files)) == lines
    assert read_record(files.owner_reply_runs_record)[-1]["kind"] == "tuning"
