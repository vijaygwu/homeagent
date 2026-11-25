"""verify_world: each count it compares, the audit count, and the two checks
of load-report.json that the full-scale script asks for."""

import copy
from collections.abc import Callable
from pathlib import Path
from uuid import UUID

import pytest

from actions.actor import Actor
from actions.execute import execute
from conftest import TwoCompanies
from tenancy.context import set_company
from world.loader import ID_MAP_FILE, LOAD_REPORT_FILE, write_json
from world.tests.loading import (
    Json,
    Ran,
    load,
    read_id_map,
    read_world,
    tiny_dir,
    verify,
    write_world_file,
)

ROW_CHECKS = [
    "association rows",
    "unit rows",
    "person rows",
    "vendor rows",
    "board_seat rows",
    "staff_assignment rows",
    "staff_user rows",
    "ownership rows",
    "residency rows",
    "executed audit entries",
]


@pytest.fixture
def loaded(tmp_path: Path, staff_password: str, two_companies: TwoCompanies) -> Path:
    """The tiny world, loaded, in a database where two other companies hold
    rows in every table."""
    folder = tiny_dir(tmp_path)
    ran = load(folder)
    assert ran.exit_code == 0, ran.output
    return folder


def _failed(ran: Ran) -> list[str]:
    """The names of the checks a verify_world run printed as failed."""
    return [
        line.removeprefix("FAILED").strip().split(":")[0]
        for line in ran.output.splitlines()
        if line.startswith("FAILED")
    ]


def _passed(ran: Ran) -> list[str]:
    return [
        line.removeprefix("ok").strip().split(":")[0]
        for line in ran.output.splitlines()
        if line.startswith("ok ")
    ]


def _run(
    number: int, issued: int, executed: int, replayed: int, seconds: object
) -> Json:
    return {
        "run": number,
        "commands_issued": issued,
        "commands_executed": executed,
        "commands_replayed": replayed,
        "elapsed_seconds": seconds,
    }


@pytest.mark.django_db
def test_verify_world_passes_on_a_loaded_world(loaded: Path) -> None:
    """After a load every row check holds, each is printed, and the report
    is not looked at unless a flag asks."""
    ran = verify(loaded)
    assert ran.exit_code == 0, ran.output
    assert _passed(ran) == ROW_CHECKS
    assert _failed(ran) == []
    assert "all 10 checks hold" in ran.output
    # The counts printed are the tiny world's.
    assert "ok      unit rows: 2" in ran.output
    assert "ok      ownership rows: 3" in ran.output
    assert "ok      executed audit entries: 15" in ran.output

    (loaded / LOAD_REPORT_FILE).unlink()
    assert verify(loaded).exit_code == 0


def _one_more(array: str) -> Callable[[Json], None]:
    """world.json claims one more entry in `array` than was loaded."""

    def change(world: Json) -> None:
        world[array].append(copy.deepcopy(world[array][-1]))

    return change


def _one_more_person(array: str) -> Callable[[Json], None]:
    """world.json claims one more person on the first entry of `array`."""

    def change(world: Json) -> None:
        world[array][0]["persons"].append("person-000003")

    return change


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("change", "failing"),
    [
        (_one_more("associations"), ["association rows", "executed audit entries"]),
        (_one_more("units"), ["unit rows", "executed audit entries"]),
        (_one_more("persons"), ["person rows", "executed audit entries"]),
        (_one_more("vendors"), ["vendor rows", "executed audit entries"]),
        (_one_more("board_seats"), ["board_seat rows", "executed audit entries"]),
        (
            _one_more("staff_assignments"),
            ["staff_assignment rows", "executed audit entries"],
        ),
        (_one_more("staff"), ["staff_user rows", "executed audit entries"]),
        (_one_more_person("ownerships"), ["ownership rows"]),
        (_one_more_person("residencies"), ["residency rows"]),
    ],
    ids=[
        "association",
        "unit",
        "person",
        "vendor",
        "board_seat",
        "staff_assignment",
        "staff_user",
        "ownership",
        "residency",
    ],
)
def test_verify_world_fails_on_each_wrong_count(
    change: Callable[[Json], None], failing: list[str], loaded: Path
) -> None:
    """A table whose row count differs from what world.json implies fails
    its own check, by name, and no other table's."""
    world = read_world(loaded)
    change(world)
    write_world_file(loaded, world)

    ran = verify(loaded)
    assert ran.exit_code == 1, ran.output
    assert _failed(ran) == failing
    assert f"{len(failing)} of 10 checks failed" in ran.output
    assert sorted(_passed(ran) + failing) == sorted(ROW_CHECKS)


@pytest.mark.django_db
def test_verify_world_reports_expected_and_found(loaded: Path) -> None:
    """A failed check prints the count world.json implies and the count in
    the database."""
    world = read_world(loaded)
    del world["units"][-1]
    del world["ownerships"][0]["persons"][-1]
    write_world_file(loaded, world)
    ran = verify(loaded)
    assert ran.exit_code == 1
    assert "FAILED  unit rows: expected 1, found 2" in ran.output
    assert "FAILED  ownership rows: expected 2, found 3" in ran.output
    assert "FAILED  executed audit entries: expected 14, found 15" in ran.output


@pytest.mark.django_db
def test_verify_world_counts_executed_audit_entries(loaded: Path) -> None:
    """One more executed command than the world accounts for fails the audit
    check alone, and a refused command is not counted."""
    ids = read_id_map(loaded)
    system = Actor.system(UUID(ids["company"]))
    assignment = {
        "association_id": ids["associations"]["assoc-001"],
        "staff_user_id": ids["staff"]["staff-manager-1"],
        "assigned": True,
    }

    # Refused: the label is taken. It leaves an audit entry that is not
    # `executed`.
    refused = execute(
        "create_unit",
        {
            "association_id": ids["associations"]["assoc-001"],
            "label": "0001",
            "street": "3 Tiny Way",
            "city": "Port Tiny",
            "postal_code": "75001",
        },
        "extra-refused",
        system,
    )
    assert refused.outcome == "rejected_invalid"
    assert verify(loaded).exit_code == 0

    # Executed, and changes no row: the manager is assigned already.
    again = execute("assign_staff", assignment, "extra-executed", system)
    assert (again.outcome, again.replayed) == ("executed", False)
    ran = verify(loaded)
    assert ran.exit_code == 1
    assert _failed(ran) == ["executed audit entries"]
    assert "expected 15, found 16" in ran.output


@pytest.mark.django_db
def test_verify_world_looks_only_at_the_id_maps_company(
    loaded: Path, two_companies: TwoCompanies
) -> None:
    """The company is set from id-map.json: pointed at another company, every
    count is that company's and the checks fail."""
    ids = read_id_map(loaded)
    write_json(loaded / ID_MAP_FILE, {**ids, "company": str(two_companies.a.id)})
    ran = verify(loaded)
    assert ran.exit_code == 1
    # Company A has 2 associations, 2 units and 1 staff user of its own.
    assert "FAILED  association rows: expected 1, found 2" in ran.output
    assert "FAILED  staff_user rows: expected 2, found 1" in ran.output
    assert "unit rows" in _passed(ran)

    write_json(loaded / ID_MAP_FILE, ids)
    assert verify(loaded).exit_code == 0


@pytest.mark.django_db
def test_verify_world_needs_the_id_map(loaded: Path) -> None:
    """With no id-map.json, or one that does not parse, verify_world exits 1
    naming the file and checks nothing."""
    path = loaded / ID_MAP_FILE
    whole = path.read_bytes()

    path.write_bytes(whole[:-10])
    ran = verify(loaded)
    assert ran.exit_code == 1
    assert str(path) in ran.output
    assert _passed(ran) == []

    path.unlink()
    ran = verify(loaded)
    assert ran.exit_code == 1
    assert str(path) in ran.output
    assert "missing" in ran.output
    assert _passed(ran) == []

    path.write_bytes(whole)
    assert verify(loaded).exit_code == 0


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("report", "failing"),
    [
        # Under the limit with nothing replayed.
        ([_run(1, 13, 13, 0, 299.999)], []),
        ([_run(1, 13, 13, 0, 12)], []),
        # 300 seconds is not under 300.
        ([_run(1, 13, 13, 0, 300.0)], ["run 1 elapsed_seconds"]),
        ([_run(1, 13, 13, 0, 300)], ["run 1 elapsed_seconds"]),
        ([_run(1, 13, 13, 0, 412.5)], ["run 1 elapsed_seconds"]),
        # A first run that replayed anything was not the first attempt.
        ([_run(1, 13, 12, 1, 5.0)], ["run 1 commands_replayed"]),
        (
            [_run(1, 13, 0, 13, 300.5)],
            ["run 1 commands_replayed", "run 1 elapsed_seconds"],
        ),
        # Only run 1 counts, however later runs went.
        (
            [_run(1, 13, 13, 0, 301.0), _run(2, 13, 0, 13, 0.5)],
            ["run 1 elapsed_seconds"],
        ),
        ([_run(1, 13, 13, 0, 9.0), _run(2, 13, 0, 13, 900.0)], []),
        # No run 1, or one without usable numbers.
        ([], ["run 1 in load-report.json"]),
        (None, ["run 1 in load-report.json"]),
        ([_run(2, 13, 13, 0, 5.0)], ["run 1 in load-report.json"]),
        ([_run(1, 13, 13, 0, None)], ["run 1 elapsed_seconds"]),
        ([_run(1, 13, 13, 0, "5.0")], ["run 1 elapsed_seconds"]),
        ([_run(1, 13, 13, 0, True)], ["run 1 elapsed_seconds"]),
        ([{"run": 1}], ["run 1 commands_replayed", "run 1 elapsed_seconds"]),
    ],
)
def test_verify_max_seconds(
    report: list[Json] | None, failing: list[str], loaded: Path
) -> None:
    """--max-seconds N: run 1 replayed nothing and took less than N seconds."""
    if report is None:
        (loaded / LOAD_REPORT_FILE).unlink()
    else:
        write_json(loaded / LOAD_REPORT_FILE, report)

    ran = verify(loaded, "--max-seconds", "300")
    assert _failed(ran) == failing
    assert ran.exit_code == (1 if failing else 0)
    # Without the flag the report is not checked.
    assert verify(loaded).exit_code == 0


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("report", "failing"),
    [
        ([_run(1, 13, 13, 0, 5.0), _run(2, 13, 0, 13, 0.5)], []),
        ([_run(1, 13, 0, 13, 0.5)], []),
        # The latest run executed something.
        (
            [_run(1, 13, 13, 0, 5.0)],
            ["latest run commands_executed", "latest run commands_replayed"],
        ),
        (
            [_run(1, 13, 0, 13, 0.5), _run(2, 13, 1, 12, 0.5)],
            ["latest run commands_executed", "latest run commands_replayed"],
        ),
        # Executed nothing, yet did not replay everything it issued.
        ([_run(1, 13, 0, 12, 0.5)], ["latest run commands_replayed"]),
        ([_run(1, 13, 1, 13, 0.5)], ["latest run commands_executed"]),
        # No run, or one without the numbers.
        ([], ["a run in load-report.json"]),
        (None, ["a run in load-report.json"]),
        (
            [{"run": 1}],
            ["latest run commands_executed", "latest run commands_replayed"],
        ),
    ],
)
def test_verify_expect_replay(
    report: list[Json] | None, failing: list[str], loaded: Path
) -> None:
    """--expect-replay: the latest run executed nothing and replayed every
    command it issued."""
    if report is None:
        (loaded / LOAD_REPORT_FILE).unlink()
    else:
        write_json(loaded / LOAD_REPORT_FILE, report)

    ran = verify(loaded, "--expect-replay")
    assert _failed(ran) == failing
    assert ran.exit_code == (1 if failing else 0)
    assert verify(loaded).exit_code == 0


@pytest.mark.django_db
def test_verify_world_takes_both_flags(loaded: Path) -> None:
    """With both flags the row checks, the first-run checks and the replay
    checks are all made."""
    write_json(
        loaded / LOAD_REPORT_FILE,
        [_run(1, 13, 13, 0, 5.0), _run(2, 13, 0, 13, 0.5)],
    )
    ran = verify(loaded, "--max-seconds", "300", "--expect-replay")
    assert ran.exit_code == 0, ran.output
    assert _passed(ran) == [
        *ROW_CHECKS,
        "run 1 commands_replayed",
        "run 1 elapsed_seconds",
        "latest run commands_executed",
        "latest run commands_replayed",
    ]

    set_company(None)
    assert verify(loaded).exit_code == 0
