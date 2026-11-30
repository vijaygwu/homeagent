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

It is part of the synthetic world's code and keeps its rules: no draw, no
set and no clock. It reads no file and no database.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol

from inspections.kinds import LAWN, TRASH_CONTAINERS, VEHICLES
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

# The condition of a lawn that breaks a lawn rule in force, whatever its
# wording.
OVERGROWN = "overgrown"
NO_CONTAINERS = "none"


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

    return tuple(broken)
