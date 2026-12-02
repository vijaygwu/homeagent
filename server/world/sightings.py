"""Which condition of a scene breaks which wording of a rule: the world's
own reading of its own made-up texts, in one place
("Which condition breaks which wording" of
docs/specs/m4-7-1-inspections.md).

The world's documents say one rule in two or three wordings, and the
wordings do not forbid the same things. This module holds one table: from
each wording of the two templates that have no fact in them, the rule on
trash and the rule on parking, to the conditions that wording forbids. It
is keyed by the template's line as it is written, which is the section's
text in every association that drew that wording.

For the lawn no text is read: the three wordings of that section have a
fact in them, and all three lay the lot's upkeep on whoever the fact
names. So a lawn rule in force is enough, and a yard nobody has kept at all
breaks each.

What the texts do not settle, or settle apart, is never drawn, and
`breaches` gives no answer for it: containers of any kind on the day before
the pickup day; bins beside the garage under the first wording on trash,
which says nothing of what is in view; bags on the pickup day; and a car
across the walk under the first wording on parking, which names no walk.
Whoever adds a wording to one of the two templates adds its line here; a
test holds that every line of the two is a key.

Three more kinds came with docs/specs/m4-7-3-three-more-kinds.md: weeds,
mildew and mailboxes. Their texts are the sections of an association's
"Standards for the Upkeep of Homes", three templates of three wordings
each, and here every wording of a section is broken by the same
conditions: weeds in the paving for the first, mildew on the wall for the
second, and a mailbox that leans or is down for the third. One table for
each template holds that, keyed by the template's line as it is written,
and a test holds every line of the three to be a key. A scene of drawing 1
holds none of those conditions, and so breaks none of the three.

One more thing is never drawn, beside the four above: weeds in the paving
with a car across the walk, since the car stands where the walk's weeds do.
`breaches` gives no answer for it, whatever rules are in force.

One thing is drawn and not settled, and `unsettled` names it: whether weeds
in the paving break a lawn's rule as well. What `unsettled` names is graded
neither way.

It is part of the synthetic world's code and keeps its rules: no draw, no
set and no clock. It reads no file and no database.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol

from inspections.kinds import (
    LAWN,
    MAILBOX,
    MILDEW,
    TRASH_CONTAINERS,
    VEHICLES,
    WEEDS,
)
from world.pictures import Scene

# What each wording of the rule on trash forbids on a day that is neither
# the pickup day nor the day before it. On the pickup day both let the
# bins stand at the street's edge.
TRASH_WORDINGS: dict[str, tuple[str, ...]] = {
    (
        "Household trash goes in closed containers, which are put out no "
        "earlier than the evening before pickup and brought in by the end of "
        "pickup day. Bulky items are taken away by the resident."
    ): ("at_curb", "bags"),
    (
        "Trash and recycling are kept in covered bins out of sight from the "
        "street except on pickup day. Nothing may be left beside the bins, "
        "and large items must be hauled off by the resident they belong to."
    ): ("at_curb", "beside_garage", "bags"),
}

# What each wording of the rule on parking forbids, on any day. A car on
# the driveway breaks neither.
PARKING_WORDINGS: dict[str, tuple[str, ...]] = {
    (
        "Vehicles are parked only in marked spaces, garages and driveways. "
        "Boats, trailers and vehicles that do not run may not be kept on the "
        "Property, and a vehicle blocking a fire lane may be towed at the "
        "cost of whoever left it there."
    ): ("car_on_lawn", "trailer", "boat"),
    (
        "Each home uses its own garage, driveway or assigned space before "
        "any guest space. No vehicle may be parked on grass or across a "
        "walkway, and inoperable vehicles, trailers and boats are not to be "
        "stored in the community."
    ): ("car_on_lawn", "car_across_walk", "trailer", "boat"),
}

# What each wording of the standards' section on walks and driveways is
# broken by, on any day: weeds in the paving, for all three.
WALK_WORDINGS: dict[str, tuple[str, ...]] = {
    (
        "Each owner keeps the walk and the driveway of the home free of weeds "
        "and of grass growing through the paving."
    ): ("weeds",),
    (
        "No weeds or grass may be left to grow in the joints and cracks of a "
        "home's driveway or of the walk to its door."
    ): ("weeds",),
    (
        "The paved surfaces of a lot, its driveway and its walks, are kept "
        "clear of weeds by the owner of the home at all times."
    ): ("weeds",),
}

# What each wording of the standards' section on outside walls is broken
# by, on any day: mildew on the wall, for all three.
WALL_WORDINGS: dict[str, tuple[str, ...]] = {
    (
        "Each owner keeps the outside walls of the home free of mildew, mold "
        "and dark stains."
    ): ("mildew",),
    (
        "Siding and other outside walls are washed as often as needed, so "
        "that no mildew or staining shows from the street."
    ): ("mildew",),
    (
        "Mildew, algae and streaks of dirt on the front of a home are cleaned "
        "off by the owner of the home."
    ): ("mildew",),
}

# What each wording of the standards' section on mailboxes is broken by, on
# any day: a mailbox that leans and one that is down, for all three.
MAILBOX_WORDINGS: dict[str, tuple[str, ...]] = {
    (
        "Each home's mailbox and its post are kept upright, whole and in good "
        "repair by the owner of the home."
    ): ("leaning", "down"),
    (
        "A mailbox that leans, has fallen or is broken is set right or "
        "replaced by the owner of the home without delay."
    ): ("leaning", "down"),
    (
        "Owners maintain their mailboxes: the post stands straight and the "
        "box is fixed firmly to it."
    ): ("leaning", "down"),
}

# The condition of a lawn that breaks a lawn rule in force, whatever its
# wording.
OVERGROWN = "overgrown"
NO_CONTAINERS = "none"
# Weeds in the paving, as a scene names them, and the car that stands where
# the walk's weeds do.
WEEDS_IN_PAVING = "weeds"
CAR_ACROSS_WALK = "car_across_walk"


class Day(Protocol):
    """A day, as far as this module asks one: its weekday, 0 for Monday to
    6 for Sunday. A date is one."""

    def weekday(self) -> int: ...


@dataclass(frozen=True)
class InForce:
    """A rule in force, as a scene is held to it: the cited section's
    text as it stands and, for trash containers, the pickup weekday, 0 for
    Monday to 6 for Sunday."""

    text: str
    pickup_weekday: int | None = None


def breaches(
    scene: Scene, rules: Mapping[str, InForce], walked_on: Day
) -> tuple[str, ...] | None:
    """The kinds a scene breaks on the day it was walked, in the order of
    the kinds; an empty answer for a scene that breaks nothing; or None,
    which is no answer, where the table does not settle it. `rules` holds
    each kind whose rule is in force. Nothing is raised: a text that is no
    key of the table, an amendment's or a document a person recorded, has
    no answer."""
    if scene.paving == WEEDS_IN_PAVING and CAR_ACROSS_WALK in scene.vehicles:
        # Never drawn: the car stands where the walk's weeds do.
        return None

    broken = []
    if LAWN in rules and scene.lawn == OVERGROWN:
        broken.append(LAWN)

    trash = rules.get(TRASH_CONTAINERS)
    if trash is not None:
        forbidden = TRASH_WORDINGS.get(trash.text)
        if forbidden is None or trash.pickup_weekday is None:
            return None
        if scene.containers != NO_CONTAINERS:
            weekday = walked_on.weekday()
            if weekday == (trash.pickup_weekday - 1) % 7:
                # The day before the pickup day: one wording lets the bins
                # out from that evening, and a picture does not say when.
                return None
            if scene.containers == "beside_garage" and "beside_garage" not in forbidden:
                # The wording says nothing of what is in view.
                return None
            if weekday == trash.pickup_weekday:
                if scene.containers == "bags":
                    return None
            elif scene.containers in forbidden:
                broken.append(TRASH_CONTAINERS)

    parking = rules.get(VEHICLES)
    if parking is not None:
        kept_out = PARKING_WORDINGS.get(parking.text)
        if kept_out is None:
            return None
        if "car_across_walk" in scene.vehicles and "car_across_walk" not in kept_out:
            # The wording names no walk.
            return None
        if any(vehicle in kept_out for vehicle in scene.vehicles):
            broken.append(VEHICLES)

    # The three kinds of the standards: each is broken where the scene
    # holds one of the conditions its section's wording is broken by. A
    # scene of drawing 1 holds none of them.
    for kind, wordings, shown in (
        (WEEDS, WALK_WORDINGS, scene.paving),
        (MILDEW, WALL_WORDINGS, scene.siding),
        (MAILBOX, MAILBOX_WORDINGS, scene.mailbox),
    ):
        rule = rules.get(kind)
        if rule is None:
            continue
        conditions = wordings.get(rule.text)
        if conditions is None:
            return None
        if shown in conditions:
            broken.append(kind)

    return tuple(broken)


def unsettled(
    scene: Scene, rules: Mapping[str, InForce], walked_on: Day
) -> tuple[str, ...]:
    """The kinds the world's texts do not settle for a scene that `breaches`
    answers, in the order of the kinds: a reply that names one of them is as
    right as one that does not. Empty for every scene but one, and for a
    scene `breaches` gives no answer for.

    It names the lawn, for weeds in the paving beside a kept lawn, where a
    lawn rule is in force. Each of the three wordings of the section a lawn
    rule cites lays the landscaping of a lot on the owner, and none says
    whether a walk or a driveway is landscaping:

    - the first adds that the duty covers lawns, plants and trees on the lot
      itself, and names no paving;
    - the second speaks of the grounds that belong to a single home, kept to
      the standard the Board sets, and does not say whether a paved surface
      is grounds;
    - the third adds that dead plants are removed and replaced, and says
      nothing of a plant that grows where none was set.

    An overgrown lawn is settled, with weeds in the paving or without: it
    breaks a lawn rule in force, and `breaches` names the lawn. So is an
    overgrown lawn beside clear paving under the standards, which speak of
    paving alone: `breaches` names the lawn and not weeds.
    """
    if breaches(scene, rules, walked_on) is None:
        return ()
    if LAWN in rules and scene.paving == WEEDS_IN_PAVING and scene.lawn != OVERGROWN:
        return (LAWN,)
    return ()
