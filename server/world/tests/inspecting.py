"""Test support for the tests of the world's inspections ("The world's
file" and criterion 20 of docs/specs/m4-7-1-inspections.md): a folder's
files read back, what a scene shows read from the scene itself, the homes
a test picks from the file, the rows a load leaves, and a count of the
pictures drawn.

Not a test module. Nothing here is taken from `world/inspections.py` but
the names of its two files: what a line holds, what a scene shows, which
home is which and what a load of the small world leaves are written out
here, so that a test does not take the module's word for them.
"""

import datetime
import inspect
import json
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import pytest
from django.db import connection

from world import pictures
from world.documents import DOCUMENTS_FILE, FACTS_FILE
from world.generator import WORLD_FILE, dump_line
from world.inspections import INSPECTIONS_FILE
from world.sightings import InForce
from world.tests.loading import Ran, run

Json = dict[str, Any]

# The association that is walked, and how many of its homes, the first by
# label.
WALKED = "assoc-001"
HOMES = 100

LAWN = "lawn"
TRASH = "trash_containers"
VEHICLES = "vehicles"
# In the order every list of the kinds has.
KINDS = (LAWN, TRASH, VEHICLES)

# The six types of line, in the order the file first holds one of each,
# with the names a line of each type holds, and no other.
NAMES: dict[str, set[str]] = {
    "rule": {
        "type",
        "key",
        "association",
        "kind",
        "document",
        "section",
        "pickup_weekday",
    },
    "round": {"type", "key", "association", "walked_on"},
    "photograph": {"type", "key", "round", "unit", "scene", "sha256", "byte_count"},
    "finding": {"type", "key", "photograph", "kind", "observation", "violation"},
    "notice": {
        "type",
        "key",
        "violation",
        "number",
        "notice_date",
        "cure_by",
        "letter_sha256",
    },
    "closing": {"type", "key", "violation", "reason", "photograph"},
}
# The values of a scene of drawing 1, and no others.
SCENE_NAMES = {
    "drawing",
    "number",
    "house",
    "light",
    "lawn",
    "containers",
    "vehicles",
    "covered",
    "sign",
    "garden",
}
# The three values a scene of drawing 2 holds beside them, and the
# thirteen it holds in all.
LATER_SCENE_NAMES = {"paving", "siding", "mailbox"}
SCENE_NAMES_2 = SCENE_NAMES | LATER_SCENE_NAMES

# The command that records a line of each type.
COMMANDS = {
    "rule": "record_inspection_rule",
    "round": "start_inspection_round",
    "photograph": "add_inspection_photograph",
    "finding": "record_inspection_finding",
    "notice": "make_violation_notice",
    "closing": "close_violation",
}
# The ten tables of the inspections.
TABLES = (
    "inspection_rule",
    "inspection_round",
    "inspection_photograph",
    "inspection_photograph_image",
    "inspection_photograph_withdrawal",
    "violation",
    "violation_closing",
    "inspection_finding",
    "violation_notice",
    "violation_notice_sighting",
)
# What the file of seed 1 at the small scale holds, by type: a rule line
# for vehicles and one for trash containers for each of its three
# associations and one for the lawn for the two whose owners keep their
# lots, and what the spec states for the walked association at any scale.
SMALL_LINES = {
    "rule": 8,
    "round": 2,
    "photograph": 200,
    "finding": 16,
    "notice": 15,
    "closing": 2,
}
# The commands a load of that file carries out: one for each line.
SMALL_COMMANDS = 8 + 2 + 200 + 16 + 15 + 2
# The rows a load of that file leaves. A violation is no line: the 14
# findings of round 1 each open one. A notice has a row for each sighting
# it reports: one for each of the fourteen first notices, and two for the
# one second notice.
SMALL_ROWS = {
    "inspection_rule": 8,
    "inspection_round": 2,
    "inspection_photograph": 200,
    "inspection_photograph_image": 200,
    "inspection_photograph_withdrawal": 0,
    "violation": 14,
    "violation_closing": 2,
    "inspection_finding": 16,
    "violation_notice": 15,
    "violation_notice_sighting": 14 + 2,
}
NO_ROWS = dict.fromkeys(TABLES, 0)

# The two modules that call `world.pictures.draw`.
BUILDER = "world.inspections"
LOADER = "world.inspections_load"


# --- A folder's files ----------------------------------------------------------------


def read_lines(path: Path) -> list[Json]:
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def written(folder: Path) -> list[Json]:
    """The lines of inspections.jsonl in `folder`."""
    return read_lines(folder / INSPECTIONS_FILE)


def write_lines(folder: Path, lines: list[Json]) -> None:
    """Rewrite inspections.jsonl in `folder` in the generator's own form."""
    (folder / INSPECTIONS_FILE).write_text(
        "".join(dump_line(line) for line in lines), encoding="ascii", newline="\n"
    )


def shown(scene: Json) -> dict[str, str]:
    """What a scene shows that a rule could speak of, by kind, read from
    the scene's own values: a lawn that is not kept, containers in view,
    and a vehicle that is not a car on the driveway; and, for a scene of
    drawing 2, which alone holds those values, weeds in the paving,
    mildew on the walls and a mailbox that does not stand upright."""
    found = {}
    if scene["lawn"] != "kept":
        found[LAWN] = scene["lawn"]
    if scene["containers"] != "none":
        found[TRASH] = scene["containers"]
    others = [name for name in scene["vehicles"] if name != "car_on_driveway"]
    assert len(others) <= 1, scene
    if others:
        found[VEHICLES] = others[0]
    if scene.get("paving", "clear") != "clear":
        found["weeds"] = scene["paving"]
    if scene.get("siding", "clean") != "clean":
        found["mildew"] = scene["siding"]
    if scene.get("mailbox", "none") not in ("none", "upright"):
        found["mailbox"] = scene["mailbox"]
    return found


def scene_from(held: Json) -> pictures.Scene:
    """The scene a photograph's line holds, value by value: a line of
    drawing 1 holds the ten names and no other, and a line of drawing 2
    the thirteen and no other."""
    assert held.get("drawing") in (1, 2), held
    assert set(held) == (SCENE_NAMES if held["drawing"] == 1 else SCENE_NAMES_2), held
    shape, wall, roof = held["house"]
    first = pictures.Scene(
        drawing=held["drawing"],
        number=held["number"],
        house=(shape, wall, roof),
        light=held["light"],
        lawn=held["lawn"],
        containers=held["containers"],
        vehicles=tuple(held["vehicles"]),
        covered=held["covered"],
        sign=held["sign"],
        garden=held["garden"],
    )
    if held["drawing"] == 1:
        return first
    return replace(
        first,
        paving=held["paving"],
        siding=held["siding"],
        mailbox=held["mailbox"],
    )


@dataclass(frozen=True)
class Folder:
    """One world with its documents and its inspections, read back from
    its folder."""

    label: str
    path: Path
    world: Json
    documents: list[Json]
    facts: list[Json]
    lines: list[Json]

    def of(self, kind: str) -> list[Json]:
        """The lines of one type, in file order."""
        return [line for line in self.lines if line["type"] == kind]

    @property
    def associations(self) -> list[Json]:
        """The world's associations in key order."""
        return sorted(self.world["associations"], key=lambda entry: entry["key"])

    def association(self, key: str) -> Json:
        found: list[Json] = [
            entry for entry in self.world["associations"] if entry["key"] == key
        ]
        assert len(found) == 1, key
        return found[0]

    def units_of(self, association: str) -> list[Json]:
        """An association's homes by label."""
        units: list[Json] = [
            unit for unit in self.world["units"] if unit["association"] == association
        ]
        return sorted(units, key=lambda unit: unit["label"])

    @property
    def homes(self) -> list[Json]:
        """The first hundred homes of the walked association by label."""
        return self.units_of(WALKED)[:HOMES]

    def unit(self, key: str) -> Json:
        found: list[Json] = [unit for unit in self.world["units"] if unit["key"] == key]
        assert len(found) == 1, key
        return found[0]

    def document(self, key: str) -> Json:
        (found,) = [line for line in self.documents if line["key"] == key]
        return found

    def rule(self, association: str, kind: str) -> Json | None:
        """An association's rule line of a kind, or None."""
        found = [
            line
            for line in self.of("rule")
            if line["association"] == association and line["kind"] == kind
        ]
        assert len(found) <= 1, (association, kind)
        return found[0] if found else None

    def cited(self, rule: Json) -> tuple[Json, Json]:
        """The document a rule line cites, and its section of the cited
        number, as documents.jsonl holds them."""
        document = self.document(rule["document"])
        (section,) = [
            section
            for section in document["sections"]
            if section["number"] == rule["section"]
        ]
        return document, section

    def day(self, number: int) -> datetime.date:
        """The day round `number` was walked."""
        (walked,) = [
            line
            for line in self.of("round")
            if line["key"] == f"{WALKED}:round:{number}"
        ]
        return datetime.date.fromisoformat(walked["walked_on"])

    def photograph(self, number: int, unit: str) -> Json:
        """The photograph of a home in round `number`."""
        key = f"{WALKED}:round:{number}:{unit}"
        (found,) = [line for line in self.of("photograph") if line["key"] == key]
        return found

    def shows(self, number: int, unit: str) -> dict[str, str]:
        """What a home shows in round `number`, by kind."""
        return shown(self.photograph(number, unit)["scene"])

    def in_force(self) -> dict[str, InForce]:
        """The rules of the walked association as a scene is held to them:
        for each of its rule lines the cited section's text in
        documents.jsonl and, for trash containers, the pickup weekday."""
        rules = {}
        for kind in KINDS:
            line = self.rule(WALKED, kind)
            if line is not None:
                _, section = self.cited(line)
                rules[kind] = InForce(section["body"], line["pickup_weekday"])
        return rules


def read_folder(label: str, path: Path) -> Folder:
    return Folder(
        label=label,
        path=path,
        world=json.loads((path / WORLD_FILE).read_bytes()),
        documents=read_lines(path / DOCUMENTS_FILE),
        facts=read_lines(path / FACTS_FILE),
        lines=written(path),
    )


# --- What round 2 leaves ---------------------------------------------------------------


@dataclass(frozen=True)
class Left:
    """What the two rounds leave for a visitor, read from the file's
    scenes, findings and closings and not from the module's tables. Each
    list is by the home's label, and a pair is a home's key and a kind."""

    # The conditions of round 1: one finding and one violation each.
    first: list[tuple[str, str]]
    # Those of them that round 2 still shows, and those it does not.
    still: list[tuple[str, str]]
    gone: list[tuple[str, str]]
    # The conditions of round 2 on homes that were clean in round 1.
    new: list[tuple[str, str]]
    # Still there, with no finding of round 2: nobody recorded them.
    unrecorded: list[tuple[str, str]]
    # Gone, and the violation is not closed.
    gone_open: list[tuple[str, str]]
    # The homes that show nothing in either round.
    clean: list[str]


def left(folder: Folder) -> Left:
    homes = [unit["key"] for unit in folder.homes]
    first = [
        (unit, kind)
        for unit in homes
        for kind in KINDS
        if kind in folder.shows(1, unit)
    ]
    still = [
        (unit, kind)
        for unit, kind in first
        if folder.shows(2, unit).get(kind) == folder.shows(1, unit)[kind]
    ]
    gone = [(unit, kind) for unit, kind in first if kind not in folder.shows(2, unit)]
    new = [
        (unit, kind)
        for unit in homes
        if not folder.shows(1, unit)
        for kind in KINDS
        if kind in folder.shows(2, unit)
    ]
    seen_again = [
        (line["photograph"].rsplit(":", 1)[1], line["kind"])
        for line in folder.of("finding")
        if line["photograph"].startswith(f"{WALKED}:round:2:")
    ]
    closed = [line["violation"] for line in folder.of("closing")]
    return Left(
        first=first,
        still=still,
        gone=gone,
        new=new,
        unrecorded=[pair for pair in still if pair not in seen_again],
        gone_open=[
            (unit, kind) for unit, kind in gone if f"{unit}:{kind}:1" not in closed
        ],
        clean=[
            unit
            for unit in homes
            if not folder.shows(1, unit) and not folder.shows(2, unit)
        ],
    )


# --- The commands, as `manage.py` runs them -------------------------------------------


def build(folder: Path) -> Ran:
    return run("build_inspections", folder)


def load(folder: Path) -> Ran:
    return run("load_inspections", folder)


def verify(folder: Path, *flags: str) -> Ran:
    return run("verify_inspections", folder, *flags)


def table_rows() -> dict[str, list[tuple[Any, ...]]]:
    """Every row of each of the ten tables that the company that is set
    holds, by id."""
    rows = {}
    with connection.cursor() as cursor:
        for table in TABLES:
            cursor.execute(f"SELECT * FROM {table} ORDER BY id")
            rows[table] = list(cursor.fetchall())
    return rows


def row_counts() -> dict[str, int]:
    """How many rows of each of the ten tables the company that is set
    holds."""
    return {table: len(rows) for table, rows in table_rows().items()}


# --- The pictures drawn -----------------------------------------------------------------


class Draws:
    """Stands in the place of `world.pictures.draw`: it draws as that
    does, and keeps the name of the module each call came from. The
    builder draws a picture for its SHA-256 and its byte count; the loader
    draws one when a command asks for its bytes, and never for a
    replay."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.callers: list[str] = []
        real = pictures.draw

        def draw(scene: pictures.Scene) -> bytes:
            frame = inspect.currentframe()
            assert frame is not None and frame.f_back is not None
            self.callers.append(frame.f_back.f_globals["__name__"])
            return real(scene)

        monkeypatch.setattr(pictures, "draw", draw)

    def by(self, module: str) -> int:
        """How many calls came from a module since the last `clear`."""
        return sum(1 for caller in self.callers if caller == module)

    def clear(self) -> None:
        self.callers.clear()
