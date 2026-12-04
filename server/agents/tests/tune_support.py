"""Test support for the tuning harness
(docs/specs/t2-a-tuning-harness.md): the made-up world of the eval's
tests with its golden file and its tune file beside it, a scripted
transport in the provider's place, which tells a proposing request from a
photograph's by its first system block, and the fixture that sets the
three tuning files beside the test's own, as a function each test file
makes its fixture of.

Not a test module. Nothing here calls a model, and nothing here reads a
database.
"""

import base64
import dataclasses
import hashlib
import json
import logging
import threading
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import httpx2

from agents import model as model_module
from agents.files import AgentFiles, use_files
from agents.inspection_model import (
    INSPECTION_PROMPTS,
    build_inspection_model,
)
from agents.spend import Clock, utc_now
from agents.tests.inspection_eval_support import (
    MODEL,
    USAGE,
    GoldenWorld,
    PinnedWorld,
    made_up_world,
    pinned_name,
    write_golden_world,
    write_pinned_world,
)
from agents.tests.support import held, message
from tuning.inspection import Task, read_sets
from tuning.run import Ended, check_candidate, tune_inspection_agent
from world import pictures
from world.generator import dump_line
from world.inspection_cases import GOLDEN_2_FILE, golden_text
from world.inspection_tune import (
    TUNE_2_FILE,
    TUNE_FILE,
    build_tune,
    write_tune,
    write_tune_2,
)
from world.inspections import scene_of

Json = dict[str, Any]

# A run's id as a test names one, and the moment it stands for.
RUN_ID = "20261203T100000000000Z"
# What a proposing reply says it cost: 200 input tokens, fewer than the
# bytes of the smallest proposing request a test sends, and 100 of
# output. At the prices of the table that is 2,800 millionths of a
# dollar.
PROPOSING_USAGE = {
    "input_tokens": 200,
    "output_tokens": 100,
    "cache_read_input_tokens": 0,
    "cache_creation_input_tokens": 0,
}
PROPOSING_MICRO = 200 * 4 + 100 * 20
# How the first system block of DSPy's proposer begins: its adapter's
# description of the fields. A photograph's first system block is the
# agent's instructions.
PROPOSER_BEGINS = "Your input fields are:"


def with_tuning_files(files: AgentFiles, tmp_path: Path) -> Iterator[AgentFiles]:
    """The body of the fixture `tuning_files`, which each test file of
    the harness defines by it: the test's own files with the three of the
    tuning harness set beside them, so that no test writes to the tracked
    record of the runs, to its page or under var/tune/ of this
    checkout."""
    handed_in = dataclasses.replace(
        files,
        tuning_runs_record=tmp_path / "docs" / "tuning-runs.jsonl",
        tuning_runs_document=tmp_path / "docs" / "tuning.md",
        tuning_runs=tmp_path / "var" / "tune",
    )
    use_files(handed_in)
    yield handed_in
    use_files(files)


# The two tools' loggers, and levels of a test's own for them: a run sets
# both above CRITICAL while it searches, and leaves each as it found it.
LEVELS = {"dspy": logging.WARNING, "gepa": logging.DEBUG}


def levels_now() -> dict[str, int]:
    """The level each of the two tools' loggers has now."""
    return {name: logging.getLogger(name).level for name in LEVELS}


def with_loggers() -> Iterator[dict[str, int]]:
    """The body of the fixture `loggers`, which a test file of the
    harness defines by it: the two tools' loggers at levels of the test's
    own, and put back after it as they were found."""
    found = levels_now()
    for name, level in LEVELS.items():
        logging.getLogger(name).setLevel(level)
    yield dict(LEVELS)
    for name, level in found.items():
        logging.getLogger(name).setLevel(level)


# --- The made-up world, with its tune file ------------------------------------------


@lru_cache(maxsize=1)
def _tune_cases() -> tuple[Json, ...]:
    """The tune file's cases for the made-up world, worked out once for a
    process: they are a function of the world alone."""
    world, documents, lines = made_up_world()
    return tuple(build_tune(world, documents, lines))


# A picture's SHA-256 by its scene as text, kept for a process: a picture
# is a function of its scene alone, and drawing one takes time.
_DIGESTS: dict[str, str] = {}


def digest_of(case: Json) -> str:
    """The SHA-256 of a case's picture."""
    scene = dump_line(case["scene"])
    if scene not in _DIGESTS:
        drawn = pictures.draw(scene_of(dict(case["scene"])))
        _DIGESTS[scene] = hashlib.sha256(drawn).hexdigest()
    return _DIGESTS[scene]


@dataclass
class TuneWorld:
    """A folder a run of the harness can be made on as a fixture run: a
    world's files, a golden file under the name a run looks for, and the
    tune file beside it; and what a test asks of the cases of both."""

    golden: GoldenWorld
    tune: Path
    tune_cases: list[Json]
    # The three sets of a run on this folder: what the optimizer is shown,
    # what a text is scored on, and what is held back.
    sets: tuple[str, str, str] = ("dev", "tune", "check")

    @property
    def folder(self) -> Path:
        return self.golden.folder

    @property
    def cases(self) -> list[Json]:
        """Every case of the golden file and of the tune file."""
        return [*self.golden.cases, *self.tune_cases]

    def of_set(self, name: str) -> list[Json]:
        return [case for case in self.cases if case["set"] == name]

    def case(self, case_id: str) -> Json:
        return next(case for case in self.cases if case["id"] == case_id)

    def first(self, set_name: str, kind_of_case: str, place: int = 0) -> Json:
        """A case of a kind of a set: its first, or another by its place."""
        return [
            case
            for case in self.of_set(set_name)
            if case["kind_of_case"] == kind_of_case
        ][place]

    def right_answer(self, case: Json) -> Json:
        """What a reader that reads the picture rightly answers."""
        return self.golden.right_answer(case)

    def case_of(self, sent: Json) -> Json:
        """The case a photograph's request is of: the one whose picture
        and whose day the request holds together."""
        content = sent["messages"][0]["content"]
        (image,) = [block for block in content if block["type"] == "image"]
        digest = hashlib.sha256(base64.b64decode(image["source"]["data"])).hexdigest()
        (day,) = [block["text"] for block in content if block["type"] == "text"]
        found = [
            case
            for case in self.cases
            if f"Photograph taken on: {case['walked_on']} " in day
            and digest_of(case) == digest
        ]
        assert len(found) == 1, [case["id"] for case in found]
        return found[0]

    def write_tune(self, cases: list[Json] | None = None) -> None:
        """Write the tune file again, with other cases where a test hands
        some in."""
        self.tune.write_text(
            golden_text(self.tune_cases if cases is None else cases), encoding="ascii"
        )


def write_tune_world(folder: Path) -> TuneWorld:
    """Write the made-up world's three files, its golden file under the
    name a run looks for, and its tune file into `folder`. A run on it is
    a fixture run: no file of it is the pinned one."""
    golden = write_golden_world(folder, pinned_name())
    made = TuneWorld(
        golden=golden, tune=folder / TUNE_FILE, tune_cases=list(_tune_cases())
    )
    made.write_tune()
    return made


def write_pinned_tune_world(folder: Path) -> tuple[PinnedWorld, TuneWorld]:
    """Write seed 1 at full scale into `folder`, with both golden files
    and both tune files, each the pinned one; and what a test asks of the
    second golden file's cases and the second tune file's."""
    pinned = write_pinned_world(folder)
    write_tune(folder)
    write_tune_2(folder)
    assert pinned.second.golden == folder / GOLDEN_2_FILE
    tune_cases = [
        json.loads(line) for line in (folder / TUNE_2_FILE).read_text().splitlines()
    ]
    second = TuneWorld(
        golden=pinned.second,
        tune=folder / TUNE_2_FILE,
        tune_cases=tune_cases,
        sets=("dev-2", "tune-2", "check-2"),
    )
    return pinned, second


# --- A transport in the provider's place ----------------------------------------------

Reply = Json | str | httpx2.Response | BaseException
Photographs = Callable[[Json, str], Reply | None]
Proposals = Callable[[Json], Reply]


def is_proposing(sent: Json) -> bool:
    """Whether a request's body is a proposing request, by its first
    system block."""
    first: str = sent["system"][0]["text"]
    return first.startswith(PROPOSER_BEGINS)


def proposal(text: str, **changed: Any) -> httpx2.Response:
    """A proposing reply whose new instruction is `text`."""
    return message({"new_instruction": text}, usage=PROPOSING_USAGE, **changed)


@dataclass
class Got:
    """One request the transport got: whether it is a proposing request,
    its body as it was sent and as JSON, and for a photograph the case it
    is of and the instructions it was sent with."""

    proposing: bool
    body: bytes
    sent: Json
    case: Json | None = None
    instructions: str | None = None


@dataclass
class Scripted(httpx2.BaseTransport):
    """Stands in for the API for a run of the harness. A photograph is
    answered as its picture asks, with the right answer for the case
    whose picture and day the request holds, or with what `photographs`
    gives for that case and the instructions it was sent with. A proposing
    request is answered with the next of `proposals`, the last one again
    once they are used up; a text among them is the new instruction. It
    keeps every request it got, and how many it held at once. It opens no
    connection."""

    world: TuneWorld
    photographs: Photographs | None = None
    proposals: Sequence[Reply | Proposals] = ()
    got: list[Got] = field(default_factory=list)
    most_at_once: int = 0
    _held: int = 0
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def handle_request(self, request: httpx2.Request) -> httpx2.Response:
        with self._lock:
            self._held += 1
            self.most_at_once = max(self.most_at_once, self._held)
        try:
            return self._answer(request)
        finally:
            with self._lock:
                self._held -= 1

    def _answer(self, request: httpx2.Request) -> httpx2.Response:
        body = request.read()
        sent = json.loads(body)
        if is_proposing(sent):
            self.got.append(Got(True, body, sent))
            asked = len(self.proposing) - 1
            if not self.proposals:
                raise AssertionError("a proposal was asked for and none is scripted")
            reply = self.proposals[min(asked, len(self.proposals) - 1)]
            if callable(reply):
                reply = reply(sent)
            return self._as_response(reply, proposing=True)
        case = self.world.case_of(sent)
        instructions: str = sent["system"][0]["text"]
        self.got.append(Got(False, body, sent, case, instructions))
        given = (
            None if self.photographs is None else self.photographs(case, instructions)
        )
        return self._as_response(
            self.world.right_answer(case) if given is None else given, proposing=False
        )

    def _as_response(self, reply: Reply, proposing: bool) -> httpx2.Response:
        if isinstance(reply, BaseException):
            raise reply
        if isinstance(reply, httpx2.Response):
            return reply
        if proposing:
            assert isinstance(reply, str), "a scripted proposal is a text or a reply"
            return proposal(reply)
        return message(reply, usage=USAGE)

    @property
    def proposing(self) -> list[Got]:
        """The proposing requests it got, in order."""
        return [one for one in self.got if one.proposing]

    @property
    def photographed(self) -> list[Got]:
        """The photographs' requests it got, in order."""
        return [one for one in self.got if not one.proposing]


def fields_of(sent: Json) -> dict[str, str]:
    """The fields of a proposing request's user text, by name, as DSPy's
    adapter writes them: each under a line `[[ ## name ## ]]`, before the
    line that asks for the reply."""
    user: str = sent["messages"][0]["content"]
    body, asks, _ = user.rpartition("\n\nRespond with a JSON object")
    assert asks, "a proposing request ends with what it asks for"
    fields = {}
    for chunk in body.split("[[ ## ")[1:]:
        name, marker, value = chunk.partition(" ## ]]\n")
        assert marker, chunk[:40]
        fields[name] = value.removesuffix("\n\n")
    return fields


def examples_of(sent: Json) -> list[Json]:
    """The examples a proposing request holds: for each, its inputs, its
    generated outputs and its feedback."""
    examples: list[Json] = json.loads(fields_of(sent)["examples_with_feedback"])
    return examples


def without(kind: str, answer: Json) -> Json:
    """An answer with every finding of one kind taken out."""
    return {
        **answer,
        "found": [entry for entry in answer["found"] if entry["kind"] != kind],
    }


# --- A run of a test's own -----------------------------------------------------------

# A sentence a scripted proposal adds to a starting text: with it in the
# instructions, the scripted provider finds a lawn that is not kept. It is
# no sign's words and no rule's wording.
MARK = "Where a lot must be kept up, grass left to grow tall breaks that duty."


def mended(text: str) -> str:
    """A starting text with the marked sentence added."""
    return f"{text}\n\n{MARK}"


def lawn_only_with(world: TuneWorld, mark: str = MARK) -> Photographs:
    """Answers every case right but a lawn that is not kept, which is
    found only where the instructions hold the marked sentence."""

    def answer(case: Json, instructions: str) -> Reply | None:
        if mark in instructions:
            return None
        return without("lawn", world.right_answer(case))

    return answer


def by_place(
    world: TuneWorld, *, start: int, child: int = 0, child_wins: bool = False
) -> Photographs:
    """A provider under which a text's count is what a test says. With
    the starting text no case of the train set is right, and the first
    `start` cases of the val set are. With a text that holds the marked
    sentence every case of the train set is right where `child_wins`, and
    none otherwise, and the first `child` cases of the val set are. A case
    that is not right is answered with a reply the provider refused to
    write."""
    val = [case["id"] for case in world.of_set(world.sets[1])]

    def answer(case: Json, instructions: str) -> Reply | None:
        is_child = MARK in instructions
        if case["set"] == world.sets[0]:
            right = is_child and child_wins
        elif case["set"] == world.sets[1]:
            right = val.index(case["id"]) < (child if is_child else start)
        else:
            right = True
        return None if right else message("", stop_reason="refusal", usage=USAGE)

    return answer


def kept_by(
    said: list[str], write: Callable[[str], None] | None
) -> Callable[[str], None]:
    """What a run's lines are written to in a test: each line is handed
    to `write`, where a test gives one, and kept as said once that has
    taken it."""

    def kept(line: str) -> None:
        if write is not None:
            write(line)
        said.append(line)

    return kept


def closed_after(lines: int, text: str) -> Callable[[str], None]:
    """A terminal that takes so many lines and is then closed: every
    line after them raises `BrokenPipeError`, with a text of the test's
    own."""
    taken: list[str] = []

    def write(line: str) -> None:
        if len(taken) >= lines:
            raise BrokenPipeError(text)
        taken.append(line)

    return write


@dataclass
class Ran:
    """How a run of the harness ended: the status, every line it printed,
    its folder, and what the run itself said of its end: whether it
    stopped, and whether its close was whole."""

    status: int
    said: list[str]
    files: AgentFiles
    ended: Ended

    @property
    def output(self) -> str:
        return "\n".join(self.said)

    @property
    def run_id(self) -> str:
        first = next(line for line in self.said if line.startswith("tune "))
        return first.split()[1].rstrip(":")

    @property
    def folder(self) -> Path:
        assert self.files.tuning_runs is not None
        return self.files.tuning_runs / "inspection-agent" / self.run_id

    def lines(self, name: str) -> list[Json]:
        """The lines of a JSON-lines file of the run's folder."""
        path = self.folder / name
        if not path.exists():
            return []
        return [json.loads(line) for line in path.read_text().splitlines()]

    @property
    def record(self) -> list[Json]:
        """The lines of the tracked record of the test's own files."""
        path = self.files.tuning_runs_record
        assert path is not None
        if not path.exists():
            return []
        return [json.loads(line) for line in path.read_text().splitlines()]


def run_tune(
    world: TuneWorld,
    files: AgentFiles,
    transport: httpx2.BaseTransport | None,
    *,
    version: str = "v1",
    budget: str | None = "66",
    max_usd: str | None = "12",
    model: str = MODEL,
    reflection: str | None = None,
    fixture: bool = True,
    clock: Clock | None = None,
    pause: Callable[[float], None] | None = None,
    write: Callable[[str], None] | None = None,
) -> Ran:
    """Run the harness on a folder, as its command runs it, with
    `transport` in the provider's place. No wait is made between two
    attempts of one call unless a test hands one in. Where a test hands
    in what the run's lines are written to, a line that it raises for is
    not kept as said."""
    model_module.testing_transport = transport
    said: list[str] = []
    ended = tune_inspection_agent(
        world_dir=world.folder,
        version=version,
        budget=budget,
        max_usd=max_usd,
        model_id=model,
        reflection_model_id=reflection,
        fixture=fixture,
        write=kept_by(said, write),
        clock=utc_now if clock is None else clock,
        pause=(lambda seconds: None) if pause is None else pause,
    )
    return Ran(ended.status, said, files, ended)


@dataclass
class Checked:
    """How a check of a run's candidate ended: the status, every line it
    printed, the run it is of, and what the check itself said of its
    end."""

    status: int
    said: list[str]
    files: AgentFiles
    run_id: str
    ended: Ended

    @property
    def output(self) -> str:
        return "\n".join(self.said)

    @property
    def check_id(self) -> str:
        first = next(line for line in self.said if line.startswith("check "))
        return first.split()[1]

    @property
    def path(self) -> Path:
        """The file of the check's own rollouts, in the run's folder."""
        assert self.files.tuning_runs is not None
        folder = self.files.tuning_runs / "inspection-agent" / self.run_id
        return folder / f"check-{self.check_id}.jsonl"

    @property
    def lines(self) -> list[Json]:
        if not self.path.exists():
            return []
        return [json.loads(line) for line in self.path.read_text().splitlines()]

    @property
    def record(self) -> list[Json]:
        """The lines of the tracked record of the test's own files."""
        path = self.files.tuning_runs_record
        assert path is not None
        return [json.loads(line) for line in path.read_text().splitlines()]


def run_check(
    world: TuneWorld,
    files: AgentFiles,
    transport: httpx2.BaseTransport | None,
    run_id: str | None,
    *,
    max_usd: str | None = "3",
    fixture: bool = True,
    clock: Clock | None = None,
    pause: Callable[[float], None] | None = None,
    write: Callable[[str], None] | None = None,
) -> Checked:
    """Check the candidate of a run on a folder, as the command checks
    it, with `transport` in the provider's place."""
    model_module.testing_transport = transport
    said: list[str] = []
    ended = check_candidate(
        world_dir=world.folder,
        run_id=run_id,
        max_usd=max_usd,
        fixture=fixture,
        write=kept_by(said, write),
        clock=utc_now if clock is None else clock,
        pause=(lambda seconds: None) if pause is None else pause,
    )
    return Checked(ended.status, said, files, str(run_id), ended)


# --- A task of a test's own ----------------------------------------------------------


def task_for(
    world: TuneWorld,
    files: AgentFiles,
    transport: httpx2.BaseTransport,
    *,
    version: str = "v1",
    fixture: bool = True,
    run_id: str = RUN_ID,
    clock: Clock | None = None,
    pause: Callable[[float], None] | None = None,
    **guard_options: Any,
) -> Task:
    """A task as a run builds one, with the real model behind a guard of
    the test's own and `transport` in the provider's place. No wait is
    made between two attempts of one call unless a test hands one in."""
    model_module.testing_transport = transport
    guard = held(files, clock, **guard_options)
    known: dict[str, pictures.Scene] = {}
    prompt = INSPECTION_PROMPTS[version]
    rollouts = files.spend_ledger.parent / "tune" / run_id / "rollouts.jsonl"
    return Task(
        purpose={"run": run_id},
        start=prompt,
        read=read_sets(world.folder, prompt, fixture),
        model=build_inspection_model(MODEL, guard, known=known),
        guard=guard,
        known=known,
        pause=(lambda seconds: None) if pause is None else pause,
        rollouts=rollouts,
    )
