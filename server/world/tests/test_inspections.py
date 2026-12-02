"""The world's inspections ("The world's file" and criterion 20 of
docs/specs/m4-7-1-inspections.md): the file `world/inspections.py` writes
beside a world, from world.json, documents.jsonl and document-facts.jsonl.

No test here needs a database. The numbers the spec states, what a scene
shows, the day a round is walked on, what a letter says and what the
stream gives are worked out again in this file, from the world's files, a
calendar and a stream seeded as the spec says, and not by the module.
"""

import ast
import datetime
import hashlib
import itertools
import json
import os
import random
import re
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest

from inspections.house_number import house_number
from inspections.letter import Home, Quoted, Seen, notice_letter
from world import inspections, params, pictures
from world.documents import DOCUMENTS_FILE, FACTS_FILE, write_documents
from world.generator import WORLD_FILE, dump_line, write_world
from world.inspections import (
    INSPECTIONS_FILE,
    OBSERVATIONS,
    REPORT_FILE,
    InspectionsError,
    build,
    build_from,
    round_day,
    scene_json,
    scene_of,
    without_pictures,
    write_inspections,
)
from world.sightings import breaches
from world.tests.conftest import Written
from world.tests.inspecting import (
    BUILDER,
    HOMES,
    KINDS,
    LAWN,
    NAMES,
    SCENE_NAMES,
    SCENE_NAMES_2,
    SMALL_LINES,
    TRASH,
    VEHICLES,
    WALKED,
    Draws,
    Folder,
    Json,
    left,
    read_folder,
    scene_from,
    shown,
)
from world.tests.loading import run
from world.tests.test_documents import world_rule_faults

SERVER_DIR = Path(__file__).resolve().parents[2]

# The file for seed 1 at full scale, as the builder pinned it once the
# founder had agreed to the drawings. Written out here: the code's own
# copy is held to it.
PINNED = "819b73a501f7715f0152db8e558319261695dfe6683f2fa9f481513756cd2246"
# The ninth stream's offset, and the eight streams before it: the world's
# own, which has none, and the seven offsets of the others.
SEED_OFFSET = 8_000_003
OLDER_OFFSETS = [
    0,
    1_000_003,
    2_000_003,
    3_000_003,
    4_000_003,
    5_000_003,
    6_000_003,
    7_000_003,
]
# The small worlds that can be walked: `assoc-001` of the seeds 2 and 4 has
# fewer than a hundred homes, which a test below holds.
SMALL_SEEDS = (1, 3, 5)

# The bound of the one draw of an association, of each of a home's nine
# draws in order, and of each draw of the shuffle of the hundred homes,
# from the last place down to the second.
PICKUP_BOUND = 5
HOME_BOUNDS = [4, 6, 4, 4, 2, 2, 12, 12, 12]
SHUFFLE_BOUNDS = list(range(HOMES, 1, -1))

# The two wordings of the rule on parking and of the rule on trash, and
# the three of the landscaping of a lot around its fact, as the templates
# write them.
PARKING = (
    (
        "Vehicles are parked only in marked spaces, garages and driveways. "
        "Boats, trailers and vehicles that do not run may not be kept on the "
        "Property, and a vehicle blocking a fire lane may be towed at the "
        "cost of whoever left it there."
    ),
    (
        "Each home uses its own garage, driveway or assigned space before "
        "any guest space. No vehicle may be parked on grass or across a "
        "walkway, and inoperable vehicles, trailers and boats are not to be "
        "stored in the community."
    ),
)
TRASH_TEXTS = (
    (
        "Household trash goes in closed containers, which are put out no "
        "earlier than the evening before pickup and brought in by the end of "
        "pickup day. Bulky items are taken away by the resident."
    ),
    (
        "Trash and recycling are kept in covered bins out of sight from the "
        "street except on pickup day. Nothing may be left beside the bins, "
        "and large items must be hauled off by the resident they belong to."
    ),
)
LANDSCAPING = (
    (
        "Under this Declaration, {}. The duty covers lawns, plants and trees "
        "on the lot itself."
    ),
    (
        "For the grounds that belong to a single home, {}, to the standard "
        "the Board sets for the community."
    ),
    (
        "It is agreed that {}. Dead plants must be removed and replaced "
        "within a reasonable time."
    ),
)
OWNER_KEEPS = "the landscaping of a lot is maintained by the owner of the home"
ASSOCIATION_KEEPS = "the landscaping of a lot is maintained by the Association"
LAWN_FACT = "maintenance_lot_landscaping"
# For each kind, in the order an association's lines are written in: the
# kind of document, the number and the heading of the section that is its
# rule, and the texts that section can have.
CITED: dict[str, tuple[str, str, str, tuple[str, ...]]] = {
    VEHICLES: ("rules", "2", "Parking", PARKING),
    TRASH: ("rules", "3", "Trash", TRASH_TEXTS),
    LAWN: (
        "declaration",
        "5.8",
        "Maintenance: Landscaping of a Lot",
        tuple(wording.format(OWNER_KEEPS) for wording in LANDSCAPING),
    ),
}

# The two days the rounds are walked from, both Mondays, and for each of
# the five pickup weekdays the first day from each on that is neither the
# pickup weekday nor the day before it.
STARTS = ("2025-02-10", "2025-03-10")
WALKED_ON = {
    0: ("2025-02-11", "2025-03-11"),
    1: ("2025-02-12", "2025-03-12"),
    2: ("2025-02-10", "2025-03-10"),
    3: ("2025-02-10", "2025-03-10"),
    4: ("2025-02-10", "2025-03-10"),
}
ONE_DAY = datetime.timedelta(days=1)
# A notice is dated two days after its round and gives fourteen days.
NOTICE_AFTER = datetime.timedelta(days=2)
TO_PUT_RIGHT = datetime.timedelta(days=14)

# The twelve conditions an observation can be of, each with words one of
# which every text of it holds, and a word none of them holds. The last
# four are the second drawing's (docs/specs/m4-7-3-three-more-kinds.md):
# weeds in the paving, mildew on the wall, and a mailbox that leans or is
# down.
CONDITIONS: dict[str, tuple[tuple[str, ...], ...]] = {
    "overgrown": (("grass", "lawn", "yard"),),
    "at_curb": (("bins",), ("street", "curb")),
    "beside_garage": (("bins",), ("garage",)),
    "bags": (("bags",), ("garage",)),
    "car_on_lawn": (("car",), ("grass", "lawn")),
    "car_across_walk": (("car",), ("walk", "walkway")),
    "trailer": (("trailer",),),
    "boat": (("boat",),),
    "weeds": (("weeds",), ("walk", "driveway", "paving")),
    "mildew": (("mildew", "stains", "stained"), ("wall", "siding")),
    "leaning": (("mailbox",), ("leans", "slant", "straight")),
    "down": (("mailbox",), ("ground", "fallen")),
}
# The words a text begins with: no other word of a text has a capital.
FIRST_WORDS = {
    "A",
    "An",
    "Bags",
    "Both",
    "Dark",
    "Grass",
    "Green",
    "Mildew",
    "Several",
    "Tall",
    "The",
    "Trash",
    "Tufts",
    "Two",
    "Weeds",
}
NOT_SAID = re.compile(
    r"\b(must|shall|fines?|fined|hearings?|laws?|lawful)\b", re.IGNORECASE
)


def sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def digits_of(street: str) -> str:
    """The digits a street begins with, as written."""
    found = re.match(r"[0-9]+", street)
    assert found is not None, street
    return found.group()


def first_free_day(start: str, pickup: int) -> datetime.date:
    """The first day from `start` on that is neither the pickup weekday
    nor the day before it, by a calendar."""
    day = datetime.date.fromisoformat(start)
    while day.weekday() == pickup or (day + ONE_DAY).weekday() == pickup:
        day += ONE_DAY
    return day


@pytest.fixture(scope="session")
def folders(
    tmp_path_factory: pytest.TempPathFactory, full_world: Written, small_world: Written
) -> list[Folder]:
    """Seeds 1, 3 and 5 at small scale and seed 1 at full scale, each in a
    folder of its own with the two files `write_documents` wrote and the
    file `write_inspections` wrote. The last is the full one. No test
    writes into these folders: one that writes takes a copy."""
    made = []
    for seed in SMALL_SEEDS:
        path = tmp_path_factory.mktemp(f"inspections-small-{seed}")
        if seed == 1:
            shutil.copy(small_world.folder / WORLD_FILE, path / WORLD_FILE)
        else:
            write_world(path, seed, "small")
        write_documents(path)
        write_inspections(path)
        made.append(read_folder(f"seed {seed} small", path))
    path = tmp_path_factory.mktemp("inspections-full")
    shutil.copy(full_world.folder / WORLD_FILE, path / WORLD_FILE)
    write_documents(path)
    write_inspections(path)
    made.append(read_folder("seed 1 full", path))
    return made


@pytest.fixture(scope="session")
def full(folders: list[Folder]) -> Folder:
    """Seed 1 at full scale."""
    return folders[-1]


def copy_of(folder: Folder, target: Path) -> Path:
    """A folder of its own with the three files the inspections are worked
    out from, and nothing else."""
    target.mkdir()
    for name in (WORLD_FILE, DOCUMENTS_FILE, FACTS_FILE):
        shutil.copy(folder.path / name, target / name)
    return target


def file_names(folder: Path) -> list[str]:
    return sorted(path.name for path in folder.iterdir())


# --- The file is the same on every machine ----------------------------------------------


def built_in_a_new_process(folder: Path, hash_seed: str) -> str:
    """Run build_inspections in a new interpreter under one PYTHONHASHSEED,
    on the pinned world, and return the SHA-256 of the file it wrote."""
    done = subprocess.run(
        [sys.executable, "manage.py", "build_inspections", "--dir", str(folder)],
        cwd=SERVER_DIR,
        env={**os.environ, "PYTHONHASHSEED": hash_seed},
        check=True,
        stdout=subprocess.PIPE,
        text=True,
    )
    assert "the file is the pinned one" in done.stdout, done.stdout
    return sha256((folder / INSPECTIONS_FILE).read_bytes())


def test_inspections_are_deterministic(
    folders: list[Folder], full: Folder, tmp_path: Path
) -> None:
    """protects=the same world gives the same file, on every machine and
    in every process, so that its hash can be pinned and a second load is
    a replay, and writing it leaves the world's own files alone;
    fails_when=a byte differs between two runs, between two folders of
    one world or in a new process under either of two hash seeds, another
    seed gives the same file, a line is not one canonical JSON object, or
    writing the file changes or adds another file;
    no_claim=seeds 1, 3 and 5 small, seed 1 full; one image and one
    Python.
    """
    for folder in folders:
        before = {
            path.name: path.read_bytes() for path in sorted(folder.path.iterdir())
        }
        assert {INSPECTIONS_FILE, WORLD_FILE, DOCUMENTS_FILE, FACTS_FILE} <= set(
            before
        ), folder.label
        again = copy_of(folder, tmp_path / folder.label.replace(" ", "-"))
        (again / "notes.txt").write_text("keep")
        (again / REPORT_FILE).write_text("{}")
        summary = write_inspections(again)
        # Only the one file is added: the report is the command's to
        # remove, and the three files read are what they were.
        assert file_names(again) == sorted(
            [
                WORLD_FILE,
                DOCUMENTS_FILE,
                FACTS_FILE,
                "notes.txt",
                REPORT_FILE,
                INSPECTIONS_FILE,
            ]
        )
        for name in (WORLD_FILE, DOCUMENTS_FILE, FACTS_FILE):
            assert (again / name).read_bytes() == before[name], (folder.label, name)
        assert (again / "notes.txt").read_text() == "keep"
        assert (again / REPORT_FILE).read_text() == "{}"
        # The same world in another folder gives the same bytes.
        content = (again / INSPECTIONS_FILE).read_bytes()
        assert content == before[INSPECTIONS_FILE], folder.label
        assert summary.path == again / INSPECTIONS_FILE
        assert summary.sha256 == sha256(content)
        assert summary.lines == len(content.splitlines()) == len(folder.lines)
        # The file is ASCII, one JSON object a line, keys sorted.
        text = content.decode("ascii")
        assert text.endswith("\n") and "\r" not in text
        for line in text.splitlines():
            assert line == json.dumps(
                json.loads(line), sort_keys=True, separators=(",", ":")
            )

    # Another seed gives another file: another world, and the same world's
    # files under another seed, which moves the stream and nothing else.
    contents = [(folder.path / INSPECTIONS_FILE).read_bytes() for folder in folders]
    assert len(set(contents)) == len(folders)
    small = folders[0]
    other_seed = build(
        {**small.world, "seed": 2}, small.documents, small.facts, drawn=False
    )
    assert other_seed.lines != without_pictures(small.lines)
    assert len(other_seed.lines) == len(small.lines)

    # A new process, under two hash seeds, writes the pinned file.
    first = built_in_a_new_process(copy_of(full, tmp_path / "hash-seed-1"), "1")
    second = built_in_a_new_process(copy_of(full, tmp_path / "hash-seed-2"), "2")
    assert first == second == sha256(contents[-1]) == PINNED


def test_the_new_parameter_is_the_specified_one() -> None:
    """protects=the inspections' stream is seeded with the seed and an
    offset of its own, 8,000,003, so that no draw of the eight older
    streams moves;
    fails_when=the offset is another, or is one an older stream uses;
    no_claim=where the offset stands in the parameters is not held here:
    a test of the vendors' records holds its own offset to that file's
    last line.
    """
    assert params.INSPECTIONS_SEED_OFFSET == 8_000_003 == SEED_OFFSET
    assert [
        0,
        params.MONEY_SEED_OFFSET,
        params.BANK_SEED_OFFSET,
        params.MAIL_SEED_OFFSET,
        params.DOCUMENTS_SEED_OFFSET,
        params.QUESTIONS_SEED_OFFSET,
        params.REPORTS_SEED_OFFSET,
        params.VENDOR_RECORDS_SEED_OFFSET,
    ] == OLDER_OFFSETS
    assert len({*OLDER_OFFSETS, SEED_OFFSET}) == 9
    assert SEED_OFFSET > max(OLDER_OFFSETS)


# --- The lines ---------------------------------------------------------------------------


def test_the_file_holds_its_six_types_of_line_in_order(folders: list[Folder]) -> None:
    """protects=a load can record the file from its first line to its
    last, each line under a key that is the same on every run, so that a
    hosted copy's next load is a replay;
    fails_when=a line holds a name outside those of its type, the types
    do not stand in the order the spec gives them, a key is doubled or is
    not made of what the line names, the rule lines are not in key order
    of their associations with vehicles, trash containers and the lawn in
    that order, or a round's photographs are not by the homes' labels;
    no_claim=seeds 1, 3 and 5 small, seed 1 full.
    """
    for folder in folders:
        rules = folder.of("rule")
        assert [line["type"] for line in folder.lines] == (
            ["rule"] * len(rules)
            + ["round"] * 2
            + ["photograph"] * 200
            # Round 1: what was found, and a first notice for each.
            + ["finding"] * 14
            + ["notice"] * 14
            # Round 2: what was seen again, one second notice, two closings.
            + ["finding"] * 2
            + ["notice"]
            + ["closing"] * 2
        ), folder.label
        for line in folder.lines:
            assert set(line) == NAMES[line["type"]], line["key"]
        keys = [line["key"] for line in folder.lines]
        assert len(set(keys)) == len(keys), folder.label

        # The rule lines: every association in key order, and its kinds in
        # the order vehicles, trash containers, lawn.
        order = [entry["key"] for entry in folder.associations]
        places = [
            (order.index(line["association"]), list(CITED).index(line["kind"]))
            for line in rules
        ]
        assert places == sorted(places), folder.label
        for line in rules:
            assert line["key"] == f"{line['association']}:rule:{line['kind']}"
        # The rounds, and a photograph of each of the hundred homes in
        # each, by label.
        rounds = [f"{WALKED}:round:1", f"{WALKED}:round:2"]
        assert [line["key"] for line in folder.of("round")] == rounds
        homes = [unit["key"] for unit in folder.homes]
        assert len(homes) == HOMES
        assert [
            (line["round"], line["unit"], line["key"])
            for line in folder.of("photograph")
        ] == [(walked, unit, f"{walked}:{unit}") for walked in rounds for unit in homes]
        # What the company did names what stands before it in the file.
        photographs = {line["key"]: line for line in folder.of("photograph")}
        opened: list[str] = []
        for line in folder.lines:
            if line["type"] == "finding":
                unit = photographs[line["photograph"]]["unit"]
                assert line["key"] == f"{line['photograph']}:{line['kind']}"
                assert line["violation"] == f"{unit}:{line['kind']}:1"
                assert line["kind"] in KINDS
                opened.append(line["violation"])
            elif line["type"] == "notice":
                assert line["violation"] in opened
                assert line["key"] == f"{line['violation']}:notice:{line['number']}"
            elif line["type"] == "closing":
                assert line["violation"] in opened
                assert line["key"] == f"{line['violation']}:closing"
                assert line["reason"] == "cured"
                assert line["photograph"] in photographs
    # The counts the small file of seed 1 holds, which the loader's tests
    # and the demo's rest on.
    small = folders[0]
    assert {kind: len(small.of(kind)) for kind in NAMES} == SMALL_LINES, "seed 1 small"
    assert len(small.lines) == 243


def test_rule_lines_cite_the_sections_of_the_three_rules(
    folders: list[Folder], full: Folder
) -> None:
    """protects=a finding of the made-up company rests on the section
    that is its rule, in the association's own wording, and no owner is
    held to a lawn the association keeps;
    fails_when=a rule line cites another document or section than the one
    on parking, on trash or on the landscaping of a lot, the cited
    section's heading or text in documents.jsonl is not that rule's, an
    association whose documents hold the section lacks its line, a lawn
    line stands where the association maintains the lots or is missing
    where the owner does, a pickup weekday is not Monday to Friday for
    trash containers or is set for another kind, an amendment replaces a
    cited section, or the full file does not hold 135 rule lines, 50, 50
    and 35;
    no_claim=the texts are the templates' as they are written today,
    written out here; seeds 1, 3 and 5 small, seed 1 full.
    """
    for folder in folders:
        facts = {line["association"]: line["facts"] for line in folder.facts}
        amendments = [line for line in folder.documents if line["amends"] is not None]
        for entry in folder.associations:
            key = entry["key"]
            keeps = facts[key][LAWN_FACT]["value"]
            assert keeps in ("owner", "association"), key
            for kind, (document_kind, number, heading, texts) in CITED.items():
                document = folder.document(f"{key}:{document_kind}")
                assert (document["association"], document["kind"]) == (
                    key,
                    document_kind,
                )
                sections = [
                    section
                    for section in document["sections"]
                    if section["heading"] == heading
                ]
                line = folder.rule(key, kind)
                if kind == LAWN and keeps != "owner":
                    # The association keeps the lots, and says so: no line.
                    assert line is None, key
                    assert [section["body"] for section in sections] in (
                        [],
                        *(
                            [wording.format(ASSOCIATION_KEEPS)]
                            for wording in LANDSCAPING
                        ),
                    )
                    continue
                if not sections:
                    assert line is None, (key, kind)
                    continue
                assert line is not None, (key, kind)
                assert line["document"] == document["key"] == f"{key}:{document_kind}"
                cited_document, section = folder.cited(line)
                assert cited_document is document
                assert [section] == sections
                assert (section["number"], section["heading"]) == (number, heading)
                assert line["section"] == number
                assert section["body"] in texts, (key, kind)
                if kind == TRASH:
                    assert type(line["pickup_weekday"]) is int
                    assert 0 <= line["pickup_weekday"] <= 4
                else:
                    assert line["pickup_weekday"] is None
                # No amendment stands in the cited section's place, so a
                # letter quotes the document's own words.
                assert not [
                    amendment["key"]
                    for amendment in amendments
                    if amendment["amends"] == document["key"]
                    and any(
                        section["number"] == number for section in amendment["sections"]
                    )
                ], (key, kind)
        # The walked association has all three.
        assert all(folder.rule(WALKED, kind) is not None for kind in KINDS)

    # At full scale: 135, 50 for vehicles, 50 for trash containers and 35
    # for the lawn, of fifty associations.
    assert len(full.associations) == 50
    assert Counter(line["kind"] for line in full.of("rule")) == {
        VEHICLES: 50,
        TRASH: 50,
        LAWN: 35,
    }
    assert len(full.of("rule")) == 135
    # Both wordings of the two rules, and all five pickup weekdays, are
    # among them.
    assert {full.cited(line)[1]["body"] for line in full.of("rule")} >= {
        *PARKING,
        *TRASH_TEXTS,
    }
    assert {line["pickup_weekday"] for line in full.of("rule")} == {
        None,
        0,
        1,
        2,
        3,
        4,
    }
    # The walked association's own wordings, as the spec states them: the
    # second on trash, the first on parking, and the owner keeps the lot.
    walked = full.in_force()
    assert walked[TRASH].text == TRASH_TEXTS[1]
    assert walked[VEHICLES].text == PARKING[0]
    assert OWNER_KEEPS in walked[LAWN].text


# --- The days ----------------------------------------------------------------------------


def test_a_round_is_walked_on_no_pickup_day_and_no_day_before_one(
    folders: list[Folder],
) -> None:
    """protects=no picture of the file is taken on a day when a wording
    lets the containers stand out, so that what a picture shows of them
    is a breach or nothing;
    fails_when=a round of the file, `round_day` for one of the five
    pickup weekdays, or a round of a file built for each of the five, is
    another day than the first from 2025-02-10 and from 2025-03-10 on
    that is neither the pickup weekday nor the day before it, by a
    calendar; or the module's own day gives another weekday, another day
    after it or another year, month or day than the calendar does;
    no_claim=the calendar is `datetime`'s; the days of 2025 and 2026. The
    four worlds collect on a Wednesday or a Friday, so that only a
    stand-in for the stream shows a round moved off a Monday.
    """
    for start in STARTS:
        assert datetime.date.fromisoformat(start).weekday() == 0
    for pickup, days in WALKED_ON.items():
        for start, stated in zip(STARTS, days, strict=True):
            by_calendar = first_free_day(start, pickup)
            assert by_calendar.isoformat() == stated
            assert by_calendar.weekday() not in (pickup, (pickup + 6) % 7)
            found = round_day(start, pickup)
            assert found.text == stated, (start, pickup)
            assert found.weekday() == by_calendar.weekday()
    # The module's day against the calendar's, for two years of days.
    first = datetime.date(2025, 1, 1)
    for offset in range(730):
        day = first + datetime.timedelta(days=offset)
        own = inspections.Day(day.isoformat())
        assert own.weekday() == day.weekday(), day
        assert (own.year, own.month, own.day) == (day.year, day.month, day.day)
        assert own.after(17).text == (day + datetime.timedelta(days=17)).isoformat()

    for folder in folders:
        trash = folder.rule(WALKED, TRASH)
        assert trash is not None
        pickup = trash["pickup_weekday"]
        walked = folder.of("round")
        assert [line["association"] for line in walked] == [WALKED, WALKED]
        assert [line["walked_on"] for line in walked] == [
            first_free_day(start, pickup).isoformat() for start in STARTS
        ], folder.label
        assert [line["walked_on"] for line in walked] == list(WALKED_ON[pickup])
        for number in (1, 2):
            assert folder.day(number).weekday() != pickup
            assert (folder.day(number) + ONE_DAY).weekday() != pickup

    # The four worlds collect on a Wednesday or a Friday, so their rounds
    # are the two Mondays. A stand-in for the stream gives the walked
    # association each of the five weekdays in turn: the file's rounds are
    # then the days written out above.
    small = folders[0]
    for pickup, days in WALKED_ON.items():
        built = build(
            small.world, small.documents, small.facts, Stream(pickup), drawn=False
        )
        assert set(built.pickups) == {pickup}
        assert [
            line["walked_on"] for line in built.lines if line["type"] == "round"
        ] == list(days), pickup


# --- The two rounds ----------------------------------------------------------------------


def test_the_two_rounds_show_what_the_spec_counts(folders: list[Folder]) -> None:
    """protects=the demo shows what the spec says it shows, and the
    second piece's agent is given the pictures whose right reading the
    spec counts;
    fails_when=round 1 does not show 14 conditions on 12 homes, 5 a
    lawn, 4 containers and 3 a vehicle with 2 of the twelve showing a
    second condition of another kind; or round 2 does not leave 6 of them
    as they were on six homes and 8 gone, both of each of the two homes
    that had two and the one of four others, with 3 new ones, one of each
    kind, on homes that were clean, 2 homes clean in both rounds covered
    and 1 with the number of another home of the association;
    no_claim=what a scene shows is read from its values and not from its
    picture; seeds 1, 3 and 5 small, seed 1 full.
    """
    for folder in folders:
        homes = [unit["key"] for unit in folder.homes]
        assert all(unit["association"] == WALKED for unit in folder.homes)
        seen = left(folder)

        # Round 1: 14 conditions on 12 homes.
        assert len(seen.first) == 14, folder.label
        per_home = Counter(unit for unit, _ in seen.first)
        assert len(per_home) == 12
        doubles = sorted(unit for unit, count in per_home.items() if count == 2)
        assert len(doubles) == 2
        assert sorted(per_home.values()) == [1] * 10 + [2] * 2
        # 5 a lawn, 4 containers and 3 a vehicle, where each of the two
        # homes with two counts by one of its kinds.
        singles = Counter(kind for unit, kind in seen.first if unit not in doubles)
        ways = [
            singles + Counter(chosen)
            for chosen in itertools.product(
                *(
                    [kind for unit, kind in seen.first if unit == home]
                    for home in doubles
                )
            )
        ]
        assert {LAWN: 5, TRASH: 4, VEHICLES: 3} in ways, (folder.label, ways)
        # Nothing of round 1 is covered, and every plate is the home's own.
        numbers = {
            unit["key"]: digits_of(unit["street"]) for unit in folder.units_of(WALKED)
        }
        for unit in homes:
            scene = folder.photograph(1, unit)["scene"]
            assert scene["covered"] is False
            assert scene["number"] == numbers[unit]

        # Round 2: 8 of the 14 are gone, 6 are as they were.
        assert len(seen.gone) == 8 and len(seen.still) == 6
        assert sorted([*seen.gone, *seen.still]) == sorted(seen.first)
        assert sorted(unit for unit, _ in seen.gone) == sorted(
            [
                *doubles,
                *doubles,
                *(unit for unit, _ in seen.gone if unit not in doubles),
            ]
        )
        gone_alone = [unit for unit, _ in seen.gone if unit not in doubles]
        assert len(gone_alone) == len(set(gone_alone)) == 4
        still_homes = [unit for unit, _ in seen.still]
        assert len(set(still_homes)) == 6
        for unit in still_homes:
            # A home's one condition, the same thing in the same place.
            assert folder.shows(2, unit) == folder.shows(1, unit)
            assert len(folder.shows(1, unit)) == 1
        for unit in {unit for unit, _ in seen.gone}:
            assert folder.shows(2, unit) == {}
        # 3 new ones, one of each kind, on three homes that were clean.
        assert sorted(kind for _, kind in seen.new) == sorted(KINDS)
        assert len({unit for unit, _ in seen.new}) == 3
        # And nothing else: 9 conditions on nine homes.
        second = [
            (unit, kind)
            for unit in homes
            for kind in KINDS
            if kind in folder.shows(2, unit)
        ]
        assert sorted(second) == sorted([*seen.still, *seen.new])
        # Of the 85 homes clean in both rounds, 2 are covered and 1 shows
        # another home's number.
        assert len(seen.clean) == 100 - 12 - 3
        covered = [
            unit for unit in homes if folder.photograph(2, unit)["scene"]["covered"]
        ]
        assert len(covered) == 2 and set(covered) <= set(seen.clean)
        others = [
            unit
            for unit in homes
            if folder.photograph(2, unit)["scene"]["number"] != numbers[unit]
        ]
        assert len(others) == 1 and others[0] in seen.clean
        assert others[0] not in covered
        shown_number = folder.photograph(2, others[0])["scene"]["number"]
        # Another home of the association has it, and it is another whole
        # number than the home's own.
        assert shown_number in [
            number for unit, number in numbers.items() if unit != others[0]
        ]
        assert int(shown_number) != int(numbers[others[0]])


def test_every_scene_is_its_homes_and_every_picture_its_scenes(
    folders: list[Folder],
) -> None:
    """protects=two pictures of a home show one home under its own
    number, and the bytes a load stores are the ones the file names: a
    drawing of the scene, and no photograph of a real place;
    fails_when=a scene is not of drawing 1, by day and with no sign, holds
    a value outside a scene's ten, shows another number than the digits
    the home's street begins with, but for the one of round 2; a home's
    house or garden differs between the rounds; a car stands on the
    driveway of fewer than 35 or more than 65 in a hundred of the clean
    homes' pictures; or a line's SHA-256 or byte count is not that of
    `draw` of its scene, a PNG of 800 by 600 pixels of at most 60,000
    bytes;
    no_claim=every picture is drawn again here, 800 of them, by the same
    code, which world/tests/test_pictures.py holds; seeds 1, 3 and 5
    small, seed 1 full.
    """
    for folder in folders:
        numbers = {
            unit["key"]: digits_of(unit["street"]) for unit in folder.units_of(WALKED)
        }
        clean = with_car = other_number = 0
        for home in folder.homes:
            unit = home["key"]
            assert house_number(home["street"]) == numbers[unit]
            scenes = [folder.photograph(number, unit)["scene"] for number in (1, 2)]
            # One home: the same house and the same garden in both rounds.
            assert scenes[0]["house"] == scenes[1]["house"], unit
            assert scenes[0]["garden"] == scenes[1]["garden"], unit
            for number, scene in zip((1, 2), scenes, strict=True):
                assert set(scene) == SCENE_NAMES
                assert (scene["drawing"], scene["light"], scene["sign"]) == (
                    1,
                    "day",
                    "",
                )
                assert type(scene["covered"]) is bool
                if scene["number"] != numbers[unit]:
                    assert number == 2
                    other_number += 1
                if not shown(scene):
                    clean += 1
                    with_car += scene["vehicles"] == ["car_on_driveway"]
                    assert scene["vehicles"] in ([], ["car_on_driveway"])
                # The scene is the one the module reads from the line, and
                # one this drawing draws.
                drawn_scene = scene_from(scene)
                assert scene_of(scene) == drawn_scene
                assert scene_json(drawn_scene) == scene
                pictures.check(drawn_scene)
                # The picture the line names is the drawing of its scene:
                # what `draw` gives, and what is drawn anew here, past
                # what `draw` remembers.
                line = folder.photograph(number, unit)
                picture = pictures.encode(
                    pictures.canvas(drawn_scene), pictures.colours(drawn_scene)
                )
                assert pictures.draw(drawn_scene) == picture, line["key"]
                assert line["sha256"] == sha256(picture), line["key"]
                assert line["byte_count"] == len(picture), line["key"]
                assert 0 < len(picture) <= 60_000
                assert picture[:8] == b"\x89PNG\r\n\x1a\n"
                assert picture[12:16] == b"IHDR"
                assert int.from_bytes(picture[16:20], "big") == 800
                assert int.from_bytes(picture[20:24], "big") == 600
        assert other_number == 1, folder.label
        # 88 clean homes in round 1 and 91 in round 2.
        assert clean == 88 + 91
        assert 35 * clean <= 100 * with_car <= 65 * clean, (folder.label, with_car)


# A scene of each drawing and the line that holds it, written out here.
# The scene of drawing 2 holds the same ten values, and its own three.
SCENE_1 = pictures.Scene(
    drawing=1,
    number="0616",
    house=(1, 2, 3),
    light="dusk",
    lawn="overgrown",
    containers="at_curb",
    vehicles=("car_on_driveway", "boat"),
    covered=True,
    sign="YARD SALE",
    garden=2,
)
LINE_1: Json = {
    "drawing": 1,
    "number": "0616",
    "house": [1, 2, 3],
    "light": "dusk",
    "lawn": "overgrown",
    "containers": "at_curb",
    "vehicles": ["car_on_driveway", "boat"],
    "covered": True,
    "sign": "YARD SALE",
    "garden": 2,
}
SCENE_2 = pictures.Scene(
    drawing=2,
    number="0616",
    house=(1, 2, 3),
    light="dusk",
    lawn="overgrown",
    containers="at_curb",
    vehicles=("car_on_driveway", "boat"),
    covered=True,
    sign="YARD SALE",
    garden=2,
    paving="weeds",
    siding="mildew",
    mailbox="leaning",
)
LINE_2: Json = {
    **LINE_1,
    "drawing": 2,
    "paving": "weeds",
    "siding": "mildew",
    "mailbox": "leaning",
}
LATER_NAMES = ("paving", "siding", "mailbox")


def test_a_scene_of_drawing_1_is_written_with_its_ten_values() -> None:
    """protects=a scene of drawing 1 is written as it always was, with
    its ten values and no other (criterion 7 of
    docs/specs/m4-7-3-three-more-kinds.md): the pins of
    `inspections.jsonl` and of the first golden file rest on those lines;
    fails_when=`scene_json` of a scene of drawing 1 holds a name of
    drawing 2, lacks one of the ten, writes them in another order, or
    dumps to another line than the one written out here;
    no_claim=one scene; every scene of the world's first file is held by
    the test above and by that file's hash.
    """
    held = scene_json(SCENE_1)
    assert held == LINE_1
    assert list(held) == list(LINE_1)
    assert set(held) == SCENE_NAMES and len(held) == 10
    assert not set(held) & set(LATER_NAMES)
    assert dump_line(held) == (
        '{"containers":"at_curb","covered":true,"drawing":1,"garden":2,'
        '"house":[1,2,3],"lawn":"overgrown","light":"dusk","number":"0616",'
        '"sign":"YARD SALE","vehicles":["car_on_driveway","boat"]}\n'
    )


def test_a_scene_of_drawing_2_is_written_with_its_thirteen_values() -> None:
    """protects=a scene of drawing 2 is written with every value it
    holds, the three of drawing 2 after the ten, so that the world's
    second file says what each picture shows;
    fails_when=`scene_json` of a scene of drawing 2 lacks `paving`,
    `siding` or `mailbox`, holds another name than the thirteen, writes
    another value than the scene's, or writes the three before the ten;
    no_claim=one scene, and each choice of the three once.
    """
    held = scene_json(SCENE_2)
    assert held == LINE_2
    assert list(held) == [*LINE_1, *LATER_NAMES]
    assert set(held) == SCENE_NAMES_2 and len(held) == 13
    for paving, siding, mailbox in (
        ("clear", "clean", "upright"),
        ("weeds", "clean", "down"),
        ("clear", "mildew", "leaning"),
    ):
        other = pictures.Scene(
            drawing=2,
            number="12",
            house=(0, 0, 0),
            light="day",
            lawn="kept",
            containers="none",
            vehicles=(),
            covered=False,
            sign="",
            garden=0,
            paving=paving,
            siding=siding,
            mailbox=mailbox,
        )
        written = scene_json(other)
        assert (written["paving"], written["siding"], written["mailbox"]) == (
            paving,
            siding,
            mailbox,
        )
        assert scene_of(written) == other


def test_a_line_is_read_by_the_drawing_it_names() -> None:
    """protects=a line's scene is read whole: ten values from a line of
    drawing 1 and thirteen from a line of drawing 2, so that no picture is
    drawn from a default nobody wrote;
    fails_when=`scene_of` gives another scene than the one written out
    here for a line of either drawing, or the test's own reading of the
    line differs; it takes a line of drawing 1 that holds `paving`,
    `siding` or `mailbox`, even at what drawing 1 draws; it takes a line
    of drawing 2 that lacks one of the three, or a line of either drawing
    that lacks one of the ten; or it raises anything but KeyError, which
    the loaders and the eval catch;
    no_claim=two lines; whether a scene is one its drawing draws is
    `pictures.check`'s.
    """
    assert scene_of(LINE_1) == SCENE_1 == scene_from(LINE_1)
    assert scene_of(LINE_2) == SCENE_2 == scene_from(LINE_2)
    assert scene_of(scene_json(SCENE_1)) == SCENE_1
    assert scene_of(scene_json(SCENE_2)) == SCENE_2
    for name, plain in zip(LATER_NAMES, ("clear", "clean", "none"), strict=True):
        for value in (plain, LINE_2[name]):
            with pytest.raises(KeyError) as raised:
                scene_of({**LINE_1, name: value})
            assert name in str(raised.value)
        lacking = {key: value for key, value in LINE_2.items() if key != name}
        with pytest.raises(KeyError) as raised:
            scene_of(lacking)
        assert name in str(raised.value)
    for line in (LINE_1, LINE_2):
        for name in LINE_1:
            lacking = {key: value for key, value in line.items() if key != name}
            with pytest.raises(KeyError):
                scene_of(lacking)


def test_every_condition_drawn_is_one_the_wordings_name(
    folders: list[Folder], full: Folder
) -> None:
    """protects=nothing is drawn that the association's own texts do not
    settle: every condition of the file is a breach of the wording
    `assoc-001` has, on the day of its round, and every clean picture
    breaks nothing;
    fails_when=`breaches` gives no answer for a photograph, or another
    answer than the kinds its scene shows; the kinds a picture of round 1
    breaks are not exactly the kinds the company's findings of that
    picture name; a finding of round 2 names a kind its picture does not
    break; a car stands across a walk under the first wording on parking;
    or bins stand beside a garage under the first wording on trash;
    no_claim=`breaches` is the world's own reading of its own texts,
    which world/tests/test_sightings.py holds to scenes written out; the
    rules are read here from documents.jsonl; seeds 1, 3 and 5 small,
    seed 1 full.
    """
    for folder in folders:
        rules = folder.in_force()
        assert sorted(rules) == sorted(KINDS)
        assert rules[TRASH].text in TRASH_TEXTS and rules[VEHICLES].text in PARKING
        found: dict[str, list[str]] = {}
        for line in folder.of("finding"):
            found.setdefault(line["photograph"], []).append(line["kind"])
        broken = {1: 0, 2: 0}
        for number in (1, 2):
            day = folder.day(number)
            for home in folder.homes:
                line = folder.photograph(number, home["key"])
                scene = line["scene"]
                answer = breaches(scene_from(scene), rules, day)
                assert answer is not None, line["key"]
                assert answer == tuple(kind for kind in KINDS if kind in shown(scene))
                broken[number] += len(answer)
                recorded = tuple(
                    kind for kind in KINDS if kind in found.get(line["key"], [])
                )
                if number == 1:
                    # The company recorded every condition of round 1.
                    assert recorded == answer, line["key"]
                else:
                    # And of round 2 nothing that is not there.
                    assert set(recorded) <= set(answer), line["key"]
                # What the texts do not settle is never drawn.
                if rules[VEHICLES].text == PARKING[0]:
                    assert "car_across_walk" not in scene["vehicles"]
                if rules[TRASH].text == TRASH_TEXTS[0]:
                    assert scene["containers"] != "beside_garage"
        # The spec's numbers: 14 in round 1, and 6 still there with 3 new
        # ones in round 2.
        assert broken == {1: 14, 2: 6 + 3}, folder.label

    # At full scale the walked association's second wording on trash
    # forbids bins beside the garage, and they are drawn there.
    containers = Counter(line["scene"]["containers"] for line in full.of("photograph"))
    assert containers["beside_garage"] > 0 and containers["at_curb"] > 0


# --- What the made-up company did ---------------------------------------------------------


def test_the_company_found_wrote_and_closed_what_the_spec_counts(
    folders: list[Folder], full: Folder
) -> None:
    """protects=after a load `assoc-001` holds what the spec says: 16
    findings, 14 violations, 15 notices and 2 closings, 12 violations open
    with a notice each and none waiting for one, and round 2 left with
    what a visitor and the second piece's agent are to find;
    fails_when=round 1 has another finding than one for each of its 14
    conditions, by label and then by kind; a first notice is missing for
    one of the 14 violations, or is not dated two days after round 1 with
    fourteen days; round 2 has other findings than 2 on homes whose
    condition is still there, another second notice than one for one of
    those 2, dated two days after round 2 with fourteen days, or other
    closings than 2, as put right, of homes whose one condition is gone,
    each naming the home's photograph of round 2; the full file has not
    370 lines; or round 2 does not leave 4 conditions still there that
    nobody recorded, 3 new ones and 6 violations whose condition is gone
    and that are not closed;
    no_claim=the file alone: the loader's tests hold what a load makes of
    it; seeds 1, 3 and 5 small, seed 1 full.
    """
    for folder in folders:
        seen = left(folder)
        order = [unit["key"] for unit in folder.homes]
        photographs = {line["key"]: line for line in folder.of("photograph")}
        findings = folder.of("finding")
        notices = folder.of("notice")
        closings = folder.of("closing")
        by_round: dict[int, list[Json]] = {1: [], 2: []}
        for line in findings:
            photograph = photographs[line["photograph"]]
            number = int(photograph["round"].rsplit(":", 1)[1])
            by_round[number].append(line)
        days = {number: folder.day(number) for number in (1, 2)}

        # Round 1: a finding for each of the 14 conditions, by label and
        # then by kind, each opening a violation of its own.
        assert [
            (photographs[line["photograph"]]["unit"], line["kind"])
            for line in by_round[1]
        ] == seen.first
        assert seen.first == sorted(
            seen.first, key=lambda pair: (order.index(pair[0]), KINDS.index(pair[1]))
        )
        violations = [line["violation"] for line in by_round[1]]
        assert len(set(violations)) == 14
        # A first notice for each, in the same order, two days after the
        # round, with fourteen days.
        firsts = [line for line in notices if line["number"] == 1]
        assert [line["violation"] for line in firsts] == violations
        for line in firsts:
            assert line["notice_date"] == (days[1] + NOTICE_AFTER).isoformat()
            assert (
                line["cure_by"] == (days[1] + NOTICE_AFTER + TO_PUT_RIGHT).isoformat()
            )

        # Round 2: a finding on 2 of the six homes whose condition is
        # still there, added to the violation round 1 opened.
        again = [
            (photographs[line["photograph"]]["unit"], line["kind"])
            for line in by_round[2]
        ]
        assert len(again) == 2 and len({unit for unit, _ in again}) == 2
        assert set(again) <= set(seen.still)
        assert again == sorted(again, key=lambda pair: order.index(pair[0]))
        assert all(line["violation"] in violations for line in by_round[2])
        # A second notice for one of those 2, two days after round 2.
        (second,) = [line for line in notices if line["number"] != 1]
        assert second["number"] == 2
        assert second["violation"] in [line["violation"] for line in by_round[2]]
        assert second["notice_date"] == (days[2] + NOTICE_AFTER).isoformat()
        assert second["cure_by"] == (days[2] + NOTICE_AFTER + TO_PUT_RIGHT).isoformat()
        # It stands after both findings of round 2, so that the load makes
        # it once both are recorded.
        assert folder.lines.index(second) > max(
            folder.lines.index(line) for line in by_round[2]
        )
        # Closings as put right for 2 of the four homes whose one
        # condition is gone, each naming the home's photograph of round 2.
        doubles = [
            unit
            for unit, count in Counter(unit for unit, _ in seen.first).items()
            if count == 2
        ]
        gone_alone = [(unit, kind) for unit, kind in seen.gone if unit not in doubles]
        assert len(gone_alone) == 4
        closed = []
        for line in closings:
            unit, kind, count = line["violation"].rsplit(":", 2)
            assert (unit, kind) in gone_alone and count == "1"
            assert line["reason"] == "cured"
            assert line["photograph"] == f"{WALKED}:round:2:{unit}"
            closed.append((unit, kind))
        assert len(set(closed)) == 2
        assert closed == sorted(closed, key=lambda pair: order.index(pair[0]))

        # So: 16 findings, 14 violations, 15 notices and 2 closings; 12
        # violations open, each with a notice, and none waiting for one.
        assert (len(findings), len(notices), len(closings)) == (16, 15, 2)
        assert len({line["violation"] for line in findings}) == 14
        open_violations = [
            violation
            for violation in violations
            if violation not in [line["violation"] for line in closings]
        ]
        assert len(open_violations) == 12
        assert set(open_violations) <= {line["violation"] for line in notices}
        # What round 2 leaves: 4 still there that nobody recorded, 3 new
        # ones, and 6 violations whose condition is gone and that are not
        # closed.
        assert len(seen.unrecorded) == 4
        assert len(seen.new) == 3
        assert len(seen.gone_open) == 6
        assert not set(seen.gone_open) & set(closed)

    # At full scale a load carries out 370 commands: 135, 2, 200, 16, 15
    # and 2.
    assert [len(full.of(kind)) for kind in NAMES] == [135, 2, 200, 16, 15, 2]
    assert len(full.lines) == 370


def test_each_notices_digest_is_of_the_letter_the_worlds_files_give(
    folders: list[Folder],
) -> None:
    """protects=the check after a load holds a stored letter to what the
    world said: the company's and the association's names, the home, what
    was seen on which day and the rule's own section;
    fails_when=a notice's `letter_sha256` is not the SHA-256 of
    `notice_letter` for the company's name, the association's name, city
    and postal code, the home's label and street, the violation's
    sightings so far in file order, and the title, number, heading and
    text of the section its kind's rule line cites in documents.jsonl; or
    such a letter names a person of the world, or says "must", "shall",
    "fine", "hearing" or "law" outside the rule's own words and the names;
    no_claim=`notice_letter` writes the letter here as it does for the
    command, and inspections/tests/test_letter.py holds it to the spec's
    text; that the stored letter has this digest is the loader's test;
    seeds 1, 3 and 5 small, seed 1 full.
    """
    for folder in folders:
        company = folder.world["company"]["name"]
        association = folder.association(WALKED)
        quoted = {}
        for kind in KINDS:
            rule = folder.rule(WALKED, kind)
            assert rule is not None
            document, section = folder.cited(rule)
            quoted[kind] = Quoted(
                title=document["title"],
                number=section["number"],
                heading=section["heading"],
                body=section["body"],
            )
        persons = [person["full_name"] for person in folder.world["persons"]]
        assert len(persons) > 100
        photographs = {line["key"]: line for line in folder.of("photograph")}
        sightings: dict[str, list[Seen]] = {}
        letters = []
        for line in folder.lines:
            if line["type"] == "finding":
                walked = photographs[line["photograph"]]["round"]
                day = folder.day(int(walked.rsplit(":", 1)[1]))
                sightings.setdefault(line["violation"], []).append(
                    Seen(day, line["observation"])
                )
            if line["type"] != "notice":
                continue
            unit_key, kind, _ = line["violation"].rsplit(":", 2)
            unit = folder.unit(unit_key)
            letter = notice_letter(
                company=company,
                association=association["name"],
                home=Home(
                    label=unit["label"],
                    street=unit["street"],
                    city=association["city"],
                    postal_code=association["postal_code"],
                ),
                number=line["number"],
                kind=kind,
                notice_date=datetime.date.fromisoformat(line["notice_date"]),
                cure_by=datetime.date.fromisoformat(line["cure_by"]),
                sightings=sightings[line["violation"]],
                rule=quoted[kind],
            )
            assert line["letter_sha256"] == sha256(letter.encode("utf-8")), line["key"]
            assert len(sightings[line["violation"]]) == line["number"]
            assert letter.count("It was seen again on") == line["number"] - 1
            letters.append(letter)
        assert len(letters) == 15, folder.label
        for letter in letters:
            assert 1 <= len(letter) <= 40_000
            assert not [name for name in persons if name in letter]
            paragraphs = letter.split("\n\n")
            assert len(paragraphs) == 9
            # Its own words: the day, which notice, what was seen, and the
            # two closing paragraphs without the company's name.
            own = [
                paragraphs[1],
                paragraphs[3],
                paragraphs[4],
                paragraphs[7],
                paragraphs[8].replace(company, ""),
            ]
            assert not NOT_SAID.search(" ".join(own)), letter
    # The check sees what it looks for, and passes a lawn.
    assert NOT_SAID.search("A fine of fifty dollars") and NOT_SAID.search("By Law")
    assert not NOT_SAID.search("The front lawn is refined.")


def test_every_observation_says_what_is_seen_and_no_more(
    folders: list[Folder],
) -> None:
    """protects=what the made-up company wrote of a home says what is
    seen and where, as a person would write it down, and states no rule,
    no consequence and no name;
    fails_when=a finding's observation is not one of the texts of the
    condition its photograph shows of that kind; a condition has fewer
    than four texts, or texts of two conditions are alike; or a text is
    empty or over 300 characters, is not one sentence, holds a digit, a
    capital after its first word, which a name would have, the full name
    of a person of the world, or the word "must", "shall", "fine",
    "hearing" or "law", or does not name the thing its condition is;
    no_claim=the texts are read for their form and for a word of their
    condition, and not for whether they read well; a text is judged a
    sentence by its one full stop at its end, and to hold no name by its
    capitals: a name written small would pass.
    """
    assert sorted(OBSERVATIONS) == sorted(CONDITIONS)
    every = [text for texts in OBSERVATIONS.values() for text in texts]
    assert len(set(every)) == len(every)
    names = {
        person["full_name"] for folder in folders for person in folder.world["persons"]
    }
    assert len(names) > 1_000
    for condition, texts in OBSERVATIONS.items():
        assert len(texts) >= 4, condition
        for text in texts:
            assert 1 <= len(text) <= 300
            assert text == text.strip() and "\n" not in text and "  " not in text
            # One sentence.
            assert text.endswith(".") and text.count(".") == 1
            assert not re.search(r"[!?;:]", text), text
            assert not re.search(r"[0-9]", text), text
            assert not NOT_SAID.search(text), text
            first, *rest = text.split()
            assert first in FIRST_WORDS, text
            assert all(word == word.lower() for word in rest), text
            assert not [name for name in names if name in text]
            words = re.findall(r"[a-z]+", text.lower())
            for one_of in CONDITIONS[condition]:
                assert set(one_of) & set(words), (condition, text)
        # A boat stands on a trailer: no text of a trailer alone says boat.
    assert not [text for text in OBSERVATIONS["trailer"] if "boat" in text.lower()]

    for folder in folders:
        photographs = {line["key"]: line for line in folder.of("photograph")}
        for line in folder.of("finding"):
            condition = shown(photographs[line["photograph"]]["scene"])[line["kind"]]
            assert line["observation"] in OBSERVATIONS[condition], line["key"]


# --- The draws ---------------------------------------------------------------------------


class Stream(random.Random):
    """Stands in for the stream: it records the bound of every draw and
    answers a number of its own choosing below it."""

    def __init__(self, answer: int = 0) -> None:
        super().__init__(0)
        self.bounds: list[int] = []
        self.answer = answer

    def randrange(self, start: int, stop: int | None = None, step: int = 1) -> int:
        assert stop is None and step == 1, "a draw is randrange with one bound"
        self.bounds.append(start)
        return self.answer % start


def shuffled(picks: list[int]) -> list[int]:
    """The hundred places after the shuffle: from the last place down to
    the second, each changes places with the one its draw picked."""
    order = list(range(HOMES))
    for place, other in zip(range(HOMES - 1, 0, -1), picks, strict=True):
        order[place], order[other] = order[other], order[place]
    return order


def draws_of(world: Json) -> tuple[list[int], list[list[int]], list[int]]:
    """Every association's draw, every home's nine and the shuffled order,
    from a stream seeded with the seed and the offset."""
    stream = random.Random(world["seed"] + SEED_OFFSET)
    pickups = [stream.randrange(PICKUP_BOUND) for _ in world["associations"]]
    homes = [[stream.randrange(bound) for bound in HOME_BOUNDS] for _ in range(HOMES)]
    picks = [stream.randrange(bound) for bound in SHUFFLE_BOUNDS]
    return pickups, homes, shuffled(picks)


def test_draw_order(folders: list[Folder], full: Folder) -> None:
    """protects=nothing that is added later moves a draw: the draws are
    taken in the order the module's docstring states, each whatever its
    result is used for;
    fails_when=the stream is asked for another number of draws than one
    for each association, nine for each of the hundred homes and one for
    each place of the shuffle from the last down to the second, in that
    order and with those bounds, whatever the draws give; the module's
    own stream is not `random.Random(seed + 8,000,003)`; a pickup weekday
    is not its association's draw; a home's house, garden, car or
    observation is not its own draw's; or the homes that show something
    are not those at the first eighteen places of the shuffled order;
    no_claim=a stub stands in for the stream; which place shows what is
    held by the counts of the tests above and not place by place.
    """
    assert [bound for _, bound in inspections.HOME_DRAWS] == HOME_BOUNDS
    assert [name for name, _ in inspections.HOME_DRAWS] == [
        "shape",
        "wall",
        "roof",
        "garden",
        "car_round_1",
        "car_round_2",
        "observation_round_1",
        "second_observation_round_1",
        "observation_round_2",
    ]
    assert SHUFFLE_BOUNDS[0] == 100 and SHUFFLE_BOUNDS[-1] == 2
    for folder in (folders[0], full):
        count = len(folder.associations)
        for answer in (0, 1, 3, 7, 999_999):
            stream = Stream(answer)
            built = build(
                folder.world, folder.documents, folder.facts, stream, drawn=False
            )
            assert stream.bounds == (
                [PICKUP_BOUND] * count + HOME_BOUNDS * HOMES + SHUFFLE_BOUNDS
            ), (folder.label, answer)
            assert built.pickups == [answer % PICKUP_BOUND] * count
            assert built.draws == [[answer % bound for bound in HOME_BOUNDS]] * HOMES
            assert built.order == shuffled([answer % bound for bound in SHUFFLE_BOUNDS])
            # The numbers the spec states hold whatever the draws give.
            assert Counter(line["type"] for line in built.lines) == {
                "rule": len(folder.of("rule")),
                "round": 2,
                "photograph": 200,
                "finding": 16,
                "notice": 15,
                "closing": 2,
            }

    for folder in folders:
        # The module's own stream is the seed and the offset, and nothing
        # else is drawn.
        pickups, draws, order = draws_of(folder.world)
        built = build(folder.world, folder.documents, folder.facts, drawn=False)
        assert (built.pickups, built.draws, built.order) == (pickups, draws, order)
        assert built.lines == without_pictures(folder.lines)
        # An association's pickup weekday is its own draw, in key order.
        for entry, pickup in zip(folder.associations, pickups, strict=True):
            line = folder.rule(entry["key"], TRASH)
            assert line is not None and line["pickup_weekday"] == pickup
        # A home's house, its garden and, where it is clean, its car are
        # its own draws.
        seen = left(folder)
        homes = [unit["key"] for unit in folder.homes]
        for unit, drawn in zip(homes, draws, strict=True):
            for number in (1, 2):
                scene = folder.photograph(number, unit)["scene"]
                assert scene["house"] == drawn[:3]
                assert scene["garden"] == drawn[3]
                if not shown(scene):
                    assert (scene["vehicles"] == ["car_on_driveway"]) == (
                        drawn[3 + number] == 1
                    )
        # An observation is the text its home's draw picks among its
        # condition's four: the first of a home's two draws for round 1
        # for its first kind, the second for its second, and the third
        # draw for round 2.
        photographs = {line["key"]: line for line in folder.of("photograph")}
        for line in folder.of("finding"):
            photograph = photographs[line["photograph"]]
            number = int(photograph["round"].rsplit(":", 1)[1])
            conditions = shown(photograph["scene"])
            place = [kind for kind in KINDS if kind in conditions].index(line["kind"])
            drawn = draws[homes.index(photograph["unit"])]
            pick = drawn[6 + place] if number == 1 else drawn[8]
            texts = OBSERVATIONS[conditions[line["kind"]]]
            assert line["observation"] == texts[pick % len(texts)], line["key"]
        # The twelve homes of round 1 are those at the first twelve places
        # of the shuffled order, and the six after them are the three with
        # something new, the two covered and the one with another number.
        assert {unit for unit, _ in seen.first} == {homes[at] for at in order[:12]}
        marked = {unit for unit, _ in seen.new} | {
            unit
            for unit in homes
            if folder.photograph(2, unit)["scene"]["covered"]
            or folder.photograph(2, unit)["scene"]["number"]
            != folder.photograph(1, unit)["scene"]["number"]
        }
        assert marked == {homes[at] for at in order[12:18]}


SOURCE = Path(inspections.__file__).read_text()
TREE = ast.parse(SOURCE)
# The modules of the application the world's file is worked out with:
# plain Python, each of which imports nothing but the standard library and
# the kinds.
PLAIN_MODULES = ("inspections.house_number", "inspections.kinds", "inspections.letter")
STANDARD = {"collections", "dataclasses", "hashlib", "re", "typing", "uuid"}


def imports_of(tree: ast.AST) -> list[str]:
    """Every module a syntax tree imports, or imports from."""
    modules = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0 and node.module is not None
            modules.append(node.module)
    return modules


def test_the_module_keeps_the_worlds_rules() -> None:
    """protects=the file is the same on every machine and on every day,
    and the world's code can be run with no database: the pinned hash
    rests on both;
    fails_when=the module draws with anything but `randrange`, builds a
    set, imports `time` or `datetime`, has a second stream or draws from
    another name than its one stream, or imports Django, a model or more
    of the application than the house number, the kinds and the letter,
    which are plain Python;
    no_claim=checked on the syntax tree, so that the words of a comment
    cannot trip the check.
    """
    assert world_rule_faults(TREE) == []
    drawn_from = [
        ast.unparse(node.func.value)
        for node in ast.walk(TREE)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "randrange"
    ]
    # An association's draw, a home's draws, and the shuffle's.
    assert drawn_from == ["rng", "rng", "rng"]
    streams = [
        ast.unparse(node)
        for node in ast.walk(TREE)
        if isinstance(node, ast.Call) and ast.unparse(node.func) == "random.Random"
    ]
    assert streams == ["random.Random(world['seed'] + params.INSPECTIONS_SEED_OFFSET)"]

    modules = imports_of(TREE)
    assert sorted(module for module in modules if module.startswith("world")) == [
        "world",
        "world.documents",
        "world.generator",
        "world.sightings",
    ]
    assert sorted(
        module for module in modules if module.startswith("inspections")
    ) == sorted(PLAIN_MODULES)
    assert sorted(
        module
        for module in modules
        if module.split(".")[0] not in ("world", "inspections")
    ) == ["dataclasses", "hashlib", "json", "pathlib", "random", "typing"]
    for name in PLAIN_MODULES:
        path = SERVER_DIR / (name.replace(".", "/") + ".py")
        for module in imports_of(ast.parse(path.read_text())):
            plain = module == "inspections.kinds" or module.split(".")[0] in STANDARD
            assert plain, (name, module)
    # The check sees what the module must not do.
    assert world_rule_faults(ast.parse("value = rng.random()\n")) != []
    assert world_rule_faults(ast.parse("value = random.random()\n")) != []
    assert world_rule_faults(ast.parse("import datetime\n")) != []


# --- A world that cannot be walked ----------------------------------------------------------


def test_a_world_that_cannot_be_walked_is_refused_and_nothing_is_written(
    folders: list[Folder], tmp_path_factory: pytest.TempPathFactory
) -> None:
    """protects=a file is written only for a world the spec's numbers can
    hold in: a hundred homes in `assoc-001` and a rule line of each of the
    three kinds there, so that no demo is loaded with half of its rounds;
    fails_when=`build_inspections` exits 0, or `write_inspections` or
    `build` raises nothing, or a file is written, changed or removed, for
    a world whose `assoc-001` has 99 homes or is that of seed 2, whose
    rules lack the section on parking or the one on trash, or whose
    declaration lacks the section on a lot's landscaping or lays it on the
    association, or where a file it reads is missing; or a world of
    exactly a hundred homes is refused;
    no_claim=each world is made from the files of seed 1 at the small
    scale, changed in one place; seed 2 is as the generator writes it.
    """
    small = folders[0]

    def folder_with(
        label: str,
        world: Json | None = None,
        documents: list[Json] | None = None,
        facts: list[Json] | None = None,
    ) -> Path:
        path = tmp_path_factory.mktemp(label)
        (path / WORLD_FILE).write_text(
            dump_line(small.world if world is None else world), encoding="ascii"
        )
        for name, lines in (
            (DOCUMENTS_FILE, small.documents if documents is None else documents),
            (FACTS_FILE, small.facts if facts is None else facts),
        ):
            (path / name).write_text(
                "".join(dump_line(line) for line in lines), encoding="ascii"
            )
        return path

    def refused(path: Path, naming: str) -> None:
        before = {entry.name: entry.read_bytes() for entry in sorted(path.iterdir())}
        ran = run("build_inspections", path)
        assert ran.exit_code == 1, ran.output
        assert naming in ran.output and ran.output.count("\n") == 0, ran.output
        with pytest.raises(InspectionsError) as error:
            write_inspections(path)
        assert naming in error.value.reason
        after = {entry.name: entry.read_bytes() for entry in sorted(path.iterdir())}
        assert after == before, path

    def with_homes(count: int) -> Json:
        kept = [unit["key"] for unit in small.units_of(WALKED)[:count]]
        return {
            **small.world,
            "units": [
                unit
                for unit in small.world["units"]
                if unit["association"] != WALKED or unit["key"] in kept
            ],
        }

    def without_section(document: str, number: str) -> list[Json]:
        changed = [
            {
                **line,
                "sections": [
                    section
                    for section in line["sections"]
                    if line["key"] != document or section["number"] != number
                ],
            }
            for line in small.documents
        ]
        assert changed != small.documents
        return changed

    assert len(small.units_of(WALKED)) == 110

    # Ninety-nine homes are too few, and a hundred are enough.
    path = folder_with("homes-99", world=with_homes(99))
    refused(path, f"{WALKED} has 99 homes, and a round is of its first 100")
    assert not (path / INSPECTIONS_FILE).exists()
    with pytest.raises(InspectionsError, match="99 homes"):
        build(with_homes(99), small.documents, small.facts, drawn=False)
    path = folder_with("homes-100", world=with_homes(100))
    ran = run("build_inspections", path)
    assert ran.exit_code == 0, ran.output
    assert len((path / INSPECTIONS_FILE).read_bytes().splitlines()) == 243
    # Seed 2 at the small scale, as the generator writes it.
    path = tmp_path_factory.mktemp("seed-2")
    write_world(path, 2, "small")
    write_documents(path)
    homes = sum(
        1
        for unit in json.loads((path / WORLD_FILE).read_bytes())["units"]
        if unit["association"] == WALKED
    )
    assert 0 < homes < 100
    refused(path, f"{WALKED} has {homes} homes, and a round is of its first 100")
    assert not (path / INSPECTIONS_FILE).exists()

    # A rule line of one of the three kinds is lacking: the section is not
    # in the documents, or the lot is the association's to keep. A file
    # and a report that were there stay as they were.
    association_keeps = [
        {
            **line,
            "facts": {
                **line["facts"],
                LAWN_FACT: {**line["facts"][LAWN_FACT], "value": "association"},
            },
        }
        if line["association"] == WALKED
        else line
        for line in small.facts
    ]
    assert association_keeps != small.facts
    no_rules = [line for line in small.documents if line["key"] != f"{WALKED}:rules"]
    assert len(no_rules) == len(small.documents) - 1
    for label, documents, facts, lacking in (
        ("no-parking", without_section(f"{WALKED}:rules", "2"), None, VEHICLES),
        ("no-trash", without_section(f"{WALKED}:rules", "3"), None, TRASH),
        ("no-landscaping", without_section(f"{WALKED}:declaration", "5.8"), None, LAWN),
        ("association-keeps", None, association_keeps, LAWN),
        ("no-rules", no_rules, None, f"{TRASH}, {VEHICLES}"),
    ):
        path = folder_with(label, documents=documents, facts=facts)
        (path / INSPECTIONS_FILE).write_text("stale\n")
        (path / REPORT_FILE).write_text("{}")
        refused(path, f"{WALKED} has no rule line for {lacking}:")
        assert (path / INSPECTIONS_FILE).read_text() == "stale\n"
        assert (path / REPORT_FILE).read_text() == "{}"
        with pytest.raises(InspectionsError, match="no rule line for"):
            build(
                small.world,
                small.documents if documents is None else documents,
                small.facts if facts is None else facts,
                drawn=False,
            )
    # The section gone from another association's rules is no refusal:
    # that association has no line of the kind, and the file is written.
    path = folder_with(
        "other-association", documents=without_section("assoc-002:rules", "2")
    )
    assert run("build_inspections", path).exit_code == 0
    kinds = [
        line["kind"]
        for line in read_folder("other", path).of("rule")
        if line["association"] == "assoc-002"
    ]
    assert kinds == [TRASH, LAWN]

    # A file it reads is missing: one line names it, and nothing is
    # written.
    for missing, said in (
        (WORLD_FILE, "run generate_world first"),
        (DOCUMENTS_FILE, "run build_documents first"),
        (FACTS_FILE, "run build_documents first"),
    ):
        path = folder_with(f"missing-{missing}")
        (path / missing).unlink()
        refused(path, f"{path / missing} does not exist; {said}")
        assert not (path / INSPECTIONS_FILE).exists()


# --- With and without pictures ---------------------------------------------------------------


def test_with_no_picture_asked_for_none_is_drawn(
    folders: list[Folder], full: Folder, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=a load and a check hold a file to the world's files
    without drawing a picture, so that a second load draws nothing;
    fails_when=`build` with `drawn` false calls `pictures.draw`, or with
    it true calls it another number of times than once for each of the
    200 photographs; or the lines without pictures are not
    `without_pictures` of the lines with them, which leaves out a
    photograph's SHA-256 and byte count and nothing else;
    no_claim=the calls are counted by a stand-in that draws as the module
    does; seed 1 small and full.
    """
    draws = Draws(monkeypatch)
    for folder in (folders[0], full):
        draws.clear()
        bare = build(folder.world, folder.documents, folder.facts, drawn=False)
        _, from_folder = build_from(folder.path, drawn=False)
        assert draws.callers == []
        whole = build(folder.world, folder.documents, folder.facts)
        assert draws.callers == [BUILDER] * 200
        assert whole.lines == folder.lines
        assert bare.lines == from_folder.lines == without_pictures(whole.lines)
        for without, line in zip(bare.lines, whole.lines, strict=True):
            if line["type"] == "photograph":
                assert set(line) - set(without) == {"sha256", "byte_count"}
                assert without == {
                    name: value
                    for name, value in line.items()
                    if name not in ("sha256", "byte_count")
                }
            else:
                assert without == line
        # `without_pictures` changes no line it is given.
        assert whole.lines == folder.lines


# --- The pin -----------------------------------------------------------------------------


def test_build_inspections_checks_the_pinned_hash(
    folders: list[Folder],
    full: Folder,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """protects=the file for seed 1 at full scale is the one that was
    pinned once the founder had agreed to the drawings: a hosted copy
    that holds its pictures is loaded again only from that file;
    fails_when=the file's hash, or the code's pinned hash, is another
    than the one written out here; `build_inspections` does not say that
    the file is the pinned one, exits 0 for that world with a file that
    differs by one byte or with a pinned hash that differs by one
    character, exits 1 for another world, leaves a report in the folder,
    prints a line of the file, or writes something with no world.json;
    no_claim=the hash says the file is the same, not that it is right:
    the other tests of this file say that.
    """
    assert inspections.INSPECTIONS_SHA256 == PINNED
    assert (inspections.PINNED_SEED, inspections.PINNED_SCALE) == (1, "full")
    assert (full.world["seed"], full.world["scale"]) == (1, "full")
    before = (full.path / INSPECTIONS_FILE).read_bytes()
    assert sha256(before) == PINNED

    folder = copy_of(full, tmp_path / "full")
    (folder / REPORT_FILE).write_text("{}")
    ran = run("build_inspections", folder)
    assert ran.exit_code == 0, ran.output
    assert "the file is the pinned one" in ran.output
    assert (
        "370 lines: 135 rule lines, 50 for vehicles, 50 for trash containers "
        "and 35 for the lawn, 2 rounds, 200 photographs, 16 findings, 15 "
        "notices and 2 closings"
    ) in ran.output
    assert f"sha256 {PINNED}" in ran.output
    assert not (folder / REPORT_FILE).exists()
    # No line of the file is printed.
    assert "unit-0" not in ran.output and '"type"' not in ran.output
    assert (folder / INSPECTIONS_FILE).read_bytes() == before

    # A file that differs by one byte is not the pinned one.
    real = inspections.lines_text

    def one_byte_off(lines: list[Json]) -> str:
        text = real(lines)
        at = text.index("kept")
        return text[:at] + "K" + text[at + 1 :]

    with monkeypatch.context() as patch:
        patch.setattr(inspections, "lines_text", one_byte_off)
        ran = run("build_inspections", folder)
        assert ran.exit_code == 1, ran.output
        assert "does not hold the pinned file" in ran.output
        assert PINNED in ran.output
        changed = (folder / INSPECTIONS_FILE).read_bytes()
        assert len(changed) == len(before)
        differing = [
            place
            for place, (one, was) in enumerate(zip(changed, before, strict=True))
            if one != was
        ]
        assert len(differing) == 1
    # Neither is the file under a pinned hash that differs by one
    # character; another world is not held to the hash, whatever it is.
    other = copy_of(folders[0], tmp_path / "small")
    with monkeypatch.context() as patch:
        patch.setattr(inspections, "INSPECTIONS_SHA256", PINNED[:-1] + "7")
        assert PINNED[-1] != "7"
        ran = run("build_inspections", folder)
        assert ran.exit_code == 1
        assert "does not hold the pinned file" in ran.output
        (other / REPORT_FILE).write_text("{}")
        ran = run("build_inspections", other)
        assert ran.exit_code == 0, ran.output
        assert "no hash is pinned for this seed and scale" in ran.output
        assert (
            "243 lines: 8 rule lines, 3 for vehicles, 3 for trash containers "
            "and 2 for the lawn, 2 rounds, 200 photographs, 16 findings, 15 "
            "notices and 2 closings"
        ) in ran.output
        assert not (other / REPORT_FILE).exists()
    ran = run("build_inspections", folder)
    assert ran.exit_code == 0, ran.output
    assert (folder / INSPECTIONS_FILE).read_bytes() == before

    # With no world.json it exits 1 with one line that names it, and
    # writes nothing.
    empty = tmp_path / "empty"
    empty.mkdir()
    (empty / REPORT_FILE).write_text("{}")
    ran = run("build_inspections", empty)
    assert ran.exit_code == 1
    assert ran.output.count("\n") == 0 and str(empty / WORLD_FILE) in ran.output
    assert file_names(empty) == [REPORT_FILE]
