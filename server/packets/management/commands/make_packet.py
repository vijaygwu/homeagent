"""manage.py make_packet: make the board packet of one closed month of one
association of a loaded world (docs/specs/h2-demo-year-and-packet.md).

A packet is made by a person. The command runs `make_board_packet` through
the action layer as the staff member the world's `staff_assignments` gives
the association, the way `manage.py replay_events` runs an approval or a
payment as the staff member its event names, and never as the system
actor.

The call's key is `world:<seed>:<scale>:make_board_packet:<association
key>:<period>`, and its payload and its actor are the same every time. So
a second run is a replay: it returns the stored result and makes no second
version. The key is fixed for good once a host has run it: another payload
or another actor under it would be refused.
"""

import re
from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import StaffUser
from actions.actor import Actor
from actions.execute import CommandOutcome, execute
from tenancy.context import set_company
from world.loader import ID_MAP_FILE
from world.replay import ReplayError, Target, idempotency_key, read_target

COMMAND = "make_board_packet"
# A period as the command line gives it: YYYY-MM, a year from 2000 to 2099.
_MONTH = re.compile(r"20[0-9]{2}-(0[1-9]|1[0-2])")


def assigned_staff_key(target: Target) -> str:
    """The key of the staff member world.json assigns the association: the
    first of its `staff_assignments` that names it. Raises ReplayError when
    none does."""
    for assignment in target.world.get("staff_assignments", []):
        if assignment.get("association") == target.association_key:
            return str(assignment["staff"])
    raise ReplayError(
        f"{target.association_key} has no assigned staff member in this world: "
        "a packet is made by a person, and no packet was made"
    )


def staff_actor(target: Target, key: str) -> Actor:
    """The actor of the staff member with that key in world.json. The
    company must be set. Raises ReplayError when the key is not in
    id-map.json, or names no staff member."""
    staff_id = target.id_map.get("staff", {}).get(key)
    if staff_id is None:
        raise ReplayError(f"the staff key {key} is not in {ID_MAP_FILE}")
    user = StaffUser.objects.filter(pk=staff_id).first()
    if user is None:
        raise ReplayError(f"{ID_MAP_FILE} gives {key} an id that is no staff member's")
    return Actor.for_staff(user)


def make_packet(folder: Path, association_key: str, period: str) -> CommandOutcome:
    """Run make_board_packet for one association of the world in `folder`
    and one month, with no note, as the staff member the world assigns the
    association. A call that has already succeeded is replayed and returns
    its stored result.

    Raises ReplayError when a file is missing or does not parse, the
    association is not there, or the world assigns it no staff member."""
    target = read_target(folder, association_key)
    staff_key = assigned_staff_key(target)
    with transaction.atomic():
        set_company(target.company_id)
        return execute(
            COMMAND,
            # The same payload every time: no note, written out as null.
            {"association_id": target.association_id, "period": period, "note": None},
            idempotency_key(target.world, COMMAND, f"{association_key}:{period}"),
            staff_actor(target, staff_key),
        )


class Command(BaseCommand):
    help = (
        "Run make_board_packet for one association of the world in a "
        "folder and one closed month, written YYYY-MM, with no note, as "
        "the staff member the world assigns that association. Prints one "
        "line that says how the call ended, with (replayed) when it had "
        "been made before, which makes no second version, and exits 0. "
        "Exits 1 with one line when the call did not end executed, the "
        "association is not in the world or it has no assigned staff "
        "member."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)
        parser.add_argument("--association", required=True)
        parser.add_argument("--period", required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        association, period = options["association"], options["period"]
        if not _MONTH.fullmatch(period):
            raise CommandError(f"{period!r} is not a month written YYYY-MM")
        try:
            outcome = make_packet(options["dir"], association, period)
        except ReplayError as exc:
            raise CommandError(exc.reason) from exc
        # One line, in the three forms `open_year` has: `ended executed`,
        # the same with ` (replayed)`, and for a refusal the outcome and
        # then its code, as in `ended rejected_invalid (period_open)`.
        code = f" ({outcome.error_code})" if outcome.error_code else ""
        replayed = " (replayed)" if outcome.replayed else ""
        line = (
            f"{association} {period}: {COMMAND} ended {outcome.outcome}{code}{replayed}"
        )
        if outcome.outcome != "executed":
            # Exit 1, with that one line as the error.
            raise CommandError(line)
        self.stdout.write(line)
