"""Writes the inspections of the synthetic world: a rule line of each kind
for every association, two rounds of photographs of one association, and
what the made-up company found, wrote and closed.

It is part of the synthetic world's code and keeps its rules: integer
arithmetic only, no random call but randrange, no set, no clock, and a
stream of its own, random.Random(seed + INSPECTIONS_SEED_OFFSET), so that
no draw of the eight older streams moves. It reads world.json,
documents.jsonl and document-facts.jsonl and changes nothing but its own
one file.

The rules are those of "The world's file" in
docs/specs/m4-7-1-inspections.md. The draws are taken in this order, each
whatever its result is used for:

1. every association, in key order, one draw of `randrange(PICKUP_DAYS)`:
   the weekday its containers are collected on, Monday to Friday;
2. each of the first hundred homes of the walked association, by label,
   the draws of `HOME_DRAWS`, in that order;
3. one draw for each place of a shuffle of those hundred homes, from the
   last place down to the second: `randrange(place + 1)`.

Who shows what follows from the shuffled order by fixed tables,
`FIRST_CONDITIONS` to `PUT_RIGHT`, so that the numbers the spec states
hold for every seed. A condition is
drawn only where `world.sightings.breaches` names its kind for the
association's own wordings on the round's day, and the build fails where
`breaches` gives no answer or another one.

A picture is a drawing made by `world.pictures`, of a made-up home. Every
observation is written for this project, says what is seen and where, and
names no person and no rule.
"""

import hashlib
import json
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from inspections.house_number import house_number
from inspections.kinds import LAWN, TRASH_CONTAINERS, VEHICLES
from inspections.letter import Home, Quoted, Seen, notice_letter
from world import params, pictures
from world.documents import DOCUMENTS_FILE, FACTS_FILE, SECTIONS, document_key
from world.generator import WORLD_FILE, day_offset, day_string, dump_line
from world.sightings import InForce, breaches

Json = dict[str, Any]

INSPECTIONS_FILE = "inspections.jsonl"
# Written by load_inspections. A new file makes it stale.
REPORT_FILE = "inspections-report.json"

# The file for seed 1 at full scale, as the builder reported it.
INSPECTIONS_SHA256 = "819b73a501f7715f0152db8e558319261695dfe6683f2fa9f481513756cd2246"
PINNED_SEED = 1
PINNED_SCALE = "full"

# The three kinds this file and the first golden file were written with
# (docs/specs/m4-7-1-inspections.md), in their order. The code that writes
# either walks this tuple and never `RULE_KINDS` of `inspections/kinds.py`,
# which a later piece lengthens, so that each file is written as it was
# (docs/specs/m4-7-3-three-more-kinds.md).
FIRST_KINDS = (LAWN, TRASH_CONTAINERS, VEHICLES)

# The six types of line, in the order the file first holds one of each.
RULE = "rule"
ROUND = "round"
PHOTOGRAPH = "photograph"
FINDING = "finding"
NOTICE = "notice"
CLOSING = "closing"
LINE_TYPES = (RULE, ROUND, PHOTOGRAPH, FINDING, NOTICE, CLOSING)

# --- The rule lines -------------------------------------------------------------

# The template whose section is the rule of each kind, in the order an
# association's lines are written in.
RULE_TEMPLATES = (
    (VEHICLES, "rules_parking"),
    (TRASH_CONTAINERS, "rules_trash"),
    (LAWN, "declaration_landscaping_of_a_lot"),
)
# A lawn has a rule line only where this fact is the owner's: where the
# association maintains a lot's landscaping an owner has no duty for it.
LAWN_FACT = "maintenance_lot_landscaping"
OWNER = "owner"
# The containers are collected on a weekday, Monday for 0 to Friday for 4.
PICKUP_DAYS = 5

# --- The rounds -----------------------------------------------------------------

# The association that is walked, and how many of its homes, the first by
# label.
ASSOCIATION = "assoc-001"
HOMES = 100
# A round is walked on the first day from each of these on that is neither
# the association's pickup weekday nor the day before it.
ROUNDS_FROM = ("2025-02-10", "2025-03-10")
# 2025-01-01, the day the world's days are counted from, is a Wednesday.
FIRST_DAY_WEEKDAY = 2
# A notice is dated this many days after its round, and gives this many
# days to put the thing right.
NOTICE_AFTER_DAYS = 2
CURE_DAYS = 14
DRAWING = 1

# The draws of one home, in order: a name and the bound given to randrange.
# The three of an observation choose among the texts of a condition, whose
# number divides the bound.
OBSERVATION_DRAW = 12
HOME_DRAWS = (
    ("shape", pictures.HOUSE_SHAPES),
    ("wall", pictures.WALL_COLOURS),
    ("roof", pictures.ROOF_COLOURS),
    ("garden", pictures.GARDENS),
    ("car_round_1", 2),
    ("car_round_2", 2),
    ("observation_round_1", OBSERVATION_DRAW),
    ("second_observation_round_1", OBSERVATION_DRAW),
    ("observation_round_2", OBSERVATION_DRAW),
)

# What a home shows where it shows nothing a rule speaks of.
KEPT = "kept"
OVERGROWN = "overgrown"
NO_CONTAINERS = "none"
CAR_ON_DRIVEWAY = "car_on_driveway"
# The conditions a kind can be seen by, in the order they are handed out.
# Which of them a wording forbids is `breaches`' to say.
CONDITIONS: dict[str, tuple[str, ...]] = {
    LAWN: (OVERGROWN,),
    TRASH_CONTAINERS: ("at_curb", "beside_garage", "bags"),
    VEHICLES: ("car_on_lawn", "car_across_walk", "trailer", "boat"),
}

# Who shows what, by a home's place in the shuffled order, counted from 0.
# In round 1 the homes at the first twelve places show a condition: five a
# lawn, four containers and three a vehicle. Two of the twelve show a
# second condition, of another kind.
FIRST_CONDITIONS = (
    (LAWN, (0, 1, 2, 3, 4)),
    (TRASH_CONTAINERS, (5, 6, 7, 8)),
    (VEHICLES, (9, 10, 11)),
)
SECOND_CONDITIONS = ((0, VEHICLES), (5, LAWN))
# In round 2 the conditions of these places are gone: both conditions of
# each of the two homes that had two, and the one condition of four others.
# The six others are still there.
GONE = (0, 5, 1, 6, 7, 9)
# Three homes that were clean in round 1 show a new condition in round 2,
# one of each kind.
NEW_CONDITIONS = ((12, LAWN), (13, TRASH_CONTAINERS), (14, VEHICLES))
# Of the homes that are clean in both rounds, two are covered in round 2
# and one shows the number of another home of the association.
COVERED = (15, 16)
OTHER_NUMBER = 17
# What the made-up company did in round 2: a finding on two of the six
# homes whose condition is still there, a second notice for the first of
# those two, and a closing as put right for two of the four homes whose one
# condition is gone.
SEEN_AGAIN = (2, 10)
SECOND_NOTICE = 2
PUT_RIGHT = (1, 6)

# What the made-up company wrote of each condition: what is seen and where,
# in one sentence. Written for this project. None names a person or a rule.
OBSERVATIONS: dict[str, tuple[str, ...]] = {
    OVERGROWN: (
        "The front lawn has not been mowed and weeds stand above the door's sill.",
        "Grass and weeds across the whole front yard stand above the door's sill.",
        "The front yard is overgrown, with tall grass and weeds up to the street.",
        "Tall grass and weeds cover the front lawn and reach above the door's sill.",
    ),
    "at_curb": (
        "Two wheeled bins stand at the street's edge in front of the home.",
        "The trash and recycling bins stand at the curb beside the driveway.",
        "Two bins have been left out at the edge of the street.",
        "Both wheeled bins stand by the street, beyond the end of the driveway.",
    ),
    "beside_garage": (
        "Two wheeled bins stand beside the garage, in view from the street.",
        "The trash and recycling bins are kept beside the garage, in the open.",
        "Two bins stand in the open next to the garage door.",
        "Both wheeled bins stand against the side of the garage, in plain view.",
    ),
    "bags": (
        "Bags of trash are heaped beside the garage.",
        "Several tied trash bags lie on the paved strip next to the garage.",
        "A heap of trash bags stands in the open beside the garage, with no bin.",
        "Trash bags are piled against the side of the garage, in plain view.",
    ),
    "car_on_lawn": (
        "A car is parked on the grass of the front yard.",
        "A car stands on the front lawn, between the house and the walk.",
        "A car has been left on the lawn in front of the home.",
        "A car is parked on the front yard's grass and not on the driveway.",
    ),
    "car_across_walk": (
        "A car is parked across the walk to the front door.",
        "A car stands across the front walk, in front of the door.",
        "A car blocks the walk that leads to the front door.",
        "A car has been left across the walkway before the front door.",
    ),
    "trailer": (
        "A trailer stands on the driveway.",
        "An open trailer is kept on the driveway in front of the garage.",
        "A trailer has been left on the driveway of the home.",
        "A utility trailer is parked on the driveway.",
    ),
    "boat": (
        "A boat on its trailer stands on the driveway.",
        "A boat is kept on a trailer on the driveway, near the street.",
        "A boat on a trailer has been left on the driveway of the home.",
        "A boat and its trailer are parked on the driveway.",
    ),
    # The four conditions of the second drawing
    # (docs/specs/m4-7-3-three-more-kinds.md): weeds in the paving, mildew
    # on the wall, and a mailbox that leans or is down. The entries above
    # are as they were: the pin of inspections.jsonl holds them.
    "weeds": (
        "Weeds grow through the joints of the front walk and of the driveway.",
        "Green weeds stand in the cracks of the driveway and along the walk.",
        "Tufts of weeds have come up through the paving of the walk and the driveway.",
        "Weeds stand in several places on the driveway and on the walk to the door.",
    ),
    "mildew": (
        "Dark streaks of mildew run down the front wall from under the roof.",
        "The wall beside the front door is stained with dark streaks below the eave.",
        "Mildew stains the front wall in dark streaks that run down from the roof.",
        "Dark stains run down the siding of the front wall, beside the door.",
    ),
    "leaning": (
        "The mailbox at the street leans well off upright on its post.",
        "The mailbox's post leans to one side at the edge of the street.",
        "The mailbox and its post stand at a slant by the street.",
        "The post of the mailbox is no longer straight, and the box leans with it.",
    ),
    "down": (
        "The mailbox and its post lie on the ground at the edge of the street.",
        "The mailbox has fallen over and lies by the street with its post.",
        "The mailbox's post is down, and the box lies on the ground by the street.",
        "The mailbox lies flat on the ground at the street's edge, post and all.",
    ),
}


class InspectionsError(Exception):
    """The inspections cannot be worked out, for a reason the caller
    prints."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


# --- Days -----------------------------------------------------------------------


@dataclass(frozen=True)
class Day:
    """A day of the world, held as its text, YYYY-MM-DD. It is what
    `breaches` asks of a day and what a letter asks of one."""

    text: str

    @property
    def year(self) -> int:
        return int(self.text[:4])

    @property
    def month(self) -> int:
        return int(self.text[5:7])

    @property
    def day(self) -> int:
        return int(self.text[8:])

    def weekday(self) -> int:
        """0 for Monday to 6 for Sunday."""
        return (day_offset(self.text) + FIRST_DAY_WEEKDAY) % 7

    def after(self, days: int) -> "Day":
        """The day `days` days later."""
        return Day(day_string(day_offset(self.text) + days))


def round_day(start: str, pickup_weekday: int) -> Day:
    """The first day from `start` on that is neither the pickup weekday nor
    the day before it."""
    day = Day(start)
    while day.weekday() in (pickup_weekday, (pickup_weekday - 1) % 7):
        day = day.after(1)
    return day


# --- Keys -----------------------------------------------------------------------


def rule_key(association: str, kind: str) -> str:
    return f"{association}:rule:{kind}"


def round_key(association: str, number: int) -> str:
    return f"{association}:round:{number}"


def photograph_key(walked: str, unit: str) -> str:
    return f"{walked}:{unit}"


def violation_key(unit: str, kind: str) -> str:
    """A home's first violation of a kind. The file holds no second one."""
    return f"{unit}:{kind}:1"


# --- Scenes ---------------------------------------------------------------------


def scene_json(scene: pictures.Scene) -> Json:
    """A scene as a line holds it: every value of its drawing, a tuple as
    a list. A scene of drawing 1 is its ten values, as it always was: the
    world's first files are pinned with them. A scene of drawing 2 holds
    the three values of that drawing after them."""
    held: Json = {
        "drawing": scene.drawing,
        "number": scene.number,
        "house": list(scene.house),
        "light": scene.light,
        "lawn": scene.lawn,
        "containers": scene.containers,
        "vehicles": list(scene.vehicles),
        "covered": scene.covered,
        "sign": scene.sign,
        "garden": scene.garden,
    }
    if scene.drawing != pictures.DRAWING:
        held["paving"] = scene.paving
        held["siding"] = scene.siding
        held["mailbox"] = scene.mailbox
    return held


def scene_of(held: Json) -> pictures.Scene:
    """The scene a line holds: ten values for drawing 1 and thirteen for
    drawing 2. Raises KeyError for a line that lacks a value of its
    drawing, and for a line of drawing 1 that holds one of the three that
    drawing 2 adds: such a line was not written by `scene_json`."""
    shape, wall, roof = held["house"]
    if held["drawing"] == pictures.DRAWING:
        for name in ("paving", "siding", "mailbox"):
            if name in held:
                raise KeyError(f"{name}: a scene of drawing 1 holds none")
        return pictures.Scene(
            drawing=held["drawing"],
            number=held["number"],
            house=(shape, wall, roof),
            light=held["light"],
            lawn=held["lawn"],
            containers=held["containers"],
            vehicles=tuple(held["vehicles"]),
            covered=held["covered"],
            sign=held["sign"],
            garden=held["garden"],
        )
    return pictures.Scene(
        drawing=held["drawing"],
        number=held["number"],
        house=(shape, wall, roof),
        light=held["light"],
        lawn=held["lawn"],
        containers=held["containers"],
        vehicles=tuple(held["vehicles"]),
        covered=held["covered"],
        sign=held["sign"],
        garden=held["garden"],
        paving=held["paving"],
        siding=held["siding"],
        mailbox=held["mailbox"],
    )


@dataclass(frozen=True)
class Shown:
    """What a home shows in one round, by kind: the condition, or nothing
    for a kind it shows nothing of."""

    conditions: tuple[tuple[str, str], ...] = ()

    def of(self, kind: str) -> str | None:
        for own, condition in self.conditions:
            if own == kind:
                return condition
        return None

    def kinds(self) -> tuple[str, ...]:
        """The kinds shown, in the order of the kinds."""
        return tuple(kind for kind in FIRST_KINDS if self.of(kind) is not None)


def _vehicles(shown: Shown, car_on_driveway: bool) -> tuple[str, ...]:
    """The vehicles of a scene, in the order a scene names them. A car
    stands on the driveway only of a home that shows no condition."""
    parked = []
    if car_on_driveway and not shown.conditions:
        parked.append(CAR_ON_DRIVEWAY)
    vehicle = shown.of(VEHICLES)
    if vehicle is not None:
        parked.append(vehicle)
    return tuple(name for name in pictures.VEHICLES if name in parked)


def _scene(
    number: str,
    drawn: list[int],
    shown: Shown,
    car_on_driveway: bool,
    covered: bool,
) -> pictures.Scene:
    shape, wall, roof, garden = drawn[:4]
    return pictures.Scene(
        drawing=DRAWING,
        number=number,
        house=(shape, wall, roof),
        light="day",
        lawn=shown.of(LAWN) or KEPT,
        containers=shown.of(TRASH_CONTAINERS) or NO_CONTAINERS,
        vehicles=_vehicles(shown, car_on_driveway),
        covered=covered,
        sign="",
        garden=garden,
    )


# --- The world's files ----------------------------------------------------------


def _key(entity: Json) -> str:
    key: str = entity["key"]
    return key


def _label(unit: Json) -> str:
    label: str = unit["label"]
    return label


def _section_of(template: str) -> tuple[str, str]:
    """The kind of document and the number of the section a template
    writes."""
    for section in SECTIONS:
        if section.template == template:
            return section.document, section.number
    raise InspectionsError(f"no section of the world's documents is of {template}")


def rule_lines(
    association: str, documents: dict[str, Json], facts: Json, pickup_weekday: int
) -> list[Json]:
    """The rule lines of one association: for vehicles and for trash
    containers the section its template wrote, and for the lawn the section
    on a lot's landscaping, only where the owner maintains it. A kind whose
    section the association's documents do not hold has no line."""
    lines: list[Json] = []
    for kind, template in RULE_TEMPLATES:
        document_kind, number = _section_of(template)
        document = documents.get(document_key(association, document_kind))
        if document is None or not any(
            section["number"] == number for section in document["sections"]
        ):
            continue
        if kind == LAWN and facts["facts"][LAWN_FACT]["value"] != OWNER:
            continue
        lines.append(
            {
                "type": RULE,
                "key": rule_key(association, kind),
                "association": association,
                "kind": kind,
                "document": document["key"],
                "section": number,
                "pickup_weekday": pickup_weekday if kind == TRASH_CONTAINERS else None,
            }
        )
    return lines


def _quoted(documents: dict[str, Json], rule: Json) -> Quoted:
    """The words of the section a rule line cites, as a letter quotes
    them. No amendment of the world replaces a section of these three
    templates, so the document's own section stands."""
    document = documents[rule["document"]]
    section = next(
        section
        for section in document["sections"]
        if section["number"] == rule["section"]
    )
    return Quoted(
        title=document["title"],
        number=section["number"],
        heading=section["heading"],
        body=section["body"],
    )


# --- The whole file -------------------------------------------------------------


@dataclass(frozen=True)
class Built:
    """What is worked out for one world: the lines of the file, in file
    order; every association's pickup weekday, in key order; the draws of
    the hundred homes, by label; and the shuffled order of those homes, as
    their places by label, counted from 0."""

    lines: list[Json]
    pickups: list[int]
    draws: list[list[int]]
    order: list[int]


def _candidates(
    kind: str, rules: dict[str, InForce], walked_on: Day
) -> tuple[str, ...]:
    """The conditions of a kind that the association's own wording forbids
    on a round's day, in the order they are handed out: those for which
    `breaches` names the kind when a home shows that one thing."""
    found = []
    for condition in CONDITIONS[kind]:
        scene = _scene("", [0, 0, 0, 0], Shown(((kind, condition),)), False, False)
        if breaches(scene, rules, walked_on) == (kind,):
            found.append(condition)
    if not found:
        raise InspectionsError(
            f"no condition breaks the rule on {kind} of {ASSOCIATION} as it is "
            "worded: nothing can be drawn for it"
        )
    return tuple(found)


def build(
    world: Json,
    documents: list[Json],
    facts: list[Json],
    rng: random.Random | None = None,
    drawn: bool = True,
) -> Built:
    """The inspections of `world`, whose documents and answer key are the
    lines of documents.jsonl and of document-facts.jsonl. `rng` stands in
    for the stream in a test; left out, the stream is the world's own.
    With `drawn` false no picture is drawn, and a photograph's line holds
    its scene and neither its SHA-256 nor its byte count: what the loader
    holds a file to, so that a load draws nothing it does not store.

    Raises InspectionsError where the walked association has fewer than a
    hundred homes or lacks a rule line of one of the three kinds, where
    `breaches` gives no answer or another than the one a scene was made
    for, and where the world's files lack something the inspections are
    worked out from.
    """
    try:
        if rng is None:
            rng = random.Random(world["seed"] + params.INSPECTIONS_SEED_OFFSET)
        associations = sorted(world["associations"], key=_key)
        by_key = {document["key"]: document for document in documents}
        facts_of = {line["association"]: line for line in facts}

        # 1. Every association's pickup weekday, and its rule lines.
        pickups = [rng.randrange(PICKUP_DAYS) for _ in associations]
        lines: list[Json] = []
        for association, pickup in zip(associations, pickups, strict=True):
            key = association["key"]
            lines += rule_lines(key, by_key, facts_of[key], pickup)

        # 2. The walked association, its rules in force and its homes.
        walked = next(
            (entry for entry in associations if entry["key"] == ASSOCIATION), None
        )
        if walked is None:
            raise InspectionsError(f"world.json holds no {ASSOCIATION}")
        pickup = pickups[associations.index(walked)]
        own = {
            line["kind"]: line for line in lines if line["association"] == ASSOCIATION
        }
        lacking = [kind for kind in FIRST_KINDS if kind not in own]
        if lacking:
            raise InspectionsError(
                f"{ASSOCIATION} has no rule line for {', '.join(lacking)}: its "
                "documents hold no such section, or its owners do not keep "
                "their lawns"
            )
        quoted = {kind: _quoted(by_key, own[kind]) for kind in FIRST_KINDS}
        rules = {
            kind: InForce(
                quoted[kind].body, pickup if kind == TRASH_CONTAINERS else None
            )
            for kind in FIRST_KINDS
        }
        units = sorted(
            (unit for unit in world["units"] if unit["association"] == ASSOCIATION),
            key=_label,
        )
        if len(units) < HOMES:
            raise InspectionsError(
                f"{ASSOCIATION} has {len(units)} homes, and a round is of its "
                f"first {HOMES}"
            )
        homes = units[:HOMES]

        # 3. The draws of every home, and then the shuffle.
        draws = [[rng.randrange(bound) for _, bound in HOME_DRAWS] for _ in homes]
        order = list(range(HOMES))
        for place in range(HOMES - 1, 0, -1):
            other = rng.randrange(place + 1)
            order[place], order[other] = order[other], order[place]

        days = [round_day(start, pickup) for start in ROUNDS_FROM]
        shown = _shown(order, rules, days[0])
        lines += _walked_lines(units, homes, draws, order, days, shown, rules, drawn)
        lines += _company_lines(
            world["company"]["name"], walked, homes, draws, order, days, shown, quoted
        )
    except KeyError as exc:
        raise InspectionsError(
            f"the world's files lack {exc.args[0]!r}, which the inspections are "
            "worked out from"
        ) from exc
    return Built(lines=lines, pickups=pickups, draws=draws, order=order)


def _shown(
    order: list[int], rules: dict[str, InForce], first_day: Day
) -> list[dict[int, Shown]]:
    """What each home shows in each of the two rounds, by its place by
    label. A home that is not in a round's table shows nothing. The homes
    of one kind take the conditions its wording forbids in turn, so that
    each is drawn."""
    candidates = {kind: _candidates(kind, rules, first_day) for kind in FIRST_KINDS}

    def nth(kind: str, count: int) -> tuple[str, str]:
        of_kind = candidates[kind]
        return kind, of_kind[count % len(of_kind)]

    first: dict[int, list[tuple[str, str]]] = {}
    for kind, places in FIRST_CONDITIONS:
        for count, place in enumerate(places):
            first[order[place]] = [nth(kind, count)]
    for place, kind in SECOND_CONDITIONS:
        # The last of the kind's conditions.
        first[order[place]].append(nth(kind, len(candidates[kind]) - 1))

    second = {
        order[place]: first[order[place]]
        for _, places in FIRST_CONDITIONS
        for place in places
        if place not in GONE
    }
    for place, kind in NEW_CONDITIONS:
        second[order[place]] = [nth(kind, 1)]

    def in_kind_order(held: list[tuple[str, str]]) -> Shown:
        return Shown(
            tuple(pair for kind in FIRST_KINDS for pair in held if pair[0] == kind)
        )

    return [
        {home: in_kind_order(held) for home, held in first.items()},
        {home: in_kind_order(held) for home, held in second.items()},
    ]


def _other_number(units: list[Json], own: Json) -> str:
    """The number of the next home of the association by label, around to
    the first, whose number differs from this home's as a whole number."""
    own_number = house_number(own["street"])
    start = units.index(own)
    for step in range(1, len(units)):
        number = house_number(units[(start + step) % len(units)]["street"])
        if number is not None and (
            own_number is None or int(number) != int(own_number)
        ):
            return number
    raise InspectionsError(
        f"no home of {ASSOCIATION} has another number than {own['key']}"
    )


def _walked_lines(
    units: list[Json],
    homes: list[Json],
    draws: list[list[int]],
    order: list[int],
    days: list[Day],
    shown: list[dict[int, Shown]],
    rules: dict[str, InForce],
    with_pictures: bool,
) -> list[Json]:
    """The two rounds, each with a photograph of each of the hundred
    homes, by label. A picture is drawn, for its SHA-256 and its byte
    count, only where `with_pictures` says so."""
    covered = [order[place] for place in COVERED]
    lines: list[Json] = [
        {
            "type": ROUND,
            "key": round_key(ASSOCIATION, number),
            "association": ASSOCIATION,
            "walked_on": day.text,
        }
        for number, day in enumerate(days, start=1)
    ]
    for number, day in enumerate(days, start=1):
        later = number == 2
        for place, (home, drawn) in enumerate(zip(homes, draws, strict=True)):
            own = house_number(home["street"]) or ""
            if later and place == order[OTHER_NUMBER]:
                own = _other_number(units, home)
            showing = shown[number - 1].get(place, Shown())
            scene = _scene(
                own,
                drawn,
                showing,
                car_on_driveway=drawn[4 + (number - 1)] == 1,
                covered=later and place in covered,
            )
            # The world's own reading of its own texts must name exactly
            # what the scene was made to show.
            if breaches(scene, rules, day) != showing.kinds():
                raise InspectionsError(
                    f"{home['key']} in round {number}: the scene was made to "
                    f"break {showing.kinds()} and the wordings say "
                    f"{breaches(scene, rules, day)}"
                )
            line: Json = {
                "type": PHOTOGRAPH,
                "key": photograph_key(round_key(ASSOCIATION, number), home["key"]),
                "round": round_key(ASSOCIATION, number),
                "unit": home["key"],
                "scene": scene_json(scene),
            }
            if with_pictures:
                picture = pictures.draw(scene)
                line["sha256"] = hashlib.sha256(picture).hexdigest()
                line["byte_count"] = len(picture)
            lines.append(line)
    return lines


# What a photograph's line holds of its picture: the two values that come
# from drawing it.
PICTURE_FIELDS = ("sha256", "byte_count")


def without_pictures(lines: list[Json]) -> list[Json]:
    """Lines with what comes from drawing a picture left out: what
    `build` gives with `drawn` false."""
    return [
        {name: value for name, value in line.items() if name not in PICTURE_FIELDS}
        if line["type"] == PHOTOGRAPH
        else line
        for line in lines
    ]


def _observation(condition: str, draw: int) -> str:
    texts = OBSERVATIONS[condition]
    return texts[draw % len(texts)]


def _company_lines(
    company: str,
    walked: Json,
    homes: list[Json],
    draws: list[list[int]],
    order: list[int],
    days: list[Day],
    shown: list[dict[int, Shown]],
    quoted: dict[str, Quoted],
) -> list[Json]:
    """What the made-up company did: the findings of round 1 and a first
    notice for each violation they opened; then, of round 2, a finding on
    two homes whose condition is still there, a second notice for one of
    them, and a closing as put right for two homes whose one condition is
    gone."""

    def home_of(place: int) -> Home:
        unit = homes[place]
        return Home(
            label=unit["label"],
            street=unit["street"],
            city=walked["city"],
            postal_code=walked["postal_code"],
        )

    def photograph(number: int, place: int) -> str:
        return photograph_key(round_key(ASSOCIATION, number), homes[place]["key"])

    def finding(number: int, place: int, kind: str, text: str) -> Json:
        return {
            "type": FINDING,
            "key": f"{photograph(number, place)}:{kind}",
            "photograph": photograph(number, place),
            "kind": kind,
            "observation": text,
            "violation": violation_key(homes[place]["key"], kind),
        }

    def notice(place: int, kind: str, number: int, seen: list[Seen]) -> Json:
        notice_date = days[number - 1].after(NOTICE_AFTER_DAYS)
        cure_by = notice_date.after(CURE_DAYS)
        letter = notice_letter(
            company=company,
            association=walked["name"],
            home=home_of(place),
            number=number,
            kind=kind,
            notice_date=notice_date,
            cure_by=cure_by,
            sightings=seen,
            rule=quoted[kind],
        )
        violation = violation_key(homes[place]["key"], kind)
        return {
            "type": NOTICE,
            "key": f"{violation}:notice:{number}",
            "violation": violation,
            "number": number,
            "notice_date": notice_date.text,
            "cure_by": cure_by.text,
            "letter_sha256": hashlib.sha256(letter.encode("utf-8")).hexdigest(),
        }

    # Round 1: a finding for every condition, by label and then by kind,
    # and then a first notice for each.
    findings: list[Json] = []
    notices: list[Json] = []
    seen: dict[tuple[int, str], list[Seen]] = {}
    for place in sorted(shown[0]):
        # A home's first condition takes the first of its two draws for
        # round 1, and its second condition the second.
        for count, (kind, condition) in enumerate(shown[0][place].conditions):
            text = _observation(condition, draws[place][6 + count])
            findings.append(finding(1, place, kind, text))
            seen[(place, kind)] = [Seen(days[0], text)]
            notices.append(notice(place, kind, 1, seen[(place, kind)]))
    lines = findings + notices

    # Round 2: what was seen again, the one second notice, and the two
    # closings. Each of these homes shows one condition.
    for place in sorted(order[place] for place in SEEN_AGAIN):
        ((kind, condition),) = shown[1][place].conditions
        text = _observation(condition, draws[place][8])
        lines.append(finding(2, place, kind, text))
        seen[(place, kind)].append(Seen(days[1], text))
    place = order[SECOND_NOTICE]
    ((kind, _),) = shown[1][place].conditions
    lines.append(notice(place, kind, 2, seen[(place, kind)]))
    for place in sorted(order[place] for place in PUT_RIGHT):
        ((kind, _),) = shown[0][place].conditions
        violation = violation_key(homes[place]["key"], kind)
        lines.append(
            {
                "type": CLOSING,
                "key": f"{violation}:closing",
                "violation": violation,
                "reason": "cured",
                "photograph": photograph(2, place),
            }
        )
    return lines


def lines_text(lines: list[Json]) -> str:
    """Lines as the file holds them: one canonical line each."""
    return "".join(dump_line(line) for line in lines)


# --- Files ----------------------------------------------------------------------


def read_world_file(folder: Path) -> Json:
    """world.json in `folder`."""
    path = folder / WORLD_FILE
    if not path.exists():
        raise InspectionsError(f"{path} does not exist; run generate_world first")
    try:
        world = json.loads(path.read_bytes())
    except ValueError as exc:
        raise InspectionsError(f"{path} does not parse: {exc}") from exc
    if not isinstance(world, dict):
        raise InspectionsError(f"{path} does not parse: it is not a JSON object")
    return world


def read_lines(path: Path, made_by: str) -> list[Json]:
    """The lines of a file of one JSON object a line. `made_by` is the
    command that writes the file, named where it is missing."""
    if not path.exists():
        raise InspectionsError(f"{path} does not exist; run {made_by} first")
    lines = []
    for number, line in enumerate(path.read_bytes().splitlines(), start=1):
        try:
            value = json.loads(line)
        except ValueError as exc:
            raise InspectionsError(
                f"{path} does not parse at line {number}: {exc}"
            ) from exc
        if not isinstance(value, dict):
            raise InspectionsError(f"{path} does not parse at line {number}")
        lines.append(value)
    return lines


def build_from(folder: Path, drawn: bool = True) -> tuple[Json, Built]:
    """The world in `folder` and its inspections, worked out from the
    three files there; with `drawn` false, without a picture."""
    world = read_world_file(folder)
    documents = read_lines(folder / DOCUMENTS_FILE, "build_documents")
    facts = read_lines(folder / FACTS_FILE, "build_documents")
    return world, build(world, documents, facts, drawn=drawn)


# --- The file -------------------------------------------------------------------


@dataclass(frozen=True)
class InspectionsSummary:
    """What was written: the file, its hash and its counts. It holds no
    line of the file, so it can be printed."""

    path: Path
    sha256: str
    # How many lines of each type, in the order of `LINE_TYPES`.
    counts: tuple[int, ...]
    # The rule lines by kind, in the order of the kinds.
    rules_by_kind: tuple[int, ...]
    # Whether the folder holds the world the hash is pinned for.
    is_pinned_world: bool

    @property
    def lines(self) -> int:
        return sum(self.counts)

    @property
    def is_pinned(self) -> bool:
        """Whether the file is the one the builder reported."""
        return self.sha256 == INSPECTIONS_SHA256


def write_inspections(folder: Path) -> InspectionsSummary:
    """Write inspections.jsonl into `folder` from the world.json,
    documents.jsonl and document-facts.jsonl there, which are read and not
    changed. No other file is touched, and nothing is written where the
    inspections cannot be worked out."""
    world, built = build_from(folder)
    text = lines_text(built.lines)
    path = folder / INSPECTIONS_FILE
    path.write_text(text, encoding="ascii", newline="\n")
    return InspectionsSummary(
        path=path,
        sha256=hashlib.sha256(text.encode("ascii")).hexdigest(),
        counts=tuple(
            sum(1 for line in built.lines if line["type"] == kind)
            for kind in LINE_TYPES
        ),
        rules_by_kind=tuple(
            sum(
                1
                for line in built.lines
                if line["type"] == RULE and line["kind"] == kind
            )
            for kind in FIRST_KINDS
        ),
        is_pinned_world=(
            world.get("seed") == PINNED_SEED and world.get("scale") == PINNED_SCALE
        ),
    )
