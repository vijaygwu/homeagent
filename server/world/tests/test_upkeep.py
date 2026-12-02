"""The world's second files ("The world's second files" and criteria 7
and 9 of docs/specs/m4-7-3-three-more-kinds.md): the two files
`world/upkeep.py` writes beside a world, from world.json, documents.jsonl,
document-facts.jsonl and inspections.jsonl.

No test here needs a database. The numbers the spec states, the wordings,
what each place of the round shows, the day the round is walked on and
what the stream gives are worked out again in this file and in
`upkeeping.py`, from the spec, the world's files, a calendar and a stream
seeded as the spec says, and not by the module.
"""

import ast
import datetime
import hashlib
import json
import os
import random
import re
import shutil
import subprocess
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import pytest

from inspections.house_number import house_number
from inspections.kinds import RULE_KINDS
from world import documents, inspection_cases, inspections, params, pictures, upkeep
from world.documents import DOCUMENTS_FILE, FACTS_FILE, write_documents
from world.generator import EVENTS_FILE, WORLD_FILE, dump_line, write_world
from world.inspection_cases import GOLDEN_FILE, write_golden
from world.inspections import (
    INSPECTIONS_FILE,
    scene_json,
    scene_of,
    without_pictures,
    write_inspections,
)
from world.sightings import breaches, unsettled
from world.tests.conftest import Written
from world.tests.inspecting import (
    HOMES,
    LAWN,
    NAMES,
    SCENE_NAMES_2,
    TRASH,
    WALKED,
    Draws,
    Json,
    scene_from,
    shown,
)
from world.tests.loading import run
from world.tests.test_documents import world_rule_faults
from world.tests.upkeeping import (
    COVERED_PLACE,
    DOCUMENT_NAMES,
    LOT_FACT,
    MAILBOX,
    MILDEW,
    NEW_KINDS,
    ROUND_FROM,
    ROUND_HOMES,
    ROUND_KEY,
    SECTION_NAMES,
    STANDARDS,
    WALLS_FACT,
    WEEDS,
    Upkept,
    planned,
    read_lines,
    read_upkept,
)
from world.upkeep import (
    DOCUMENTS_2_FILE,
    DOCUMENTS_2_REPORT_FILE,
    INSPECTIONS_2_FILE,
    INSPECTIONS_2_REPORT_FILE,
    UpkeepError,
    build,
    build_from,
    write_upkeep,
)

SERVER_DIR = Path(__file__).resolve().parents[2]
TREE = ast.parse(Path(upkeep.__file__).read_text())

# The twelfth stream's offset, and the eleven streams before it: the
# world's own, which has none, and the ten offsets of the others.
SEED_OFFSET = 11_000_003
OLDER_OFFSETS = [
    0,
    1_000_003,
    2_000_003,
    3_000_003,
    4_000_003,
    5_000_003,
    6_000_003,
    7_000_003,
    8_000_003,
    9_000_003,
    10_000_003,
]
# The small worlds whose first file can be written: `assoc-001` of the
# seeds 2 and 4 has fewer than a hundred homes. In each of the three it
# has more than a hundred, and its owners keep their lots.
SMALL_SEEDS = (1, 3, 5)
# The four files the second files are worked out from.
READ = (WORLD_FILE, DOCUMENTS_FILE, FACTS_FILE, INSPECTIONS_FILE)

# The bound of each of an association's three draws, of each of a home's
# four draws in order, and of a place's draw for the car on its driveway.
WORDING_BOUND = 3
HOME_BOUNDS = [4, 6, 4, 4]
CAR_BOUND = 2

# For each of the five pickup weekdays, the first day from 2025-05-12, a
# Monday, on that is neither the pickup weekday nor the day before it.
WALKED_ON = {
    0: "2025-05-13",
    1: "2025-05-14",
    2: "2025-05-12",
    3: "2025-05-12",
    4: "2025-05-12",
}
ONE_DAY = datetime.timedelta(days=1)
EFFECTIVE = "2025-05-01"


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


def file_names(folder: Path) -> list[str]:
    return sorted(path.name for path in folder.iterdir())


def contents(folder: Path) -> dict[str, bytes]:
    """The bytes of every file of a folder, by name."""
    return {path.name: path.read_bytes() for path in sorted(folder.iterdir())}


def written_in(label: str, path: Path) -> Upkept:
    """The second files written into a folder that holds the earlier
    ones, with the bytes the folder held before."""
    before = contents(path)
    write_upkeep(path)
    return read_upkept(label, path, before)


@pytest.fixture(scope="session")
def folders(
    tmp_path_factory: pytest.TempPathFactory, full_world: Written, small_world: Written
) -> list[Upkept]:
    """Seeds 1, 3 and 5 at small scale and seed 1 at full scale, each in a
    folder of its own with the files `write_documents` and
    `write_inspections` wrote, at full scale the first golden file too,
    and then the two files `write_upkeep` wrote. The last is the full one.
    No test writes into these folders: one that writes takes a copy."""
    made = []
    for seed in SMALL_SEEDS:
        path = tmp_path_factory.mktemp(f"upkeep-small-{seed}")
        if seed == 1:
            shutil.copy(small_world.folder / WORLD_FILE, path / WORLD_FILE)
        else:
            write_world(path, seed, "small")
        write_documents(path)
        write_inspections(path)
        made.append(written_in(f"seed {seed} small", path))
    path = tmp_path_factory.mktemp("upkeep-full")
    shutil.copy(full_world.folder / WORLD_FILE, path / WORLD_FILE)
    write_documents(path)
    write_inspections(path)
    write_golden(path)
    made.append(written_in("seed 1 full", path))
    return made


@pytest.fixture(scope="session")
def small(folders: list[Upkept]) -> Upkept:
    """Seed 1 at small scale."""
    return folders[0]


@pytest.fixture(scope="session")
def full(folders: list[Upkept]) -> Upkept:
    """Seed 1 at full scale."""
    return folders[-1]


def copy_of(folder: Upkept, target: Path) -> Path:
    """A folder of its own with the four files the second files are worked
    out from, and nothing else."""
    target.mkdir()
    for name in READ:
        shutil.copy(folder.path / name, target / name)
    return target


def built_again(
    folder: Upkept,
    world: Json | None = None,
    inspection_lines: list[Json] | None = None,
    rng: random.Random | None = None,
) -> upkeep.Built:
    """The second files of a folder's world, worked out again without a
    picture, from the lines the folder's files hold but for what a test
    hands in: another world, other lines of the first file, or a stand-in
    for the stream."""
    return build(
        folder.world if world is None else world,
        folder.first.documents,
        folder.first.facts,
        folder.first.lines if inspection_lines is None else inspection_lines,
        rng,
        drawn=False,
    )


# --- The stream, worked out again -------------------------------------------------------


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
    """The places after the shuffle: from the last place down to the
    second, each changes places with the one its draw picked."""
    order = list(range(len(picks) + 1))
    for place, other in zip(range(len(picks), 0, -1), picks, strict=True):
        order[place], order[other] = order[other], order[place]
    return order


def draws_of(
    world: Json, homes: int
) -> tuple[list[list[int]], list[list[int]], list[int], list[int]]:
    """Every association's three draws, every home's four, the shuffled
    order and every place's draw for its car, from a stream seeded with
    the seed and the offset."""
    stream = random.Random(world["seed"] + SEED_OFFSET)
    wordings = [
        [stream.randrange(WORDING_BOUND) for _ in NEW_KINDS]
        for _ in world["associations"]
    ]
    drawn = [[stream.randrange(bound) for bound in HOME_BOUNDS] for _ in range(homes)]
    picks = [stream.randrange(bound) for bound in range(homes, 1, -1)]
    cars = [stream.randrange(CAR_BOUND) for _ in range(homes)]
    return wordings, drawn, shuffled(picks), cars


def stream_bounds(associations: int, homes: int) -> list[int]:
    """The bound of every draw, in the order the draws are taken."""
    return (
        [WORDING_BOUND] * 3 * associations
        + HOME_BOUNDS * homes
        + list(range(homes, 1, -1))
        + [CAR_BOUND] * homes
    )


@dataclass(frozen=True)
class Shows:
    """What a round shows, as the spec's table of numbers counts it."""

    photographs: int
    # The homes that show one condition at least.
    with_a_condition: int
    # The conditions by kind.
    conditions: dict[str, int]
    covered: int
    clean_and_in_view: int


def counted(lines: list[Json]) -> Shows:
    """What a round's photographs show, counted from their scenes."""
    scenes = [line["scene"] for line in lines if line["type"] == "photograph"]
    return Shows(
        photographs=len(scenes),
        with_a_condition=sum(1 for scene in scenes if shown(scene)),
        conditions=dict(Counter(kind for scene in scenes for kind in shown(scene))),
        covered=sum(1 for scene in scenes if scene["covered"]),
        clean_and_in_view=sum(
            1 for scene in scenes if not shown(scene) and not scene["covered"]
        ),
    )


def by_plan(homes: int, walls: bool) -> Shows:
    """What a round of so many homes shows, counted from the spec's
    table."""
    places = range(1, homes + 1)
    shows = [planned(place, walls) for place in places]
    return Shows(
        photographs=homes,
        with_a_condition=sum(1 for held in shows if held),
        conditions=dict(Counter(kind for held in shows for kind in held)),
        covered=sum(1 for place in places if place == COVERED_PLACE),
        clean_and_in_view=sum(
            1
            for place, held in zip(places, shows, strict=True)
            if not held and place != COVERED_PLACE
        ),
    )


# What the spec's table of numbers states, written out: at full scale,
# with a rule on walls, and on the small world, with none.
FULL_SHOWS = Shows(
    photographs=50,
    with_a_condition=11,
    conditions={WEEDS: 3, MILDEW: 4, MAILBOX: 4, LAWN: 1},
    covered=1,
    clean_and_in_view=38,
)
SMALL_SHOWS = Shows(
    photographs=10,
    with_a_condition=6,
    conditions={WEEDS: 2, MAILBOX: 3, LAWN: 1},
    covered=1,
    clean_and_in_view=3,
)


# --- The earlier files stay, and the two are the same on every machine ----------------


def test_writing_the_second_files_changes_no_earlier_file(
    folders: list[Upkept], full: Upkept, tmp_path: Path
) -> None:
    """protects=a later file of the world is a file of its own: the four
    earlier files of the world, and world.json, are what they were once
    the second files are written (criterion 7), so that a step of the demo
    loads what it loaded;
    fails_when=writing the second files changes a byte of world.json,
    documents.jsonl, document-facts.jsonl, inspections.jsonl or
    inspection-golden.jsonl, or of the events where a folder holds them,
    removes one, or adds another file than its two; at full scale one of
    the four is not the one the code pins it to; or one of the four,
    written again by its own writer into a folder that holds the second
    files, with six kinds in `RULE_KINDS`, is another file than it was,
    or that writing changes a second file;
    no_claim=world.json has no pin in the code and is held to its bytes;
    the first golden file cannot be written for a small world, so a small
    folder holds no golden file; that `write_golden_2` leaves the earlier
    files alone is held with the second golden file's tests; seeds 1, 3
    and 5 small, seed 1 full.
    """
    for folder in folders:
        earlier = list(READ)
        if folder is full:
            earlier.append(GOLDEN_FILE)
        elif folder.world["seed"] != 1:
            # The generator wrote this world here, with its events.
            earlier.append(EVENTS_FILE)
        assert sorted(folder.before) == sorted(earlier), folder.label
        after = contents(folder.path)
        assert sorted(after) == sorted(
            [*earlier, DOCUMENTS_2_FILE, INSPECTIONS_2_FILE]
        ), folder.label
        for name in earlier:
            assert after[name] == folder.before[name], (folder.label, name)

    # At full scale the four are the pinned ones, before and after.
    pins = {
        DOCUMENTS_FILE: documents.DOCUMENTS_SHA256,
        FACTS_FILE: documents.FACTS_SHA256,
        INSPECTIONS_FILE: inspections.INSPECTIONS_SHA256,
        GOLDEN_FILE: inspection_cases.GOLDEN_SHA256,
    }
    assert (full.world["seed"], full.world["scale"]) == (1, "full")
    for name, pinned in pins.items():
        assert sha256(full.before[name]) == pinned, name
        assert sha256((full.path / name).read_bytes()) == pinned, name

    # Written again beside the second files, each of the four is the
    # pinned one still, and the second files are as they were.
    assert len(RULE_KINDS) == 6
    again = tmp_path / "again"
    shutil.copytree(full.path, again)
    before = contents(again)
    write_documents(again)
    write_inspections(again)
    write_golden(again)
    assert contents(again) == before
    for name, pinned in pins.items():
        assert sha256((again / name).read_bytes()) == pinned, name


def built_in_a_new_process(folder: Path, hash_seed: str) -> tuple[bytes, bytes]:
    """Run build_upkeep in a new interpreter under one PYTHONHASHSEED, on
    the pinned world, and return the two files it wrote."""
    done = subprocess.run(
        [sys.executable, "manage.py", "build_upkeep", "--dir", str(folder)],
        cwd=SERVER_DIR,
        env={**os.environ, "PYTHONHASHSEED": hash_seed},
        check=True,
        stdout=subprocess.PIPE,
        text=True,
    )
    assert "both files are the pinned ones" in done.stdout, done.stdout
    return (
        (folder / DOCUMENTS_2_FILE).read_bytes(),
        (folder / INSPECTIONS_2_FILE).read_bytes(),
    )


def test_the_second_files_are_deterministic(
    folders: list[Upkept], small: Upkept, full: Upkept, tmp_path: Path
) -> None:
    """protects=the same world gives the same two files, on every machine
    and in every process, so that their hashes can be pinned and a second
    load is a replay;
    fails_when=a byte of either file differs between two runs, between
    two folders of one world or in a new process under either of two hash
    seeds, another seed gives the same files, a line is not one canonical
    JSON object, the summary names another path, hash or count than the
    files hold, or writing them leaves a report of an earlier load or
    touches a file that is not theirs;
    no_claim=seeds 1, 3 and 5 small, seed 1 full; one image and one
    Python. That the hashes of the files of seed 1 at full scale are the
    code's two pins is another test's.
    """
    for folder in folders:
        again = copy_of(folder, tmp_path / folder.label.replace(" ", "-"))
        (again / "notes.txt").write_text("keep")
        (again / DOCUMENTS_2_REPORT_FILE).write_text("{}")
        (again / INSPECTIONS_2_REPORT_FILE).write_text("{}")
        summary = write_upkeep(again)
        # Only the two files are added, and the two reports are gone:
        # they spoke of files that are gone.
        assert file_names(again) == sorted(
            [*READ, "notes.txt", DOCUMENTS_2_FILE, INSPECTIONS_2_FILE]
        )
        for name in READ:
            assert (again / name).read_bytes() == folder.before[name], name
        assert (again / "notes.txt").read_text() == "keep"
        # The same world in another folder gives the same bytes.
        for name, lines in (
            (DOCUMENTS_2_FILE, folder.standards),
            (INSPECTIONS_2_FILE, folder.lines),
        ):
            content = (again / name).read_bytes()
            assert content == (folder.path / name).read_bytes(), (folder.label, name)
            # The file is ASCII, one JSON object a line, keys sorted.
            text = content.decode("ascii")
            assert text.endswith("\n") and "\r" not in text
            assert len(text.splitlines()) == len(lines)
            for line in text.splitlines():
                assert line == json.dumps(
                    json.loads(line), sort_keys=True, separators=(",", ":")
                )
        assert summary.documents_path == again / DOCUMENTS_2_FILE
        assert summary.inspections_path == again / INSPECTIONS_2_FILE
        assert summary.documents_sha256 == sha256(
            (again / DOCUMENTS_2_FILE).read_bytes()
        )
        assert summary.inspections_sha256 == sha256(
            (again / INSPECTIONS_2_FILE).read_bytes()
        )
        assert summary.documents == len(folder.standards)
        assert summary.with_walls == sum(
            1 for line in folder.standards if len(line["sections"]) == 3
        )
        assert summary.lines == len(folder.lines)
        assert summary.counts == tuple(
            len(folder.of(kind)) for kind in ("rule", "round", "photograph")
        )
        assert summary.rules_by_kind == tuple(
            sum(1 for line in folder.of("rule") if line["kind"] == kind)
            for kind in NEW_KINDS
        )
        assert summary.walked_on == folder.walked["walked_on"]
        assert summary.is_pinned_world == (folder is full)

    # Another seed gives other files: another world, and the same world's
    # files under another seed, which moves the stream and nothing else.
    for name in (DOCUMENTS_2_FILE, INSPECTIONS_2_FILE):
        held = [(folder.path / name).read_bytes() for folder in folders]
        assert len(set(held)) == len(folders), name
    other_seed = built_again(full, world={**full.world, "seed": 2})
    assert other_seed.documents != full.standards
    assert other_seed.lines != without_pictures(full.lines)
    assert len(other_seed.documents) == len(full.standards)
    assert len(other_seed.lines) == len(full.lines)

    # A new process, under two hash seeds, writes the same two files, and
    # says that they are the pinned ones.
    first = built_in_a_new_process(copy_of(full, tmp_path / "hash-seed-1"), "1")
    second = built_in_a_new_process(copy_of(full, tmp_path / "hash-seed-2"), "2")
    assert first == second
    assert first == (
        (full.path / DOCUMENTS_2_FILE).read_bytes(),
        (full.path / INSPECTIONS_2_FILE).read_bytes(),
    )


def test_the_new_parameter_is_the_specified_one() -> None:
    """protects=the second files' stream is seeded with the seed and an
    offset of its own, 11,000,003, the twelfth, the next free one of its
    form, so that no draw of the eleven older streams moves, and the
    offset stands above the eighth's, whose test holds that one to the
    last line of the parameters;
    fails_when=the offset is another or one another stream uses, the
    offsets under it are not the ten older streams', it is named twice in
    the parameters, stands under `VENDOR_RECORDS_SEED_OFFSET` or over the
    eleventh's in the file, the vendors' offset is not the file's last
    line, or the module seeds its stream with anything else;
    no_claim=the offsets above it are held by their own streams' tests.
    """
    assert params.UPKEEP_SEED_OFFSET == 11_000_003 == SEED_OFFSET
    others = {
        name: value
        for name, value in vars(params).items()
        if name.endswith("_SEED_OFFSET") and name != "UPKEEP_SEED_OFFSET"
    }
    assert SEED_OFFSET not in others.values()
    under = sorted(value for value in others.values() if value < SEED_OFFSET)
    assert under == OLDER_OFFSETS[1:]
    # The twelfth stream: eleven before it, the world's own among them.
    assert len({*OLDER_OFFSETS, SEED_OFFSET}) == 12
    assert SEED_OFFSET == max(OLDER_OFFSETS) + 1_000_000
    lines = (SERVER_DIR / "world" / "params.py").read_text().splitlines()
    assert lines.count("UPKEEP_SEED_OFFSET = 11_000_003") == 1
    assert len([line for line in lines if "UPKEEP_SEED_OFFSET = " in line]) == 1
    twelfth = lines.index("UPKEEP_SEED_OFFSET = 11_000_003")
    eleventh = lines.index("OWNER_MAIL_SEED_OFFSET = 10_000_003")
    eighth = lines.index("VENDOR_RECORDS_SEED_OFFSET = 7_000_003")
    assert eleventh < twelfth < eighth == len(lines) - 1
    streams = [
        ast.unparse(node)
        for node in ast.walk(TREE)
        if isinstance(node, ast.Call) and ast.unparse(node.func) == "random.Random"
    ]
    assert streams == ["random.Random(world['seed'] + params.UPKEEP_SEED_OFFSET)"]


# --- The standards of upkeep ---------------------------------------------------------


def sections_by_facts(folder: Upkept, key: str, drawn: list[int]) -> list[Json]:
    """The sections an association's two facts and its three draws give
    its standards, numbered from 1: walks and driveways, outside walls
    only where the owner keeps them, and mailboxes."""
    kinds = [
        kind for kind in NEW_KINDS if kind != MILDEW or folder.keeps(key, WALLS_FACT)
    ]
    return [
        {
            "number": str(number),
            "heading": STANDARDS[kind][0],
            "body": STANDARDS[kind][2][drawn[NEW_KINDS.index(kind)]],
        }
        for number, kind in enumerate(kinds, start=1)
    ]


def test_the_standards_are_written_where_the_owners_keep_their_lots(
    folders: list[Upkept], small: Upkept, full: Upkept
) -> None:
    """protects=an association's standards of upkeep are a document as
    the first file holds one, under a title and a key of their own, with
    the sections its two facts give, so that one loader records both
    files and a rule on walls stands only where the owners keep the walls;
    fails_when=a line of documents-2.jsonl holds another name than a line
    of documents.jsonl holds, or a section another than a section there;
    an association whose owners keep their lots lacks its document, or
    one whose association keeps them has one; the documents are not in key
    order; a key is not `<association>:upkeep`, the kind not `rules`, the
    title not "Standards for the Upkeep of Homes of" and the name, the
    effective day not 2025-05-01, or the document amends something; the
    sections are not "Walks and Driveways", "Outside Walls" only where the
    owner keeps the walls, and "Mailboxes", numbered from 1; a section's
    body is not the wording of its template that the association's own
    draw gives; a title or a key is one of documents.jsonl; the full file
    does not hold 35 documents, 25 of three sections and 10 of two, or
    the small one 2; or a wording holds a figure;
    no_claim=the wordings are the spec's nine, written out in
    `upkeeping.py`; the draws are worked out here from a stream seeded as
    the spec says; seeds 1, 3 and 5 small, seed 1 full.
    """
    for folder in folders:
        first = folder.first
        wordings, _, _, _ = draws_of(folder.world, len(folder.homes))
        expected = []
        for entry, drawn in zip(first.associations, wordings, strict=True):
            key = entry["key"]
            document = folder.standard(key)
            if not folder.keeps(key, LOT_FACT):
                assert document is None, key
                continue
            assert document is not None, key
            assert set(document) == DOCUMENT_NAMES, key
            for section in document["sections"]:
                assert set(section) == SECTION_NAMES, key
            assert document == {
                "key": f"{key}:upkeep",
                "association": key,
                "kind": "rules",
                "title": f"Standards for the Upkeep of Homes of {entry['name']}",
                "effective_date": EFFECTIVE,
                "amends": None,
                "sections": sections_by_facts(folder, key, drawn),
            }, key
            assert len(document["sections"]) == (
                3 if folder.keeps(key, WALLS_FACT) else 2
            )
            assert 1 <= len(document["title"]) <= 200
            expected.append(document)
        assert folder.standards == expected, folder.label
        # A line holds what a line of the first file holds, and neither a
        # key nor a title an association holds there.
        for line in first.documents:
            assert set(line) == DOCUMENT_NAMES
            assert all(set(section) == SECTION_NAMES for section in line["sections"])
        earlier_keys = [line["key"] for line in first.documents]
        earlier_titles = [
            (line["association"], line["title"]) for line in first.documents
        ]
        for line in folder.standards:
            assert line["key"] not in earlier_keys
            assert (line["association"], line["title"]) not in earlier_titles
        keys = [line["key"] for line in folder.standards]
        assert len(set(keys)) == len(keys)

    # At full scale: 35 of the fifty associations, 25 of them with the
    # section on walls, the 25 among the 35, and the walked one among the
    # 25.
    assert len(full.first.associations) == 50
    keep_lots = [
        entry["key"]
        for entry in full.first.associations
        if full.keeps(entry["key"], LOT_FACT)
    ]
    keep_walls = [
        entry["key"]
        for entry in full.first.associations
        if full.keeps(entry["key"], WALLS_FACT)
    ]
    assert (len(keep_lots), len(keep_walls)) == (35, 25)
    assert set(keep_walls) <= set(keep_lots)
    assert len(full.standards) == 35
    assert Counter(len(line["sections"]) for line in full.standards) == {3: 25, 2: 10}
    assert WALKED in keep_walls
    # Each of the nine wordings is among them.
    bodies = {
        section["body"] for line in full.standards for section in line["sections"]
    }
    assert bodies == {text for _, _, texts in STANDARDS.values() for text in texts}
    assert len(bodies) == 9
    # On the small world: two documents, the walked association's with
    # two sections, since its association keeps the walls.
    assert len(small.standards) == 2
    assert sorted(len(line["sections"]) for line in small.standards) == [2, 3]
    walked = small.standard(WALKED)
    assert walked is not None
    assert [section["heading"] for section in walked["sections"]] == [
        "Walks and Driveways",
        "Mailboxes",
    ]
    assert not small.keeps(WALKED, WALLS_FACT) and small.keeps(WALKED, LOT_FACT)
    # A wording holds no figure, no placeholder and nothing but ASCII.
    for _, _, texts in STANDARDS.values():
        for text in texts:
            assert text.isascii() and not re.search(r"[0-9{}]", text), text


def test_a_template_that_is_not_three_plain_wordings_is_refused(
    small: Upkept, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """protects=a section of the standards is always one of three plain
    wordings, so that an association's draw always finds its wording and
    no section holds a placeholder nobody filled: a template that lost a
    line, gained one or holds a placeholder stops the build, and nothing
    is written;
    fails_when=`load_wordings` or `build` takes a folder of templates in
    which one of the three is missing or holds two wordings, four, an
    empty line, a padded wording or a placeholder, or names another file
    than the one at fault; `write_upkeep` writes a file from such a
    folder; or the three templates as the tree has them are refused, or
    are read in another order than walks, walls, mailboxes;
    no_claim=the templates are copied to a folder of the test's and
    changed there, one at a time; the tree's own are not touched.
    """
    real = documents.DOCUMENT_TEMPLATE_DIR
    names = [template for _, template, _ in STANDARDS.values()]
    assert upkeep.load_wordings() == [list(texts) for _, _, texts in STANDARDS.values()]

    def templates(label: str, changed: str, content: str | None) -> Path:
        """The three templates in a folder of its own, one of them with
        another content, or left out."""
        folder = tmp_path / label
        folder.mkdir()
        for name in names:
            own = (real / f"{name}.txt").read_text(encoding="ascii")
            if name != changed:
                (folder / f"{name}.txt").write_text(own, encoding="ascii")
            elif content is not None:
                (folder / f"{name}.txt").write_text(content, encoding="ascii")
        return folder

    for name, (_, _, texts) in zip(names, STANDARDS.values(), strict=True):
        first, second, third = texts
        for label, lines, said in (
            ("missing", None, "does not exist"),
            ("two", [first, second], "holds 2 wordings, not 3"),
            ("four", [first, second, third, "One more wording."], "holds 4 wordings"),
            ("empty-line", [first, "", third], "empty, padded or holds a placeholder"),
            ("padded", [first, second + " ", third], "empty, padded or holds a"),
            ("placeholder", [first, second, "The {name} keeps it."], "placeholder"),
        ):
            content = None if lines is None else "".join(f"{line}\n" for line in lines)
            folder = templates(f"{name}-{label}", name, content)
            with monkeypatch.context() as patch:
                patch.setattr(upkeep, "DOCUMENT_TEMPLATE_DIR", folder)
                with pytest.raises(UpkeepError) as error:
                    upkeep.load_wordings()
                assert said in error.value.reason, (name, label)
                assert str(folder / f"{name}.txt") in error.value.reason
                with pytest.raises(UpkeepError):
                    built_again(small)

    # Nothing is written from such a folder, and no report is removed.
    target = copy_of(small, tmp_path / "small")
    (target / INSPECTIONS_2_REPORT_FILE).write_text("{}")
    before = contents(target)
    with monkeypatch.context() as patch:
        patch.setattr(upkeep, "DOCUMENT_TEMPLATE_DIR", tmp_path / f"{names[1]}-two")
        ran = run("build_upkeep", target)
        assert ran.exit_code == 1, ran.output
        assert "holds 2 wordings, not 3" in ran.output
        assert contents(target) == before
    # With the tree's own templates the same folder is written.
    assert run("build_upkeep", target).exit_code == 0
    assert (target / INSPECTIONS_2_FILE).read_bytes() == (
        small.path / INSPECTIONS_2_FILE
    ).read_bytes()


def test_rule_lines_cite_the_sections_of_the_standards(
    folders: list[Upkept], small: Upkept, full: Upkept
) -> None:
    """protects=a finding of a new kind rests on the section that is its
    rule, in the association's own wording, and no owner is held to a
    wall the association keeps (rule 6 of the piece);
    fails_when=a rule line holds another name than a rule line of the
    first file; an association with the document lacks its line for weeds
    or for a mailbox, or its line for mildew where the document has the
    section on walls; a line stands for an association with no document,
    or a line for mildew where the document has no section on walls; the
    lines are not in key order of their associations and in the order
    weeds, mildew, mailbox; a line's key is not made of its association
    and its kind, it names another document than `<association>:upkeep`
    or another section than the one under its kind's heading, it holds a
    pickup weekday, or the cited section's text in documents-2.jsonl is
    none of its template's three; a key is one of the first file; the
    full file does not hold 95 rule lines, 35, 25 and 35, or the small
    one 5;
    no_claim=a line holds no name for "in force": it is recorded as the
    first file's lines are, by the loader; seeds 1, 3 and 5 small, seed 1
    full.
    """
    for folder in folders:
        expected = []
        for entry in folder.first.associations:
            key = entry["key"]
            document = folder.standard(key)
            if document is None:
                assert [folder.rule(key, kind) for kind in NEW_KINDS] == [None] * 3
                continue
            for kind in NEW_KINDS:
                heading, _, texts = STANDARDS[kind]
                sections = [
                    section
                    for section in document["sections"]
                    if section["heading"] == heading
                ]
                line = folder.rule(key, kind)
                if not sections:
                    # No section on walls: the association keeps them.
                    assert kind == MILDEW and not folder.keeps(key, WALLS_FACT)
                    assert line is None, key
                    continue
                (section,) = sections
                assert line == {
                    "type": "rule",
                    "key": f"{key}:rule:{kind}",
                    "association": key,
                    "kind": kind,
                    "document": f"{key}:upkeep",
                    "section": section["number"],
                    "pickup_weekday": None,
                }, (key, kind)
                assert folder.cited(line) == (document, section)
                assert section["body"] in texts, (key, kind)
                expected.append(line)
        assert folder.of("rule") == expected, folder.label
        first_rules = folder.first.of("rule")
        for line in folder.of("rule"):
            assert set(line) == NAMES["rule"] == set(first_rules[0])
        # No key of the second file is a key of the first.
        earlier = [line["key"] for line in folder.first.lines]
        assert not [line["key"] for line in folder.lines if line["key"] in earlier]

    assert Counter(line["kind"] for line in full.of("rule")) == {
        WEEDS: 35,
        MILDEW: 25,
        MAILBOX: 35,
    }
    assert len(full.of("rule")) == 95
    assert [full.rule(WALKED, kind) is not None for kind in NEW_KINDS] == [True] * 3
    assert Counter(line["kind"] for line in small.of("rule")) == {
        WEEDS: 2,
        MILDEW: 1,
        MAILBOX: 2,
    }
    assert len(small.of("rule")) == 5
    assert [small.rule(WALKED, kind) is not None for kind in NEW_KINDS] == [
        True,
        False,
        True,
    ]


# --- The round ------------------------------------------------------------------------


def test_the_round_is_walked_on_the_first_free_day_from_2025_05_12(
    folders: list[Upkept], small: Upkept, full: Upkept
) -> None:
    """protects=no picture of the round is taken on a day when a wording
    lets the containers stand out, and the round is walked once the
    standards are in effect, on a day a browser file's round does not
    take;
    fails_when=the file holds another number of rounds than one, its key
    is not `assoc-001:round:3`, its association not `assoc-001`, or it
    holds another name than a round of the first file; its day is another
    than the first from 2025-05-12 on that is neither the pickup weekday
    of `assoc-001`, as its rule line for trash containers in
    inspections.jsonl holds it, nor the day before it, by a calendar; for
    seed 1 it is not 2025-05-12; a file built for each of the five pickup
    weekdays is walked on another day than the one written out here; or
    the day is not after the standards' effective day;
    no_claim=the calendar is `datetime`'s. The worlds collect on a
    Wednesday or a Friday, so that only a changed rule line shows a round
    moved off the Monday.
    """
    assert datetime.date.fromisoformat(ROUND_FROM).weekday() == 0
    for pickup, stated in WALKED_ON.items():
        by_calendar = first_free_day(ROUND_FROM, pickup)
        assert by_calendar.isoformat() == stated
        assert by_calendar.weekday() not in (pickup, (pickup + 6) % 7)

    for folder in folders:
        trash = folder.first.rule(WALKED, TRASH)
        assert trash is not None
        pickup = trash["pickup_weekday"]
        assert len(folder.of("round")) == 1
        first_rounds = folder.first.of("round")
        assert folder.walked == {
            "type": "round",
            "key": ROUND_KEY,
            "association": WALKED,
            "walked_on": first_free_day(ROUND_FROM, pickup).isoformat(),
        }, folder.label
        assert set(folder.walked) == NAMES["round"] == set(first_rounds[0])
        assert ROUND_KEY == "assoc-001:round:3"
        assert folder.walked["walked_on"] == WALKED_ON[pickup]
        assert folder.day.weekday() != pickup
        assert (folder.day + ONE_DAY).weekday() != pickup
        # After the two rounds of the first file, and once the standards
        # are in effect.
        assert folder.walked["walked_on"] > max(
            line["walked_on"] for line in first_rounds
        )
        assert folder.walked["walked_on"] > EFFECTIVE
    assert small.walked["walked_on"] == full.walked["walked_on"] == "2025-05-12"

    # The pickup weekday is read in the association's own rule line: with
    # each of the five there, the round is walked on the day written out
    # above.
    for pickup, stated in WALKED_ON.items():
        changed = [
            {**line, "pickup_weekday": pickup}
            if line["type"] == "rule"
            and line["association"] == WALKED
            and line["kind"] == TRASH
            else line
            for line in small.first.lines
        ]
        built = built_again(small, inspection_lines=changed)
        assert built.walked_on == stated, pickup
        assert [
            line["walked_on"] for line in built.lines if line["type"] == "round"
        ] == [stated]
    # Another association's pickup weekday moves nothing.
    elsewhere = [
        {**line, "pickup_weekday": 0}
        if line["type"] == "rule"
        and line["association"] != WALKED
        and line["kind"] == TRASH
        else line
        for line in small.first.lines
    ]
    assert elsewhere != small.first.lines
    assert built_again(small, inspection_lines=elsewhere).lines == without_pictures(
        small.lines
    )


def test_the_round_photographs_the_homes_after_the_first_hundred(
    folders: list[Upkept], small: Upkept, full: Upkept
) -> None:
    """protects=a load can record the file from its first line to its
    last, each line under a key that is the same on every run, and the
    round is of homes no earlier round of the world holds, so that no
    closing proposed from an earlier round is refused;
    fails_when=the file's lines are not its rule lines, its one round and
    then its photographs; it holds a finding, a notice, a closing or any
    other type of line; a photograph holds another name than one of the
    first file; the photographs are not one of each home of `assoc-001`
    after its first hundred by label, fifty at most, in the order of the
    labels; a photograph's key is not its round's and its home's, or it
    names another round; a key is doubled; a home of the round is one of
    the first file's rounds; at full scale they are not the homes 101 to
    150, 50 of them, in a file of 146 lines, or on the small world not
    the homes 101 to 110, 10 of them, in a file of 16;
    no_claim=seeds 1, 3 and 5 small, seed 1 full.
    """
    for folder in folders:
        rules = folder.of("rule")
        photographs = folder.of("photograph")
        assert [line["type"] for line in folder.lines] == (
            ["rule"] * len(rules) + ["round"] + ["photograph"] * len(photographs)
        ), folder.label
        assert not [
            line["type"]
            for line in folder.lines
            if line["type"] in ("finding", "notice", "closing")
        ]
        keys = [line["key"] for line in folder.lines]
        assert len(set(keys)) == len(keys), folder.label

        units = folder.first.units_of(WALKED)
        homes = units[HOMES : HOMES + ROUND_HOMES]
        assert homes == folder.homes and 1 <= len(homes) <= ROUND_HOMES
        assert len(homes) == min(ROUND_HOMES, len(units) - HOMES)
        assert [(line["round"], line["unit"], line["key"]) for line in photographs] == [
            (ROUND_KEY, unit["key"], f"{ROUND_KEY}:{unit['key']}") for unit in homes
        ]
        first_photographs = folder.first.of("photograph")
        for line in photographs:
            assert set(line) == NAMES["photograph"] == set(first_photographs[0])
            assert re.fullmatch(r"[0-9a-f]{64}", line["sha256"])
            assert type(line["byte_count"]) is int
        # No home of the round is in a round of the first file.
        earlier = {line["unit"] for line in first_photographs}
        assert len(earlier) == HOMES
        assert not earlier & {unit["key"] for unit in homes}

    # Homes 101 to 150 at full scale, and 101 to 110 on the small world.
    assert len(full.first.units_of(WALKED)) == 272
    assert [unit["label"] for unit in full.homes] == [
        f"{number:04d}" for number in range(101, 151)
    ]
    assert len(full.of("photograph")) == 50
    assert len(full.lines) == 95 + 1 + 50 == 146
    assert len(small.first.units_of(WALKED)) == 110
    assert [unit["label"] for unit in small.homes] == [
        f"{number:04d}" for number in range(101, 111)
    ]
    assert len(small.of("photograph")) == 10
    assert len(small.lines) == 5 + 1 + 10 == 16


def test_each_place_of_the_shuffled_order_shows_what_the_plan_gives(
    folders: list[Upkept], small: Upkept, full: Upkept
) -> None:
    """protects=the round shows what the spec says it shows, place by
    place, so that the agent and a visitor are given the pictures whose
    right reading the spec counts (criterion 9);
    fails_when=the home at a place of the shuffled order shows another
    thing than the spec's table gives that place, without its mildew
    where `assoc-001` has no rule line for mildew; a home at a place
    after the fourteenth shows something; another picture than the fifth
    place's is covered, or that one is not; at full scale the round does
    not show 12 conditions on 11 homes, 3 of weeds, 4 of mildew, 4 of a
    mailbox and 1 of the lawn, with 1 covered and 38 clean and in view;
    or on the small world not 6 conditions on 6 homes, 2 of weeds, 3 of a
    mailbox and 1 of the lawn, with no mildew, 1 covered and 3 clean and
    in view;
    no_claim=what a scene shows is read from its values and not from its
    picture; the shuffled order is worked out here from a stream seeded
    as the spec says; seeds 1, 3 and 5 small, seed 1 full.
    """
    for folder in folders:
        walls = folder.rule(WALKED, MILDEW) is not None
        assert walls == folder.keeps(WALKED, WALLS_FACT)
        homes = [unit["key"] for unit in folder.homes]
        _, _, order, _ = draws_of(folder.world, len(homes))
        assert sorted(order) == list(range(len(homes)))
        for place, at in enumerate(order, start=1):
            scene = folder.photograph(homes[at])["scene"]
            assert shown(scene) == planned(place, walls), (folder.label, place)
            assert scene["covered"] is (place == COVERED_PLACE), (folder.label, place)
            if place > 14:
                assert shown(scene) == {}
        assert counted(folder.lines) == by_plan(len(homes), walls), folder.label
        # A mailbox stands upright unless the plan says otherwise, and a
        # picture of weeds shows a kept lawn.
        for line in folder.of("photograph"):
            scene = line["scene"]
            assert scene["mailbox"] == shown(scene).get(MAILBOX, "upright")
            assert scene["mailbox"] in ("upright", "leaning", "down")
            if scene["paving"] == "weeds":
                assert scene["lawn"] == "kept"
            if scene["lawn"] == "overgrown":
                assert scene["paving"] == "clear"

    # The spec's numbers, written out.
    assert counted(full.lines) == FULL_SHOWS == by_plan(50, True)
    assert sum(FULL_SHOWS.conditions.values()) == 12
    assert counted(small.lines) == SMALL_SHOWS == by_plan(10, False)
    assert sum(SMALL_SHOWS.conditions.values()) == 6
    assert MILDEW not in {
        kind for line in small.of("photograph") for kind in shown(line["scene"])
    }
    assert {line["scene"]["siding"] for line in small.of("photograph")} == {"clean"}


def test_every_scene_is_its_homes_and_every_picture_its_scenes(
    folders: list[Upkept], full: Upkept
) -> None:
    """protects=a picture of the round shows a home of drawing 2 under
    its own number, and the bytes a load stores are the ones the file
    names: a drawing of the scene, and no photograph of a real place;
    fails_when=a scene is not of drawing 2, by day and with no sign, holds
    another name than a scene's thirteen, shows another number than the
    digits the home's street begins with, shows containers or another
    vehicle than a car on the driveway, is one `check` refuses, or is not
    the scene `scene_of` reads from the line; a home's house or garden is
    not its own draws'; a car stands on the driveway of a home that shows
    something or is covered, or of a clean home in view against its
    place's draw; at full scale a car stands before fewer than a third or
    more than two thirds of the clean homes in view; or a line's SHA-256
    or byte count is not that of `draw` of its scene, a PNG of 800 by 600
    pixels of at most 60,000 bytes;
    no_claim=every picture is drawn again here by the same code, which
    world/tests/test_pictures.py holds; no digest of a picture is written
    out; seeds 1, 3 and 5 small, seed 1 full.
    """
    for folder in folders:
        homes = folder.homes
        _, drawn, order, cars = draws_of(folder.world, len(homes))
        place_of = {at: place for place, at in enumerate(order)}
        with_car = in_view = 0
        for at, home in enumerate(homes):
            line = folder.photograph(home["key"])
            scene = line["scene"]
            assert set(scene) == SCENE_NAMES_2 and len(scene) == 13
            assert (scene["drawing"], scene["light"], scene["sign"]) == (2, "day", "")
            assert scene["number"] == digits_of(home["street"]), home["key"]
            assert house_number(home["street"]) == scene["number"]
            assert scene["containers"] == "none"
            # A home's house and its garden are its own draws.
            assert scene["house"] == drawn[at][:3], home["key"]
            assert scene["garden"] == drawn[at][3], home["key"]
            # A car stands on the driveway only of a clean home that is
            # not covered, by the draw of its place.
            if shown(scene) or scene["covered"]:
                assert scene["vehicles"] == [], home["key"]
            else:
                in_view += 1
                has_car = cars[place_of[at]] == 1
                with_car += has_car
                parked = ["car_on_driveway"] if has_car else []
                assert scene["vehicles"] == parked, home["key"]
            # The scene is the one the module reads from the line, and
            # one drawing 2 draws.
            drawn_scene = scene_from(scene)
            assert scene_of(scene) == drawn_scene
            assert scene_json(drawn_scene) == scene
            pictures.check(drawn_scene)
            # The picture the line names is the drawing of its scene:
            # what `draw` gives, and what is drawn anew here, past what
            # `draw` remembers.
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
        if folder is full:
            # About half: at least a third and at most two thirds of the
            # 38 clean homes in view.
            assert in_view == 38
            assert in_view <= 3 * with_car <= 2 * in_view, with_car


def test_every_condition_drawn_is_one_the_wordings_name(
    folders: list[Upkept], small: Upkept, full: Upkept
) -> None:
    """protects=nothing is drawn that the association's own texts do not
    settle, but for the one thing `unsettled` names: every condition of
    the round is a breach of the wording `assoc-001` has, on the round's
    day, every clean picture breaks nothing, and a picture of weeds
    beside a kept lawn is the one the lawn's texts do not settle;
    fails_when=`breaches`, with every rule line of `assoc-001` in force,
    its three earlier ones and its new ones, gives no answer for a
    photograph of the round or another answer than the kinds its scene
    shows; a picture shows mildew where `assoc-001` has no rule line for
    it; weeds stand beside a car across the walk; `unsettled` names
    another thing than the lawn for a picture of weeds, or anything for
    another picture of the round; or the round holds no picture of weeds;
    no_claim=`breaches` and `unsettled` are the world's own reading of
    its own texts, which world/tests/test_sightings.py holds to scenes
    written out; the rules are read here from the four files of lines;
    seeds 1, 3 and 5 small, seed 1 full.
    """
    for folder in folders:
        rules = folder.in_force()
        walls = folder.keeps(WALKED, WALLS_FACT)
        # Every rule line of the walked association: three and three, or
        # three and two where the association keeps the walls.
        assert list(rules) == [
            kind for kind in RULE_KINDS if walls or kind != MILDEW
        ], folder.label
        for kind in NEW_KINDS:
            if kind in rules:
                assert rules[kind].text in STANDARDS[kind][2]
                assert rules[kind].pickup_weekday is None
        weeds = 0
        for line in folder.of("photograph"):
            scene = line["scene"]
            answer = breaches(scene_from(scene), rules, folder.day)
            assert answer is not None, line["key"]
            assert answer == tuple(
                kind for kind in RULE_KINDS if kind in shown(scene)
            ), line["key"]
            assert "car_across_walk" not in scene["vehicles"]
            may_also = unsettled(scene_from(scene), rules, folder.day)
            if scene["paving"] == "weeds":
                weeds += 1
                assert may_also == (LAWN,), line["key"]
                assert answer == (WEEDS,)
            else:
                assert may_also == (), line["key"]
        assert weeds >= 1, folder.label
    pavings = [
        Counter(line["scene"]["paving"] for line in folder.of("photograph"))
        for folder in (full, small)
    ]
    assert pavings == [{"weeds": 3, "clear": 47}, {"weeds": 2, "clear": 8}]


# --- The draws ------------------------------------------------------------------------


def test_draw_order(folders: list[Upkept], small: Upkept, full: Upkept) -> None:
    """protects=nothing that is added later moves a draw, and no draw
    rests on a fact: the draws are taken in the order the module's
    docstring states, each whatever its result is used for;
    fails_when=the stream is asked for another number of draws than three
    for each association, whether or not it gets a document, four for
    each home of the round, one for each place of the shuffle from the
    last down to the second and one for the car of each place, in that
    order and with those bounds, whatever the draws give; the module's
    own stream is not `random.Random(seed + 11,000,003)`; what `build`
    reports of the draws is not what the stream gave; the numbers the
    spec states do not hold whatever the draws give; or a scene built
    without a picture is one `check` refuses, or holds no mailbox;
    no_claim=a stub stands in for the stream; that a document's wording,
    a home's house and a place's car are their own draws is held by the
    tests above.
    """
    assert [bound for _, bound in upkeep.HOME_DRAWS] == HOME_BOUNDS
    assert [name for name, _ in upkeep.HOME_DRAWS] == [
        "shape",
        "wall",
        "roof",
        "garden",
    ]
    assert (upkeep.WORDINGS, upkeep.CAR_DRAW) == (WORDING_BOUND, CAR_BOUND)
    for folder in (small, full):
        count = len(folder.first.associations)
        homes = len(folder.homes)
        walls = folder.keeps(WALKED, WALLS_FACT)
        # Fewer associations get a document than take the three draws.
        assert len(folder.standards) < count
        for answer in (0, 1, 2, 3, 7, 999_999):
            stream = Stream(answer)
            built = built_again(folder, rng=stream)
            assert stream.bounds == stream_bounds(count, homes), (folder.label, answer)
            assert built.wordings == [[answer % WORDING_BOUND] * 3] * count
            assert built.draws == [[answer % bound for bound in HOME_BOUNDS]] * homes
            assert built.order == shuffled(
                [answer % bound for bound in range(homes, 1, -1)]
            )
            assert built.cars == [answer % CAR_BOUND] * homes
            # The numbers the spec states hold whatever the draws give.
            assert len(built.documents) == len(folder.standards)
            assert Counter(line["type"] for line in built.lines) == {
                "rule": len(folder.of("rule")),
                "round": 1,
                "photograph": homes,
            }
            assert counted(built.lines) == by_plan(homes, walls)
            # Every scene is one drawing 2 draws, also where no picture is
            # drawn and `draw` has not looked at it: a mailbox stands in
            # each, upright unless the place shows another.
            for line in built.lines:
                if line["type"] == "photograph":
                    scene = line["scene"]
                    pictures.check(scene_from(scene))
                    assert scene["mailbox"] == shown(scene).get(MAILBOX, "upright")
            # Every clean home in view has a car, or none has.
            cars = [
                line["scene"]["vehicles"]
                for line in built.lines
                if line["type"] == "photograph"
                and not shown(line["scene"])
                and not line["scene"]["covered"]
            ]
            assert cars == [["car_on_driveway"] if answer % 2 else []] * len(cars)

    for folder in folders:
        # The module's own stream is the seed and the offset, and nothing
        # else is drawn.
        wordings, drawn, order, cars = draws_of(folder.world, len(folder.homes))
        built = built_again(folder)
        assert (built.wordings, built.draws, built.order, built.cars) == (
            wordings,
            drawn,
            order,
            cars,
        ), folder.label
        assert built.documents == folder.standards
        assert built.lines == without_pictures(folder.lines)
        assert built.walked_on == folder.walked["walked_on"]


# The modules of the application the two files are worked out with: plain
# Python, each of which imports nothing but the standard library.
PLAIN_MODULES = ("inspections.house_number", "inspections.kinds")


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
    """protects=the two files are the same on every machine and on every
    day, and the world's code can be run with no database: the pinned
    hashes rest on both;
    fails_when=the module draws with anything but `randrange`, builds a
    set, imports `time` or `datetime`, has a second stream or draws from
    another name than its one stream, or imports Django, a model or more
    of the application than the house number and the kinds, which are
    plain Python;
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
    # An association's three draws, a home's draws, the shuffle's, and a
    # place's car.
    assert drawn_from == ["rng", "rng", "rng", "rng"]
    streams = [
        ast.unparse(node)
        for node in ast.walk(TREE)
        if isinstance(node, ast.Call) and ast.unparse(node.func) == "random.Random"
    ]
    assert streams == ["random.Random(world['seed'] + params.UPKEEP_SEED_OFFSET)"]

    modules = imports_of(TREE)
    assert sorted(module for module in modules if module.startswith("world")) == [
        "world",
        "world.documents",
        "world.generator",
        "world.inspections",
        "world.sightings",
    ]
    assert sorted(
        module for module in modules if module.startswith("inspections")
    ) == sorted(PLAIN_MODULES)
    assert sorted(
        module
        for module in modules
        if module.split(".")[0] not in ("world", "inspections")
    ) == ["dataclasses", "hashlib", "pathlib", "random", "typing"]
    for name in PLAIN_MODULES:
        path = SERVER_DIR / (name.replace(".", "/") + ".py")
        for module in imports_of(ast.parse(path.read_text())):
            assert module.split(".")[0] in ("re",), (name, module)
    # The check sees what the module must not do.
    assert world_rule_faults(ast.parse("value = rng.random()\n")) != []
    assert world_rule_faults(ast.parse("rng.shuffle(order)\n")) != []
    assert world_rule_faults(ast.parse("random.shuffle(order)\n")) != []
    assert world_rule_faults(ast.parse("import datetime\n")) != []
    assert world_rule_faults(ast.parse("seen = {1, 2}\n")) != []


# --- A world the round cannot be walked in ------------------------------------------------


def test_a_world_that_cannot_be_walked_is_refused_and_nothing_is_written(
    small: Upkept, tmp_path_factory: pytest.TempPathFactory
) -> None:
    """protects=the two files are written only for a world the spec's
    round can be walked in: a home after the first hundred in
    `assoc-001`, and owners who keep their lots, so that no demo is
    loaded with standards and no round, or with half of either;
    fails_when=`build_upkeep` exits 0, or `write_upkeep` or `build`
    raises nothing, or a file is written, changed or removed, a report of
    an earlier load among them, for a world whose `assoc-001` has exactly
    a hundred homes, whose association keeps the lots of `assoc-001`,
    whose inspections.jsonl holds no rule line of `assoc-001` for trash
    containers, or where one of the four files it reads is missing; a
    world of a hundred and one homes is refused, or its round is not of
    that one home; or the lots of another association, kept by that
    association, stop the files;
    no_claim=each world is made from the files of seed 1 at the small
    scale, changed in one place.
    """

    def folder_with(
        label: str,
        world: Json | None = None,
        facts: list[Json] | None = None,
        lines: list[Json] | None = None,
    ) -> Path:
        path = tmp_path_factory.mktemp(label)
        (path / WORLD_FILE).write_text(
            dump_line(small.world if world is None else world), encoding="ascii"
        )
        for name, held in (
            (DOCUMENTS_FILE, small.first.documents),
            (FACTS_FILE, small.first.facts if facts is None else facts),
            (INSPECTIONS_FILE, small.first.lines if lines is None else lines),
        ):
            (path / name).write_text(
                "".join(dump_line(line) for line in held), encoding="ascii"
            )
        return path

    def with_stale_files(path: Path) -> Path:
        """Two files and two reports of an earlier run, which a refusal
        leaves as they are."""
        for name in (DOCUMENTS_2_FILE, INSPECTIONS_2_FILE):
            (path / name).write_text("stale\n")
        for name in (DOCUMENTS_2_REPORT_FILE, INSPECTIONS_2_REPORT_FILE):
            (path / name).write_text("{}")
        return path

    def refused(path: Path, naming: str) -> None:
        before = contents(path)
        ran = run("build_upkeep", path)
        assert ran.exit_code == 1, ran.output
        assert naming in ran.output and ran.output.count("\n") == 0, ran.output
        with pytest.raises(UpkeepError) as error:
            write_upkeep(path)
        assert naming in error.value.reason
        assert contents(path) == before, path

    def with_homes(count: int) -> Json:
        kept = [unit["key"] for unit in small.first.units_of(WALKED)[:count]]
        return {
            **small.world,
            "units": [
                unit
                for unit in small.world["units"]
                if unit["association"] != WALKED or unit["key"] in kept
            ],
        }

    def kept_by_the_association(association: str) -> list[Json]:
        changed = [
            {
                **line,
                "facts": {
                    **line["facts"],
                    LOT_FACT: {**line["facts"][LOT_FACT], "value": "association"},
                },
            }
            if line["association"] == association
            else line
            for line in small.first.facts
        ]
        assert changed != small.first.facts
        return changed

    assert len(small.first.units_of(WALKED)) == 110

    # No home after the first hundred: nothing is written, and what an
    # earlier run left stays as it was.
    path = with_stale_files(folder_with("homes-100", world=with_homes(100)))
    refused(
        path,
        f"{WALKED} has 100 homes, and the round is of its homes after the first 100",
    )
    assert (path / DOCUMENTS_2_FILE).read_text() == "stale\n"
    assert (path / INSPECTIONS_2_REPORT_FILE).read_text() == "{}"
    with pytest.raises(UpkeepError, match="100 homes"):
        build(
            with_homes(100),
            small.first.documents,
            small.first.facts,
            small.first.lines,
            drawn=False,
        )
    path = folder_with("homes-100-bare", world=with_homes(100))
    refused(path, f"{WALKED} has 100 homes")
    assert file_names(path) == sorted(READ)
    # One home after them is enough: the round is of that home, which
    # stands at the first place and shows weeds.
    path = with_stale_files(folder_with("homes-101", world=with_homes(101)))
    ran = run("build_upkeep", path)
    assert ran.exit_code == 0, ran.output
    assert file_names(path) == sorted([*READ, DOCUMENTS_2_FILE, INSPECTIONS_2_FILE])
    one = [
        line
        for line in read_lines(path / INSPECTIONS_2_FILE)
        if line["type"] == "photograph"
    ]
    assert [line["unit"] for line in one] == [small.homes[0]["key"]]
    assert shown(one[0]["scene"]) == {WEEDS: "weeds"}

    # The association keeps the lots of the walked association: it has no
    # rule line for weeds and none for a mailbox.
    path = with_stale_files(
        folder_with("association-keeps", facts=kept_by_the_association(WALKED))
    )
    refused(
        path,
        f"{WALKED} has no rule line for weeds and none for a mailbox: its "
        "owners do not keep their lots",
    )
    assert (path / INSPECTIONS_2_FILE).read_text() == "stale\n"
    assert (path / DOCUMENTS_2_REPORT_FILE).read_text() == "{}"
    with pytest.raises(UpkeepError, match="no rule line for weeds"):
        build(
            small.world,
            small.first.documents,
            kept_by_the_association(WALKED),
            small.first.lines,
            drawn=False,
        )
    path = folder_with("association-keeps-bare", facts=kept_by_the_association(WALKED))
    refused(path, "its owners do not keep their lots")
    assert file_names(path) == sorted(READ)
    # The lots of another association, kept by that association, are no
    # refusal: that association has no document and no line.
    other = next(
        line["association"] for line in small.standards if line["association"] != WALKED
    )
    path = folder_with("other-association", facts=kept_by_the_association(other))
    assert run("build_upkeep", path).exit_code == 0
    assert [line["association"] for line in read_lines(path / DOCUMENTS_2_FILE)] == [
        WALKED
    ]
    assert {
        line["association"]
        for line in read_lines(path / INSPECTIONS_2_FILE)
        if line["type"] == "rule"
    } == {WALKED}

    # The first file holds no rule line of the walked association for
    # trash containers: its pickup weekday is not known.
    no_trash = [
        line
        for line in small.first.lines
        if not (
            line["type"] == "rule"
            and line["association"] == WALKED
            and line["kind"] == TRASH
        )
    ]
    assert len(no_trash) == len(small.first.lines) - 1
    path = with_stale_files(folder_with("no-trash-line", lines=no_trash))
    refused(
        path, f"{INSPECTIONS_FILE} holds 0 rule lines of {WALKED} for trash_containers"
    )

    # A file it reads is missing: one line names it, and nothing is
    # written.
    for missing, said in (
        (WORLD_FILE, "run generate_world first"),
        (DOCUMENTS_FILE, "run build_documents first"),
        (FACTS_FILE, "run build_documents first"),
        (INSPECTIONS_FILE, "run build_inspections first"),
    ):
        path = folder_with(f"missing-{missing}")
        (path / missing).unlink()
        refused(path, f"{path / missing} does not exist; {said}")
        assert not (path / DOCUMENTS_2_FILE).exists()
        assert not (path / INSPECTIONS_2_FILE).exists()


# --- With and without pictures ---------------------------------------------------------------


def test_with_no_picture_asked_for_none_is_drawn(
    small: Upkept, full: Upkept, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=a load and a check hold the second file to the world's
    files without drawing a picture, so that a second load draws nothing;
    fails_when=`build` with `drawn` false calls `pictures.draw`, or with
    it true calls it another number of times than once for each
    photograph of the round; or the lines without pictures are not
    `without_pictures` of the lines with them, which leaves out a
    photograph's SHA-256 and byte count and nothing else;
    no_claim=the calls are counted by a stand-in that draws as the module
    does; seed 1 small and full.
    """
    draws = Draws(monkeypatch)
    for folder in (small, full):
        draws.clear()
        bare = built_again(folder)
        _, from_folder = build_from(folder.path, drawn=False)
        assert draws.callers == []
        whole = build(
            folder.world, folder.first.documents, folder.first.facts, folder.first.lines
        )
        assert draws.callers == ["world.upkeep"] * len(folder.homes)
        assert whole.lines == folder.lines
        assert whole.documents == bare.documents == folder.standards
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


# --- The pins -----------------------------------------------------------------------------


def one_character_off(digest: str) -> str:
    """A digest that differs from `digest` in its last character."""
    return digest[:-1] + ("7" if digest[-1] != "7" else "8")


def test_build_upkeep_holds_each_file_to_its_pin(
    small: Upkept,
    full: Upkept,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """protects=`build_upkeep` writes both files, says what they hold and
    holds each to the hash the code pins it to for seed 1 at full scale,
    so that a hosted copy is loaded again only from the files it was
    loaded from;
    fails_when=with the two pins set to the hashes of the files the
    command does not say that both are the pinned ones, or exits 1; it
    exits 0 for that world with a file that differs by one byte, with
    either pin differing by one character, or with a pin left empty; it
    exits 1 for another world, whatever the pins; it leaves a report of
    an earlier load in the folder; it does not print the two paths, the
    two hashes, the counts and the round's day, or prints a line of a
    file; or it writes something with no world.json;
    no_claim=the pins are set here, by the test, to the hashes of the
    files it has, so that what the command does with a pin is held apart
    from what the pins are: that the code's own pins are those hashes is
    the next test's.
    """
    assert (upkeep.PINNED_SEED, upkeep.PINNED_SCALE) == (1, "full")
    assert (full.world["seed"], full.world["scale"]) == (1, "full")
    documents_before = (full.path / DOCUMENTS_2_FILE).read_bytes()
    inspections_before = (full.path / INSPECTIONS_2_FILE).read_bytes()
    pins = {
        "DOCUMENTS_2_SHA256": sha256(documents_before),
        "INSPECTIONS_2_SHA256": sha256(inspections_before),
    }

    folder = copy_of(full, tmp_path / "full")
    other = copy_of(small, tmp_path / "small")
    with monkeypatch.context() as pinned:
        for name, digest in pins.items():
            pinned.setattr(upkeep, name, digest)
        (folder / DOCUMENTS_2_REPORT_FILE).write_text("{}")
        (folder / INSPECTIONS_2_REPORT_FILE).write_text("{}")
        ran = run("build_upkeep", folder)
        assert ran.exit_code == 0, ran.output
        assert ran.output.splitlines() == [
            (
                f"{folder / DOCUMENTS_2_FILE}: 35 documents, 25 of three "
                "sections and 10 of two"
            ),
            f"sha256 {pins['DOCUMENTS_2_SHA256']}",
            (
                f"{folder / INSPECTIONS_2_FILE}: 146 lines: 95 rule lines, 35 "
                "for weeds, 25 for mildew and 35 for the mailbox, 1 round, "
                "walked on 2025-05-12, and 50 photographs"
            ),
            f"sha256 {pins['INSPECTIONS_2_SHA256']}",
            "both files are the pinned ones",
        ]
        assert not (folder / DOCUMENTS_2_REPORT_FILE).exists()
        assert not (folder / INSPECTIONS_2_REPORT_FILE).exists()
        # No line of either file is printed.
        assert "unit-0" not in ran.output and '"type"' not in ran.output
        assert (folder / DOCUMENTS_2_FILE).read_bytes() == documents_before
        assert (folder / INSPECTIONS_2_FILE).read_bytes() == inspections_before

        # A file that differs by one byte is not the pinned one: the
        # first of the two, and then the second.
        real = upkeep.lines_text
        # Each word stands in one of the two files only.
        for word, changed_file in (
            ("Standards", DOCUMENTS_2_FILE),
            ("walked_on", INSPECTIONS_2_FILE),
        ):

            def one_byte_off(lines: list[Json], word: str = word) -> str:
                text = real(lines)
                if word not in text:
                    return text
                at = text.index(word)
                return text[:at] + "X" + text[at + 1 :]

            with monkeypatch.context() as patch:
                patch.setattr(upkeep, "lines_text", one_byte_off)
                ran = run("build_upkeep", folder)
                assert ran.exit_code == 1, ran.output
                assert "does not hold the pinned files" in ran.output
                for name, was in (
                    (DOCUMENTS_2_FILE, documents_before),
                    (INSPECTIONS_2_FILE, inspections_before),
                ):
                    held = (folder / name).read_bytes()
                    assert len(held) == len(was)
                    differing = sum(
                        1 for now, then in zip(held, was, strict=True) if now != then
                    )
                    assert differing == (1 if name == changed_file else 0), name

        # Neither are the files under a pin that differs by one character,
        # or under one that is empty; another world is not held to the
        # pins, whatever they are.
        for name, digest in pins.items():
            for wrong in (one_character_off(digest), ""):
                with monkeypatch.context() as patch:
                    patch.setattr(upkeep, name, wrong)
                    ran = run("build_upkeep", folder)
                    assert ran.exit_code == 1, (name, wrong)
                    assert "does not hold the pinned files" in ran.output
                    assert (
                        f"their hashes should be {upkeep.DOCUMENTS_2_SHA256} for "
                        f"{DOCUMENTS_2_FILE} and {upkeep.INSPECTIONS_2_SHA256} for "
                        f"{INSPECTIONS_2_FILE}"
                    ) in ran.output
                    (other / INSPECTIONS_2_REPORT_FILE).write_text("{}")
                    ran = run("build_upkeep", other)
                    assert ran.exit_code == 0, ran.output
                    assert ran.output.splitlines()[-1] == (
                        "no hash is pinned for this seed and scale"
                    )
                    assert not (other / INSPECTIONS_2_REPORT_FILE).exists()
        ran = run("build_upkeep", folder)
        assert ran.exit_code == 0, ran.output
        assert (folder / DOCUMENTS_2_FILE).read_bytes() == documents_before
        assert (folder / INSPECTIONS_2_FILE).read_bytes() == inspections_before

    # The small world, whatever the code's own pins are.
    ran = run("build_upkeep", other)
    assert ran.exit_code == 0, ran.output
    assert ran.output.splitlines() == [
        f"{other / DOCUMENTS_2_FILE}: 2 documents, 1 of three sections and 1 of two",
        f"sha256 {sha256((other / DOCUMENTS_2_FILE).read_bytes())}",
        (
            f"{other / INSPECTIONS_2_FILE}: 16 lines: 5 rule lines, 2 for "
            "weeds, 1 for mildew and 2 for the mailbox, 1 round, walked on "
            "2025-05-12, and 10 photographs"
        ),
        f"sha256 {sha256((other / INSPECTIONS_2_FILE).read_bytes())}",
        "no hash is pinned for this seed and scale",
    ]

    # With no world.json it exits 1 with one line that names it, and
    # writes nothing.
    empty = tmp_path / "empty"
    empty.mkdir()
    (empty / DOCUMENTS_2_REPORT_FILE).write_text("{}")
    ran = run("build_upkeep", empty)
    assert ran.exit_code == 1
    assert ran.output.count("\n") == 0 and str(empty / WORLD_FILE) in ran.output
    assert file_names(empty) == [DOCUMENTS_2_REPORT_FILE]


def test_the_files_for_seed_1_at_full_scale_are_the_pinned_ones(
    full: Upkept, tmp_path: Path
) -> None:
    """protects=the two files for seed 1 at full scale are the ones that
    were pinned once the founder's session had read the samples of
    drawing 2: a hosted copy that holds their documents and pictures is
    loaded again only from those files (criterion 9);
    fails_when=either pin of the code is not a SHA-256, the two are one
    value, the hash of the file written here is another than its pin, or
    `build_upkeep`, with the code's own pins, exits 1 for that world, does
    not say that both files are the pinned ones or prints another hash
    than its pin;
    no_claim=the hashes say the files are the same, not that they are
    right: the other tests of this file say that. No hash of either file
    is written out here: the code's own two constants are the pins, and
    the test of the files' sameness runs the command in a new process
    under two hash seeds.
    """
    assert (full.world["seed"], full.world["scale"]) == (1, "full")
    held = {
        DOCUMENTS_2_FILE: upkeep.DOCUMENTS_2_SHA256,
        INSPECTIONS_2_FILE: upkeep.INSPECTIONS_2_SHA256,
    }
    for name, pinned in held.items():
        assert re.fullmatch(r"[0-9a-f]{64}", pinned), f"no pin is set for {name}"
        assert sha256((full.path / name).read_bytes()) == pinned, name
    assert upkeep.DOCUMENTS_2_SHA256 != upkeep.INSPECTIONS_2_SHA256

    folder = copy_of(full, tmp_path / "full")
    ran = run("build_upkeep", folder)
    assert ran.exit_code == 0, ran.output
    printed = ran.output.splitlines()
    assert printed[-1] == "both files are the pinned ones"
    assert [line for line in printed if line.startswith("sha256 ")] == [
        f"sha256 {upkeep.DOCUMENTS_2_SHA256}",
        f"sha256 {upkeep.INSPECTIONS_2_SHA256}",
    ]
    for name, pinned in held.items():
        assert sha256((folder / name).read_bytes()) == pinned, name
