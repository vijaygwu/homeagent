"""Which condition breaks which wording ("Which condition breaks which
wording" of docs/specs/m4-7-1-inspections.md): the one table of
`world/sightings.py` and `breaches`, which reads a scene by it.

No test here needs a database. The scenes and what each breaks are written
out in this file, and the four wordings as the two templates hold them.
"""

import ast
import datetime
from dataclasses import replace
from pathlib import Path

import pytest

from world import sightings
from world.documents import DOCUMENT_TEMPLATE_DIR
from world.pictures import Scene
from world.sightings import InForce, breaches
from world.tests.test_documents import world_rule_faults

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
