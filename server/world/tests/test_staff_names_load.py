"""The names of the world's staff in the database (N1-9, N1-16 and N1-17
of docs/specs/n1-names-and-records.md): `build_staff_names`,
`load_staff_names` and `verify_staff_names` on a freshly loaded small
world.

Every test loads seed 1's small world into a company of its own, inside
the test's transaction, and runs the three commands the way `manage.py`
does. The small world's two staff members both have a name in the table,
so the tests that need a staff member with none add the full scale's
read-only member to the copy of world.json before it is loaded.
"""

import json
import shutil
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest

from accounts.models import StaffUser
from accounts.names import fold_name
from actions.models import CommandResult
from actions.tests.world import table_counts
from audit.models import AuditEntry
from conftest import executed, staff_actor
from ledger.tests.actors import system_actor
from tenancy.context import set_company
from world.generator import EVENTS_FILE, WORLD_FILE, dump_line
from world.loader import ID_MAP_FILE, LOAD_REPORT_FILE
from world.staff_names import REPORT_FILE, STAFF_NAMES_FILE
from world.tests.conftest import Written
from world.tests.loading import (
    Ran,
    expected_counts,
    load,
    read_id_map,
    read_json,
    read_report,
    read_world,
    run,
    write_world_file,
)
from world.tests.replaying import copy_dir, loaded_dir

Json = dict[str, Any]

COMMAND = "set_staff_name"
# The two names the small world's file holds, written out here.
SMALL_NAMES = [
    {"key": "staff-admin", "name": "Morgan Ellery"},
    {"key": "staff-manager-1", "name": "Dana Whitcombe"},
]
# The full scale's read-only member, whom the table leaves with no name.
READ_ONLY = {
    "key": "staff-readonly",
    "email": "readonly@example.com",
    "role": "read_only",
}


def build(folder: Path) -> Ran:
    return run("build_staff_names", folder)


def load_names(folder: Path) -> Ran:
    return run("load_staff_names", folder)


def verify(folder: Path, *flags: str) -> Ran:
    return run("verify_staff_names", folder, *flags)


def written(folder: Path) -> list[Json]:
    """The lines of staff-names.jsonl in `folder`."""
    lines = (folder / STAFF_NAMES_FILE).read_bytes().splitlines()
    return [json.loads(line) for line in lines]


def write_lines(folder: Path, lines: list[Json]) -> None:
    (folder / STAFF_NAMES_FILE).write_text(
        "".join(dump_line(line) for line in lines), encoding="ascii"
    )


def names(company_id: str) -> dict[str, tuple[str | None, str | None]]:
    """The name and the folded name of every staff member of the company,
    by id."""
    set_company(company_id)
    return {
        str(staff_id): (name, folded)
        for staff_id, name, folded in StaffUser.objects.values_list(
            "id", "name", "name_folded"
        )
    }


def _counts(company_id: str) -> dict[str, int]:
    set_company(company_id)
    return table_counts()


@pytest.fixture
def folder(tmp_path: Path, small_world: Written, staff_password: str, db: None) -> Path:
    """A folder with seed 1's small world, loaded, and the file of its
    staff's names built: what `make staff-names` leaves after `make
    load-world`."""
    path = loaded_dir(tmp_path, small_world)
    built = build(path)
    assert built.exit_code == 0, built.output
    assert "no hash is pinned for this scale" in built.output
    assert written(path) == SMALL_NAMES
    return path


@pytest.fixture
def folder_with_no_name(
    tmp_path: Path, small_world: Written, staff_password: str, db: None
) -> Path:
    """The same, for a small world to which the read-only member was added
    before it was loaded: three staff members, of whom the file names two."""
    for name in (WORLD_FILE, EVENTS_FILE):
        shutil.copy(small_world.folder / name, tmp_path / name)
    world = read_world(tmp_path)
    world["staff"] = [*world["staff"], READ_ONLY]
    write_world_file(tmp_path, world)
    loaded = load(tmp_path)
    assert loaded.exit_code == 0, loaded.output
    assert build(tmp_path).exit_code == 0
    assert written(tmp_path) == SMALL_NAMES
    return tmp_path


# --- N1-16 -------------------------------------------------------------------------


@pytest.mark.django_db
def test_the_names_load_and_verify(folder: Path) -> None:
    """protects=the names of the world's staff are in the database exactly
    as written, once, set by the system;
    fails_when=a name or its fold is missing or altered, the report names
    another id, a load runs a command with one of its three files missing
    or with a file that is not the world's own, a second load executes
    anything, `--expect-replay` passes after a first load, or an entry of
    the load names a staff member or an agent as its actor;
    no_claim=seed 1, small scale, whose two staff members both have a name.
    """
    world = read_world(folder)
    ids = read_id_map(folder)
    company = ids["company"]
    lines = written(folder)
    assert [member["key"] for member in world["staff"]] == [
        line["key"] for line in lines
    ]
    loader_files = {
        name: (folder / name).read_bytes() for name in (ID_MAP_FILE, LOAD_REPORT_FILE)
    }
    before = _counts(company)
    assert before == expected_counts(world)
    # The loader made the staff with no name.
    assert set(names(company).values()) == {(None, None)}
    # On a fresh folder nothing is verified: no load has written a report.
    fresh = verify(folder, "--expect-replay")
    assert fresh.exit_code == 1
    assert f"{folder / REPORT_FILE} is missing" in fresh.output

    kept = {
        name: (folder / name).read_bytes()
        for name in (WORLD_FILE, STAFF_NAMES_FILE, ID_MAP_FILE)
    }

    def refused(naming: str) -> None:
        ran = load_names(folder)
        assert ran.exit_code == 1, ran.output
        assert naming in ran.output and ran.output.count("\n") == 0, ran.output
        assert not (folder / REPORT_FILE).exists()
        assert _counts(company) == before
        assert set(names(company).values()) == {(None, None)}

    # With id-map.json taken away the load names it, and sets nothing. The
    # first of the three that is missing is named, in the stated order.
    (folder / ID_MAP_FILE).unlink()
    refused(f"{folder / ID_MAP_FILE} is missing")
    (folder / STAFF_NAMES_FILE).unlink()
    refused(f"{folder / STAFF_NAMES_FILE} is missing")
    (folder / WORLD_FILE).unlink()
    refused(f"{folder / WORLD_FILE} is missing")
    for name, content in kept.items():
        (folder / name).write_bytes(content)
    # A file whose one name was changed is not the world's own.
    changed = written(folder)
    assert changed[1]["name"] == "Dana Whitcombe"
    changed[1]["name"] = "Dana Whitcomb"
    write_lines(folder, changed)
    refused("is not what")
    # So is one that lacks a line, and one with a line more.
    write_lines(folder, lines[:1])
    refused("is not what")
    write_lines(folder, [*lines, {"key": "staff-readonly", "name": "Avery Quill"}])
    refused("is not what")
    # A world that was not loaded whole: a staff member with no id.
    (folder / STAFF_NAMES_FILE).write_bytes(kept[STAFF_NAMES_FILE])
    id_map = json.loads(kept[ID_MAP_FILE])
    del id_map["staff"]["staff-manager-1"]
    (folder / ID_MAP_FILE).write_text(dump_line(id_map), encoding="ascii")
    refused("has no id for staff-manager-1")
    (folder / ID_MAP_FILE).write_bytes(kept[ID_MAP_FILE])

    # With its own files back, it loads: one command for each line.
    first = load_names(folder)
    assert first.exit_code == 0, first.output
    assert (
        f"issued {len(lines)} commands, executed {len(lines)}, replayed 0"
        in first.output
    )
    report = read_json(folder / REPORT_FILE)
    assert set(report) == {
        "commands_issued",
        "commands_executed",
        "commands_replayed",
        "staff",
    }
    assert (
        report["commands_issued"],
        report["commands_executed"],
        report["commands_replayed"],
    ) == (len(lines), len(lines), 0)
    # Each staff member of the file has its name and its fold, and the
    # report maps each key to the staff member's id.
    stored = names(company)
    assert len(stored) == len(lines) == 2
    for line in lines:
        staff_id = ids["staff"][line["key"]]
        assert stored[staff_id] == (line["name"], fold_name(line["name"])), line
    assert report["staff"] == {line["key"]: ids["staff"][line["key"]] for line in lines}
    verified = verify(folder)
    assert verified.exit_code == 0, verified.output
    assert (
        "2 staff members have their names in the database as written, and 0 have none"
    ) in verified.output
    # A first load is not a replay.
    assert verify(folder, "--expect-replay").exit_code == 1

    # One audit entry for each line, under the key the loader's own keys
    # are built like, with the staff member's id and the name in its
    # payload, and the system as its actor.
    set_company(company)
    entries = AuditEntry.objects.filter(command_name=COMMAND)
    assert entries.count() == len(lines)
    assert set(entries.values_list("actor_type", "actor_id", "outcome")) == {
        ("system", None, "executed")
    }
    assert sorted(
        key or "" for key in entries.values_list("idempotency_key", flat=True)
    ) == sorted(f"world:1:small:{COMMAND}:{line['key']}" for line in lines)
    assert sorted(
        (entry.payload["staff_user_id"], entry.payload["name"]) for entry in entries
    ) == sorted((ids["staff"][line["key"]], line["name"]) for line in lines)
    assert all(sorted(entry.payload) == ["name", "staff_user_id"] for entry in entries)
    # The world's staff exist, and none of them is the actor of an entry.
    staff_ids = set(ids["staff"].values())
    assert staff_ids and not staff_ids & {
        str(actor_id) for actor_id in entries.values_list("actor_id", flat=True)
    }

    # `load_world`'s own counts and report are unchanged: what the loader
    # made is as it was, and only the names' commands are new.
    after_first = _counts(company)
    assert after_first == {
        **before,
        "command_result": before["command_result"] + len(lines),
        "audit_entry": before["audit_entry"] + len(lines),
    }
    for name, content in loader_files.items():
        assert (folder / name).read_bytes() == content, name

    # A second load executes nothing, and writes nothing to the database.
    second = load_names(folder)
    assert second.exit_code == 0, second.output
    assert f"issued {len(lines)} commands, executed 0, replayed {len(lines)}" in (
        second.output
    )
    assert _counts(company) == after_first
    assert names(company) == stored
    assert read_json(folder / REPORT_FILE) == {
        "commands_issued": len(lines),
        "commands_executed": 0,
        "commands_replayed": len(lines),
        "staff": report["staff"],
    }
    replayed = verify(folder, "--expect-replay")
    assert replayed.exit_code == 0, replayed.output
    assert verify(folder).exit_code == 0
    # Building again removes the report, which a new file makes stale, and
    # does not change the file.
    content = (folder / STAFF_NAMES_FILE).read_bytes()
    assert build(folder).exit_code == 0
    assert not (folder / REPORT_FILE).exists()
    assert (folder / STAFF_NAMES_FILE).read_bytes() == content


@pytest.mark.django_db
def test_load_staff_names_stops_at_a_name_that_is_refused(folder: Path) -> None:
    """protects=a load that is refused stops where it is and says so: the
    names before the refusal stay set and no report is written;
    fails_when=`load_staff_names` goes on after a command that did not end
    `executed`, writes a report, loses the name before it, or a second run
    executes that name again;
    no_claim=the one refusal tried is a name an agent of the company
    holds, which is what a first release meets where a visitor has made
    such an agent; it is not guarded against.
    """
    ids = read_id_map(folder)
    company = ids["company"]
    lines = written(folder)
    set_company(company)
    executed("create_agent", {"name": "Dana  WHITCOMBE"}, system_actor(UUID(company)))
    audits = AuditEntry.objects.count()

    ran = load_names(folder)
    assert ran.exit_code == 1, ran.output
    assert (
        f"staff-manager-1: {COMMAND} ended rejected_invalid (name_of_agent), as "
        f"command 2 of {len(lines)}; 1 were executed and 0 replayed before it"
    ) in ran.output
    assert not (folder / REPORT_FILE).exists()
    # The name before that line is set, and the refused one is not.
    stored = names(company)
    assert stored[ids["staff"]["staff-admin"]] == ("Morgan Ellery", "morgan ellery")
    assert stored[ids["staff"]["staff-manager-1"]] == (None, None)
    set_company(company)
    assert AuditEntry.objects.count() == audits + 2
    # Nothing is verified without a report.
    checked = verify(folder)
    assert checked.exit_code == 1
    assert f"{folder / REPORT_FILE} is missing" in checked.output
    # Running it again replays what was set and stops at the same place.
    again = load_names(folder)
    assert again.exit_code == 1
    assert "0 were executed and 1 replayed before it" in again.output
    assert names(company) == stored


# --- N1-17 -------------------------------------------------------------------------


@pytest.mark.django_db
def test_verify_staff_names_sees_each_difference(
    folder_with_no_name: Path, tmp_path_factory: pytest.TempPathFactory
) -> None:
    """protects=`verify_staff_names` passes only when the database, the
    file and the report agree, the member the file gives no name among
    them;
    fails_when=it exits 0 with one name changed in the database by the
    command, a name set for the staff member the file gives none, one name
    removed, two ids swapped in a copy of the report, a key the file does
    not have in one, the report gone, or, under `--expect-replay`, a
    report that says a command was executed;
    no_claim=seed 1, small scale, with the read-only member added to
    world.json before the load; one change at a time, each made by the
    world's admin through the command.
    """
    folder = folder_with_no_name
    ids = read_id_map(folder)
    company = ids["company"]
    lines = written(folder)
    assert sorted(ids["staff"]) == ["staff-admin", "staff-manager-1", "staff-readonly"]
    assert load_names(folder).exit_code == 0
    ran = verify(folder)
    assert ran.exit_code == 0, ran.output
    assert (
        "2 staff members have their names in the database as written, and 1 have none"
    ) in ran.output
    report = read_json(folder / REPORT_FILE)
    assert sorted(report["staff"]) == ["staff-admin", "staff-manager-1"]
    manager_id = ids["staff"]["staff-manager-1"]
    read_only_id = ids["staff"]["staff-readonly"]

    def set_name(staff_id: str, name: str | None) -> None:
        """The world's admin gives a staff member a name, or takes it."""
        set_company(company)
        admin = staff_actor(UUID(ids["staff"]["staff-admin"]))
        executed(COMMAND, {"staff_user_id": staff_id, "name": name}, admin)

    def failing(naming: str, problems: int = 1) -> None:
        ran = verify(folder)
        assert ran.exit_code == 1, ran.output
        assert naming in ran.output, ran.output
        assert f"{problems} problems" in ran.output, ran.output

    # One name changed in the database by the command.
    set_name(manager_id, "Dana Whitcomb")
    failing(
        "staff-manager-1: expected the name 'Dana Whitcombe', found the name "
        "'Dana Whitcomb'"
    )
    set_name(manager_id, "Dana Whitcombe")
    assert verify(folder).exit_code == 0
    # A name set for the staff member the file gives none.
    set_name(read_only_id, "Avery Quillfeather")
    failing("staff-readonly: expected no name, found the name 'Avery Quillfeather'")
    set_name(read_only_id, None)
    assert verify(folder).exit_code == 0
    # One name removed.
    set_name(manager_id, None)
    failing("staff-manager-1: expected the name 'Dana Whitcombe', found no name")
    # Two of them at once are two problems.
    set_name(read_only_id, "Avery Quillfeather")
    failing("staff-readonly: expected no name", problems=2)
    set_name(read_only_id, None)
    set_name(manager_id, "Dana Whitcombe")
    assert verify(folder).exit_code == 0

    copies = tmp_path_factory.mktemp("copies")
    order = (WORLD_FILE, STAFF_NAMES_FILE, ID_MAP_FILE, REPORT_FILE)

    def a_copy(label: str) -> Path:
        # The events are not read, and are large: they stay behind.
        copy = copy_dir(folder, copies / label)
        (copy / EVENTS_FILE).unlink()
        return copy

    def failing_copy(copy: Path, naming: str) -> None:
        ran = verify(copy)
        assert ran.exit_code == 1, ran.output
        assert naming in ran.output, ran.output
        # The folder it was copied from still verifies.
        assert verify(folder).exit_code == 0

    # Two ids swapped in a copy of the report.
    copy = a_copy("swapped")
    swapped = {**report, "staff": dict(report["staff"])}
    swapped["staff"]["staff-admin"] = report["staff"]["staff-manager-1"]
    swapped["staff"]["staff-manager-1"] = report["staff"]["staff-admin"]
    (copy / REPORT_FILE).write_text(dump_line(swapped), encoding="ascii")
    failing_copy(copy, f"staff-admin: {REPORT_FILE} names another staff member than")
    failing_copy(copy, "staff-manager-1: ")
    failing_copy(copy, "2 problems")
    # A key the file does not have, and one fewer than it has.
    copy = a_copy("another-key")
    other = {**report, "staff": {**report["staff"], "staff-readonly": read_only_id}}
    (copy / REPORT_FILE).write_text(dump_line(other), encoding="ascii")
    failing_copy(copy, "or their keys differ")
    copy = a_copy("a-key-fewer")
    other = {**report, "staff": {"staff-admin": report["staff"]["staff-admin"]}}
    (copy / REPORT_FILE).write_text(dump_line(other), encoding="ascii")
    failing_copy(copy, "or their keys differ")
    # A line of the file changed in a copy: the database holds another name.
    copy = a_copy("changed-line")
    changed = written(copy)
    changed[0]["name"] = "Morgan Ellory"
    write_lines(copy, changed)
    failing_copy(copy, "staff-admin: expected the name 'Morgan Ellory'")
    # A line more, for the member who has none.
    copy = a_copy("a-line-more")
    write_lines(copy, [*lines, {"key": "staff-readonly", "name": "Avery Quill"}])
    failing_copy(copy, "staff-readonly: expected the name 'Avery Quill', found no name")

    # The report taken away.
    copy = a_copy("no-report")
    (copy / REPORT_FILE).unlink()
    failing_copy(copy, f"{copy / REPORT_FILE} is missing")
    # Two of the four files taken away: the first of them is named.
    for first, second in ((0, 3), (1, 2), (2, 3), (1, 3), (0, 1)):
        copy = a_copy(f"missing-{first}-{second}")
        (copy / order[first]).unlink()
        (copy / order[second]).unlink()
        ran = verify(copy)
        assert ran.exit_code == 1 and ran.output.count("\n") == 0
        assert f"{copy / order[first]} is missing" in ran.output
        assert order[second] not in ran.output

    # A report that says the last load executed a command.
    copy = a_copy("not-a-replay")
    assert load_names(copy).exit_code == 0
    assert verify(copy, "--expect-replay").exit_code == 0
    again = read_json(copy / REPORT_FILE)
    (copy / REPORT_FILE).write_text(
        dump_line(
            {
                **again,
                "commands_executed": 1,
                "commands_replayed": again["commands_replayed"] - 1,
            }
        ),
        encoding="ascii",
    )
    assert verify(copy).exit_code == 0
    ran = verify(copy, "--expect-replay")
    assert ran.exit_code == 1 and "it was to execute none" in ran.output


# --- N1-9 --------------------------------------------------------------------------


def stored_commands(company_id: str) -> dict[str, tuple[str, str]]:
    """Every stored command of the company, by its idempotency key: the
    command's name and the hash of its payload."""
    set_company(company_id)
    return {
        key: (command_name, payload_sha256)
        for key, command_name, payload_sha256 in CommandResult.objects.values_list(
            "idempotency_key", "command_name", "payload_sha256"
        )
    }


def bootstrap_payloads(company_id: str) -> list[tuple[str, Json]]:
    """The audit entries the two bootstrap functions wrote, oldest first:
    the command's name and the payload."""
    set_company(company_id)
    return [
        (entry.command_name, entry.payload)
        for entry in AuditEntry.objects.filter(
            command_name__in=("bootstrap_company", "create_staff")
        ).order_by("occurred_at", "id")
    ]


@pytest.mark.django_db
def test_the_worlds_load_is_a_replay_after_the_names(folder: Path) -> None:
    """protects=no command that existed gained a field with this piece: a
    world that was loaded before the names is found loaded after them, and
    the staff are still made as they were;
    fails_when=the payload stored under a key that existed hashes
    otherwise after the names are loaded, `load_world` run again executes
    a command or writes another id-map.json, a staff member's audit entry
    gains a name, or the names' own keys are not the loader's kind, one
    for each line;
    no_claim=seed 1, small scale; the hashes are compared with what this
    same code stored a moment before, and that a payload of `main` hashes
    alike rests on no command's payload having changed, which the branch's
    diff shows.
    """
    world = read_world(folder)
    ids = read_id_map(folder)
    company = ids["company"]
    lines = written(folder)
    # The hash of the payload of every stored command is noted.
    noted = stored_commands(company)
    assert len(noted) == expected_counts(world)["command_result"] > 0
    id_map = (folder / ID_MAP_FILE).read_bytes()
    runs = read_report(folder)
    assert [entry["commands_replayed"] for entry in runs] == [0]
    # The staff were made by the two bootstrap functions, with these
    # payloads and no other: the admin by `bootstrap_company`, and the
    # manager by `create_staff`. Written out here.
    made = [
        (
            "bootstrap_company",
            {"name": world["company"]["name"], "admin_email": "admin@example.com"},
        ),
        ("create_staff", {"email": "manager1@example.com", "role": "manager"}),
    ]
    assert bootstrap_payloads(company) == made

    # The names are built and loaded.
    assert load_names(folder).exit_code == 0
    assert verify(folder).exit_code == 0

    # `load_world` run again executes no command and leaves id-map.json
    # byte for byte.
    again = load(folder)
    assert again.exit_code == 0, again.output
    runs = read_report(folder)
    assert len(runs) == 2
    assert runs[-1]["commands_executed"] == 0
    assert runs[-1]["commands_replayed"] == runs[-1]["commands_issued"] == len(noted)
    assert (folder / ID_MAP_FILE).read_bytes() == id_map
    # Every hash noted is what it was, and the keys that are new are the
    # names' own, one for each line of the file.
    after = stored_commands(company)
    assert {key: after[key] for key in noted} == noted
    assert sorted(set(after) - set(noted)) == sorted(
        f"world:1:small:{COMMAND}:{line['key']}" for line in lines
    )
    assert {after[key][0] for key in set(after) - set(noted)} == {COMMAND}
    # The two audit entries of the bootstrap hold the payloads they held.
    assert bootstrap_payloads(company) == made
    # The names are still there, and the names' own load is a replay too.
    assert load_names(folder).exit_code == 0
    assert verify(folder, "--expect-replay").exit_code == 0
