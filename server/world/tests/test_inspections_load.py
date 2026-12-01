"""The world's inspections in the database (criterion 20 of
docs/specs/m4-7-1-inspections.md): `build_inspections`,
`load_inspections` and `verify_inspections` on a freshly loaded small
world whose documents are recorded.

Every test loads seed 1's small world into a company of its own, inside
the test's transaction, and runs the commands the way `manage.py` does.
Every test here is rolled back. What the database is to hold is worked
out here from the file's lines and the ids the earlier loads gave, and not
by the check under test.
"""

import base64
import hashlib
import json
import shutil
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from pytest_django.fixtures import Settings

from actions.actor import Actor
from actions.models import CommandResult, Proposal
from actions.tests.world import table_counts
from agents.tests.close_world import rolled_back
from audit.models import AuditEntry
from conftest import executed, run_command, staff_actor
from inspections.bytes_beside import beside
from inspections.models import (
    InspectionFinding,
    InspectionPhotograph,
    InspectionPhotographImage,
    InspectionRound,
    InspectionRule,
    Violation,
    ViolationClosing,
    ViolationNotice,
    ViolationNoticeSighting,
)
from tenancy.context import set_company
from world import pictures
from world.documents import DOCUMENTS_FILE, FACTS_FILE, write_documents
from world.documents import REPORT_FILE as DOCUMENTS_REPORT_FILE
from world.generator import EVENTS_FILE, WORLD_FILE, dump_line, write_world
from world.inspections import INSPECTIONS_FILE, REPORT_FILE, write_inspections
from world.loader import ID_MAP_FILE, LOAD_REPORT_FILE
from world.tests.conftest import Written
from world.tests.inspecting import (
    COMMANDS,
    LOADER,
    NAMES,
    NO_ROWS,
    SMALL_COMMANDS,
    SMALL_LINES,
    SMALL_ROWS,
    WALKED,
    Draws,
    Folder,
    Json,
    build,
    left,
    load,
    read_folder,
    row_counts,
    scene_from,
    table_rows,
    verify,
    write_lines,
    written,
)
from world.tests.loading import read_id_map, read_json, run
from world.tests.replaying import copy_dir, loaded_dir

# The files a load reads and a check reads, in the order the first of them
# that is missing is named.
LOAD_FILES = (
    WORLD_FILE,
    DOCUMENTS_FILE,
    FACTS_FILE,
    INSPECTIONS_FILE,
    ID_MAP_FILE,
    DOCUMENTS_REPORT_FILE,
)
VERIFY_FILES = (*LOAD_FILES, REPORT_FILE)
# Who recorded every row of a load: the system, and no person.
SYSTEM = ("system", None)
# The names a stored payload of each command holds. A photograph's has
# exactly the four: no name could hold its bytes.
PAYLOADS = {
    "record_inspection_rule": {
        "association_id",
        "kind",
        "document_id",
        "section_number",
        "pickup_weekday",
        "in_force",
    },
    "start_inspection_round": {"association_id", "walked_on"},
    "add_inspection_photograph": {"round_id", "unit_id", "sha256", "byte_count"},
    "record_inspection_finding": {"photograph_id", "kind", "observation"},
    "make_violation_notice": {
        "violation_id",
        "notice_date",
        "cure_by",
        "letter_sha256",
    },
    "close_violation": {"violation_id", "reason", "photograph_id", "note"},
}
# What every picture's file begins with, as text a payload could hold it
# in: the PNG's signature and the start of its header, of 800 by 600.
PNG_START = bytes.fromhex("89504e470d0a1a0a0000000d494844520000032000000258")
PNG_AS_TEXT = (base64.b64encode(PNG_START).decode("ascii"), PNG_START.hex())
NOT_THE_WORLDS = "is not what the world's files in"
DEAD = "01960000-0000-7000-8000-00000000dead"


def _counts(company_id: str) -> dict[str, int]:
    set_company(company_id)
    return table_counts()


def sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def stored(company_id: str) -> dict[str, dict[str, tuple[Any, ...]]]:
    """Every row of the company in the tables a line or a violation is
    stored in, by the line's type and then by the row's id: what the row
    holds, who recorded it, and for a photograph the SHA-256 and the
    count of the bytes stored for it."""
    set_company(company_id)
    sightings: dict[str, list[str]] = {}
    for notice_id, finding_id in ViolationNoticeSighting.objects.values_list(
        "notice_id", "finding_id"
    ):
        sightings.setdefault(str(notice_id), []).append(str(finding_id))
    images = {}
    for photograph_id, named, content in InspectionPhotographImage.objects.values_list(
        "photograph_id", "sha256", "content"
    ):
        assert str(photograph_id) not in images
        images[str(photograph_id)] = (
            named,
            sha256(bytes(content)),
            len(bytes(content)),
        )
    return {
        "rule": {
            str(row.id): (
                str(row.association_id),
                row.kind,
                str(row.document_id),
                row.section_number,
                row.pickup_weekday,
                row.in_force,
                row.recorded_by_type,
                row.recorded_by_id,
            )
            for row in InspectionRule.objects.all()
        },
        "round": {
            str(row.id): (
                str(row.association_id),
                row.walked_on.isoformat(),
                row.started_by_type,
                row.started_by_id,
            )
            for row in InspectionRound.objects.all()
        },
        "photograph": {
            str(row.id): (
                str(row.round_id),
                str(row.unit_id),
                row.sha256,
                row.byte_count,
                row.content_type,
                row.width,
                row.height,
                row.added_by_type,
                row.added_by_id,
                *images.get(str(row.id), ()),
            )
            for row in InspectionPhotograph.objects.all()
        },
        "violation": {
            str(row.id): (
                str(row.association_id),
                str(row.unit_id),
                row.kind,
                row.previous_closing_id,
            )
            for row in Violation.objects.all()
        },
        "finding": {
            str(row.id): (
                str(row.photograph_id),
                row.kind,
                row.observation,
                str(row.violation_id),
                str(row.rule_id),
                row.recorded_by_type,
                row.recorded_by_id,
            )
            for row in InspectionFinding.objects.all()
        },
        "notice": {
            str(row.id): (
                str(row.violation_id),
                row.number,
                row.notice_date.isoformat(),
                row.cure_by.isoformat(),
                sha256(row.letter.encode("utf-8")),
                str(row.photograph_id),
                str(row.rule_id),
                tuple(sorted(sightings.get(str(row.id), []))),
                row.made_by_type,
                row.made_by_id,
            )
            for row in ViolationNotice.objects.all()
        },
        "closing": {
            str(row.id): (
                str(row.violation_id),
                str(row.unit_id),
                row.kind,
                row.reason,
                str(row.photograph_id),
                row.note,
                row.closed_by_type,
                row.closed_by_id,
            )
            for row in ViolationClosing.objects.all()
        },
    }


def as_stored(
    lines: list[Json], ids: Json, documents: Json, report: Json
) -> dict[str, dict[str, tuple[Any, ...]]]:
    """What the rows of a load hold once the system actor has recorded
    every line in file order: for each line, and for the violation each
    first finding opens, under the id the report gives it."""
    rows, violations = report["rows"], report["violations"]
    walked = ids["associations"][WALKED]
    photographs = {line["key"]: line for line in lines if line["type"] == "photograph"}
    held: dict[str, dict[str, tuple[Any, ...]]] = {
        kind: {} for kind in (*NAMES, "violation")
    }
    # A violation's findings so far.
    seen: dict[str, list[Json]] = {}
    for line in lines:
        kind = line["type"]
        row: tuple[Any, ...]
        if kind == "rule":
            row = (
                ids["associations"][line["association"]],
                line["kind"],
                documents[line["document"]],
                line["section"],
                line["pickup_weekday"],
                True,
                *SYSTEM,
            )
        elif kind == "round":
            row = (walked, line["walked_on"], *SYSTEM)
        elif kind == "photograph":
            row = (
                rows[line["round"]],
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
        elif kind == "finding":
            violation = line["violation"]
            if violation not in seen:
                # A home's first violation of a kind names no closing.
                seen[violation] = []
                unit = photographs[line["photograph"]]["unit"]
                held["violation"][violations[violation]] = (
                    walked,
                    ids["units"][unit],
                    line["kind"],
                    None,
                )
            seen[violation].append(line)
            row = (
                rows[line["photograph"]],
                line["kind"],
                line["observation"],
                violations[violation],
                rows[f"{WALKED}:rule:{line['kind']}"],
                *SYSTEM,
            )
        elif kind == "notice":
            # A notice reports every finding its violation held when it
            # was made, and names the photograph of the latest.
            reported = seen[line["violation"]]
            row = (
                violations[line["violation"]],
                line["number"],
                line["notice_date"],
                line["cure_by"],
                line["letter_sha256"],
                rows[reported[-1]["photograph"]],
                rows[f"{WALKED}:rule:{reported[-1]['kind']}"],
                tuple(sorted(rows[finding["key"]] for finding in reported)),
                *SYSTEM,
            )
        else:
            unit, of_kind, _ = line["violation"].rsplit(":", 2)
            row = (
                violations[line["violation"]],
                ids["units"][unit],
                of_kind,
                "cured",
                rows[line["photograph"]],
                "",
                *SYSTEM,
            )
        held[kind][rows[line["key"]]] = row
    return held


@pytest.fixture
def folder(tmp_path: Path, small_world: Written, staff_password: str, db: None) -> Path:
    """A folder with seed 1's small world, loaded, its documents written
    and recorded, and the file of its inspections built: what `make
    inspections` leaves after `make load-documents`."""
    path = loaded_dir(tmp_path, small_world)
    for command in ("build_documents", "load_documents"):
        ran = run(command, path)
        assert ran.exit_code == 0, ran.output
    built = build(path)
    assert built.exit_code == 0, built.output
    assert "no hash is pinned for this seed and scale" in built.output
    return path


def the_file(folder: Path) -> Folder:
    return read_folder("seed 1 small", folder)


def manager(ids: Json) -> Actor:
    """The manager the world assigns the walked association: a person.
    The company is set."""
    set_company(ids["company"])
    return staff_actor(UUID(ids["staff"]["staff-manager-1"]))


# --- A load, twice, and the check ----------------------------------------------------------


@pytest.mark.django_db
def test_world_inspections_load_and_verify(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=the world's inspections are in the database exactly as
    written, once, and a hosted copy's next load draws no picture;
    fails_when=a load executes another number of commands than the file
    has lines, a row is missing, doubled or altered, a photograph's
    stored bytes are not the ones its line names, a letter's SHA-256 is
    not the file's, the report names another id, a command is sent under
    another key than `world:1:small:<command>:<the line's key>`, the
    first load draws another number of pictures than 200, a second load
    executes or writes anything or draws a picture, the check fails
    after either load, or `--expect-replay` passes after the first;
    no_claim=seed 1, small scale; the pictures are counted by a stand-in
    for `world.pictures.draw` that draws as it does.
    """
    ids = read_id_map(folder)
    company = ids["company"]
    documents = read_json(folder / DOCUMENTS_REPORT_FILE)["documents"]
    lines = written(folder)
    assert len(lines) == SMALL_COMMANDS == 243
    assert {
        kind: sum(1 for line in lines if line["type"] == kind) for kind in NAMES
    } == SMALL_LINES
    earlier_files = {
        name: (folder / name).read_bytes()
        for name in (ID_MAP_FILE, LOAD_REPORT_FILE, DOCUMENTS_REPORT_FILE)
    }
    before = _counts(company)
    assert {table: before[table] for table in NO_ROWS} == NO_ROWS
    draws = Draws(monkeypatch)

    first = load(folder)
    assert first.exit_code == 0, first.output
    assert "issued 243 commands, executed 243, replayed 0" in first.output
    # One picture for each photograph's command, each drawn by the loader.
    assert draws.callers == [LOADER] * 200
    report = read_json(folder / REPORT_FILE)
    assert set(report) == {
        "commands_issued",
        "commands_executed",
        "commands_replayed",
        "rows",
        "violations",
    }
    assert (
        report["commands_issued"],
        report["commands_executed"],
        report["commands_replayed"],
    ) == (243, 243, 0)
    # The report maps every line's key to its row's id, and the key of
    # each of the 14 violations to its id.
    assert sorted(report["rows"]) == sorted(line["key"] for line in lines)
    assert sorted(report["violations"]) == sorted(
        {line["violation"] for line in lines if line["type"] == "finding"}
    )
    assert len(report["violations"]) == 14

    # The rows stored are the lines of the file, with the bytes of every
    # picture, and no row more.
    rows = stored(company)
    assert rows == as_stored(lines, ids, documents, report)
    assert row_counts() == SMALL_ROWS
    # Each type's rows were recorded in file order: the earlier line has
    # the smaller id.
    for kind in NAMES:
        recorded = [
            UUID(report["rows"][line["key"]]) for line in lines if line["type"] == kind
        ]
        assert recorded == sorted(recorded), kind
    # 12 violations are open, each with a notice, and none waits for one.
    closed = {held[0] for held in rows["closing"].values()}
    noticed = {held[0] for held in rows["notice"].values()}
    assert len(set(rows["violation"]) - closed) == 12
    assert set(rows["violation"]) <= noticed
    # The one second notice reports both sightings, and says so.
    (second,) = ViolationNotice.objects.filter(number=2)
    assert "Notice 2 about " in second.letter
    assert second.letter.count("It was seen again on ") == 1
    assert ViolationNoticeSighting.objects.filter(notice_id=second.id).count() == 2

    verified = verify(folder)
    assert verified.exit_code == 0, verified.output
    assert (
        "8 rule lines, 2 rounds, 200 photographs, 16 findings, 14 violations, "
        "15 notices and 2 closings are in the database as written"
    ) in verified.output
    # One audit entry for each line, under the key the loader's own keys
    # are built like, with the command of the line's type.
    for kind, command in COMMANDS.items():
        entries = AuditEntry.objects.filter(command_name=command)
        of_kind = [line for line in lines if line["type"] == kind]
        assert entries.count() == len(of_kind)
        assert set(entries.values_list("actor_type", "outcome")) == {
            ("system", "executed")
        }
        assert sorted(
            key or "" for key in entries.values_list("idempotency_key", flat=True)
        ) == sorted(f"world:1:small:{command}:{line['key']}" for line in of_kind)
    # A first load is not a replay.
    not_a_replay = verify(folder, "--expect-replay")
    assert not_a_replay.exit_code == 1
    assert (
        "the last load_inspections issued 243 commands, executed 243 and "
        "replayed 0: it was to execute none"
    ) in not_a_replay.output
    assert "1 problems" in not_a_replay.output
    # The check drew nothing.
    assert len(draws.callers) == 200

    # What the earlier loads made is as it was, and only the inspections
    # and their commands are new.
    after_first = _counts(company)
    assert after_first == {
        **before,
        **SMALL_ROWS,
        "command_result": before["command_result"] + 243,
        "audit_entry": before["audit_entry"] + 243,
    }
    for name, content in earlier_files.items():
        assert (folder / name).read_bytes() == content, name
    every_row = table_rows()

    # A second load executes nothing, writes nothing to the database and
    # draws nothing.
    draws.clear()
    second_load = load(folder)
    assert second_load.exit_code == 0, second_load.output
    assert "issued 243 commands, executed 0, replayed 243" in second_load.output
    assert draws.callers == []
    assert _counts(company) == after_first
    assert table_rows() == every_row
    assert read_json(folder / REPORT_FILE) == {
        "commands_issued": 243,
        "commands_executed": 0,
        "commands_replayed": 243,
        "rows": report["rows"],
        "violations": report["violations"],
    }
    replayed = verify(folder, "--expect-replay")
    assert replayed.exit_code == 0, replayed.output
    assert verify(folder).exit_code == 0
    assert draws.callers == []
    # Building again removes the report, which a new file makes stale, and
    # does not change the file.
    content = (folder / INSPECTIONS_FILE).read_bytes()
    assert build(folder).exit_code == 0
    assert not (folder / REPORT_FILE).exists()
    assert (folder / INSPECTIONS_FILE).read_bytes() == content


@pytest.mark.django_db
def test_the_load_records_as_the_system_actor_and_no_payload_holds_a_picture(
    folder: Path,
) -> None:
    """protects=a photograph's bytes are in no payload, no proposal and no
    audit entry, and the made-up company's history is recorded by the
    system and by no staff member and no agent;
    fails_when=the stored payload of a call of the load holds another
    name than its command's, a photograph's holds another than the four,
    a notice's holds a digest, a payload or a stored result holds the
    start of a picture as text, the payloads of the 200 photographs come
    to more than a twentieth of their pictures, a row or an audit entry
    of the load names a staff member or an agent, or a proposal is made;
    no_claim=seed 1, small scale; a picture is looked for as base64 and
    as hexadecimal text of its first 24 bytes, which every picture of 800
    by 600 has.
    """
    ids = read_id_map(folder)
    company = ids["company"]
    lines = written(folder)
    assert load(folder).exit_code == 0
    report = read_json(folder / REPORT_FILE)
    set_company(company)

    # What is looked for is what a picture begins with.
    (first_picture,) = [
        pictures.draw(scene_from(line["scene"]))
        for line in lines
        if line["key"] == f"{WALKED}:round:1:unit-001-0001"
    ]
    assert first_picture.startswith(PNG_START)
    pictures_bytes = sum(line["byte_count"] for line in lines if "byte_count" in line)
    assert pictures_bytes > 1_000_000

    entries = AuditEntry.objects.filter(command_name__in=COMMANDS.values())
    assert entries.count() == 243
    assert set(entries.values_list("actor_type", "actor_id", "outcome")) == {
        ("system", None, "executed")
    }
    by_key = {entry.idempotency_key: entry for entry in entries}
    photograph_payloads = 0
    for line in lines:
        command = COMMANDS[line["type"]]
        entry = by_key[f"world:1:small:{command}:{line['key']}"]
        assert entry.command_name == command
        assert set(entry.payload) == PAYLOADS[command], line["key"]
        text = json.dumps(entry.payload)
        assert len(text) < 700, line["key"]
        assert not [start for start in PNG_AS_TEXT if start in text]
        if line["type"] == "photograph":
            # Exactly the four names: two ids, the SHA-256 and the count.
            assert entry.payload == {
                "round_id": report["rows"][line["round"]],
                "unit_id": ids["units"][line["unit"]],
                "sha256": line["sha256"],
                "byte_count": line["byte_count"],
            }
            photograph_payloads += len(text)
        elif line["type"] == "notice":
            # No digest of a draft: the loader has read none.
            assert entry.payload == {
                "violation_id": report["violations"][line["violation"]],
                "notice_date": line["notice_date"],
                "cure_by": line["cure_by"],
                "letter_sha256": None,
            }
    assert photograph_payloads * 20 < pictures_bytes
    # Neither does a stored result, and no proposal was made.
    results = CommandResult.objects.filter(command_name__in=COMMANDS.values())
    assert results.count() == 243
    for result in results:
        text = json.dumps(result.result)
        assert len(text) < 300
        assert not [start for start in PNG_AS_TEXT if start in text]
        assert (result.actor_type, result.actor_id) == SYSTEM
    added = CommandResult.objects.get(
        idempotency_key=(
            f"world:1:small:add_inspection_photograph:{WALKED}:round:1:unit-001-0001"
        )
    ).result
    assert added is not None
    assert set(added) == {"photograph_id", "content_type", "width", "height"}
    assert Proposal.objects.count() == 0

    # Every row names the system, and none a staff member of the world.
    rows = stored(company)
    by_whom = {
        "rule": slice(6, 8),
        "round": slice(2, 4),
        "photograph": slice(7, 9),
        "finding": slice(5, 7),
        "notice": slice(8, 10),
        "closing": slice(6, 8),
    }
    for kind, where in by_whom.items():
        assert {held[where] for held in rows[kind].values()} == {SYSTEM}, kind
    staff_ids = set(ids["staff"].values())
    assert staff_ids and not staff_ids & {
        str(actor_id) for actor_id in entries.values_list("actor_id", flat=True)
    }


# --- The check ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_verify_inspections_sees_each_difference(
    folder: Path, tmp_path_factory: pytest.TempPathFactory, settings: Settings
) -> None:
    """protects=`verify_inspections` passes only when the database, the
    file and the report agree, so that a demo that lost a row or holds
    another letter than the world wrote is not released;
    fails_when=it exits 0, or does not name what differs, with a file or
    the report gone, an id in the report that the database does not hold
    for a line of each type and for a violation, two ids swapped, a
    report that says the last load executed a command, a letter in the
    database that is not the one the world's files give for one notice or
    for all fifteen, a file whose line was changed by hand, one more
    finding or one more round recorded by a person, or a photograph
    withdrawn;
    no_claim=seed 1, small scale; one change at a time. The ten tables
    refuse a change, so a row that is missing is shown by a report that
    names an id the database does not hold, and a letter that differs by
    a folder whose world gives another letter than the one stored: a
    notice's line with another digest never reaches that comparison, since
    the file is first held to the world's files.
    """
    ids = read_id_map(folder)
    company = ids["company"]
    assert load(folder).exit_code == 0
    assert verify(folder).exit_code == 0
    lines = written(folder)
    report = read_json(folder / REPORT_FILE)
    file = the_file(folder)
    copies = tmp_path_factory.mktemp("copies")

    def failing(copy: Path, *naming: str) -> str:
        ran = verify(copy)
        assert ran.exit_code == 1, ran.output
        for words in naming:
            assert words in ran.output, ran.output
        # The folder it was copied from still verifies.
        assert verify(folder).exit_code == 0
        return ran.output

    def a_copy(label: str) -> Path:
        # The events are not read, and are large: they stay behind.
        copy = copy_dir(folder, copies / label)
        (copy / EVENTS_FILE).unlink()
        return copy

    def with_report(copy: Path, changed: Json) -> None:
        (copy / REPORT_FILE).write_text(dump_line(changed), encoding="ascii")

    # A file taken away is named, and of two the first.
    for name in VERIFY_FILES:
        copy = a_copy(f"missing-{name}")
        (copy / name).unlink()
        ran = verify(copy)
        assert ran.exit_code == 1 and ran.output.count("\n") == 0
        assert f"{copy / name} is missing" in ran.output
    for first, second in ((0, 6), (3, 4), (4, 6), (1, 2)):
        copy = a_copy(f"missing-{first}-{second}")
        (copy / VERIFY_FILES[first]).unlink()
        (copy / VERIFY_FILES[second]).unlink()
        ran = verify(copy)
        assert ran.exit_code == 1 and ran.output.count("\n") == 0
        assert f"{copy / VERIFY_FILES[first]} is missing" in ran.output
        assert VERIFY_FILES[second] not in ran.output

    # A row that is missing: the report names an id the database does not
    # hold, for the last line of each type and for a violation.
    for kind in NAMES:
        key = [line["key"] for line in lines if line["type"] == kind][-1]
        copy = a_copy(f"no-such-{kind}")
        with_report(copy, {**report, "rows": {**report["rows"], key: DEAD}})
        failing(copy, f"{key}: the database holds no {kind} with its id")
    violation = max(report["violations"])
    copy = a_copy("no-such-violation")
    with_report(
        copy, {**report, "violations": {**report["violations"], violation: DEAD}}
    )
    failing(copy, f"{violation}: the database holds no violation with its id")
    # Two ids swapped in the report, of two photographs.
    first_key, second_key = (
        f"{WALKED}:round:1:unit-001-0001",
        f"{WALKED}:round:1:unit-001-0002",
    )
    swapped = dict(report["rows"])
    swapped[first_key], swapped[second_key] = swapped[second_key], swapped[first_key]
    copy = a_copy("swapped")
    with_report(copy, {**report, "rows": swapped})
    # Each of the two holds another row than its line, and other bytes.
    failing(copy, f"{first_key}: expected", f"{second_key}: expected", "4 problems")
    failing(copy, f"{first_key}: the database holds no bytes of its SHA-256")
    # A key the file does not have.
    copy = a_copy("another-key")
    with_report(copy, {**report, "rows": {**report["rows"], f"{WALKED}:round:3": DEAD}})
    failing(copy, "or their keys differ", "1 problems")
    # A report that says the last load executed a command.
    copy = a_copy("not-a-replay")
    assert load(copy).exit_code == 0
    assert verify(copy, "--expect-replay").exit_code == 0
    again = read_json(copy / REPORT_FILE)
    assert (again["commands_executed"], again["commands_replayed"]) == (0, 243)
    with_report(copy, {**again, "commands_executed": 1, "commands_replayed": 242})
    assert verify(copy).exit_code == 0
    ran = verify(copy, "--expect-replay")
    assert ran.exit_code == 1 and "it was to execute none" in ran.output

    # A letter that differs. The home of one notice has another label in
    # a copy of the world: that world's file gives another letter for it,
    # and the database holds the one the first world gave.
    notices = [line for line in lines if line["type"] == "notice"]
    per_home = [line["violation"].rsplit(":", 2)[0] for line in notices]
    notice = next(
        line
        for line in notices
        if per_home.count(line["violation"].rsplit(":", 2)[0]) == 1
    )
    home = notice["violation"].rsplit(":", 2)[0]
    copy = a_copy("another-label")
    world = read_json(copy / WORLD_FILE)
    (unit,) = [unit for unit in world["units"] if unit["key"] == home]
    unit["label"] += "A"
    (copy / WORLD_FILE).write_text(dump_line(world), encoding="ascii")
    assert build(copy).exit_code == 0
    with_report(copy, report)
    changed = written(copy)
    differing = [
        (was, now) for was, now in zip(lines, changed, strict=True) if was != now
    ]
    assert len(differing) == 1
    was, now = differing[0]
    assert was == notice and {**now, "letter_sha256": ""} == {
        **notice,
        "letter_sha256": "",
    }
    said = failing(copy, f"{notice['key']}: expected", "1 problems")
    set_company(company)
    letter = ViolationNotice.objects.get(pk=report["rows"][notice["key"]]).letter
    assert sha256(letter.encode("utf-8")) == notice["letter_sha256"]
    # The check names the letter the file gives and the one it found.
    assert now["letter_sha256"] in said and notice["letter_sha256"] in said
    # A company of another name: every letter of the file is another.
    copy = a_copy("another-company")
    world = read_json(copy / WORLD_FILE)
    world["company"]["name"] += " Two"
    (copy / WORLD_FILE).write_text(dump_line(world), encoding="ascii")
    assert build(copy).exit_code == 0
    with_report(copy, report)
    said = failing(copy, "15 problems")
    for line in notices:
        assert f"{line['key']}: expected" in said
    # A notice's line with another digest, written by hand: the file is
    # no longer what the world's files give, and that is what is said.
    copy = a_copy("another-digest")
    changed = written(copy)
    at = changed.index(notice)
    changed[at] = {**notice, "letter_sha256": "0" * 64}
    write_lines(copy, changed)
    said = failing(copy, f"{copy / INSPECTIONS_FILE} {NOT_THE_WORLDS} {copy} give")
    assert "expected" not in said and said.count("\n") == 0
    # So is a file with one line less.
    copy = a_copy("one-line-less")
    write_lines(copy, lines[:20] + lines[21:])
    failing(copy, NOT_THE_WORLDS)
    # A photograph's line that lacks its SHA-256, which is not held to the
    # world's files: the check says which value the line lacks.
    copy = a_copy("no-digest")
    changed = written(copy)
    del changed[10]["sha256"]
    write_lines(copy, changed)
    said = failing(copy, f"{copy / INSPECTIONS_FILE}: a line lacks 'sha256'")
    assert said.count("\n") == 0

    # A row more than the file holds. A person records one more finding,
    # on a home whose condition is still there: the folder itself no
    # longer verifies.
    seen = left(file)
    home, kind = seen.unrecorded[0]
    with rolled_back(UUID(company)):
        result = executed(
            "record_inspection_finding",
            {
                "photograph_id": report["rows"][f"{WALKED}:round:2:{home}"],
                "kind": kind,
                "observation": "It is still there, as it was in the round before.",
            },
            manager(ids),
        )
        assert result["opened"] is False
        ran = verify(folder)
        assert ran.exit_code == 1
        assert (
            f"{result['finding_id']}: a finding of the company that "
            "inspections.jsonl does not hold"
        ) in ran.output
        assert "1 problems" in ran.output
    assert verify(folder).exit_code == 0
    # A finding that opens a violation is two rows more, and a round a
    # person started one.
    home, kind = seen.new[0]
    with rolled_back(UUID(company)):
        result = executed(
            "record_inspection_finding",
            {
                "photograph_id": report["rows"][f"{WALKED}:round:2:{home}"],
                "kind": kind,
                "observation": "It was not there in the round before.",
            },
            manager(ids),
        )
        assert result["opened"] is True
        started = executed(
            "start_inspection_round",
            {"association_id": ids["associations"][WALKED], "walked_on": "2025-04-07"},
            manager(ids),
        )
        ran = verify(folder)
        assert ran.exit_code == 1 and "3 problems" in ran.output
        assert f"{result['violation_id']}: a violation of the company" in ran.output
        assert f"{result['finding_id']}: a finding of the company" in ran.output
        assert f"{started['round_id']}: a round of the company" in ran.output
    assert verify(folder).exit_code == 0

    # A photograph withdrawn: a clean home's, which nothing names.
    settings.PHOTOGRAPH_UPLOADS = True
    with rolled_back(UUID(company)):
        executed(
            "withdraw_inspection_photograph",
            {
                "photograph_id": report["rows"][f"{WALKED}:round:2:{seen.clean[0]}"],
                "why": "Added by mistake.",
            },
            manager(ids),
        )
        ran = verify(folder)
        assert ran.exit_code == 1
        assert (
            "1 photographs of the company are withdrawn, and inspections.jsonl "
            "withdraws none"
        ) in ran.output
        assert "1 problems" in ran.output
    assert verify(folder).exit_code == 0


# --- What stops a load -------------------------------------------------------------------


@pytest.mark.django_db
def test_load_inspections_needs_its_files_and_the_worlds_own_file(
    folder: Path, tmp_path_factory: pytest.TempPathFactory
) -> None:
    """protects=only the world's own inspections are loaded, and only
    into a world that was loaded whole with its documents recorded: a
    load that cannot end well changes nothing;
    fails_when=`load_inspections` runs a command with one of its six
    files missing and does not name it, with the documents' report gone
    or naming no id for a document, with a home that has no id, or with
    a file that is not what the world's files give: one whose line of a
    rule, a round, a photograph's scene, a finding, a notice or a closing
    was changed, one with a line removed or doubled, or the file of
    another seed;
    no_claim=seed 1 and seed 3 at the small scale; a photograph's SHA-256
    and byte count are not held here but by the command, which the next
    test shows.
    """
    ids = read_id_map(folder)
    company = ids["company"]
    before = _counts(company)
    kept = {name: (folder / name).read_bytes() for name in LOAD_FILES}
    lines = written(folder)

    def refused(*naming: str) -> None:
        ran = load(folder)
        assert ran.exit_code == 1, ran.output
        for words in naming:
            assert words in ran.output, ran.output
        assert ran.output.count("\n") == 0, ran.output
        assert not (folder / REPORT_FILE).exists()
        assert _counts(company) == before

    def restore() -> None:
        for name, content in kept.items():
            (folder / name).write_bytes(content)

    # Each of the six, by name; and of several the first in the stated
    # order.
    for name in LOAD_FILES:
        (folder / name).unlink()
        refused(f"{folder / name} is missing")
        restore()
    for name in reversed(LOAD_FILES):
        (folder / name).unlink()
        refused(f"{folder / name} is missing")
    restore()

    # The documents were not loaded: no report of them, or one that names
    # no id for a document of the file. And a home with no id.
    (folder / DOCUMENTS_REPORT_FILE).unlink()
    refused(f"{folder / DOCUMENTS_REPORT_FILE} is missing")
    (folder / DOCUMENTS_REPORT_FILE).write_text(
        dump_line({"commands_issued": 0, "documents": {}}), encoding="ascii"
    )
    refused(f"has no id for {WALKED}:rules; run load_documents")
    restore()
    id_map = json.loads(kept[ID_MAP_FILE])
    del id_map["units"]["unit-001-0002"]
    (folder / ID_MAP_FILE).write_text(dump_line(id_map), encoding="ascii")
    refused("has no id for unit-001-0002; run load_world")
    restore()

    # A file that is not what the world's files give: one value of one
    # line changed, for a line of each type.
    not_the_worlds = f"{folder / INSPECTIONS_FILE} {NOT_THE_WORLDS} {folder} give"
    changes: dict[str, list[tuple[str, Any]]] = {
        "rule": [("pickup_weekday", 4), ("section", "4")],
        "round": [("walked_on", "2025-02-13")],
        "photograph": [("unit", "unit-001-0101")],
        "finding": [("observation", "A car is parked on the grass.")],
        "notice": [
            ("cure_by", "2025-04-30"),
            ("letter_sha256", "0" * 64),
            ("number", 3),
        ],
        "closing": [("reason", "withdrawn")],
    }
    for kind, fields in changes.items():
        at = [place for place, line in enumerate(lines) if line["type"] == kind][-1]
        for field, value in fields:
            assert lines[at][field] != value
            write_lines(
                folder, [*lines[:at], {**lines[at], field: value}, *lines[at + 1 :]]
            )
            refused(not_the_worlds)
    # A scene's value: the home is drawn with a lawn nobody has kept.
    at = next(place for place, line in enumerate(lines) if line["type"] == "photograph")
    scene = {**lines[at]["scene"], "lawn": "overgrown"}
    assert scene != lines[at]["scene"]
    write_lines(folder, [*lines[:at], {**lines[at], "scene": scene}, *lines[at + 1 :]])
    refused(not_the_worlds)
    # A line removed, and a line twice.
    write_lines(folder, lines[:-1])
    refused(not_the_worlds)
    write_lines(folder, [*lines, lines[-1]])
    refused(not_the_worlds)
    # The file of another seed at the same scale: it parses, names the
    # same homes, and is not this world's.
    other = tmp_path_factory.mktemp("other-seed")
    write_world(other, 3, "small")
    write_documents(other)
    write_inspections(other)
    assert [line["key"] for line in written(other)][8:20] == [
        line["key"] for line in lines
    ][8:20]
    shutil.copy(other / INSPECTIONS_FILE, folder / INSPECTIONS_FILE)
    refused(not_the_worlds)

    # With its own files back, it loads.
    restore()
    loaded = load(folder)
    assert loaded.exit_code == 0, loaded.output
    assert "issued 243 commands, executed 243, replayed 0" in loaded.output
    assert verify(folder).exit_code == 0


@pytest.mark.django_db
def test_load_inspections_stops_at_bytes_that_are_not_the_ones_named(
    folder: Path,
) -> None:
    """protects=what a file is comes from its own bytes: a picture whose
    line names another SHA-256, or another count, than the drawing has is
    not stored, and a load that is refused stops where it is, says so,
    and can be finished by running it again;
    fails_when=`load_inspections` goes on after a command that did not
    end `executed`, stores the photograph, writes a report, loses the
    rows before it, or a second run executes them again;
    no_claim=the refusals tried are a photograph's line with another
    SHA-256 and one with another byte count; seed 1, small scale.
    """
    ids = read_id_map(folder)
    company = ids["company"]
    lines = written(folder)
    photographs = [
        place for place, line in enumerate(lines) if line["type"] == "photograph"
    ]
    # The third photograph: eight rule lines, two rounds and two
    # photographs stand before it.
    at = photographs[2]
    assert at == 12
    key = lines[at]["key"]
    set_company(company)
    audits = AuditEntry.objects.count()

    def stopped(changed: Json, executed_before: int, replayed_before: int) -> None:
        write_lines(folder, [*lines[:at], changed, *lines[at + 1 :]])
        ran = load(folder)
        assert ran.exit_code == 1, ran.output
        assert (
            f"{key}: add_inspection_photograph ended rejected_invalid "
            f"(bytes_differ), as command 13 of 243; {executed_before} were "
            f"executed and {replayed_before} replayed before it"
        ) in ran.output
        assert not (folder / REPORT_FILE).exists()
        # The rows before that line are stored, and none after it: no
        # photograph of that home, and no bytes of it.
        set_company(company)
        assert row_counts() == {
            **NO_ROWS,
            "inspection_rule": 8,
            "inspection_round": 2,
            "inspection_photograph": 2,
            "inspection_photograph_image": 2,
        }
        assert not InspectionPhotograph.objects.filter(
            unit_id=ids["units"][lines[at]["unit"]]
        ).exists()

    other_digest = sha256(b"another picture")
    assert lines[at]["sha256"] != other_digest
    stopped({**lines[at], "sha256": other_digest}, 12, 0)
    set_company(company)
    assert AuditEntry.objects.count() == audits + 12 + 1
    # Nothing is verified without a report.
    checked = verify(folder)
    assert checked.exit_code == 1
    assert f"{folder / REPORT_FILE} is missing" in checked.output
    # Running it again replays what was stored and stops at the same
    # place, also for a count that is not the picture's.
    stopped({**lines[at], "byte_count": lines[at]["byte_count"] + 1}, 0, 12)
    # With the file as it was written it finishes, and the rows are the
    # file's.
    write_lines(folder, lines)
    finished = load(folder)
    assert finished.exit_code == 0, finished.output
    assert "issued 243 commands, executed 231, replayed 12" in finished.output
    assert verify(folder).exit_code == 0
    set_company(company)
    assert row_counts() == SMALL_ROWS


@pytest.mark.django_db
@pytest.mark.parametrize("lacking", ["sha256", "byte_count"])
def test_a_photographs_line_that_lacks_a_value_stops_the_load_before_any_command(
    folder: Path, lacking: str
) -> None:
    """protects=a file that is not what the world's files give is loaded
    in no part: `load_inspections` says of itself that it exits 1 before
    any command for such a file, with a reason a person can read;
    fails_when=for a file whose first photograph's line lacks its SHA-256
    or its byte count, which `build_inspections` never writes, the load
    executes a command, ends in anything but one line that names the
    file, or writes a report;
    no_claim=the two values that come from drawing a picture are the only
    ones the load does not hold to the world's files before it starts; a
    value that is there and wrong is held by the command, which the test
    above shows; seed 1, small scale.
    """
    ids = read_id_map(folder)
    company = ids["company"]
    before = _counts(company)
    lines = written(folder)
    at = next(place for place, line in enumerate(lines) if line["type"] == "photograph")
    assert at == 10 and lacking in lines[at]
    without = {name: value for name, value in lines[at].items() if name != lacking}
    write_lines(folder, [*lines[:at], without, *lines[at + 1 :]])

    try:
        ran = load(folder)
    except KeyError as error:
        executed_before = _counts(company)["command_result"] - before["command_result"]
        pytest.fail(
            f"load_inspections ended in KeyError({error}) and not in a refusal, "
            f"after it had executed {executed_before} commands"
        )
    assert ran.exit_code == 1, ran.output
    assert str(folder / INSPECTIONS_FILE) in ran.output, ran.output
    assert ran.output.count("\n") == 0, ran.output
    assert not (folder / REPORT_FILE).exists()
    assert _counts(company) == before


# --- A hosted copy -------------------------------------------------------------------------


@pytest.mark.django_db
def test_a_copy_that_takes_no_photograph_from_a_person_is_loaded_all_the_same(
    folder: Path, settings: Settings
) -> None:
    """protects=a hosted copy, which takes in no photograph from a person,
    still gains the demo's drawn pictures at its release: the system
    actor is not refused;
    fails_when=with `PHOTOGRAPH_UPLOADS` false the load is refused or
    stores another number of photographs than 200, the check fails after
    it, or a staff member's adding of one of the world's own pictures is
    carried out or ends with another code than `uploads_off`;
    no_claim=the setting is put in place here; that a host's settings
    give false is scripts/check_prod.sh's to read; seed 1, small scale.
    """
    settings.PHOTOGRAPH_UPLOADS = False
    ids = read_id_map(folder)
    company = ids["company"]
    lines = written(folder)
    loaded = load(folder)
    assert loaded.exit_code == 0, loaded.output
    assert "issued 243 commands, executed 243, replayed 0" in loaded.output
    assert verify(folder).exit_code == 0
    set_company(company)
    assert row_counts() == SMALL_ROWS
    assert InspectionPhotograph.objects.filter(added_by_type="system").count() == 200

    # A person is refused on that copy, with a picture the company holds:
    # the first home's picture of round 1, for the second home in round 2.
    report = read_json(folder / REPORT_FILE)
    (line,) = [
        line for line in lines if line["key"] == f"{WALKED}:round:1:unit-001-0001"
    ]
    picture = pictures.draw(scene_from(line["scene"]))
    assert sha256(picture) == line["sha256"]
    with beside(picture):
        outcome = run_command(
            "add_inspection_photograph",
            {
                "round_id": report["rows"][f"{WALKED}:round:2"],
                "unit_id": ids["units"]["unit-001-0002"],
                "sha256": line["sha256"],
                "byte_count": line["byte_count"],
            },
            manager(ids),
        )
    assert (outcome.outcome, outcome.error_code) == ("rejected_invalid", "uploads_off")
    assert row_counts() == SMALL_ROWS
