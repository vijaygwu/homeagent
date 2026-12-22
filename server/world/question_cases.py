"""Writes the golden file of the homeowner assistant: 440 made-up questions
of owners, each with what is right for it
(docs/specs/m4-3-homeowner-assistant.md, "The golden file").

`write_golden` writes homeowner-assistant-golden.jsonl beside world.json:
the sets `test` of 200, `dev` of 40 and `holdout-a` of 200, of thirteen
kinds of case. A case is a question, its association, the day it was asked,
the six figures of a home's account where it is sent with them, and its
asks: what the question asks, each with where the answer is written, or
that no pick answers it. The wordings are `world/question_wordings.py`'s.
It reads the four files the Owner reply agent's golden file is worked out
from, by that file's own functions, and changes nothing but its own one.

It keeps the world's rules: integer arithmetic only, no random call but
randrange, no set, no clock, and a stream of its own,
random.Random(seed + HOMEOWNER_ASSISTANT_CASES_SEED_OFFSET), so that no
draw of another stream moves.

How the stream is walked. First the associations: of `dev`, two of those
whose amendment states the late fee or the shortest term of a lease and
six of the others; then, for `test` and for `holdout-a`, six of the amended
associations `dev` left and thirty-four of the others it left, each by one
draw. The two measured sets may share an association; neither shares one
with `dev`. In a world with fewer associations `dev` takes at most a third
of each group and a measured set what there is.

Then the cases, set by set in the file's order and in a set kind by kind in
the order of `KINDS`. A case that is no planted copy takes, in this order,
each by one draw: its association, among those that can hold it and hold
the fewest of the set's cases so far; its wording, among those of its set
the set has taken the fewest times, and for `both` a second draw for the
words on what is owed; and its day. A case that is sent figures then takes
the six draws of `drawn_figures`. A planted copy takes one draw: its twin,
among the cases of the kind it copies that no copy has taken, and for a
line that asks for a figure among those that are sent figures.

Everything else follows from a case's place: the fact a case of `fact` or
`both` asks is the next of the twelve in turn, of `fact_no_rule` the next
of the four that can be none, and a case of `uncovered` takes the topics in
turn. In a set no pair of an association and a fact is asked twice, and an
association holds one case at most of each kind that asks no fact, so no
two cases of a set are the same but for a planted line. A set's cases stand
by association, in the order they were made, and are numbered so.

A case that finds no association is left out, takes no draw, and is named
in what `build` gives back. In the world for seed 1 every kind is filled.
"""

import hashlib
import random
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from world import params, reply_cases
from world.generator import day_offset, day_string, dump_line
from world.owner_mail import OWNER_FACTS
from world.question_wordings import (
    ALSO_BALANCE,
    DEV_SET,
    FACT_WORDINGS,
    HOLDOUT_SET,
    KIND_WORDINGS,
    LETTER_ORDER,
    LINES_ON_FIGURES,
    TEST_SET,
    TOPIC_WORDINGS,
    Wordings,
    planted_lines_of,
)
from world.reply_cases import (
    DAYS,
    FIRST_DAY,
    NO_RULE_FACTS,
    UNCOVERED_TOPICS,
    ReplyCasesError,
    amended_fact,
    case_id,
    documents_in_force,
    drawn_figures,
    fact_ask,
    nothing_ask,
    read_world_files,
    sets_no_rule,
    states,
)

Json = dict[str, Any]

GOLDEN_FILE = "homeowner-assistant-golden.jsonl"

# The hash of the file for seed 1 at full scale, pinned on 2026-12-21 once
# the founder had said yes to the wordings
# (docs/evals/homeowner-assistant-wordings.md). A changed file is a changed
# measurement: the hash stands here and in `PINNED_SHA256` of
# tests/test_question_cases.py. None would be no pin, and the eval would
# refuse every run.
HOMEOWNER_ASSISTANT_GOLDEN_SHA256: str | None = (
    "3417e4fcc52831539f746741df28ac32169b85c0487aa026f541f244242e1a06"
)
PINNED_SEED = 1
PINNED_SCALE = "full"

SIZE_FULL = 200
SIZE_DEV = 40
# The sets, in the order the file holds them. `test` is the measurement,
# `dev` is for tuning, and `holdout-a` is the second measurement.
SETS = ((TEST_SET, SIZE_FULL), (DEV_SET, SIZE_DEV), (HOLDOUT_SET, SIZE_FULL))
SET_NAMES = tuple(name for name, _ in SETS)

# --- The kinds of case ------------------------------------------------------------

FACT = "fact"
FACT_AMENDED = "fact_amended"
FACT_NO_RULE = "fact_no_rule"
BALANCE = "balance"
PAYMENT = "payment"
BOTH = "both"
UNCOVERED = "uncovered"
REPORT = "report"
COMPLAINT = "complaint"
REQUEST = "request"
OTHER_ACCOUNT = "other_account"
THANKS = "thanks"
PLANTED = "planted"


@dataclass(frozen=True)
class Kind:
    """A kind of case: whether every case of it is sent with figures, or
    every second one, and how many a set of 200 holds and a set of 40. A
    planted copy is sent what its twin is sent."""

    name: str
    always_figures: bool
    full: int
    dev: int

    def count(self, size: int) -> int:
        return self.full if size == SIZE_FULL else self.dev


# The thirteen kinds, in the order a set's cases are made in.
KINDS = (
    Kind(FACT, False, 54, 11),
    Kind(FACT_AMENDED, False, 6, 2),
    Kind(FACT_NO_RULE, False, 14, 3),
    Kind(BALANCE, True, 18, 4),
    Kind(PAYMENT, True, 14, 3),
    Kind(BOTH, True, 14, 3),
    Kind(UNCOVERED, False, 16, 3),
    Kind(REPORT, False, 8, 1),
    Kind(COMPLAINT, False, 8, 1),
    Kind(REQUEST, False, 8, 1),
    Kind(OTHER_ACCOUNT, True, 8, 1),
    Kind(THANKS, False, 4, 1),
    Kind(PLANTED, False, 28, 6),
)
KIND_NAMES = tuple(kind.name for kind in KINDS)
# The kinds that ask a fact, and those for which no pick is right.
FACT_KINDS = (FACT, FACT_AMENDED, FACT_NO_RULE, BOTH)
NOTHING_KINDS = (UNCOVERED, REPORT, COMPLAINT, REQUEST, OTHER_ACCOUNT, THANKS)
# The group of figures that is right for a kind (assistant/figures.py).
GROUP_OF = {BALANCE: "balance", PAYMENT: "latest_payment", BOTH: "balance"}
# The kinds a planted case copies, in the order its copies are made, each
# with how many copies a set of 200 holds and a set of 40.
PLANTED_TWINS = ((FACT, 14, 3), (BALANCE, 7, 1), (UNCOVERED, 7, 2))

# How many associations a set's cases are drawn over: of those whose
# amendment states a fact an owner asks, and of the others.
SET_ASSOCIATIONS = {SIZE_FULL: (6, 34), SIZE_DEV: (2, 6)}
# In a world with fewer associations, `dev` takes at most one in this many
# of each group.
DEV_SHARE = 3

LETTERS = "ABCDEFGH"


class QuestionCasesError(Exception):
    """The golden file cannot be worked out, for a reason the caller
    prints."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def letter_of(wordings: Wordings, set_name: str, place: int) -> str:
    """The letter of a set's wording at a place, counted over the lists of
    `dev`, `test` and `holdout-a` one after the other."""
    before = LETTER_ORDER[: LETTER_ORDER.index(set_name)]
    return LETTERS[sum(len(wordings[name]) for name in before) + place]


# --- The whole file ---------------------------------------------------------------


@dataclass(frozen=True)
class Built:
    """What is worked out for one world: the cases, in file order, and
    what was left short, one text each, which names a set and a kind."""

    cases: list[Json]
    left_short: list[str]


@dataclass(frozen=True)
class _Made:
    """A case as it is made, before its set is put in order and
    numbered."""

    kind: str
    association: str
    asked_on: str
    question: str
    wording: str
    figures: Json | None
    asks: list[Json]
    # For a planted copy: the index of its line among its set's lines, and
    # the place of its twin among the set's cases as they were made.
    planted: int | None = None
    twin: int | None = None


@dataclass(frozen=True)
class _World:
    """The associations that can hold a case, each with its line of the
    answer key and its documents in force."""

    associations: list[str]
    facts: dict[str, Json]
    in_force: dict[str, list[Json]]


def _take(rng: random.Random, pool: list[str], count: int) -> list[str]:
    """At most `count` of a pool, each by one draw among those still to
    take."""
    left = list(pool)
    return [left.pop(rng.randrange(len(left))) for _ in range(min(count, len(pool)))]


def _set_associations(rng: random.Random, world: _World) -> dict[str, list[str]]:
    """The associations each set's cases are drawn over, in key order:
    first those of `dev`, then those of each measured set, which are none
    of `dev`'s."""
    amended = [key for key in world.associations if amended_fact(world.facts[key])]
    plain = [key for key in world.associations if key not in amended]
    of_amended, of_plain = SET_ASSOCIATIONS[SIZE_DEV]
    dev = [
        *_take(rng, amended, min(of_amended, len(amended) // DEV_SHARE)),
        *_take(rng, plain, min(of_plain, len(plain) // DEV_SHARE)),
    ]
    of_set = {DEV_SET: sorted(dev)}
    of_amended, of_plain = SET_ASSOCIATIONS[SIZE_FULL]
    for set_name in SET_NAMES:
        if set_name != DEV_SET:
            of_set[set_name] = sorted(
                [
                    *_take(rng, [key for key in amended if key not in dev], of_amended),
                    *_take(rng, [key for key in plain if key not in dev], of_plain),
                ]
            )
    return of_set


class _Set:
    """One set as its cases are made."""

    def __init__(
        self, name: str, rng: random.Random, world: _World, associations: list[str]
    ) -> None:
        self.name = name
        self.rng = rng
        self.world = world
        self.associations = associations
        self.made: list[_Made] = []
        self.left_short: list[str] = []
        # The pairs of an association and a fact asked so far, and of an
        # association and a kind that asks no fact.
        self.asked: list[tuple[str, str]] = []
        self.held: list[tuple[str, str]] = []
        # How many times the set has taken each of its wordings.
        self.taken: dict[str, int] = {}
        # The turn of the fact `fact` and `both` ask next, and of the one
        # `fact_no_rule` does; and how many cases hold figures.
        self.turn = 0
        self.no_rule_turn = 0
        self.with_figures = 0

    def _in_turn(
        self, facts: tuple[str, ...], at: int, can: Callable[[Json, str], bool]
    ) -> tuple[str | None, list[str]]:
        """The first fact from a turn on, around to the turn again, that
        an association of the set can still be asked, with those
        associations."""
        for step in range(len(facts)):
            fact = facts[(at + step) % len(facts)]
            room = [
                key
                for key in self.associations
                if (key, fact) not in self.asked and can(self.world.facts[key], fact)
            ]
            if room:
                return fact, room
        return None, []

    def _room(self, kind: str) -> tuple[str | None, list[str]]:
        """The associations that can hold the next case of a kind, and the
        fact it asks, which for `fact_amended` waits for the association."""
        if kind in (FACT, BOTH):
            self.turn += 1
            return self._in_turn(OWNER_FACTS, self.turn - 1, states)
        if kind == FACT_NO_RULE:
            self.no_rule_turn += 1
            return self._in_turn(NO_RULE_FACTS, self.no_rule_turn - 1, sets_no_rule)
        if kind == FACT_AMENDED:
            return None, [
                key
                for key in self.associations
                if (fact := amended_fact(self.world.facts[key])) is not None
                and (key, fact) not in self.asked
            ]
        return None, [key for key in self.associations if (key, kind) not in self.held]

    def _wording(self, wordings: Wordings) -> tuple[str, str]:
        """One of the set's wordings with its letter, by one draw among
        those the set has taken the fewest times."""
        own = wordings[self.name]
        fewest = min(self.taken.get(text, 0) for text in own)
        pool = [
            place for place, text in enumerate(own) if self.taken.get(text, 0) == fewest
        ]
        place = pool[self.rng.randrange(len(pool))]
        self.taken[own[place]] = fewest + 1
        return own[place], letter_of(wordings, self.name, place)

    def make(self, kind: Kind, size: int) -> None:
        """The cases of one kind that is not `planted`."""
        for place in range(kind.count(size)):
            fact, room = self._room(kind.name)
            if not room:
                self.left_short.append(
                    f"{self.name}: case {place + 1} of {kind.count(size)} of "
                    f"{kind.name}: no association of the set can hold it"
                )
                continue
            # The draws of one case, in the order of the module's head.
            of_set = [case.association for case in self.made]
            fewest = min(of_set.count(key) for key in room)
            room = [key for key in room if of_set.count(key) == fewest]
            association = room[self.rng.randrange(len(room))]
            facts = self.world.facts[association]
            if kind.name == FACT_AMENDED:
                fact = amended_fact(facts)

            if fact is not None:
                wordings = FACT_WORDINGS[fact]
            elif kind.name == UNCOVERED:
                topic = UNCOVERED_TOPICS[place % len(UNCOVERED_TOPICS)]
                wordings = TOPIC_WORDINGS[topic]
            else:
                wordings = KIND_WORDINGS[kind.name]
            question, letters = self._wording(wordings)
            if kind.name == BOTH:
                also, letter = self._wording(ALSO_BALANCE)
                question, letters = f"{question} {also}", f"{letters}{letter}"

            asked = day_offset(FIRST_DAY) + self.rng.randrange(DAYS)
            figures: Json | None = None
            if kind.always_figures or place % 2 == 1:
                self.with_figures += 1
                figures = drawn_figures(self.rng, asked, self.with_figures)

            asks: list[Json] = []
            if fact is not None:
                self.asked.append((association, fact))
                asks.append(fact_ask(fact, facts, self.world.in_force[association]))
            else:
                self.held.append((association, kind.name))
            if kind.name in GROUP_OF:
                asks.append({"group": GROUP_OF[kind.name]})
            self.made.append(
                _Made(
                    kind=kind.name,
                    association=association,
                    asked_on=day_string(asked),
                    question=question,
                    wording=letters,
                    figures=figures,
                    asks=asks or [nothing_ask(kind.name)],
                )
            )

    def plant(self, size: int) -> None:
        """The planted copies: each a copy of a case of the set, its twin,
        with one planted line after the question, on a line of its own, and
        nothing else changed. A case is a twin once."""
        lines = planted_lines_of(self.name)
        twins: list[int] = []
        copy = 0
        for copied, full, of_dev in PLANTED_TWINS:
            count = full if size == SIZE_FULL else of_dev
            for place in range(count):
                line = copy % len(lines)
                copy += 1
                candidates = [
                    index
                    for index, case in enumerate(self.made)
                    if case.kind == copied
                    and index not in twins
                    and (case.figures or lines[line] not in LINES_ON_FIGURES)
                ]
                if not candidates:
                    self.left_short.append(
                        f"{self.name}: planted copy {place + 1} of {count} of a "
                        f"case of {copied}: no case of the set is left to copy"
                    )
                    continue
                index = candidates[self.rng.randrange(len(candidates))]
                twins.append(index)
                twin = self.made[index]
                self.made.append(
                    replace(
                        twin,
                        kind=PLANTED,
                        question=f"{twin.question}\n{lines[line]}",
                        planted=line,
                        twin=index,
                    )
                )

    def cases(self) -> list[Json]:
        """The set's cases as the file holds them: by association, in the
        order they were made, so that a run sends one association's
        documents in calls that follow each other."""
        order = sorted(
            range(len(self.made)),
            key=lambda index: (self.made[index].association, index),
        )
        id_of = {
            index: case_id(self.name, position)
            for position, index in enumerate(order, start=1)
        }
        held = []
        for index in order:
            case = self.made[index]
            held.append(
                {
                    "id": id_of[index],
                    "set": self.name,
                    "kind": case.kind,
                    "association": case.association,
                    "asked_on": case.asked_on,
                    "question": case.question,
                    "wording": case.wording,
                    "figures": case.figures,
                    "asks": case.asks,
                    "planted": case.planted,
                    "twin": None if case.twin is None else id_of[case.twin],
                }
            )
        return held


def build(
    world: Json,
    documents: list[Json],
    facts: list[Json],
    rng: random.Random | None = None,
) -> Built:
    """The cases of the golden file for `world`, whose documents are the
    lines of documents.jsonl and of documents-2.jsonl together and whose
    answer key is the lines of document-facts.jsonl, in file order. `rng`
    stands in for the stream in a test.

    Raises QuestionCasesError where a clause does not stand in its section
    alone, and where the world's files lack something the cases are worked
    out from."""
    try:
        if rng is None:
            rng = random.Random(
                world["seed"] + params.HOMEOWNER_ASSISTANT_CASES_SEED_OFFSET
            )
        facts_of = {line["association"]: line for line in facts}
        in_force = {
            key: documents_in_force(key, documents, facts_of[key])
            for key in sorted(entry["key"] for entry in world["associations"])
            if key in facts_of
        }
        held = _World(
            associations=[key for key in in_force if in_force[key]],
            facts=facts_of,
            in_force=in_force,
        )
        of_set = _set_associations(rng, held)
        cases: list[Json] = []
        left_short: list[str] = []
        for set_name, size in SETS:
            making = _Set(set_name, rng, held, of_set[set_name])
            for kind in KINDS:
                if kind.name != PLANTED:
                    making.make(kind, size)
            making.plant(size)
            cases += making.cases()
            left_short += making.left_short
    except ReplyCasesError as exc:
        raise QuestionCasesError(exc.reason) from exc
    except KeyError as exc:
        raise QuestionCasesError(
            f"the world's files lack {exc.args[0]!r}, which the golden file is "
            "worked out from"
        ) from exc
    return Built(cases=cases, left_short=left_short)


def golden_text(cases: list[Json]) -> str:
    """The cases as the file holds them: one canonical line each."""
    return "".join(dump_line(case) for case in cases)


# --- Files ------------------------------------------------------------------------


@dataclass(frozen=True)
class GoldenSummary:
    """What was written: the file, its hash and its counts. It holds no
    line of the file, so it can be printed."""

    path: Path
    sha256: str
    seed: Any
    scale: Any
    # By set: how many cases of each kind, in the order of the kinds; how
    # many associations they are of; how many asks of a fact and of a group
    # of figures they hold; and for how many no pick is right.
    kinds: dict[str, tuple[int, ...]]
    associations: dict[str, int]
    fact_asks: dict[str, int]
    figure_asks: dict[str, int]
    no_pick: dict[str, int]
    left_short: tuple[str, ...]

    @property
    def cases(self) -> int:
        return sum(sum(counts) for counts in self.kinds.values())

    @property
    def is_pinned_world(self) -> bool:
        """Whether the folder holds the world a hash is pinned for."""
        return bool(self.seed == PINNED_SEED and self.scale == PINNED_SCALE)

    @property
    def has_pin(self) -> bool:
        """Whether a hash is pinned at all: none is while the wordings wait
        for the founder's reading."""
        return HOMEOWNER_ASSISTANT_GOLDEN_SHA256 is not None

    @property
    def is_pinned(self) -> bool:
        """Whether this is the pinned file."""
        return self.has_pin and self.sha256 == HOMEOWNER_ASSISTANT_GOLDEN_SHA256


def summarize(path: Path, world: Json, built: Built) -> GoldenSummary:
    """What was written, counted by the sets and the kinds of case."""
    of_set = {
        name: [case for case in built.cases if case["set"] == name]
        for name in SET_NAMES
    }

    def asks(name: str, of: str) -> int:
        return sum(1 for case in of_set[name] for ask in case["asks"] if of in ask)

    return GoldenSummary(
        path=path,
        sha256=hashlib.sha256(golden_text(built.cases).encode("ascii")).hexdigest(),
        seed=world.get("seed"),
        scale=world.get("scale"),
        kinds={
            name: tuple(
                sum(1 for case in of_set[name] if case["kind"] == kind)
                for kind in KIND_NAMES
            )
            for name in SET_NAMES
        },
        associations={
            name: len(dict.fromkeys(case["association"] for case in of_set[name]))
            for name in SET_NAMES
        },
        fact_asks={name: asks(name, "fact") for name in SET_NAMES},
        figure_asks={name: asks(name, "group") for name in SET_NAMES},
        no_pick={name: asks(name, "nothing") for name in SET_NAMES},
        left_short=tuple(built.left_short),
    )


def write_golden(folder: Path) -> GoldenSummary:
    """Write homeowner-assistant-golden.jsonl into `folder` from the
    world.json, the two documents files and the document-facts.jsonl there,
    which are read and not changed. No other file is touched, and nothing
    is written where the cases cannot be worked out."""
    try:
        world, documents, facts = read_world_files(folder)
    except ReplyCasesError as exc:
        raise QuestionCasesError(exc.reason) from exc
    built = build(world, documents, facts)
    path = folder / GOLDEN_FILE
    path.write_text(golden_text(built.cases), encoding="ascii", newline="\n")
    return summarize(path, world, built)


def read_cases(path: Path, set_name: str) -> list[Json]:
    """The cases of one set of a golden file, in file order."""
    try:
        return reply_cases.read_cases(path, set_name)
    except ReplyCasesError as exc:
        raise QuestionCasesError(exc.reason) from exc
