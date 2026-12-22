"""The names of the world's staff (N1-15 of
docs/specs/n1-names-and-records.md): the file `staff_names.py` writes
beside a world, from world.json and a table in the code.

No test here needs a database. The table is written out again in this
file, and the names are held to the rules of a name by the accounts app's
own module, which the world's module does not import.
"""

import ast
import hashlib
import json
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from accounts.names import ACTOR_WORDS, RUNNER_AGENT_NAMES, fold_name, shape_name
from world import documents, mail, params, questions, reports, staff_names
from world import vendor_records as vendor_records_module
from world.generator import EVENTS_FILE, WORLD_FILE, write_world
from world.staff_names import (
    REPORT_FILE,
    STAFF_NAMES,
    STAFF_NAMES_FILE,
    StaffNamesError,
    build,
    write_staff_names,
)
from world.tests.conftest import Written, file_hashes
from world.tests.loading import run
from world.tests.test_documents import world_rule_faults

Json = dict[str, Any]

# The table of part 6 of the spec, written out here and not taken from the
# code: a staff member's key, the email world.json gives it, and the name,
# or None for the one who is left with none.
TABLE: list[tuple[str, str, str | None]] = [
    ("staff-admin", "admin@example.com", "Morgan Ellery"),
    ("staff-manager-1", "manager1@example.com", "Dana Whitcombe"),
    ("staff-manager-2", "manager2@example.com", "Tomas Villaseca"),
    ("staff-manager-3", "manager3@example.com", "Priya Venkat"),
    ("staff-manager-4", "manager4@example.com", "Owen Halvorsen"),
    ("staff-manager-5", "manager5@example.com", "Grace Okonkwo"),
    ("staff-manager-6", "manager6@example.com", "Tessa Lindgren"),
    ("staff-accountant-1", "accountant1@example.com", "Rafael Ibarrola"),
    ("staff-accountant-2", "accountant2@example.com", "Mei-Ling Zhao"),
    ("staff-readonly", "readonly@example.com", None),
]
# The file at full scale, as the build reported it.
PINNED = "88945b9e74d5b156fbef01398c4accb43398d864e4c1b11b56c9165ecab3405a"
# world.json and events.jsonl for seed 1 at small scale, as
# world/tests/test_generator.py pins them.
SMALL_SEED_1_HASHES = (
    "b2d6231e98760927467777d5bd12929765287d62270cb636b8371acdf4bbb515",
    "c258cdfa430039730674cdc4b58c4a9f021fd3983cb53106ef935c3c4aba16d5",
)
# Every hash of a file beside the world that the code pinned before this
# piece, written out here as `main` held them.
PINNED_BEFORE = {
    "documents": "075c4f3fbf0043f40e3d8e2924366a078f6c86e8009c16895723f49c54ba132a",
    "document facts": (
        "e23e3cb3f931a91e1fe206ae8378b4b80d4186d804b7cbc09c14bb765519e3bd"
    ),
    "vendor records": (
        "76d396a69ec070339da926fb27224fdd5217c1f0a1fe0f7d57c998eae7b598db"
    ),
    "invoice golden set": (
        "ecadb09402dea78581f812d2794c5c59a2282e660c6d2f2809636bf8f2f32d61"
    ),
    "its first 600 lines": (
        "ddfd79af7ae710db9316b04743037dcb181a64df6bd765404ad13cf93690ba37"
    ),
    "lender golden set": (
        "c8f9f9a75b1270d8045578be132e2d7219858ac9206a9ece51bc0e4ab5e414fe"
    ),
    "its draws": "1ed663c53be7ac29a1692c6fa88eb7b83060b43a87abed3c2c02fc6c5299a4f1",
    "report golden set": (
        "b46caf33b6e71ee6955cb25fb60992ccb9a4a2ecf916d9d634db086a4fe4f3b4"
    ),
}


@dataclass(frozen=True)
class Folder:
    """One world with its staff's names, read back from its folder."""

    label: str
    path: Path
    world: Json
    lines: list[Json]


def read_lines(path: Path) -> list[Json]:
    return [json.loads(line) for line in path.read_bytes().splitlines()]


@pytest.fixture(scope="session")
def folders(
    tmp_path_factory: pytest.TempPathFactory, full_world: Written, small_world: Written
) -> dict[str, Folder]:
    """Seed 1 at small and at full scale, each in a folder of its own, as
    the generator wrote it, with the file `write_staff_names` wrote."""
    made = {}
    for label, written in (("small", small_world), ("full", full_world)):
        path = tmp_path_factory.mktemp(f"staff-names-{label}")
        for name in (WORLD_FILE, EVENTS_FILE):
            shutil.copy(written.folder / name, path / name)
        write_staff_names(path)
        made[label] = Folder(
            label=label,
            path=path,
            world=json.loads((path / WORLD_FILE).read_bytes()),
            lines=read_lines(path / STAFF_NAMES_FILE),
        )
    return made


def test_the_file_is_the_table_and_no_other_file_changes(
    folders: dict[str, Folder], tmp_path: Path
) -> None:
    """protects=the world's files stay byte for byte, and the names beside
    them are the nine of the spec's table, for the staff world.json holds;
    fails_when=`write_staff_names` changes or adds another file than its
    own, writes other bytes on a second run, gives a line to the read-only
    member, leaves a named member out, writes the lines in another order
    than world.json's, or writes an email address; or a hash the code
    pinned before this piece is another;
    no_claim=seed 1 at small and at full scale, and seed 3 at small scale;
    the other files beside a world are held by their own tests.
    """
    for folder in folders.values():
        before = {
            path.name: path.read_bytes() for path in sorted(folder.path.iterdir())
        }
        assert sorted(before) == sorted([EVENTS_FILE, STAFF_NAMES_FILE, WORLD_FILE])
        summary = write_staff_names(folder.path)
        after = {path.name: path.read_bytes() for path in sorted(folder.path.iterdir())}
        assert after == before, folder.label
        # The file is ASCII, one JSON object a line, keys sorted.
        text = before[STAFF_NAMES_FILE].decode("ascii")
        assert text.endswith("\n") and "\r" not in text
        for line in text.splitlines():
            assert line == json.dumps(
                json.loads(line), sort_keys=True, separators=(",", ":")
            )
        assert summary.path == folder.path / STAFF_NAMES_FILE
        assert summary.sha256 == hashlib.sha256(before[STAFF_NAMES_FILE]).hexdigest()
        assert (summary.staff, summary.names) == (
            len(folder.world["staff"]),
            len(folder.lines),
        )

    # At full scale: the staff of world.json are the ten of the table, with
    # their emails, and the file holds the nine that have a name, in the
    # order of world.json, each with its key and its name and nothing else.
    full = folders["full"]
    assert [(member["key"], member["email"]) for member in full.world["staff"]] == [
        (key, email) for key, email, _ in TABLE
    ]
    assert full.lines == [
        {"key": key, "name": name} for key, _, name in TABLE if name is not None
    ]
    assert len(full.lines) == 9
    assert "staff-readonly" not in [line["key"] for line in full.lines]
    written = (full.path / STAFF_NAMES_FILE).read_bytes()
    assert hashlib.sha256(written).hexdigest() == PINNED
    assert staff_names.STAFF_NAMES_SHA256 == PINNED
    # At small scale: the admin and the first manager.
    small = folders["small"]
    assert small.lines == [
        {"key": "staff-admin", "name": "Morgan Ellery"},
        {"key": "staff-manager-1", "name": "Dana Whitcombe"},
    ]
    assert len(small.world["staff"]) == 2
    # The world's two files are the generator's own, to the byte.
    assert file_hashes(small.path) == SMALL_SEED_1_HASHES
    # No file holds an email address or an `@`.
    for folder in folders.values():
        text = (folder.path / STAFF_NAMES_FILE).read_text(encoding="ascii")
        assert "@" not in text and "example.com" not in text
        assert all(sorted(line) == ["key", "name"] for line in folder.lines)

    # A folder as the generator wrote it, with one more file and a report:
    # only the one file is added, and world.json and events.jsonl are what
    # they were. The staff's keys are the scale's, so another seed gives
    # the same bytes.
    write_world(tmp_path, 3, "small")
    (tmp_path / "notes.txt").write_text("keep")
    (tmp_path / REPORT_FILE).write_text("{}")
    world_hashes = file_hashes(tmp_path)
    assert world_hashes != SMALL_SEED_1_HASHES
    write_staff_names(tmp_path)
    assert sorted(path.name for path in tmp_path.iterdir()) == sorted(
        [WORLD_FILE, EVENTS_FILE, "notes.txt", REPORT_FILE, STAFF_NAMES_FILE]
    )
    assert file_hashes(tmp_path) == world_hashes
    assert (tmp_path / "notes.txt").read_text() == "keep"
    assert (tmp_path / REPORT_FILE).read_text() == "{}"
    assert (tmp_path / STAFF_NAMES_FILE).read_bytes() == (
        small.path / STAFF_NAMES_FILE
    ).read_bytes()

    # Every hash the code pinned before this piece is what it was.
    assert {
        "documents": documents.DOCUMENTS_SHA256,
        "document facts": documents.FACTS_SHA256,
        "vendor records": vendor_records_module.VENDOR_RECORDS_SHA256,
        "invoice golden set": mail.GOLDEN_SHA256,
        "its first 600 lines": mail.GOLDEN_FIRST_600_SHA256,
        "lender golden set": questions.GOLDEN_SHA256,
        "its draws": questions.DRAWS_SHA256,
        "report golden set": reports.GOLDEN_SHA256,
    } == PINNED_BEFORE


def test_every_name_is_stored_as_it_is_written() -> None:
    """protects=the file's text is what `set_staff_name` stores, no name of
    the world is refused or taken for another actor, and the demo shows
    one person with no name;
    fails_when=a name of the table is not in the one form `shape_name`
    gives it, two fold alike, one folds to a word a page says of an actor
    or to a runner's name for its agent, one holds `@` or a letter outside
    ASCII, the read-only member is given a name, or the table is not the
    spec's or does not hold the staff of a scale;
    no_claim=the names are held to the code's rules, not to the database's
    check, which is the accounts app's tests'; whether a name is a living
    person's is not something a test can say.
    """
    assert {key: name for key, _, name in TABLE} == STAFF_NAMES
    assert list(STAFF_NAMES) == [key for key, _, _ in TABLE]
    names = [name for name in STAFF_NAMES.values() if name is not None]
    assert len(names) == 9
    # The read-only member has none, on purpose, and nobody else.
    assert [key for key, name in STAFF_NAMES.items() if name is None] == [
        "staff-readonly"
    ]
    for name in names:
        assert shape_name(name) == name, name
        assert name.isascii() and "@" not in name, name
        letters = name.replace(" ", "").replace("-", "")
        assert letters.isalpha(), name
    assert sum(name.count("-") for name in names) == 1
    folded = [fold_name(name) for name in names]
    assert len(set(folded)) == len(names)
    kept = {*ACTOR_WORDS, *(fold_name(name) for name in RUNNER_AGENT_NAMES)}
    assert len(kept) == 14
    assert not kept & set(folded)
    # The table holds every staff member of every scale, and no other key:
    # a scale that adds one names them, or says that they have none.
    for scale in params.SCALES.values():
        assert {key for key, _, _ in scale.staff} <= set(STAFF_NAMES)
    assert {key for key, _, _ in params.SCALES["full"].staff} == set(STAFF_NAMES)


def test_a_staff_key_the_table_lacks_raises(
    folders: dict[str, Folder], tmp_path: Path
) -> None:
    """protects=a scale that adds a staff member cannot leave them out of
    the table unseen: they are named there, or said to have none;
    fails_when=`build` gives lines for a world whose staff hold a key the
    table lacks, or `write_staff_names` writes a file for it, or a
    world.json with no staff is taken for one with none;
    no_claim=the world is the small one with one staff member added by
    hand.
    """
    world = dict(folders["small"].world)
    world["staff"] = [
        *world["staff"],
        {"key": "staff-manager-7", "email": "manager7@example.com", "role": "manager"},
    ]
    with pytest.raises(StaffNamesError) as error:
        build(world)
    assert "staff-manager-7" in error.value.reason
    (tmp_path / WORLD_FILE).write_text(json.dumps(world), encoding="ascii")
    with pytest.raises(StaffNamesError):
        write_staff_names(tmp_path)
    assert [path.name for path in tmp_path.iterdir()] == [WORLD_FILE]
    ran = run("build_staff_names", tmp_path)
    assert ran.exit_code == 1 and "staff-manager-7" in ran.output
    assert [path.name for path in tmp_path.iterdir()] == [WORLD_FILE]
    # A world.json that lacks its staff stops it as well.
    with pytest.raises(StaffNamesError) as error:
        build({"seed": 1, "scale": "small"})
    assert "staff" in error.value.reason
    # The key of a member who has no name is in the table, and gives no
    # line.
    assert build({"staff": [{"key": "staff-readonly"}]}) == []


def test_build_staff_names_checks_the_pinned_hash(
    folders: dict[str, Folder], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """protects=the file at full scale is the one the build reported;
    fails_when=`build_staff_names` exits 0 at full scale with another hash
    than the pinned one, exits 1 at another scale, leaves a report in the
    folder, prints a name, or writes something with no world.json;
    no_claim=the hash says the file is the same, not that it is right: the
    other tests of this file say that.
    """
    full, small = folders["full"], folders["small"]
    before = (full.path / STAFF_NAMES_FILE).read_bytes()
    assert hashlib.sha256(before).hexdigest() == staff_names.STAFF_NAMES_SHA256
    (full.path / REPORT_FILE).write_text("{}")
    ran = run("build_staff_names", full.path)
    assert ran.exit_code == 0, ran.output
    assert "the file is the pinned one" in ran.output
    assert "9 names for 10 staff members" in ran.output
    assert staff_names.STAFF_NAMES_SHA256 in ran.output
    assert not (full.path / REPORT_FILE).exists()
    # No line of the file is printed.
    assert "Whitcombe" not in ran.output and "staff-admin" not in ran.output
    assert (full.path / STAFF_NAMES_FILE).read_bytes() == before

    with monkeypatch.context() as patch:
        patch.setattr(staff_names, "STAFF_NAMES_SHA256", "0" * 64)
        ran = run("build_staff_names", full.path)
        assert ran.exit_code == 1
        assert "does not hold the pinned file" in ran.output
        # Another scale is not held to the hash, whatever it is.
        (small.path / REPORT_FILE).write_text("{}")
        ran = run("build_staff_names", small.path)
        assert ran.exit_code == 0, ran.output
        assert "no hash is pinned for this scale" in ran.output
        assert "2 names for 2 staff members" in ran.output
        assert not (small.path / REPORT_FILE).exists()
    assert run("build_staff_names", full.path).exit_code == 0

    # With no world.json it exits 1 with one line that names it, and writes
    # nothing; so does `write_staff_names`.
    (tmp_path / REPORT_FILE).write_text("{}")
    ran = run("build_staff_names", tmp_path)
    assert ran.exit_code == 1
    assert ran.output.count("\n") == 0 and str(tmp_path / WORLD_FILE) in ran.output
    assert [path.name for path in tmp_path.iterdir()] == [REPORT_FILE]
    with pytest.raises(StaffNamesError) as error:
        write_staff_names(tmp_path)
    assert str(tmp_path / WORLD_FILE) in error.value.reason
    assert [path.name for path in tmp_path.iterdir()] == [REPORT_FILE]
    # A world.json that does not parse stops it as well.
    (tmp_path / WORLD_FILE).write_text("[]")
    assert run("build_staff_names", tmp_path).exit_code == 1
    assert sorted(path.name for path in tmp_path.iterdir()) == [REPORT_FILE, WORLD_FILE]


SOURCE = Path(staff_names.__file__).read_text()
TREE = ast.parse(SOURCE)


def test_the_module_imports_what_the_world_allows() -> None:
    """protects=the world's code can be run with no database and no
    application, and the names are the same on every machine and on every
    day;
    fails_when=world/staff_names.py imports from `accounts`, `actions`,
    `audit` or `django`, more from `world.generator` than `dump_line` and
    `WORLD_FILE`, or anything else of the project; or names `random`,
    `time` or `datetime`, builds a set or draws;
    no_claim=the module's imports and names are read on its syntax tree,
    so that the words of a comment cannot trip the check.
    """
    modules = []
    names: dict[str, list[str]] = {}
    for node in ast.walk(TREE):
        if isinstance(node, ast.Import):
            modules += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0 and node.module is not None
            modules.append(node.module)
            names.setdefault(node.module, []).extend(alias.name for alias in node.names)
    assert modules, "the module's imports were read"
    for module in modules:
        root = module.split(".")[0]
        assert root not in ("accounts", "actions", "audit", "django"), module
    assert sorted(names["world.generator"]) == ["WORLD_FILE", "dump_line"]
    assert sorted(m for m in modules if m.split(".")[0] == "world") == [
        "world.generator"
    ]
    assert sorted(m for m in modules if m.split(".")[0] != "world") == [
        "dataclasses",
        "hashlib",
        "json",
        "pathlib",
        "typing",
    ]
    # No clock, no set, no draw; and none of the three is named anywhere.
    assert world_rule_faults(TREE) == []
    named = {node.id for node in ast.walk(TREE) if isinstance(node, ast.Name)}
    named |= {node.attr for node in ast.walk(TREE) if isinstance(node, ast.Attribute)}
    assert not named & {"random", "time", "datetime", "randrange"}
    # The check sees what the module must not do.
    assert world_rule_faults(ast.parse("import datetime\n")) != []
    assert world_rule_faults(ast.parse("value = random.random()\n")) != []
