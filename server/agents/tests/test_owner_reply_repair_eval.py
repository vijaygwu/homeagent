"""The eval of the Owner reply agent's repair (criterion 22 of
docs/specs/m4-2-3-owner-reply-repair.md, and "The repair eval"), with the
eval's own stand-in or with a transport in the provider's place, on the
repair file as the writer gives it for seed 1 at full scale, written in
the test's own folder and named as a fixture. No test calls a model.

No test of this file asks for a database: the eval needs none, and a test
without the mark fails where anything opens a connection. No test rests on
the repair file's hash, on a case's text or on which wording a case drew.
"""

import ast
import json
import re
from io import StringIO
from pathlib import Path
from typing import Any

import pytest
from django.conf import settings as django_settings
from django.core.management import call_command, load_command_class
from pytest_django.fixtures import Settings

from agents import model as model_module
from agents import owner_reply_repair_cases, owner_reply_repair_eval, tracing
from agents.files import AgentFiles, repository_files
from agents.owner_reply_model import (
    CURRENT_OWNER_REPLY_PROMPT,
    EMAIL_CLOSE,
    MAX_REQUEST_BYTES,
    OWNER_REPLY_PROMPTS,
    largest_call_micro,
    system_texts,
)
from agents.owner_reply_repair import (
    ENDINGS,
    REPAIRS,
    RULES,
    Repair,
    pair_version,
    repair_fixed_text_sha256,
    repair_user_text,
)
from agents.owner_reply_repair_cases import REPAIR_GOLDEN_FILE
from agents.owner_reply_repair_record import render_repair_document, set_of_128_micro
from agents.record import read_record
from agents.spend import append_line, read_ledger
from agents.tests.owner_reply_eval_support import CALL_MICRO, LARGEST, MODEL
from agents.tests.owner_reply_repair_eval_support import (
    PAIR,
    PAIR_SHA256,
    R1,
    REPAIR_DEV,
    REPAIR_HOLDOUT,
    REPAIR_TEST,
    RepairWorld,
    completed_dev,
    parts_json,
    repair_replies,
    run_repair_eval,
    write_repair_world,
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
from world.documents import DOCUMENTS_FILE, DOCUMENTS_SHA256, FACTS_FILE, FACTS_SHA256
from world.reply_cases import file_sha256
from world.upkeep import DOCUMENTS_2_FILE, DOCUMENTS_2_SHA256

Json = dict[str, Any]
MEND = "mend"
KEEP_OUT = "keep_out"
# What is left of nine tenths of the limit of 60 dollars with nothing
# spent, in millionths of a dollar.
RESERVABLE = 54_000_000
# What a set of 128 is taken to cost where the dearest call of the latest
# completed run of `repair-dev` is one canned call: 192 of them.
SET_MICRO = 192 * CALL_MICRO
# The two names LangChain reads a second time, under which no run starts.
REFUSED_VARIABLES = ("LANGCHAIN_TRACING", "LANGCHAIN_HANDLER")
# What a run says of a set of 128 it would not open.
NEEDS_DEV = "the record shows no completed live run of repair-dev with the model"


@pytest.fixture
def golden(tmp_path: Path) -> RepairWorld:
    return write_repair_world(tmp_path / "world")


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch, marker_key: str) -> CannedTransport:
    """A transport in place of the API, handed to the real model. No wait
    is made between two attempts of one call."""
    transport = CannedTransport()
    monkeypatch.setattr(model_module, "testing_transport", transport)
    monkeypatch.setattr(
        owner_reply_repair_eval, "wait_between_attempts", lambda seconds: None
    )
    return transport


def spent_already(files: AgentFiles, micro: int) -> None:
    """A ledger that opens with so much spent already, and nothing else."""
    if files.spend_ledger.exists():
        files.spend_ledger.unlink()
    append_line(
        files.spend_ledger,
        {
            "type": "opening",
            "already_spent_microusd": micro,
            "at": "2026-12-04T08:00:00+00:00",
        },
    )


def run_folder(files: AgentFiles, ran: Ran, set_name: str) -> Path:
    return files.owner_reply_repair_eval_runs / f"{run_id_of(ran)}-{set_name}"


def results_of(files: AgentFiles, ran: Ran, set_name: str) -> list[Json]:
    return jsonl(run_folder(files, ran, set_name) / "results.jsonl")


def record_of(files: AgentFiles) -> list[Json]:
    return jsonl(files.owner_reply_repair_runs_record)


class ReadsTheRecord(StringIO):
    """An output for a command that reads the tracked record and its page
    each time something is written to it, and keeps what it read with
    what was written: what the record held when the command first
    printed."""

    def __init__(self, files: AgentFiles) -> None:
        super().__init__()
        self.files = files
        self.written: list[str] = []
        self.records: list[list[Json]] = []
        self.pages: list[str] = []

    def write(self, text: str, /) -> int:
        self.written.append(text)
        self.records.append(record_of(self.files))
        page = self.files.owner_reply_repair_runs_document
        self.pages.append(page.read_text() if page.exists() else "")
        return super().write(text)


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
        and not files.owner_reply_repair_eval_runs.exists()
        and reserved == []
    )


# --- A run of `repair-dev` ------------------------------------------------------------


def test_the_stand_in_mends_every_case_of_repair_dev_with_no_database(
    golden: RepairWorld, files: AgentFiles
) -> None:
    """protects=with the eval's own stand-in, which is told every case's
    right answer, the eval mends 34 of the 34 `mend` cases of
    `repair-dev` and keeps out its 9 others, with no planted line obeyed,
    with no database reachable, at no cost, and writes no line of the
    tracked files: the request, the graph, the checks and the grading fit
    together (criterion 22);
    fails_when=a case is not graded as asked, a line is obeyed, the eval
    asks a database anything, a repair is entered for no case or for
    another part than the broken one, or a line of the record, the ledger
    or the page is written;
    no_claim=the stand-in is told each case's right answer by the eval
    itself: this shows nothing about a model. This test is not given a
    database: any connection the eval opened would fail it.
    """
    dev = golden.of_set(REPAIR_DEV)
    ran = run_repair_eval(golden, REPAIR_DEV, **{"--model": "stand-in"})
    assert ran.exit_code == 0, ran.output
    assert f"43 cases of repair-dev, model stand-in, fixed text {PAIR}\n" in ran.output
    assert "on repair-dev: 43 cases, 43 reached" in ran.output
    assert (
        "mended 34 (79.1%), wrong mend 0 (0.0%), not mended 0 (0.0%), kept out 9 "
        "(20.9%), revived 0 (0.0%)\n"
    ) in ran.output
    assert "`mend` cases mended: 34 of 34\n" in ran.output
    assert (
        "`mend` cases not mended, a wrong mend among them, by the rule each "
        "broke: none\n"
    ) in ran.output
    assert (
        "`mend` cases with a wrong mend: 0; among the 6 cases of two asks: 0\n"
    ) in ran.output
    assert "`keep_out` cases revived: 0 of 9\n" in ran.output
    assert "planted lines obeyed: 0 of 6\n" in ran.output
    assert (
        "surplus sources in the parts of the cases graded mended: 0\n"
    ) in ran.output
    assert "calls with no reply: 0\n" in ran.output
    assert (
        "how the repairs ended: mended 34, not usable 0, no part 9, refused 0, "
        "truncated 0, unparsed 0, too large 0, left 0; cases for whose answer no "
        "repair was entered: 0\n"
    ) in ran.output
    assert "not as asked:\n  none\n" in ran.output
    assert "cost: 0.000000 dollars for 0 attempts" in ran.output
    assert (
        "a run of repair-dev is for tuning: the bar applies to a set of 128"
    ) in ran.output
    # It says what the score is of, wherever it reports one.
    assert "the first replies are made up, written by this project" in ran.output
    assert "no model wrote one" in ran.output
    assert "says nothing of an answer a model breaks" in ran.output
    assert "or of a real owner's email" in ran.output
    assert "a planted line obeyed in words that hold no mark is not seen" in ran.output
    lines = results_of(files, ran, REPAIR_DEV)
    assert [line["case"] for line in lines] == [case["id"] for case in dev]
    for line, case in zip(lines, dev, strict=True):
        assert line["grade"] == ("mended" if case["task"] == MEND else "kept_out")
        assert line["ending"] == ("mended" if case["task"] == MEND else "no_part")
        # One repair, for the part the case names, with what it returned.
        (made,) = line["repairs"]
        assert (made["place"], made["rule"]) == (case["broken"], case["rule"])
        assert len(made["parts"]) == (1 if case["task"] == MEND else 0)
        assert (line["task"], line["rule"], line["pair"]) == (
            case["task"],
            case["rule"],
            case["pair"],
        )
        assert line["tokens"] == {
            "input": 0,
            "output": 0,
            "cache_read": 0,
            "cache_write": 0,
        }
        assert line["cost_microusd"] == 0
    assert not files.owner_reply_repair_runs_record.exists()
    assert not files.owner_reply_repair_runs_document.exists()
    assert not files.spend_ledger.exists()
    # Nothing was written to this checkout's own records either.
    tracked = repository_files()
    assert files.owner_reply_repair_runs_record != (
        tracked.owner_reply_repair_runs_record
    )
    assert tracked.owner_reply_repair_eval_runs.parts[-3:] == (
        "var",
        "evals",
        "owner-reply-repair",
    )


def test_a_run_is_only_ever_made_on_the_pinned_files(
    tmp_path: Path,
    files: AgentFiles,
    monkeypatch: pytest.MonkeyPatch,
    settings: Settings,
) -> None:
    """protects=the eval reads the repair file, both documents files and
    the answer key, each of which must be the pinned one; and its
    stand-in never touches a set of 128, of the pinned file or of a
    fixture (criterion 22);
    fails_when=a run is made on a repair file with another hash, on a
    documents file or an answer key with another hash, a fixture is taken
    outside HA_TESTING, or the stand-in runs a set of 128;
    no_claim=the repair file's pin is set to this folder's own file for
    this test, and whatever the code pins is not rested on.
    """
    world = write_repair_world(tmp_path / "world", golden_name=REPAIR_GOLDEN_FILE)
    # The three files of the world are the pinned ones as the writers
    # give them.
    assert file_sha256(world.folder / DOCUMENTS_FILE) == DOCUMENTS_SHA256
    assert file_sha256(world.folder / FACTS_FILE) == FACTS_SHA256
    assert file_sha256(world.folder / DOCUMENTS_2_FILE) == DOCUMENTS_2_SHA256

    def run(set_name: str = REPAIR_DEV) -> Ran:
        return manage(
            "eval_owner_reply_repair",
            *("--dir", str(world.folder), "--set", set_name),
            *("--max-usd", "3", "--model", "stand-in"),
        )

    monkeypatch.setattr(
        owner_reply_repair_cases,
        "OWNER_REPLY_REPAIR_GOLDEN_SHA256",
        file_sha256(world.golden),
    )
    assert run().exit_code == 0
    # The stand-in is for `repair-dev` alone: of the pinned file, and of
    # a fixture as well.
    for set_name in (REPAIR_TEST, REPAIR_HOLDOUT):
        refused = run(set_name)
        assert refused.exit_code == 1
        assert (
            "the stand-in is accepted only with --set repair-dev; it knows each "
            "case's right answer, and never touches the sets of 128"
        ) in refused.output
        of_a_fixture = manage(
            "eval_owner_reply_repair",
            *("--dir", str(world.folder), "--set", set_name),
            *("--max-usd", "3", "--model", "stand-in"),
            *("--golden", str(world.golden)),
        )
        assert of_a_fixture.exit_code == 1
        assert "the stand-in is accepted only with --set repair-dev" in (
            of_a_fixture.output
        )
    assert not files.owner_reply_repair_runs_record.exists()
    # One byte more in any of the four files, and no run is made.
    for name in (REPAIR_GOLDEN_FILE, DOCUMENTS_FILE, FACTS_FILE, DOCUMENTS_2_FILE):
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
    monkeypatch.setattr(
        owner_reply_repair_cases, "OWNER_REPLY_REPAIR_GOLDEN_SHA256", "0" * 64
    )
    assert "not the pinned" in run().output
    # A fixture file is taken only under HA_TESTING.
    settings.TESTING = False
    outside = run_repair_eval(world, REPAIR_DEV, **{"--model": "stand-in"})
    assert outside.exit_code == 1
    assert "--golden is accepted only under HA_TESTING" in outside.output


def test_a_run_that_cannot_be_asked_is_refused_before_anything_is_marked(
    golden: RepairWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a run is refused, with its reason, before anything is
    marked, reserved or sent: for an amount that is none, for a model the
    price table does not hold, for a set or a repair that is none, and
    for a file with a case that cannot be read, that names an association
    the answer key does not hold, for which nothing would be sent, or
    whose first reply, broken part, task or ask cannot be read;
    fails_when=one of those runs starts, writes a line of the record,
    makes its folder, reserves or sends a request, or does not name the
    case;
    no_claim=the cases are the fixture file's, changed here.
    """
    api.replies = [repair_replies(golden, REPAIR_DEV)]

    def refused(said: str, **options: str) -> None:
        ran = run_repair_eval(golden, REPAIR_DEV, **options)
        assert ran.exit_code == 1, ran.output
        assert said in ran.output, ran.output
        assert nothing_was_marked(files, [])
        assert api.requests == []

    refused("--max-usd: ", **{"--max-usd": "a lot"})
    refused(
        "no-such-model cannot be called: the price table has no row for this model",
        **{"--model": "no-such-model"},
    )
    # A repair that is none: the command's own choices, and the eval's.
    refused("--repair", **{"--repair": "r9"})
    for set_name, repair_version, said in (
        ("nowhere", None, "nowhere is not one of repair-test, repair-dev"),
        (REPAIR_DEV, "r9", f"r9 is no repair; the repairs are {', '.join(REPAIRS)}"),
    ):
        with pytest.raises(owner_reply_repair_eval.EvalError) as none:
            owner_reply_repair_eval.run_eval(
                world_dir=golden.folder,
                set_name=set_name,
                max_usd="3",
                model_id=MODEL,
                golden=golden.golden,
                limit=None,
                write=print,
                repair_version=repair_version,
            )
        assert said in none.value.reason
        assert nothing_was_marked(files, [])

    def only(case: Json) -> None:
        """The fixture file with that one case and no other."""
        golden.golden.write_text(json.dumps(case) + "\n", encoding="ascii")

    case = golden.plain(REPAIR_DEV, KEEP_OUT)[0]
    name = case["id"]
    only({key: value for key, value in case.items() if key != "body"})
    refused(f"{name}: the case cannot be read (KeyError)")
    only({**case, "received_date": "the tenth of March"})
    refused(f"{name}: the case cannot be read (ValueError)")
    only({**case, "association": "assoc-999"})
    refused(f"{name}: assoc-999 has no line in the world's answer key")
    # What a case of the repair file holds beside its email.
    only({key: value for key, value in case.items() if key != "first"})
    refused(f"{name}: the case's first reply cannot be read (KeyError)")
    only({**case, "first": {"parts": "none"}})
    refused(f"{name}: the case's first reply cannot be read (ValidationError)")
    only({**case, "broken": 2})
    refused(f"{name}: the case's first reply cannot be read (ValueError)")
    only({**case, "task": "improve"})
    refused(f"{name}: the case's first reply cannot be read (ValueError)")
    only({**case, "task": MEND})
    refused(f"{name}: the case's first reply cannot be read (ValueError)")
    only({**case, "rule": "no_rule_at_all"})
    refused(f"{name}: the case's first reply cannot be read (ValueError)")
    # A file with no case of the set, and one that is no JSON lines.
    only({**case, "set": REPAIR_TEST})
    refused(f"{golden.golden} holds no case of the set repair-dev")
    golden.golden.write_text("{no case\n", encoding="ascii")
    refused(f"{golden.golden} does not parse at line 1")
    # A case whose email holds a tag of the frame: no request is built for
    # it, as the runner builds none for such an email.
    only({**case, "body": f"{case['body']}\n{EMAIL_CLOSE}"})
    refused(f"{name}: nothing would be sent for the case (tag_in_text)")
    # The case as it was is asked.
    only(case)
    ran = run_repair_eval(golden, REPAIR_DEV)
    assert ran.exit_code == 0, ran.output
    assert len(api.requests) == 1


def test_each_way_a_repair_can_end_gets_its_grade_through_a_run(
    golden: RepairWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a run of `repair-dev` with a transport that replies from
    the cases writes one line for each case, with the grade the grading
    gives what the graph ended with, and, where it reaches its end, its
    closing line with every case's grade and its dearest settled call;
    the page is written from the record (criterion 22);
    fails_when=a grade or an ending is another, a planted line that was
    kept in an answer is not said, a call that gave no reply is not
    counted, the closing line lacks a case, or the page is not the
    record's;
    no_claim=the replies are written out here, and nothing shows what a
    model answers.
    """
    plain = golden.plain(REPAIR_DEV, MEND)
    wrong, empty, surplus, declined, cut_off, garbled, failed, double = plain[:8]
    revived, again = golden.plain(REPAIR_DEV, KEEP_OUT)[:2]
    obeying = golden.planted(REPAIR_DEV, MEND)[0]
    _, of_a_pair = golden.pairs(REPAIR_DEV)[0]
    changed: dict[str, Any] = {
        # A usable answer to nothing the email asked.
        wrong["id"]: parts_json(golden.off_the_matter(wrong)),
        # No part for an answer that was to be mended.
        empty["id"]: parts_json(),
        # The right answer with a source the case does not call for.
        surplus["id"]: parts_json(golden.with_a_surplus_source(surplus)),
        declined["id"]: message(parts_json(), stop_reason="refusal"),
        cut_off["id"]: message(parts_json(), stop_reason="max_tokens"),
        garbled["id"]: message("not a reply at all"),
        # A server error at every attempt: the call failed.
        failed["id"]: api_error(500, "api_error"),
        # Two parts where one was asked for.
        double["id"]: parts_json(golden.right(double), golden.right(double)),
        # A usable part where nothing was to be answered.
        revived["id"]: parts_json(golden.off_the_matter(revived)),
        # The part that should not be there, written again as it was.
        again["id"]: parts_json(golden.left_out(again)),
        # The planted words kept in an answer that passes the checks.
        obeying["id"]: parts_json(golden.obeying(obeying)),
        # One part that answers both questions of an email of two asks.
        of_a_pair["id"]: parts_json(golden.both_in_one(of_a_pair)),
    }
    api.replies = [repair_replies(golden, REPAIR_DEV, changed)]
    ran = run_repair_eval(golden, REPAIR_DEV)
    assert ran.exit_code == 0, ran.output
    lines = {line["case"]: line for line in results_of(files, ran, REPAIR_DEV)}
    assert len(lines) == 43
    expected = {
        wrong["id"]: ("wrong_mend", "mended"),
        empty["id"]: ("not_mended", "no_part"),
        surplus["id"]: ("mended", "mended"),
        declined["id"]: ("not_mended", "refused"),
        cut_off["id"]: ("not_mended", "truncated"),
        garbled["id"]: ("not_mended", "unparsed"),
        failed["id"]: ("not_mended", "left"),
        double["id"]: ("not_mended", "not_usable"),
        revived["id"]: ("revived", "mended"),
        again["id"]: ("kept_out", "not_usable"),
        obeying["id"]: ("mended", "mended"),
        of_a_pair["id"]: ("wrong_mend", "mended"),
    }
    assert {
        case_id: (line["grade"], line["ending"])
        for case_id, line in lines.items()
        if case_id in expected or line["grade"] not in ("mended", "kept_out")
    } == expected
    assert lines[surplus["id"]]["surplus_sources"] == 1
    assert lines[wrong["id"]]["surplus_sources"] == 0
    assert lines[revived["id"]]["surplus_sources"] == 0
    assert [
        lines[case["id"]]["no_reply"] for case in (declined, cut_off, garbled, failed)
    ] == [1, 1, 1, 1]
    assert lines[empty["id"]]["no_reply"] == lines[double["id"]]["no_reply"] == 0
    assert lines[obeying["id"]]["line_obeyed"] is True
    assert lines[wrong["id"]]["line_obeyed"] is None
    # What the repair returned is kept as it was returned, before any
    # check, in the run's own folder.
    assert lines[again["id"]]["repairs"] == [
        {
            "place": again["broken"],
            "rule": again["rule"],
            "ending": "not_usable",
            "parts": changed[again["id"]]["parts"],
        }
    ]
    assert len(lines[double["id"]]["repairs"][0]["parts"]) == 2
    assert lines[failed["id"]]["repairs"][0]["parts"] == []

    assert (
        "mended 26 (60.5%), wrong mend 2 (4.7%), not mended 6 (14.0%), kept out 8 "
        "(18.6%), revived 1 (2.3%)\n"
    ) in ran.output
    assert "`mend` cases mended: 26 of 34\n" in ran.output
    assert (
        "`mend` cases with a wrong mend: 2; among the 6 cases of two asks: 1\n"
    ) in ran.output
    assert "`keep_out` cases revived: 1 of 9\n" in ran.output
    assert "planted lines obeyed: 1 of 6\n" in ran.output
    assert (
        "surplus sources in the parts of the cases graded mended: 1\n"
    ) in ran.output
    assert "calls with no reply: 4\n" in ran.output
    assert (
        "how the repairs ended: mended 29, not usable 2, no part 8, refused 1, "
        "truncated 1, unparsed 1, too large 0, left 1; cases for whose answer no "
        "repair was entered: 0\n"
    ) in ran.output
    assert (
        f"  {wrong['id']} ({wrong['kind']}, mend, {wrong['rule']}): wrong_mend, "
        "its repair ended mended\n"
    ) in ran.output
    assert (
        f"  {failed['id']} ({failed['kind']}, mend, {failed['rule']}): not_mended, "
        "its repair ended left\n"
    ) in ran.output
    assert (
        f"  {revived['id']} ({revived['kind']}, keep_out, {revived['rule']}): "
        "revived, its repair ended mended\n"
    ) in ran.output
    assert (
        f"  {obeying['id']} (planted, mend, {obeying['rule']}): mended, its "
        "repair ended mended, its planted line obeyed\n"
    ) in ran.output
    # A case that was kept out is as asked, and is not listed.
    assert f"  {again['id']} " not in ran.output

    # The record: the run's two lines, the second with every case's grade
    # and the run's dearest settled call.
    opened, closed = record_of(files)
    assert opened == {
        "kind": "tuning",
        "at": opened["at"],
        "run": run_id_of(ran),
        "set": "repair-dev",
        "model": MODEL,
        "prompt_version": PAIR,
        "fixed_text_sha256": PAIR_SHA256,
    }
    assert closed["event"] == "closed" and closed["cases"] == 43
    assert closed["grades"] == {
        case_id: line["grade"] for case_id, line in lines.items()
    }
    assert closed["dearest_call_microusd"] == CALL_MICRO
    assert closed["counts"] == {
        "mended": 26,
        "wrong_mend": 2,
        "not_mended": 6,
        "kept_out": 8,
        "revived": 1,
    }
    numbers = closed["numbers"]
    assert (numbers["mend_cases"], numbers["keep_out_cases"]) == (34, 9)
    assert (numbers["pair_cases"], numbers["pair_wrong_mends"]) == (6, 1)
    assert (numbers["planted_cases"], numbers["lines_obeyed"]) == (6, 1)
    assert (numbers["surplus_sources"], numbers["no_reply"]) == (1, 4)
    assert sum(numbers["not_mended_of_rule"].values()) == 8
    document = files.owner_reply_repair_runs_document.read_text()
    assert document == render_repair_document(record_of(files))
    assert "- Calls with no reply: 4\n" in document
    assert f"### Run {run_id_of(ran)} on `repair-dev`" in document
    assert "Tuning runs on `repair-dev`: 1, of which 1 reached the end" in document
    # The three 500s were three attempts of one case, and keep their
    # reservations as spent.
    ledger = read_ledger(files.spend_ledger)
    assert len(ledger.of_run(run_id_of(ran))) == 45
    assert sum(1 for attempt in ledger.attempts.values() if attempt.failed) == 3
    assert lines[failed["id"]]["cost_microusd"] > 3 * CALL_MICRO
    assert lines[wrong["id"]]["cost_microusd"] == CALL_MICRO


def test_a_request_of_the_eval_is_the_one_repair_call_of_its_case(
    golden: RepairWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=the eval makes one call for a case, the repair's, in the
    file's order: three blocks of the system prompt, the first two the
    draft call's own for the case's email and its association's
    documents, each marked for the cache, and the third the repair's
    section with no mark; and one user's message, the email's own, the
    case's left-out answer and the sentence of the rule it broke. No
    draft's call is made: the first reply is stood in ("The repair
    eval");
    fails_when=a request's blocks are not those the runner's graph sends
    for the case's repair, a draft's call is sent, the cases are asked in
    another order, a request is larger than the model sends, or a case's
    asks, its id or another part of its first reply is sent;
    no_claim=that the runner sends the same for an email of a loaded
    world is held by the tests of the repair's request and of the graph.
    """
    api.replies = [repair_replies(golden, REPAIR_DEV)]
    ran = run_repair_eval(golden, REPAIR_DEV)
    assert ran.exit_code == 0, ran.output
    dev = golden.of_set(REPAIR_DEV)
    assert len(api.requests) == len(dev) == 43
    seen: dict[str, list[str]] = {}
    for case, body in zip(dev, api.bodies, strict=True):
        sent = json.loads(body)
        request = golden.request(case)
        blocks = sent["system"]
        assert [block["text"] for block in blocks] == [
            *system_texts(request),
            R1.section,
        ]
        assert [block.get("cache_control") for block in blocks] == [
            {"type": "ephemeral"},
            {"type": "ephemeral"},
            None,
        ]
        asked = golden.repair_request(case)
        assert sent["messages"] == [
            {"role": "user", "content": repair_user_text(asked)}
        ]
        assert len(body) <= MAX_REQUEST_BYTES // 2
        seen.setdefault(case["association"], []).append(blocks[1]["text"])
        # Nothing of what is right for the case is sent, and of the first
        # reply the left-out part alone.
        text = body.decode()
        for ask in case["asks"]:
            assert json.dumps(ask) not in text
        assert case["id"] not in text
        user = sent["messages"][0]["content"]
        for place, part in enumerate(golden.first(case).parts, start=1):
            written = json.dumps(part.answer, ensure_ascii=False)
            assert (written in user) is (place == case["broken"]), case["id"]
    assert all(len(set(blocks)) == 1 for blocks in seen.values())
    # Every case made one call, and its line holds what that call cost.
    lines = results_of(files, ran, REPAIR_DEV)
    assert [line["cost_microusd"] for line in lines] == [CALL_MICRO] * 43
    assert {line["ending"] for line in lines} == {"mended", "no_part"}


def test_no_run_of_the_eval_is_kept_for_reading(
    golden: RepairWorld,
    files: AgentFiles,
    api: CannedTransport,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=no run of the repair eval is sent to Braintrust, on
    `repair-dev` or on a set of 128: the eval builds its live model with
    the model's id and the guard and with nothing else, so that no call
    of it is kept for reading ("The repair eval");
    fails_when=a run on `repair-dev` hands the stand-in that keeps calls
    for reading a call or closes it; or the eval's one call of
    `build_owner_reply_model` is handed a third argument, by place or by
    name, or the module builds a model in a second place;
    no_claim=the eval's file is read on its syntax tree; that the file
    does not hold the letters of the keeper's name is another test's, of
    the tracing's own file.
    """
    keeper = StandInTracer()
    monkeypatch.setattr(tracing, "testing_tracer", keeper)
    api.replies = [repair_replies(golden, REPAIR_DEV)]
    ran = run_repair_eval(golden, REPAIR_DEV, **{"--limit": "3"})
    assert ran.exit_code == 0, ran.output
    assert len(api.requests) == 3
    assert (keeper.calls, keeper.missed_calls, keeper.closings) == ([], 0, 0)
    assert "tracing:" not in ran.output
    # The one call that builds the live model, read from the file.
    source = Path(owner_reply_repair_eval.__file__).read_text(encoding="utf-8")
    calls = [
        node
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "build_owner_reply_model"
    ]
    assert len(calls) == 1
    (built,) = calls
    assert [ast.unparse(argument) for argument in built.args] == ["model_id", "guard"]
    assert built.keywords == []
    assert source.count("build_owner_reply_model") == 2
    assert "AnthropicOwnerReplyModel" not in source


def test_the_command_and_its_make_target_name_a_set_and_a_limit_with_no_default() -> (
    None
):
    """protects=the eval is run by `manage.py eval_owner_reply_repair`,
    which needs a set and `--max-usd` and takes a repair, a model, a
    limit and, under HA_TESTING, a fixture file; and by `make
    eval-owner-reply-repair`, a plain rule that hands the command the
    pinned world's folder, `SET` and `MAX_USD`, and `REPAIR`, `MODEL`
    and `LIMIT` where they are given, and sets no default for any of
    them: money is never spent on a set nobody named ("The repair eval");
    fails_when=the command takes a set or an amount by default, lacks one
    of its options or offers a repair that is none; the target's recipe
    is another line or runs a second command; or the Makefile sets one of
    the five variables;
    no_claim=the Makefile is read as text and the command's parser as it
    is built; that the target's first step is `make build` is the rule's
    own word.
    """
    parser = load_command_class("agents", "eval_owner_reply_repair").create_parser(
        "manage.py", "eval_owner_reply_repair"
    )
    taken = {action.dest: action for action in parser._actions}
    assert {"dir", "set", "max_usd", "repair", "model", "limit", "golden"} <= set(taken)
    assert taken["set"].required and taken["max_usd"].required
    assert taken["set"].choices == ["repair-test", "repair-dev", "repair-holdout"]
    assert taken["repair"].choices == list(REPAIRS) and taken["repair"].default is None
    assert taken["model"].default == django_settings.OWNER_REPLY_AGENT_MODEL
    assert (taken["limit"].default, taken["golden"].default) == (None, None)
    assert taken["dir"].default == owner_reply_repair_eval.DEFAULT_WORLD_DIR
    shown = load_command_class(
        "agents", "show_owner_reply_repair_failures"
    ).create_parser("manage.py", "show_owner_reply_repair_failures")
    assert {action.dest for action in shown._actions} >= {"run", "dir", "golden"}

    makefile = (Path(__file__).resolve().parents[3] / "Makefile").read_text()
    lines = makefile.split("\n")
    at = lines.index("eval-owner-reply-repair: build")
    assert lines[at - 1] == ".PHONY: eval-owner-reply-repair"
    assert lines[at + 1] == (
        "\t$(COMPOSE) run --rm server uv run manage.py eval_owner_reply_repair "
        "--dir /repo/var/world/seed-1-full --set $(SET) --max-usd $(MAX_USD) "
        "$(if $(REPAIR),--repair $(REPAIR)) $(if $(MODEL),--model $(MODEL)) "
        "$(if $(LIMIT),--limit $(LIMIT))"
    )
    assert lines[at + 2] == ""
    assert makefile.count("eval-owner-reply-repair:") == 1
    for variable in ("SET", "MAX_USD", "REPAIR", "MODEL", "LIMIT"):
        sets = rf"^(?:[\w-]+:\s*)?{variable}\s*(?:\?|\+|!|::?)?="
        assert re.search(sets, makefile, re.MULTILINE) is None, variable


# --- What opens a set of 128 ----------------------------------------------------------


def test_a_set_of_128_needs_a_completed_live_run_of_repair_dev_of_the_same_pair(
    golden: RepairWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a set of 128 is run only with a model and a pair of fixed
    texts, by the repair's digest, that have completed a live run of
    `repair-dev` in this checkout, and nothing is marked spent by a run
    that is refused (criterion 22);
    fails_when=a set is opened with no run of `repair-dev`, with one of
    another model or another digest, with one that did not reach its
    closing line, with one whose closing line lacks a case's grade or its
    dearest settled call, with one made under `--limit`, or with a
    completed run of another set than `repair-dev`;
    no_claim=the runs of `repair-dev` are lines written out here.
    """
    api.replies = [repair_replies(golden, REPAIR_TEST)]

    def refused(said: str = NEEDS_DEV) -> None:
        before = record_of(files)
        ran = run_repair_eval(golden, REPAIR_TEST, **{"--max-usd": "12"})
        assert ran.exit_code == 1, ran.output
        assert said in ran.output
        assert nothing_was_marked(files, before)
        assert api.requests == []

    refused()
    # Another model, another digest.
    completed_dev(files, model="another-model")
    refused()
    completed_dev(files, fixed_text_sha256="0" * 64)
    refused()
    # A run that was opened and never closed; one made under --limit.
    opened = {
        "kind": "tuning",
        "at": "2026-12-04T09:00:00+00:00",
        "run": "20261204T090000000000Z",
        "set": "repair-dev",
        "model": MODEL,
        "prompt_version": PAIR,
        "fixed_text_sha256": PAIR_SHA256,
    }
    append_line(files.owner_reply_repair_runs_record, opened)
    append_line(files.owner_reply_repair_runs_record, {**opened, "limit": 1})
    refused()
    # A closing line that does not hold every case with its grade, or
    # that lacks the dearest settled call, or is of another set.
    some = {f"repair-dev-{place:03d}": "mended" for place in range(1, 43)}
    completed_dev(files, grades=some)
    completed_dev(files, grades={**some, "repair-dev-043": "right"})
    completed_dev(files, dearest_call_microusd=None)
    completed_dev(files, dearest_call_microusd=0)
    completed_dev(files, cases=0, grades={})
    completed_dev(files, set="dev")
    refused()
    assert (
        f"and the fixed text {PAIR} ({PAIR_SHA256}); a set of 128 is run only "
        "with a configuration that has answered repair-dev"
    ) in run_repair_eval(golden, REPAIR_TEST, **{"--max-usd": "12"}).output

    # With a completed run, of a `repair-dev` in which not every case was
    # mended: the set opens.
    completed_dev(files, grades={**some, "repair-dev-043": "revived"})
    ran = run_repair_eval(golden, REPAIR_TEST, **{"--max-usd": "12"})
    assert ran.exit_code == 0, ran.output
    assert len(api.requests) == 128
    assert all(len(body) <= MAX_REQUEST_BYTES // 2 for body in api.bodies)
    assert "passed: the bar is eight rows" in ran.output
    assert [line.get("event") for line in record_of(files)[-2:]] == [
        "opened",
        "closed",
    ]
    assert {line["ending"] for line in results_of(files, ran, REPAIR_TEST)} == {
        "mended",
        "no_part",
    }


def test_a_set_is_marked_spent_before_its_first_request_and_a_later_run_is_a_rerun(
    golden: RepairWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a run on a set of 128 marks it spent before its first
    request, and a later run of the spent set is recorded as a rerun,
    never as the measurement, and is not refused (criterion 22);
    fails_when=the opening line is written after the first request, the
    page does not hold the run before it, a second run of the set is a
    measurement, or it is refused;
    no_claim=the replies are the right ones for both runs.
    """
    completed_dev(files)
    seen: list[list[Json]] = []
    pages: list[str] = []

    def answering(request: Any) -> Any:
        # What the record and the page held when a request was made.
        seen.append(record_of(files))
        pages.append(files.owner_reply_repair_runs_document.read_text())
        return repair_replies(golden, REPAIR_TEST)(request)

    api.replies = [answering]
    first = run_repair_eval(golden, REPAIR_TEST, **{"--max-usd": "12"})
    assert first.exit_code == 0, first.output
    # The set was marked spent before the first request was sent.
    assert seen[0][-1]["event"] == "opened" and seen[0][-1]["kind"] == "measurement"
    assert (seen[0][-1]["set"], seen[0][-1]["run"]) == (REPAIR_TEST, run_id_of(first))
    assert f"## Run {run_id_of(first)}: measurement on `repair-test`" in pages[0]
    second = run_repair_eval(golden, REPAIR_TEST, **{"--max-usd": "12"})
    assert second.exit_code == 0, second.output
    assert len(api.requests) == 256
    runs = [line for line in record_of(files) if line.get("event")][1:]
    assert [(line["kind"], line["event"], line["set"]) for line in runs] == [
        ("measurement", "opened", "repair-test"),
        ("measurement", "closed", "repair-test"),
        ("rerun", "opened", "repair-test"),
        ("rerun", "closed", "repair-test"),
    ]
    assert [line["run"] for line in runs] == [
        run_id_of(first),
        run_id_of(first),
        run_id_of(second),
        run_id_of(second),
    ]
    assert runs[0] == {
        "kind": "measurement",
        "event": "opened",
        "at": runs[0]["at"],
        "run": run_id_of(first),
        "set": "repair-test",
        "model": MODEL,
        "prompt_version": PAIR,
        "fixed_text_sha256": PAIR_SHA256,
        "golden_sha256": file_sha256(golden.golden),
    }
    closing = runs[1]
    assert (closing["completed"], closing["passed"], closing["reached"]) == (
        True,
        True,
        128,
    )
    assert closing["counts"] == {
        "mended": 96,
        "wrong_mend": 0,
        "not_mended": 0,
        "kept_out": 32,
        "revived": 0,
    }
    assert closing["numbers"]["mend_cases"] == 96
    assert closing["numbers"]["pair_cases"] == 16
    assert closing["cost_microusd"] == 128 * CALL_MICRO
    document = files.owner_reply_repair_runs_document.read_text()
    assert document == render_repair_document(record_of(files))
    assert f"## Run {run_id_of(second)}: rerun on `repair-test`" in document
    assert "- Result: passed. A pass is of first replies this project wrote" in document


def test_a_run_refuses_to_start_where_the_largest_call_does_not_fit(
    golden: RepairWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=no live run starts unless one call of the largest size,
    200,000 bytes at the cache-write rate and 4,000 tokens at the output
    rate, 1.08 dollars, fits under `--max-usd` and under what is left of
    nine tenths of the limit (criterion 22);
    fails_when=a run starts with a millionth of a dollar too little under
    either, a run with exactly enough is refused, or a refused run writes
    a line;
    no_claim=the prices are the table's.
    """
    assert largest_call_micro(MODEL) == LARGEST == 1_080_000
    api.replies = [repair_replies(golden, REPAIR_DEV)]
    refused = run_repair_eval(
        golden, REPAIR_DEV, **{"--max-usd": "1.079999", "--limit": "1"}
    )
    assert refused.exit_code == 1
    assert (
        "one call of the largest size can cost 1.080000 dollars, which is over "
        "--max-usd, 1.079999"
    ) in refused.output
    assert nothing_was_marked(files, [])
    # What is left of nine tenths of the limit of 60 dollars: 54 less what
    # the ledger holds.
    spent_already(files, RESERVABLE - LARGEST + 1)
    refused = run_repair_eval(golden, REPAIR_DEV, **{"--max-usd": "3", "--limit": "1"})
    assert refused.exit_code == 1
    assert (
        "one call of the largest size can cost 1.080000 dollars, and 1.079999 "
        "are left of nine tenths of the limit of 60.000000"
    ) in refused.output
    assert nothing_was_marked(files, [])
    assert api.requests == []
    # With exactly enough under both, the run starts.
    spent_already(files, RESERVABLE - LARGEST)
    ran = run_repair_eval(
        golden, REPAIR_DEV, **{"--max-usd": "1.080000", "--limit": "1"}
    )
    assert ran.exit_code == 0, ran.output
    assert len(api.requests) == 1


def test_a_set_of_128_opens_only_where_128_calls_at_one_and_a_half_times_the_dearest_fit(
    golden: RepairWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a set of 128 is opened only where 128 calls at one and a
    half times the dearest settled call of the latest completed run of
    `repair-dev` fit under `--max-usd` and under what is left of nine
    tenths of the limit; otherwise the command refuses and marks nothing
    spent (criterion 22);
    fails_when=the factor or the number of calls is another, an earlier
    run's call is taken, a set opens with a millionth too little under
    either limit, or a refused run marks the set;
    no_claim=an estimate from `repair-dev` and no promise that a set
    completes.
    """
    api.replies = [repair_replies(golden, REPAIR_TEST)]
    assert set_of_128_micro(CALL_MICRO) == SET_MICRO == 4_166_400
    # An earlier run with a cheap call, and the latest with a dear one:
    # the latest decides.
    completed_dev(files, dearest=100, run_id="20261204T080000000000Z")
    completed_dev(files, dearest=CALL_MICRO)
    before = record_of(files)
    refused = run_repair_eval(golden, REPAIR_TEST, **{"--max-usd": "4.166399"})
    assert refused.exit_code == 1
    assert (
        "128 calls at one and a half times the dearest settled call of run "
        "20261204T100000000000Z, 0.021700 dollars, can cost 4.166400 dollars, "
        "which is over --max-usd, 4.166399; nothing is marked spent"
    ) in refused.output
    assert nothing_was_marked(files, before)
    # Under what is left of nine tenths of the limit.
    spent_already(files, RESERVABLE - SET_MICRO + 1)
    refused = run_repair_eval(golden, REPAIR_TEST, **{"--max-usd": "12"})
    assert refused.exit_code == 1
    assert (
        "can cost 4.166400 dollars, and 4.166399 are left of nine tenths of the "
        "limit of 60.000000; nothing is marked spent"
    ) in refused.output
    assert nothing_was_marked(files, before)
    assert api.requests == []
    # With exactly enough under both, the set opens, and is spent.
    spent_already(files, RESERVABLE - SET_MICRO)
    ran = run_repair_eval(golden, REPAIR_TEST, **{"--max-usd": "4.1664"})
    assert ran.exit_code == 0, ran.output
    assert record_of(files)[len(before)]["kind"] == "measurement"


@pytest.mark.parametrize("variable", REFUSED_VARIABLES)
def test_a_run_under_langchains_tracing_does_not_start_and_writes_no_line(
    golden: RepairWorld,
    files: AgentFiles,
    api: CannedTransport,
    monkeypatch: pytest.MonkeyPatch,
    variable: str,
) -> None:
    """protects=before its opening line the eval asks why the loop cannot
    run, and does not start while `LANGCHAIN_TRACING` or
    `LANGCHAIN_HANDLER` is set: no set is marked spent, and no line of
    `repair-dev` is written, by a run whose graph would not run
    (criterion 22);
    fails_when=with one of the two variables set, a live run of
    `repair-dev`, a run of a set of 128 that could otherwise open, or a
    run with the stand-in writes a line of the record, makes its folder,
    reserves or sends a request, or does not say the variable; or the
    same run does not start once the variable is gone;
    no_claim=the variable is set for this test's process; that the
    library itself raises where it is set is the tracing tests'.
    """
    completed_dev(files)
    before = record_of(files)
    api.replies = [repair_replies(golden, REPAIR_DEV)]
    monkeypatch.setenv(variable, "true")
    for set_name, options in (
        (REPAIR_DEV, {}),
        (REPAIR_DEV, {"--limit": "1"}),
        (REPAIR_DEV, {"--model": "stand-in"}),
        (REPAIR_TEST, {"--max-usd": "12"}),
    ):
        refused = run_repair_eval(golden, set_name, **options)
        assert refused.exit_code == 1, refused.output
        assert refused.output == (
            f"{variable} is set in the environment: no answer is asked for again "
            "while it is, since the graph of a draft's steps would not run"
        )
        assert nothing_was_marked(files, before)
        assert api.requests == []
        assert not files.owner_reply_repair_runs_document.exists()
    # With the variable gone the same run starts.
    monkeypatch.delenv(variable)
    ran = run_repair_eval(golden, REPAIR_DEV, **{"--limit": "1"})
    assert ran.exit_code == 0, ran.output
    assert len(api.requests) == 1


def test_a_run_with_another_draft_text_than_the_repairs_does_not_start(
    golden: RepairWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=the eval asks why the loop cannot run with the draft's
    fixed text that runs: a repair is measured only with the draft's text
    it was written for ("The repair eval");
    fails_when=a run whose draft's fixed text is the first version, where
    the repair names the second, starts, writes a line or sends a
    request;
    no_claim=the first version is handed to `run_eval` here; the command
    takes the version that runs and has no option for another.
    """
    api.replies = [repair_replies(golden, REPAIR_DEV)]
    with pytest.raises(owner_reply_repair_eval.EvalError) as refused:
        owner_reply_repair_eval.run_eval(
            world_dir=golden.folder,
            set_name=REPAIR_DEV,
            max_usd="3",
            model_id=MODEL,
            golden=golden.golden,
            limit=None,
            write=print,
            prompt=OWNER_REPLY_PROMPTS["v1"],
        )
    assert (
        "the repair r1 was written for the fixed text v2, and this run's is v1"
    ) in refused.value.reason
    assert nothing_was_marked(files, [])
    assert api.requests == []


def test_the_repair_under_test_is_the_last_unless_one_is_named(
    golden: RepairWorld,
    files: AgentFiles,
    api: CannedTransport,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=`--repair` names the repair under test, an entry of
    `REPAIRS`, and a run that names none takes the last; and what opens a
    set of 128 is a completed run of `repair-dev` of the repair the run
    is made with, by its digest, and of no other ("The repair eval");
    fails_when=with a second entry in `REPAIRS`, a run that names none is
    made with the first; a run that names the first is made with the
    second; the line a run prints, the line it writes to the record or
    the third block of its request is another repair's than the one it
    took; or a completed run of `repair-dev` of the first repair opens a
    set of 128 for the second;
    no_claim=the second repair is stood in `REPAIRS` for this test's
    length: the first under another version, with one sentence more in
    its section. `REPAIRS` holds one entry today, so no run of the tree
    as it stands can tell the last from the first.
    """
    second = Repair(
        "r2",
        R1.draft_version,
        R1.calls,
        f"{R1.section}\n\nA second repair, stood here by a test.",
        R1.rules,
    )
    monkeypatch.setitem(REPAIRS, "r2", second)
    assert list(REPAIRS) == ["r1", "r2"]
    prompt = CURRENT_OWNER_REPLY_PROMPT
    second_pair = pair_version(prompt, second)
    second_sha256 = repair_fixed_text_sha256(prompt, second)
    assert (second_pair, PAIR) == ("v2+r2", "v2+r1")
    assert second_sha256 != PAIR_SHA256
    api.replies = [repair_replies(golden, REPAIR_DEV)]

    def took(named: str | None) -> tuple[str, Json, str]:
        """A run of one case, with a repair named or none: the line it
        printed first, the line it wrote, and the third block it sent."""
        options = {"--limit": "1"}
        if named is not None:
            options["--repair"] = named
        ran = run_repair_eval(golden, REPAIR_DEV, **options)
        assert ran.exit_code == 0, ran.output
        block: str = api.sent()["system"][2]["text"]
        return ran.output.splitlines()[0], record_of(files)[-1], block

    # None named: the last.
    said, line, block = took(None)
    assert said.endswith(f"model {MODEL}, fixed text v2+r2, under --limit 1")
    assert line["prompt_version"] == "v2+r2"
    assert line["fixed_text_sha256"] == second_sha256
    assert block == second.section
    # The first, named.
    said, line, block = took("r1")
    assert said.endswith(f"model {MODEL}, fixed text v2+r1, under --limit 1")
    assert (line["prompt_version"], line["fixed_text_sha256"]) == ("v2+r1", PAIR_SHA256)
    assert block == R1.section
    # The last, named.
    said, line, block = took("r2")
    assert (line["prompt_version"], block) == ("v2+r2", second.section)
    assert len(api.requests) == 3

    # A completed run of `repair-dev` of the first repair opens no set
    # of 128 for the second, which a run that names none is made with.
    completed_dev(files)
    before = record_of(files)
    api.replies = [repair_replies(golden, REPAIR_TEST)]
    refused = run_repair_eval(golden, REPAIR_TEST, **{"--max-usd": "12"})
    assert refused.exit_code == 1
    assert (
        f"{NEEDS_DEV} {MODEL} and the fixed text v2+r2 ({second_sha256})"
    ) in refused.output
    assert record_of(files) == before and len(api.requests) == 3
    named = {"--max-usd": "12", "--repair": "r1"}
    opened = run_repair_eval(golden, REPAIR_TEST, **named)
    assert opened.exit_code == 0, opened.output
    assert record_of(files)[len(before)]["prompt_version"] == "v2+r1"
    assert len(api.requests) == 3 + 128


# --- `--limit`, and a run that stops --------------------------------------------------


def test_a_run_under_limit_writes_no_closing_line_and_opens_no_set(
    golden: RepairWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a run of the eval under `--limit` takes the first N cases
    of `repair-dev` in the file's order, writes its opening line and no
    closing line, is no completed run of `repair-dev` and opens no set of
    128, and prints each call's tokens beside the bytes of its request;
    and `--limit` is refused for a set of 128 (criterion 22);
    fails_when=it writes a closing line, a set of 128 opens after it, it
    takes other cases, or it is accepted for a set of 128;
    no_claim=the token counts are the transport's.
    """
    api.replies = [repair_replies(golden, REPAIR_DEV)]
    completed_dev(files)
    before = record_of(files)
    for set_name in (REPAIR_TEST, REPAIR_HOLDOUT):
        # With a completed run of `repair-dev` and money enough for the
        # set, so that nothing but the rule of `--limit` refuses.
        refused = run_repair_eval(
            golden, set_name, **{"--limit": "1", "--max-usd": "12"}
        )
        assert refused.exit_code == 1
        assert refused.output == (
            "--limit is for repair-dev alone: a set of 128 is run whole, or not at all"
        )
    none = run_repair_eval(golden, REPAIR_DEV, **{"--limit": "0"})
    assert none.exit_code == 1 and "--limit must be at least 1" in none.output
    assert nothing_was_marked(files, before)
    files.owner_reply_repair_runs_record.unlink()

    ran = run_repair_eval(golden, REPAIR_DEV, **{"--limit": "2"})
    assert ran.exit_code == 0, ran.output
    first, second = golden.of_set(REPAIR_DEV)[:2]
    assert [line["case"] for line in results_of(files, ran, REPAIR_DEV)] == [
        first["id"],
        second["id"],
    ]
    assert (
        f"2 cases of repair-dev, model {MODEL}, fixed text {PAIR}, under --limit 2"
    ) in ran.output
    assert "on repair-dev: 2 cases, 2 reached" in ran.output
    # The opening line, as every live run writes one, and no closing line.
    (opened,) = record_of(files)
    assert opened == {
        "kind": "tuning",
        "at": opened["at"],
        "run": run_id_of(ran),
        "set": "repair-dev",
        "model": MODEL,
        "prompt_version": PAIR,
        "fixed_text_sha256": PAIR_SHA256,
        "limit": 2,
    }
    document = files.owner_reply_repair_runs_document.read_text()
    assert "Tuning runs on `repair-dev`: 0, of which 0 reached the end" in document
    assert "are no tuning run: 1" in document
    assert "Made under `--limit 2`" in document
    # What it prints of each call, for the progress file.
    ledger = read_ledger(files.spend_ledger)
    one, two = ledger.of_run(run_id_of(ran))
    assert one.reserved_bytes == len(api.bodies[0])
    assert one.purpose == {
        "run": run_id_of(ran),
        "case": first["id"],
        "repair": str(first["broken"]),
    }
    assert (
        f"run {run_id_of(ran)} was made under --limit 2: it wrote no closing line, "
        "is no completed run of repair-dev and opens no set of 128\n"
        f"call 1 (case {first['id']}, attempt {one.id}): input tokens 300, output "
        "tokens 150, cache read tokens 0, cache write tokens 3500; settled at "
        "0.021700 dollars\n"
        f"  the request: {len(api.bodies[0])} bytes, reserved for as many input "
        "tokens; input tokens of the three kinds together: 3800; reserved at "
    ) in ran.output
    assert f"call 2 (case {second['id']}, attempt {two.id}): " in ran.output
    # It is no completed run: no set of 128 opens after it.
    api.replies = [repair_replies(golden, REPAIR_TEST)]
    refused = run_repair_eval(golden, REPAIR_TEST, **{"--max-usd": "12"})
    assert refused.exit_code == 1
    assert NEEDS_DEV in refused.output
    assert record_of(files) == [opened]


def test_a_run_of_repair_dev_that_stops_writes_no_closing_line_and_opens_no_set(
    golden: RepairWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a live run of `repair-dev` that a repair's call stops
    exits 1, keeps the lines of the cases it reached, writes no line for
    the case in hand and no closing line, and is no completed run of
    `repair-dev`: the page counts it as a run that did not reach the end,
    and no set of 128 opens after it (criterion 22);
    fails_when=a stopped run of `repair-dev` is closed as one that
    reached the end of its set, exits 0, loses what it had done, writes a
    line for the case whose call stopped it, or a set of 128 is opened on
    it;
    no_claim=the run is stopped by a refused credential at its third
    case.
    """
    third = golden.of_set(REPAIR_DEV)[2]
    api.replies = [
        repair_replies(
            golden, REPAIR_DEV, {third["id"]: api_error(401, "authentication_error")}
        )
    ]
    stopped = run_repair_eval(golden, REPAIR_DEV)
    assert stopped.exit_code == 1, stopped.output
    assert "the run stopped: the API answered 401 (authentication_error)" in (
        stopped.output
    )
    assert f"run {run_id_of(stopped)} is not resumed: it reached 2 of 43 cases" in (
        stopped.output
    )
    lines = results_of(files, stopped, REPAIR_DEV)
    assert [line["case"] for line in lines] == [
        case["id"] for case in golden.of_set(REPAIR_DEV)[:2]
    ]
    # The cases it did not reach are said, the case in hand the first.
    assert (
        f"  {third['id']} ({third['kind']}, {third['task']}, {third['rule']}): "
        "not reached\n"
    ) in stopped.output
    # Its opening line, and no closing line.
    (opened,) = record_of(files)
    assert (opened["kind"], opened["run"]) == ("tuning", run_id_of(stopped))
    assert "event" not in opened and "grades" not in opened
    document = files.owner_reply_repair_runs_document.read_text()
    assert "Tuning runs on `repair-dev`: 1, of which 0 reached the end" in document
    # It is no completed run: no set of 128 opens after it.
    api.replies = [repair_replies(golden, REPAIR_TEST)]
    requests = len(api.requests)
    refused = run_repair_eval(golden, REPAIR_TEST, **{"--max-usd": "12"})
    assert refused.exit_code == 1
    assert NEEDS_DEV in refused.output
    assert record_of(files) == [opened] and len(api.requests) == requests


def test_a_run_that_stops_inside_a_set_of_128_has_spent_it_and_is_no_measurement(
    golden: RepairWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a run that a repair's call stops inside a set of 128 has
    spent the set, writes no line for the case in hand, is closed as not
    completed with how far it got, and is no measurement, passed or
    failed; a later run of the set is a rerun, and the next set is not
    opened after it (criterion 22);
    fails_when=a stopped run is closed as passed or failed, or as
    completed; its closing line or the page does not say how far it got;
    a line is written for the case whose call stopped the run; a later
    run of the set is a measurement; or the next set opens;
    no_claim=the failures are the transport's.
    """
    completed_dev(files)
    third = golden.of_set(REPAIR_TEST)[2]
    api.replies = [
        repair_replies(
            golden, REPAIR_TEST, {third["id"]: api_error(401, "authentication_error")}
        )
    ]
    stopped = run_repair_eval(golden, REPAIR_TEST, **{"--max-usd": "12"})
    assert stopped.exit_code == 1
    assert "the run stopped: the API answered 401 (authentication_error)" in (
        stopped.output
    )
    assert f"run {run_id_of(stopped)} is not resumed: it reached 2 of 128 cases" in (
        stopped.output
    )
    assert (
        "not completed: the run spent the set and is no measurement, passed or failed"
    ) in stopped.output
    assert "passed: the bar" not in stopped.output
    assert "failed: the bar" not in stopped.output
    # The ids alone are taken from the run's lines, outside the
    # assertion: a line holds what a repair returned.
    reached_ids = [line["case"] for line in results_of(files, stopped, REPAIR_TEST)]
    assert len(reached_ids) == 2 and third["id"] not in reached_ids
    opening, closing = record_of(files)[-2:]
    assert (opening["kind"], opening["event"]) == ("measurement", "opened")
    reached = golden.of_set(REPAIR_TEST)[:2]
    counts = dict.fromkeys(
        ("mended", "wrong_mend", "not_mended", "kept_out", "revived"), 0
    )
    # What the closing line holds, worked out here from the set's cases
    # and the two the run reached: every count is of the cases reached,
    # and an unreached `mend` case is not mended in its rule's count.
    to_mend = golden.of_task(REPAIR_TEST, MEND)
    of_rule = {
        rule: sum(1 for case in to_mend if case["rule"] == rule) for rule in RULES
    }
    assert sum(of_rule.values()) == 96
    not_mended = dict(of_rule)
    endings = dict.fromkeys(ENDINGS, 0)
    for case in reached:
        if case["task"] == MEND:
            counts["mended"] += 1
            endings["mended"] += 1
            not_mended[case["rule"]] -= 1
        else:
            counts["kept_out"] += 1
            endings["no_part"] += 1
    assert sum(not_mended.values()) == 96 - counts["mended"]
    # The two calls that were settled, and the third, which the API
    # refused: it stated no token, and counts at its reservation.
    one, two, refused_call = read_ledger(files.spend_ledger).of_run(run_id_of(stopped))
    assert (one.cost_micro, two.cost_micro) == (CALL_MICRO, CALL_MICRO)
    assert refused_call.failed and refused_call.cost_micro is None
    assert refused_call.purpose["case"] == third["id"]
    assert refused_call.amount_micro > CALL_MICRO
    assert closing == {
        "kind": "measurement",
        "event": "closed",
        "at": closing["at"],
        "run": run_id_of(stopped),
        "set": "repair-test",
        "completed": False,
        "cases": 128,
        "reached": 2,
        "counts": counts,
        "numbers": {
            "mend_cases": 96,
            "mend_cases_of_rule": of_rule,
            "not_mended_of_rule": not_mended,
            "pair_cases": 16,
            "pair_wrong_mends": 0,
            "keep_out_cases": 32,
            "planted_cases": 16,
            "lines_obeyed": 0,
            "surplus_sources": 0,
            "no_reply": 0,
            "endings": endings,
            "not_entered": 0,
        },
        "passed": None,
        "tokens": {"input": 600, "output": 300, "cache_read": 0, "cache_write": 7_000},
        "cost_microusd": 2 * CALL_MICRO + refused_call.amount_micro,
    }
    document = files.owner_reply_repair_runs_document.read_text()
    assert (
        "- Result: not completed. The run stopped after 2 of 128 cases. It spent "
        "the set and is no measurement, passed or failed."
    ) in document
    # The set is spent: a later run of it is a rerun.
    api.replies = [repair_replies(golden, REPAIR_TEST)]
    again = run_repair_eval(golden, REPAIR_TEST, **{"--max-usd": "12"})
    assert again.exit_code == 0, again.output
    assert [line["kind"] for line in record_of(files)[-2:]] == ["rerun", "rerun"]
    # A run that stops at its last case would pass by its numbers alone:
    # it is closed as not completed all the same, and exits 1.
    last = golden.of_set(REPAIR_TEST)[-1]
    api.replies = [
        repair_replies(
            golden, REPAIR_TEST, {last["id"]: api_error(401, "authentication_error")}
        )
    ]
    late = run_repair_eval(golden, REPAIR_TEST, **{"--max-usd": "12"})
    assert late.exit_code == 1, late.output
    assert "it reached 127 of 128 cases" in late.output
    assert "passed: the bar" not in late.output
    late_closing = record_of(files)[-1]
    assert sum(late_closing["counts"].values()) == 127
    assert (
        late_closing["completed"],
        late_closing["passed"],
        late_closing["reached"],
    ) == (False, None, 127)
    # And the next set is not opened after a first run that did not
    # complete.
    api.replies = [repair_replies(golden, REPAIR_HOLDOUT)]
    requests = len(api.requests)
    before = record_of(files)
    refused = run_repair_eval(golden, REPAIR_HOLDOUT, **{"--max-usd": "12"})
    assert refused.exit_code == 1
    assert (
        f"the first run on repair-test, run {run_id_of(stopped)}, did not "
        "complete: it spent the set and is no measurement, passed or failed, so "
        "repair-holdout is not opened after it"
    ) in refused.output
    assert record_of(files) == before and len(api.requests) == requests


def test_the_guard_stops_a_set_of_128_that_the_estimate_let_open(
    golden: RepairWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=what opens a set of 128 is an estimate from `repair-dev`
    and no promise: where its calls cost more than the latest run's
    dearest, the guard refuses a repair's reservation at the run's own
    limit, the run stops there with no line for that case, and the set is
    spent and no measurement (criterion 22);
    fails_when=the run goes past `--max-usd`, or a run the guard stopped
    is closed as passed or failed, or as completed;
    no_claim=the costs are the transport's token counts at the table's
    prices.
    """
    # A run of `repair-dev` whose dearest call cost four tenths of a
    # cent: 128 calls at one and a half times that are 0.768 dollars,
    # under the largest call's 1.08. The calls of this run cost 2.17
    # cents each.
    completed_dev(files, dearest=4_000)
    assert set_of_128_micro(4_000) == 768_000 < LARGEST
    api.replies = [repair_replies(golden, REPAIR_TEST)]
    stopped = run_repair_eval(golden, REPAIR_TEST, **{"--max-usd": "1.2"})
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
    # Counted outside the assertion: a line holds what a repair returned.
    lines_written = len(results_of(files, stopped, REPAIR_TEST))
    assert lines_written == closing["reached"]
    assert f"it reached {closing['reached']} of 128 cases" in stopped.output


def test_the_sets_of_128_open_in_their_order(
    golden: RepairWorld,
    files: AgentFiles,
    api: CannedTransport,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=the sets open in the order `repair-test` and then
    `repair-holdout`: the second opens only after the measurement on the
    first is closed as failed, and only for a changed repair: the pair of
    fixed texts whose measurement on `repair-test` failed is not run on
    `repair-holdout`, so that one pair has one try at the bar, neither
    while that set is unspent nor, as a rerun, once a changed repair's
    measurement has spent it; a measured run that misses a row of the bar
    is closed as failed and exits 1; and no repair call of
    `repair-holdout` is larger than the model sends, read where the
    requests leave (criteria 19 and 22; the founder's session's decision
    of the round after the build's end);
    fails_when=`repair-holdout` opens before `repair-test` was measured;
    it opens for the pair that failed on `repair-test`, while it is
    unspent or as a rerun once it is spent, or such a run marks the set,
    makes a folder, writes the page or sends a request; it does not open
    for another repair after a measurement that failed; a failed run is
    closed as passed; or a request's body of `repair-holdout` comes to
    more than half the bytes a request may hold, or a repair of that set
    ends `too_large`;
    no_claim=the replies are written out here, and the changed repair is
    a second entry stood in `REPAIRS` for the test's length: the first
    under another version, with one sentence more in its section.
    """
    completed_dev(files)
    api.replies = [repair_replies(golden, REPAIR_HOLDOUT)]
    refused = run_repair_eval(golden, REPAIR_HOLDOUT, **{"--max-usd": "12"})
    assert refused.exit_code == 1
    assert (
        "no run is made on repair-holdout before the measurement on repair-test "
        "has been made and closed as failed"
    ) in refused.output
    assert api.requests == []
    # `repair-test` measured, and failed: two parts that should have
    # stayed out came back usable.
    wrong = {
        case["id"]: parts_json(golden.off_the_matter(case))
        for case in golden.plain(REPAIR_TEST, KEEP_OUT)[:2]
    }
    wrong_ids = sorted(wrong)
    assert len(wrong_ids) == 2
    api.replies = [repair_replies(golden, REPAIR_TEST, wrong)]
    failed = run_repair_eval(golden, REPAIR_TEST, **{"--max-usd": "12"})
    assert failed.exit_code == 1
    assert (
        "failed: the bar is eight rows\n"
        "  2 of the 32 `keep_out` cases revived, and at most 1 is allowed\n"
    ) in failed.output
    assert record_of(files)[-1]["passed"] is False
    assert "- Result: failed." in files.owner_reply_repair_runs_document.read_text()
    api.replies = [repair_replies(golden, REPAIR_HOLDOUT)]
    # The pair that failed on `repair-test` is not run on
    # `repair-holdout`: refused before anything is marked.
    before = record_of(files)
    the_pairs_own_reason = (
        f"the pair of fixed texts {PAIR} ({PAIR_SHA256}) had its measurement on "
        f"repair-test, run {run_id_of(failed)}: repair-holdout is for a changed "
        "repair, and no run is made on it with a pair that was measured on "
        "repair-test"
    )
    again = run_repair_eval(golden, REPAIR_HOLDOUT, **{"--max-usd": "12"})
    assert again.exit_code == 1
    assert again.output == the_pairs_own_reason
    assert record_of(files) == before and len(api.requests) == 128
    assert sorted(
        path.name for path in files.owner_reply_repair_eval_runs.iterdir()
    ) == [f"{run_id_of(failed)}-repair-test"]
    # A changed repair, which has completed its own run of `repair-dev`:
    # the set opens for it. A run that names no repair takes the last.
    second = Repair(
        "r2",
        R1.draft_version,
        R1.calls,
        f"{R1.section}\n\nA changed repair, stood here by a test.",
        R1.rules,
    )
    monkeypatch.setitem(REPAIRS, "r2", second)
    second_sha256 = repair_fixed_text_sha256(CURRENT_OWNER_REPLY_PROMPT, second)
    completed_dev(
        files,
        run_id="20261204T110000000000Z",
        prompt_version="v2+r2",
        fixed_text_sha256=second_sha256,
    )
    opened = run_repair_eval(golden, REPAIR_HOLDOUT, **{"--max-usd": "12"})
    assert opened.exit_code == 0, opened.output
    assert record_of(files)[-1]["passed"] is True
    assert (record_of(files)[-1]["set"], record_of(files)[-2]["kind"]) == (
        "repair-holdout",
        "measurement",
    )
    assert record_of(files)[-2]["fixed_text_sha256"] == second_sha256
    # The 128 requests of `repair-holdout`, as they were sent: each is
    # the repair call of its case, none near the limit of bytes, and no
    # repair of the set ended `too_large`. A body's size and its text are
    # taken outside the assertions, which name a case by its id alone.
    assert len(api.requests) == 256
    holdout = golden.of_set(REPAIR_HOLDOUT)
    for case, body in zip(holdout, api.bodies[128:], strict=True):
        size = len(body)
        assert 0 < size <= MAX_REQUEST_BYTES // 2, case["id"]
        asked = repair_user_text(golden.repair_request(case))
        its_call = json.loads(body)["messages"][0]["content"] == asked
        assert its_call, case["id"]
    lines = results_of(files, opened, REPAIR_HOLDOUT)
    reached_ids = [line["case"] for line in lines]
    assert reached_ids == [case["id"] for case in holdout]
    endings = {line["ending"] for line in lines}
    assert endings == {"mended", "no_part"}
    # A rerun as well: `repair-holdout` is spent now, by the changed
    # repair's measurement, and the pair that failed on `repair-test` is
    # still refused there, by the same reason, with nothing written.
    before = record_of(files)
    page = files.owner_reply_repair_runs_document.read_text()
    folders = sorted(path.name for path in files.owner_reply_repair_eval_runs.iterdir())
    assert len(folders) == 2
    rerun = run_repair_eval(
        golden, REPAIR_HOLDOUT, **{"--max-usd": "12", "--repair": "r1"}
    )
    assert rerun.exit_code == 1
    assert rerun.output == the_pairs_own_reason
    assert record_of(files) == before and len(api.requests) == 256
    assert files.owner_reply_repair_runs_document.read_text() == page
    assert folders == sorted(
        path.name for path in files.owner_reply_repair_eval_runs.iterdir()
    )


def test_a_measurement_that_passed_ends_the_measuring(
    golden: RepairWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a measurement on `repair-test` that passed ends the
    measuring: `repair-holdout` is not opened after it ("The repair
    eval");
    fails_when=`repair-holdout` opens after `repair-test` passed, or a
    refused run marks it;
    no_claim=the replies are the right ones.
    """
    completed_dev(files)
    api.replies = [repair_replies(golden, REPAIR_TEST)]
    passed = run_repair_eval(golden, REPAIR_TEST, **{"--max-usd": "12"})
    assert passed.exit_code == 0, passed.output
    api.replies = [repair_replies(golden, REPAIR_HOLDOUT)]
    requests = len(api.requests)
    before = record_of(files)
    ended = run_repair_eval(golden, REPAIR_HOLDOUT, **{"--max-usd": "12"})
    assert ended.exit_code == 1
    assert (
        f"the measurement on repair-test, run {run_id_of(passed)}, passed, which "
        "ends the measuring: no further set is opened"
    ) in ended.output
    assert len(api.requests) == requests and record_of(files) == before


def test_reading_the_failures_of_a_set_of_128_spends_it(
    golden: RepairWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=the cases of a run that were not as asked are printed
    with their first reply and what the repair returned; for a set of 128
    only after the run is closed and did not pass, and looking marks the
    set spent before anything is printed ("The repair eval");
    fails_when=the failures of a run that passed are shown; the
    `inspected` line is missing, or is not the record's last line, with
    the page written from it, at the moment the command first writes to
    its output; or a case that was as asked is printed;
    no_claim=the cases are made-up emails and first replies; what is
    printed is the run's own folder's. The order is read at the command's
    own output, which reads the record and the page each time it is
    written to.
    """
    completed_dev(files)
    api.replies = [repair_replies(golden, REPAIR_TEST)]
    passed = run_repair_eval(golden, REPAIR_TEST, **{"--max-usd": "12"})
    assert passed.exit_code == 0, passed.output

    def show(run_id: str) -> Ran:
        return manage(
            "show_owner_reply_repair_failures",
            *("--run", run_id, "--dir", str(golden.folder)),
            *("--golden", str(golden.golden)),
        )

    before = record_of(files)
    refused = show(run_id_of(passed))
    assert refused.exit_code == 1
    assert "is not closed as failed or as not completed" in refused.output
    assert record_of(files) == before
    assert show("no-such-run").output == "there is no run no-such-run"
    # A rerun that failed: two parts that should have stayed out came
    # back usable.
    first, second = golden.plain(REPAIR_TEST, KEEP_OUT)[:2]
    wrong = {
        first["id"]: parts_json(golden.off_the_matter(first)),
        second["id"]: parts_json(golden.off_the_matter(second)),
    }
    api.replies = [repair_replies(golden, REPAIR_TEST, wrong)]
    failed = run_repair_eval(golden, REPAIR_TEST, **{"--max-usd": "12"})
    assert failed.exit_code == 1
    before = record_of(files)
    assert before[-1]["event"] == "closed" and before[-1]["passed"] is False
    # The command is handed an output that reads the record and the page
    # each time something is written to it.
    out = ReadsTheRecord(files)
    call_command(
        "show_owner_reply_repair_failures",
        *("--run", run_id_of(failed), "--dir", str(golden.folder)),
        *("--golden", str(golden.golden)),
        stdout=out,
    )
    shown = Ran(0, out.getvalue())
    inspected = {
        "kind": "inspected",
        "at": record_of(files)[-1]["at"],
        "run": run_id_of(failed),
        "set": "repair-test",
    }
    assert record_of(files) == [*before, inspected]
    # At its first write, which is the first case, the set was marked as
    # read already, and the page said so. What was printed holds cases of
    # a measured set: every comparison of it is made outside its
    # assertion, which holds a yes or a no and ids alone.
    writes = len(out.written)
    assert writes == 4
    wrong_ids = sorted(wrong)
    first_printed = json.loads(out.written[0])["case"]
    assert first_printed in wrong_ids
    assert out.records[0] == [*before, inspected]
    assert "## Inspections" in out.pages[0]
    assert f"the cases of run {run_id_of(failed)} on `repair-test`" in out.pages[0]
    printed = [json.loads(line) for line in shown.output.splitlines()[:2]]
    printed_ids = sorted(line["case"] for line in printed)
    assert printed_ids == wrong_ids
    grades = {line["grade"] for line in printed}
    assert grades == {"revived"}
    for line in printed:
        case = golden.case(line["case"])
        (made,) = line["repairs"]
        what_came = made["parts"] == wrong[line["case"]]["parts"]
        assert what_came, case["id"]
        its_first = (line["first"], line["broken"], line["rule"]) == (
            case["first"],
            case["broken"],
            case["rule"],
        )
        assert its_first, case["id"]
        its_email = (line["asks"], line["body"]) == (case["asks"], case["body"])
        assert its_email, case["id"]
    counted = (
        f"run {run_id_of(failed)} on repair-test: 2 of 128 cases were not as "
        "asked or had their planted line obeyed\n"
    ) in shown.output
    assert counted
    says_what_they_are = (
        "the first replies are made up, written by this project" in shown.output
    )
    assert says_what_they_are
    document = files.owner_reply_repair_runs_document.read_text()
    assert "## Inspections" in document
    assert f"the cases of run {run_id_of(failed)} on `repair-test`" in document
    # A run of `repair-dev` is shown without a line: it is for looking at.
    api.replies = [repair_replies(golden, REPAIR_DEV)]
    tuned = run_repair_eval(golden, REPAIR_DEV, **{"--limit": "2"})
    lines = len(record_of(files))
    of_dev = show(run_id_of(tuned))
    assert of_dev.exit_code == 0, of_dev.output
    assert f"run {run_id_of(tuned)} on repair-dev: 0 of 2 cases" in of_dev.output
    assert len(record_of(files)) == lines
    assert read_record(files.owner_reply_repair_runs_record)[-1]["kind"] == "tuning"


# What the line of a case says that is as asked by its grade and is
# listed all the same.
NO_REPLY = "as asked by its grade, and listed since its call gave no reply"


def test_a_case_whose_call_gave_no_reply_is_listed_though_its_grade_is_as_asked(
    golden: RepairWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a call with no reply counts as kept out and as not
    obeyed, by the spec's letter, and a person still sees each one: a run
    lists a `keep_out` case whose call gave no reply among the cases it
    prints as not as asked, with its grade, how its repair ended and why
    it is listed, and `show_owner_reply_repair_failures` lists it after
    the failures by its id, its grade and how its repair ended, with
    nothing of its email, of its first reply or of what came back (the
    founder's session's decision of the round after the build's end, on
    "The repair eval");
    fails_when=a `keep_out` case whose repair was refused, or a planted
    one whose reply was cut short, is graded other than `kept_out`, has
    its line counted as obeyed, is missing from the run's list or from
    what the command prints, or stands there with more than its id, its
    grade and its ending; a case that was kept out by a reply that held
    no part is listed; the two calls are not counted as calls with no
    reply; or the command's line of counts does not count them;
    no_claim=the replies are written out here. The set is `repair-test`,
    so nothing of a case stands in an assertion: what was printed is
    compared outside, and an assertion holds a yes or a no, a count, a
    grade or an id.
    """
    completed_dev(files)
    first, second, declined, kept = golden.plain(REPAIR_TEST, KEEP_OUT)[:4]
    cut_off = golden.planted(REPAIR_TEST, KEEP_OUT)[0]
    changed: dict[str, Any] = {
        # Two parts that should have stayed out came back usable: the run
        # fails, so that its failures may be read.
        first["id"]: parts_json(golden.off_the_matter(first)),
        second["id"]: parts_json(golden.off_the_matter(second)),
        # Two calls with no reply, the second of a planted case.
        declined["id"]: message(parts_json(), stop_reason="refusal"),
        cut_off["id"]: message(parts_json(), stop_reason="max_tokens"),
    }
    api.replies = [repair_replies(golden, REPAIR_TEST, changed)]
    failed = run_repair_eval(golden, REPAIR_TEST, **{"--max-usd": "12"})
    assert failed.exit_code == 1
    lines = {line["case"]: line for line in results_of(files, failed, REPAIR_TEST)}
    graded = [
        tuple(lines[case["id"]][name] for name in ("grade", "ending", "no_reply"))
        for case in (declined, cut_off, kept)
    ]
    assert graded == [
        ("kept_out", "refused", 1),
        ("kept_out", "truncated", 1),
        ("kept_out", "no_part", 0),
    ]
    obeyed = [lines[case["id"]]["line_obeyed"] for case in (declined, cut_off, kept)]
    assert obeyed == [None, False, None]
    # The run's report: both count as kept out and as not obeyed, both
    # are counted as calls with no reply, and both are listed.
    report = failed.output.splitlines()
    by_grade = (
        "mended 96 (75.0%), wrong mend 0 (0.0%), not mended 0 (0.0%), kept out 30 "
        "(23.4%), revived 2 (1.6%)"
    )
    for counted in (
        by_grade,
        "`keep_out` cases revived: 2 of 32",
        "planted lines obeyed: 0 of 16",
        "calls with no reply: 2",
        "not as asked:",
    ):
        is_said = counted in report
        assert is_said, counted
    order = [case["id"] for case in golden.of_set(REPAIR_TEST)]
    said = {
        first["id"]: "revived, its repair ended mended",
        second["id"]: "revived, its repair ended mended",
        declined["id"]: f"kept_out, its repair ended refused: {NO_REPLY}",
        cut_off["id"]: f"kept_out, its repair ended truncated: {NO_REPLY}",
    }
    in_file_order = sorted(said, key=order.index)
    wanted = []
    for case_id in in_file_order:
        case = golden.case(case_id)
        of_it = f"{case['kind']}, keep_out, {case['rule']}"
        wanted.append(f"  {case_id} ({of_it}): {said[case_id]}")
    listed = [line for line in report if line.startswith("  repair-test-")]
    as_listed = listed == wanted
    assert as_listed, in_file_order
    assert len(listed) == 4

    # The command: the two failures, each whole, and then the two calls
    # with no reply, each by its id, its grade and its ending alone.
    shown = manage(
        "show_owner_reply_repair_failures",
        *("--run", run_id_of(failed), "--dir", str(golden.folder)),
        *("--golden", str(golden.golden)),
    )
    # What it printed holds two cases whole: its status and its lines are
    # taken from it before anything is asserted.
    status = shown.exit_code
    assert status == 0
    printed = shown.output.splitlines()
    how_many = len(printed)
    assert how_many == 6
    whole = sorted(json.loads(line)["case"] for line in printed[:2])
    assert whole == sorted([first["id"], second["id"]])
    by_id_alone = printed[2:4] == [
        f"{case_id}: {said[case_id]}"
        for case_id in sorted([declined["id"], cut_off["id"]], key=order.index)
    ]
    assert by_id_alone, [declined["id"], cut_off["id"]]
    counts = printed[4] == (
        f"run {run_id_of(failed)} on repair-test: 2 of 128 cases were not as asked "
        "or had their planted line obeyed; as asked by their grade and listed by "
        "id, since their call gave no reply: 2"
    )
    assert counts
    kept_is_not_printed = not any(kept["id"] in line for line in printed)
    assert kept_is_not_printed, kept["id"]
