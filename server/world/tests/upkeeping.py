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
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from world.sightings import InForce
from world.tests.inspecting import HOMES, LAWN, WALKED, Folder, read_folder
from world.tests.loading import Ran, run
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


# --- The loads of the second files ("Loading and verifying") -----------------------------

# The names of the two reports a load of a second file writes, written out
# here and not taken from the module.
DOCUMENTS_2_REPORT = "documents-2-report.json"
INSPECTIONS_2_REPORT = "inspections-2-report.json"
# The five files the commands write beside a world, in the order they are
# written: the first three by `build_documents` and `build_inspections`,
# the last two by `build_upkeep`.
BUILT_FILES = (
    "documents.jsonl",
    "document-facts.jsonl",
    "inspections.jsonl",
    DOCUMENTS_2_FILE,
    INSPECTIONS_2_FILE,
)
# What the second files of seed 1 hold, as the spec states it. At the
# small scale: two associations whose owners keep their lots, one of them
# the walked one, which keeps its walls itself and so has two rule lines,
# and the other with three; the round and its ten photographs.
SMALL_STANDARDS = 2
SMALL_LINES_2 = {"rule": 5, "round": 1, "photograph": 10}
SMALL_COMMANDS_2 = 2 + 5 + 1 + 10
# At full scale: 35 documents, and 95 rule lines, the round and its fifty
# photographs.
FULL_STANDARDS = 35
FULL_LINES_2 = {"rule": 95, "round": 1, "photograph": 50}
FULL_COMMANDS_2 = 35 + 95 + 1 + 50
# The rows a load of both second files adds on the small world, by table.
SMALL_ROWS_2 = {
    "document": 2,
    "document_section": 2 + 3,
    "inspection_rule": 5,
    "inspection_round": 1,
    "inspection_photograph": 10,
    "inspection_photograph_image": 10,
}
# The title of the standards of an association, but for its name.
STANDARDS_TITLE = "Standards for the Upkeep of Homes of"


def write_built_files(path: Path, world_file: Path) -> Path:
    """The five files of `BUILT_FILES` written beside a copy of a world's
    world.json in `path`, by the three commands that write them. No
    database is needed."""
    shutil.copy(world_file, path / world_file.name)
    for command in ("build_documents", "build_inspections", "build_upkeep"):
        ran = run(command, path)
        assert ran.exit_code == 0, ran.output
    return path


def with_built_files(folder: Path, built: Path) -> Path:
    """Copy the five files of `BUILT_FILES` from `built` into `folder`,
    which holds the same world."""
    for name in BUILT_FILES:
        shutil.copy(built / name, folder / name)
    return folder


def build_upkeep(folder: Path) -> Ran:
    return run("build_upkeep", folder)


def load_standards(folder: Path) -> Ran:
    """`load_documents --file documents-2.jsonl`."""
    return run("load_documents", folder, "--file", DOCUMENTS_2_FILE)


def load_round(folder: Path) -> Ran:
    """`load_inspections --file inspections-2.jsonl`."""
    return run("load_inspections", folder, "--file", INSPECTIONS_2_FILE)


def verify_both_documents(folder: Path, *flags: str) -> Ran:
    """`verify_documents --also documents-2.jsonl`."""
    return run("verify_documents", folder, "--also", DOCUMENTS_2_FILE, *flags)


def verify_both_inspections(folder: Path, *flags: str) -> Ran:
    """`verify_inspections --also inspections-2.jsonl`."""
    return run("verify_inspections", folder, "--also", INSPECTIONS_2_FILE, *flags)


def first_files_loaded(folder: Path) -> Path:
    """Record the documents and the inspections of the first files of a
    folder whose world is loaded: what a copy holds before the second
    files are loaded."""
    for command in ("load_documents", "load_inspections"):
        ran = run(command, folder)
        assert ran.exit_code == 0, ran.output
    return folder


def standards_title(world: Json, association: str) -> str:
    """The title of an association's standards of upkeep."""
    (name,) = [
        entry["name"] for entry in world["associations"] if entry["key"] == association
    ]
    return f"{STANDARDS_TITLE} {name}"


# The command whose call a line of the second files is refused at, by the
# line's type: only a document and a round are ever passed over for a
# refusal of their own.
REFUSED_AT = {"document": "record_document", "round": "start_inspection_round"}


def passed(
    line: int, kind: str, key: str, refusal: str, rests_on: str | None = None
) -> Json:
    """A line a load of a second file passed over, as its report names
    it: its place in the file, counted from 1, its type, its key and the
    refusal; and, for a line that was not sent, the key of the line it
    rests on, whose refusal it then names."""
    return {
        "line": line,
        "type": kind,
        "key": key,
        "refusal": refusal,
        "rests_on": rests_on,
    }


def said_passed(entry: Json) -> str:
    """The line a command prints for a line it passed over."""
    told = f"passed over: line {entry['line']}, {entry['type']} {entry['key']}: "
    if entry["rests_on"] is None:
        return f"{told}{REFUSED_AT[entry['type']]} was refused ({entry['refusal']})\n"
    return (
        f"{told}not sent, since {entry['rests_on']} was passed over "
        f"({entry['refusal']})\n"
    )


def counted(issued: int, executed: int, replayed: int, refused: int, over: int) -> str:
    """The counts a load of a second file prints."""
    return (
        f"issued {issued} commands, executed {executed}, replayed {replayed}, "
        f"refused {refused}; passed over {over} lines"
    )


def ended_well(ran: Ran, file: str, counts: str, *over: Json) -> None:
    """A load of a second file that exited 0, printed its one line of
    counts and after it one line for each line it passed over, in file
    order, and nothing else."""
    assert ran.exit_code == 0, ran.output
    printed = ran.output.splitlines(keepends=True)
    assert len(printed) == 1 + len(over), ran.output
    assert f": {file}: {counts}, in " in printed[0], ran.output
    assert printed[1:] == [said_passed(entry) for entry in over], ran.output


# --- The demo's four steps of three more kinds ("What `make check` and the demo run") ----

# What the demo's four steps of three more kinds, its 73rd to its 76th,
# leave in the audit log of a copy of seed 1's small world that does not
# hold them, an entry for each call. The two loads carry out one command
# for each line of the two second files, `SMALL_COMMANDS_2` of them. The
# agent's reading of the round then records 10 readings and proposes 6
# findings, which are calls that were not carried out and stand under
# their command and their outcome. Written out here for the tests of the
# demo's earlier steps, whose whole loads run the four as well.
SMALL_ENTRIES_2 = {
    "record_document": 2,
    "record_inspection_rule": 5,
    "start_inspection_round": 1,
    "add_inspection_photograph": 10,
    "log_photograph_reading": 10,
    "record_inspection_finding proposed": 6,
}


def the_four_steps_said(folder: Path, total: int) -> list[str]:
    """The lines `load_demo` announces the four steps with, in a list of
    `total` steps: the second files written, each loaded by the loader of
    its first file, which is given the second by name, and the round of
    the second file read by the agent."""
    return [
        f"load_demo: step 73 (build_upkeep) of {total}: --dir {folder}",
        (
            f"load_demo: step 74 (load_documents) of {total}: --dir {folder} "
            f"--file {DOCUMENTS_2_FILE}"
        ),
        (
            f"load_demo: step 75 (load_inspections) of {total}: --dir {folder} "
            f"--file {INSPECTIONS_2_FILE}"
        ),
        (
            f"load_demo: step 76 (seed_photograph_readings) of {total}: --dir "
            f"{folder} --association {WALKED} --file {INSPECTIONS_2_FILE}"
        ),
    ]
