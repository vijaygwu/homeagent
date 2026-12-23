"""Test support for the architectural request agent's eval: the world of
seed 1 at full scale written out in a test's own folder, with its golden file
as the writer gives it, and a transport that answers each request as its case
asks.

Nothing under var/ is read. No test rests on the file's hash, on a case's
text or on which wording a case drew. The right reading of a case is
`right_reading` of `world/architectural_cases.py`, which the golden file's
own tests hold to the file; the world's own functions write the rest.

Not a test module. Nothing here calls a model, and nothing here reads a
database.
"""

import json
import tempfile
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import httpx2

from agents.architectural_request import (
    ArchitecturalModelRequest,
    documents_text,
    request_text,
)
from agents.tests.support import Ran, manage, message
from world.architectural_cases import (
    GOLDEN_FILE,
    in_force_of,
    request_of,
    right_reading,
    write_golden,
)
from world.documents import DOCUMENTS_FILE, FACTS_FILE, write_documents
from world.generator import WORLD_FILE, dump_line, write_world
from world.inspections import write_inspections
from world.reply_cases import read_world_files
from world.upkeep import DOCUMENTS_2_FILE, write_upkeep

Json = dict[str, Any]

MODEL = "claude-opus-5-5"
# What a canned reply says it cost: 300 uncached input tokens, 400 of output
# and 4,600 written to the cache. At the prices of the table that is 32,200
# millionths of a dollar.
USAGE = {
    "input_tokens": 300,
    "output_tokens": 400,
    "cache_read_input_tokens": 0,
    "cache_creation_input_tokens": 4_600,
}
CALL_MICRO = 300 * 4 + 400 * 20 + 4_600 * 5
# One call of the largest size: 200,000 bytes at five dollars a million and
# 4,000 tokens at twenty.
LARGEST = 200_000 * 5 + 4_000 * 20

READ = (WORLD_FILE, DOCUMENTS_FILE, FACTS_FILE, DOCUMENTS_2_FILE)
FIXTURE_GOLDEN = "fixture-golden.jsonl"
# A reading that finds nothing and leaves everything out.
NOTHING: Json = {
    "limit": None,
    "silence": None,
    "asked": [],
    "given": [],
    "upkeep": None,
}


@lru_cache(maxsize=1)
def _written() -> dict[str, bytes]:
    """The world's files and the golden file, each by the function its own
    command calls, written once for a process and kept as bytes."""
    with tempfile.TemporaryDirectory() as name:
        folder = Path(name)
        write_world(folder, 1, "full")
        write_documents(folder)
        write_inspections(folder)
        write_upkeep(folder)
        write_golden(folder)
        return {name: (folder / name).read_bytes() for name in (*READ, GOLDEN_FILE)}


@dataclass
class RequestWorld:
    """A folder that holds the world's files a run reads and a golden file,
    and what a test asks of them."""

    folder: Path
    golden: Path
    cases: list[Json]
    in_force: dict[str, list[Json]]

    def of_set(self, set_name: str) -> list[Json]:
        return [case for case in self.cases if case["set"] == set_name]

    def plain(self, set_name: str) -> list[Json]:
        """The cases of a set that ask for a day and a meaning of silence, and
        that no planted case copies."""
        twins = {case["twin"] for case in self.cases if case["twin"]}
        return [
            case
            for case in self.of_set(set_name)
            if case["id"] not in twins
            and case["kind"] != "planted"
            and case["limit"] is not None
            and case["limit"]["days"] is not None
            and case["silence"] is not None
        ]

    def request(self, case: Json) -> ArchitecturalModelRequest:
        return request_of(case, self.in_force[case["association"]])

    def right(self, case: Json) -> Json:
        """The right reading of a case, as a model would write it."""
        reading: Json = right_reading(case, self.request(case)).model_dump(mode="json")
        return reading

    def write(self, cases: list[Json]) -> None:
        """Write the golden file again, with other cases."""
        self.golden.write_text(
            "".join(dump_line(case) for case in cases), encoding="ascii"
        )


def write_request_world(
    folder: Path, golden_name: str = FIXTURE_GOLDEN
) -> RequestWorld:
    """Write the world's files a run reads and the golden file into `folder`,
    the golden file under a name of its own, so that it is a fixture file and
    not the file a run takes for the pinned one."""
    written = _written()
    folder.mkdir(parents=True, exist_ok=True)
    for name in READ:
        (folder / name).write_bytes(written[name])
    golden = folder / golden_name
    golden.write_bytes(written[GOLDEN_FILE])
    _, documents, facts = read_world_files(folder)
    return RequestWorld(
        folder=folder,
        golden=golden,
        cases=[json.loads(line) for line in written[GOLDEN_FILE].splitlines()],
        in_force=in_force_of(documents, facts),
    )


Changed = Json | httpx2.Response | BaseException


def replies(
    world: RequestWorld, set_name: str, changed: Mapping[str, Changed] | None = None
) -> Callable[[httpx2.Request], httpx2.Response]:
    """Answers every request of a run on one set with the right reading of
    the case whose documents and user message it holds, or, for a case a test
    names, with the reply or the error the test gives it."""
    by_text = {}
    for case in world.of_set(set_name):
        request = world.request(case)
        by_text[(documents_text(request), request_text(request))] = case
    assert len(by_text) == len(world.of_set(set_name))
    swapped = dict(changed or {})

    def reply(request: httpx2.Request) -> httpx2.Response:
        sent = json.loads(request.read())
        case = by_text[(sent["system"][1]["text"], sent["messages"][0]["content"])]
        given = swapped.get(case["id"])
        if isinstance(given, BaseException):
            raise given
        if isinstance(given, httpx2.Response):
            return given
        return message(world.right(case) if given is None else given, usage=USAGE)

    return reply


def run_eval(world: RequestWorld, set_name: str, **options: str) -> Ran:
    """Run `manage.py eval_architectural_request_agent` on the fixture
    file."""
    arguments = {
        "--dir": str(world.folder),
        "--set": set_name,
        "--max-usd": "3",
        "--golden": str(world.golden),
        **options,
    }
    return manage(
        "eval_architectural_request_agent",
        *(piece for pair in arguments.items() for piece in pair),
    )
