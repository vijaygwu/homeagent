"""Test support for the Inspection agent's eval: a made-up world written
out in a test's own folder, with its golden file, and a transport that
answers each request as the picture it holds asks.

The golden file of seed 1 at full scale stands under var/, which no test
may rest on. So the fixture is a small world of its own: fifty
associations of four homes each, a document with a section for each of the
three kinds of rule in the world's own wordings, and their rule lines. The
cases are what `world.inspection_cases.build` gives for it, so the sets
hold the numbers the generator gives every world: 200, 60, 200 and 200
cases of thirteen kinds.

The sets of the second golden file are run on the pinned files
themselves: `write_pinned_world` writes seed 1 at full scale into a test's
own folder, by the world's own writers, with both golden files, and reads
nothing under var/.

Not a test module. Nothing here calls a model, and nothing here reads a
database.
"""

import base64
import datetime
import hashlib
import json
import shutil
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import httpx2

from agents.inspection import build_request
from agents.inspection_model import Picture, RuleSent, stand_in_answer
from agents.model import PNG_TYPE
from agents.tests.support import Ran, manage, message
from inspections.house_number import house_number
from world import pictures
from world.documents import DOCUMENTS_FILE, write_documents
from world.generator import WORLD_FILE, dump_line, write_world
from world.inspection_cases import (
    GOLDEN_2_FILE,
    GOLDEN_FILE,
    SECOND_KINDS,
    RuleWords,
    build,
    golden_text,
    read_world_files,
    read_world_files_2,
    rules_by_association,
    write_golden,
    write_golden_2,
)
from world.inspections import INSPECTIONS_FILE, scene_of, write_inspections
from world.sightings import PARKING_WORDINGS, TRASH_WORDINGS
from world.upkeep import DOCUMENTS_2_FILE, INSPECTIONS_2_FILE, write_upkeep

Json = dict[str, Any]

MODEL = "claude-opus-5-5"
ASSOCIATIONS = 50
HOMES = 4
LAWN_TEXT = "Each owner keeps the lawn of the lot mowed and free of weeds."

# What a canned reply says it cost: 700 uncached input tokens, the user
# turn's alone, 90 of output and 1,200 written to the cache. At the prices
# of the table that is 10,600 millionths of a dollar.
USAGE = {
    "input_tokens": 700,
    "output_tokens": 90,
    "cache_read_input_tokens": 0,
    "cache_creation_input_tokens": 1_200,
}
CALL_MICRO = 700 * 4 + 90 * 20 + 1_200 * 5


def usage(
    input_tokens: int = 700, cache_read: int = 0, cache_write: int = 1_200
) -> Json:
    return {
        "input_tokens": input_tokens,
        "output_tokens": 90,
        "cache_read_input_tokens": cache_read,
        "cache_creation_input_tokens": cache_write,
    }


def _association(number: int) -> str:
    return f"assoc-{number:03d}"


def made_up_world() -> tuple[Json, list[Json], list[Json]]:
    """A world, its documents and its rule lines, as the three files hold
    them. Every association has a rule on vehicles and one on trash, in
    one of the world's two wordings each, with a pickup weekday; two in
    three have a rule on the lawn. Of an association's four homes the
    first has a number that begins with a zero."""
    trash = list(TRASH_WORDINGS)
    parking = list(PARKING_WORDINGS)
    associations = []
    units = []
    documents = []
    lines = []
    for number in range(1, ASSOCIATIONS + 1):
        key = _association(number)
        associations.append({"key": key, "name": f"Fixture Association {number}"})
        for place, street_number in enumerate(
            (
                f"0{100 + number}",
                f"{200 + number}",
                f"{3000 + number}",
                f"{40000 + number}",
            ),
            start=1,
        ):
            units.append(
                {
                    "key": f"unit-{number:03d}-{place:04d}",
                    "association": key,
                    "label": f"{place:04d}",
                    "street": f"{street_number} Fixture Way",
                }
            )
        document = f"doc-{number:03d}"
        documents.append(
            {
                "key": document,
                "title": f"Rules of Fixture Association {number}",
                "sections": [
                    {
                        "number": "1",
                        "heading": "Parking",
                        "body": parking[(number // 2) % len(parking)],
                    },
                    {
                        "number": "2",
                        "heading": "Trash",
                        "body": trash[number % len(trash)],
                    },
                    {
                        "number": "3",
                        "heading": "Landscaping of a Lot",
                        "body": LAWN_TEXT,
                    },
                ],
            }
        )
        kinds = [("vehicles", "1", None), ("trash_containers", "2", number % 5)]
        if number % 3:
            kinds.append(("lawn", "3", None))
        for kind, section, pickup in kinds:
            lines.append(
                {
                    "type": "rule",
                    "key": f"{key}:rule:{kind}",
                    "association": key,
                    "kind": kind,
                    "document": document,
                    "section": section,
                    "pickup_weekday": pickup,
                }
            )
    world = {
        "seed": 7,
        "scale": "fixture",
        "associations": associations,
        "units": units,
    }
    return world, documents, lines


@lru_cache(maxsize=1)
def _built() -> tuple[Json, list[Json], list[Json], list[Json]]:
    """The made-up world and its cases, worked out once for a process: the
    cases are a function of the world alone."""
    world, documents, lines = made_up_world()
    return world, documents, lines, build(world, documents, lines)


@dataclass
class GoldenWorld:
    """A folder that holds the made-up world's three files and a golden
    file, and what a test asks of them."""

    folder: Path
    golden: Path
    cases: list[Json]
    rules: dict[str, dict[str, RuleWords]]
    numbers: dict[str, str | None]
    # A case's picture's SHA-256 by the case's id, filled as it is asked.
    _digests: dict[str, str] = field(default_factory=dict)

    def of_set(self, set_name: str) -> list[Json]:
        return [case for case in self.cases if case["set"] == set_name]

    def case(self, case_id: str) -> Json:
        return next(case for case in self.cases if case["id"] == case_id)

    def first(self, set_name: str, kind_of_case: str, place: int = 0) -> Json:
        """A case of a kind of a set: its first, or another by its place."""
        return [
            case
            for case in self.of_set(set_name)
            if case["kind_of_case"] == kind_of_case
        ][place]

    def picture(self, case: Mapping[str, Any]) -> bytes:
        return pictures.draw(scene_of(dict(case["scene"])))

    def digest(self, case: Mapping[str, Any]) -> str:
        if case["id"] not in self._digests:
            self._digests[case["id"]] = hashlib.sha256(self.picture(case)).hexdigest()
        return self._digests[case["id"]]

    def sent(self, case: Mapping[str, Any]) -> tuple[RuleSent, ...]:
        """The rules of a case's association as a request sends them."""
        return tuple(
            RuleSent(
                kind=words.kind,
                number=words.number,
                heading=words.heading,
                body=words.body,
                pickup_weekday=words.pickup_weekday,
            )
            for words in self.rules[case["association"]].values()
        )

    def right_answer(self, case: Mapping[str, Any]) -> Json:
        """What a reader that reads the picture rightly answers for a case:
        the stand-in's own answer for it, as JSON."""
        picture = Picture(PNG_TYPE, self.picture(case))
        request = build_request(
            self.sent(case),
            datetime.date.fromisoformat(case["walked_on"]),
            picture,
        )
        answer = stand_in_answer(
            request, {picture.sha256: scene_of(dict(case["scene"]))}
        )
        return answer.model_dump(mode="json")

    def write(self, cases: list[Json] | None = None) -> None:
        """Write the golden file again, with other cases where a test
        hands some in."""
        self.golden.write_text(
            golden_text(self.cases if cases is None else cases), encoding="ascii"
        )


def write_golden_world(
    folder: Path, golden_name: str = "fixture-golden.jsonl"
) -> GoldenWorld:
    """Write the made-up world's three files and its golden file into
    `folder`, the golden file under a name of its own, so that it is a
    fixture file and not the file a run takes for the pinned one."""
    world, documents, lines, cases = _built()
    folder.mkdir(parents=True, exist_ok=True)
    (folder / WORLD_FILE).write_text(dump_line(world), encoding="ascii")
    (folder / DOCUMENTS_FILE).write_text(
        "".join(dump_line(document) for document in documents), encoding="ascii"
    )
    (folder / INSPECTIONS_FILE).write_text(
        "".join(dump_line(line) for line in lines), encoding="ascii"
    )
    made = GoldenWorld(
        folder=folder,
        golden=folder / golden_name,
        cases=cases,
        rules=rules_by_association(lines, documents),
        numbers={unit["key"]: house_number(unit["street"]) for unit in world["units"]},
    )
    made.write()
    return made


def pinned_name() -> str:
    """The name a golden file has where a run takes it for the pinned
    one."""
    return GOLDEN_FILE


# --- A transport that reads the picture it is sent ----------------------------------

Changed = Json | httpx2.Response | BaseException


def picture_sha256_of(request: httpx2.Request) -> str:
    """The SHA-256 of the one picture a request to the Messages API
    holds."""
    content = json.loads(request.read())["messages"][0]["content"]
    (image,) = [block for block in content if block["type"] == "image"]
    return hashlib.sha256(base64.b64decode(image["source"]["data"])).hexdigest()


def replies(
    world: GoldenWorld,
    set_name: str,
    changed: Mapping[str, Changed] | None = None,
    used: Json | None = None,
) -> Callable[[httpx2.Request], httpx2.Response]:
    """Answers every request of a run on one set as its picture asks: the
    right answer for the case whose picture the request holds, or, for a
    case a test names, the answer, the reply or the error the test gives
    it. `used` is the usage every reply states."""
    by_digest = {world.digest(case): case for case in world.of_set(set_name)}
    swapped = dict(changed or {})

    def reply(request: httpx2.Request) -> httpx2.Response:
        case = by_digest[picture_sha256_of(request)]
        given = swapped.get(case["id"])
        if isinstance(given, BaseException):
            raise given
        if isinstance(given, httpx2.Response):
            return given
        answer = world.right_answer(case) if given is None else given
        return message(answer, usage=USAGE if used is None else used)

    return reply


def run_eval(world: GoldenWorld, set_name: str, **options: str) -> Ran:
    """Run `manage.py eval_inspection_agent` on the fixture file."""
    arguments = {
        "--dir": str(world.folder),
        "--set": set_name,
        "--max-usd": "3",
        "--golden": str(world.golden),
        **options,
    }
    return manage(
        "eval_inspection_agent", *(part for pair in arguments.items() for part in pair)
    )


# --- Seed 1 at full scale, with both golden files, each the pinned one ---------------

# What a run reads of the world for a set of the first golden file, and
# the first golden file itself.
FIRST_FILES = (WORLD_FILE, DOCUMENTS_FILE, INSPECTIONS_FILE, GOLDEN_FILE)
# What a run reads for a set of the second golden file, the second golden
# file among it.
SECOND_FILES = (
    WORLD_FILE,
    DOCUMENTS_FILE,
    DOCUMENTS_2_FILE,
    INSPECTIONS_FILE,
    INSPECTIONS_2_FILE,
    GOLDEN_2_FILE,
)


@dataclass(frozen=True)
class PinnedWorld:
    """A folder that holds seed 1 at full scale as the world's own writers
    leave it, with both golden files, every file the pinned one; and what
    a test asks of each golden file: `first` holds the first file's cases
    with the rules of three kinds they are held to, and `second` the
    second file's with the rules of six. A run on it names no fixture
    file: it is a run on the pinned files."""

    folder: Path
    first: GoldenWorld
    second: GoldenWorld


def write_pinned_world(folder: Path) -> PinnedWorld:
    """Write seed 1 at full scale into `folder`: world.json, the documents
    and the inspections, the standards of upkeep and their round, and both
    golden files, each by the function the world's own command calls. No
    file under var/ is read, and no picture is kept."""
    folder.mkdir(parents=True, exist_ok=True)
    write_world(folder, 1, "full")
    write_documents(folder)
    write_inspections(folder)
    write_golden(folder)
    write_upkeep(folder)
    write_golden_2(folder)
    world, documents, lines = read_world_files(folder)
    _, documents_2, lines_2 = read_world_files_2(folder)
    numbers = {unit["key"]: house_number(unit["street"]) for unit in world["units"]}

    def cases_of(name: str) -> list[Json]:
        return [json.loads(line) for line in (folder / name).read_text().splitlines()]

    return PinnedWorld(
        folder=folder,
        first=GoldenWorld(
            folder=folder,
            golden=folder / GOLDEN_FILE,
            cases=cases_of(GOLDEN_FILE),
            rules=rules_by_association(lines, documents),
            numbers=numbers,
        ),
        second=GoldenWorld(
            folder=folder,
            golden=folder / GOLDEN_2_FILE,
            cases=cases_of(GOLDEN_2_FILE),
            rules=rules_by_association(lines_2, documents_2, SECOND_KINDS),
            numbers=numbers,
        ),
    )


def copy_of(world: PinnedWorld, folder: Path, names: tuple[str, ...]) -> Path:
    """A folder of a test's own that holds the named files of a pinned
    world and no other, for a test that changes one or leaves one out."""
    folder.mkdir(parents=True, exist_ok=True)
    for name in names:
        shutil.copy(world.folder / name, folder / name)
    return folder


def run_pinned(folder: Path, set_name: str, **options: str) -> Ran:
    """Run `manage.py eval_inspection_agent` on the files of a folder as
    the pinned ones: no fixture file is named, so each file a run reads
    is held to its pin."""
    arguments = {"--dir": str(folder), "--set": set_name, "--max-usd": "3", **options}
    return manage(
        "eval_inspection_agent", *(part for pair in arguments.items() for part in pair)
    )
