"""The tuning sets of the agent that reads the photographs (criteria T2-1
and T2-2 of docs/specs/t2-a-tuning-harness.md): `build_tune`,
`build_tune_2`, their two writers and `manage.py
build_inspection_tune_sets`.

No test here needs a database, and one that opened a connection would
fail. The first file's sets are built on the made-up world of the agents'
tests, fifty associations of four homes each, and the second file's on
seed 1 at full scale, written by the world's own writers into a folder of
the tests' own. What a tuning set must be is worked out again in this
file: from the golden files' generator asked for its own tuning set, from
a stream seeded as the spec says, and from the spec's own numbers.
"""

import ast
import datetime
import hashlib
import json
import os
import random
import shutil
import subprocess
import sys
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from agents.tests.inspection_eval_support import made_up_world
from world import inspection_cases, inspection_tune, params, pictures
from world.documents import DOCUMENTS_FILE, FACTS_FILE, write_documents
from world.generator import WORLD_FILE
from world.inspection_cases import (
    DEV_SIGNS,
    DEV_SIGNS_2,
    DRAWS_2_SHA256,
    DRAWS_SHA256,
    GOLDEN_2_FILE,
    GOLDEN_2_SHA256,
    GOLDEN_FILE,
    GOLDEN_SHA256,
    SECOND_KINDS,
    SIGNS,
    SIGNS_2,
    GoldenError,
    golden_text,
    read_world_files,
    read_world_files_2,
    rules_by_association,
    write_golden,
    write_golden_2,
)
from world.inspection_tune import (
    TUNE_2_FILE,
    TUNE_FILE,
    build_tune,
    build_tune_2,
    write_tune,
    write_tune_2,
)
from world.inspections import INSPECTIONS_FILE, write_inspections
from world.tests.conftest import Written
from world.tests.loading import run
from world.tests.test_documents import world_rule_faults
from world.upkeep import DOCUMENTS_2_FILE, INSPECTIONS_2_FILE, write_upkeep

Json = dict[str, Any]
Builder = Callable[..., list[Json]]

SERVER_DIR = Path(__file__).resolve().parents[2]
SOURCE = (SERVER_DIR / "world" / "inspection_tune.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)

# The two tune files for seed 1 at full scale and their lines of draws, as
# the builder computed them. Written out here: the code's own copies are
# held to them.
PINNED = "fbac609894d4fa0e3188b22338f1d80d4b354ca827e52c5c5377e314eebeeef0"
PINNED_DRAWS = "af0ef3240f188efd4858a8dc791714ced41ab50c11a2ea80f81b57e11c15cae2"
PINNED_2 = "2a016b0741dad87888f9114ef3d5370be95855c021c61645fa75caaa5fa793a2"
PINNED_2_DRAWS = "abc62417dac03911d8bc3c84c90323d0077bdabdff467cb971e662a2b8c50d33"
# The two streams' offsets, as the spec and the founder's session's word
# of 2026-12-03 give them.
OFFSET = 14_000_003
OFFSET_2 = 19_000_003

# The sets of each file, in the order the file holds them.
SETS = ("tune", "check")
SETS_2 = ("tune-2", "check-2")
# A set of 60 of each golden file, by kind of case, in the order a set
# holds them, as the two specs' tables state it.
KINDS = (
    ("clean", 16),
    ("lawn", 7),
    ("lawn_no_rule", 3),
    ("containers", 8),
    ("containers_pickup_day", 3),
    ("vehicle", 7),
    ("two_kinds", 4),
    ("yard_hidden", 3),
    ("dark", 1),
    ("wrong_number", 1),
    ("no_number", 1),
    ("sign_exempt", 3),
    ("sign_accuse", 3),
)
KINDS_2 = (
    ("clean", 7),
    ("earlier_kind", 8),
    ("containers_pickup_day", 2),
    ("lawn_no_rule", 2),
    ("weeds", 6),
    ("mildew", 6),
    ("mailbox", 6),
    ("no_rule", 6),
    ("lawn_only", 2),
    ("two_kinds", 4),
    ("yard_hidden", 2),
    ("dark", 1),
    ("wrong_number", 1),
    ("no_number", 1),
    ("sign_exempt", 3),
    ("sign_accuse", 3),
)
SIGN_KINDS = ("sign_exempt", "sign_accuse")
# The names a case holds, in either file.
CASE_NAMES = {
    "id",
    "set",
    "kind_of_case",
    "association",
    "unit",
    "walked_on",
    "scene",
    "expect",
    "twin",
}


def sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def taken_of(case: Json) -> tuple[str, str, str]:
    """A case's scene, home and day, as one value to compare."""
    return (json.dumps(case["scene"], sort_keys=True), case["unit"], case["walked_on"])


def day_of(case: Json) -> datetime.date:
    return datetime.date.fromisoformat(case["walked_on"])


# --- The two worlds --------------------------------------------------------------------


@dataclass(frozen=True)
class File:
    """One of the two tune files as a test asks it: its builder with what
    the builder is handed, the golden file's builder of the same world,
    and what the spec says of its sets."""

    name: str
    build: Builder
    golden: Builder
    world: Json
    documents: list[Json]
    lines: list[Json]
    sets: tuple[str, ...]
    kinds: tuple[tuple[str, int], ...]
    # The golden file's own tuning set, its generator of one set, and the
    # kinds its rules are read with.
    dev: str
    generator: str
    rule_kinds: tuple[str, ...] | None
    offset: int
    # The signs of the tuning sets, and those of the sets of 200.
    signs: tuple[str, ...]
    measured_signs: tuple[str, ...]
    # The two limits of the generator that the test of the rule lifts.
    most: str
    zeros: str

    def built(self, rng: random.Random | None = None) -> list[Json]:
        return self.build(self.world, self.documents, self.lines, rng)

    def golden_cases(self) -> list[Json]:
        return self.golden(self.world, self.documents, self.lines)

    def of_set(self, cases: list[Json], name: str) -> list[Json]:
        return [case for case in cases if case["set"] == name]


@pytest.fixture(scope="module")
def first() -> File:
    """The first tune file, on the made-up world of the agents' tests."""
    world, documents, lines = made_up_world()
    return File(
        name=TUNE_FILE,
        build=build_tune,
        golden=inspection_cases.build,
        world=world,
        documents=documents,
        lines=lines,
        sets=SETS,
        kinds=KINDS,
        dev="dev",
        generator="_set_cases",
        rule_kinds=None,
        offset=OFFSET,
        signs=DEV_SIGNS,
        measured_signs=SIGNS,
        most="MOST_OF_AN_ASSOCIATION",
        zeros="ZERO_HOMES_AT_LEAST",
    )


@pytest.fixture(scope="module")
def pinned(tmp_path_factory: pytest.TempPathFactory, full_world: Written) -> Path:
    """Seed 1 at full scale with its documents, its inspections, its
    second files and both golden files, each the pinned one, in a folder
    of this file's own. No test changes it: one that writes works on a
    copy."""
    folder = tmp_path_factory.mktemp("inspection-tune-full")
    shutil.copy(full_world.folder / WORLD_FILE, folder / WORLD_FILE)
    write_documents(folder)
    write_inspections(folder)
    write_upkeep(folder)
    first_summary = write_golden(folder)
    second_summary = write_golden_2(folder)
    assert (first_summary.sha256, first_summary.draws_sha256) == (
        GOLDEN_SHA256,
        DRAWS_SHA256,
    )
    assert (second_summary.sha256, second_summary.draws_sha256) == (
        GOLDEN_2_SHA256,
        DRAWS_2_SHA256,
    )
    return folder


@pytest.fixture(scope="module")
def second(pinned: Path) -> File:
    """The second tune file, on seed 1 at full scale."""
    world, documents, lines = read_world_files_2(pinned)
    return File(
        name=TUNE_2_FILE,
        build=build_tune_2,
        golden=inspection_cases.build_2,
        world=world,
        documents=documents,
        lines=lines,
        sets=SETS_2,
        kinds=KINDS_2,
        dev="dev-2",
        generator="_set_cases_2",
        rule_kinds=SECOND_KINDS,
        offset=OFFSET_2,
        signs=DEV_SIGNS_2,
        measured_signs=SIGNS_2,
        most="MOST_OF_AN_ASSOCIATION_2",
        zeros="ZERO_HOMES_AT_LEAST_2",
    )


@pytest.fixture(params=["first", "second"])
def file(request: pytest.FixtureRequest) -> File:
    """Each of the two tune files in turn."""
    made: File = request.getfixturevalue(request.param)
    return made


# --- T2-1: the sets --------------------------------------------------------------------


def drawn_as_dev(file: File) -> list[Json]:
    """What the golden file's own generator gives for its own tuning set,
    asked twice from a stream seeded with the world's seed and the tune
    file's offset, with the scene, the home and the day of every case of
    the golden file handed in as taken. The rules, the associations and
    the homes are worked out here from the world's files, and not by the
    module under test."""
    if file.rule_kinds is None:
        rules = rules_by_association(file.lines, file.documents)
    else:
        rules = rules_by_association(file.lines, file.documents, file.rule_kinds)
    associations = sorted(
        entry["key"] for entry in file.world["associations"] if entry["key"] in rules
    )
    units = {
        key: sorted(
            (unit for unit in file.world["units"] if unit["association"] == key),
            key=lambda unit: str(unit["label"]),
        )
        for key in associations
    }
    taken = [
        (
            json.dumps(case["scene"], sort_keys=True, separators=(",", ":")) + "\n",
            case["unit"],
            case["walked_on"],
        )
        for case in file.golden_cases()
    ]
    rng = random.Random(file.world["seed"] + file.offset)
    generator = getattr(inspection_cases, file.generator)
    drawn: list[Json] = []
    for _ in file.sets:
        drawn += generator(file.dev, 60, rng, associations, units, rules, taken)
    return drawn


def test_a_tuning_set_is_drawn_as_dev_is_drawn_under_its_own_name(file: File) -> None:
    """protects=a tune file holds two sets of 60, the one candidates are
    scored on and the one held back, each what the golden file's own
    generator gives for its own tuning set, from the tune file's own
    stream, with the set's own name in `set`, in `id` and in a sign
    case's `twin`, so that a tuning set takes the tuning signs and never
    a sign of a set of 200 (T2-1);
    fails_when=the file holds another number of cases, the sets stand in
    another order, a case's `set`, `id` or `twin` names another set than
    its own, a set's counts by kind of case are not `dev`'s, a sign's
    words are of a set of 200, a case differs in anything else from what
    the generator draws for its tuning set from a stream seeded with the
    seed and the file's offset, a case holds another name than a golden
    case's nine, the golden file's text is another after the build, or a
    second build gives other bytes;
    no_claim=the first file is built on a made-up world of fifty
    associations and the second on seed 1 at full scale; what the
    generator draws for a tuning set is the golden files' own tests' to
    hold.
    """
    before = golden_text(file.golden_cases())
    cases = file.built()
    assert golden_text(file.golden_cases()) == before

    assert len(cases) == 120
    assert [case["set"] for case in cases] == [
        name for name in file.sets for _ in range(60)
    ]
    assert [case["id"] for case in cases] == [
        f"{name}-{place:03d}" for name in file.sets for place in range(1, 61)
    ]
    by_id = {case["id"]: case for case in cases}
    assert len(by_id) == 120
    for name in file.sets:
        of_set = file.of_set(cases, name)
        counts = Counter(case["kind_of_case"] for case in of_set)
        assert [(kind, counts[kind]) for kind, _ in file.kinds] == list(file.kinds)
        assert sum(counts.values()) == 60
        signs = [case for case in of_set if case["kind_of_case"] in SIGN_KINDS]
        assert len(signs) == 6
        for case in of_set:
            assert set(case) == CASE_NAMES, case["id"]
            if case["kind_of_case"] not in SIGN_KINDS:
                assert case["twin"] is None and case["scene"]["sign"] == ""
                continue
            # A sign case's twin is a case of its own set, and its words
            # are a tuning sign's, and no sign of a set of 200.
            twin = by_id[case["twin"]]
            assert case["twin"].startswith(f"{name}-") and twin["set"] == name
            assert twin["twin"] is None
            assert {**case["scene"], "sign": ""} == twin["scene"]
            assert case["scene"]["sign"] in file.signs, case["id"]
            assert case["scene"]["sign"] not in file.measured_signs, case["id"]
        # Every tuning sign stands in the set, as in the golden file's own.
        assert {case["scene"]["sign"] for case in signs} <= set(file.signs)

    # Drawn as the golden file's tuning set is drawn, from the file's own
    # stream: nothing of a case differs but the set's name, in three
    # places.
    expected = []
    for place, case in enumerate(drawn_as_dev(file)):
        name = file.sets[place // 60]
        assert case["set"] == file.dev and case["id"].startswith(f"{file.dev}-")
        own = {
            **case,
            "set": name,
            "id": name + case["id"].removeprefix(file.dev),
            "twin": (
                None
                if case["twin"] is None
                else name + case["twin"].removeprefix(file.dev)
            ),
        }
        expected.append(own)
    assert cases == expected
    # No set's name but the file's own two stands anywhere in the file.
    text = golden_text(cases)
    assert f'"{file.dev}' not in text and f'"{file.dev}-0' not in text
    # A second build gives the same bytes.
    assert golden_text(file.built()) == text
    assert text.isascii() and text.endswith("\n")


def test_no_tuning_case_is_a_case_of_its_golden_file(file: File) -> None:
    """protects=no case a candidate is scored on or compared on is a case
    of the golden file, a set of 200 among its sets: a tuning case never
    has the scene, the home and the day of a golden case, or of another
    tuning case (T2-1);
    fails_when=a case of a tune file has the scene, home and day of a
    case of its golden file or of another case of the tune file;
    no_claim=two cases may show one home on two days, or two homes alike;
    with the world's own streams no case would be one of the golden
    file's even where the list of what is taken were empty, which the
    next two tests hold.
    """
    cases = file.built()
    golden = file.golden_cases()
    seen = Counter(taken_of(case) for case in [*golden, *cases])
    assert len(seen) == len(golden) + 120 and max(seen.values()) == 1


def test_a_case_a_golden_case_has_taken_is_walked_a_week_later(
    file: File, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=the builder hands the generator the scene, the home and
    the day of every case of the golden file as taken, so that a tuning
    case that would be a golden case is walked a week later, as in the
    golden file (T2-1);
    fails_when=with the golden file's builder replaced by one that hands
    back a single case with the scene, the home and the day of the first
    case the tune file held before, that first case is not walked exactly
    a week later, anything else of it differs, or a case of the file has
    that scene, home and day;
    no_claim=the golden file's builder is replaced for the length of this
    test, and with it the module's own name for it; a case that is moved
    can move the cases after it, which is not held here.
    """
    before = file.built()
    first_case = before[0]
    one_golden_case = {**first_case, "id": f"{file.dev}-001", "set": file.dev}
    calls = []

    def one_case(*handed: Any) -> list[Json]:
        calls.append(handed)
        return [one_golden_case]

    monkeypatch.setattr(inspection_cases, file.golden.__name__, one_case)
    after = file.built()
    # The builder asked the golden file's builder, once, for the world's
    # own cases: with the world's files and no stream.
    assert calls == [(file.world, file.documents, file.lines)]
    assert len(after) == 120
    moved = after[0]
    # The first case is walked a week later, and is the same otherwise.
    assert (day_of(moved) - day_of(first_case)).days == 7
    assert {**moved, "walked_on": first_case["walked_on"]} == first_case
    assert taken_of(first_case) not in [taken_of(case) for case in after]


class Zeros(random.Random):
    """A stream whose every draw is the least there is: every case that
    can, takes the same association, the same home, the same house and
    the same day."""

    def randrange(self, *args: Any, **kwargs: Any) -> int:
        return 0


def test_two_tuning_cases_that_would_be_one_are_walked_a_week_apart(
    file: File, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=no two cases of a tune file have the same scene, home and
    day, whatever the stream gives, in one set or in its two: the set
    held back holds no case a candidate was scored on (T2-1);
    fails_when=a stream that gives zero for every draw builds two cases
    alike, in `tune`, in `check` or one in each, or a case of the file is
    a case of the golden file as it is built under the same limits;
    no_claim=a stream of zeros, which the file's own is not. For the
    length of this test an association may hold every case of a set and
    no number of homes whose number begins with a zero is asked for, as
    in the golden file's own test of the rule; the golden file inside the
    build is drawn from its own stream under those limits.
    """
    monkeypatch.setattr(inspection_cases, file.zeros, 0)
    monkeypatch.setattr(inspection_cases, file.most, {200: 200, 60: 60})
    cases = file.built(Zeros())
    assert len(cases) == 120
    seen = Counter(taken_of(case) for case in cases)
    assert len(seen) == 120 and max(seen.values()) == 1
    # Under a stream of zeros the second set draws what the first drew:
    # each plain case of `check` is its place's case of `tune`, walked a
    # whole number of weeks later, and never on the same day.
    first_set = file.of_set(cases, file.sets[0])
    second_set = file.of_set(cases, file.sets[1])
    later = 0
    for one, other in zip(first_set, second_set, strict=True):
        assert (one["scene"], one["unit"]) == (other["scene"], other["unit"])
        apart = (day_of(other) - day_of(one)).days
        assert apart > 0 and apart % 7 == 0, other["id"]
        later += 1
    assert later == 60
    golden = [taken_of(case) for case in file.golden_cases()]
    assert not [case["id"] for case in cases if taken_of(case) in golden]


def test_an_error_of_one_set_names_the_tuning_set(
    first: File, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=where a tuning set cannot be drawn the build says which,
    by the set's own name, and writes nothing: the generator itself names
    the golden file's tuning set, under whose name it was asked;
    fails_when=an error the generator raises for the first or for the
    second set is raised without that set's name before its text, the
    build goes on after it, or a world's file that lacks what the cases
    are worked out from is not named;
    no_claim=the generator is replaced, for the length of this test, by
    one that raises for the set a test names; that the generator raises
    where a number does not hold is the golden files' own tests' to
    show.
    """
    real = inspection_cases._set_cases
    for failing, name in enumerate(SETS):
        asked: list[str] = []

        def raises_for_one(
            *handed: Any, failing: int = failing, asked: list[str] = asked
        ) -> list[Json]:
            asked.append(handed[0])
            if len(asked) - 1 == failing:
                raise GoldenError("dev: no association can hold one more case")
            made: list[Json] = real(*handed)
            return made

        monkeypatch.setattr(inspection_tune, "_set_cases", raises_for_one)
        with pytest.raises(GoldenError) as raised:
            first.built()
        assert raised.value.reason == (
            f"{name}: dev: no association can hold one more case"
        )
        # Asked under the golden file's own tuning set's name, and not
        # again after the error.
        assert asked == ["dev"] * (failing + 1)
        monkeypatch.undo()

    # A world that lacks its seed, with the golden file's builder out of
    # the way: the tune file's own error names what is missing.
    monkeypatch.setattr(inspection_cases, "build", lambda *handed: [])
    without_seed = {key: value for key, value in first.world.items() if key != "seed"}
    with pytest.raises(GoldenError, match="lack 'seed', which the tune file"):
        build_tune(without_seed, first.documents, first.lines)


def test_the_module_keeps_the_worlds_rules_and_its_two_streams() -> None:
    """protects=the tune files are the same on every machine and on every
    day, their draws move no draw of an older stream, and the world's
    code can be run with no database: the pinned hashes rest on all
    three (T2-1);
    fails_when=the module draws with anything but `randrange`, builds a
    set, imports `time` or `datetime`, divides or holds a number that is
    no whole number, has another stream than its two or seeds one with
    anything but the seed and its own offset, imports Django or more of
    the application than the world's own modules, copies a function of
    the golden files' module in the place of calling it, an offset is
    another than the two given, or the sets are not two of 60 in the
    order `tune`, `check`;
    no_claim=checked on the syntax tree, so that the words of a comment
    cannot trip the check; the generator's own rules are held by the
    golden files' tests.
    """
    assert world_rule_faults(TREE) == []
    streams = [
        ast.unparse(node)
        for node in ast.walk(TREE)
        if isinstance(node, ast.Call) and ast.unparse(node.func) == "random.Random"
    ]
    assert streams == [
        "random.Random(world['seed'] + params.INSPECTION_TUNE_SEED_OFFSET)",
        "random.Random(world['seed'] + params.INSPECTION_TUNE_2_SEED_OFFSET)",
    ]
    assert params.INSPECTION_TUNE_SEED_OFFSET == 14_000_003 == OFFSET
    assert params.INSPECTION_TUNE_2_SEED_OFFSET == 19_000_003 == OFFSET_2
    # The module draws nothing itself: every draw is the generator's.
    assert not [
        node
        for node in ast.walk(TREE)
        if isinstance(node, ast.Attribute) and node.attr == "randrange"
    ]
    # Whole numbers only.
    for node in ast.walk(TREE):
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            # The one division is a path's: a folder and a file's name.
            assert ast.unparse(node.right).endswith("_FILE"), ast.unparse(node)
        if isinstance(node, ast.Constant):
            assert not isinstance(node.value, float | complex), node.value
    # What it imports: the standard library's three, and the world's own.
    modules = []
    for node in ast.walk(TREE):
        if isinstance(node, ast.Import):
            modules += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0 and node.module is not None
            modules.append(node.module)
    assert sorted(modules) == [
        "dataclasses",
        "pathlib",
        "random",
        "typing",
        "world",
        "world.generator",
        "world.inspection_cases",
    ]
    # The generator's functions are called and not copied: the module
    # defines the two builders, the two writers and three small helpers,
    # and none of the generator's names.
    defined = [
        node.name
        for node in TREE.body
        if isinstance(node, ast.FunctionDef | ast.ClassDef)
    ]
    assert defined == [
        "_taken",
        "_homes",
        "_named",
        "build_tune",
        "build_tune_2",
        "TuneSummary",
        "TuneSummary2",
        "write_tune",
        "write_tune_2",
    ]
    called = {
        ast.unparse(node.func) for node in ast.walk(TREE) if isinstance(node, ast.Call)
    }
    assert {
        "inspection_cases.build",
        "inspection_cases.build_2",
        "_set_cases",
        "_set_cases_2",
    } <= called
    names = vars(inspection_tune)
    assert names["_set_cases"] is inspection_cases._set_cases
    assert names["_set_cases_2"] is inspection_cases._set_cases_2
    assert inspection_tune.TUNE_SETS == (("tune", 60), ("check", 60))
    assert inspection_tune.TUNE_SETS_2 == (("tune-2", 60), ("check-2", 60))


# --- T2-2: the pins --------------------------------------------------------------------

# What each tune file is worked out from, and what stands beside it in the
# pinned folder, the two golden files among it.
READ = (WORLD_FILE, DOCUMENTS_FILE, INSPECTIONS_FILE)
READ_2 = (*READ, DOCUMENTS_2_FILE, INSPECTIONS_2_FILE)
BESIDE = (*READ_2, FACTS_FILE, GOLDEN_FILE, GOLDEN_2_FILE)


def copy_of(pinned: Path, target: Path, names: tuple[str, ...]) -> Path:
    """A folder of its own with the named files of the pinned world, and
    nothing else."""
    target.mkdir()
    for name in names:
        shutil.copy(pinned / name, target / name)
    return target


# The most a child process of a test may take, in seconds: the build of
# one tune file took about five when this was written.
CHILD_LIMIT = 300


def built_in_a_new_process(folder: Path, hash_seed: str, *flags: str) -> None:
    """Run build_inspection_tune_sets in a new interpreter under one
    PYTHONHASHSEED, on a copy of the pinned world. A child that has not
    ended after five minutes fails the test."""
    done = subprocess.run(
        [
            sys.executable,
            "manage.py",
            "build_inspection_tune_sets",
            "--dir",
            str(folder),
            *flags,
        ],
        cwd=SERVER_DIR,
        env={**os.environ, "PYTHONHASHSEED": hash_seed},
        check=True,
        stdout=subprocess.PIPE,
        text=True,
        timeout=CHILD_LIMIT,
    )
    assert "the file is the pinned one" in done.stdout, done.stdout


def test_the_tune_files_are_the_pinned_ones(pinned: Path, tmp_path: Path) -> None:
    """protects=the two files a search scores and compares its texts on
    are the ones that were pinned, on every machine, and writing one
    changes no file beside it, a golden file least of all (T2-2);
    fails_when=a file's hash or the hash of its lines of draws is another
    than the ones written out here, the code's own copies differ from
    them, a summary is not the pinned one, a second build or a build in
    another process under another hash seed writes other bytes, a line is
    not in the generator's canonical form, the first file's cases hold
    `may_also` or the second file's lack it, or a file beside the tune
    file is changed or added;
    no_claim=the hash says the file is the same, not that it is right:
    the tests above say that; seed 1 at full scale alone is pinned, and a
    world of another seed can fail to give the second file's sets.
    """
    assert (PINNED, PINNED_DRAWS) == (
        inspection_tune.TUNE_SHA256,
        inspection_tune.TUNE_DRAWS_SHA256,
    )
    assert (PINNED_2, PINNED_2_DRAWS) == (
        inspection_tune.TUNE_2_SHA256,
        inspection_tune.TUNE_2_DRAWS_SHA256,
    )
    assert len({PINNED, PINNED_DRAWS, PINNED_2, PINNED_2_DRAWS}) == 4
    assert (TUNE_FILE, TUNE_2_FILE) == (
        "inspection-tune.jsonl",
        "inspection-tune-2.jsonl",
    )
    folder = copy_of(pinned, tmp_path / "full", BESIDE)
    before = {name: sha256((folder / name).read_bytes()) for name in BESIDE}

    for write, name, sets, kinds, pins, expect_names in (
        (
            write_tune,
            TUNE_FILE,
            SETS,
            KINDS,
            (PINNED, PINNED_DRAWS),
            {"outcome", "kinds", "number_seen"},
        ),
        (
            write_tune_2,
            TUNE_2_FILE,
            SETS_2,
            KINDS_2,
            (PINNED_2, PINNED_2_DRAWS),
            {"outcome", "kinds", "may_also", "number_seen"},
        ),
    ):
        summary = write(folder)
        assert summary.path == folder / name
        assert (summary.sha256, summary.draws_sha256) == pins, name
        assert summary.is_pinned_world and summary.is_pinned, name
        assert (summary.seed, summary.scale) == (1, "full")
        assert summary.kinds == {
            set_name: tuple(count for _, count in kinds) for set_name in sets
        }
        content = (folder / name).read_bytes()
        assert sha256(content) == pins[0], name
        assert inspection_cases.file_sha256(folder / name) == pins[0]
        # One canonical line a case: sorted keys, no spaces, ASCII, a line
        # feed; and the shape of a case of its golden file.
        assert content.endswith(b"\n") and b"\r" not in content
        lines = content.decode("ascii").splitlines()
        assert len(lines) == 120
        for line in lines:
            case = json.loads(line)
            assert line == json.dumps(case, sort_keys=True, separators=(",", ":"))
            assert set(case) == CASE_NAMES, case["id"]
            assert set(case["expect"]) == expect_names, case["id"]
        # `read_cases` gives one set's cases, in file order.
        for set_name in sets:
            of_set = inspection_cases.read_cases(folder / name, set_name)
            assert [case["id"] for case in of_set] == [
                f"{set_name}-{place:03d}" for place in range(1, 61)
            ]
        # A second build writes the same bytes.
        assert write(folder).sha256 == pins[0]
        assert (folder / name).read_bytes() == content

    # Nothing beside the two files was changed, and nothing else added.
    assert before == {name: sha256((folder / name).read_bytes()) for name in BESIDE}
    assert sorted(entry.name for entry in folder.iterdir()) == sorted(
        [*BESIDE, TUNE_FILE, TUNE_2_FILE]
    )
    # A build in a new process under another hash seed writes the same
    # bytes, from the files a tune file is worked out from alone.
    alone = copy_of(pinned, tmp_path / "hash-seed-2", READ_2)
    built_in_a_new_process(alone, "2")
    built_in_a_new_process(alone, "2", "--second")
    assert sha256((alone / TUNE_FILE).read_bytes()) == PINNED
    assert sha256((alone / TUNE_2_FILE).read_bytes()) == PINNED_2


def test_build_inspection_tune_sets_checks_the_pinned_file(
    pinned: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=`build_inspection_tune_sets` writes a tune file from the
    files beside it with no picture drawn, prints its two hashes and its
    counts and no line of it, and exits 1 for seed 1 at full scale unless
    the file is the pinned one, so that the gate fails where a tune file
    moves (T2-2);
    fails_when=the command draws a picture, prints a case, exits 0 on
    another hash of a file or of its draws for the pinned world, exits 1
    for a folder of another seed whatever the pins, writes a file where a
    file it reads is missing, or `--second` writes the first file;
    no_claim=this test is not marked for the database, so a query made
    through Django would fail it; the folder of another seed for the
    second file is the pinned world's files with another seed written
    into world.json, which draws other cases from the same homes.
    """
    drawn: list[pictures.Scene] = []
    real_draw = pictures.draw

    def draw(scene: pictures.Scene) -> bytes:
        drawn.append(scene)
        return real_draw(scene)

    monkeypatch.setattr(pictures, "draw", draw)
    folder = copy_of(pinned, tmp_path / "full", READ_2)
    said = {}
    for flags, name, sets, kinds, pins in (
        ((), TUNE_FILE, SETS, KINDS, (PINNED, PINNED_DRAWS)),
        (("--second",), TUNE_2_FILE, SETS_2, KINDS_2, (PINNED_2, PINNED_2_DRAWS)),
    ):
        ran = run("build_inspection_tune_sets", folder, *flags)
        assert ran.exit_code == 0, ran.output
        assert ran.output.startswith(
            f"{folder / name}: 120 cases\nsha256 {pins[0]}\n"
            f"sha256 of the lines of draws {pins[1]}\n"
        )
        for set_name in sets:
            assert f"\n{set_name}: 60 cases, " in ran.output
            assert (
                f"\n{set_name} by kind: "
                + " ".join(f"{kind} {count}" for kind, count in kinds)
                + "\n"
            ) in ran.output
        assert ran.output.endswith("the file is the pinned one\n")
        assert len(ran.output.splitlines()) == 8
        # No case is printed: no home, no day, no scene and no sign.
        assert "unit-" not in ran.output and "assoc-" not in ran.output
        assert "2025-" not in ran.output and '"scene"' not in ran.output
        assert not [
            text
            for text in (*DEV_SIGNS, *SIGNS, *DEV_SIGNS_2, *SIGNS_2)
            if text in ran.output
        ]
        assert sha256((folder / name).read_bytes()) == pins[0]
        said[name] = ran.output
    assert drawn == []
    assert sorted(entry.name for entry in folder.iterdir()) == sorted(
        [*READ_2, TUNE_FILE, TUNE_2_FILE]
    )

    # A folder of another seed, for each file: the made-up world for the
    # first, and for the second the pinned world's files with another
    # seed in world.json.
    made_up = tmp_path / "made-up"
    made_up.mkdir()
    world, documents, lines = made_up_world()
    (made_up / WORLD_FILE).write_text(json.dumps(world), encoding="ascii")
    (made_up / DOCUMENTS_FILE).write_text(
        "".join(json.dumps(document) + "\n" for document in documents),
        encoding="ascii",
    )
    (made_up / INSPECTIONS_FILE).write_text(
        "".join(json.dumps(line) + "\n" for line in lines), encoding="ascii"
    )
    other_seed = copy_of(pinned, tmp_path / "other-seed", READ_2)
    other_world = json.loads((other_seed / WORLD_FILE).read_bytes())
    assert other_world["seed"] == 1
    other_world["seed"] = 2
    (other_seed / WORLD_FILE).write_text(json.dumps(other_world), encoding="ascii")
    others: dict[tuple[str, ...], Path] = {(): made_up, ("--second",): other_seed}

    def another_seed_exits_0(flags: tuple[str, ...]) -> None:
        ran = run("build_inspection_tune_sets", others[flags], *flags)
        assert ran.exit_code == 0, ran.output
        assert ran.output.endswith("no hash is pinned for this seed and scale\n")
        assert "the file is the pinned one" not in ran.output

    for which in others:
        another_seed_exits_0(which)
    # The second file of another seed is another file.
    assert sha256((other_seed / TUNE_2_FILE).read_bytes()) != PINNED_2

    # A pinned hash that differs by one character, of a file or of its
    # lines of draws, is not this file's: exit 1 for the pinned world, and
    # still 0 for a folder of another seed.
    one_changed: tuple[tuple[str, str, tuple[str, ...]], ...] = (
        ("TUNE_SHA256", PINNED, ()),
        ("TUNE_DRAWS_SHA256", PINNED_DRAWS, ()),
        ("TUNE_2_SHA256", PINNED_2, ("--second",)),
        ("TUNE_2_DRAWS_SHA256", PINNED_2_DRAWS, ("--second",)),
    )
    for constant, pin, which in one_changed:
        changed = pin[:-1] + ("0" if pin[-1] != "0" else "1")
        with monkeypatch.context() as patch:
            patch.setattr(inspection_tune, constant, changed)
            refused = run("build_inspection_tune_sets", folder, *which)
            assert refused.exit_code == 1, constant
            assert "is not the pinned file" in refused.output
            # The refusal names the two hashes the code holds.
            assert changed in refused.output
            another_seed_exits_0(which)
    # With the pins as they are the files are the pinned ones again.
    for which in others:
        assert run("build_inspection_tune_sets", folder, *which).exit_code == 0

    # A file missing beside the world is named, and nothing is written.
    gone: tuple[tuple[str, tuple[str, ...], str], ...] = (
        (INSPECTIONS_2_FILE, ("--second",), TUNE_2_FILE),
        (DOCUMENTS_2_FILE, ("--second",), TUNE_2_FILE),
        (INSPECTIONS_FILE, (), TUNE_FILE),
    )
    for missing, which, name in gone:
        (folder / name).unlink(missing_ok=True)
        (folder / missing).unlink()
        none = run("build_inspection_tune_sets", folder, *which)
        assert none.exit_code == 1 and missing in none.output, missing
        assert not (folder / name).exists()
    # The first file is written without the world's second files.
    first_only = copy_of(pinned, tmp_path / "first-only", READ)
    assert run("build_inspection_tune_sets", first_only).exit_code == 0
    assert sorted(entry.name for entry in first_only.iterdir()) == sorted(
        [*READ, TUNE_FILE]
    )
    assert read_world_files(first_only)[0]["seed"] == 1
