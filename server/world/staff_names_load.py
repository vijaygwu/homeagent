"""Sets the names of the world's staff in the database, through the action
layer, and checks what the database then holds against the file they came
from.

It is a step of its own after `load_world`, as loading the world's vendor
records is: the loader and its counts do not change, and the staff are
still made with no name. Every line is set with `set_staff_name` as the
system actor, under an idempotency key built as the loader builds its own,
so that a second run sets nothing, whatever a person has called a staff
member since.
"""

import json
from pathlib import Path
from typing import Any
from uuid import UUID

from django.db import transaction

from accounts.models import StaffUser
from actions.actor import Actor
from actions.execute import execute
from tenancy.context import set_company
from world.generator import WORLD_FILE
from world.loader import ID_MAP_FILE, LoadError, read_id_map, write_json
from world.staff_names import (
    REPORT_FILE,
    STAFF_NAMES_FILE,
    StaffNamesError,
    build,
    lines_text,
    read_world_file,
)

Json = dict[str, Any]

# The one command the load issues, once for each line of the file.
COMMAND = "set_staff_name"
# What load_staff_names reads, and what verify_staff_names reads: the
# first of them that is missing is named.
LOAD_FILES = (WORLD_FILE, STAFF_NAMES_FILE, ID_MAP_FILE)
VERIFY_FILES = (*LOAD_FILES, REPORT_FILE)


class StaffNamesLoadError(Exception):
    """The names cannot be loaded or checked, for a reason the caller
    prints."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


# --- Files -------------------------------------------------------------------------


def _require(folder: Path, names: tuple[str, ...]) -> None:
    """Raise, naming the first of `names` that is not in `folder`."""
    for name in names:
        if not (folder / name).exists():
            raise StaffNamesLoadError(f"{folder / name} is missing")


def _read_lines(path: Path) -> list[Json]:
    """The lines of a file of one JSON object a line."""
    lines = []
    for number, line in enumerate(path.read_bytes().splitlines(), start=1):
        try:
            value = json.loads(line)
        except ValueError as exc:
            raise StaffNamesLoadError(
                f"{path} does not parse at line {number}: {exc}"
            ) from exc
        if not isinstance(value, dict):
            raise StaffNamesLoadError(f"{path} does not parse at line {number}")
        lines.append(value)
    return lines


def _read_ids(folder: Path) -> Json:
    """id-map.json, which `load_world` wrote."""
    try:
        id_map = read_id_map(folder)
    except LoadError as exc:
        raise StaffNamesLoadError(exc.reason) from exc
    if id_map is None:
        raise StaffNamesLoadError(f"{folder / ID_MAP_FILE} is missing")
    if not isinstance(id_map.get("staff"), dict):
        raise StaffNamesLoadError(
            f"{folder / ID_MAP_FILE} holds no staff; run load_world again"
        )
    return id_map


def _read_report(folder: Path) -> Json:
    """staff-names-report.json, which the last `load_staff_names` wrote."""
    path = folder / REPORT_FILE
    try:
        report = json.loads(path.read_bytes())
    except ValueError as exc:
        raise StaffNamesLoadError(f"{path} does not parse: {exc}") from exc
    if not isinstance(report, dict) or not isinstance(report.get("staff"), dict):
        raise StaffNamesLoadError(f"{path} does not parse: it names no staff")
    return report


def _staff_id(id_map: Json, folder: Path, staff_key: str) -> str:
    staff_id = id_map["staff"].get(staff_key)
    if not isinstance(staff_id, str):
        raise StaffNamesLoadError(
            f"{folder / ID_MAP_FILE} has no id for {staff_key}; run load_world"
        )
    return staff_id


def _read_world(folder: Path) -> Json:
    try:
        return read_world_file(folder)
    except StaffNamesError as exc:
        raise StaffNamesLoadError(exc.reason) from exc


def idempotency_key(world: Json, staff_key: str) -> str:
    """`world:<seed>:<scale>:set_staff_name:<staff key>`, as the loader
    builds its own. The same world gives the same key on every run, which
    is what makes a second run a replay."""
    return f"world:{world['seed']}:{world['scale']}:{COMMAND}:{staff_key}"


# --- Loading -----------------------------------------------------------------------


def load_staff_names(folder: Path) -> Json:
    """Set every name of staff-names.jsonl in `folder`, in file order, or
    find it set by an earlier run. Returns the report it wrote.

    Raises StaffNamesLoadError, before any command, when a file is missing
    or staff-names.jsonl is not, byte for byte, what world.json gives when
    the names are worked out again: the generator leaves this file in
    place when it writes a new world, so a file of another world, or one a
    hand has changed, could otherwise be loaded and then verified against
    itself. Raises it as well at the first command that ends in anything
    but `executed`. Each command commits on its own, so the names before
    that one stay set, and so does the audit entry of the call that was
    refused; no report is written.
    """
    _require(folder, LOAD_FILES)
    world = _read_world(folder)
    try:
        expected = lines_text(build(world))
    except StaffNamesError as exc:
        raise StaffNamesLoadError(exc.reason) from exc
    path = folder / STAFF_NAMES_FILE
    if path.read_bytes() != expected.encode("ascii"):
        raise StaffNamesLoadError(
            f"{path} is not what {folder / WORLD_FILE} gives; run build_staff_names"
        )
    lines = _read_lines(path)
    id_map = _read_ids(folder)
    company_id = UUID(id_map["company"])
    # Every id is looked up before the first command, so that a world that
    # was not loaded whole stops here.
    staff_ids = {line["key"]: _staff_id(id_map, folder, line["key"]) for line in lines}

    actor = Actor.system(company_id)
    ids: dict[str, str] = {}
    replayed = 0
    for issued, line in enumerate(lines, start=1):
        key: str = line["key"]
        payload = {"staff_user_id": staff_ids[key], "name": line["name"]}
        with transaction.atomic():
            set_company(company_id)
            outcome = execute(COMMAND, payload, idempotency_key(world, key), actor)
        # The command's transaction is committed by now, a refusal's audit
        # entry with it.
        if outcome.outcome != "executed" or outcome.result is None:
            code = f" ({outcome.error_code})" if outcome.error_code else ""
            raise StaffNamesLoadError(
                f"{key}: {COMMAND} ended {outcome.outcome}{code}, as command "
                f"{issued} of {len(lines)}; {issued - 1 - replayed} were "
                f"executed and {replayed} replayed before it"
            )
        if outcome.replayed:
            replayed += 1
        ids[key] = outcome.result["staff_user_id"]

    report = {
        "commands_issued": len(lines),
        "commands_executed": len(lines) - replayed,
        "commands_replayed": replayed,
        "staff": ids,
    }
    write_json(folder / REPORT_FILE, report)
    return report


# --- Checking ----------------------------------------------------------------------


def verify_staff_names(folder: Path, expect_replay: bool = False) -> dict[str, int]:
    """Check that each staff member of the world in `folder` has, in the
    database, exactly the name staff-names.jsonl gives its key, and none
    where the file gives none; and that staff-names-report.json names
    exactly the staff members of the file's lines, by their ids. Returns
    how many staff members were found with their name and how many with
    none.

    Raises StaffNamesLoadError naming the first file that is missing, or
    listing what differs: a name that is not the file's, a name where the
    file gives none, a name that is gone, or an id the report gets wrong.
    With `expect_replay` it also requires that the last `load_staff_names`
    executed no command, as the report says.
    """
    _require(folder, VERIFY_FILES)
    world = _read_world(folder)
    written = _read_lines(folder / STAFF_NAMES_FILE)
    id_map = _read_ids(folder)
    report = _read_report(folder)
    reported: Json = report["staff"]
    try:
        keys = [member["key"] for member in world["staff"]]
    except KeyError as exc:
        raise StaffNamesLoadError(
            f"{folder / WORLD_FILE} lacks {exc.args[0]!r}"
        ) from exc
    staff_ids = {key: _staff_id(id_map, folder, key) for key in keys}
    names: dict[str, Any] = {line["key"]: line["name"] for line in written}

    problems: list[str] = []
    if sorted(reported) != sorted(names):
        problems.append(
            f"{REPORT_FILE} names {len(reported)} staff members and "
            f"{STAFF_NAMES_FILE} holds {len(names)}, or their keys differ"
        )
    for key in names:
        if key not in staff_ids:
            problems.append(f"{key}: no staff member of {WORLD_FILE} has that key")
        elif key in reported and reported[key] != staff_ids[key]:
            problems.append(
                f"{key}: {REPORT_FILE} names another staff member than "
                f"{ID_MAP_FILE} does"
            )

    with transaction.atomic():
        set_company(UUID(id_map["company"]))
        stored = {
            str(staff_id): name
            for staff_id, name in StaffUser.objects.filter(
                pk__in=list(staff_ids.values())
            ).values_list("id", "name")
        }

    counts = {"named": 0, "unnamed": 0}
    for key in keys:
        staff_id = staff_ids[key]
        expected = names.get(key)
        if staff_id not in stored:
            problems.append(f"{key}: the database holds no staff member with its id")
            continue
        found = stored[staff_id]
        if found != expected:
            problems.append(f"{key}: expected {_said(expected)}, found {_said(found)}")
            continue
        counts["named" if expected is not None else "unnamed"] += 1

    if expect_replay:
        issued = report.get("commands_issued")
        if (
            report.get("commands_executed") != 0
            or report.get("commands_replayed") != issued
            or issued != len(names)
        ):
            problems.append(
                f"the last load_staff_names issued {issued} commands, executed "
                f"{report.get('commands_executed')} and replayed "
                f"{report.get('commands_replayed')}: it was to execute none"
            )

    if problems:
        raise StaffNamesLoadError(
            f"{folder}: {len(problems)} problems: {'; '.join(problems)}"
        )
    return counts


def _said(name: Any) -> str:
    """A name as a line of problems says it: the name, or `no name`."""
    return "no name" if name is None else f"the name {name!r}"
