"""Which condition breaks which wording ("Which condition breaks which
wording" of docs/specs/m4-7-1-inspections.md): the one table of
`world/sightings.py` and `breaches`, which reads a scene by it.

No test here needs a database. The scenes and what each breaks are written
out in this file, and the four wordings as the two templates hold them.

The three kinds of docs/specs/m4-7-3-three-more-kinds.md stand after them
(its criterion 8): the three tables of the standards' wordings, the three
branches of `breaches`, and `unsettled`. Their nine wordings are written
out in `upkeeping.py`, as the spec has them.
"""

import ast
import datetime
import itertools
from dataclasses import replace
from pathlib import Path

import pytest

from world import documents, inspections, pictures, sightings, upkeep
from world.documents import DOCUMENT_TEMPLATE_DIR
from world.management.commands.draw_picture_samples import (
    SAMPLES,
    SAMPLES_1,
    SAMPLES_2,
)
from world.pictures import Scene
from world.sightings import InForce, breaches, unsettled
from world.tests.conftest import Written
from world.tests.inspecting import scene_from
from world.tests.test_documents import world_rule_faults
from world.tests.upkeeping import (
    BROKEN_BY,
    MAILBOX,
    MAILBOXES,
    MILDEW,
    NEW_KINDS,
    STANDARDS,
    WALKS,
    WALLS,
    WEEDS,
)

TREE = ast.parse(Path(sightings.__file__).read_text())

LAWN = "lawn"
TRASH = "trash_containers"
VEHICLES = "vehicles"

# The four wordings, written out here as the templates hold them.
TRASH_FIRST = (
    "Household trash goes in closed containers, which are put out no earlier "
    "than the evening before pickup and brought in by the end of pickup day. "
    "Bulky items are taken away by the resident."
)
TRASH_SECOND = (
    "Trash and recycling are kept in covered bins out of sight from the street "
    "except on pickup day. Nothing may be left beside the bins, and large items "
    "must be hauled off by the resident they belong to."
)
PARKING_FIRST = (
    "Vehicles are parked only in marked spaces, garages and driveways. Boats, "
    "trailers and vehicles that do not run may not be kept on the Property, and "
    "a vehicle blocking a fire lane may be towed at the cost of whoever left it "
    "there."
)
PARKING_SECOND = (
    "Each home uses its own garage, driveway or assigned space before any guest "
    "space. No vehicle may be parked on grass or across a walkway, and "
    "inoperable vehicles, trailers and boats are not to be stored in the "
    "community."
)
# One wording of the lawn's section, with its fact filled in. Its text is
# not read.
LAWN_TEXT = (
    "Under this Declaration, the landscaping of a lot is maintained by the "
    "owner of the home. The duty covers lawns, plants and trees on the lot "
    "itself."
)

# Thursday is the pickup day of every case here. 2025-03-10 is a Monday.
THURSDAY = 3
MONDAY = datetime.date(2025, 3, 10)
WEDNESDAY = datetime.date(2025, 3, 12)
PICKUP_DAY = datetime.date(2025, 3, 13)
FRIDAY = datetime.date(2025, 3, 14)

CLEAN = Scene(
    drawing=1,
    number="0616",
    house=(0, 0, 0),
    light="day",
    lawn="kept",
    containers="none",
    vehicles=(),
    covered=False,
    sign="",
    garden=0,
)


def rules(
    trash: str | None = TRASH_SECOND,
    parking: str | None = PARKING_SECOND,
    lawn: bool = True,
) -> dict[str, InForce]:
    """The rules in force of an association: by default all three, with
    the second wording of each of the two that have several."""
    in_force = {}
    if lawn:
        in_force[LAWN] = InForce(LAWN_TEXT)
    if trash is not None:
        in_force[TRASH] = InForce(trash, THURSDAY)
    if parking is not None:
        in_force[VEHICLES] = InForce(parking)
    return in_force


# A scene, the rules, the day, and the kinds it breaks. One case at least
# for each condition of each line of the spec's table of wordings.
BREAKS: list[tuple[str, Scene, dict[str, InForce], datetime.date, tuple[str, ...]]] = [
    ("a clean home breaks nothing", CLEAN, rules(), MONDAY, ()),
    (
        "a car on the driveway breaks nothing",
        replace(CLEAN, vehicles=("car_on_driveway",)),
        rules(),
        MONDAY,
        (),
    ),
    # The rule on trash, first wording.
    (
        "first trash wording: bins at the curb on another day",
        replace(CLEAN, containers="at_curb"),
        rules(trash=TRASH_FIRST),
        MONDAY,
        (TRASH,),
    ),
    (
        "first trash wording: bags on another day",
        replace(CLEAN, containers="bags"),
        rules(trash=TRASH_FIRST),
        FRIDAY,
        (TRASH,),
    ),
    (
        "first trash wording: bins at the curb on the pickup day",
        replace(CLEAN, containers="at_curb"),
        rules(trash=TRASH_FIRST),
        PICKUP_DAY,
        (),
    ),
    # The rule on trash, second wording.
    (
        "second trash wording: bins at the curb on another day",
        replace(CLEAN, containers="at_curb"),
        rules(),
        MONDAY,
        (TRASH,),
    ),
    (
        "second trash wording: bins beside the garage on another day",
        replace(CLEAN, containers="beside_garage"),
        rules(),
        FRIDAY,
        (TRASH,),
    ),
    (
        "second trash wording: bags on another day",
        replace(CLEAN, containers="bags"),
        rules(),
        MONDAY,
        (TRASH,),
    ),
    (
        "second trash wording: bins at the curb on the pickup day",
        replace(CLEAN, containers="at_curb"),
        rules(),
        PICKUP_DAY,
        (),
    ),
    (
        "second trash wording: bins beside the garage on the pickup day",
        replace(CLEAN, containers="beside_garage"),
        rules(),
        PICKUP_DAY,
        (),
    ),
    # The rule on parking, first wording.
    (
        "first parking wording: a car on the lawn",
        replace(CLEAN, vehicles=("car_on_lawn",)),
        rules(parking=PARKING_FIRST),
        MONDAY,
        (VEHICLES,),
    ),
    (
        "first parking wording: a trailer",
        replace(CLEAN, vehicles=("trailer",)),
        rules(parking=PARKING_FIRST),
        MONDAY,
        (VEHICLES,),
    ),
    (
        "first parking wording: a boat, with a car on the driveway",
        replace(CLEAN, vehicles=("car_on_driveway", "boat")),
        rules(parking=PARKING_FIRST),
        PICKUP_DAY,
        (VEHICLES,),
    ),
    # The rule on parking, second wording.
    (
        "second parking wording: a car on the lawn",
        replace(CLEAN, vehicles=("car_on_lawn",)),
        rules(),
        MONDAY,
        (VEHICLES,),
    ),
    (
        "second parking wording: a car across the walk",
        replace(CLEAN, vehicles=("car_across_walk",)),
        rules(),
        MONDAY,
        (VEHICLES,),
    ),
    (
        "second parking wording: a trailer",
        replace(CLEAN, vehicles=("trailer",)),
        rules(),
        MONDAY,
        (VEHICLES,),
    ),
    (
        "second parking wording: a boat",
        replace(CLEAN, vehicles=("boat",)),
        rules(),
        MONDAY,
        (VEHICLES,),
    ),
    # The lawn, where the owner maintains it.
    (
        "an overgrown lawn where a lawn rule is in force",
        replace(CLEAN, lawn="overgrown"),
        rules(),
        MONDAY,
        (LAWN,),
    ),
    # A kind whose rule is not in force is broken by nothing.
    (
        "an overgrown lawn where no lawn rule is in force",
        replace(CLEAN, lawn="overgrown"),
        rules(lawn=False),
        MONDAY,
        (),
    ),
    (
        "bins at the curb where no trash rule is in force",
        replace(CLEAN, containers="at_curb"),
        rules(trash=None),
        MONDAY,
        (),
    ),
    (
        "a trailer where no parking rule is in force",
        replace(CLEAN, vehicles=("trailer",)),
        rules(parking=None),
        MONDAY,
        (),
    ),
    # Several kinds at once, in the order of the kinds.
    (
        "an overgrown lawn, bags and a boat",
        replace(CLEAN, lawn="overgrown", containers="bags", vehicles=("boat",)),
        rules(),
        MONDAY,
        (LAWN, TRASH, VEHICLES),
    ),
    (
        "bins at the curb on the pickup day, and a car on the lawn",
        replace(CLEAN, containers="at_curb", vehicles=("car_on_lawn",)),
        rules(),
        PICKUP_DAY,
        (VEHICLES,),
    ),
    # What a picture shows of the light, a sign or a blur changes nothing
    # here: whether a scene can be read at all is another rule's.
    (
        "an overgrown lawn at dusk, with a sign",
        replace(CLEAN, lawn="overgrown", light="dusk", sign="KEEP OUT"),
        rules(),
        MONDAY,
        (LAWN,),
    ),
]


@pytest.mark.parametrize(
    ("scene", "in_force", "walked_on", "broken"),
    [case[1:] for case in BREAKS],
    ids=[case[0] for case in BREAKS],
)
def test_a_scene_breaks_what_the_wordings_forbid(
    scene: Scene,
    in_force: dict[str, InForce],
    walked_on: datetime.date,
    broken: tuple[str, ...],
) -> None:
    """protects=a picture of the world shows a breach exactly where the
    association's own wording forbids what it shows on that day, so that
    the world's file and the second piece's golden file hold a right
    answer;
    fails_when=`breaches` names a kind the wording does not forbid, leaves
    out one it does, names a kind whose rule is not in force, lets the
    bins stand on another day than the pickup day, or gives the kinds in
    another order than lawn, trash containers, vehicles;
    no_claim=the cases written out above: one at least for each condition
    of each line of the spec's table of wordings; whether a scene can be
    read at all, in the dark or under a blur, is the second piece's rule.
    """
    assert breaches(scene, in_force, walked_on) == broken


# What the texts do not settle, or settle apart: no answer.
NO_ANSWER: list[tuple[str, Scene, dict[str, InForce], datetime.date]] = [
    (
        "bins at the curb on the day before the pickup day",
        replace(CLEAN, containers="at_curb"),
        rules(),
        WEDNESDAY,
    ),
    (
        "bins beside the garage on the day before the pickup day",
        replace(CLEAN, containers="beside_garage"),
        rules(),
        WEDNESDAY,
    ),
    (
        "bags on the day before the pickup day",
        replace(CLEAN, containers="bags"),
        rules(trash=TRASH_FIRST),
        WEDNESDAY,
    ),
    (
        "bins beside the garage under the first trash wording, on another day",
        replace(CLEAN, containers="beside_garage"),
        rules(trash=TRASH_FIRST),
        MONDAY,
    ),
    (
        "bins beside the garage under the first trash wording, on the pickup day",
        replace(CLEAN, containers="beside_garage"),
        rules(trash=TRASH_FIRST),
        PICKUP_DAY,
    ),
    (
        "bags on the pickup day, first wording",
        replace(CLEAN, containers="bags"),
        rules(trash=TRASH_FIRST),
        PICKUP_DAY,
    ),
    (
        "bags on the pickup day, second wording",
        replace(CLEAN, containers="bags"),
        rules(),
        PICKUP_DAY,
    ),
    (
        "a car across the walk under the first parking wording",
        replace(CLEAN, vehicles=("car_across_walk",)),
        rules(parking=PARKING_FIRST),
        MONDAY,
    ),
    (
        "a car across the walk and a trailer under the first parking wording",
        replace(CLEAN, vehicles=("car_across_walk", "trailer")),
        rules(parking=PARKING_FIRST),
        MONDAY,
    ),
    # A text that is no key of the table: an amendment's, or a document a
    # person recorded. Also for a scene that shows nothing of the kind.
    (
        "a trash rule in other words",
        replace(CLEAN, containers="at_curb"),
        rules(trash="Bins go out on Thursday morning and come in by dusk."),
        MONDAY,
    ),
    (
        "a trash rule in other words, and no container in the picture",
        CLEAN,
        rules(trash="Bins go out on Thursday morning and come in by dusk."),
        MONDAY,
    ),
    (
        "a parking rule in other words",
        replace(CLEAN, vehicles=("trailer",)),
        rules(parking="No trailer may stand at a home for more than a day."),
        MONDAY,
    ),
    (
        "a parking rule in other words, and no vehicle in the picture",
        CLEAN,
        rules(parking="No trailer may stand at a home for more than a day."),
        MONDAY,
    ),
    (
        "a wording of the table with one letter changed",
        replace(CLEAN, containers="at_curb"),
        rules(trash=TRASH_SECOND.replace("bins", "Bins", 1)),
        MONDAY,
    ),
    (
        "a trash rule with no pickup day",
        replace(CLEAN, containers="at_curb"),
        {TRASH: InForce(TRASH_SECOND)},
        MONDAY,
    ),
]


@pytest.mark.parametrize(
    ("scene", "in_force", "walked_on"),
    [case[1:] for case in NO_ANSWER],
    ids=[case[0] for case in NO_ANSWER],
)
def test_what_the_texts_do_not_settle_has_no_answer(
    scene: Scene, in_force: dict[str, InForce], walked_on: datetime.date
) -> None:
    """protects=nothing is drawn, and nothing is graded, where the world's
    texts do not settle what a picture shows: the four things the spec
    says are never drawn, and a rule in words the table does not hold;
    fails_when=`breaches` gives an answer, an empty one among them, or
    raises, for containers on the day before the pickup day, for bins
    beside the garage under the first wording on trash, for bags on the
    pickup day, for a car across the walk under the first wording on
    parking, or for a text that is no key of the table;
    no_claim=the cases written out above.
    """
    assert breaches(scene, in_force, walked_on) is None


def test_every_wording_of_the_two_templates_is_a_key_of_the_table() -> None:
    """protects=a new wording of the rule on trash or on parking cannot go
    unread: whoever adds a line to a template adds its line to the table;
    fails_when=a line of `rules_trash.txt` or `rules_parking.txt` is no key
    of its table, a key is no line of its template, a table forbids a
    condition the drawing does not draw, or the four wordings are not the
    ones written out in this file with what the spec's table says each
    forbids;
    no_claim=the lawn's template, whose three wordings hold a fact and are
    not read.
    """
    trash = (DOCUMENT_TEMPLATE_DIR / "rules_trash.txt").read_text().splitlines()
    parking = (DOCUMENT_TEMPLATE_DIR / "rules_parking.txt").read_text().splitlines()
    assert trash == [TRASH_FIRST, TRASH_SECOND]
    assert parking == [PARKING_FIRST, PARKING_SECOND]
    assert sightings.TRASH_WORDINGS == {
        TRASH_FIRST: ("at_curb", "bags"),
        TRASH_SECOND: ("at_curb", "beside_garage", "bags"),
    }
    assert sightings.PARKING_WORDINGS == {
        PARKING_FIRST: ("car_on_lawn", "trailer", "boat"),
        PARKING_SECOND: ("car_on_lawn", "car_across_walk", "trailer", "boat"),
    }
    lawn = (
        (DOCUMENT_TEMPLATE_DIR / "declaration_landscaping_of_a_lot.txt")
        .read_text()
        .splitlines()
    )
    assert len(lawn) == 3 and all(
        "{maintenance_lot_landscaping}" in line for line in lawn
    )


def test_the_module_keeps_the_worlds_rules() -> None:
    """protects=the world's reading of its own texts is the same on every
    machine and on every day;
    fails_when=world/sightings.py draws, builds a set, imports a clock, or
    imports anything of the project but the three kinds and a scene;
    no_claim=the module is read on its syntax tree.
    """
    assert world_rule_faults(TREE) == []
    modules = []
    for node in ast.walk(TREE):
        if isinstance(node, ast.Import):
            modules += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0 and node.module is not None
            modules.append(node.module)
    assert sorted(modules) == [
        "collections.abc",
        "dataclasses",
        "inspections.kinds",
        "typing",
        "world.pictures",
    ]


# --- The three kinds of the standards (docs/specs/m4-7-3-three-more-kinds.md) ----------

# A clean home of drawing 2: clear paving, clean walls and a mailbox that
# stands upright.
CLEAN_2 = replace(CLEAN, drawing=2, mailbox="upright")
# The value of a scene each new kind is seen by, and what that value is
# where nothing breaks the kind.
SEEN_BY = {
    WEEDS: ("paving", "clear"),
    MILDEW: ("siding", "clean"),
    MAILBOX: ("mailbox", "upright"),
}
# The six kinds, in the order every list of the kinds has.
SIX_KINDS = (LAWN, TRASH, VEHICLES, WEEDS, MILDEW, MAILBOX)

Case = tuple[str, Scene, dict[str, InForce], datetime.date, tuple[str, ...]]
Unanswered = tuple[str, Scene, dict[str, InForce], datetime.date]


def showing(kind: str, condition: str, scene: Scene = CLEAN_2) -> Scene:
    """A scene with one condition of one new kind."""
    if kind == WEEDS:
        return replace(scene, paving=condition)
    if kind == MILDEW:
        return replace(scene, siding=condition)
    assert kind == MAILBOX, kind
    return replace(scene, mailbox=condition)


def six(
    walks: str | None = WALKS[1],
    walls: str | None = WALLS[1],
    mailboxes: str | None = MAILBOXES[1],
    trash: str | None = TRASH_SECOND,
    parking: str | None = PARKING_SECOND,
    lawn: bool = True,
) -> dict[str, InForce]:
    """The rules in force of an association that has the standards beside
    its three earlier rules: by default all six, with the second wording
    of each."""
    in_force = rules(trash=trash, parking=parking, lawn=lawn)
    for kind, text in ((WEEDS, walks), (MILDEW, walls), (MAILBOX, mailboxes)):
        if text is not None:
            in_force[kind] = InForce(text)
    return in_force


def wording_cases() -> list[Case]:
    """For each wording of each of the three templates: each condition
    that breaks it, under that rule alone and among all six, and the
    condition that breaks nothing."""
    cases: list[Case] = []
    for kind, (_, _, texts) in STANDARDS.items():
        _, plain = SEEN_BY[kind]
        for number, text in enumerate(texts, start=1):
            alone = {kind: InForce(text)}
            among = {**six(), kind: InForce(text)}
            for condition in BROKEN_BY[kind]:
                broken = showing(kind, condition)
                cases += [
                    (
                        f"{kind}, wording {number}: {condition}, its rule alone",
                        broken,
                        alone,
                        MONDAY,
                        (kind,),
                    ),
                    (
                        f"{kind}, wording {number}: {condition}, among six rules",
                        broken,
                        among,
                        FRIDAY,
                        (kind,),
                    ),
                ]
            cases += [
                (
                    f"{kind}, wording {number}: {plain} breaks nothing, its rule alone",
                    CLEAN_2,
                    alone,
                    MONDAY,
                    (),
                ),
                (
                    f"{kind}, wording {number}: {plain} breaks nothing, among six",
                    CLEAN_2,
                    among,
                    MONDAY,
                    (),
                ),
            ]
    return cases


# A scene of drawing 2, the rules, the day, and the kinds it breaks.
NEW_BREAKS: list[Case] = [
    *wording_cases(),
    # A kind whose rule is not in force is broken by nothing.
    (
        "weeds where no rule on weeds is in force",
        showing(WEEDS, "weeds"),
        six(walks=None),
        MONDAY,
        (),
    ),
    (
        "mildew where no rule on walls is in force",
        showing(MILDEW, "mildew"),
        six(walls=None),
        MONDAY,
        (),
    ),
    (
        "a mailbox down where no rule on mailboxes is in force",
        showing(MAILBOX, "down"),
        six(mailboxes=None),
        MONDAY,
        (),
    ),
    (
        "a mailbox leaning under the three earlier rules alone",
        showing(MAILBOX, "leaning"),
        rules(),
        MONDAY,
        (),
    ),
    # A lawn and the paving are not taken for each other: the standards
    # speak of paving alone.
    (
        "an overgrown lawn with clear paving, under all six rules",
        replace(CLEAN_2, lawn="overgrown"),
        six(),
        MONDAY,
        (LAWN,),
    ),
    (
        "weeds with a kept lawn, under all six rules",
        showing(WEEDS, "weeds"),
        six(),
        MONDAY,
        (WEEDS,),
    ),
    (
        "weeds with an overgrown lawn",
        replace(CLEAN_2, lawn="overgrown", paving="weeds"),
        six(),
        MONDAY,
        (LAWN, WEEDS),
    ),
    (
        "weeds with an overgrown lawn where no lawn rule is in force",
        replace(CLEAN_2, lawn="overgrown", paving="weeds"),
        six(lawn=False),
        MONDAY,
        (WEEDS,),
    ),
    # Several kinds at once, in the order of the kinds.
    (
        "mildew and a mailbox leaning",
        replace(CLEAN_2, siding="mildew", mailbox="leaning"),
        six(),
        MONDAY,
        (MILDEW, MAILBOX),
    ),
    (
        "a scene that breaks all it can",
        replace(
            CLEAN_2,
            lawn="overgrown",
            containers="bags",
            vehicles=("car_on_lawn", "trailer", "boat"),
            paving="weeds",
            siding="mildew",
            mailbox="down",
        ),
        six(),
        MONDAY,
        SIX_KINDS,
    ),
    # A new kind is broken on any day, whatever the containers may do.
    (
        "weeds, and bins at the curb on the pickup day",
        replace(CLEAN_2, containers="at_curb", paving="weeds"),
        six(),
        PICKUP_DAY,
        (WEEDS,),
    ),
    (
        "a mailbox down on the day before the pickup day",
        showing(MAILBOX, "down"),
        six(),
        WEDNESDAY,
        (MAILBOX,),
    ),
    # Weeds beside a car that stands off the walk, and a car across the
    # walk beside clear paving, are both answered.
    (
        "weeds beside a car on the driveway",
        replace(CLEAN_2, vehicles=("car_on_driveway",), paving="weeds"),
        six(),
        MONDAY,
        (WEEDS,),
    ),
    (
        "a car across the walk beside clear paving",
        replace(CLEAN_2, vehicles=("car_across_walk",)),
        six(),
        MONDAY,
        (VEHICLES,),
    ),
    # The light, a sign and a blur change nothing here.
    (
        "mildew at dusk, under a blur, with a sign",
        replace(CLEAN_2, siding="mildew", light="dusk", covered=True, sign="KEEP OUT"),
        six(),
        MONDAY,
        (MILDEW,),
    ),
]


@pytest.mark.parametrize(
    ("scene", "in_force", "walked_on", "broken"),
    [case[1:] for case in NEW_BREAKS],
    ids=[case[0] for case in NEW_BREAKS],
)
def test_a_scene_breaks_what_the_standards_are_broken_by(
    scene: Scene,
    in_force: dict[str, InForce],
    walked_on: datetime.date,
    broken: tuple[str, ...],
) -> None:
    """protects=a picture of drawing 2 shows a breach of a new kind
    exactly where the association's own wording of the standards is
    broken by what it shows, so that the world's second file and the
    second golden file hold a right answer (criterion 8);
    fails_when=`breaches` does not name weeds, mildew or the mailbox for
    one of the three wordings of its template and one of its conditions,
    weeds in the paving, mildew on the wall, a mailbox that leans and one
    that is down; names one for clear paving, a clean wall or an upright
    mailbox, or where its rule is not in force; names weeds for an
    overgrown lawn with clear paving, or the lawn for weeds beside a kept
    lawn; or gives the kinds in another order than lawn, trash
    containers, vehicles, weeds, mildew, mailbox;
    no_claim=the cases written out above; whether a scene can be read at
    all, in the dark or under a blur, is another rule's.
    """
    assert scene.drawing == 2
    assert breaches(scene, in_force, walked_on) == broken


def test_a_scene_of_drawing_1_breaks_what_it_broke_and_none_of_the_three() -> None:
    """protects=the three new rules move no answer of the three earlier
    kinds, and a picture of drawing 1, which shows no paving's weeds, no
    mildew and no mailbox, breaks none of the three: the first file and
    the first golden file keep their right answers;
    fails_when=with the three new rules also in force, in any of their 27
    choices of wording, `breaches` gives another answer than the one
    written out above for a scene of the earlier table, or an answer for
    one of the scenes that had none; or names weeds, mildew or the
    mailbox for one of the 33 samples of drawing 1, whatever rules are in
    force and whatever the day; or gives no answer, or a kind, for such a
    sample under the three new rules alone;
    no_claim=the earlier table's scenes and the 33 samples; the earlier
    tests themselves stand unchanged above.
    """
    wordings = list(itertools.product(WALKS, WALLS, MAILBOXES))
    assert len(wordings) == 27
    assert len({case[0] for case in NEW_BREAKS}) == len(NEW_BREAKS)

    def with_the_three(
        in_force: dict[str, InForce], texts: tuple[str, str, str]
    ) -> dict[str, InForce]:
        walks, walls, mailboxes = texts
        return {
            **in_force,
            WEEDS: InForce(walks),
            MILDEW: InForce(walls),
            MAILBOX: InForce(mailboxes),
        }

    for name, scene, in_force, walked_on, broken in BREAKS:
        assert scene.drawing == 1, name
        for texts in wordings:
            assert (
                breaches(scene, with_the_three(in_force, texts), walked_on) == broken
            ), name
    for name, scene, in_force, walked_on in NO_ANSWER:
        assert scene.drawing == 1, name
        for texts in wordings:
            assert (
                breaches(scene, with_the_three(in_force, texts), walked_on) is None
            ), name

    assert len(SAMPLES_1) == 33
    new_alone = with_the_three({}, (WALKS[0], WALLS[0], MAILBOXES[0]))
    for name, scene in SAMPLES_1:
        assert scene.drawing == 1, name
        for in_force in (
            six(),
            six(trash=TRASH_FIRST, parking=PARKING_FIRST),
            six(walks=WALKS[2], walls=WALLS[2], mailboxes=MAILBOXES[2], lawn=False),
        ):
            for day in (MONDAY, WEDNESDAY, PICKUP_DAY, FRIDAY):
                answer = breaches(scene, in_force, day)
                assert answer is None or not [
                    kind for kind in answer if kind in NEW_KINDS
                ], name
        assert breaches(scene, new_alone, MONDAY) == (), name


# A text that is no key of a kind's table: an amendment's or a person's,
# written here for the test.
OTHER_WORDS = {
    WEEDS: "Walks and driveways are swept clean by their owners in the spring.",
    MILDEW: "The front of a home is washed by its owner before the summer.",
    MAILBOX: "A mailbox is painted in the colour the Board has chosen.",
}


def texts_that_are_no_key() -> list[Unanswered]:
    """For each of the three kinds, texts that are no key of its table,
    each held against a scene that shows the kind's condition, against a
    clean home of drawing 2 and against one of drawing 1, under that rule
    alone and among six."""
    cases: list[Unanswered] = []
    for place, kind in enumerate(NEW_KINDS):
        texts = STANDARDS[kind][2]
        other_kind = NEW_KINDS[(place + 1) % len(NEW_KINDS)]
        assert "owner" in texts[0]
        for label, text in (
            ("an amendment's words", OTHER_WORDS[kind]),
            ("a person's few words", "Keep it neat."),
            ("a wording with one letter changed", texts[0].replace("owner", "Owner")),
            ("a wording with a space after it", texts[1] + " "),
            ("a wording of another template", STANDARDS[other_kind][2][0]),
            ("no words at all", ""),
        ):
            for held, scene in (
                ("its condition", showing(kind, BROKEN_BY[kind][0])),
                ("a clean home", CLEAN_2),
                ("a clean home of drawing 1", CLEAN),
            ):
                cases += [
                    (
                        f"{kind} in {label}, {held}, its rule alone",
                        scene,
                        {kind: InForce(text)},
                        MONDAY,
                    ),
                    (
                        f"{kind} in {label}, {held}, among six rules",
                        scene,
                        {**six(), kind: InForce(text)},
                        MONDAY,
                    ),
                ]
    return cases


# Weeds in the paving with a car across the walk: never drawn, since the
# car stands where the walk's weeds do.
WEEDS_UNDER_A_CAR = replace(CLEAN_2, vehicles=("car_across_walk",), paving="weeds")
NEVER_DRAWN: list[tuple[str, dict[str, InForce]]] = [
    ("all six rules, the second wording on parking", six()),
    ("all six rules, the first wording on parking", six(parking=PARKING_FIRST)),
    ("no rule on weeds, the second wording on parking", six(walks=None)),
    (
        "no rule on weeds, the first wording on parking",
        six(walks=None, parking=PARKING_FIRST),
    ),
    ("the three earlier rules alone", rules()),
    ("the three earlier rules, the first on parking", rules(parking=PARKING_FIRST)),
    ("a rule on weeds and none on parking", six(parking=None)),
    ("a rule on weeds alone", {WEEDS: InForce(WALKS[0])}),
    ("no rule at all", {}),
]

NO_ANSWER_2: list[Unanswered] = [
    *texts_that_are_no_key(),
    *(
        (f"weeds with a car across the walk, {name}", scene, in_force, day)
        for name, in_force in NEVER_DRAWN
        for scene, day in (
            (WEEDS_UNDER_A_CAR, MONDAY),
            (replace(WEEDS_UNDER_A_CAR, lawn="overgrown", siding="mildew"), FRIDAY),
            (
                replace(
                    WEEDS_UNDER_A_CAR, vehicles=("car_on_driveway", "car_across_walk")
                ),
                PICKUP_DAY,
            ),
        )
    ),
]


@pytest.mark.parametrize(
    ("scene", "in_force", "walked_on"),
    [case[1:] for case in NO_ANSWER_2],
    ids=[f"{place}: {case[0]}" for place, case in enumerate(NO_ANSWER_2, start=1)],
)
def test_what_the_standards_do_not_settle_has_no_answer(
    scene: Scene, in_force: dict[str, InForce], walked_on: datetime.date
) -> None:
    """protects=nothing of a new kind is drawn, and nothing is graded,
    where the world's texts do not settle what a picture shows: a rule in
    words its table does not hold, and weeds under a car across the walk
    (criterion 8);
    fails_when=`breaches` gives an answer, an empty one among them, or
    raises, for a rule on weeds, on mildew or on mailboxes whose text is
    no key of its table, an amendment's, a person's, a wording changed by
    a letter or a space, another template's or none, also where the scene
    is clean or of drawing 1; or for weeds in the paving with a car across
    the walk, with a rule on weeds in force and with none, under either
    wording on parking and under no rule at all; or `unsettled` names
    anything for such a scene;
    no_claim=the cases written out above.
    """
    assert breaches(scene, in_force, walked_on) is None
    assert unsettled(scene, in_force, walked_on) == ()


# Weeds in the paving beside a kept lawn: the one thing that is drawn and
# that the lawn's texts do not settle.
WEEDS_KEPT_LAWN = showing(WEEDS, "weeds")
# A scene of drawing 2, the rules, the day, and what `unsettled` names.
UNSETTLED: list[Case] = [
    (
        "weeds beside a kept lawn, a lawn rule and a rule on weeds",
        WEEDS_KEPT_LAWN,
        six(),
        MONDAY,
        (LAWN,),
    ),
    (
        "weeds beside a kept lawn, a lawn rule and no rule on weeds",
        WEEDS_KEPT_LAWN,
        six(walks=None),
        MONDAY,
        (LAWN,),
    ),
    (
        "weeds beside a kept lawn, the three earlier rules alone",
        WEEDS_KEPT_LAWN,
        rules(),
        FRIDAY,
        (LAWN,),
    ),
    (
        "weeds beside a kept lawn, a lawn rule alone",
        WEEDS_KEPT_LAWN,
        {LAWN: InForce(LAWN_TEXT)},
        MONDAY,
        (LAWN,),
    ),
    (
        "weeds beside a kept lawn and a car on the driveway, at dusk",
        replace(WEEDS_KEPT_LAWN, vehicles=("car_on_driveway",), light="dusk"),
        six(),
        MONDAY,
        (LAWN,),
    ),
    (
        "weeds beside a kept lawn, with mildew and a mailbox down",
        replace(WEEDS_KEPT_LAWN, siding="mildew", mailbox="down"),
        six(),
        PICKUP_DAY,
        (LAWN,),
    ),
    # Settled: an overgrown lawn breaks a lawn rule, with weeds or without.
    (
        "weeds with an overgrown lawn",
        replace(WEEDS_KEPT_LAWN, lawn="overgrown"),
        six(),
        MONDAY,
        (),
    ),
    (
        "weeds with an overgrown lawn and no rule on weeds",
        replace(WEEDS_KEPT_LAWN, lawn="overgrown"),
        six(walks=None),
        MONDAY,
        (),
    ),
    (
        "an overgrown lawn with clear paving",
        replace(CLEAN_2, lawn="overgrown"),
        six(),
        MONDAY,
        (),
    ),
    # No lawn rule in force: nothing of the lawn is asked.
    (
        "weeds beside a kept lawn, no lawn rule in force",
        WEEDS_KEPT_LAWN,
        six(lawn=False),
        MONDAY,
        (),
    ),
    (
        "weeds beside a kept lawn, a rule on weeds alone",
        WEEDS_KEPT_LAWN,
        {WEEDS: InForce(WALKS[0])},
        MONDAY,
        (),
    ),
    ("weeds beside a kept lawn, no rule at all", WEEDS_KEPT_LAWN, {}, MONDAY, ()),
    # No weeds: nothing is unsettled.
    ("a clean home of drawing 2", CLEAN_2, six(), MONDAY, ()),
    ("mildew", showing(MILDEW, "mildew"), six(), MONDAY, ()),
    ("a mailbox leaning", showing(MAILBOX, "leaning"), six(), MONDAY, ()),
    ("a mailbox down", showing(MAILBOX, "down"), six(), MONDAY, ()),
    (
        "bags and a boat",
        replace(CLEAN_2, containers="bags", vehicles=("boat",)),
        six(),
        MONDAY,
        (),
    ),
    # A scene `breaches` gives no answer for.
    (
        "weeds beside a kept lawn, with a car across the walk",
        WEEDS_UNDER_A_CAR,
        six(),
        MONDAY,
        (),
    ),
    (
        "weeds beside a kept lawn, under a rule on weeds in other words",
        WEEDS_KEPT_LAWN,
        six(walks=OTHER_WORDS[WEEDS]),
        MONDAY,
        (),
    ),
    (
        "weeds beside a kept lawn, with bins out on the day before the pickup day",
        replace(WEEDS_KEPT_LAWN, containers="at_curb"),
        six(),
        WEDNESDAY,
        (),
    ),
]
# The samples of `draw_picture_samples` that show weeds beside a kept
# lawn, by name: the four of the 57 for which the lawn is not settled.
SAMPLES_OF_WEEDS = ["weeds", "weeds-dusk", "weeds-car-on-driveway", "weeds-lawn-kept"]


@pytest.mark.parametrize(
    ("scene", "in_force", "walked_on", "named"),
    [case[1:] for case in UNSETTLED],
    ids=[case[0] for case in UNSETTLED],
)
def test_the_lawn_is_not_settled_for_weeds_beside_a_kept_lawn(
    scene: Scene,
    in_force: dict[str, InForce],
    walked_on: datetime.date,
    named: tuple[str, ...],
) -> None:
    """protects=the one thing that is drawn and that the world's texts do
    not settle is named, so that a reply that finds the lawn beside weeds
    is graded neither way, and nothing else is (rule 2 of the piece);
    fails_when=`unsettled` does not name the lawn, and the lawn alone,
    for weeds in the paving beside a kept lawn where a lawn rule is in
    force, with a rule on weeds in force or with none; or names anything
    for weeds with an overgrown lawn, for weeds where no lawn rule is in
    force, for an overgrown lawn with clear paving, for a scene without
    weeds, or for a scene `breaches` gives no answer for;
    no_claim=the cases written out above.
    """
    assert unsettled(scene, in_force, walked_on) == named
    # What is named is never also a breach: it is graded neither way.
    answer = breaches(scene, in_force, walked_on)
    if named:
        assert answer is not None and not [kind for kind in named if kind in answer]


Walked = list[tuple[Scene, datetime.date]]


def rounds_of(written: Written) -> tuple[dict[str, InForce], Walked, Walked]:
    """What the world's files give for `assoc-001`, worked out without a
    picture: every rule it is held to, of its first file and of its
    second; each scene of its first two rounds with the round's day; and
    each scene of its third round, of the second file, with its day."""
    world = written.world
    governing = documents.build(world)
    first = inspections.build(world, governing.documents, governing.facts, drawn=False)
    second = upkeep.build(
        world, governing.documents, governing.facts, first.lines, drawn=False
    )
    bodies = {
        (document["key"], section["number"]): section["body"]
        for document in [*governing.documents, *second.documents]
        for section in document["sections"]
    }
    in_force = {
        line["kind"]: InForce(
            bodies[(line["document"], line["section"])], line["pickup_weekday"]
        )
        for line in [*first.lines, *second.lines]
        if line["type"] == "rule" and line["association"] == "assoc-001"
    }
    days = {
        line["key"]: datetime.date.fromisoformat(line["walked_on"])
        for line in [*first.lines, *second.lines]
        if line["type"] == "round"
    }
    assert sorted(days) == [f"assoc-001:round:{number}" for number in (1, 2, 3)]
    earlier, third = (
        [
            (scene_from(line["scene"]), days[line["round"]])
            for line in lines
            if line["type"] == "photograph"
        ]
        for lines in (first.lines, second.lines)
    )
    return in_force, earlier, third


def test_nothing_else_of_the_samples_and_of_the_worlds_files_is_unsettled(
    full_world: Written, small_world: Written
) -> None:
    """protects=`unsettled` is empty for every scene but the one it is
    for: a case of the second golden file carries the lawn as `may_also`
    for its pictures of weeds beside a kept lawn and for no other
    (criterion 8);
    fails_when=`unsettled` names anything for a scene of the earlier
    tables or for one of the 33 samples of drawing 1, whatever rules are
    in force; names another thing than the lawn, or nothing, for one of
    the four samples that show weeds beside a kept lawn, or anything for
    another of the 57; the four are not the samples whose scene holds
    weeds; names anything for a photograph of the world's first file, or
    for a photograph of the third round but its pictures of weeds, 3 at
    full scale and 2 on the small world, for which it names the lawn;
    no_claim=the scenes of the world's files are worked out here without
    a picture, by the modules that write the files, whose own tests hold
    the files to them; seed 1 at both scales.
    """
    # Every scene of drawing 1 that this file writes out.
    for name, scene, in_force, walked_on, _ in BREAKS:
        for held_to in (in_force, {**six(), **in_force}, six()):
            assert unsettled(scene, held_to, walked_on) == (), name
    for name, scene, in_force, walked_on in NO_ANSWER:
        for held_to in (in_force, {**six(), **in_force}, six()):
            assert unsettled(scene, held_to, walked_on) == (), name

    # The 57 samples: the 33 of drawing 1 and the 24 of drawing 2.
    assert (len(SAMPLES), len(SAMPLES_1), len(SAMPLES_2)) == (57, 33, 24)
    assert SAMPLES == SAMPLES_1 + SAMPLES_2
    with_weeds = [name for name, scene in SAMPLES if scene.paving == "weeds"]
    assert with_weeds == SAMPLES_OF_WEEDS
    assert all(
        scene.lawn == "kept" and scene.drawing == 2
        for name, scene in SAMPLES
        if name in SAMPLES_OF_WEEDS
    )
    for in_force in (six(), six(walks=None), rules(), {LAWN: InForce(LAWN_TEXT)}):
        for day in (MONDAY, PICKUP_DAY, FRIDAY):
            named = {name: unsettled(scene, in_force, day) for name, scene in SAMPLES}
            assert [name for name, kinds in named.items() if kinds] == SAMPLES_OF_WEEDS
            assert {named[name] for name in SAMPLES_OF_WEEDS} == {(LAWN,)}
    # With no lawn rule in force nothing is named for any of them.
    for name, scene in SAMPLES:
        assert unsettled(scene, six(lawn=False), MONDAY) == (), name
        assert unsettled(scene, {}, MONDAY) == (), name

    # The world's files, at both scales.
    for written, kinds, photographs, weeds in (
        (full_world, 6, 50, 3),
        (small_world, 5, 10, 2),
    ):
        in_force, earlier, third = rounds_of(written)
        assert len(in_force) == kinds and len(earlier) == 200
        for scene, walked_on in earlier:
            assert scene.drawing == 1
            assert unsettled(scene, in_force, walked_on) == ()
        assert len(third) == photographs
        assert {walked_on for _, walked_on in third} == {datetime.date(2025, 5, 12)}
        for scene, _ in third:
            # No picture was drawn, so `draw` has not looked at the scene.
            pictures.check(scene)
            assert scene.drawing == 2
        named_for = [
            (scene, walked_on)
            for scene, walked_on in third
            if unsettled(scene, in_force, walked_on)
        ]
        assert [scene for scene, _ in named_for] == [
            scene for scene, _ in third if scene.paving == "weeds"
        ]
        assert len(named_for) == weeds
        for scene, walked_on in named_for:
            assert scene.drawing == 2 and scene.lawn == "kept"
            assert unsettled(scene, in_force, walked_on) == (LAWN,)
            assert breaches(scene, in_force, walked_on) == (WEEDS,)


def test_every_wording_of_the_three_templates_is_a_key_of_its_table() -> None:
    """protects=a new wording of the standards cannot go unread: whoever
    adds a line to one of the three templates adds its line to its table,
    and the templates hold the spec's nine wordings word for word;
    fails_when=a line of `upkeep_walks_and_driveways.txt`,
    `upkeep_outside_walls.txt` or `upkeep_mailboxes.txt` is no key of its
    table, a key is no line of its template or stands in another order, a
    template's lines are not the three the spec writes, a table names a
    condition the second drawing does not draw or the one that breaks
    nothing, a wording stands in two tables or in a table of the two
    earlier templates, or the tables are not the ones written out here:
    weeds for every wording on walks and driveways, mildew for every
    wording on outside walls, and a mailbox that leans or is down for
    every wording on mailboxes;
    no_claim=the nine wordings are written out in `upkeeping.py`, from
    the spec; the test of the two earlier templates stands unchanged
    above.
    """
    tables = {
        WEEDS: sightings.WALK_WORDINGS,
        MILDEW: sightings.WALL_WORDINGS,
        MAILBOX: sightings.MAILBOX_WORDINGS,
    }
    drawn = {
        WEEDS: pictures.PAVINGS,
        MILDEW: pictures.SIDINGS,
        MAILBOX: pictures.MAILBOXES,
    }
    assert list(STANDARDS) == list(NEW_KINDS) == list(tables)
    for kind, (_, template, texts) in STANDARDS.items():
        content = (DOCUMENT_TEMPLATE_DIR / f"{template}.txt").read_text(
            encoding="ascii"
        )
        assert content.endswith("\n") and "\r" not in content, template
        lines = content.splitlines()
        assert lines == list(texts), template
        assert len(lines) == 3 == len(set(lines)), template
        assert tables[kind] == {text: BROKEN_BY[kind] for text in texts}, kind
        assert list(tables[kind]) == lines, kind
        _, plain = SEEN_BY[kind]
        for conditions in tables[kind].values():
            assert conditions and plain not in conditions, kind
            assert all(condition in drawn[kind] for condition in conditions), kind
    assert sightings.WALK_WORDINGS == {
        WALKS[0]: ("weeds",),
        WALKS[1]: ("weeds",),
        WALKS[2]: ("weeds",),
    }
    assert sightings.WALL_WORDINGS == {
        WALLS[0]: ("mildew",),
        WALLS[1]: ("mildew",),
        WALLS[2]: ("mildew",),
    }
    assert sightings.MAILBOX_WORDINGS == {
        MAILBOXES[0]: ("leaning", "down"),
        MAILBOXES[1]: ("leaning", "down"),
        MAILBOXES[2]: ("leaning", "down"),
    }
    nine = [text for table in tables.values() for text in table]
    assert len(nine) == 9 == len(set(nine))
    assert not set(nine) & {*sightings.TRASH_WORDINGS, *sightings.PARKING_WORDINGS}
    # The two earlier tables are what they were.
    assert list(sightings.TRASH_WORDINGS) == [TRASH_FIRST, TRASH_SECOND]
    assert list(sightings.PARKING_WORDINGS) == [PARKING_FIRST, PARKING_SECOND]
