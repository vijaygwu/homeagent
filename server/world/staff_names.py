"""Writes the names of the synthetic world's staff: a made-up name for each
staff member of world.json, but for the one the table leaves with none.

It is part of the synthetic world's code and keeps its rules: no clock, no
set and no random call. It draws nothing: the staff's keys are fixed by the
scale, so the names are a table by key, and no stream and no offset is
added. It reads world.json and changes nothing but its own one file.

The names are those of "The world's staff get names" in
docs/specs/n1-names-and-records.md. They are made up, written for this
project. Each is written in the form the product stores a name in, in
letters of ASCII and one hyphen, so the file's text is what
`set_staff_name` stores, and no two fold alike. The read-only member is in
the table with no name, on purpose: the demo then shows one person by
their email address. The file holds a line for each staff member the table
gives a name, in the order of world.json, and no email address.
"""

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from world.generator import WORLD_FILE, dump_line

Json = dict[str, Any]

STAFF_NAMES_FILE = "staff-names.jsonl"
# Written by load_staff_names. A new file makes it stale.
REPORT_FILE = "staff-names-report.json"

# The file at full scale, as the builder reported it. The staff's keys are
# the scale's, so the file is the same for every seed.
STAFF_NAMES_SHA256 = "88945b9e74d5b156fbef01398c4accb43398d864e4c1b11b56c9165ecab3405a"
PINNED_SCALE = "full"

# What each staff member of the world is called, by staff key, or None for
# the one who is left with no name. A scale that adds a staff member names
# them here or says that they have none: a key that is not here stops the
# file from being written.
STAFF_NAMES: dict[str, str | None] = {
    "staff-admin": "Morgan Ellery",
    "staff-manager-1": "Dana Whitcombe",
    "staff-manager-2": "Tomas Villaseca",
    "staff-manager-3": "Priya Venkat",
    "staff-manager-4": "Owen Halvorsen",
    "staff-manager-5": "Grace Okonkwo",
    "staff-manager-6": "Tessa Lindgren",
    "staff-accountant-1": "Rafael Ibarrola",
    "staff-accountant-2": "Mei-Ling Zhao",
    "staff-readonly": None,
}


class StaffNamesError(Exception):
    """The names cannot be written, for a reason the caller prints."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def build(world: Json) -> list[Json]:
    """The lines of the file for `world`: the key and the name of each of
    its staff members the table gives a name, in the order of world.json.
    A staff member the table leaves with none has no line. Raises
    StaffNamesError for a staff key the table does not hold."""
    try:
        keys = [member["key"] for member in world["staff"]]
    except KeyError as exc:
        raise StaffNamesError(
            f"world.json lacks {exc.args[0]!r}, which the staff's names are "
            "worked out from"
        ) from exc
    lines: list[Json] = []
    for key in keys:
        if key not in STAFF_NAMES:
            raise StaffNamesError(
                f"the staff member {key!r} of world.json is not in the table of "
                "the staff's names: name them there, or say that they have none"
            )
        name = STAFF_NAMES[key]
        if name is not None:
            lines.append({"key": key, "name": name})
    return lines


def lines_text(lines: list[Json]) -> str:
    """Lines as the file holds them: one canonical line each."""
    return "".join(dump_line(line) for line in lines)


def read_world_file(folder: Path) -> Json:
    """world.json in `folder`."""
    path = folder / WORLD_FILE
    if not path.exists():
        raise StaffNamesError(f"{path} does not exist; run generate_world first")
    try:
        world = json.loads(path.read_bytes())
    except ValueError as exc:
        raise StaffNamesError(f"{path} does not parse: {exc}") from exc
    if not isinstance(world, dict):
        raise StaffNamesError(f"{path} does not parse: it is not a JSON object")
    return world


# --- The file -----------------------------------------------------------------


@dataclass(frozen=True)
class StaffNamesSummary:
    """What was written: the file, its hash and its counts. It holds no
    line of the file, so it can be printed."""

    path: Path
    sha256: str
    # The staff members of world.json, and those of them the file names.
    staff: int
    names: int
    # Whether the folder holds a world of the scale the hash is pinned for.
    is_pinned_world: bool

    @property
    def is_pinned(self) -> bool:
        """Whether the file is the one the builder reported."""
        return self.sha256 == STAFF_NAMES_SHA256


def write_staff_names(folder: Path) -> StaffNamesSummary:
    """Write staff-names.jsonl into `folder` from the world.json there,
    which is read and not changed. No other file is touched."""
    world = read_world_file(folder)
    lines = build(world)
    text = lines_text(lines)
    path = folder / STAFF_NAMES_FILE
    path.write_text(text, encoding="ascii", newline="\n")
    return StaffNamesSummary(
        path=path,
        sha256=hashlib.sha256(text.encode("ascii")).hexdigest(),
        staff=len(world["staff"]),
        names=len(lines),
        is_pinned_world=world.get("scale") == PINNED_SCALE,
    )
