"""Test support for the tests of the world's second files ("The standards
of upkeep, and which condition breaks them" and "The world's second
files" of docs/specs/m4-7-3-three-more-kinds.md): the nine wordings of
the three templates, the plan of the round, and a folder's files read
back.

Not a test module. Nothing here is taken from `world/upkeep.py` but the
names of its two files: the wordings, the headings, what a line holds and
what each place of the round shows are written out here, from the spec,
so that a test does not take the module's word for them.
"""

import datetime
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from world.sightings import InForce
from world.tests.inspecting import HOMES, LAWN, WALKED, Folder, read_folder
from world.upkeep import DOCUMENTS_2_FILE, INSPECTIONS_2_FILE

Json = dict[str, Any]

WEEDS = "weeds"
MILDEW = "mildew"
MAILBOX = "mailbox"
# The three kinds of the standards, in the order every list of the kinds
# has them, after the three of the first piece.
NEW_KINDS = (WEEDS, MILDEW, MAILBOX)

# The nine wordings of the three templates, as the spec writes them.
WALKS = (
    (
        "Each owner keeps the walk and the driveway of the home free of weeds "
        "and of grass growing through the paving."
    ),
    (
        "No weeds or grass may be left to grow in the joints and cracks of a "
        "home's driveway or of the walk to its door."
    ),
    (
        "The paved surfaces of a lot, its driveway and its walks, are kept "
        "clear of weeds by the owner of the home at all times."
    ),
)
WALLS = (
    (
        "Each owner keeps the outside walls of the home free of mildew, mold "
        "and dark stains."
    ),
    (
        "Siding and other outside walls are washed as often as needed, so "
        "that no mildew or staining shows from the street."
    ),
    (
        "Mildew, algae and streaks of dirt on the front of a home are cleaned "
        "off by the owner of the home."
    ),
)
MAILBOXES = (
    (
        "Each home's mailbox and its post are kept upright, whole and in good "
        "repair by the owner of the home."
    ),
    (
        "A mailbox that leans, has fallen or is broken is set right or "
        "replaced by the owner of the home without delay."
    ),
    (
        "Owners maintain their mailboxes: the post stands straight and the "
        "box is fixed firmly to it."
    ),
)
# For each kind, in the order a document's sections stand in: the heading
# of the section that is its rule, the template its wordings are in, and
# the wordings.
STANDARDS: dict[str, tuple[str, str, tuple[str, ...]]] = {
    WEEDS: ("Walks and Driveways", "upkeep_walks_and_driveways", WALKS),
    MILDEW: ("Outside Walls", "upkeep_outside_walls", WALLS),
    MAILBOX: ("Mailboxes", "upkeep_mailboxes", MAILBOXES),
}
# The conditions each kind is broken by, and what a scene holds where it
# is not.
BROKEN_BY: dict[str, tuple[str, ...]] = {
    WEEDS: ("weeds",),
    MILDEW: ("mildew",),
    MAILBOX: ("leaning", "down"),
}

# The names a line of documents.jsonl holds, and a section of one.
DOCUMENT_NAMES = {
    "key",
    "association",
    "kind",
    "title",
    "effective_date",
    "amends",
    "sections",
}
SECTION_NAMES = {"number", "heading", "body"}
# The two facts of the answer key that say who keeps a lot and the outside
# walls.
LOT_FACT = "maintenance_lot_landscaping"
WALLS_FACT = "maintenance_exterior_walls"

# The round: its number, the day it is walked from, and how many homes it
# holds at most, those after the first hundred by label.
ROUND = 3
ROUND_KEY = f"{WALKED}:round:{ROUND}"
ROUND_FROM = "2025-05-12"
ROUND_HOMES = 50

# The spec's table: what the picture at each place of the shuffled order
# shows, by kind, counted from 1. A place after the fourteenth shows a
# clean home. The picture at place 5 is covered.
PLAN: dict[int, dict[str, str]] = {
    1: {WEEDS: "weeds"},
    2: {MILDEW: "mildew"},
    3: {MAILBOX: "leaning"},
    4: {},
    5: {},
    6: {MAILBOX: "down"},
    7: {MILDEW: "mildew", MAILBOX: "leaning"},
    8: {LAWN: "overgrown"},
    9: {},
    10: {WEEDS: "weeds"},
    11: {MILDEW: "mildew"},
    12: {MAILBOX: "leaning"},
    13: {WEEDS: "weeds"},
    14: {MILDEW: "mildew"},
}
COVERED_PLACE = 5


def planned(place: int, walls: bool) -> dict[str, str]:
    """What the picture at a place shows, counted from 1: the table's
    line, without its mildew where the association has no rule on
    walls."""
    return {
        kind: condition
        for kind, condition in PLAN.get(place, {}).items()
        if walls or kind != MILDEW
    }


def read_lines(path: Path) -> list[Json]:
    return [json.loads(line) for line in path.read_bytes().splitlines()]


@dataclass(frozen=True)
class Upkept:
    """One world with its first files and its second files, read back
    from its folder."""

    # The world, its documents, its answer key and its first inspections.
    first: Folder
    # The lines of documents-2.jsonl and of inspections-2.jsonl.
    standards: list[Json]
    lines: list[Json]
    # The bytes of every file the folder held before the second files
    # were written, by name.
    before: dict[str, bytes]

    @property
    def label(self) -> str:
        return self.first.label

    @property
    def path(self) -> Path:
        return self.first.path

    @property
    def world(self) -> Json:
        return self.first.world

    def of(self, kind: str) -> list[Json]:
        """The lines of one type, in file order."""
        return [line for line in self.lines if line["type"] == kind]

    @property
    def homes(self) -> list[Json]:
        """The homes of the round: those of the walked association after
        its first hundred by label, fifty at most."""
        return self.first.units_of(WALKED)[HOMES : HOMES + ROUND_HOMES]

    def keeps(self, association: str, fact: str) -> bool:
        """Whether the answer key says the owner keeps a part."""
        (line,) = [
            line for line in self.first.facts if line["association"] == association
        ]
        value = line["facts"][fact]["value"]
        assert value in ("owner", "association"), (association, fact)
        return bool(value == "owner")

    def standard(self, association: str) -> Json | None:
        """An association's standards of upkeep, or None."""
        found = [line for line in self.standards if line["association"] == association]
        assert len(found) <= 1, association
        return found[0] if found else None

    def rule(self, association: str, kind: str) -> Json | None:
        """An association's rule line of a kind in the second file, or
        None."""
        found = [
            line
            for line in self.of("rule")
            if line["association"] == association and line["kind"] == kind
        ]
        assert len(found) <= 1, (association, kind)
        return found[0] if found else None

    def cited(self, rule: Json) -> tuple[Json, Json]:
        """The document a rule line of the second file cites, and its
        section of the cited number, as documents-2.jsonl holds them."""
        (document,) = [
            line for line in self.standards if line["key"] == rule["document"]
        ]
        (section,) = [
            section
            for section in document["sections"]
            if section["number"] == rule["section"]
        ]
        return document, section

    @property
    def walked(self) -> Json:
        """The file's one round."""
        (line,) = self.of("round")
        return line

    @property
    def day(self) -> datetime.date:
        """The day the round was walked."""
        return datetime.date.fromisoformat(self.walked["walked_on"])

    def photograph(self, unit: str) -> Json:
        """The photograph of a home in the round."""
        (found,) = [line for line in self.of("photograph") if line["unit"] == unit]
        return found

    def in_force(self) -> dict[str, InForce]:
        """The rules of the walked association as a scene of the round is
        held to them: its three earlier rule lines, read from the first
        files, and its lines of the second file, each with its section's
        text in documents-2.jsonl."""
        rules = self.first.in_force()
        for kind in NEW_KINDS:
            line = self.rule(WALKED, kind)
            if line is not None:
                _, section = self.cited(line)
                rules[kind] = InForce(section["body"], line["pickup_weekday"])
        return rules


def read_upkept(label: str, path: Path, before: dict[str, bytes]) -> Upkept:
    return Upkept(
        first=read_folder(label, path),
        standards=read_lines(path / DOCUMENTS_2_FILE),
        lines=read_lines(path / INSPECTIONS_2_FILE),
        before=before,
    )
