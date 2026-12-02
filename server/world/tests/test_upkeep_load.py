"""The loads and the checks of the world's second files, and the loads of
its first files beside them ("Loading and verifying" and criteria 10 and
12 of docs/specs/m4-7-3-three-more-kinds.md): `load_documents --file
documents-2.jsonl` and `load_inspections --file inspections-2.jsonl` on a
freshly loaded small world, twice; each of the two commands without its
option, which is to send what it sent before this piece; and
`verify_documents` and `verify_inspections` with `--also` and without.

Every test that takes the database loads seed 1's small world into a
company of its own, inside the test's transaction, and runs the commands
the way `manage.py` does. Every such test here is rolled back. What a
copy does where a visitor's row stands in a load's way is in
test_upkeep_copies.py.
"""

import hashlib
import inspect
import json
import re
from pathlib import Path
from typing import Any

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.tests.world import table_counts
from audit.models import AuditEntry
from documents.models import Document
from inspections.models import InspectionRound, InspectionRule
from tenancy.context import set_company
from world import demo, documents_load, inspections_load
from world.documents import DOCUMENTS_FILE, FACTS_FILE
from world.documents import REPORT_FILE as DOCUMENTS_REPORT_FILE
from world.generator import EVENTS_FILE, WORLD_FILE, dump_line
from world.inspections import INSPECTIONS_FILE
from world.inspections import REPORT_FILE as INSPECTIONS_REPORT_FILE
from world.loader import ID_MAP_FILE, LOAD_REPORT_FILE
from world.tests.conftest import Written
from world.tests.inspecting import (
    COMMANDS,
    LOADER,
    SMALL_COMMANDS,
    SMALL_ROWS,
    WALKED,
    Draws,
    row_counts,
    table_rows,
)
from world.tests.loading import Ran, read_id_map, read_json, read_world, run
from world.tests.replaying import copy_dir, loaded_dir
from world.tests.test_documents_load import stored as stored_documents
from world.tests.test_inspections_load import stored as stored_inspections
from world.tests.upkeeping import (
    DOCUMENTS_2_REPORT,
    FULL_COMMANDS_2,
    FULL_LINES_2,
    FULL_STANDARDS,
    INSPECTIONS_2_REPORT,
    NEW_KINDS,
    ROUND_FROM,
    ROUND_KEY,
    SMALL_COMMANDS_2,
    SMALL_LINES_2,
    SMALL_ROWS_2,
    SMALL_STANDARDS,
    Json,
    counted,
    ended_well,
    first_files_loaded,
    load_round,
    load_standards,
    read_lines,
    standards_title,
    verify_both_documents,
    verify_both_inspections,
    with_built_files,
    write_built_files,
)
from world.upkeep import DOCUMENTS_2_FILE, INSPECTIONS_2_FILE

RECORD_DOCUMENT = "record_document"
# Who recorded every row of a load: the system, and no person.
SYSTEM = ("system", None)
DEAD = "01960000-0000-7000-8000-00000000dead"
# Anything that reads as an id: no payload that is held by its digest may
# still hold one, since an id is another on every load.
AN_ID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")

# What a load of each first file sent on the small world of seed 1 before
# this piece: how many commands, and the SHA-256 of the list of them, in
# the order they were sent, each as its command, its idempotency key and
# the SHA-256 of its payload with every id written as the key of its row.
# Taken from the tree at `9b1487d`, before `--file` was added, by this
# file's own reading, `sent`, with both second files in the folder.
SENT_BEFORE = {
    "load_documents": (
        17,
        "6d8fe8b3f902ef83d0f680116a003774e24d66cf9efe520783485225a3ad67b4",
    ),
    "load_inspections": (
        243,
        "a9d861f8568a9d48a895dce02286b7299ac0a1de87b9a130f0a444193dc25677",
    ),
}
# The names each report of a first file holds, and no other; and the
# three a report of a second file holds beside them.
FIRST_REPORTS = {
    DOCUMENTS_REPORT_FILE: [
        "commands_executed",
        "commands_issued",
        "commands_replayed",
        "documents",
    ],
    INSPECTIONS_REPORT_FILE: [
        "commands_executed",
        "commands_issued",
        "commands_replayed",
        "rows",
        "violations",
    ],
}
SECOND_NAMES = ["commands_refused", "lines_passed_over", "passed_over"]
NOT_THE_WORLDS = "is not what the world's files in"
# What the two checks say of a row no file they are held to holds.
ONE_FILE_OF_DOCUMENTS = (
    "a document of the world's associations that documents.jsonl does not hold"
)
NEITHER_FILE_OF_DOCUMENTS = (
    "a document of the world's associations that neither documents.jsonl nor "
    "documents-2.jsonl holds"
)
ONE_FILE_OF_INSPECTIONS = "of the company that inspections.jsonl does not hold"
NEITHER_FILE_OF_INSPECTIONS = (
    "of the company that neither inspections.jsonl nor inspections-2.jsonl holds"
)
# What the check of both files of inspections counts on the small world:
# the first file's rows and the second's.
BOTH_FILES = (
    "13 rule lines, 3 rounds, 210 photographs, 16 findings, 14 violations, "
    "15 notices and 2 closings are in the database as written"
)


def sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode("ascii")


def _counts(company_id: str) -> dict[str, int]:
    set_company(company_id)
    return table_counts()


def audit_count() -> int:
    return AuditEntry.objects.count()


@pytest.fixture(scope="session")
def built(tmp_path_factory: pytest.TempPathFactory, small_world: Written) -> Path:
    """Seed 1's small world.json with the five files the commands write
    beside it, the two second files among them. No test writes here."""
    return write_built_files(
        tmp_path_factory.mktemp("upkeep-load-built"), small_world.folder / WORLD_FILE
    )


@pytest.fixture(scope="session")
def full_built(tmp_path_factory: pytest.TempPathFactory, full_world: Written) -> Path:
    """The same for seed 1 at full scale, where each of the commands fails
    unless its files are the pinned ones. No test writes here."""
    return write_built_files(
        tmp_path_factory.mktemp("upkeep-load-full"), full_world.folder / WORLD_FILE
    )


@pytest.fixture
def fresh(
    tmp_path: Path, small_world: Written, built: Path, staff_password: str, db: None
) -> Path:
    """A folder with seed 1's small world, loaded, and its five files
    beside it: nothing but the world is in the database."""
    return with_built_files(loaded_dir(tmp_path, small_world), built)


@pytest.fixture
def loaded(fresh: Path) -> Path:
    """The same folder with the documents and the inspections of the
    first files recorded: what a copy holds before its second files are
    loaded."""
    return first_files_loaded(fresh)


# --- Without the option ----------------------------------------------------------------


def names_of(folder: Path) -> dict[str, str]:
    """For every id the loads of a folder gave or were given, the key of
    its row: an association's and a home's from id-map.json, a document's
    from the documents' reports, and a line's row and a violation from
    the inspections' reports."""
    ids = read_id_map(folder)
    named: dict[str, str] = {}
    for table in ("associations", "units"):
        named.update({row_id: key for key, row_id in ids[table].items()})
    for report, tables in (
        (DOCUMENTS_REPORT_FILE, ("documents",)),
        (DOCUMENTS_2_REPORT, ("documents",)),
        (INSPECTIONS_REPORT_FILE, ("rows", "violations")),
        (INSPECTIONS_2_REPORT, ("rows", "violations")),
    ):
        if (folder / report).exists():
            held = read_json(folder / report)
            for table in tables:
                named.update({row_id: key for key, row_id in held[table].items()})
    return named


def by_key(value: Any, named: dict[str, str]) -> Any:
    """A payload with every id written as the key of its row."""
    if isinstance(value, dict):
        return {name: by_key(held, named) for name, held in value.items()}
    if isinstance(value, list):
        return [by_key(held, named) for held in value]
    if isinstance(value, str):
        found = named.get(value, value)
        assert not AN_ID.match(found), f"an id that no report names: {value}"
        return found
    return value


def sent(folder: Path, commands: list[str]) -> list[list[str]]:
    """Every call of `commands` in the audit log of the company that is
    set, oldest first: its command, its idempotency key and the SHA-256
    of its payload with every id written as the key of its row."""
    named = names_of(folder)
    return [
        [
            entry.command_name,
            entry.idempotency_key or "",
            sha256(canonical(by_key(entry.payload, named))),
        ]
        for entry in AuditEntry.objects.filter(command_name__in=commands).order_by("id")
    ]


def one_line_of_counts(ran: Ran, folder: Path, counts: str) -> None:
    """A load of a first file printed its one line, as it did before
    this piece, and nothing else."""
    assert ran.exit_code == 0, ran.output
    assert re.fullmatch(
        re.escape(f"{folder}: {counts}, in ") + r"[0-9]+\.[0-9]{3} seconds\n",
        ran.output,
    ), ran.output


@pytest.mark.django_db
def test_a_load_without_the_option_sends_what_it_sent_before_this_piece(
    fresh: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=rule 4 of the piece and criterion 10: no step of the demo
    that exists loads anything it did not load. `load_documents` and
    `load_inspections` without `--file` send the commands they sent
    before this piece, with the same payloads, under the same keys, in
    the same order, with both second files beside the first, and the two
    checks without `--also` pass on what they left;
    fails_when=either load sends one command more or less than it sent at
    `9b1487d`, another command, another payload, another key or another
    order; a call is not the system actor's or not carried out; either
    load writes a report of another name or another shape than its own,
    or a report of a second file; either prints another line than its one
    line of counts; the inspections' load draws another number of
    pictures than 200; a second run executes a command, writes an audit
    entry or draws a picture; a document or a row of a second file is in
    the database after them; or a check without `--also` fails, or prints
    another line than it printed;
    no_claim=seed 1, small scale. The list is read from the audit log,
    which holds one entry for each call that was not a replay, in the
    order of the entries' ids, and is held by a digest taken before the
    change, with the tree at `9b1487d`: a payload's ids, which differ on
    every load, are written as the keys of their rows first. The six
    files of the two loaders did not differ between `87e15e8` and
    `9b1487d`; what the code of `87e15e8` sent was not run here.
    """
    ids = read_id_map(fresh)
    company = ids["company"]
    set_company(company)
    before = _counts(company)
    draws = Draws(monkeypatch)
    documents = read_lines(fresh / DOCUMENTS_FILE)
    lines = read_lines(fresh / INSPECTIONS_FILE)
    assert (len(documents), len(lines)) == (17, SMALL_COMMANDS)
    # The keys a load gives its calls today, in file order.
    keys = {
        "load_documents": [
            f"world:1:small:{RECORD_DOCUMENT}:{document['key']}"
            for document in documents
        ],
        "load_inspections": [
            f"world:1:small:{COMMANDS[line['type']]}:{line['key']}" for line in lines
        ],
    }

    lists = {}
    for command, report, commands in (
        ("load_documents", DOCUMENTS_REPORT_FILE, [RECORD_DOCUMENT]),
        ("load_inspections", INSPECTIONS_REPORT_FILE, list(COMMANDS.values())),
    ):
        count = len(keys[command])
        ran = run(command, fresh)
        one_line_of_counts(
            ran, fresh, f"issued {count} commands, executed {count}, replayed 0"
        )
        calls = sent(fresh, commands)
        lists[command] = calls
        assert [key for _, key, _ in calls] == keys[command]
        entries = AuditEntry.objects.filter(command_name__in=commands)
        assert set(entries.values_list("actor_type", "actor_id", "outcome")) == {
            (*SYSTEM, "executed")
        }
        # Its own report, in its own shape, and no report of a second file.
        held = read_json(fresh / report)
        assert sorted(held) == FIRST_REPORTS[report]
        assert (
            held["commands_issued"],
            held["commands_executed"],
            held["commands_replayed"],
        ) == (count, count, 0)
        assert (fresh / report).read_bytes() == dump_line(held).encode("ascii")
    assert {
        command: (len(calls), sha256(canonical(calls)))
        for command, calls in lists.items()
    } == SENT_BEFORE
    assert draws.callers == [LOADER] * 200
    assert not (fresh / DOCUMENTS_2_REPORT).exists()
    assert not (fresh / INSPECTIONS_2_REPORT).exists()

    # Nothing of a second file is in the database: the rows are those of
    # the first files and no other.
    assert row_counts() == SMALL_ROWS
    after = _counts(company)
    assert after == {
        **before,
        **SMALL_ROWS,
        "document": 17,
        "document_section": sum(len(document["sections"]) for document in documents),
        "command_result": before["command_result"] + 17 + SMALL_COMMANDS,
        "audit_entry": before["audit_entry"] + 17 + SMALL_COMMANDS,
    }
    assert not Document.objects.filter(title__startswith="Standards for").exists()
    assert not InspectionRule.objects.filter(kind__in=NEW_KINDS).exists()
    assert not InspectionRound.objects.filter(walked_on=ROUND_FROM).exists()
    # The two checks, without `--also`, say what they said.
    sections = sum(len(document["sections"]) for document in documents)
    checked = run("verify_documents", fresh)
    assert checked.exit_code == 0, checked.output
    assert checked.output == (
        f"{fresh}: 17 documents and {sections} sections are in the database as "
        "written\n"
    )
    checked = run("verify_inspections", fresh)
    assert checked.exit_code == 0, checked.output
    assert checked.output == (
        f"{fresh}: 8 rule lines, 2 rounds, 200 photographs, 16 findings, "
        "14 violations, 15 notices and 2 closings are in the database as written\n"
    )

    # A second run of each executes nothing, writes nothing and draws
    # nothing: every call is a replay of the same call under the same key.
    draws.clear()
    for command, count in (("load_documents", 17), ("load_inspections", 243)):
        ran = run(command, fresh)
        one_line_of_counts(
            ran, fresh, f"issued {count} commands, executed 0, replayed {count}"
        )
    assert _counts(company) == after
    assert draws.callers == []
    for command in ("verify_documents", "verify_inspections"):
        replayed = run(command, fresh, "--expect-replay")
        assert replayed.exit_code == 0, replayed.output
    assert not (fresh / DOCUMENTS_2_REPORT).exists()
    assert not (fresh / INSPECTIONS_2_REPORT).exists()


# --- The loads of the second files -----------------------------------------------------


def second_keys(folder: Path) -> dict[str, list[str]]:
    """The idempotency keys a load of each second file sends its calls
    under, in file order: those the loader gives a document and a line
    today."""
    return {
        DOCUMENTS_2_FILE: [
            f"world:1:small:{RECORD_DOCUMENT}:{document['key']}"
            for document in read_lines(folder / DOCUMENTS_2_FILE)
        ],
        INSPECTIONS_2_FILE: [
            f"world:1:small:{COMMANDS[line['type']]}:{line['key']}"
            for line in read_lines(folder / INSPECTIONS_2_FILE)
        ],
    }


@pytest.mark.django_db
def test_the_second_files_load_once_and_a_second_load_executes_and_draws_nothing(
    loaded: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=criterion 10 on the small world: the world's second files
    are in the database exactly as written, once, recorded by the system
    actor under the keys the loaders give a document and a line today,
    each report is one the demo reads as it reads the first, and a copy's
    next release executes nothing and draws no picture;
    fails_when=the two files hold other numbers than 2 documents, 5 rule
    lines, the round and its 10 photographs, 18 commands; a load executes
    another number of commands than its file has lines; a row is missing,
    doubled or altered, a rule line names another document than its
    standards, or a photograph's stored bytes are not the ones its line
    names; a call is sent under another key or by another actor; a load
    writes the report of a first file or changes one, or its own report
    has another shape than the first's with its three names more;
    `run_recorded` and `commands_executed` of `world/demo.py` do not read
    the reports; the first load draws another number of pictures than 10,
    or one to hold the file; a second load of either file executes or
    writes anything or draws a picture; or a load of a first file after
    them is no replay;
    no_claim=seed 1, small scale; the pictures are counted by a stand-in
    for `world.pictures.draw` that draws as it does.
    """
    world = read_world(loaded)
    ids = read_id_map(loaded)
    company = ids["company"]
    set_company(company)
    standards = read_lines(loaded / DOCUMENTS_2_FILE)
    lines = read_lines(loaded / INSPECTIONS_2_FILE)
    assert len(standards) == SMALL_STANDARDS == 2
    assert {
        kind: sum(1 for line in lines if line["type"] == kind) for kind in SMALL_LINES_2
    } == SMALL_LINES_2
    assert len(lines) == sum(SMALL_LINES_2.values()) == 16
    assert len(standards) + len(lines) == SMALL_COMMANDS_2 == 18
    assert [line["type"] for line in lines] == (
        ["rule"] * 5 + ["round"] + ["photograph"] * 10
    )
    earlier = {
        name: (loaded / name).read_bytes()
        for name in (
            ID_MAP_FILE,
            LOAD_REPORT_FILE,
            DOCUMENTS_REPORT_FILE,
            INSPECTIONS_REPORT_FILE,
        )
    }
    before = _counts(company)
    rows_before = stored_inspections(company)
    draws = Draws(monkeypatch)

    # The standards: two commands, and a report of its own.
    first = load_standards(loaded)
    ended_well(first, DOCUMENTS_2_FILE, counted(2, 2, 0, 0, 0))
    assert draws.callers == []
    report = read_json(loaded / DOCUMENTS_2_REPORT)
    assert sorted(report) == sorted(
        [*FIRST_REPORTS[DOCUMENTS_REPORT_FILE], *SECOND_NAMES]
    )
    assert {name: held for name, held in report.items() if name != "documents"} == {
        "commands_issued": 2,
        "commands_executed": 2,
        "commands_replayed": 0,
        "commands_refused": 0,
        "lines_passed_over": 0,
        "passed_over": [],
    }
    assert sorted(report["documents"]) == [line["key"] for line in standards]
    # The demo reads it as it reads the first files' reports.
    assert demo.run_recorded(loaded, DOCUMENTS_2_REPORT, 0) == report
    assert demo.commands_executed(report) == 2
    assert demo.runs_recorded(loaded, DOCUMENTS_2_REPORT) == 0

    # The rule lines, the round and its photographs: sixteen commands, and
    # a picture for each photograph, drawn by the loader as its command is
    # carried out. No picture is drawn to hold the file.
    second = load_round(loaded)
    ended_well(second, INSPECTIONS_2_FILE, counted(16, 16, 0, 0, 0))
    assert draws.callers == [LOADER] * 10
    round_report = read_json(loaded / INSPECTIONS_2_REPORT)
    assert sorted(round_report) == sorted(
        [*FIRST_REPORTS[INSPECTIONS_REPORT_FILE], *SECOND_NAMES]
    )
    assert {name: held for name, held in round_report.items() if name != "rows"} == {
        "commands_issued": 16,
        "commands_executed": 16,
        "commands_replayed": 0,
        "commands_refused": 0,
        "lines_passed_over": 0,
        "passed_over": [],
        "violations": {},
    }
    assert sorted(round_report["rows"]) == sorted(line["key"] for line in lines)
    assert demo.run_recorded(loaded, INSPECTIONS_2_REPORT, 0) == round_report
    assert demo.commands_executed(round_report) == 16
    # No report of a first file was written or changed.
    for name, content in earlier.items():
        assert (loaded / name).read_bytes() == content, name

    # The documents stored are the file's, each under its title, recorded
    # by the system, with its sections as written.
    documents = stored_documents(company)
    for line in standards:
        assert documents[report["documents"][line["key"]]] == {
            "association_id": ids["associations"][line["association"]],
            "kind": "rules",
            "title": standards_title(world, line["association"]),
            "effective_date": "2025-05-01",
            "amends_id": None,
            "recorded_by": SYSTEM,
            "sections": line["sections"],
        }
    assert len(documents) == 17 + 2
    # The rows stored are the lines of the file, and the first file's rows
    # are as they were.
    rows = stored_inspections(company)
    new = {
        kind: {row_id: held for row_id, held in of_kind.items() if row_id not in was}
        for (kind, of_kind), was in zip(rows.items(), rows_before.values(), strict=True)
    }
    walked = ids["associations"][WALKED]
    expected: dict[str, dict[str, tuple[Any, ...]]] = {kind: {} for kind in rows}
    for line in lines:
        row_id = round_report["rows"][line["key"]]
        if line["type"] == "rule":
            # A rule line cites its association's standards, whose id the
            # documents' second report gives.
            expected["rule"][row_id] = (
                ids["associations"][line["association"]],
                line["kind"],
                report["documents"][f"{line['association']}:upkeep"],
                line["section"],
                None,
                True,
                *SYSTEM,
            )
        elif line["type"] == "round":
            expected["round"][row_id] = (walked, ROUND_FROM, *SYSTEM)
        else:
            expected["photograph"][row_id] = (
                round_report["rows"][ROUND_KEY],
                ids["units"][line["unit"]],
                line["sha256"],
                line["byte_count"],
                "image/png",
                800,
                600,
                *SYSTEM,
                # The bytes stored are the ones the line names.
                line["sha256"],
                line["sha256"],
                line["byte_count"],
            )
    assert new == expected
    assert {kind: len(held) for kind, held in new.items() if held} == SMALL_LINES_2
    after = _counts(company)
    assert after == {
        **before,
        **{table: before[table] + more for table, more in SMALL_ROWS_2.items()},
        "command_result": before["command_result"] + 18,
        "audit_entry": before["audit_entry"] + 18,
    }

    # One audit entry for each line, the system's, under the key the
    # loaders give a document and a line today.
    for file, keys in second_keys(loaded).items():
        entries = AuditEntry.objects.filter(idempotency_key__in=keys).order_by("id")
        assert [entry.idempotency_key for entry in entries] == keys, file
        assert {
            (entry.actor_type, entry.actor_id, entry.outcome) for entry in entries
        } == {(*SYSTEM, "executed")}
        assert [entry.command_name for entry in entries] == [
            key.split(":")[3] for key in keys
        ]
    every_row = table_rows()

    # A second load of each executes nothing, writes nothing to the
    # database and draws nothing.
    draws.clear()
    ended_well(load_standards(loaded), DOCUMENTS_2_FILE, counted(2, 0, 2, 0, 0))
    ended_well(load_round(loaded), INSPECTIONS_2_FILE, counted(16, 0, 16, 0, 0))
    assert draws.callers == []
    assert _counts(company) == after
    assert table_rows() == every_row
    assert read_json(loaded / DOCUMENTS_2_REPORT) == {
        **report,
        "commands_executed": 0,
        "commands_replayed": 2,
    }
    assert read_json(loaded / INSPECTIONS_2_REPORT) == {
        **round_report,
        "commands_executed": 0,
        "commands_replayed": 16,
    }
    for name in (DOCUMENTS_2_REPORT, INSPECTIONS_2_REPORT):
        assert demo.commands_executed(demo.run_recorded(loaded, name, 0)) == 0
    # The first files' loads after them are replays, as they were.
    for command, count in (("load_documents", 17), ("load_inspections", 243)):
        ran = run(command, loaded)
        one_line_of_counts(
            ran, loaded, f"issued {count} commands, executed 0, replayed {count}"
        )
    assert draws.callers == []
    assert _counts(company) == after


def test_a_load_of_the_two_files_at_full_scale_is_181_commands(
    full_built: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=criterion 10 at full scale: a load of the two second files
    carries out 181 commands, 35 and 146;
    fails_when=documents-2.jsonl of seed 1 at full scale holds another
    number of documents than 35, inspections-2.jsonl another number of
    lines than 146, of 95 rule lines, one round and 50 photographs, the
    loaders' own reading of the two files, which holds each to what
    `world/upkeep.py` gives, refuses one, reads another number of lines
    or draws a picture, or either file is not the pinned one;
    no_claim=the full world is not loaded in a test: the numbers are held
    from the files' line counts and from the loaders' reading of them,
    which needs no database. That a load sends one command for each line
    it reads is held on the small world by the test above;
    scripts/check_more_kinds.sh counts the 181 calls of a load of the
    full world.
    """
    draws = Draws(monkeypatch)
    standards = read_lines(full_built / DOCUMENTS_2_FILE)
    lines = read_lines(full_built / INSPECTIONS_2_FILE)
    assert len(standards) == FULL_STANDARDS == 35
    assert {
        kind: sum(1 for line in lines if line["type"] == kind) for kind in FULL_LINES_2
    } == FULL_LINES_2
    assert len(lines) == sum(FULL_LINES_2.values()) == 146
    assert len(standards) + len(lines) == FULL_COMMANDS_2 == 181
    # What a load would send: the documents and the lines it reads once
    # each file is held to the writer.
    _, read_standards = documents_load._read_second(full_built)
    _, read_round = inspections_load._read_second(full_built)
    assert (read_standards, read_round) == (standards, lines)
    assert draws.callers == []


# --- What stops a load of a second file before any command -----------------------------


@pytest.mark.django_db
def test_a_second_file_that_is_not_what_the_writer_gives_is_loaded_in_no_part(
    loaded: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects="Loading and verifying": the loader holds each second file
    to what `world/upkeep.py` gives for the world, without drawing a
    picture, before it sends a command, so that a file of another world,
    or one a hand has changed, is loaded in no part;
    fails_when=`load_documents --file` or `load_inspections --file` sends
    a command, writes a report or draws a picture, or does not say that
    the file is not the world's, for a file with one word of a body, a
    title, a rule line's section, the round's day, a photograph's home or
    one value of its scene changed, or with a line removed or doubled; or
    does not name the first of its files that is missing; or a
    photograph's line that lacks its SHA-256 is not named;
    no_claim=seed 1, small scale; a photograph's SHA-256 and byte count
    are not held here but by the command, which test_upkeep_copies.py
    shows.
    """
    ids = read_id_map(loaded)
    company = ids["company"]
    before = _counts(company)
    draws = Draws(monkeypatch)
    kept = {path.name: path.read_bytes() for path in loaded.iterdir()}
    standards = read_lines(loaded / DOCUMENTS_2_FILE)
    lines = read_lines(loaded / INSPECTIONS_2_FILE)

    def restore() -> None:
        for name, content in kept.items():
            (loaded / name).write_bytes(content)
        for name in (DOCUMENTS_2_REPORT, INSPECTIONS_2_REPORT):
            if name not in kept:
                (loaded / name).unlink(missing_ok=True)

    def write(name: str, changed: list[Json]) -> None:
        (loaded / name).write_text(
            "".join(dump_line(line) for line in changed), encoding="ascii"
        )

    def refused(ran: Ran, report: str, *naming: str) -> None:
        assert ran.exit_code == 1, ran.output
        for words in naming:
            assert words in ran.output, ran.output
        assert ran.output.count("\n") == 0, ran.output
        assert not (loaded / report).exists()
        assert _counts(company) == before
        assert draws.callers == []

    def missing(name: str) -> str:
        return f"{loaded / name} is missing"

    # The standards. Each of the six files a load reads, by name, and of
    # several the first.
    order = (
        WORLD_FILE,
        DOCUMENTS_FILE,
        FACTS_FILE,
        INSPECTIONS_FILE,
        DOCUMENTS_2_FILE,
        ID_MAP_FILE,
    )
    for name in order:
        (loaded / name).unlink()
        refused(load_standards(loaded), DOCUMENTS_2_REPORT, missing(name))
        restore()
    for name in reversed(order):
        (loaded / name).unlink()
        refused(load_standards(loaded), DOCUMENTS_2_REPORT, missing(name))
    restore()
    not_the_worlds = (
        f"{loaded / DOCUMENTS_2_FILE} {NOT_THE_WORLDS} {loaded} give; run build_upkeep"
    )
    body = standards[1]["sections"][0]["body"]
    changes = [
        [
            standards[0],
            {
                **standards[1],
                "sections": [
                    {
                        **standards[1]["sections"][0],
                        "body": body.replace(" the ", " that ", 1),
                    },
                    *standards[1]["sections"][1:],
                ],
            },
        ],
        [{**standards[0], "title": "Another title"}, standards[1]],
        [{**standards[0], "effective_date": "2025-06-01"}, standards[1]],
        standards[:1],
        [*standards, standards[1]],
        [standards[1], standards[0]],
    ]
    assert " the " in body
    for changed in changes:
        assert changed != standards
        write(DOCUMENTS_2_FILE, changed)
        refused(load_standards(loaded), DOCUMENTS_2_REPORT, not_the_worlds)
    restore()
    ended_well(load_standards(loaded), DOCUMENTS_2_FILE, counted(2, 2, 0, 0, 0))
    before = _counts(company)
    kept[DOCUMENTS_2_REPORT] = (loaded / DOCUMENTS_2_REPORT).read_bytes()

    # The rule lines, the round and its photographs. Each of the eight
    # files a load reads, by name.
    round_order = (
        WORLD_FILE,
        DOCUMENTS_FILE,
        FACTS_FILE,
        INSPECTIONS_FILE,
        INSPECTIONS_2_FILE,
        ID_MAP_FILE,
        DOCUMENTS_REPORT_FILE,
        DOCUMENTS_2_REPORT,
    )
    for name in round_order:
        (loaded / name).unlink()
        refused(load_round(loaded), INSPECTIONS_2_REPORT, missing(name))
        restore()
    for name in reversed(round_order):
        (loaded / name).unlink()
        refused(load_round(loaded), INSPECTIONS_2_REPORT, missing(name))
    restore()
    not_the_worlds = (
        f"{loaded / INSPECTIONS_2_FILE} {NOT_THE_WORLDS} {loaded} give; run "
        "build_upkeep"
    )
    fields: dict[str, list[tuple[str, Any]]] = {
        "rule": [("section", "9"), ("pickup_weekday", 2), ("kind", "mildew")],
        "round": [("walked_on", "2025-05-13")],
        "photograph": [("unit", "unit-001-0001")],
    }
    for kind, values in fields.items():
        at = [place for place, line in enumerate(lines) if line["type"] == kind][-1]
        for name, value in values:
            assert lines[at][name] != value
            write(
                INSPECTIONS_2_FILE,
                [*lines[:at], {**lines[at], name: value}, *lines[at + 1 :]],
            )
            refused(load_round(loaded), INSPECTIONS_2_REPORT, not_the_worlds)
    # A scene's value: a home is drawn with another mailbox than it has.
    at = next(place for place, line in enumerate(lines) if line["type"] == "photograph")
    other = "down" if lines[at]["scene"]["mailbox"] != "down" else "leaning"
    scene = {**lines[at]["scene"], "mailbox": other}
    assert scene != lines[at]["scene"]
    write(
        INSPECTIONS_2_FILE,
        [*lines[:at], {**lines[at], "scene": scene}, *lines[at + 1 :]],
    )
    refused(load_round(loaded), INSPECTIONS_2_REPORT, not_the_worlds)
    # A line removed, and a line twice.
    write(INSPECTIONS_2_FILE, lines[:-1])
    refused(load_round(loaded), INSPECTIONS_2_REPORT, not_the_worlds)
    write(INSPECTIONS_2_FILE, [*lines, lines[-1]])
    refused(load_round(loaded), INSPECTIONS_2_REPORT, not_the_worlds)
    # A photograph's line that lacks its SHA-256, which is not held to the
    # writer: the load says which value the line lacks.
    without = {name: held for name, held in lines[at].items() if name != "sha256"}
    write(INSPECTIONS_2_FILE, [*lines[:at], without, *lines[at + 1 :]])
    refused(
        load_round(loaded),
        INSPECTIONS_2_REPORT,
        f"{loaded / INSPECTIONS_2_FILE}: a line lacks 'sha256'",
    )

    # With its own files back, it loads.
    restore()
    ended_well(load_round(loaded), INSPECTIONS_2_FILE, counted(16, 16, 0, 0, 0))
    assert draws.callers == [LOADER] * 10


# --- The names the two options take ----------------------------------------------------


def test_each_option_takes_the_name_of_its_second_file_and_no_other(
    tmp_path: Path,
) -> None:
    """protects="Loading and verifying": `--file` and `--also` name the
    world's second file of the command's own kind, and a load or a check
    that is given another name reads nothing; and the four functions are
    still called as every other module calls them;
    fails_when=`load_documents --file`, `load_inspections --file`,
    `verify_documents --also` or `verify_inspections --also` given the
    first file's name, the other kind's second file, a path to its own
    second file, another name or no name at all does anything but exit 1
    with one line that names the option, the one name it takes and what
    it was given; reads a file first, and so names one of an empty folder
    as missing; or one of the four functions takes its folder otherwise
    than first, has lost `expect_replay` as its second argument, or takes
    the new option otherwise than by a name with no value as its default;
    no_claim=the folder is empty and no database is taken: a command that
    read anything would name a missing file.
    """
    commands = {
        ("load_documents", "--file"): DOCUMENTS_2_FILE,
        ("load_inspections", "--file"): INSPECTIONS_2_FILE,
        ("verify_documents", "--also"): DOCUMENTS_2_FILE,
        ("verify_inspections", "--also"): INSPECTIONS_2_FILE,
    }
    for (command, option), takes in commands.items():
        others = [
            DOCUMENTS_FILE,
            INSPECTIONS_FILE,
            *(name for name in (DOCUMENTS_2_FILE, INSPECTIONS_2_FILE) if name != takes),
            f"./{takes}",
            str(tmp_path / takes),
            f"{takes}.bak",
            "",
        ]
        for given in others:
            ran = run(command, tmp_path, option, given)
            assert ran.exit_code == 1, (command, given, ran.output)
            assert ran.output == (
                f"{option} takes the name {takes} and no other: {given!r} was given"
            ), ran.output
    assert sorted(path.name for path in tmp_path.iterdir()) == []
    # With its own name each reads, and names the first file it lacks.
    for (command, option), takes in commands.items():
        ran = run(command, tmp_path, option, takes)
        assert ran.exit_code == 1, ran.output
        assert ran.output == f"{tmp_path / WORLD_FILE} is missing"

    # The four functions, as other modules call them.
    def taken(function: Any) -> list[tuple[str, Any]]:
        return [
            (name, parameter.default)
            for name, parameter in inspect.signature(function).parameters.items()
        ]

    no_default = inspect.Parameter.empty
    assert taken(documents_load.load_documents) == [
        ("folder", no_default),
        ("file", None),
    ]
    assert taken(inspections_load.load_inspections) == [
        ("folder", no_default),
        ("file", None),
    ]
    assert taken(documents_load.verify_documents) == [
        ("folder", no_default),
        ("expect_replay", False),
        ("also", None),
    ]
    assert taken(inspections_load.verify_inspections) == [
        ("folder", no_default),
        ("expect_replay", False),
        ("also", None),
    ]


# --- The two checks --------------------------------------------------------------------


@pytest.fixture
def both(loaded: Path) -> Path:
    """The folder with both second files loaded as well, once."""
    ended_well(load_standards(loaded), DOCUMENTS_2_FILE, counted(2, 2, 0, 0, 0))
    ended_well(load_round(loaded), INSPECTIONS_2_FILE, counted(16, 16, 0, 0, 0))
    return loaded


def problems_of(ran: Ran) -> list[str]:
    """The problems a check that failed listed, one by one."""
    assert ran.exit_code == 1, ran.output
    found = re.fullmatch(r".*?: ([0-9]+) problems: (.*)", ran.output, re.DOTALL)
    assert found is not None, ran.output
    listed = found.group(2).split("; ")
    assert len(listed) == int(found.group(1)), ran.output
    return listed


@pytest.mark.django_db
def test_the_checks_pass_with_also_and_without_it_name_the_rows_of_the_second_file(
    both: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=criterion 12 and rule 4 of the piece: a verifier holds the
    database to the files it is named. With `--also` each check holds the
    database to both files together and passes after the loads; without
    it each holds the database to its first file alone, as before this
    piece, and so names every row of the second file as one its file does
    not hold; and with `--expect-replay` both reports must say that
    nothing was executed;
    fails_when=`verify_documents` without `--also` passes with the two
    standards loaded, or does not name each by its title as a document
    that documents.jsonl does not hold, and those two alone;
    `verify_inspections` without `--also` passes, or does not name each of
    the sixteen rows of the second file by its id and its type, and those
    alone; either fails with `--also`, or counts other rows than those of
    both files; `--also --expect-replay` passes while either report, the
    first's or the second's, says that a command was executed, or does
    not say which load it was, or fails once all four loads were run
    again; or a check draws a picture or reads a picture's bytes;
    no_claim=seed 1, small scale; that no picture's bytes are read is
    held on the statements `verify_inspections --also` sends.
    """
    world = read_world(both)
    ids = read_id_map(both)
    set_company(ids["company"])
    draws = Draws(monkeypatch)
    standards = read_lines(both / DOCUMENTS_2_FILE)
    lines = read_lines(both / INSPECTIONS_2_FILE)
    round_report = read_json(both / INSPECTIONS_2_REPORT)
    documents = read_lines(both / DOCUMENTS_FILE)
    sections = sum(len(line["sections"]) for line in [*documents, *standards])

    # Without `--also`: the first file alone, as before, so each row of
    # the second file is one that file does not hold.
    assert sorted(problems_of(run("verify_documents", both))) == sorted(
        f"{standards_title(world, line['association'])!r}: {ONE_FILE_OF_DOCUMENTS}"
        for line in standards
    )
    assert sorted(problems_of(run("verify_inspections", both))) == sorted(
        f"{round_report['rows'][line['key']]}: a {line['type']} "
        f"{ONE_FILE_OF_INSPECTIONS}"
        for line in lines
    )

    # With `--also`: both files together.
    checked = verify_both_documents(both)
    assert checked.exit_code == 0, checked.output
    assert checked.output == (
        f"{both}: 19 documents and {sections} sections are in the database as written\n"
    )
    with CaptureQueriesContext(connection) as captured:
        checked = verify_both_inspections(both)
    assert checked.exit_code == 0, checked.output
    assert checked.output == f"{both}: {BOTH_FILES}\n"
    # It read the rows that name the pictures' bytes, and no bytes.
    of_images = [
        query["sql"]
        for query in captured.captured_queries
        if "inspection_photograph_image" in query["sql"]
    ]
    assert of_images and not [sql for sql in of_images if '"content"' in sql]

    # `--expect-replay`: every load so far was a first load, and each of
    # the two reports of a check says so.
    first_documents = (
        "the last load_documents issued 17 commands, executed 17 and replayed 0: "
        "it was to execute none"
    )
    second_documents = (
        "the last load_documents of documents-2.jsonl issued 2 commands, executed "
        "2 and replayed 0: it was to execute none"
    )
    first_inspections = (
        "the last load_inspections issued 243 commands, executed 243 and replayed "
        "0: it was to execute none"
    )
    second_inspections = (
        "the last load_inspections of inspections-2.jsonl issued 16 commands, "
        "executed 16 and replayed 0: it was to execute none"
    )
    assert problems_of(verify_both_documents(both, "--expect-replay")) == [
        first_documents,
        second_documents,
    ]
    assert problems_of(verify_both_inspections(both, "--expect-replay")) == [
        first_inspections,
        second_inspections,
    ]
    # The first files loaded again: the second reports still say that
    # their loads executed.
    for command in ("load_documents", "load_inspections"):
        assert run(command, both).exit_code == 0
    assert problems_of(verify_both_documents(both, "--expect-replay")) == [
        second_documents
    ]
    assert problems_of(verify_both_inspections(both, "--expect-replay")) == [
        second_inspections
    ]
    # The second files loaded again: nothing was executed, and both pass.
    ended_well(load_standards(both), DOCUMENTS_2_FILE, counted(2, 0, 2, 0, 0))
    ended_well(load_round(both), INSPECTIONS_2_FILE, counted(16, 0, 16, 0, 0))
    for verify in (verify_both_documents, verify_both_inspections):
        replayed = verify(both, "--expect-replay")
        assert replayed.exit_code == 0, replayed.output
    # A first report that says a command was executed fails it as well.
    for name, verify, said in (
        (DOCUMENTS_REPORT_FILE, verify_both_documents, "the last load_documents"),
        (INSPECTIONS_REPORT_FILE, verify_both_inspections, "the last load_inspections"),
    ):
        content = (both / name).read_bytes()
        held = read_json(both / name)
        (both / name).write_text(
            dump_line(
                {
                    **held,
                    "commands_executed": 1,
                    "commands_replayed": held["commands_replayed"] - 1,
                }
            ),
            encoding="ascii",
        )
        assert verify(both).exit_code == 0
        (problem,) = problems_of(verify(both, "--expect-replay"))
        assert problem.startswith(f"{said} issued "), problem
        (both / name).write_bytes(content)
    # No check drew a picture.
    assert draws.callers == []


@pytest.mark.django_db
def test_with_also_a_row_of_the_second_file_that_is_missing_fails_the_check_by_name(
    both: Path, tmp_path_factory: pytest.TempPathFactory
) -> None:
    """protects=criterion 12: with `--also` a row of the second file that
    the database does not hold fails the check, by the key of its line,
    and so does a second report that says its load executed a command, so
    that a demo that lost a row of its second files is not released;
    fails_when=`verify_documents --also` or `verify_inspections --also`
    exits 0, or does not name what differs, with the second file or its
    report gone, with a second report that names an id the database does
    not hold for a document, a rule line, the round or a photograph, that
    names one row less than its file has lines, or that says its last
    load executed a command, or with a second file changed by hand;
    no_claim=seed 1, small scale; one change at a time. The tables refuse
    a change, so a row that is missing is shown by a report that names an
    id the database does not hold, as the tests of the first files do. A
    line a load passed over is shown missing in test_upkeep_copies.py.
    """
    ids = read_id_map(both)
    set_company(ids["company"])
    copies = tmp_path_factory.mktemp("copies")
    standards = read_lines(both / DOCUMENTS_2_FILE)
    lines = read_lines(both / INSPECTIONS_2_FILE)
    report = read_json(both / DOCUMENTS_2_REPORT)
    round_report = read_json(both / INSPECTIONS_2_REPORT)

    def a_copy(label: str) -> Path:
        # The events are not read, and are large: they stay behind.
        copy = copy_dir(both, copies / label)
        (copy / EVENTS_FILE).unlink()
        return copy

    def with_report(copy: Path, name: str, changed: Json) -> None:
        (copy / name).write_text(dump_line(changed), encoding="ascii")

    def failing(ran: Ran, *naming: str) -> str:
        assert ran.exit_code == 1, ran.output
        for words in naming:
            assert words in ran.output, ran.output
        # The folder it was copied from still verifies.
        assert verify_both_documents(both).exit_code == 0
        assert verify_both_inspections(both).exit_code == 0
        return ran.output

    # A file of the second load taken away is named.
    for name in (DOCUMENTS_2_FILE, DOCUMENTS_2_REPORT):
        copy = a_copy(f"documents-without-{name}")
        (copy / name).unlink()
        said = failing(verify_both_documents(copy), f"{copy / name} is missing")
        assert said.count("\n") == 0
        # Without `--also` that file is not read.
        assert "is missing" not in run("verify_documents", copy).output
    for name in (INSPECTIONS_2_FILE, DOCUMENTS_2_REPORT, INSPECTIONS_2_REPORT):
        copy = a_copy(f"inspections-without-{name}")
        (copy / name).unlink()
        said = failing(verify_both_inspections(copy), f"{copy / name} is missing")
        assert said.count("\n") == 0
        assert "is missing" not in run("verify_inspections", copy).output

    # A document that is missing: the second report names an id the
    # database does not hold. The row itself is then one no file names.
    key = standards[-1]["key"]
    copy = a_copy("no-such-document")
    with_report(
        copy,
        DOCUMENTS_2_REPORT,
        {**report, "documents": {**report["documents"], key: DEAD}},
    )
    said = failing(
        verify_both_documents(copy),
        f"{key}: the database holds no document with its id",
        NEITHER_FILE_OF_DOCUMENTS,
        "2 problems",
    )
    # A report that names one document less than the file holds.
    copy = a_copy("one-document-less")
    with_report(
        copy,
        DOCUMENTS_2_REPORT,
        {
            **report,
            "documents": {
                name: row_id
                for name, row_id in report["documents"].items()
                if name != key
            },
        },
    )
    failing(
        verify_both_documents(copy),
        "documents-2-report.json names 1 documents and documents-2.jsonl holds 2, "
        "or their keys differ",
        f"{key}: the database holds no document with its id",
        "3 problems",
    )
    # A second report that says a command was executed.
    copy = a_copy("documents-not-a-replay")
    for command in ("load_documents", "load_inspections"):
        assert run(command, copy).exit_code == 0
    ended_well(load_standards(copy), DOCUMENTS_2_FILE, counted(2, 0, 2, 0, 0))
    ended_well(load_round(copy), INSPECTIONS_2_FILE, counted(16, 0, 16, 0, 0))
    assert verify_both_documents(copy, "--expect-replay").exit_code == 0
    assert verify_both_inspections(copy, "--expect-replay").exit_code == 0
    # Each of the three things a second report says of a replay, changed
    # alone: that nothing was executed, that every command was replayed,
    # and that as many were issued as the file has lines.
    for name, verify, count, said in (
        (
            DOCUMENTS_2_REPORT,
            verify_both_documents,
            2,
            "the last load_documents of documents-2.jsonl",
        ),
        (
            INSPECTIONS_2_REPORT,
            verify_both_inspections,
            16,
            "the last load_inspections of inspections-2.jsonl",
        ),
    ):
        again = read_json(copy / name)
        assert (
            again["commands_issued"],
            again["commands_executed"],
            again["commands_replayed"],
        ) == (count, 0, count)
        changes: list[Json] = [
            {"commands_executed": 1},
            {"commands_executed": 1, "commands_replayed": count - 1},
            {"commands_replayed": count - 1},
            {"commands_issued": count + 1, "commands_replayed": count + 1},
        ]
        for change in changes:
            told = {**again, **change}
            with_report(copy, name, told)
            assert verify(copy).exit_code == 0
            failing(
                verify(copy, "--expect-replay"),
                f"{said} issued {told['commands_issued']} commands, executed "
                f"{told['commands_executed']} and replayed "
                f"{told['commands_replayed']}: it was to execute none",
                "1 problems",
            )
        with_report(copy, name, again)
        assert verify(copy, "--expect-replay").exit_code == 0

    # A row that is missing, for the last line of each type of the second
    # file: the second report names an id the database does not hold.
    for kind in ("rule", "photograph"):
        key = [line["key"] for line in lines if line["type"] == kind][-1]
        copy = a_copy(f"no-such-{kind}")
        with_report(
            copy,
            INSPECTIONS_2_REPORT,
            {**round_report, "rows": {**round_report["rows"], key: DEAD}},
        )
        failing(
            verify_both_inspections(copy),
            f"{key}: the database holds no {kind} with its id",
            f"{round_report['rows'][key]}: a {kind} {NEITHER_FILE_OF_INSPECTIONS}",
            "2 problems",
        )
    # The round: its ten photographs then stand in another round than the
    # report gives.
    copy = a_copy("no-such-round")
    with_report(
        copy,
        INSPECTIONS_2_REPORT,
        {**round_report, "rows": {**round_report["rows"], ROUND_KEY: DEAD}},
    )
    said = failing(
        verify_both_inspections(copy),
        f"{ROUND_KEY}: the database holds no round with its id",
        f"{round_report['rows'][ROUND_KEY]}: a round {NEITHER_FILE_OF_INSPECTIONS}",
        "12 problems",
    )
    assert said.count(f"{ROUND_KEY}:unit-") == 10
    # A report that names one photograph less than the file has lines.
    key = lines[-1]["key"]
    copy = a_copy("one-photograph-less")
    with_report(
        copy,
        INSPECTIONS_2_REPORT,
        {
            **round_report,
            "rows": {
                name: row_id
                for name, row_id in round_report["rows"].items()
                if name != key
            },
        },
    )
    failing(
        verify_both_inspections(copy),
        "inspections-2-report.json names 15 rows and inspections-2.jsonl holds 16 "
        "lines, or their keys differ",
        f"{key}: the database holds no photograph with its id",
        f"{round_report['rows'][key]}: a photograph {NEITHER_FILE_OF_INSPECTIONS}",
        "3 problems",
    )
    # A second file changed by hand is no longer what the world's files
    # give, and that is what is said.
    copy = a_copy("another-day")
    at = next(place for place, line in enumerate(lines) if line["type"] == "round")
    (copy / INSPECTIONS_2_FILE).write_text(
        "".join(
            dump_line(line)
            for line in [
                *lines[:at],
                {**lines[at], "walked_on": "2025-05-13"},
                *lines[at + 1 :],
            ]
        ),
        encoding="ascii",
    )
    said = failing(
        verify_both_inspections(copy),
        f"{copy / INSPECTIONS_2_FILE} {NOT_THE_WORLDS} {copy} give; run build_upkeep",
    )
    assert said.count("\n") == 0
