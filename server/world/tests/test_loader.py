"""The loader: it creates exactly the generated company (C3-6), a crash at
any point is recovered by a rerun (C3-7), it refuses a database that already
uses its staff emails (C3-8), and it stops on a refused command (C3-9)."""

import os
from collections.abc import Callable
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from accounts.bootstrap import create_company, create_staff
from accounts.models import StaffUser
from actions.execute import execute
from actions.models import CommandResult
from actions.tests.world import table_counts, table_rows
from audit.models import AuditEntry
from conftest import PASSWORD, ApiClient, TwoCompanies
from tenancy.context import set_company
from world import generator, loader
from world.loader import (
    DEFAULT_BATCH_SIZE,
    ID_MAP_FILE,
    LOAD_REPORT_FILE,
    LoadError,
    Step,
    entity_steps,
    idempotency_key,
    payload_for,
    staff_emails_taken,
    write_json,
)
from world.tests.loading import (
    Json,
    assert_loaded,
    command_count,
    expected_counts,
    load,
    read_id_map,
    read_report,
    read_world,
    tiny_dir,
    tiny_world,
    verify,
    write_world_file,
)

REPORT_KEYS = {
    "run",
    "commands_issued",
    "commands_executed",
    "commands_replayed",
    "elapsed_seconds",
}


class Crash(Exception):
    """Stands in for the process dying: nothing in the loader catches it."""


def _files(folder: Path) -> dict[str, bytes]:
    """Every file in `folder` and its bytes."""
    return {path.name: path.read_bytes() for path in sorted(folder.iterdir())}


def _writes(captured: CaptureQueriesContext) -> list[str]:
    """The captured statements that change a row."""
    changing = ("INSERT", "UPDATE", "DELETE", "TRUNCATE", "MERGE", "COPY")
    return [
        query["sql"]
        for query in captured.captured_queries
        if query["sql"].lstrip().upper().startswith(changing)
    ]


def _counts(company_id: str) -> dict[str, int]:
    set_company(company_id)
    return table_counts()


# C3-6


@pytest.mark.django_db
def test_loader_small_roundtrip(
    small_dir: Path, staff_password: str, two_companies: TwoCompanies
) -> None:
    """protects=loading creates exactly the generated company, and reloading
    changes nothing;
    fails_when=a count differs from `world.json`, or a rerun adds a row;
    no_claim=small scale, inside one transaction.
    """
    world = read_world(small_dir)
    commands = command_count(world)
    assert commands > 1000
    # Two other companies hold rows of their own, which must stay as they are.
    set_company(two_companies.a.id)
    others_before = table_rows()

    first = load(small_dir)
    assert first.exit_code == 0, first.output
    ids = read_id_map(small_dir)

    # Exactly the generated company: every count, then every row.
    counts = _counts(ids["company"])
    assert counts == expected_counts(world)
    assert_loaded(world, ids)
    # Every entry is an executed command of the system actor.
    assert not AuditEntry.objects.exclude(outcome="executed").exists()
    assert not AuditEntry.objects.exclude(actor_type="system").exists()

    checked = verify(small_dir)
    assert checked.exit_code == 0, checked.output
    assert "FAILED" not in checked.output
    # Nothing has been replayed yet.
    assert verify(small_dir, "--expect-replay").exit_code == 1

    (run_1,) = read_report(small_dir)
    assert set(run_1) == REPORT_KEYS
    assert (
        run_1["run"],
        run_1["commands_issued"],
        run_1["commands_executed"],
        run_1["commands_replayed"],
    ) == (1, commands, commands, 0)
    assert isinstance(run_1["elapsed_seconds"], float)
    assert run_1["elapsed_seconds"] > 0

    # Reloading changes nothing: no row, no count, and the same id map.
    rows = table_rows()
    id_map_bytes = (small_dir / ID_MAP_FILE).read_bytes()
    second = load(small_dir)
    assert second.exit_code == 0, second.output
    assert _counts(ids["company"]) == counts
    assert table_rows() == rows
    assert (small_dir / ID_MAP_FILE).read_bytes() == id_map_bytes

    report = read_report(small_dir)
    assert report[0] == run_1
    assert len(report) == 2
    assert (
        report[1]["run"],
        report[1]["commands_issued"],
        report[1]["commands_executed"],
        report[1]["commands_replayed"],
    ) == (2, commands, 0, commands)
    replayed = verify(small_dir, "--expect-replay")
    assert replayed.exit_code == 0, replayed.output
    assert verify(small_dir, "--max-seconds", "300").exit_code == 0

    set_company(two_companies.a.id)
    assert table_rows() == others_before

    # The staff were given the password the loader read.
    for staff in world["staff"]:
        assert ApiClient().login(staff["email"], staff_password).status_code == 200


# C3-7


def _crash(*args: Any, **kwargs: Any) -> Any:
    raise Crash


def _crash_after(calls: int) -> Callable[..., Any]:
    """`execute`, except that the call after the first `calls` raises."""
    made = 0

    def counted(*args: Any, **kwargs: Any) -> Any:
        nonlocal made
        if made == calls:
            raise Crash
        made += 1
        return execute(*args, **kwargs)

    return counted


@pytest.mark.django_db
@pytest.mark.parametrize(
    "stop", ["id_map_first_written", "staff_created", "200_commands_issued"]
)
def test_loader_resumes_after_crash(
    stop: str, small_dir: Path, staff_password: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=a crash at any stage is recovered by rerunning;
    fails_when=a rerun fails or leaves counts wrong after any of the three
    stops;
    no_claim=three stop points only.
    """
    world = read_world(small_dir)
    commands = command_count(world)
    nothing = dict.fromkeys(expected_counts(world), 0)
    # What is in the database when the loader stops, and how many commands
    # the rerun finds already done.
    if stop == "id_map_first_written":
        # The company id is on disk and nothing has been inserted.
        patched, crash = "create_company", _crash
        at_crash, done = nothing, 0
    elif stop == "staff_created":
        patched, crash = "execute", _crash_after(0)
        at_crash = {**nothing, "company": 1, "staff_user": 2, "audit_entry": 2}
        done = 0
    else:
        # Four batches of 50 are complete: 3 associations and 197 units.
        patched, crash = "execute", _crash_after(200)
        assert len(world["associations"]) == 3
        at_crash = {
            **nothing,
            "company": 1,
            "staff_user": 2,
            "association": 3,
            "unit": 197,
            "command_result": 200,
            "audit_entry": 202,
        }
        done = 200

    with monkeypatch.context() as patch:
        patch.setattr(loader, patched, crash)
        with pytest.raises(Crash):
            load(small_dir, "--batch-size", "50")

    # A crashed run leaves the company id and no report.
    crashed = read_id_map(small_dir)
    assert set(crashed) == {"company"}
    assert not (small_dir / LOAD_REPORT_FILE).exists()
    assert _counts(crashed["company"]) == at_crash
    assert verify(small_dir).exit_code == 1

    rerun = load(small_dir, "--batch-size", "50")
    assert rerun.exit_code == 0, rerun.output
    ids = read_id_map(small_dir)
    # The same company, now complete.
    assert ids["company"] == crashed["company"]
    assert _counts(ids["company"]) == expected_counts(world)
    assert_loaded(world, ids)
    checked = verify(small_dir)
    assert checked.exit_code == 0, checked.output

    (run_1,) = read_report(small_dir)
    assert (
        run_1["run"],
        run_1["commands_issued"],
        run_1["commands_executed"],
        run_1["commands_replayed"],
    ) == (1, commands, commands - done, done)
    # A load that needed a rerun after commands had run is not a clean first
    # load, and the timed check says so.
    timed = verify(small_dir, "--max-seconds", "300")
    assert timed.exit_code == (1 if done else 0), timed.output


# C3-8


@pytest.mark.django_db
def test_loader_refuses_foreign_staff(small_dir: Path, staff_password: str) -> None:
    """protects=the loader will not write into a database that already uses
    its staff emails;
    fails_when=it exits with anything but 2, or a row changes;
    no_claim=one colliding email.
    """
    # Another company's user already signs in as admin@example.com.
    foreign_id, _ = create_company(
        "Foreign Management", "owner@foreign.example.com", PASSWORD
    )
    create_staff(foreign_id, "admin@example.com", "manager", PASSWORD)
    emails = [staff["email"] for staff in read_world(small_dir)["staff"]]
    assert "admin@example.com" in emails
    assert staff_emails_taken(emails) == 1
    rows_before = table_rows()
    files_before = _files(small_dir)

    with CaptureQueriesContext(connection) as captured:
        ran = load(small_dir, "--batch-size", "50")

    assert ran.exit_code == 2, ran.output
    assert "already in use" in ran.output
    # No row changed: the loader asked its question and wrote nothing, here
    # or in any company this test cannot see.
    assert len(captured) > 0
    assert _writes(captured) == []
    set_company(foreign_id)
    assert table_rows() == rows_before
    assert staff_emails_taken(emails) == 1
    # No company id was minted, so there is nothing to continue from.
    assert _files(small_dir) == files_before
    assert not (small_dir / ID_MAP_FILE).exists()


@pytest.mark.django_db
def test_loader_refuses_when_any_staff_email_is_taken(
    tmp_path: Path, staff_password: str
) -> None:
    """Every staff email of the world is checked, not only the admin's."""
    folder = tiny_dir(tmp_path)
    foreign_id, _ = create_company(
        "Foreign Management", "owner@foreign.example.com", PASSWORD
    )
    create_staff(foreign_id, "manager1@example.com", "accountant", PASSWORD)

    ran = load(folder)
    assert ran.exit_code == 2, ran.output
    assert not (folder / ID_MAP_FILE).exists()


@pytest.mark.django_db
def test_staff_emails_taken_counts_across_companies(
    two_companies: TwoCompanies,
) -> None:
    """The function counts the listed emails held in any company, whatever
    company is set, and returns a number and no row."""
    a, b = two_companies.a, two_companies.b
    listed = [a.admin_email, b.admin_email, "nobody@example.com"]
    assert staff_emails_taken(listed) == 2
    assert staff_emails_taken([a.admin_email]) == 1
    assert staff_emails_taken(["nobody@example.com"]) == 0
    assert staff_emails_taken([]) == 0
    # Emails are stored lowercase and compared as they are.
    assert staff_emails_taken([a.admin_email.upper()]) == 0
    set_company(a.id)
    assert staff_emails_taken(listed) == 2


@pytest.mark.django_db
def test_staff_emails_taken_is_guarded_like_staff_lookup() -> None:
    """Owner-owned, SECURITY DEFINER, a pinned search_path, and executable by
    the app role and the owner only: the same as staff_lookup."""
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT p.proname, r.rolname, p.prosecdef, p.proconfig, "
            "has_function_privilege('homeagent_app', p.oid, 'EXECUTE'), "
            "has_function_privilege('public', p.oid, 'EXECUTE') "
            "FROM pg_proc p JOIN pg_roles r ON r.oid = p.proowner "
            "WHERE p.proname IN ('staff_lookup', 'staff_emails_taken') "
            "ORDER BY p.proname"
        )
        taken, lookup = cursor.fetchall()
    assert taken[0] == "staff_emails_taken"
    assert taken[1:] == lookup[1:]
    assert taken[1:] == (
        "homeagent_owner",
        True,
        ["search_path=public, pg_temp"],
        True,
        False,
    )


# C3-9


@pytest.mark.django_db
def test_loader_stops_on_a_refused_command(
    small_dir: Path, staff_password: str
) -> None:
    """A command that ends `rejected_invalid` stops the load with exit 1 and
    the entity key, the command and the outcome; its batch is rolled back,
    the batches before it stay, and a rerun of the corrected world finishes."""
    world = read_world(small_dir)
    units = world["units"]
    # The 50th unit takes the 49th's label. Both are in the first
    # association, and the 50th is the 53rd command: in the second batch.
    assert units[48]["association"] == units[49]["association"]
    label = units[49]["label"]
    units[49]["label"] = units[48]["label"]
    write_world_file(small_dir, world)

    ran = load(small_dir, "--batch-size", "50")
    assert ran.exit_code == 1, ran.output
    assert units[49]["key"] in ran.output
    assert "create_unit" in ran.output
    assert "rejected_invalid" in ran.output

    stopped = read_id_map(small_dir)
    assert set(stopped) == {"company"}
    assert not (small_dir / LOAD_REPORT_FILE).exists()
    counts = _counts(stopped["company"])
    # The first batch is whole: 3 associations and 47 units.
    assert (counts["command_result"], counts["unit"]) == (50, 47)
    # The refused command's own audit entry went with its batch.
    assert counts["audit_entry"] == 52
    assert not AuditEntry.objects.exclude(outcome="executed").exists()

    units[49]["label"] = label
    write_world_file(small_dir, world)
    rerun = load(small_dir, "--batch-size", "50")
    assert rerun.exit_code == 0, rerun.output
    assert verify(small_dir).exit_code == 0
    (run_1,) = read_report(small_dir)
    assert run_1["commands_replayed"] == 50


# What stops a load before it starts


@pytest.mark.django_db
def test_load_world_needs_the_staff_password(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With HA_STAFF_PASSWORD unset or empty, load_world exits 1 naming it,
    before it reads the database or writes a file."""
    folder = tiny_dir(tmp_path)
    before = _files(folder)
    for value in (None, ""):
        if value is None:
            monkeypatch.delenv("HA_STAFF_PASSWORD", raising=False)
        else:
            monkeypatch.setenv("HA_STAFF_PASSWORD", value)
        with CaptureQueriesContext(connection) as captured:
            ran = load(folder)
        assert ran.exit_code == 1
        assert "HA_STAFF_PASSWORD" in ran.output
        assert len(captured) == 0
        assert _files(folder) == before


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("name", "content"),
    [
        (ID_MAP_FILE, b'{"company": "0196'),
        (ID_MAP_FILE, b""),
        (ID_MAP_FILE, b"[]"),
        (ID_MAP_FILE, b'{"staff": {}}'),
        (ID_MAP_FILE, b'{"company": "not-a-uuid"}'),
        (LOAD_REPORT_FILE, b'[{"run": 1'),
        (LOAD_REPORT_FILE, b'{"run": 1}'),
        (LOAD_REPORT_FILE, b"[1]"),
    ],
)
def test_loader_stops_on_a_file_that_does_not_parse(
    name: str, content: bytes, tmp_path: Path, staff_password: str
) -> None:
    """If id-map.json or load-report.json exists but does not parse, or does
    not hold what the loader wrote, load_world prints its path and exits 1
    without changing a file or a row."""
    folder = tiny_dir(tmp_path)
    (folder / name).write_bytes(content)
    before = _files(folder)

    with CaptureQueriesContext(connection) as captured:
        ran = load(folder)

    assert ran.exit_code == 1, ran.output
    assert str(folder / name) in ran.output
    assert _writes(captured) == []
    assert _files(folder) == before


@pytest.mark.django_db
def test_loader_needs_world_json(tmp_path: Path, staff_password: str) -> None:
    """A folder with no world.json, or one that is not JSON, exits 1 naming
    the file and writes nothing."""
    ran = load(tmp_path)
    assert ran.exit_code == 1
    assert str(tmp_path / generator.WORLD_FILE) in ran.output
    assert _files(tmp_path) == {}

    (tmp_path / generator.WORLD_FILE).write_bytes(b"{")
    ran = load(tmp_path)
    assert ran.exit_code == 1
    assert str(tmp_path / generator.WORLD_FILE) in ran.output
    assert set(_files(tmp_path)) == {generator.WORLD_FILE}


@pytest.mark.django_db
@pytest.mark.parametrize("batch_size", ["0", "-5"])
def test_batch_size_must_be_positive(
    batch_size: str, tmp_path: Path, staff_password: str
) -> None:
    """A batch size below 1 exits 1 before anything is written."""
    folder = tiny_dir(tmp_path)
    before = _files(folder)
    with CaptureQueriesContext(connection) as captured:
        ran = load(folder, "--batch-size", batch_size)
    assert ran.exit_code == 1
    assert "batch size" in ran.output
    assert len(captured) == 0
    assert _files(folder) == before


@pytest.mark.django_db
def test_loader_reports_a_bootstrap_error(tmp_path: Path, staff_password: str) -> None:
    """A staff email that turns out to be taken once a run is under way is a
    BootstrapError: exit 1 with its reason, and the company and admin made
    in the same transaction are rolled back with it."""
    folder = tiny_dir(tmp_path)
    foreign_id, _ = create_company(
        "Foreign Management", "owner@foreign.example.com", PASSWORD
    )
    create_staff(foreign_id, "manager1@example.com", "manager", PASSWORD)
    # An earlier run got as far as writing the company id, so the email
    # check is not made again.
    company_id = str(uuid4())
    write_json(folder / ID_MAP_FILE, {"company": company_id})
    before = _files(folder)

    ran = load(folder)
    assert ran.exit_code == 1, ran.output
    assert "email already in use" in ran.output
    assert _files(folder) == before
    assert _counts(company_id) == dict.fromkeys(expected_counts(tiny_world()), 0)


# Files


def test_json_files_are_written_whole(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A file is written to a `.tmp` sibling and moved into place: when the
    move never happens, the old file is still whole."""
    path = tmp_path / ID_MAP_FILE
    write_json(path, {"company": "old", "b": [1, 2]})
    assert path.read_bytes() == b'{"b":[1,2],"company":"old"}\n'
    assert _files(tmp_path).keys() == {ID_MAP_FILE}

    moves: list[tuple[Path, Path]] = []

    def interrupted(source: Path, target: Path) -> None:
        moves.append((source, target))
        raise Crash

    monkeypatch.setattr(os, "replace", interrupted)
    with pytest.raises(Crash):
        write_json(path, {"company": "new"})
    assert moves == [(tmp_path / f"{ID_MAP_FILE}.tmp", path)]
    assert path.read_bytes() == b'{"b":[1,2],"company":"old"}\n'
    assert (tmp_path / f"{ID_MAP_FILE}.tmp").read_bytes() == b'{"company":"new"}\n'


def test_loader_files_are_the_ones_the_generator_deletes() -> None:
    """generate_world deletes exactly the two files the loader writes, so a
    new world never keeps an old world's ids."""
    assert (ID_MAP_FILE, LOAD_REPORT_FILE) == ("id-map.json", "load-report.json")
    assert generator.LOADER_FILES == (ID_MAP_FILE, LOAD_REPORT_FILE)
    assert DEFAULT_BATCH_SIZE == 500


# The plan: which commands, under which keys, with which payloads


def test_entity_steps_follow_the_spec_order_and_keys() -> None:
    """Commands are issued in the spec's order, each under the entity key of
    the spec's table, and the idempotency key is
    `world:<seed>:<scale>:<command>:<entity key>`."""
    world = tiny_world()
    steps = entity_steps(world)
    assert [(step.command, step.entity_key) for step in steps] == [
        ("create_association", "assoc-001"),
        ("create_unit", "unit-001-0001"),
        ("create_unit", "unit-001-0002"),
        ("create_person", "person-000001"),
        ("create_person", "person-000002"),
        ("create_person", "person-000003"),
        ("set_ownership", "own:unit-001-0001"),
        ("set_ownership", "own:unit-001-0002"),
        ("set_residency", "res:unit-001-0001"),
        ("set_residency", "res:unit-001-0002"),
        ("set_board_seat", "seat:assoc-001:person-000001"),
        ("create_vendor", "vendor-001"),
        ("assign_staff", "assign:assoc-001:staff-manager-1"),
    ]
    assert len(steps) == command_count(world)
    keys = [idempotency_key(world, step) for step in steps]
    assert keys[0] == "world:7:small:create_association:assoc-001"
    assert keys[6] == "world:7:small:set_ownership:own:unit-001-0001"
    assert keys[10] == "world:7:small:set_board_seat:seat:assoc-001:person-000001"
    assert keys[12] == "world:7:small:assign_staff:assign:assoc-001:staff-manager-1"
    assert len(set(keys)) == len(keys)
    # Seed and scale are part of the key: another world shares none.
    other = {**world, "seed": 8}
    assert idempotency_key(other, steps[0]) != keys[0]
    other = {**world, "scale": "full"}
    assert idempotency_key(other, steps[0]) != keys[0]


def test_payloads_carry_ids_and_only_declared_fields() -> None:
    """Each payload is the entity with its keys replaced by ids, holding
    only the fields the command declares; a missing email or phone is null."""
    world = tiny_world()
    ids: Json = {
        "staff": {"staff-admin": "id-admin", "staff-manager-1": "id-manager"},
        "associations": {"assoc-001": "id-assoc"},
        "units": {"unit-001-0001": "id-unit-1", "unit-001-0002": "id-unit-2"},
        "persons": {
            "person-000001": "id-p1",
            "person-000002": "id-p2",
            "person-000003": "id-p3",
        },
    }
    associations = {entry["key"]: entry for entry in world["associations"]}
    payloads = {
        step.entity_key: payload_for(step, ids, associations)
        for step in entity_steps(world)
    }
    assert payloads == {
        "assoc-001": {
            "name": "Tiny Townhomes",
            "kind": "townhome",
            "state": "TX",
            "fiscal_year_start_month": 1,
        },
        "unit-001-0001": {
            "association_id": "id-assoc",
            "label": "0001",
            "street": "1 Tiny Way",
            "city": "Port Tiny",
            "postal_code": "75001",
        },
        "unit-001-0002": {
            "association_id": "id-assoc",
            "label": "0002",
            "street": "2 Tiny Way",
            "city": "Port Tiny",
            "postal_code": "75001",
        },
        "person-000001": {
            "full_name": "Tiny Person One",
            "email": "person-000001@example.com",
            "phone": None,
        },
        "person-000002": {
            "full_name": "Tiny Person Two",
            "email": "person-000002@example.com",
            "phone": "555-0102",
        },
        "person-000003": {
            "full_name": "Tiny Person Three",
            "email": "person-000003@example.com",
            "phone": "555-0103",
        },
        "own:unit-001-0001": {
            "unit_id": "id-unit-1",
            "person_ids": ["id-p1", "id-p2"],
            "start_date": "2025-01-01",
        },
        "own:unit-001-0002": {
            "unit_id": "id-unit-2",
            "person_ids": ["id-p1"],
            "start_date": "2025-01-01",
        },
        "res:unit-001-0001": {
            "unit_id": "id-unit-1",
            "person_ids": ["id-p1", "id-p2"],
            "start_date": "2025-01-01",
        },
        "res:unit-001-0002": {
            "unit_id": "id-unit-2",
            "person_ids": ["id-p3"],
            "start_date": "2025-01-01",
        },
        "seat:assoc-001:person-000001": {
            "association_id": "id-assoc",
            "person_id": "id-p1",
            "title": "president",
            "start_date": "2025-01-01",
        },
        "vendor-001": {
            "name": "Tiny Plumbing",
            "trade": "plumbing",
            "email": None,
            "phone": "555-0111",
        },
        "assign:assoc-001:staff-manager-1": {
            "association_id": "id-assoc",
            "staff_user_id": "id-manager",
            "assigned": True,
        },
    }
    # An empty string is a missing value too: the commands refuse "".
    blank = {**world["persons"][1], "email": "", "phone": ""}
    payload = payload_for(Step("create_person", blank["key"], blank), ids, {})
    assert (payload["email"], payload["phone"]) == (None, None)
    with pytest.raises(ValueError, match="update_vendor"):
        payload_for(Step("update_vendor", "vendor-001", {}), ids, {})


# The run as a whole, on the tiny world


@pytest.mark.django_db
def test_tiny_world_loads_with_missing_values(
    tmp_path: Path, staff_password: str
) -> None:
    """The 13-command world loads, a person without a phone and a vendor
    without an email included, and is what world.json describes."""
    folder = tiny_dir(tmp_path)
    world = tiny_world()
    ran = load(folder)
    assert ran.exit_code == 0, ran.output
    assert "run 1 issued 13 commands, executed 13, replayed 0" in ran.output
    ids = read_id_map(folder)
    assert _counts(ids["company"]) == expected_counts(world)
    assert_loaded(world, ids)
    # Ids are the commands' own: lowercase UUID strings, none repeated.
    flat = [ids["company"], *ids["staff"].values(), *ids["associations"].values()]
    flat += [*ids["units"].values(), *ids["persons"].values()]
    flat += [row for rows in ids["ownerships"].values() for row in rows]
    flat += [row for rows in ids["residencies"].values() for row in rows]
    flat += [*ids["board_seats"].values(), *ids["vendors"].values()]
    assert all(value == str(UUID(value)) for value in flat)
    assert len(set(flat)) == len(flat) == 1 + 2 + 1 + 2 + 3 + 3 + 3 + 1 + 1
    # Each stored result is under the key the spec gives it.
    stored = sorted(CommandResult.objects.values_list("idempotency_key", flat=True))
    assert stored == sorted(
        idempotency_key(world, step) for step in entity_steps(world)
    )


@pytest.mark.django_db
def test_each_batch_sets_the_company_first(
    tmp_path: Path, staff_password: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Step 3 and every batch of step 4 begin by fencing the transaction to
    the world's company, and a batch holds at most --batch-size commands."""
    folder = tiny_dir(tmp_path)
    calls: list[str] = []

    def fence(company_id: UUID) -> None:
        calls.append(f"set_company {company_id}")
        set_company(company_id)

    def issue(*args: Any, **kwargs: Any) -> Any:
        calls.append("execute")
        return execute(*args, **kwargs)

    monkeypatch.setattr(loader, "set_company", fence)
    monkeypatch.setattr(loader, "execute", issue)
    ran = load(folder, "--batch-size", "5")
    assert ran.exit_code == 0, ran.output

    fenced = f"set_company {read_id_map(folder)['company']}"
    assert calls == [
        fenced,
        *[fenced, *["execute"] * 5],
        *[fenced, *["execute"] * 5],
        *[fenced, *["execute"] * 3],
    ]


@pytest.mark.django_db
def test_files_are_written_in_step_order(
    tmp_path: Path, staff_password: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The company id is written before the first insert; the full id map is
    written after the last command and before the report, so a report never
    exists beside a partial map."""
    folder = tiny_dir(tmp_path)
    written: list[tuple[str, list[str], int]] = []

    def record(path: Path, value: Any) -> None:
        keys = []
        if isinstance(value, dict):
            keys = sorted(value)
            # Look at the company being written, whatever is set by now.
            set_company(value["company"])
        written.append((path.name, keys, AuditEntry.objects.count()))
        write_json(path, value)

    monkeypatch.setattr(loader, "write_json", record)
    ran = load(folder)
    assert ran.exit_code == 0, ran.output
    ids = read_id_map(folder)
    assert written == [
        # The company has no row yet, not even its bootstrap audit entry.
        (ID_MAP_FILE, ["company"], 0),
        # 13 commands and 2 staff users have been audited.
        (ID_MAP_FILE, sorted(ids), 15),
        (LOAD_REPORT_FILE, [], 15),
    ]


@pytest.mark.django_db
def test_elapsed_seconds_is_the_wall_time_of_the_entity_commands(
    tmp_path: Path, staff_password: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """elapsed_seconds runs from the first entity command to the last: the
    clock is read after the staff exist and again before the files are
    written."""
    folder = tiny_dir(tmp_path)
    seen: list[tuple[int, int, bool]] = []
    readings = iter([1000.0, 1007.25])

    def clock() -> float:
        # Look at the company being loaded, whatever is set by now.
        set_company(read_id_map(folder)["company"])
        staff = StaffUser.objects.count()
        results = CommandResult.objects.count()
        seen.append((staff, results, (folder / LOAD_REPORT_FILE).exists()))
        return next(readings)

    monkeypatch.setattr(loader, "monotonic", clock)
    ran = load(folder)
    assert ran.exit_code == 0, ran.output
    (run_1,) = read_report(folder)
    assert run_1["elapsed_seconds"] == 7.25
    # First read: both staff exist and no command has run. Second: all 13
    # have, and the report is not written yet.
    assert seen == [(2, 0, False), (2, 13, False)]


@pytest.mark.django_db
def test_load_raises_what_it_cannot_handle(tmp_path: Path, staff_password: str) -> None:
    """`load()` reports a refusal as LoadError with the exit code; called
    with a batch size below 1 it refuses before touching anything."""
    folder = tiny_dir(tmp_path)
    with pytest.raises(LoadError) as refused:
        loader.load(folder, staff_password, batch_size=0)
    assert refused.value.exit_code == 1
    assert _files(folder).keys() == {generator.WORLD_FILE}

    entry = loader.load(folder, staff_password)
    assert set(entry) == REPORT_KEYS
    assert read_report(folder) == [entry]
