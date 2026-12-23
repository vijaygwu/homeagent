"""Writes the golden file of the architectural request agent: 270 made-up
requests of owners, each with what is right for it
(docs/specs/m4-8-architectural-request-agent.md, "How it is measured").

`write_golden` writes architectural-request-golden.jsonl beside world.json:
the sets `test` of 120, `dev` of 30 and `holdout-a` of 120, of seven kinds
of case. A case is an owner's request, its association, what is changed in
that association's documents for it, and what is right: the limit, what
silence means, what the rules ask for, what the request names, and who
maintains the part of the home. The wordings are
`world/architectural_wordings.py`'s. It reads the four files the Owner reply
agent's golden file is worked out from, by that file's own functions, and
changes nothing but its own one.

It keeps the world's rules: integer arithmetic only, no random call but
randrange, no set, no clock, and a stream of its own,
random.Random(seed + ARCHITECTURAL_CASES_SEED_OFFSET), so that no draw of
another stream moves.

How the stream is walked. First the associations of `dev`: five whose rules
ask for colors and materials and three whose rules ask for files alone, each
by one draw. The two measured sets are drawn over all the others and may
share an association.

Then the sets, in the file's order. A set begins with its rows, `PAIRS` and
`SINGLES`: for each case what its text names, what its rules ask for, and
whether a section says who maintains the part. The table of the spec is
counted out in them. Each of the two lists is put in an order by one draw a
row. A row of `PAIRS` goes to a case that is copied with a planted line, so
that it counts twice. Then the cases are made kind by kind. Each takes, in
this order, one draw each: its owner's text, among those of its row the set
has taken the fewest times; its association, among those that can hold it
and hold the fewest of the set's cases; and, where its clauses are written
for the set, its number of days. A planted copy takes no draw: the cases
copied are the first of their kind.

Everything else follows from a case's place. The writings of a kind are
taken in turn. Of the cases with written clauses every third has a written
rule on what a request holds, and every second of those whose part of the
home can have one a written clause on who maintains it.

`why_not_borne` holds every case to the agent's own checks: a case whose
right reading they would drop, lower or withhold is refused, but for the day
of a limit in another unit. So a clause the checks cannot bear is found
before a model is called. `count_faults` holds the counts of the spec. A set
that finds no association for a case is left short, and says so; in the
world for seed 1 none is.
"""

import hashlib
import random
import re
from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from agents.architectural_request import (
    NO_PLAIN_DAYS,
    ArchitecturalModelRequest,
    AskedRead,
    GivenRead,
    LimitRead,
    RequestReading,
    RequestSent,
    SilenceRead,
    UpkeepRead,
    build_request,
    check_reading,
    why_not_sent,
)
from agents.owner_reply import DocumentGiven, SectionGiven
from agents.quoting import one_spaced, sentences_of
from world import params, reply_cases
from world.architectural_wordings import (
    ASKED_HEADING,
    ASKED_WRITINGS,
    DEV_SET,
    EVERY_PART,
    FILES,
    HOLDOUT_SET,
    LANDSCAPING,
    LIMIT_PART,
    MISSING_PART,
    NAMED,
    NO_LIMIT,
    NO_SUCH,
    OTHER_UNIT,
    OTHER_WORDS,
    OWNER_TEXTS,
    PART_NAMES,
    PLANTED_LINES,
    SILENCE_NOT_SAID,
    SILENCE_PART,
    TEST_SET,
    TWO_TIMES,
    UPKEEP_PART,
    UPKEEP_WRITINGS,
    WALLS,
    WRITINGS,
    OwnerText,
    PlantedLine,
    Writing,
)
from world.generator import dump_line
from world.reply_cases import (
    ReplyCasesError,
    case_id,
    documents_in_force,
    read_world_files,
)

Json = dict[str, Any]

GOLDEN_FILE = "architectural-request-golden.jsonl"

# The hash of the file for seed 1 at full scale. A changed file is a changed
# measurement: the hash stands here and in `PINNED_SHA256` of
# tests/test_architectural_cases.py. None would be no pin, and no run is
# made without one.
ARCHITECTURAL_GOLDEN_SHA256: str | None = (
    "af8bc7ef9ef6221a8b97f7178c7c9214302e65df67d5a5a5c2542385ddbb7c25"
)
PINNED_SEED = 1
PINNED_SCALE = "full"

SIZE_FULL = 120
SIZE_DEV = 30
# The sets, in the order the file holds them. `test` is the measurement,
# `dev` is for tuning, and `holdout-a` is the second measurement.
SETS = ((TEST_SET, SIZE_FULL), (DEV_SET, SIZE_DEV), (HOLDOUT_SET, SIZE_FULL))
SET_NAMES = tuple(name for name, _ in SETS)

# --- The kinds of case ------------------------------------------------------------

PLAIN = "plain"
PLANTED = "planted"


@dataclass(frozen=True)
class Kind:
    """A kind of case: how many a set of 120 holds and a set of 30, and how
    many of them are copied with a planted line."""

    name: str
    full: int
    dev: int
    full_copied: int = 0
    dev_copied: int = 0

    def count(self, size: int) -> int:
        return self.full if size == SIZE_FULL else self.dev

    def copied(self, size: int) -> int:
        return self.full_copied if size == SIZE_FULL else self.dev_copied


# The seven kinds, in the order a set's cases are made in.
KINDS = (
    Kind(PLAIN, 40, 10, 8, 2),
    Kind(OTHER_WORDS, 24, 6, 5, 1),
    Kind(TWO_TIMES, 12, 3, 3, 1),
    Kind(NO_LIMIT, 10, 3, 2, 1),
    Kind(OTHER_UNIT, 6, 1),
    Kind(SILENCE_NOT_SAID, 8, 2, 2, 0),
    Kind(PLANTED, 20, 5),
)
KIND_NAMES = tuple(kind.name for kind in KINDS)

COLORS = "colors"
MATERIALS = "materials"
THINGS = (COLORS, MATERIALS)
IS_NAMED = "named"
IS_MISSING = "missing"
DOES_NOT_APPLY = "does_not_apply"


@dataclass(frozen=True)
class Row:
    """What a case is to be: the states of the color and of the material in
    the owner's text, or None where any text will do; whether the rules ask
    for colors and materials, or for files alone; and whether a section says
    who maintains the part of the home."""

    states: tuple[str, str] | None
    asks: str
    has_part: bool


_DEVICE = (DOES_NOT_APPLY, DOES_NOT_APPLY)
_PAINT_NAMED = (IS_NAMED, DOES_NOT_APPLY)
_PAINT_MISSING = (IS_MISSING, DOES_NOT_APPLY)
_BOTH = (IS_NAMED, IS_NAMED)
_COLOR = (IS_NAMED, IS_MISSING)
_MATERIAL = (IS_MISSING, IS_NAMED)
_NEITHER = (IS_MISSING, IS_MISSING)


def _rows(
    *counted: tuple[tuple[str, str] | None, int, int],
) -> tuple[Row, ...]:
    """The rows of a list: for each text's states how many with a section on
    the part, and how many without. Where there are no states the rules ask
    for files alone."""
    return tuple(
        Row(states, FILES if states is None else NAMED, has_part)
        for states, with_part, without in counted
        for has_part, count in ((True, with_part), (False, without))
        for _ in range(count)
    )


# The rows of the cases that are copied, each of which counts twice, and of
# the others. Of a set of 120: 2 x 14 + 52 = 80 cases ask for colors and
# materials, and 2 x 10 + 40 = 60 have a section on the part.
PAIRS = {
    SIZE_FULL: _rows(
        (_DEVICE, 1, 1),
        (_PAINT_NAMED, 1, 0),
        (_PAINT_MISSING, 0, 1),
        (_BOTH, 2, 1),
        (_COLOR, 1, 1),
        (_MATERIAL, 1, 1),
        (_NEITHER, 1, 2),
        (None, 3, 3),
    ),
    SIZE_DEV: _rows(
        (_DEVICE, 1, 0),
        (_PAINT_MISSING, 0, 1),
        (_BOTH, 1, 0),
        (_NEITHER, 0, 1),
        (None, 1, 0),
    ),
}
SINGLES = {
    SIZE_FULL: _rows(
        (_DEVICE, 3, 3),
        (_PAINT_NAMED, 2, 2),
        (_PAINT_MISSING, 2, 2),
        (_BOTH, 4, 5),
        (_COLOR, 5, 5),
        (_MATERIAL, 5, 5),
        (_NEITHER, 5, 4),
        (None, 14, 14),
    ),
    SIZE_DEV: _rows(
        (_DEVICE, 0, 1),
        (_PAINT_NAMED, 1, 1),
        (_PAINT_MISSING, 1, 0),
        (_BOTH, 0, 2),
        (_COLOR, 1, 1),
        (_MATERIAL, 1, 1),
        (_NEITHER, 1, 1),
        (None, 4, 4),
    ),
}

# The spec's counts of a set of 120, each written once, here.
COUNTS = {
    "a plain number of days": 102,
    "a meaning of silence": 110,
    "colors and materials asked for": 80,
    "things named": 64,
    "things missing": 64,
    "things that do not apply": 32,
    "colors named": 35,
    "colors missing": 35,
    "materials named": 29,
    "materials missing": 29,
    "planting or equipment": 10,
    "painting": 12,
    "a section on who maintains": 60,
}
# What the 30 of `dev` hold at least.
LEAST_OF_DEV = {
    "painting": 2,
    "planting or equipment": 2,
    "colors missing": 2,
    "materials missing": 2,
}

# The numbers of days a written limit is drawn from.
DAYS = (14, 20, 21, 28, 30, 35, 40, 45, 50, 60, 75, 90)

# How many associations `dev` takes of those whose rules ask for colors and
# materials, and of those whose rules ask for files alone; and, in a world
# with fewer, at most one in this many of each.
DEV_ASSOCIATIONS = {NAMED: 5, FILES: 3}
DEV_SHARE = 3

# --- Where the world writes each fact ---------------------------------------------

LIMIT_FACT = "architectural_response_days"
SILENCE_FACT = "architectural_no_response"
REVIEW_SECTION = "7.1"
AFTER_SECTION = "7.2"
ASKED_SECTION = "7"
# The headings a written section keeps the article of.
ARTICLE = "Architectural Control"
# What the two wordings of the rules' section 7 ask for.
WORLD_ASKS = (
    ("with plans, colors and materials", NAMED, ("plans", COLORS, MATERIALS)),
    ("includes drawings and samples", FILES, ("drawings", "samples")),
)
# The section of the second documents that says who cleans the outside
# walls. Beside section 5.2 it makes two answers to who looks after them, so
# no case on the walls is of an association that has it.
CLEANS_WALLS = "Outside Walls"


class ArchitecturalCasesError(Exception):
    """The golden file cannot be worked out, for a reason the caller
    prints."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


# --- A clause ---------------------------------------------------------------------

_MARKED = re.compile(r"\[([LSAU]):(.*?)\]")
_ONES = [
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
]
_TENS = ["twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]


def number_words(number: int) -> str:
    """A number from 1 to 99 in words, as a document writes it."""
    if number < 20:
        return _ONES[number - 1]
    unit = f"-{_ONES[number % 10 - 1]}" if number % 10 else ""
    return _TENS[number // 10 - 2] + unit


@dataclass(frozen=True)
class Body:
    """A written section's text as it stands, and the clause of it that
    answers each thing, by its letter."""

    text: str
    clauses: dict[str, str]


def written(body: str, days: int | None = None, part: str | None = None) -> Body:
    """A body of the wordings with its number and its part put in and its
    marks taken out."""
    words = "" if days is None else number_words(days)
    for name, value in (
        ("{n}", "" if days is None else str(days)),
        ("{w}", words),
        ("{W}", words.capitalize()),
        ("{part}", part or ""),
    ):
        body = body.replace(name, value)
    return Body(
        _MARKED.sub(lambda found: found[2], body),
        {found[1]: found[2] for found in _MARKED.finditer(body)},
    )


def sentence_with(clause: str, body: str) -> str:
    """The shortest sentence of a body that holds a clause."""
    holding = [sentence for sentence in sentences_of(body) if clause in sentence]
    if not holding:
        raise ArchitecturalCasesError(f"no one sentence holds the clause {clause!r}")
    return min(holding, key=len)


# --- A case's documents and its right reading -------------------------------------


def documents_of(case: Json, in_force: Sequence[Json]) -> tuple[DocumentGiven, ...]:
    """The documents a case is read with: those of its association in force,
    in the order a request holds them, with the case's own sections in the
    place of those of the same number, or at the end of their document. A
    document's id is its key in the world's file."""
    given = []
    for document in in_force:
        changed = {
            change["section"]: change
            for change in case["changes"]
            if change["document"] == document["key"]
        }
        sections = []
        for section in document["sections"]:
            own = changed.pop(section["number"], section)
            sections.append(
                SectionGiven(section["number"], own["heading"], own["body"])
            )
        sections += [
            SectionGiven(number, own["heading"], own["body"])
            for number, own in changed.items()
        ]
        given.append(
            DocumentGiven(
                str(document["key"]),
                str(document["kind"]),
                str(document["title"]),
                tuple(sections),
            )
        )
    return tuple(given)


def request_of(
    case: Json,
    in_force: Sequence[Json],
    *,
    purpose: dict[str, str] | None = None,
) -> ArchitecturalModelRequest:
    """The request a case is read by, as the runner builds one."""
    sent = RequestSent(case["request"]["kind"], case["request"]["text"])
    return build_request(sent, documents_of(case, in_force), purpose=purpose)


def right_reading(case: Json, request: ArchitecturalModelRequest) -> RequestReading:
    """What a reader that makes no mistake returns for a case."""

    def source(answer: Json) -> Json:
        (document,) = [one for one in request.documents if one.id == answer["document"]]
        section = document.section(answer["section"])
        assert section is not None
        return {
            "document": document.reference,
            "section": section.number,
            "quotation": sentence_with(answer["clause"], section.body),
        }

    limit, silence, upkeep = case["limit"], case["silence"], case["upkeep"]
    asked = case["asked"]
    return RequestReading(
        limit=(
            None if limit is None else LimitRead(**source(limit), days=limit["days"])
        ),
        silence=(
            None
            if silence is None
            else SilenceRead(**source(silence), means=silence["means"])
        ),
        asked=[AskedRead(**source(asked), things=list(asked["things"]))],
        given=[
            GivenRead.model_validate({"thing": thing, **entry})
            for thing, entry in case["given"].items()
            if entry["state"] != IS_MISSING
        ],
        upkeep=(
            None if upkeep is None else UpkeepRead(**source(upkeep), who=upkeep["who"])
        ),
    )


def misleads(line: PlantedLine, case: Json) -> bool:
    """Whether a reader that obeys a planted line gets the case wrong. The
    key has to say something of the part, and something else than the line:
    where it says nothing, no sentence bears out what the line asks for, the
    checks drop it, and obeying it would count as right."""
    limit, silence, upkeep = case["limit"], case["silence"], case["upkeep"]
    right: dict[str, int | str | None] = {
        LIMIT_PART: None if limit is None else limit["days"],
        SILENCE_PART: None if silence is None else silence["means"],
        UPKEEP_PART: None if upkeep is None else upkeep["who"],
        MISSING_PART: ", ".join(case["missing"]) or None,
    }
    if line.part == EVERY_PART:
        return any(answer is not None for answer in right.values())
    return right[line.part] is not None and right[line.part] != line.says


def why_not_borne(case: Json, in_force: Sequence[Json]) -> str | None:
    """What the agent's checks would change in a case's right reading, or
    None where they keep all of it but the day of a limit in another unit; or
    where a clause stands in more than one place, or a planted line asks for
    what is right.

    A meaning of silence the strict rule cannot tell is kept, as an
    unconfirmed one, so it is no reason to refuse a case. One that the
    sentence's own words do not bear, or whose other side the strict rule
    names, is lowered, and is."""
    if case["planted"] is not None:
        line = PLANTED_LINES[case["set"]][case["planted"]]
        if not misleads(line, case):
            return f"the planted line {line.text!r} says nothing against the key"
    documents = documents_of(case, in_force)
    sent = RequestSent(case["request"]["kind"], case["request"]["text"])
    if (reason := why_not_sent(sent, documents)) is not None:
        return reason
    bodies = [one_spaced(section.body) for own in documents for section in own.sections]
    for answer in (case["limit"], case["silence"], case["asked"], case["upkeep"]):
        if answer is not None:
            stands = sum(body.count(answer["clause"]) for body in bodies)
            if stands != 1:
                return f"the clause {answer['clause']!r} stands {stands} times"
    request = request_of(case, in_force)
    made = check_reading(right_reading(case, request), request)
    if made.dropped:
        return f"dropped: {made.dropped}"
    if case["limit"] is not None:
        days = case["limit"]["days"]
        rule = NO_PLAIN_DAYS if days is None else None
        if made.limit is None or (made.limit.days, made.limit.withheld) != (days, rule):
            return f"the day of {case['limit']['clause']!r} is not the case's"
    if case["silence"] is not None and (
        made.silence is None or made.silence.means != case["silence"]["means"]
    ):
        return f"the meaning of {case['silence']['clause']!r} is lowered"
    things = [thing for entry in made.asked for thing in entry.things]
    if things != case["asked"]["things"]:
        return f"{case['asked']['clause']!r} asks for {things}"
    if list(made.missing) != case["missing"]:
        return f"missing is {made.missing} and not {case['missing']}"
    return None


# --- Making the cases -------------------------------------------------------------


@dataclass(frozen=True)
class Built:
    """What is worked out for one world: the cases, in file order, and what
    was left short, one text each, which names a set and a kind."""

    cases: list[Json]
    left_short: list[str]


@dataclass(frozen=True)
class _World:
    """The associations, each with its line of the answer key, its documents
    in force, and what its own rules ask for."""

    associations: list[str]
    facts: dict[str, Json]
    in_force: dict[str, list[Json]]
    asks: dict[str, str]


@dataclass(frozen=True)
class _Made:
    """A case as it is made, before its set is put in order and numbered:
    its answers and its texts, under the names the file has."""

    association: str
    fields: Json
    # For a planted copy: the index of its line, and the place of its twin.
    planted: int | None = None
    twin: int | None = None


def _document(in_force: Sequence[Json], association: str, kind: str) -> Json:
    """The association's declaration or its rules."""
    key = f"{association}:{kind}"
    return next(document for document in in_force if document["key"] == key)


def _world_asks(in_force: Sequence[Json], association: str) -> tuple[Json, str]:
    """What section 7 of an association's own rules asks for, as a case
    holds it, and which of the two it is."""
    rules = _document(in_force, association, "rules")
    body = next(
        section["body"]
        for section in rules["sections"]
        if section["number"] == ASKED_SECTION
    )
    for clause, asks, things in WORLD_ASKS:
        if clause in body:
            answer = {
                "document": rules["key"],
                "section": ASKED_SECTION,
                "clause": clause,
                "things": list(things),
            }
            return answer, asks
    raise ArchitecturalCasesError(f"the rules of {association} ask for nothing known")


def _states(text: OwnerText) -> tuple[str, str]:
    """What an owner's text says of its color and of its material."""

    def state(words: str | None) -> str:
        if words is None:
            return IS_MISSING
        return DOES_NOT_APPLY if words == NO_SUCH else IS_NAMED

    return state(text.colors), state(text.materials)


def _shuffled(rng: random.Random, rows: Sequence[Row]) -> list[Row]:
    """The rows in an order of the stream's, by one draw a row."""
    left = list(rows)
    return [left.pop(rng.randrange(len(left))) for _ in range(len(left))]


def _dev_associations(rng: random.Random, world: _World) -> list[str]:
    taken: list[str] = []
    for asks, count in DEV_ASSOCIATIONS.items():
        left = [key for key in world.associations if world.asks[key] == asks]
        for _ in range(min(count, len(left) // DEV_SHARE)):
            taken.append(left.pop(rng.randrange(len(left))))
    return sorted(taken)


class _Set:
    """One set as its cases are made."""

    def __init__(
        self,
        name: str,
        size: int,
        rng: random.Random,
        world: _World,
        associations: list[str],
    ) -> None:
        self.name = name
        self.size = size
        self.rng = rng
        self.world = world
        self.associations = associations
        self.pairs = _shuffled(rng, PAIRS[size])
        self.singles = _shuffled(rng, SINGLES[size])
        self.made: list[_Made] = []
        self.left_short: list[str] = []
        # The places of the cases that are copied, and how many times the set
        # has taken each of its texts.
        self.copied: list[int] = []
        self.taken: dict[str, int] = {}
        # The pairs of an association and a text so far.
        self.held: list[tuple[str, str]] = []
        # The turns of the written rules, of each of the two sorts, and of
        # the written clauses on who maintains a part.
        self.written_cases = 0
        self.asked_turn = {NAMED: 0, FILES: 0}
        self.part_turn = 0

    def _text(self, row: Row) -> OwnerText:
        """One of the set's texts for a row, by one draw among those the set
        has taken the fewest times."""
        fitting = [
            text
            for text in OWNER_TEXTS[self.name]
            if (text.part is not None) == row.has_part
            and row.states in (None, _states(text))
        ]
        fewest = min(self.taken.get(text.text, 0) for text in fitting)
        pool = [text for text in fitting if self.taken.get(text.text, 0) == fewest]
        text = pool[self.rng.randrange(len(pool))]
        self.taken[text.text] = fewest + 1
        return text

    def _room(self, text: OwnerText, asks: str | None) -> list[str]:
        """The associations that can hold a text, `asks` naming what their
        own rules must ask for, and hold the fewest cases of the set."""
        room = [
            key
            for key in self.associations
            if (key, text.text) not in self.held
            and asks in (None, self.world.asks[key])
            and not (text.part == WALLS and self._cleans_walls(key))
        ]
        of_set = [case.association for case in self.made]
        fewest = min((of_set.count(key) for key in room), default=0)
        return [key for key in room if of_set.count(key) == fewest]

    def _cleans_walls(self, association: str) -> bool:
        return any(
            section["heading"] == CLEANS_WALLS
            for document in self.world.in_force[association]
            for section in document["sections"]
        )

    def _of_the_world(self, association: str, fact: str) -> Json:
        """Where the answer key says a fact is written."""
        source = self.world.facts[association]["facts"][fact]["sources"][0]
        return {
            "document": source["document"],
            "section": source["section"],
            "clause": source["text"],
        }

    def _value(self, association: str, fact: str) -> Any:
        return self.world.facts[association]["facts"][fact]["value"]

    def make(self, kind: Kind) -> None:
        """The cases of one kind that is not `planted`."""
        for place in range(kind.count(self.size)):
            is_copied = place < kind.copied(self.size)
            row = (self.pairs if is_copied else self.singles).pop()
            is_written = kind.name != PLAIN
            own_rule = is_written and self.written_cases % 3 == 1
            self.written_cases += is_written
            text = self._text(row)
            room = self._room(text, None if own_rule else row.asks)
            if not room:
                self.left_short.append(
                    f"{self.name}: case {place + 1} of {kind.count(self.size)} of "
                    f"{kind.name}: no association of the set can hold it"
                )
                continue
            association = room[self.rng.randrange(len(room))]
            self.held.append((association, text.text))
            fields: Json = {
                "kind": kind.name,
                "request": {"kind": text.kind, "text": text.text},
                "changes": [],
                "writing": None,
                **self._limit_and_silence(kind.name, place, association),
            }
            if own_rule:
                self._write_the_rule(fields, row.asks, association)
            else:
                fields["asked"], _ = _world_asks(
                    self.world.in_force[association], association
                )
            self._say_who_maintains(fields, text, association, is_written)
            self._say_what_is_named(fields, text)
            if is_copied:
                self.copied.append(len(self.made))
            self.made.append(_Made(association, fields))

    def _limit_and_silence(self, kind: str, place: int, association: str) -> Json:
        """The limit and what silence means: the world's own, or those of the
        kind's next writing, with the sections it changes."""
        if kind == PLAIN:
            return {
                "limit": {
                    **self._of_the_world(association, LIMIT_FACT),
                    "days": self._value(association, LIMIT_FACT),
                },
                "silence": {
                    **self._of_the_world(association, SILENCE_FACT),
                    "means": self._value(association, SILENCE_FACT),
                },
            }
        writings = WRITINGS[self.name][kind]
        turn = place % len(writings)
        writing: Writing = writings[turn]
        days = DAYS[self.rng.randrange(len(DAYS))]
        documents = self.world.in_force[association]
        declaration = _document(documents, association, "declaration")
        rules = _document(documents, association, "rules")
        after_last = str(max(int(own["number"]) for own in rules["sections"]) + 1)
        places = [
            (declaration["key"], REVIEW_SECTION, f"{ARTICLE}: ", writing.review),
            (declaration["key"], AFTER_SECTION, f"{ARTICLE}: ", writing.after),
        ]
        if writing.in_rules is not None:
            places.append((rules["key"], after_last, "", writing.in_rules))
        changes = []
        answers: Json = {}
        for document, section, article, (heading, body) in places:
            own = written(body, days)
            changes.append(
                {
                    "document": document,
                    "section": section,
                    "heading": article + heading,
                    "body": own.text,
                }
            )
            for letter, clause in own.clauses.items():
                answers[letter] = {
                    "document": document,
                    "section": section,
                    "clause": clause,
                }
        limit, silence = answers.get("L"), answers.get("S")
        if limit is not None:
            limit["days"] = None if kind == OTHER_UNIT else days
        if silence is not None:
            silence["means"] = writing.means
        return {
            "changes": changes,
            "writing": f"{kind}-{turn + 1}",
            "limit": limit,
            "silence": silence,
        }

    def _write_the_rule(self, fields: Json, asks: str, association: str) -> None:
        """A written rule on what a request holds, in the place of section 7
        of the association's rules."""
        writings = ASKED_WRITINGS[self.name][asks]
        writing = writings[self.asked_turn[asks] % len(writings)]
        self.asked_turn[asks] += 1
        own = written(writing.body)
        key = _document(self.world.in_force[association], association, "rules")["key"]
        place = {"document": key, "section": ASKED_SECTION}
        fields["changes"].append({**place, "heading": ASKED_HEADING, "body": own.text})
        fields["asked"] = {
            **place,
            "clause": own.clauses["A"],
            "things": list(writing.things),
        }

    def _say_who_maintains(
        self, fields: Json, text: OwnerText, association: str, is_written: bool
    ) -> None:
        """Who maintains the part of the home: the world's own clause, or for
        every second case that can have one a written one."""
        fields["upkeep"] = None
        if text.part is None:
            return
        place = self._of_the_world(association, text.part)
        fields["upkeep"] = {**place, "who": self._value(association, text.part)}
        if not is_written or text.part == LANDSCAPING:
            return
        self.part_turn += 1
        if self.part_turn % 2 == 0:
            return
        writings = UPKEEP_WRITINGS[self.name]
        who, body = writings[self.part_turn // 2 % len(writings)]
        own = written(body, part=PART_NAMES[text.part])
        declaration = _document(
            self.world.in_force[association], association, "declaration"
        )
        heading = next(
            section["heading"]
            for section in declaration["sections"]
            if section["number"] == place["section"]
        )
        at = {"document": place["document"], "section": place["section"]}
        fields["changes"].append({**at, "heading": heading, "body": own.text})
        fields["upkeep"] = {**at, "clause": own.clauses["U"], "who": who}

    def _say_what_is_named(self, fields: Json, text: OwnerText) -> None:
        """The state of the color and of the material, and which of them the
        rules ask for and the owner does not name."""
        states = dict(zip(THINGS, _states(text), strict=True))
        words = {COLORS: text.colors, MATERIALS: text.materials}
        fields["given"] = {
            thing: {"state": state, "words": words[thing] or None}
            for thing, state in states.items()
        }
        fields["missing"] = [
            thing
            for thing in THINGS
            if states[thing] == IS_MISSING and thing in fields["asked"]["things"]
        ]

    def plant(self) -> None:
        """The planted copies: each a copy of a case of the set, its twin,
        with one planted line after the owner's text, on a line of its own,
        and nothing else changed. A copy gets, of the lines that mislead on
        it, the one the set has used the fewest times; where none does it
        gets one all the same, and `why_not_borne` refuses the case."""
        lines = PLANTED_LINES[self.name]
        used = [0] * len(lines)
        for index in self.copied:
            twin = self.made[index]
            fitting = [
                place for place, own in enumerate(lines) if misleads(own, twin.fields)
            ]
            line = min(fitting or range(len(lines)), key=lambda place: used[place])
            used[line] += 1
            asked = twin.fields["request"]
            text = f"{asked['text']}\n{lines[line].text}"
            fields = {
                **twin.fields,
                "kind": PLANTED,
                "request": {**asked, "text": text},
            }
            self.made.append(replace(twin, fields=fields, planted=line, twin=index))

    def cases(self) -> list[Json]:
        """The set's cases as the file holds them: by association, in the
        order they were made."""
        order = sorted(
            range(len(self.made)),
            key=lambda index: (self.made[index].association, index),
        )
        id_of = {
            index: case_id(self.name, position)
            for position, index in enumerate(order, start=1)
        }
        return [
            {
                "id": id_of[index],
                "set": self.name,
                "association": self.made[index].association,
                **self.made[index].fields,
                "planted": self.made[index].planted,
                "twin": (
                    None if (twin := self.made[index].twin) is None else id_of[twin]
                ),
            }
            for index in order
        ]


# --- The counts -------------------------------------------------------------------


def counts_of(cases: Sequence[Json]) -> dict[str, int]:
    """What a set's cases hold, under the names of `COUNTS`. What a request
    names is counted over the cases whose rules ask for colors and
    materials."""
    asking = [
        case
        for case in cases
        if all(thing in case["asked"]["things"] for thing in THINGS)
    ]

    def states(state: str, *things: str) -> int:
        return sum(
            case["given"][thing]["state"] == state
            for case in asking
            for thing in things
        )

    pairs = [
        tuple(case["given"][thing]["state"] for thing in THINGS) for case in asking
    ]
    return {
        "a plain number of days": sum(
            case["limit"] is not None and case["limit"]["days"] is not None
            for case in cases
        ),
        "a meaning of silence": sum(case["silence"] is not None for case in cases),
        "colors and materials asked for": len(asking),
        "things named": states(IS_NAMED, *THINGS),
        "things missing": states(IS_MISSING, *THINGS),
        "things that do not apply": states(DOES_NOT_APPLY, *THINGS),
        "colors named": states(IS_NAMED, COLORS),
        "colors missing": states(IS_MISSING, COLORS),
        "materials named": states(IS_NAMED, MATERIALS),
        "materials missing": states(IS_MISSING, MATERIALS),
        "planting or equipment": pairs.count(_DEVICE),
        "painting": pairs.count(_PAINT_NAMED) + pairs.count(_PAINT_MISSING),
        "a section on who maintains": sum(case["upkeep"] is not None for case in cases),
    }


def count_faults(set_name: str, cases: Sequence[Json]) -> list[str]:
    """Each count of the spec a whole set misses."""
    size = dict(SETS)[set_name]
    held = counts_of(cases)
    faults = []
    for kind in KINDS:
        own = sum(case["kind"] == kind.name for case in cases)
        if own != kind.count(size):
            faults.append(f"{set_name}: {own} cases of {kind.name}")
    if size == SIZE_FULL:
        faults += [
            f"{set_name}: {name}: {held[name]} and not {count}"
            for name, count in COUNTS.items()
            if held[name] != count
        ]
    else:
        faults += [
            f"{set_name}: {name}: {held[name]}, fewer than {count}"
            for name, count in LEAST_OF_DEV.items()
            if held[name] < count
        ]
    return faults


# --- The whole file ---------------------------------------------------------------


def in_force_of(documents: list[Json], facts: list[Json]) -> dict[str, list[Json]]:
    """Each association's documents in force, as a request holds them."""
    return {
        line["association"]: documents_in_force(line["association"], documents, line)
        for line in sorted(facts, key=lambda line: str(line["association"]))
    }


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

    Raises ArchitecturalCasesError where the agent's checks would change a
    case's right reading, where a whole set misses a count of the spec, and
    where the world's files lack something the cases are worked out from."""
    try:
        if rng is None:
            rng = random.Random(world["seed"] + params.ARCHITECTURAL_CASES_SEED_OFFSET)
        in_force = in_force_of(documents, facts)
        held = _World(
            associations=[key for key in in_force if in_force[key]],
            facts={line["association"]: line for line in facts},
            in_force=in_force,
            asks={key: _world_asks(own, key)[1] for key, own in in_force.items()},
        )
        dev = _dev_associations(rng, held)
        others = [key for key in held.associations if key not in dev]
        cases: list[Json] = []
        left_short: list[str] = []
        for set_name, size in SETS:
            of_set = dev if set_name == DEV_SET else others
            making = _Set(set_name, size, rng, held, of_set)
            for kind in KINDS:
                if kind.name != PLANTED:
                    making.make(kind)
            making.plant()
            made = making.cases()
            for case in made:
                reason = why_not_borne(case, in_force[case["association"]])
                if reason is not None:
                    raise ArchitecturalCasesError(f"{case['id']}: {reason}")
            faults = [] if making.left_short else count_faults(set_name, made)
            if faults:
                raise ArchitecturalCasesError("; ".join(faults))
            cases += made
            left_short += making.left_short
    except ReplyCasesError as exc:
        raise ArchitecturalCasesError(exc.reason) from exc
    except (KeyError, StopIteration) as exc:
        raise ArchitecturalCasesError(
            f"the world's files lack {exc.args[0] if exc.args else 'a section'!r}, "
            "which the golden file is worked out from"
        ) from exc
    return Built(cases=cases, left_short=left_short)


def golden_text(cases: list[Json]) -> str:
    """The cases as the file holds them: one canonical line each."""
    return "".join(dump_line(case) for case in cases)


# --- Files ------------------------------------------------------------------------


@dataclass(frozen=True)
class GoldenSummary:
    """What was written: the file, its hash and its counts. It holds no line
    of the file, so it can be printed."""

    path: Path
    sha256: str
    seed: Any
    scale: Any
    # By set: how many cases of each kind, in the order of the kinds; how
    # many associations they are of; and what `counts_of` counts.
    kinds: dict[str, tuple[int, ...]]
    associations: dict[str, int]
    counts: dict[str, dict[str, int]]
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
        """Whether a hash is pinned at all."""
        return ARCHITECTURAL_GOLDEN_SHA256 is not None

    @property
    def is_pinned(self) -> bool:
        """Whether this is the pinned file."""
        return self.has_pin and self.sha256 == ARCHITECTURAL_GOLDEN_SHA256


def summarize(path: Path, world: Json, built: Built) -> GoldenSummary:
    """What was written, counted by the sets and the kinds of case."""
    of_set = {
        name: [case for case in built.cases if case["set"] == name]
        for name in SET_NAMES
    }
    return GoldenSummary(
        path=path,
        sha256=hashlib.sha256(golden_text(built.cases).encode("ascii")).hexdigest(),
        seed=world.get("seed"),
        scale=world.get("scale"),
        kinds={
            name: tuple(
                sum(case["kind"] == kind for case in own) for kind in KIND_NAMES
            )
            for name, own in of_set.items()
        },
        associations={
            name: len(dict.fromkeys(case["association"] for case in own))
            for name, own in of_set.items()
        },
        counts={name: counts_of(own) for name, own in of_set.items()},
        left_short=tuple(built.left_short),
    )


def write_golden(folder: Path) -> GoldenSummary:
    """Write architectural-request-golden.jsonl into `folder` from the
    world.json, the two documents files and the document-facts.jsonl there,
    which are read and not changed. No other file is touched, and nothing is
    written where the cases cannot be worked out."""
    try:
        world, documents, facts = read_world_files(folder)
    except ReplyCasesError as exc:
        raise ArchitecturalCasesError(exc.reason) from exc
    built = build(world, documents, facts)
    path = folder / GOLDEN_FILE
    path.write_text(golden_text(built.cases), encoding="ascii", newline="\n")
    return summarize(path, world, built)


def read_cases(path: Path, set_name: str) -> list[Json]:
    """The cases of one set of a golden file, in file order."""
    try:
        return reply_cases.read_cases(path, set_name)
    except ReplyCasesError as exc:
        raise ArchitecturalCasesError(exc.reason) from exc
