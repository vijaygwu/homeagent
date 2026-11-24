"""manage.py verify_world: check a loaded world against the world.json it
was loaded from."""

from argparse import ArgumentParser
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError
from django.db import models, transaction

from accounts.models import StaffUser
from audit.models import AuditEntry
from tenancy.context import set_company
from tenancy.models import (
    Association,
    BoardSeat,
    Ownership,
    Person,
    Residency,
    StaffAssignment,
    Unit,
    Vendor,
)
from world.loader import (
    ID_MAP_FILE,
    LOAD_REPORT_FILE,
    Json,
    LoadError,
    read_id_map,
    read_report,
    read_world,
)

# The tables whose row count is the length of a world.json array.
ROW_PER_ENTRY: tuple[tuple[type[models.Model], str], ...] = (
    (Association, "associations"),
    (Unit, "units"),
    (Person, "persons"),
    (Vendor, "vendors"),
    (BoardSeat, "board_seats"),
    (StaffAssignment, "staff_assignments"),
    (StaffUser, "staff"),
)
# The tables that hold one row per person key in an array's entries.
ROW_PER_PERSON: tuple[tuple[type[models.Model], str], ...] = (
    (Ownership, "ownerships"),
    (Residency, "residencies"),
)
# The arrays loaded with one command per entry. Written out here rather than
# taken from the loader, so the loader's list is checked and not trusted.
COMMAND_ARRAYS = (
    "associations",
    "units",
    "persons",
    "ownerships",
    "residencies",
    "board_seats",
    "vendors",
    "staff_assignments",
)


@dataclass(frozen=True)
class Check:
    """One thing that must hold, and whether it does."""

    name: str
    holds: bool
    expected: str
    found: str

    def line(self) -> str:
        if self.holds:
            return f"ok      {self.name}: {self.found}"
        return f"FAILED  {self.name}: expected {self.expected}, found {self.found}"


def _equal(name: str, expected: int, found: object) -> Check:
    """`found` is the integer `expected`. A missing or non-integer value in a
    report fails; True is not 1."""
    holds = type(found) is int and found == expected
    return Check(name, holds, str(expected), str(found))


def row_checks(world: Json) -> list[Check]:
    """Row counts and the audit count for the company that is set."""
    checks = []
    for model, array in ROW_PER_ENTRY:
        checks.append(_count_check(model, len(world[array])))
    for model, array in ROW_PER_PERSON:
        persons = sum(len(entry["persons"]) for entry in world[array])
        checks.append(_count_check(model, persons))
    # One executed entry per entity command, and one per staff user: the
    # admin's is bootstrap_company, the others' create_staff.
    commands = sum(len(world[array]) for array in COMMAND_ARRAYS)
    executed = AuditEntry.objects.filter(outcome="executed").count()
    checks.append(
        _equal("executed audit entries", commands + len(world["staff"]), executed)
    )
    return checks


def _count_check(model: type[models.Model], expected: int) -> Check:
    found = model._default_manager.count()
    return _equal(f"{model._meta.db_table} rows", expected, found)


def first_run_checks(report: list[Json], max_seconds: float) -> list[Check]:
    """Run 1 executed every command, and in under `max_seconds`.

    A crashed attempt writes no report, so a load that needed a rerun has
    replays in its run 1 and fails here by design.
    """
    first = next((entry for entry in report if entry.get("run") == 1), None)
    if first is None:
        return [Check(f"run 1 in {LOAD_REPORT_FILE}", False, "present", "missing")]
    elapsed = first.get("elapsed_seconds")
    in_time = (
        isinstance(elapsed, int | float)
        and not isinstance(elapsed, bool)
        and elapsed < max_seconds
    )
    return [
        _equal("run 1 commands_replayed", 0, first.get("commands_replayed")),
        Check("run 1 elapsed_seconds", in_time, f"below {max_seconds:g}", str(elapsed)),
    ]


def replay_checks(report: list[Json]) -> list[Check]:
    """The latest run executed nothing and replayed every command it issued."""
    if not report:
        return [Check(f"a run in {LOAD_REPORT_FILE}", False, "present", "missing")]
    latest = report[-1]
    issued = latest.get("commands_issued")
    replayed = latest.get("commands_replayed")
    return [
        _equal("latest run commands_executed", 0, latest.get("commands_executed")),
        Check(
            "latest run commands_replayed",
            type(issued) is int and type(replayed) is int and replayed == issued,
            f"commands_issued, {issued}",
            str(replayed),
        ),
    ]


class Command(BaseCommand):
    help = (
        "Check the company in the database against world.json in a folder: "
        "row counts and the number of executed audit entries. "
        "--max-seconds also checks that the first load ran in time with no "
        "replay; --expect-replay that the latest load only replayed. Prints "
        "every check and exits 1 if one fails."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)
        parser.add_argument("--max-seconds", type=float, default=None)
        parser.add_argument("--expect-replay", action="store_true")

    def handle(self, *args: Any, **options: Any) -> None:
        folder: Path = options["dir"]
        try:
            world = read_world(folder)
            id_map = read_id_map(folder)
            report = read_report(folder)
        except LoadError as exc:
            raise CommandError(exc.reason) from exc
        if id_map is None:
            raise CommandError(f"{folder / ID_MAP_FILE} is missing; run load_world")

        with transaction.atomic():
            set_company(id_map["company"])
            checks = row_checks(world)
        if options["max_seconds"] is not None:
            checks += first_run_checks(report, options["max_seconds"])
        if options["expect_replay"]:
            checks += replay_checks(report)

        for check in checks:
            self.stdout.write(check.line())
        failed = sum(1 for check in checks if not check.holds)
        if failed:
            raise CommandError(f"{folder}: {failed} of {len(checks)} checks failed")
        self.stdout.write(f"{folder}: all {len(checks)} checks hold")
