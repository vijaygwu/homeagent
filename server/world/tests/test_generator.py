"""The generator as a whole: the same seed gives the same bytes, nothing in
it can read a clock, a database or the network, and its draws come in the
order the spec fixes."""

import ast
import json
import os
import random
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from io import StringIO
from pathlib import Path
from typing import Any

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from faker import Faker
from hypothesis import given, settings
from hypothesis import strategies as st

from world import generator, params
from world.generator import (
    EVENTS_FILE,
    WORLD_FILE,
    build_events,
    build_world,
    dump_line,
    generate,
    write_world,
)
from world.tests.conftest import Written, file_hashes

SERVER_DIR = Path(__file__).resolve().parents[2]
GENERATOR_SOURCE = Path(generator.__file__).read_text()
PARAMS_SOURCE = Path(params.__file__).read_text()

# SHA-256 of world.json and events.jsonl for seed 1 at small scale, recorded
# from the generator when its rules were last changed on purpose.
SMALL_SEED_1_HASHES = (
    "b2d6231e98760927467777d5bd12929765287d62270cb636b8371acdf4bbb515",
    "c258cdfa430039730674cdc4b58c4a9f021fd3983cb53106ef935c3c4aba16d5",
)


# Same seed, same bytes


def _run_command(
    folder: Path, seed: int, scale: str, hash_seed: str
) -> tuple[str, str]:
    """Run generate_world in a new interpreter under one PYTHONHASHSEED and
    return the SHA-256 of the two files it wrote."""
    subprocess.run(
        [
            sys.executable,
            "manage.py",
            "generate_world",
            "--seed",
            str(seed),
            "--scale",
            scale,
            "--out",
            str(folder),
        ],
        cwd=SERVER_DIR,
        env={**os.environ, "PYTHONHASHSEED": hash_seed},
        check=True,
        stdout=subprocess.DEVNULL,
    )
    return file_hashes(folder)


def _string_hash(hash_seed: str) -> str:
    """What a new interpreter under `hash_seed` gives for hash("homeagent")."""
    done = subprocess.run(
        [sys.executable, "-c", "print(hash('homeagent'))"],
        env={**os.environ, "PYTHONHASHSEED": hash_seed},
        check=True,
        stdout=subprocess.PIPE,
        text=True,
    )
    return done.stdout.strip()


def test_generator_deterministic(tmp_path: Path, full_world: Written) -> None:
    """protects=the same seed gives the same bytes;
    fails_when=hashes differ across two runs or two hash seeds;
    no_claim=holds for a fixed `uv.lock` and Python 3.13 only.
    """
    # The two hash seeds really do change how strings hash in a child process.
    assert _string_hash("1") != _string_hash("2")

    first = _run_command(tmp_path / "first", 1, "full", "1")
    second = _run_command(tmp_path / "second", 1, "full", "1")
    other_hash_seed = _run_command(tmp_path / "other", 1, "full", "2")
    assert second == first
    assert other_hash_seed == first
    # The world the other full-scale tests read is this same world.
    assert file_hashes(full_world.folder) == first

    seed_2 = _run_command(tmp_path / "seed-2", 2, "full", "1")
    assert seed_2[0] != first[0]
    assert seed_2[1] != first[1]


def test_small_world_bytes_are_pinned(small_world: Written) -> None:
    """Seed 1 at small scale still gives the recorded bytes: a moved draw, a
    changed parameter or template, or another Faker version shows up here."""
    assert file_hashes(small_world.folder) == SMALL_SEED_1_HASHES


@settings(max_examples=20, deadline=None)
@given(seed=st.integers(min_value=0, max_value=2**32 - 1))
def test_small_world_repeats_for_any_seed(seed: int) -> None:
    """For 20 random seeds at small scale, two generator runs give equal
    hashes."""
    with (
        tempfile.TemporaryDirectory() as first,
        tempfile.TemporaryDirectory() as second,
    ):
        write_world(Path(first), seed, "small")
        write_world(Path(second), seed, "small")
        assert file_hashes(Path(first)) == file_hashes(Path(second))


def test_files_are_one_canonical_json_value_per_line(full_world: Written) -> None:
    """world.json is one line and events.jsonl one line per event, each the
    sorted, compact, ASCII form of its value with one trailing newline."""
    world_bytes = (full_world.folder / WORLD_FILE).read_bytes()
    assert world_bytes == dump_line(full_world.world).encode("ascii")
    assert world_bytes.count(b"\n") == 1

    events_bytes = (full_world.folder / EVENTS_FILE).read_bytes()
    assert events_bytes.endswith(b"\n")
    lines = events_bytes.split(b"\n")[:-1]
    assert len(lines) == len(full_world.events)
    for line, event in zip(lines, full_world.events, strict=True):
        canonical = json.dumps(
            event, sort_keys=True, separators=(",", ":"), ensure_ascii=True
        )
        assert line == canonical.encode("ascii")


# No clock, database or network

BANNED_MODULES = ("django.db", "time", "socket", "urllib", "http")
# datetime.now, date.today and random.random, by the name that is called.
BANNED_CALLS = ("now", "today", "utcnow", "random")


def imported_modules(source: str) -> list[str]:
    """Every module an import statement in `source` names or reaches into."""
    names: list[str] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            names.append(module)
            names += [f"{module}.{alias.name}" for alias in node.names]
    return names


def called_names(source: str) -> list[str]:
    """What `source` calls, as written: "rng.randrange", "date", "len"."""
    tree = ast.parse(source)
    return [
        ast.unparse(node.func) for node in ast.walk(tree) if isinstance(node, ast.Call)
    ]


def purity_faults(source: str) -> list[str]:
    """Each banned import and each banned call found in `source`."""
    faults = []
    for name in imported_modules(source):
        for banned in BANNED_MODULES:
            if name == banned or name.startswith(f"{banned}."):
                faults.append(f"imports {name}")
    for name in called_names(source):
        if name.rpartition(".")[2] in BANNED_CALLS:
            faults.append(f"calls {name}")
    return faults


def test_generator_is_pure() -> None:
    """protects=the generator cannot read a clock, a database or the network;
    fails_when=a banned import or call appears in `world/generator.py`;
    no_claim=a text check of one file; helpers it imports are not scanned.
    """
    assert purity_faults(GENERATOR_SOURCE) == []


@pytest.mark.parametrize(
    "line",
    [
        "from django.db import connection",
        "from django import db",
        "import django.db.models",
        "import time",
        "from time import monotonic",
        "import socket",
        "import urllib.request",
        "from urllib import request",
        "import http.client",
        "from http import client",
        "stamp = datetime.now()",
        "stamp = datetime.datetime.now(tz)",
        "day = date.today()",
        "value = random.random()",
        "value = rng.random()",
    ],
)
def test_purity_check_sees_each_banned_form(line: str) -> None:
    """The check behind test_generator_is_pure reports every banned import
    and call, however it is spelled."""
    assert purity_faults(f"import json\n{line}\n") != []


def test_purity_check_passes_what_the_generator_needs() -> None:
    """Seeding a Random and doing date arithmetic are not reported."""
    source = (
        "import random\n"
        "from datetime import date, timedelta\n"
        "rng = random.Random(1)\n"
        "day = date(2025, 1, 1) + timedelta(days=rng.randrange(730))\n"
    )
    assert purity_faults(source) == []


def test_generator_draws_only_with_the_allowed_calls() -> None:
    """generator.py seeds three Randoms and one Faker, calls nothing else in
    the random module, and uses only randrange, choice, shuffle and sample
    on `rng`, only randrange on `money` and on `bank`, and only the six
    named providers on `fake`."""
    calls = called_names(GENERATOR_SOURCE)

    def methods_on(receiver: str) -> set[str]:
        found = set()
        for name in calls:
            owner, _, method = name.rpartition(".")
            if owner.rpartition(".")[2] == receiver:
                found.add(method)
        return found

    assert methods_on("rng") == {"randrange", "choice", "shuffle", "sample"}
    assert methods_on("money") == {"randrange"}
    assert methods_on("bank") == {"randrange"}
    assert methods_on("fake") == {
        "name",
        "last_name",
        "company",
        "street_address",
        "city",
        "postcode_in_state",
        "seed_instance",
    }
    assert [name for name in calls if name.startswith("random.")] == [
        "random.Random",
        "random.Random",
        "random.Random",
    ]
    assert calls.count("Faker") == 1
    assert 'Faker("en_US")' in GENERATOR_SOURCE
    assert "fake.seed_instance(seed)" in GENERATOR_SOURCE


@pytest.mark.parametrize("source", [GENERATOR_SOURCE, PARAMS_SOURCE])
def test_generator_builds_no_set(source: str) -> None:
    """Neither generator.py nor params.py has a set literal, a set
    comprehension or a call to set or frozenset, so nothing the generator
    walks is in hash order."""
    tree = ast.parse(source)
    assert not any(isinstance(node, ast.Set | ast.SetComp) for node in ast.walk(tree))
    assert not {"set", "frozenset"} & set(called_names(source))


# The order of the draws


class Recorder(random.Random):
    """A seeded Random that logs every draw the generator makes and insists
    that choice, shuffle and sample are given lists. The numbers drawn are
    the ones an ordinary Random with the same seed gives."""

    def __init__(self, seed: int) -> None:
        super().__init__(seed)
        self.calls: list[tuple[Any, ...]] = []

    def randrange(self, start: int, stop: int | None = None, step: int = 1) -> int:
        self.calls.append(("randrange", start, stop))
        return super().randrange(start, stop, step)

    def choice(self, seq: Any) -> Any:
        assert isinstance(seq, list)
        self.calls.append(("choice", len(seq)))
        return super().choice(seq)

    def shuffle(self, x: Any) -> None:
        assert isinstance(x, list)
        self.calls.append(("shuffle", sorted(x)))
        super().shuffle(x)

    def sample(self, population: Any, k: int, *, counts: Any = None) -> Any:
        assert isinstance(population, list) and counts is None
        self.calls.append(("sample", k))
        return super().sample(population, k)


@dataclass(frozen=True)
class Recorded:
    """Seed 1 at small scale, built with a Recorder."""

    world: dict[str, Any]
    events: list[dict[str, Any]]
    # The draws made while building the world, then while building events.
    world_calls: list[tuple[Any, ...]]
    event_calls: list[tuple[Any, ...]]


@pytest.fixture(scope="module")
def recorded() -> Recorded:
    rng = Recorder(1)
    # The second stream, seeded as generate() seeds it. Its draws are not
    # recorded: the order tests below are about the first stream.
    money = random.Random(1 + params.MONEY_SEED_OFFSET)
    # The third stream, likewise seeded as generate() seeds it and not
    # recorded.
    bank = random.Random(1 + params.BANK_SEED_OFFSET)
    fake = Faker("en_US")
    fake.seed_instance(1)
    world = build_world(rng, money, bank, fake, 1, "small")
    world_calls = list(rng.calls)
    events = build_events(rng, bank, world)
    return Recorded(world, events, world_calls, rng.calls[len(world_calls) :])


def test_recorder_does_not_change_the_world(recorded: Recorded) -> None:
    """Building with the Recorder gives exactly what generate() gives, so the
    order tests below describe the real generator. Every choice, shuffle and
    sample in that run was given a list, or the Recorder would have failed."""
    assert (recorded.world, recorded.events) == generate(1, "small")


def test_association_draws_come_column_by_column(recorded: Recorded) -> None:
    """The first draws are: the state shuffle, the kind shuffle, the
    frequency shuffle, one size per association, then per association its
    2025 amount and its 2026 raise. The first unit's draws follow."""
    calls = recorded.world_calls
    assert calls[0] == ("shuffle", ["CA", "FL", "TX"])
    assert calls[1] == ("shuffle", ["condo", "hoa", "townhome"])
    assert calls[2] == ("shuffle", ["annual", "monthly", "quarterly"])
    assert calls[3:6] == [("randrange", 101, None)] * 3
    assert calls[6:12] == [("randrange", 150, 651), ("randrange", 0, 9)] * 3
    # One or two owners, reuse, owner-occupied: the first unit's plan.
    assert calls[12:15] == [("randrange", 100, None)] * 3
    # Then the tenant count if rented, or the first new person's phone.
    assert calls[15] in (("randrange", 1, 4), ("randrange", 0, 100))


def test_board_then_vendors_close_the_world_draws(recorded: Recorded) -> None:
    """Each association ends with its board: a size draw from 3 to 7 and one
    sample of that size. Vendors come after the last board, and at small
    scale draw only their 24 phones. Staff assignments draw nothing."""
    calls = recorded.world_calls
    size_draws = [i for i, call in enumerate(calls) if call == ("randrange", 3, 8)]
    samples = [i for i, call in enumerate(calls) if call[0] == "sample"]
    assert len(size_draws) == 3
    assert samples == [i + 1 for i in size_draws]
    seats = [0, 0, 0]
    for seat in recorded.world["board_seats"]:
        seats[int(seat["association"][-3:]) - 1] += 1
    assert [calls[i][1] for i in samples] == seats
    assert calls[samples[-1] + 1 :] == [("randrange", 0, 100)] * 24


def test_event_draws_come_one_type_at_a_time(recorded: Recorded) -> None:
    """Events draw in the order of the spec's table: every payment, then
    every invoice, then every service request, then every violation, then
    every architectural request. Assessments draw nothing."""
    calls = recorded.event_calls
    counts = {
        kind: sum(1 for event in recorded.events if event["type"] == kind)
        for kind in ("vendor_invoice_received", "service_request")
    }

    def positions(call: tuple[Any, ...]) -> list[int]:
        return [i for i, made in enumerate(calls) if made == call]

    # Only payments draw early days, only invoices draw one-in-40, only
    # service requests draw one-in-5, and only the last two types draw a day
    # out of all 730.
    early_days = positions(("randrange", 0, 11))
    major_trade = positions(("randrange", 40, None))
    no_unit = positions(("randrange", 5, None))
    any_day = positions(("randrange", 730, None))
    assert calls[0] == ("randrange", 100, None)
    assert early_days[-1] < major_trade[0]
    assert major_trade[-1] < no_unit[0]
    assert no_unit[-1] < any_day[0]
    assert len(major_trade) == counts["vendor_invoice_received"]
    assert len(no_unit) == counts["service_request"]
    assert len(any_day) == 3 * (13 + 10)
    # Each of those draws is followed by a unit, a value out of six, and a
    # text: three choices and nothing else.
    for i in any_day:
        assert [call[0] for call in calls[i + 1 : i + 4]] == ["choice"] * 3
        assert calls[i + 2] == ("choice", 6)
    assert len(calls) == any_day[-1] + 4


# The command


def test_generate_world_command_writes_both_files(tmp_path: Path) -> None:
    """The command creates the folder, writes world.json and events.jsonl
    for the seed and scale it was given, and reports what it wrote."""
    folder = tmp_path / "var" / "world" / "seed-7-small"
    out = StringIO()
    call_command(
        "generate_world",
        "--seed",
        "7",
        "--scale",
        "small",
        "--out",
        str(folder),
        stdout=out,
    )
    assert sorted(path.name for path in folder.iterdir()) == [EVENTS_FILE, WORLD_FILE]
    world = json.loads((folder / WORLD_FILE).read_text())
    assert (world["seed"], world["scale"]) == (7, "small")
    assert world["company"]["name"] == "Synthetic Management Co. (seed 7, small)"
    lines = (folder / EVENTS_FILE).read_text().splitlines()
    assert f"{len(lines)} events" in out.getvalue()
    assert "3 associations" in out.getvalue()


def test_generate_world_command_deletes_the_loader_files(tmp_path: Path) -> None:
    """A new world deletes id-map.json and load-report.json from the folder,
    replaces the old world, and leaves any other file alone."""
    (tmp_path / "id-map.json").write_text('{"company": "stale"}')
    (tmp_path / "load-report.json").write_text("[]")
    (tmp_path / "notes.txt").write_text("keep")
    (tmp_path / WORLD_FILE).write_text("old")
    call_command(
        "generate_world",
        "--seed",
        "7",
        "--scale",
        "small",
        "--out",
        str(tmp_path),
        stdout=StringIO(),
    )
    assert sorted(path.name for path in tmp_path.iterdir()) == [
        EVENTS_FILE,
        "notes.txt",
        WORLD_FILE,
    ]
    assert (tmp_path / "notes.txt").read_text() == "keep"
    assert json.loads((tmp_path / WORLD_FILE).read_text())["seed"] == 7


def test_unknown_scale_is_refused(tmp_path: Path) -> None:
    """A scale other than full or small is an error, and nothing is written."""
    with pytest.raises(CommandError):
        call_command(
            "generate_world", "--seed", "1", "--scale", "medium", "--out", str(tmp_path)
        )
    with pytest.raises(ValueError):
        generate(1, "medium")
    with pytest.raises(ValueError):
        write_world(tmp_path, 1, "medium")
    assert list(tmp_path.iterdir()) == []
