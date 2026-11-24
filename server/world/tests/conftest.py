"""Generated worlds shared by the world tests. None of them needs a database."""

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from world.generator import EVENTS_FILE, WORLD_FILE, write_world


@dataclass(frozen=True)
class Written:
    """A world read back from the two files the generator wrote."""

    folder: Path
    world: dict[str, Any]
    # In file order, which is the order under test.
    events: list[dict[str, Any]]


def read_written(folder: Path) -> Written:
    world = json.loads((folder / WORLD_FILE).read_bytes())
    lines = (folder / EVENTS_FILE).read_bytes().splitlines()
    return Written(folder, world, [json.loads(line) for line in lines])


def file_hashes(folder: Path) -> tuple[str, str]:
    """The SHA-256 of world.json and of events.jsonl in `folder`."""
    world = hashlib.sha256((folder / WORLD_FILE).read_bytes()).hexdigest()
    events = hashlib.sha256((folder / EVENTS_FILE).read_bytes()).hexdigest()
    return world, events


@pytest.fixture(scope="session")
def full_world(tmp_path_factory: pytest.TempPathFactory) -> Written:
    """Seed 1 at full scale, generated once per test run."""
    folder = tmp_path_factory.mktemp("world-full")
    write_world(folder, 1, "full")
    return read_written(folder)


@pytest.fixture(scope="session")
def small_world(tmp_path_factory: pytest.TempPathFactory) -> Written:
    """Seed 1 at small scale, generated once per test run."""
    folder = tmp_path_factory.mktemp("world-small")
    write_world(folder, 1, "small")
    return read_written(folder)
