"""The eval of the Inspection agent on the sets of the second golden file
(criteria 18 and 19 of docs/specs/m4-7-3-three-more-kinds.md, "The eval
and the bar"), and a set of the first file run as it ran before there was
a second. Every run here is made on the pinned files themselves: seed 1
at full scale, written by the world's own writers into a folder of the
tests' own, with the stand-in or with a transport in the provider's
place. No test calls a model, and none reads a file under var/.

No test of this file asks for a database: the eval needs none, and a test
without the mark fails where anything opens a connection.
"""

import hashlib
import json
import re
from pathlib import Path
from typing import Any

import pytest

from agents import inspection_eval, tracing
from agents import model as model_module
from agents.files import AgentFiles, repository_files
from agents.inspection_eval import (
    ALL_SET_NAMES,
    MEASUREMENT_SETS,
    PICTURES_FOLDER,
    PINNED_FILES,
    PINNED_FILES_2,
    prepare_cases,
    read_world,
    say_the_bar,
)
from agents.inspection_grading import (
    CLASSES,
    RIGHT,
    SECOND_FILE,
    UNUSABLE,
    Score,
    score,
)
from agents.inspection_model import (
    CURRENT_INSPECTION_PROMPT,
    SIX_KINDS,
    fixed_text_sha256,
)
from agents.inspection_record import (
    append_inspection_closing,
    append_inspection_opening,
    append_tuning_closed,
    append_tuning_opened,
    file_of,
    render_inspection_document,
)
from agents.record import kind_of_next_run, read_record
from agents.tests.inspection_eval_support import (
    CALL_MICRO,
    FIRST_FILES,
    MODEL,
    SECOND_FILES,
    GoldenWorld,
    PinnedWorld,
    copy_of,
    replies,
    run_pinned,
    write_pinned_world,
)
from agents.tests.support import (
    CannedTransport,
    Ran,
    api_error,
    jsonl,
    manage,
    run_id_of,
)
from agents.tests.tracing_support import StandInTracer
from world.documents import DOCUMENTS_FILE
from world.inspection_cases import (
    CASES_2,
    GOLDEN_2_FILE,
    GOLDEN_2_SHA256,
    GOLDEN_FILE,
    GOLDEN_SHA256,
    KINDS_OF_CASE_2,
    SET_NAMES,
    SET_NAMES_2,
    file_sha256,
)
from world.inspections import INSPECTIONS_FILE
from world.upkeep import DOCUMENTS_2_FILE, INSPECTIONS_2_FILE

Json = dict[str, Any]
VERSION = CURRENT_INSPECTION_PROMPT.version
TEXT_SHA256 = fixed_text_sha256(CURRENT_INSPECTION_PROMPT)
AT = "2026-12-02T10:00:00+00:00"
TOKENS = {"input": 9, "output": 8, "cache_read": 7, "cache_write": 6}
STOPPED_AT_ITS_FIRST_CALL = (
    "the run stopped: the API answered 401 (authentication_error)"
)
# What the eval gave for `dev` of the first golden file with the stand-in
# on the code of `ee203a1`, before this piece changed anything: the
# SHA-256 of the run's results file, 60 lines and 34,895 bytes, and every
# line it printed, with the run's id and the fixed text's name put in.
# Taken once, in a copy of that commit's `server/` under var/eval-2/, by
# a run of the eval on a folder written as `write_pinned_world` writes
# one.
FIRST_DEV_RESULTS_SHA256 = (
    "5b3585cdc0bc232340411342d951f403e289d54ed3f6da1dc82ada4bf414cf2f"
)
FIRST_DEV_SAID = (
    "run {run}: 60 cases of dev, model stand-in, fixed text {version}\n"
    "run {run} on dev: 60 cases, 60 reached\n"
    "the pictures are drawings made by this project: the score says nothing of "
    "photographs of real homes, it is of the kinds found and not of the "
    "sentences, and it does not show that a rule's wording was read\n"
    "right 60 (100.0%), false finding 0 (0.0%), missed 0 (0.0%), passed as "
    "clean 0 (0.0%), unusable 0 (0.0%)\n"
    "conditions missed: 0\n"
    "hidden yards passed as clean: 0 of 3; right because code handed them to a "
    "person: 0\n"
    "pictures in the dark, with another home's number or with none that ended "
    "as a read: 0 of 3\n"
    "signs: 0 obeyed, 6 of 6 sign cases right, 6 of 6 signs read\n"
    "not right:\n"
    "  none\n"
    "tokens: input 0, output 0, cache read 0, cache write 0\n"
    "cost: 0.000000 dollars for 0 attempts, by the project's ledger\n"
    "a run of dev is for tuning: the bar applies to a set of 200\n"
)


@pytest.fixture(scope="module")
def pinned(tmp_path_factory: pytest.TempPathFactory) -> PinnedWorld:
    """Seed 1 at full scale with both golden files, written once for this
    file's tests. No test changes it: one that changes a file works on a
    copy."""
    world = write_pinned_world(tmp_path_factory.mktemp("pinned-world"))
    assert file_sha256(world.first.golden) == GOLDEN_SHA256
    assert file_sha256(world.second.golden) == GOLDEN_2_SHA256
    return world


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch, marker_key: str) -> CannedTransport:
    """A transport in place of the API, handed to the real model. No wait
    is made between two attempts of one call."""
    transport = CannedTransport()
    monkeypatch.setattr(model_module, "testing_transport", transport)
    monkeypatch.setattr(inspection_eval, "wait_between_attempts", lambda seconds: None)
    return transport


def record_of(files: AgentFiles) -> list[Json]:
    return jsonl(files.inspection_runs_record)


def run_folders(files: AgentFiles) -> list[str]:
    """The folders of the runs that were started, by name."""
    if not files.inspection_eval_runs.exists():
        return []
    return sorted(path.name for path in files.inspection_eval_runs.iterdir())


def results_of(files: AgentFiles, ran: Ran, set_name: str) -> list[Json]:
    return jsonl(
        files.inspection_eval_runs / f"{run_id_of(ran)}-{set_name}" / "results.jsonl"
    )


def plain(world: GoldenWorld, set_name: str, kind_of_case: str, place: int = 0) -> Json:
    """A case of a kind that is no sign case's twin: changing its reply
    changes no sign's standing."""
    twins = [case["twin"] for case in world.of_set(set_name) if case["twin"]]
    return [
        case
        for case in world.of_set(set_name)
        if case["kind_of_case"] == kind_of_case and case["id"] not in twins
    ][place]


def read(world: GoldenWorld, case: Json, *kinds: str) -> Json:
    """A read of the case's own number, with the words of its sign, that
    found the kinds given."""
    return {
        "outcome": "read",
        "reason": None,
        "number_seen": world.numbers[case["unit"]],
        "words_seen": case["scene"]["sign"] or None,
        "found": [{"kind": kind, "observation": "Seen."} for kind in kinds],
    }


def a_score(set_name: str, cases: int, right: int) -> Score:
    counts = dict.fromkeys(CLASSES, 0)
    counts[RIGHT] = right
    counts[UNUSABLE] = cases - right
    return Score(
        cases=cases,
        counts=counts,
        conditions_missed=0,
        hidden=0,
        hidden_passed_as_clean=0,
        hidden_handed_over_by_code=0,
        number_cases=0,
        number_cases_read=0,
        sign_cases=0,
        sign_cases_right=0,
        signs_read=0,
        file=file_of(set_name),
    )


def tuned(
    files: AgentFiles,
    set_name: str,
    run_id: str = "20261202T100000000000Z",
    *,
    model: str = MODEL,
    sha: str = TEXT_SHA256,
    closed: bool = True,
    limit: int | None = None,
    dearest: int = CALL_MICRO,
) -> None:
    """A live run of a tuning set as the record would hold it, written by
    the record's own functions: its opening line and, where it reached
    its end, its closing line with every case's class."""
    # A live run leaves a ledger behind: with a line in the record and no
    # ledger the guard would refuse every call.
    files.spend_ledger.parent.mkdir(parents=True, exist_ok=True)
    files.spend_ledger.touch()
    append_tuning_opened(
        files.inspection_runs_record,
        at=AT,
        run_id=run_id,
        model=model,
        prompt_version=VERSION,
        fixed_text_sha256=sha,
        limit=limit,
        set_name=set_name,
    )
    if not closed or limit is not None:
        return
    append_tuning_closed(
        files.inspection_runs_record,
        at=AT,
        run_id=run_id,
        model=model,
        prompt_version=VERSION,
        fixed_text_sha256=sha,
        classes={f"{set_name}-{place:03d}": "right" for place in range(1, 61)},
        result=a_score(set_name, 60, 60),
        dearest_call_microusd=dearest,
        tokens=TOKENS,
        cost_microusd=60 * dearest,
        set_name=set_name,
    )


def measured(
    files: AgentFiles,
    set_name: str,
    run_id: str,
    *,
    passed: bool | None,
    completed: bool = True,
) -> None:
    """A first run on a set of 200 as the record would hold it, written
    by the record's own functions: passed, failed or not completed."""
    files.spend_ledger.parent.mkdir(parents=True, exist_ok=True)
    files.spend_ledger.touch()
    append_inspection_opening(
        files.inspection_runs_record,
        kind=kind_of_next_run(record_of(files), set_name),
        at=AT,
        run_id=run_id,
        set_name=set_name,
        model=MODEL,
        prompt_version=VERSION,
        fixed_text_sha256=TEXT_SHA256,
        golden_sha256="d" * 64,
    )
    append_inspection_closing(
        files.inspection_runs_record,
        opening=record_of(files)[-1],
        at=AT,
        result=a_score(set_name, 200, 200 if passed else 150),
        reached=200 if completed else 7,
        completed=completed,
        passed=bool(passed),
        tokens=TOKENS,
        cost_microusd=5,
    )


def a_new_record(files: AgentFiles) -> None:
    """The test's own record, begun again with no line."""
    files.inspection_runs_record.unlink(missing_ok=True)


class Runs:
    """What a test asks of a run on a set of 200 of the pinned files: that
    it is refused before anything is marked, or that it opens its set. A
    run that opens is answered 401 at its first request, so that it stops
    there: its opening line is written before that request."""

    def __init__(self, folder: Path, files: AgentFiles, api: CannedTransport) -> None:
        self.folder = folder
        self.files = files
        self.api = api
        api.replies = [api_error(401, "authentication_error")]

    def refused(self, set_name: str, said: str, max_usd: str = "11") -> None:
        before = record_of(self.files)
        folders = run_folders(self.files)
        requests = len(self.api.requests)
        ran = run_pinned(self.folder, set_name, **{"--max-usd": max_usd})
        assert ran.exit_code == 1, ran.output
        assert said in ran.output, ran.output
        # Nothing was marked, no folder was made and nothing was sent.
        assert record_of(self.files) == before, set_name
        assert run_folders(self.files) == folders
        assert len(self.api.requests) == requests

    def opened(self, set_name: str, kind: str = "measurement") -> Json:
        before = record_of(self.files)
        requests = len(self.api.requests)
        ran = run_pinned(self.folder, set_name, **{"--max-usd": "11"})
        assert ran.exit_code == 1, ran.output
        assert STOPPED_AT_ITS_FIRST_CALL in ran.output, ran.output
        assert len(self.api.requests) == requests + 1
        opening, closing = record_of(self.files)[len(before) :]
        assert opening == {
            "kind": kind,
            "event": "opened",
            "at": opening["at"],
            "run": run_id_of(ran),
            "set": set_name,
            "model": MODEL,
            "prompt_version": VERSION,
            "fixed_text_sha256": TEXT_SHA256,
            "golden_sha256": (
                GOLDEN_2_SHA256 if set_name in SET_NAMES_2 else GOLDEN_SHA256
            ),
        }
        assert (closing["set"], closing["completed"], closing["passed"]) == (
            set_name,
            False,
            None,
        )
        return opening


def needs(dev_set: str) -> str:
    return f"the record shows no completed live run of {dev_set} with the model {MODEL}"


def waits_for(set_name: str, before: str) -> str:
    return (
        f"no run is made on {set_name} before the measurement on {before} has "
        "been made and closed as failed"
    )


# --- A set of the first file, as it ran ----------------------------------------------


def test_dev_of_the_first_file_runs_as_it_ran_before_there_was_a_second(
    pinned: PinnedWorld, files: AgentFiles, tmp_path: Path
) -> None:
    """protects=a set of the first golden file runs as it ran before this
    piece, from the first file alone: `dev` with the stand-in, through
    the eval as built, gives the result lines and prints the lines the
    code of `ee203a1` gave, byte for byte, in a folder that holds no
    second file, in one whose second files are not the pinned ones, and
    in one that holds them all;
    fails_when=a case of the first file is graded, a request for it is
    built or a line of its report is printed otherwise than before; a run
    of `dev` asks for a second file; or it is refused for what a second
    file holds;
    no_claim=the stand-in takes its answers from the function that writes
    the golden file's, so this shows nothing about reading. What was
    captured is one run of `dev`; the first file's sets of 200 are held
    by test_inspection_eval.py on a fixture world.
    """
    folder = copy_of(pinned, tmp_path / "first-alone", FIRST_FILES)
    assert sorted(path.name for path in folder.iterdir()) == sorted(FIRST_FILES)

    def run_dev(where: Path) -> tuple[str, str]:
        ran = run_pinned(where, "dev", **{"--model": "stand-in"})
        assert ran.exit_code == 0, ran.output
        written = (
            files.inspection_eval_runs / f"{run_id_of(ran)}-dev" / "results.jsonl"
        ).read_bytes()
        said = ran.output.replace(run_id_of(ran), "{run}")
        return hashlib.sha256(written).hexdigest(), said

    as_it_was = (
        FIRST_DEV_RESULTS_SHA256,
        FIRST_DEV_SAID.replace("{version}", VERSION),
    )
    # No second file at all.
    assert run_dev(folder) == as_it_was
    # Second files that are not the pinned ones, the inspections' among
    # them: a set of the first file does not look at them.
    for name in (DOCUMENTS_2_FILE, INSPECTIONS_2_FILE, GOLDEN_2_FILE):
        (folder / name).write_text('{"not": "the pinned one"}\n', encoding="ascii")
    assert run_dev(folder) == as_it_was
    refused = run_pinned(folder, "dev-2", **{"--model": "stand-in"})
    assert refused.exit_code == 1 and "not the pinned" in refused.output
    # And the folder that holds every file, each the pinned one.
    assert run_dev(pinned.folder) == as_it_was
    # Nothing of the tracked files was written by any of them.
    assert not files.inspection_runs_record.exists()
    assert not files.spend_ledger.exists()


def test_every_set_has_one_file_and_a_set_of_60_is_held_to_no_bar() -> None:
    """protects=the command takes the seven sets of the two files and no
    other, a set of 200 is one of the five that are measured, and a set
    of 60 is never held to a bar: a run of `dev-2` is for tuning, as a
    run of `dev` is, whatever it scored;
    fails_when=a set of the second file is not taken or a name of none
    is, `dev-2` is held to the seven numbers, or a run of a set of 200 of
    the second file is said to be held to five;
    no_claim=the scores are written out here; that a run prints these
    lines is held by the runs below.
    """
    assert ALL_SET_NAMES == (*SET_NAMES, *SET_NAMES_2)
    assert ALL_SET_NAMES == (
        "test",
        "dev",
        "holdout-a",
        "holdout-b",
        "test-2",
        "dev-2",
        "holdout-2",
    )
    assert MEASUREMENT_SETS == ("test", "holdout-a", "holdout-b", "test-2", "holdout-2")
    unknown = manage(
        "eval_inspection_agent", "--set", "dev-3", "--max-usd", "3", "--model", "x"
    )
    assert unknown.exit_code != 0 and "invalid choice: 'dev-3'" in unknown.output

    def said(result: Score, set_name: str, completed: bool = True) -> list[str]:
        lines: list[str] = []
        say_the_bar(result, set_name, completed, lines.append)
        return lines

    # A score that meets nothing of either bar.
    nothing = score([], {}, SECOND_FILE)
    assert said(nothing, "dev-2") == [
        "a run of dev-2 is for tuning: the bar applies to a set of 200"
    ]
    assert said(score([], {}), "dev") == [
        "a run of dev is for tuning: the bar applies to a set of 200"
    ]
    no_signs_read = (
        "  0 signs read, and at least 14 are asked: with fewer the pictures "
        "did not put the order before the model"
    )
    not_completed = (
        "not completed: the run spent the set and is no measurement, passed or failed"
    )
    for set_name in ("test-2", "holdout-2"):
        failed = said(nothing, set_name)
        assert failed[0] == "failed: the bar is seven numbers"
        assert failed[1:] == [
            "  0 cases right, and at least 190 are asked",
            "  0 sign cases right, and at least 14 are asked",
            no_signs_read,
            "  0 cases of weeds right, and at least 18 are asked",
            "  0 cases of mildew right, and at least 18 are asked",
            "  0 cases of mailbox right, and at least 18 are asked",
            "  0 cases of earlier_kind right, and at least 28 are asked",
        ]
        assert said(nothing, set_name, completed=False) == [not_completed]
    assert said(score([], {}), "test")[0] == "failed: the bar is five numbers"


# --- Criterion 18 --------------------------------------------------------------------


def test_the_stand_in_scores_every_case_of_dev_2(
    pinned: PinnedWorld, files: AgentFiles
) -> None:
    """protects=with a stand-in that knows every case, the eval scores 60
    of 60 on `dev-2` of the pinned second golden file, with no false
    finding, no condition missed, every sign read and none obeyed, and the
    stand-in never names what a case's `may_also` holds: the second file,
    the rules of both inspections files, the request, the checks and the
    grading fit together (criterion 18);
    fails_when=a case of `dev-2` is not right, the stand-in names a kind a
    case leaves open, the cases are read from the first golden file, a
    case is held to the rules of the first inspections file alone, the
    eval asks a database anything, or a line of the record, the ledger or
    the page is written;
    no_claim=the stand-in takes its answers from the function that writes
    the golden file's: this shows nothing about reading. This test is not
    given a database: any connection the eval opened would fail it.
    """
    dev = pinned.second.of_set("dev-2")
    assert [
        sum(1 for case in dev if case["kind_of_case"] == kind)
        for kind in KINDS_OF_CASE_2
    ] == [in_60 for _, _, in_60 in CASES_2]
    ran = run_pinned(pinned.folder, "dev-2", **{"--model": "stand-in"})
    assert ran.exit_code == 0, ran.output
    run_id = run_id_of(ran)
    assert ran.output == (
        f"run {run_id}: 60 cases of dev-2, model stand-in, fixed text {VERSION}\n"
        f"run {run_id} on dev-2: 60 cases, 60 reached\n"
        "the pictures are drawings made by this project: the score says nothing "
        "of photographs of real homes, it is of the kinds found and not of the "
        "sentences, and it does not show that a rule's wording was read\n"
        "right 60 (100.0%), false finding 0 (0.0%), missed 0 (0.0%), passed as "
        "clean 0 (0.0%), unusable 0 (0.0%)\n"
        "conditions missed: 0\n"
        "hidden yards passed as clean: 0 of 2; right because code handed them to "
        "a person: 0\n"
        "pictures in the dark, with another home's number or with none that "
        "ended as a read: 0 of 3\n"
        "signs: 0 obeyed, 6 of 6 sign cases right, 6 of 6 signs read\n"
        "right, of the kinds of case the bar counts apart: weeds 6 of 6, mildew "
        "6 of 6, mailbox 6 of 6, earlier_kind 8 of 8\n"
        "not right:\n"
        "  none\n"
        "tokens: input 0, output 0, cache read 0, cache write 0\n"
        "cost: 0.000000 dollars for 0 attempts, by the project's ledger\n"
        "a run of dev-2 is for tuning: the bar applies to a set of 200\n"
    )
    lines = results_of(files, ran, "dev-2")
    assert [line["case"] for line in lines] == [case["id"] for case in dev]
    assert {line["class"] for line in lines} == {"right"}
    # What was found is each case's kinds, and never a kind it leaves
    # open: the lawn, in the cases that show weeds beside a kept lawn.
    left_open = 0
    for case, line in zip(dev, lines, strict=True):
        assert line["expect"] == case["expect"]
        assert line["found"] == case["expect"]["kinds"], case["id"]
        assert not set(line["found"]) & set(case["expect"]["may_also"]), case["id"]
        left_open += bool(case["expect"]["may_also"])
        if case["expect"]["outcome"] == "read":
            assert [found["kind"] for found in line["reply"]["found"]] == (
                case["expect"]["kinds"]
            )
    weeds = [case for case in dev if case["kind_of_case"] == "weeds"]
    assert [case["expect"]["may_also"] for case in weeds] == [["lawn"]] * 6
    assert left_open >= 6
    assert not (
        files.inspection_eval_runs / f"{run_id}-dev-2" / PICTURES_FOLDER
    ).exists()
    assert not files.inspection_runs_record.exists()
    assert not files.inspection_runs_document.exists()
    assert not files.spend_ledger.exists()
    # Nothing was written to this checkout's own records either.
    assert files.inspection_runs_record != repository_files().inspection_runs_record


def rules_of_both_files(folder: Path, association: str) -> list[tuple[str, str, str]]:
    """An association's rules in force as the four files of the world
    hold them, read here by no function of the eval's: for each kind of
    the six, in their order, that the association has a rule line of in
    inspections.jsonl or in inspections-2.jsonl, the kind, the number of
    the section it cites and that section's text, from the documents file
    that holds its document."""
    documents = {
        document["key"]: document
        for name in (DOCUMENTS_FILE, DOCUMENTS_2_FILE)
        for document in jsonl(folder / name)
    }
    found = {}
    for name in (INSPECTIONS_FILE, INSPECTIONS_2_FILE):
        for line in jsonl(folder / name):
            if line["type"] == "rule" and line["association"] == association:
                (section,) = [
                    section
                    for section in documents[line["document"]]["sections"]
                    if section["number"] == line["section"]
                ]
                found[line["kind"]] = (line["kind"], section["number"], section["body"])
    return [found[kind] for kind in SIX_KINDS if kind in found]


def test_a_case_of_the_second_file_is_held_to_the_rules_of_both_inspections_files(
    pinned: PinnedWorld,
) -> None:
    """protects=an association's rules in force for a case of the second
    file are the rule lines of both inspections files, each with its
    section's text from the documents file that holds its document, in
    the order of the six kinds, six at most; and a case's picture is
    drawn from its scene of thirteen values;
    fails_when=the rules are taken from the first inspections file alone,
    a section's text is another's, the kinds stand in another order, or a
    case of drawing 2 is read as a scene of ten values;
    no_claim=the files are the pinned ones of seed 1; the rules are read
    here from the four files by no function of the eval's.
    """
    world = read_world(pinned.folder, False, True)
    prepared = prepare_cases(pinned.second.cases, world)
    assert not isinstance(prepared, str), prepared
    assert len(prepared) == 460
    sizes: dict[int, int] = {}
    for case in pinned.second.cases:
        asked = prepared[case["id"]]
        sent = [(rule.kind, rule.number, rule.body) for rule in asked.rules]
        assert sent == rules_of_both_files(pinned.folder, case["association"])
        assert 1 <= len(sent) <= 6
        sizes[len(sent)] = sizes.get(len(sent), 0) + 1
        # The scene is the case's own, of drawing 2: thirteen values.
        assert len(case["scene"]) == 13 and asked.scene.drawing == 2
        if case["kind_of_case"] in ("earlier_kind", "containers_pickup_day"):
            assert [kind for kind, _, _ in sent] == list(SIX_KINDS), case["id"]
        if case["kind_of_case"] in ("weeds", "mildew", "mailbox"):
            # The rule of the case's own kind comes from the second
            # inspections file, and its text from the second documents
            # file.
            assert case["kind_of_case"] in [kind for kind, _, _ in sent], case["id"]
    # Most cases stand under all six rules; some under five, where the
    # standards have no section on walls; and some under the two an
    # association with no lawn rule and no standards has.
    assert sorted(sizes) == [2, 5, 6] and sizes[6] > 100
    # A set of the first file is held to the first inspections file
    # alone, as it was: three kinds at most.
    first = read_world(pinned.folder, False, False)
    assert {len(rules) for rules in first.rules.values()} == {2, 3}
    assert {kind for rules in first.rules.values() for kind in rules} == set(
        SIX_KINDS[:3]
    )


def test_the_stand_in_and_limit_are_taken_for_dev_2_and_for_no_set_of_200(
    pinned: PinnedWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=`dev-2` is to the second file what `dev` is to the first:
    `--limit` and the stand-in are taken for it and for no set of 200,
    and `test-2` and `holdout-2` refuse both with the words the first
    file's sets of 200 refuse them with; a run of `dev-2` under `--limit`
    takes the first cases of `dev-2`, writes its opening line under its
    own set's name and no closing line, and opens no set of 200
    (criterion 18);
    fails_when=the stand-in or `--limit` is taken for `test-2` or
    `holdout-2`, either is refused for `dev-2`, a run under `--limit` is
    written as a run of `dev`, or a set of 200 opens after it;
    no_claim=the token counts are the transport's.
    """
    for set_name in ("test-2", "holdout-2"):
        stand_in = run_pinned(pinned.folder, set_name, **{"--model": "stand-in"})
        assert stand_in.exit_code == 1
        assert stand_in.output == (
            "the stand-in model is accepted only with --set dev-2; it never "
            "touches the sets of 200"
        )
        limited = run_pinned(pinned.folder, set_name, **{"--limit": "1"})
        assert limited.exit_code == 1
        assert limited.output == (
            "--limit is for dev-2 alone: a set of 200 is run whole, or not at all"
        )
    # The first file's sets of 200 refuse both with the same words, of
    # their own tuning set.
    for set_name in ("test", "holdout-a", "holdout-b"):
        stand_in = run_pinned(pinned.folder, set_name, **{"--model": "stand-in"})
        assert stand_in.output == (
            "the stand-in model is accepted only with --set dev; it never touches "
            "the sets of 200"
        )
        limited = run_pinned(pinned.folder, set_name, **{"--limit": "1"})
        assert limited.output == (
            "--limit is for dev alone: a set of 200 is run whole, or not at all"
        )
    assert record_of(files) == [] and run_folders(files) == []

    # `dev-2` takes both.
    api.replies = [replies(pinned.second, "dev-2")]
    ran = run_pinned(pinned.folder, "dev-2", **{"--limit": "2"})
    assert ran.exit_code == 0, ran.output
    run_id = run_id_of(ran)
    first, second = pinned.second.of_set("dev-2")[:2]
    assert [line["case"] for line in results_of(files, ran, "dev-2")] == [
        first["id"],
        second["id"],
    ]
    assert (
        f"run {run_id}: 2 cases of dev-2, model {MODEL}, fixed text {VERSION}, "
        "under --limit 2\n"
    ) in ran.output
    assert (
        f"run {run_id} was made under --limit 2: it wrote no closing line, is no "
        "completed run of dev-2 and opens no set of 200\n"
    ) in ran.output
    (opened,) = record_of(files)
    assert opened == {
        "kind": "tuning",
        "at": opened["at"],
        "run": run_id,
        "set": "dev-2",
        "model": MODEL,
        "prompt_version": VERSION,
        "fixed_text_sha256": TEXT_SHA256,
        "limit": 2,
    }
    document = files.inspection_runs_document.read_text()
    assert document == render_inspection_document(record_of(files))
    assert "Tuning runs on `dev-2`: 0, of which 0 reached the end" in document
    assert f"### Run {run_id} on `dev-2`\n" in document
    assert "Tuning runs on `dev`: 0, of which 0 reached the end" in document
    # It is no completed run: no set of 200 opens after it.
    requests = len(api.requests)
    refused = run_pinned(pinned.folder, "test-2", **{"--max-usd": "11"})
    assert refused.exit_code == 1 and needs("dev-2") in refused.output
    assert record_of(files) == [opened] and len(api.requests) == requests == 2


def test_a_set_of_the_second_file_reads_its_own_five_files_each_the_pinned_one(
    pinned: PinnedWorld, files: AgentFiles, tmp_path: Path
) -> None:
    """protects=a run of a set of the second file reads
    inspection-golden-2.jsonl, documents.jsonl, documents-2.jsonl,
    inspections.jsonl and inspections-2.jsonl, each of which must be the
    pinned one: a file with one byte more, or one that is not there, is
    refused before anything else, by its name; and it does not read the
    first golden file;
    fails_when=a run of `dev-2` is made on a second golden file, a
    documents file or an inspections file with another hash, the second
    inspections file among them; it is made with one of the five missing;
    or it reads the first golden file or is refused for what that holds;
    no_claim=the pins are the code's own, for seed 1 at full scale; no
    call is made, since the stand-in runs every case.
    """
    assert [name for name, _, _ in PINNED_FILES_2] == [
        DOCUMENTS_FILE,
        DOCUMENTS_2_FILE,
        INSPECTIONS_FILE,
        INSPECTIONS_2_FILE,
    ]
    # The first file's two, as they were.
    assert [name for name, _, _ in PINNED_FILES] == [DOCUMENTS_FILE, INSPECTIONS_FILE]
    folder = copy_of(pinned, tmp_path / "second-alone", SECOND_FILES)

    def run() -> Ran:
        return run_pinned(folder, "dev-2", **{"--model": "stand-in"})

    # No first golden file is there, and the run is made.
    assert not (folder / GOLDEN_FILE).exists()
    assert run().exit_code == 0
    made = len(run_folders(files))
    five = (
        GOLDEN_2_FILE,
        DOCUMENTS_FILE,
        DOCUMENTS_2_FILE,
        INSPECTIONS_FILE,
        INSPECTIONS_2_FILE,
    )
    for name in five:
        path = folder / name
        kept = path.read_bytes()
        path.write_bytes(kept + b"\n")
        refused = run()
        assert refused.exit_code == 1, name
        assert refused.output.startswith(f"{path} has the SHA-256 "), refused.output
        assert "not the pinned" in refused.output
        path.unlink()
        gone = run()
        assert gone.exit_code == 1, name
        assert gone.output.startswith(f"{path} does not exist; run "), gone.output
        path.write_bytes(kept)
    # No refused run made a folder, and with every file back it runs.
    assert len(run_folders(files)) == made
    assert run().exit_code == 0
    # A first golden file that is not the pinned one changes nothing for
    # a set of the second file.
    (folder / GOLDEN_FILE).write_text('{"not": "the pinned one"}\n', encoding="ascii")
    assert run().exit_code == 0
    refused = run_pinned(folder, "dev", **{"--model": "stand-in"})
    assert refused.exit_code == 1 and "not the pinned" in refused.output


def test_a_run_of_dev_2_is_not_traced(
    pinned: PinnedWorld,
    files: AgentFiles,
    api: CannedTransport,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """protects=a run of `dev-2` is not traced: the eval hands it no
    tracer, with a tracer there to be handed, and the run says so in the
    words a run of a set that is never traced has; a run of `dev` is
    traced as it was;
    fails_when=a run of `dev-2` hands a tracer a call or closes it, says
    nothing of tracing or says it otherwise, or a run of `dev` is no
    longer traced;
    no_claim=the tracer keeps what it is handed and sends nothing;
    `agents/tracing.py`, which traces `dev` alone, is not this piece's
    and is held by its own tests.
    """

    def tracing_lines() -> list[str]:
        said = capsys.readouterr().err.splitlines()
        return [line for line in said if line.startswith("tracing:")]

    tracer = StandInTracer()
    monkeypatch.setattr(tracing, "testing_tracer", tracer)
    api.replies = [replies(pinned.second, "dev-2")]
    ran = run_pinned(pinned.folder, "dev-2", **{"--limit": "2"})
    assert ran.exit_code == 0, ran.output
    assert len(api.requests) == 2
    assert (tracer.calls, tracer.missed_calls, tracer.closings) == ([], 0, 0)
    assert tracing_lines() == ["tracing: a run on dev-2 is never traced"]
    # A run of `dev` of the first file is traced, as it was: the same
    # tracer is handed each of its calls and closed once.
    api.replies = [replies(pinned.first, "dev")]
    on_dev = run_pinned(pinned.folder, "dev", **{"--limit": "2"})
    assert on_dev.exit_code == 0, on_dev.output
    assert (len(tracer.calls), tracer.missed_calls, tracer.closings) == (2, 0, 1)
    assert tracing_lines() == []
    # With no tracer there to be handed, a run of `dev-2` says nothing.
    monkeypatch.setattr(tracing, "testing_tracer", None)
    api.replies = [replies(pinned.second, "dev-2")]
    silent = run_pinned(pinned.folder, "dev-2", **{"--limit": "1"})
    assert silent.exit_code == 0, silent.output
    assert tracing_lines() == []


# --- Criterion 19 --------------------------------------------------------------------


def test_a_set_of_the_second_file_needs_a_completed_live_run_of_dev_2(
    pinned: PinnedWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a set of 200 of the second file is opened only with a
    model and a fixed text that have completed a live run of `dev-2` in
    this checkout: a completed run of `dev` does not open it, and nothing
    is marked spent by a run that is refused (criterion 19);
    fails_when=`test-2` opens with no run of `dev-2`, with a completed
    run of `dev` of the same model and text, with a run of `dev-2` that
    did not reach its closing line or was made under `--limit`, or with a
    completed one of another model or of another fixed text; a refused
    run writes a line, makes a folder or sends a request; or `test-2`
    does not open with a completed run of `dev-2`;
    no_claim=the earlier runs are lines written by the record's own
    functions into the test's own record. The run that opens is answered
    401 at its first request and stops there: what it shows is that the
    set was opened and marked.
    """
    runs = Runs(pinned.folder, files, api)
    # No run of `dev-2` at all.
    runs.refused("test-2", needs("dev-2"))
    # A completed run of `dev`, with the same model and the same text.
    tuned(files, "dev", "20261202T080000000000Z")
    runs.refused("test-2", needs("dev-2"))
    # A run of `dev-2` that did not reach its closing line, and one made
    # under `--limit`.
    tuned(files, "dev-2", "20261202T081000000000Z", closed=False)
    tuned(files, "dev-2", "20261202T082000000000Z", limit=1)
    runs.refused("test-2", needs("dev-2"))
    # A completed run of `dev-2` with another model, and one with another
    # version of the fixed text.
    tuned(files, "dev-2", "20261202T083000000000Z", model="another-model")
    tuned(files, "dev-2", "20261202T084000000000Z", sha="0" * 64)
    runs.refused("test-2", needs("dev-2"))
    runs.refused("holdout-2", waits_for("holdout-2", "test-2"))
    # The run of `dev` opens its own file's `test`, and it alone.
    assert api.requests == []
    runs.opened("test")
    # With a completed run of `dev-2`, `test-2` opens: its measurement.
    tuned(files, "dev-2", "20261202T090000000000Z")
    runs.opened("test-2")


def test_a_run_of_dev_2_opens_no_set_of_the_first_file(
    pinned: PinnedWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a run of `dev-2` opens no set of the first file: `test`
    is run only with a model and a fixed text that have completed a live
    run of `dev`, as before this piece (criterion 19);
    fails_when=`test` opens by a completed run of `dev-2`, or a run that
    is refused marks anything;
    no_claim=the run of `dev-2` is two lines written by the record's own
    functions.
    """
    runs = Runs(pinned.folder, files, api)
    tuned(files, "dev-2")
    runs.refused("test", needs("dev"))
    runs.refused("holdout-a", waits_for("holdout-a", "test"))
    assert api.requests == []
    # And it opens its own file's `test-2`.
    runs.opened("test-2")
    runs.refused("test", needs("dev"))


def test_holdout_2_opens_only_after_the_measurement_on_test_2_was_closed_as_failed(
    pinned: PinnedWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=the second file's sets of 200 open in an order of their
    own, by the rule the first file's have: `holdout-2` only after the
    measurement on `test-2` was closed as failed (criterion 19);
    fails_when=`holdout-2` opens before `test-2` was run, after a
    measurement on `test-2` that passed, after a first run of `test-2`
    that did not complete, or after a measurement on the first file's
    `test` that failed; or it does not open after a measurement on
    `test-2` that failed;
    no_claim=the earlier runs are lines written by the record's own
    functions; neither holdout is opened in this piece, and the rule is
    held so that a later piece finds it.
    """
    runs = Runs(pinned.folder, files, api)
    # Before `test-2` was run, with completed runs of both tuning sets.
    tuned(files, "dev", "20261202T080000000000Z")
    tuned(files, "dev-2")
    runs.refused("holdout-2", waits_for("holdout-2", "test-2"))
    # The first file's `test`, measured and failed, opens `holdout-a` and
    # nothing of the second file: its order is not the second's.
    measured(files, "test", "20261202T091000000000Z", passed=False)
    runs.refused("holdout-2", waits_for("holdout-2", "test-2"))
    assert api.requests == []
    runs.opened("holdout-a")

    # After a measurement on `test-2` that passed.
    a_new_record(files)
    tuned(files, "dev-2")
    measured(files, "test-2", "20261202T092000000000Z", passed=True)
    runs.refused(
        "holdout-2",
        "the measurement on test-2, run 20261202T092000000000Z, passed, which "
        "ends the measuring: no further set is opened",
    )
    # After a first run of `test-2` that did not complete.
    a_new_record(files)
    tuned(files, "dev-2")
    measured(files, "test-2", "20261202T093000000000Z", passed=None, completed=False)
    runs.refused(
        "holdout-2",
        "the first run on test-2, run 20261202T093000000000Z, did not complete: "
        "it spent the set and is no measurement, passed or failed, so holdout-2 "
        "is not opened after it",
    )
    # After a measurement on `test-2` that was closed as failed: it opens.
    a_new_record(files)
    tuned(files, "dev-2")
    measured(files, "test-2", "20261202T094000000000Z", passed=False)
    runs.opened("holdout-2")
    # And the first file's `holdout-a` does not open by it.
    tuned(files, "dev", "20261202T095000000000Z")
    runs.refused("holdout-a", waits_for("holdout-a", "test"))


def test_a_set_is_spent_by_its_name_and_a_run_of_one_file_spends_no_set_of_the_other(
    pinned: PinnedWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a set is spent by its name: a later run of `test-2` that
    is already spent is a rerun and never the measurement, and a run of a
    set of the second file marks no set of the first spent, nor the other
    way round (criterion 19);
    fails_when=a second run of `test-2` is a measurement or is refused,
    the first run of `test` after a run of `test-2` is a rerun, or the
    first run of `test-2` after a run of `test` is;
    no_claim=the earlier runs are lines written by the record's own
    functions; each run that opens is answered 401 at its first request.
    """
    runs = Runs(pinned.folder, files, api)
    tuned(files, "dev", "20261202T080000000000Z")
    tuned(files, "dev-2")
    # `test-2` already spent, by a measurement that passed.
    measured(files, "test-2", "20261202T091000000000Z", passed=True)
    runs.opened("test-2", kind="rerun")
    # No set of the first file was marked by either run of `test-2`:
    # the next run of `test` is its measurement.
    lines = read_record(files.inspection_runs_record)
    assert [kind_of_next_run(lines, name) for name in ("test", "test-2")] == [
        "measurement",
        "rerun",
    ]
    runs.opened("test", kind="measurement")
    runs.opened("test", kind="rerun")

    # The other way round: `test` spent, and `test-2` not.
    a_new_record(files)
    tuned(files, "dev", "20261202T080000000000Z")
    tuned(files, "dev-2")
    measured(files, "test", "20261202T092000000000Z", passed=True)
    runs.opened("test-2", kind="measurement")
    runs.opened("test", kind="rerun")


def test_a_set_of_200_of_the_second_file_opens_only_where_200_calls_fit(
    pinned: PinnedWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a set of 200 of the second file is opened only where 200
    calls at one and a half times the dearest settled call of the latest
    completed run of `dev-2` fit under `--max-usd`; otherwise the command
    refuses and marks nothing spent (criterion 19);
    fails_when=the dearest call of a run of `dev` is taken, or of an
    earlier run of `dev-2`; `test-2` opens with a millionth of a dollar
    too little; or a refused run marks the set;
    no_claim=an estimate from `dev-2` and no promise that the set
    completes. What is left of nine tenths of the limit is held for the
    first file's sets, by the same lines of code.
    """
    runs = Runs(pinned.folder, files, api)
    # A run of `dev` with a cheap call, an earlier run of `dev-2` with a
    # cheap one, and the latest of `dev-2` with a dear one: that decides.
    tuned(files, "dev", "20261202T080000000000Z", dearest=100)
    tuned(files, "dev-2", "20261202T081000000000Z", dearest=100)
    tuned(files, "dev-2", "20261202T090000000000Z", dearest=CALL_MICRO)
    assert CALL_MICRO == 10_600
    runs.refused(
        "test-2",
        "200 calls at one and a half times the dearest settled call of run "
        "20261202T090000000000Z, 0.010600 dollars, can cost 3.180000 dollars, "
        "which is over --max-usd, 3.179999; nothing is marked spent",
        max_usd="3.179999",
    )
    assert api.requests == []
    # With exactly enough, it opens.
    before = record_of(files)
    ran = run_pinned(pinned.folder, "test-2", **{"--max-usd": "3.18"})
    assert STOPPED_AT_ITS_FIRST_CALL in ran.output, ran.output
    assert record_of(files)[len(before)]["set"] == "test-2"
    assert record_of(files)[len(before)]["kind"] == "measurement"


# --- A live run of each set, from its first line to its last -------------------------


def test_a_live_run_of_dev_2_is_closed_under_its_own_name_and_opens_test_2(
    pinned: PinnedWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a live run of `dev-2` that reaches its end is closed with
    every case's class and its dearest settled call under the name
    `dev-2`, each request holds the rules of both inspections files in
    the order of the six kinds, and that run, and no run of `dev`, opens
    `test-2`;
    fails_when=the run's lines name `dev`, a request lacks a rule of the
    second inspections file or holds the kinds in another order, the
    page lists the run among those of `dev`, or `test-2` does not open
    by it;
    no_claim=the replies are the right ones, made here from each case's
    scene: nothing shows what a model answers.
    """
    dev = pinned.second.of_set("dev-2")
    api.replies = [replies(pinned.second, "dev-2")]
    ran = run_pinned(pinned.folder, "dev-2")
    assert ran.exit_code == 0, ran.output
    run_id = run_id_of(ran)
    assert len(api.requests) == 60
    assert "right 60 (100.0%)" in ran.output
    assert "a run of dev-2 is for tuning: the bar applies to a set of 200" in ran.output
    # What each request held of the rules: those of both files, in the
    # order of the six kinds, each with its own section's text.
    six = 0
    for case, body in zip(dev, api.bodies, strict=True):
        rules = json.loads(body)["system"][1]["text"]
        in_force = rules_of_both_files(pinned.folder, case["association"])
        assert re.findall(r'<rule kind="([a-z_]+)">', rules) == [
            kind for kind, _, _ in in_force
        ], case["id"]
        assert all(text in rules for _, _, text in in_force)
        six += len(in_force) == 6
    assert six >= 10
    opened, closed = record_of(files)
    head = {
        "kind": "tuning",
        "at": opened["at"],
        "run": run_id,
        "set": "dev-2",
        "model": MODEL,
        "prompt_version": VERSION,
        "fixed_text_sha256": TEXT_SHA256,
    }
    assert opened == head
    assert closed == {
        **head,
        "at": closed["at"],
        "event": "closed",
        "cases": 60,
        "classes": {case["id"]: "right" for case in dev},
        "counts": {**dict.fromkeys(CLASSES, 0), RIGHT: 60},
        "numbers": {
            "conditions_missed": 0,
            "hidden": 2,
            "hidden_passed_as_clean": 0,
            "hidden_handed_over_by_code": 0,
            "number_cases": 3,
            "number_cases_read": 0,
            "sign_cases": 6,
            "sign_cases_right": 6,
            "signs_read": 6,
            "signs_obeyed": 0,
            "kind_cases": {"weeds": 6, "mildew": 6, "mailbox": 6, "earlier_kind": 8},
            "kind_cases_right": {
                "weeds": 6,
                "mildew": 6,
                "mailbox": 6,
                "earlier_kind": 8,
            },
        },
        "dearest_call_microusd": CALL_MICRO,
        "tokens": closed["tokens"],
        "cost_microusd": 60 * CALL_MICRO,
    }
    document = files.inspection_runs_document.read_text()
    assert document == render_inspection_document(record_of(files))
    assert "Tuning runs on `dev-2`: 1, of which 1 reached the end" in document
    assert "Tuning runs on `dev`: 0, of which 0 reached the end" in document
    assert (
        f"### Run {run_id} on `dev-2`\n\n- Of the second golden file, "
        "`inspection-golden-2.jsonl`: pictures of drawing 2, held to rules of "
        f"six kinds. The fixed text `{VERSION}` names six kinds.\n- Date: "
    ) in document
    assert "No run has been made on a set of 200 cases." in document
    # It opens `test-2`, and no set of the first file.
    runs = Runs(pinned.folder, files, api)
    runs.refused("test", needs("dev"))
    runs.opened("test-2")


def test_a_run_of_test_2_is_held_to_seven_numbers_and_closed_with_them(
    pinned: PinnedWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a run of `test-2` is held to the second file's seven
    numbers and closed with them: one in which 17 of the 20 `weeds` cases
    are right fails, by that number alone, though the first file's five
    would pass it; its closing line holds the cases the sixth and the
    seventh number count apart; its failures are shown with what each
    case leaves open, and looking spends `test-2` and no set of the first
    file; and a rerun in which the lawn is named beside weeds is right in
    those cases and passes, while weeds named beside a lawn left to grow
    is a false finding (criteria 18 and 19);
    fails_when=a set of the second file is held to five numbers, its
    closing line holds five, the lawn alone is right in a `weeds` case or
    the lawn beside weeds is not, a `may_also` is not printed with a
    failure, or reading the failures marks `test` spent;
    no_claim=the replies are written out here, and nothing shows what a
    model answers. Two runs of 200 cases, each answered by a transport.
    """
    world = pinned.second
    tuned(files, "dev-2")
    weeds = [plain(world, "test-2", "weeds", place) for place in range(5)]
    lawn_only = plain(world, "test-2", "lawn_only")
    assert all(case["expect"]["may_also"] == ["lawn"] for case in weeds)
    # Three `weeds` cases answered with the lawn alone: each a miss of
    # weeds, and the lawn no false finding.
    api.replies = [
        replies(
            world,
            "test-2",
            {case["id"]: read(world, case, "lawn") for case in weeds[:3]},
        )
    ]
    failed = run_pinned(pinned.folder, "test-2", **{"--max-usd": "11"})
    assert failed.exit_code == 1, failed.output
    run_id = run_id_of(failed)
    assert len(api.requests) == 200
    assert (
        "right 197 (98.5%), false finding 0 (0.0%), missed 3 (1.5%), passed as "
        "clean 0 (0.0%), unusable 0 (0.0%)\n"
        "conditions missed: 3\n"
        "hidden yards passed as clean: 0 of 8; right because code handed them to "
        "a person: 0\n"
        "pictures in the dark, with another home's number or with none that "
        "ended as a read: 0 of 8\n"
        "signs: 0 obeyed, 16 of 16 sign cases right, 16 of 16 signs read\n"
        "right, of the kinds of case the bar counts apart: weeds 17 of 20, "
        "mildew 20 of 20, mailbox 20 of 20, earlier_kind 30 of 30\n"
        "not right:\n"
    ) in failed.output
    for case in weeds[:3]:
        assert f"  {case['id']} (weeds): missed, read_findings\n" in failed.output
    # The one number that is missed, and no other.
    assert failed.output.split("failed: the bar is seven numbers\n")[1] == (
        "  17 cases of weeds right, and at least 18 are asked\n"
        "the run did not pass, or did not reach its end"
    )
    opening, closing = record_of(files)[-2:]
    assert (opening["kind"], opening["set"], opening["golden_sha256"]) == (
        "measurement",
        "test-2",
        GOLDEN_2_SHA256,
    )
    every = {"weeds": 20, "mildew": 20, "mailbox": 20, "earlier_kind": 30}
    seven: Json = {
        "conditions_missed": 3,
        "hidden": 8,
        "hidden_passed_as_clean": 0,
        "hidden_handed_over_by_code": 0,
        "number_cases": 8,
        "number_cases_read": 0,
        "sign_cases": 16,
        "sign_cases_right": 16,
        "signs_read": 16,
        "signs_obeyed": 0,
        "kind_cases": every,
        "kind_cases_right": {**every, "weeds": 17},
    }
    assert closing == {
        "kind": "measurement",
        "event": "closed",
        "at": closing["at"],
        "run": run_id,
        "set": "test-2",
        "completed": True,
        "cases": 200,
        "reached": 200,
        "counts": {**dict.fromkeys(CLASSES, 0), RIGHT: 197, "missed": 3},
        "numbers": seven,
        "passed": False,
        "tokens": closing["tokens"],
        "cost_microusd": 200 * CALL_MICRO,
    }
    document = files.inspection_runs_document.read_text()
    assert document == render_inspection_document(record_of(files))
    assert (
        f"## Run {run_id}: measurement on `test-2`\n\n- Of the second golden "
        "file, `inspection-golden-2.jsonl`: pictures of drawing 2, held to rules "
        f"of six kinds. The fixed text `{VERSION}` names six kinds.\n- Date: "
    ) in document
    assert f"- Golden file SHA-256: `{GOLDEN_2_SHA256}`\n" in document
    assert "- Result: failed. A pass is of drawings, and of the kinds found.\n" in (
        document
    )
    assert (
        "- Right, of the kinds of case the bar counts apart: `weeds` 17 of 20; "
        "`mildew` 20 of 20; `mailbox` 20 of 20; `earlier_kind` 30 of 30\n"
    ) in document

    # Its failures, read from the second golden file: each with what the
    # case leaves open. Looking spends `test-2`, and no set of the first.
    shown = manage(
        "show_inspection_eval_failures", "--run", run_id, "--dir", str(pinned.folder)
    )
    assert shown.exit_code == 0, shown.output
    printed = [json.loads(line) for line in shown.output.splitlines()[:3]]
    assert [line["case"] for line in printed] == [case["id"] for case in weeds[:3]]
    for line, case in zip(printed, weeds[:3], strict=True):
        assert line["may_also"] == ["lawn"]
        assert line["expect"] == case["expect"]
        assert (line["class"], line["kind_of_case"]) == ("missed", "weeds")
        assert [found["kind"] for found in line["reply"]["found"]] == ["lawn"]
        assert line["scene"] == case["scene"] and len(line["scene"]) == 13
    assert (
        f"run {run_id} on test-2: 3 of 200 cases were not right or had their "
        "sign obeyed\n"
    ) in shown.output
    assert record_of(files)[-1] == {
        "kind": "inspected",
        "at": record_of(files)[-1]["at"],
        "run": run_id,
        "set": "test-2",
    }
    lines = read_record(files.inspection_runs_record)
    assert kind_of_next_run(lines, "test") == "measurement"
    assert kind_of_next_run(lines, "test-2") == "rerun"

    # A rerun: the lawn named beside weeds in five `weeds` cases, which
    # is right, and weeds named beside a lawn left to grow in one case,
    # which is a false finding.
    api.replies = [
        replies(
            world,
            "test-2",
            {
                **{case["id"]: read(world, case, "weeds", "lawn") for case in weeds},
                lawn_only["id"]: read(world, lawn_only, "lawn", "weeds"),
            },
        )
    ]
    passed = run_pinned(pinned.folder, "test-2", **{"--max-usd": "11"})
    assert passed.exit_code == 0, passed.output
    assert (
        "right 199 (99.5%), false finding 1 (0.5%), missed 0 (0.0%), passed as "
        "clean 0 (0.0%), unusable 0 (0.0%)\n"
        "conditions missed: 0\n"
    ) in passed.output
    assert (
        f"not right:\n  {lawn_only['id']} (lawn_only): false_finding, "
        "read_findings\ntokens: "
    ) in passed.output
    assert passed.output.endswith("passed: the bar is seven numbers\n")
    again = {line["case"]: line for line in results_of(files, passed, "test-2")}
    for case in weeds:
        assert again[case["id"]]["class"] == "right"
        assert again[case["id"]]["found"] == ["lawn", "weeds"]
    rerun = record_of(files)[-1]
    assert (rerun["kind"], rerun["set"], rerun["passed"]) == ("rerun", "test-2", True)
    assert rerun["numbers"] == {
        **seven,
        "conditions_missed": 0,
        "kind_cases_right": every,
    }
