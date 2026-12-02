"""Writes the world's second files: the standards of upkeep of every
association whose owners keep their lots, with a rule line for weeds, for
mildew and for mailboxes, and one more round of photographs of one
association.

It is part of the synthetic world's code and keeps its rules: integer
arithmetic only, no random call but randrange, no set, no clock, and a
stream of its own, random.Random(seed + UPKEEP_SEED_OFFSET), so that no
draw of the eleven older streams moves. It reads world.json,
documents.jsonl, document-facts.jsonl and inspections.jsonl and changes
nothing but its own two files.

The rules are those of "The world's second files" in
docs/specs/m4-7-3-three-more-kinds.md. The draws are taken in this order,
each whatever its result is used for, so that no draw rests on a fact:

1. every association, in key order, three draws of `randrange(WORDINGS)`,
   one for each template in the order of `UPKEEP_SECTIONS`: the wording of
   its section on walks and driveways, of its section on outside walls
   and of its section on mailboxes, whether or not the association gets
   the document or that section;
2. each home of the round, by label, the draws of `HOME_DRAWS`, in that
   order: its house and its garden;
3. one draw for each place of a shuffle of the round's homes, from the
   last place down to the second: `randrange(place + 1)`;
4. one draw of `randrange(CAR_DRAW)` for each place of the shuffled order,
   from the first to the last, whatever the place shows: whether a car
   stands on the driveway, which is used only where the place shows a
   clean home that is not covered.

The round's day is no draw: the first day from `ROUND_FROM` on that is
neither the pickup weekday of the walked association nor the day before
it. The pickup weekday is the one its rule line for trash containers
holds in inspections.jsonl.

Who shows what follows from the shuffled order by a fixed table, `PLAN`,
so that the numbers the spec states hold for every seed. A condition is
drawn only where `world.sightings.breaches` names its kind for the
association's own rule lines and wordings on the round's day: the three
earlier lines of inspections.jsonl and the new ones of this file. Where
the association has no rule line for mildew, a place's mildew is left
out. The build fails where `breaches` gives no answer or another one than
the plan's.

The standards are made up, written for this project, cite no statute and
are no legal texts. A picture is a drawing made by `world.pictures`, of a
made-up home.
"""

import hashlib
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from inspections.house_number import house_number
from inspections.kinds import LAWN, MAILBOX, MILDEW, TRASH_CONTAINERS, WEEDS
from world import params, pictures
from world.documents import DOCUMENT_TEMPLATE_DIR, DOCUMENTS_FILE, FACTS_FILE
from world.generator import dump_line
from world.inspections import (
    ASSOCIATION,
    FIRST_KINDS,
    HOMES,
    INSPECTIONS_FILE,
    PHOTOGRAPH,
    ROUND,
    RULE,
    Day,
    InspectionsError,
    photograph_key,
    read_lines,
    read_world_file,
    round_day,
    round_key,
    rule_key,
    scene_json,
)
from world.sightings import InForce, breaches

Json = dict[str, Any]

DOCUMENTS_2_FILE = "documents-2.jsonl"
INSPECTIONS_2_FILE = "inspections-2.jsonl"
# Written by load_documents and load_inspections for these two files. A
# new pair of files makes them stale.
DOCUMENTS_2_REPORT_FILE = "documents-2-report.json"
INSPECTIONS_2_REPORT_FILE = "inspections-2-report.json"

# The files for seed 1 at full scale, as the builder reported them. They
# were pinned only once the samples of drawing 2 had been read.
DOCUMENTS_2_SHA256 = "93d8b4efc965a6c1609518a526e91e5f313ba9d449966cb935d5cc5ce87f23f6"
INSPECTIONS_2_SHA256 = (
    "5c411fa5dbb513c8ac93104e222e9f5bce981f10c813cf54518f4e7c72cf8621"
)
PINNED_SEED = 1
PINNED_SCALE = "full"

# --- The standards of upkeep ------------------------------------------------------

# A document's key is its association's and this, and its kind is the
# rules': the standards are one more document of rules.
UPKEEP = "upkeep"
DOCUMENT_KIND = "rules"
# The title is this and the association's name.
UPKEEP_TITLE = "Standards for the Upkeep of Homes of"
UPKEEP_EFFECTIVE = "2025-05-01"

# Who keeps a part is a fact of the association's declaration. The
# standards are written only where the owners keep their lots, and their
# section on walls only where the owners keep the outside walls.
LOT_FACT = "maintenance_lot_landscaping"
WALLS_FACT = "maintenance_exterior_walls"
OWNER = "owner"

# The three sections, in the order a document holds them and a draw is
# taken for them: the kind whose rule the section is, its heading, the
# template its wordings are in, and the fact that must be the owner's for
# an association to have it.
UPKEEP_SECTIONS = (
    (WEEDS, "Walks and Driveways", "upkeep_walks_and_driveways", LOT_FACT),
    (MILDEW, "Outside Walls", "upkeep_outside_walls", WALLS_FACT),
    (MAILBOX, "Mailboxes", "upkeep_mailboxes", LOT_FACT),
)
# The three kinds this file writes a rule line for, in the order of the
# kinds. The code walks this tuple and never `RULE_KINDS`, so that a later
# kind moves no line of the file.
UPKEEP_KINDS = (WEEDS, MILDEW, MAILBOX)
# Each template holds this many wordings, one to a line, and a draw
# chooses among them.
WORDINGS = 3

# --- The round --------------------------------------------------------------------

# The three types of line, in the order the file holds them.
LINE_TYPES = (RULE, ROUND, PHOTOGRAPH)

# The round is the third of the walked association: the first file holds
# two. It is of the homes after the first hundred by label, this many at
# most.
ROUND_NUMBER = 3
ROUND_KEY = round_key(ASSOCIATION, ROUND_NUMBER)
ROUND_HOMES = 50
# The round is walked on the first day from this one on that is neither
# the association's pickup weekday nor the day before it.
ROUND_FROM = "2025-05-12"
DRAWING = pictures.DRAWING_2

# The draws of one home, in order: a name and the bound given to randrange.
HOME_DRAWS = (
    ("shape", pictures.HOUSE_SHAPES),
    ("wall", pictures.WALL_COLOURS),
    ("roof", pictures.ROOF_COLOURS),
    ("garden", pictures.GARDENS),
)
# The bound of a place's draw for the car on its driveway: 1 for a car.
CAR_DRAW = 2

# What a home shows where it shows nothing a rule speaks of.
KEPT = "kept"
NO_CONTAINERS = "none"
CLEAR = "clear"
CLEAN = "clean"
UPRIGHT = "upright"
CAR_ON_DRIVEWAY = "car_on_driveway"

# What the home at each place of the shuffled order shows, counted from 0:
# a kind and the condition it is seen by, in the order of the kinds. The
# spec counts the places from 1. A place after the table's last shows a
# clean home.
PLAN: tuple[tuple[tuple[str, str], ...], ...] = (
    ((WEEDS, "weeds"),),
    ((MILDEW, "mildew"),),
    ((MAILBOX, "leaning"),),
    (),
    # A clean home, covered: `COVERED` says so.
    (),
    ((MAILBOX, "down"),),
    ((MILDEW, "mildew"), (MAILBOX, "leaning")),
    # An overgrown lawn, with clear paving.
    ((LAWN, "overgrown"),),
    (),
    ((WEEDS, "weeds"),),
    ((MILDEW, "mildew"),),
    ((MAILBOX, "leaning"),),
    ((WEEDS, "weeds"),),
    ((MILDEW, "mildew"),),
)
# The places whose picture is covered.
COVERED = (4,)
# The kinds a picture of the round can show, in the order of the kinds.
KINDS_SHOWN = (LAWN, WEEDS, MILDEW, MAILBOX)


class UpkeepError(Exception):
    """The second files cannot be worked out, for a reason the caller
    prints."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


# --- Keys -------------------------------------------------------------------------


def upkeep_key(association: str) -> str:
    """The key of an association's standards of upkeep."""
    return f"{association}:{UPKEEP}"


def _key(entity: Json) -> str:
    key: str = entity["key"]
    return key


def _label(unit: Json) -> str:
    label: str = unit["label"]
    return label


# --- The standards ----------------------------------------------------------------


def load_wordings() -> list[list[str]]:
    """The wordings of the three templates, in the order of
    `UPKEEP_SECTIONS`: three for each, one to a line.

    Raises UpkeepError for a file that is missing or holds another number
    of wordings than three, and for a wording that is empty, padded or
    holds a placeholder: the standards hold no fact and no figure.
    """
    texts = []
    for _, _, template, _ in UPKEEP_SECTIONS:
        path = DOCUMENT_TEMPLATE_DIR / f"{template}.txt"
        if not path.exists():
            raise UpkeepError(f"{path} does not exist")
        wordings = path.read_text(encoding="ascii").splitlines()
        if len(wordings) != WORDINGS:
            raise UpkeepError(f"{path} holds {len(wordings)} wordings, not {WORDINGS}")
        for wording in wordings:
            if not wording or wording != wording.strip() or "{" in wording:
                raise UpkeepError(
                    f"{path} holds a wording that is empty, padded or holds a "
                    "placeholder"
                )
        texts.append(wordings)
    return texts


def _keeps(facts: Json, fact: str) -> bool:
    """Whether a part is the owner's to keep, by an association's line of
    the answer key."""
    return bool(facts["facts"][fact]["value"] == OWNER)


def upkeep_document(
    association: Json, facts: Json, drawn: list[int], texts: list[list[str]]
) -> Json | None:
    """An association's standards of upkeep, as a line of documents.jsonl
    holds a document, or None where its owners do not keep their lots.
    `drawn` holds the association's three draws, one for each template: a
    section is its template's wording at that draw."""
    if not _keeps(facts, LOT_FACT):
        return None
    sections = [
        {"heading": heading, "body": wordings[draw]}
        for (_, heading, _, fact), draw, wordings in zip(
            UPKEEP_SECTIONS, drawn, texts, strict=True
        )
        if _keeps(facts, fact)
    ]
    return {
        "key": upkeep_key(association["key"]),
        "association": association["key"],
        "kind": DOCUMENT_KIND,
        "title": f"{UPKEEP_TITLE} {association['name']}",
        "effective_date": UPKEEP_EFFECTIVE,
        "amends": None,
        # Numbered from 1 in the order they stand in.
        "sections": [
            {"number": str(number), **section}
            for number, section in enumerate(sections, start=1)
        ],
    }


def rule_lines(document: Json) -> list[Json]:
    """The rule lines of one association's standards, in the order of the
    kinds: one for each section the document holds, in force and with no
    pickup day."""
    kind_of = {heading: kind for kind, heading, _, _ in UPKEEP_SECTIONS}
    return [
        {
            "type": RULE,
            "key": rule_key(document["association"], kind_of[section["heading"]]),
            "association": document["association"],
            "kind": kind_of[section["heading"]],
            "document": document["key"],
            "section": section["number"],
            "pickup_weekday": None,
        }
        for section in document["sections"]
    ]


# --- The round's scenes -----------------------------------------------------------


def _shown(shown: tuple[tuple[str, str], ...], kind: str, plain: str) -> str:
    """The condition a place shows of a kind, or `plain` for a kind it
    shows nothing of."""
    for own, condition in shown:
        if own == kind:
            return condition
    return plain


def _scene(
    number: str,
    drawn: list[int],
    shown: tuple[tuple[str, str], ...],
    car_on_driveway: bool,
    covered: bool,
) -> pictures.Scene:
    """A scene of the round: of drawing 2, by day, with no sign, and a
    mailbox that stands upright unless the place shows another."""
    shape, wall, roof, garden = drawn
    return pictures.Scene(
        drawing=DRAWING,
        number=number,
        house=(shape, wall, roof),
        light="day",
        lawn=_shown(shown, LAWN, KEPT),
        containers=NO_CONTAINERS,
        vehicles=(CAR_ON_DRIVEWAY,) if car_on_driveway else (),
        covered=covered,
        sign="",
        garden=garden,
        paving=_shown(shown, WEEDS, CLEAR),
        siding=_shown(shown, MILDEW, CLEAN),
        mailbox=_shown(shown, MAILBOX, UPRIGHT),
    )


def _section_body(documents: dict[str, Json], rule: Json) -> str:
    """The words of the section a rule line cites."""
    document = documents[rule["document"]]
    for section in document["sections"]:
        if section["number"] == rule["section"]:
            body: str = section["body"]
            return body
    raise UpkeepError(
        f"{rule['key']} cites section {rule['section']} of {rule['document']}, "
        "which holds no such section"
    )


def _in_force(
    earlier: list[Json],
    own: list[Json],
    documents: dict[str, Json],
    standards: dict[str, Json],
) -> dict[str, InForce]:
    """The rules the walked association's homes are held to on the round's
    day: its three earlier rule lines, of inspections.jsonl, each with the
    text of its section in documents.jsonl, and its own lines of this
    file, each with the text of its section of the standards."""
    rules = {}
    for kind in FIRST_KINDS:
        found = [line for line in earlier if line["kind"] == kind]
        if len(found) != 1:
            raise UpkeepError(
                f"{INSPECTIONS_FILE} holds {len(found)} rule lines of "
                f"{ASSOCIATION} for {kind}, and the round is held to one"
            )
        rules[kind] = InForce(
            _section_body(documents, found[0]), found[0]["pickup_weekday"]
        )
    for line in own:
        rules[line["kind"]] = InForce(_section_body(standards, line))
    return rules


# --- The whole of both files ------------------------------------------------------


@dataclass(frozen=True)
class Built:
    """What is worked out for one world: the lines of documents-2.jsonl
    and of inspections-2.jsonl, each in file order; every association's
    three draws for its wordings, in key order; the draws of the round's
    homes, by label; the shuffled order of those homes, as their places by
    label, counted from 0; the draw for the car of each place of that
    order; and the day the round is walked on."""

    documents: list[Json]
    lines: list[Json]
    wordings: list[list[int]]
    draws: list[list[int]]
    order: list[int]
    cars: list[int]
    walked_on: str


def build(
    world: Json,
    documents: list[Json],
    facts: list[Json],
    inspection_lines: list[Json],
    rng: random.Random | None = None,
    drawn: bool = True,
) -> Built:
    """The second files of `world`, whose documents, answer key and
    inspections are the lines of documents.jsonl, of document-facts.jsonl
    and of inspections.jsonl. `rng` stands in for the stream in a test;
    left out, the stream is the world's own. With `drawn` false no picture
    is drawn, and a photograph's line holds its scene and neither its
    SHA-256 nor its byte count: what a loader holds a file to, so that a
    load draws nothing it does not store.

    Raises UpkeepError where the walked association has no home after its
    first hundred, where its owners do not keep their lots, so that it has
    no rule line for weeds and none for a mailbox, where `breaches` gives
    no answer or another than the one a scene was made for, and where the
    world's files lack something the two files are worked out from.
    """
    texts = load_wordings()
    try:
        if rng is None:
            rng = random.Random(world["seed"] + params.UPKEEP_SEED_OFFSET)
        associations = sorted(world["associations"], key=_key)
        by_key = {document["key"]: document for document in documents}
        facts_of = {line["association"]: line for line in facts}

        # 1. Every association's three draws, and then the standards and
        # the rule lines of those whose owners keep their lots.
        wordings = [
            [rng.randrange(WORDINGS) for _ in UPKEEP_SECTIONS] for _ in associations
        ]
        standards: list[Json] = []
        lines: list[Json] = []
        for association, draws_of in zip(associations, wordings, strict=True):
            document = upkeep_document(
                association, facts_of[association["key"]], draws_of, texts
            )
            if document is not None:
                standards.append(document)
                lines += rule_lines(document)

        # 2. The walked association: its homes after the first hundred,
        # and the rules they are held to.
        if not any(entry["key"] == ASSOCIATION for entry in associations):
            raise UpkeepError(f"world.json holds no {ASSOCIATION}")
        units = sorted(
            (unit for unit in world["units"] if unit["association"] == ASSOCIATION),
            key=_label,
        )
        homes = units[HOMES : HOMES + ROUND_HOMES]
        if not homes:
            raise UpkeepError(
                f"{ASSOCIATION} has {len(units)} homes, and the round is of its "
                f"homes after the first {HOMES}"
            )
        own = [line for line in lines if line["association"] == ASSOCIATION]
        if not own:
            raise UpkeepError(
                f"{ASSOCIATION} has no rule line for weeds and none for a "
                "mailbox: its owners do not keep their lots"
            )
        earlier = [
            line
            for line in inspection_lines
            if line["type"] == RULE and line["association"] == ASSOCIATION
        ]
        rules = _in_force(
            earlier,
            own,
            by_key,
            {document["key"]: document for document in standards},
        )
        pickup = rules[TRASH_CONTAINERS].pickup_weekday
        if pickup is None:
            raise UpkeepError(
                f"the rule line of {ASSOCIATION} for {TRASH_CONTAINERS} in "
                f"{INSPECTIONS_FILE} holds no pickup weekday"
            )
        day = round_day(ROUND_FROM, pickup)

        # 3. The draws of every home of the round, then the shuffle, then
        # the car of every place.
        draws = [[rng.randrange(bound) for _, bound in HOME_DRAWS] for _ in homes]
        order = list(range(len(homes)))
        for place in range(len(homes) - 1, 0, -1):
            other = rng.randrange(place + 1)
            order[place], order[other] = order[other], order[place]
        cars = [rng.randrange(CAR_DRAW) for _ in homes]

        lines.append(
            {
                "type": ROUND,
                "key": ROUND_KEY,
                "association": ASSOCIATION,
                "walked_on": day.text,
            }
        )
        lines += _photographs(homes, draws, order, cars, rules, day, drawn)
    except KeyError as exc:
        raise UpkeepError(
            f"the world's files lack {exc.args[0]!r}, which the standards of "
            "upkeep and the round are worked out from"
        ) from exc
    return Built(
        documents=standards,
        lines=lines,
        wordings=wordings,
        draws=draws,
        order=order,
        cars=cars,
        walked_on=day.text,
    )


def _photographs(
    homes: list[Json],
    draws: list[list[int]],
    order: list[int],
    cars: list[int],
    rules: dict[str, InForce],
    day: Day,
    with_pictures: bool,
) -> list[Json]:
    """A photograph of each home of the round, by label. The home at each
    place of the shuffled order shows what `PLAN` gives that place. A
    picture is drawn, for its SHA-256 and its byte count, only where
    `with_pictures` says so."""
    place_of = [0] * len(homes)
    for place, by_label in enumerate(order):
        place_of[by_label] = place
    lines: list[Json] = []
    for at, (home, drawn) in enumerate(zip(homes, draws, strict=True)):
        place = place_of[at]
        planned = PLAN[place] if place < len(PLAN) else ()
        # Mildew is drawn only where the association has a rule on walls.
        shown = tuple(pair for pair in planned if pair[0] != MILDEW or MILDEW in rules)
        covered = place in COVERED
        scene = _scene(
            house_number(home["street"]) or "",
            drawn,
            shown,
            # A car stands on the driveway only of a clean home that is
            # not covered.
            car_on_driveway=cars[place] == 1 and not shown and not covered,
            covered=covered,
        )
        # The world's own reading of its own texts must name exactly what
        # the scene was made to show.
        made_for = tuple(
            kind for kind in KINDS_SHOWN if any(own == kind for own, _ in shown)
        )
        answer = breaches(scene, rules, day)
        if answer != made_for:
            raise UpkeepError(
                f"{home['key']} in round {ROUND_NUMBER}: the scene was made to "
                f"break {made_for} and the wordings say {answer}"
            )
        line: Json = {
            "type": PHOTOGRAPH,
            "key": photograph_key(ROUND_KEY, home["key"]),
            "round": ROUND_KEY,
            "unit": home["key"],
            "scene": scene_json(scene),
        }
        if with_pictures:
            picture = pictures.draw(scene)
            line["sha256"] = hashlib.sha256(picture).hexdigest()
            line["byte_count"] = len(picture)
        lines.append(line)
    return lines


def lines_text(lines: list[Json]) -> str:
    """Lines as a file holds them: one canonical line each."""
    return "".join(dump_line(line) for line in lines)


# --- Files ------------------------------------------------------------------------


def build_from(folder: Path, drawn: bool = True) -> tuple[Json, Built]:
    """The world in `folder` and its second files, worked out from the
    four files there; with `drawn` false, without a picture."""
    try:
        world = read_world_file(folder)
        documents = read_lines(folder / DOCUMENTS_FILE, "build_documents")
        facts = read_lines(folder / FACTS_FILE, "build_documents")
        inspection_lines = read_lines(folder / INSPECTIONS_FILE, "build_inspections")
    except InspectionsError as exc:
        raise UpkeepError(exc.reason) from exc
    return world, build(world, documents, facts, inspection_lines, drawn=drawn)


@dataclass(frozen=True)
class UpkeepSummary:
    """What was written: the two files, their hashes and their counts. It
    holds no line of either file, so it can be printed."""

    documents_path: Path
    inspections_path: Path
    documents_sha256: str
    inspections_sha256: str
    # How many documents, and how many of them hold the section on walls.
    documents: int
    with_walls: int
    # How many lines of each type, in the order of `LINE_TYPES`.
    counts: tuple[int, ...]
    # The rule lines by kind, in the order of `UPKEEP_KINDS`.
    rules_by_kind: tuple[int, ...]
    # The day the round is walked on.
    walked_on: str
    # Whether the folder holds the world the two hashes are pinned for.
    is_pinned_world: bool

    @property
    def lines(self) -> int:
        return sum(self.counts)

    @property
    def is_pinned(self) -> bool:
        """Whether both files are the ones the builder reported."""
        return (
            self.documents_sha256 == DOCUMENTS_2_SHA256
            and self.inspections_sha256 == INSPECTIONS_2_SHA256
        )


def write_upkeep(folder: Path) -> UpkeepSummary:
    """Write documents-2.jsonl and inspections-2.jsonl into `folder` from
    the world.json, documents.jsonl, document-facts.jsonl and
    inspections.jsonl there, which are read and not changed, and remove
    the two reports of an earlier load, which speak of files that are
    gone. Nothing is written and no report is removed where the two files
    cannot be worked out: both are worked out whole before either is
    written."""
    world, built = build_from(folder)
    documents = lines_text(built.documents)
    inspections = lines_text(built.lines)
    documents_path = folder / DOCUMENTS_2_FILE
    inspections_path = folder / INSPECTIONS_2_FILE
    documents_path.write_text(documents, encoding="ascii", newline="\n")
    inspections_path.write_text(inspections, encoding="ascii", newline="\n")
    (folder / DOCUMENTS_2_REPORT_FILE).unlink(missing_ok=True)
    (folder / INSPECTIONS_2_REPORT_FILE).unlink(missing_ok=True)
    return UpkeepSummary(
        documents_path=documents_path,
        inspections_path=inspections_path,
        documents_sha256=hashlib.sha256(documents.encode("ascii")).hexdigest(),
        inspections_sha256=hashlib.sha256(inspections.encode("ascii")).hexdigest(),
        documents=len(built.documents),
        with_walls=sum(
            1
            for document in built.documents
            if len(document["sections"]) == len(UPKEEP_SECTIONS)
        ),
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
            for kind in UPKEEP_KINDS
        ),
        walked_on=built.walked_on,
        is_pinned_world=(
            world.get("seed") == PINNED_SEED and world.get("scale") == PINNED_SCALE
        ),
    )
