"""manage.py seed_packet_signoffs: record that the first board packet of
one closed month of a loaded world was given to the board, and that the
board's review of it was ratified
(docs/specs/r1-who-checked-and-what-was-sent.md). For the demo a hosted
copy shows; it calls no model, reads no clock and sends nothing to anyone.

A record is a person's word. The command runs `record_packet_given` and
`record_packet_ratified` through the action layer as the staff member the
world's `staff_assignments` gives the association, as `manage.py
make_packet` makes the packet, and never as the system actor, which both
commands refuse.

The packet is version 1 of the month: the one the demo's own step made.
The day of both records is the UTC day that packet was made, read from its
row. It is a step of `world.demo.DEMO_STEPS`, so a release runs it on a
database that people have used: where the packet has a delivery, the
demo's own or a visitor's, nothing is sent for that record, and the same
holds for a ratification. So a second run sends nothing, and a visitor's
row is left standing with none of the demo's beside it. Where a visitor
has made a later version of the packet, the records are still version
1's.
"""

import datetime
import re
from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from actions.execute import execute
from packets.management.commands.make_packet import assigned_staff_key, staff_actor
from packets.models import BoardPacket
from signoffs.models import PacketDelivery, PacketRatification
from tenancy.context import set_company
from world.replay import ReplayError, idempotency_key, month_span, read_target

GIVEN = "record_packet_given"
RATIFIED = "record_packet_ratified"
# How the demo's packet was given, and to whom: made up, for the demo.
DEMO_METHOD = "email"
DEMO_GIVEN_TO = "The board of directors"
# The version the records are of: the one the demo's own step made.
DEMO_VERSION = 1
# A period as the command line gives it: YYYY-MM, a year from 2000 to 2099.
_MONTH = re.compile(r"20[0-9]{2}-(0[1-9]|1[0-2])")


class SeedError(Exception):
    """The seed stopped, for a reason the caller prints in one line."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def seed_packet_signoffs(folder: Path, association_key: str, period: str) -> list[str]:
    """Record that version 1 of the packet of one association and one
    month was given to the board and that its review was ratified, each
    where the packet has no such record, as the staff member the world
    assigns the association. Returns one line for each of the two records.

    Raises ReplayError when a file is missing or does not parse, the
    association is not there or the world assigns it no staff member, and
    SeedError when the month has no packet or a call did not end
    `executed`."""
    target = read_target(folder, association_key)
    staff_key = assigned_staff_key(target)
    first_day, _ = month_span(period)
    lines: list[str] = []
    # A call that did not end `executed`: said after the transaction has
    # ended, so that its audit entry stays.
    failed: str | None = None
    with transaction.atomic():
        set_company(target.company_id)
        packet = (
            BoardPacket.objects.filter(
                association_id=target.association_id,
                period__first_day=first_day,
                version=DEMO_VERSION,
            )
            .values_list("id", "created_at")
            .first()
        )
        if packet is None:
            raise SeedError(
                f"{association_key} {period}: the month has no board packet, "
                "so nothing was recorded"
            )
        packet_id, made_at = packet
        # The UTC day the packet was made, read from its row: the day the
        # Board packets page shows under Made. No clock is read.
        made_on = made_at.astimezone(datetime.UTC).date().isoformat()
        actor = staff_actor(target, staff_key)
        records: tuple[tuple[str, bool, dict[str, Any]], ...] = (
            (
                GIVEN,
                PacketDelivery.objects.filter(packet_id=packet_id).exists(),
                {
                    "board_packet_id": str(packet_id),
                    "given_on": made_on,
                    "method": DEMO_METHOD,
                    "given_to": DEMO_GIVEN_TO,
                },
            ),
            (
                RATIFIED,
                PacketRatification.objects.filter(packet_id=packet_id).exists(),
                {"board_packet_id": str(packet_id), "ratified_on": made_on},
            ),
        )
        for command, recorded, payload in records:
            head = f"{association_key} {period}: {command}"
            if recorded:
                # The demo's own row or a visitor's: it stands, and nothing
                # is sent for this record.
                lines.append(f"{head}: a record is there, so nothing was sent")
                continue
            outcome = execute(
                command,
                payload,
                idempotency_key(target.world, command, f"{association_key}:{period}"),
                actor,
            )
            code = f" ({outcome.error_code})" if outcome.error_code else ""
            replayed = " (replayed)" if outcome.replayed else ""
            line = f"{head} ended {outcome.outcome}{code}{replayed}"
            if outcome.outcome != "executed":
                failed = line
                break
            lines.append(line)
    if failed is not None:
        raise SeedError(failed)
    return lines


class Command(BaseCommand):
    help = (
        "Record, for one association of the world in a folder and one "
        "closed month, written YYYY-MM, that version 1 of the month's board "
        "packet was given to the board, by email, to 'The board of "
        "directors', and that the board's review of it was ratified, each "
        "on the UTC day the packet was made, as the staff member the world "
        "assigns that association. Where the packet has a delivery, "
        "nothing is sent for it, and the same holds for a ratification: "
        "run again it sends nothing, and a visitor's record is left "
        "standing. Prints one line for each of the two records and exits "
        "0. Exits 1 with one line when the month has no packet, a call did "
        "not end executed, the association is not in the world or it has "
        "no assigned staff member."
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
            lines = seed_packet_signoffs(options["dir"], association, period)
        except (ReplayError, SeedError) as exc:
            raise CommandError(exc.reason) from exc
        for line in lines:
            self.stdout.write(line)
