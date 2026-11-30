"""record_packet_given: record that a version of a board packet was given
to the board: the day, the way and to whom, as a person states them.

The product gives nothing to anyone: the record is that person's word. A
row is never changed: a wrong one is put right by recording the right one
after it, which then stands. The packet is read and not changed."""

from typing import Literal
from uuid import UUID

from django.db import models
from pydantic import BaseModel

from actions.actor import CommandContext
from actions.registry import (
    ADMIN_MANAGER_ACCOUNTANT,
    Command,
    CommandError,
    CommandPayload,
    IsoDate,
    Text,
    register,
)
from packets.models import BoardPacket
from signoffs.commands import recording_staff_id, utc_day
from signoffs.models import PacketDelivery

# The four ways of `signoffs.models.GIVEN_METHODS`, which a test holds this
# to.
GivenMethod = Literal["email", "meeting", "portal", "paper"]


class RecordPacketGivenPayload(CommandPayload):
    board_packet_id: UUID
    # The day it was given. Any day from the day the packet was made on: a
    # day in the future is accepted, as the ledger's commands accept one.
    given_on: IsoDate
    method: GivenMethod
    # To whom, as a person types it: 1 to 200 characters.
    given_to: Text


class RecordPacketGivenResult(BaseModel):
    delivery_id: UUID


def association_of_packet(board_packet_id: UUID) -> UUID:
    """The association a board packet belongs to."""
    association_id: UUID = BoardPacket.objects.values_list(
        "association_id", flat=True
    ).get(pk=board_packet_id)
    return association_id


@register
class RecordPacketGiven(Command):
    name = "record_packet_given"
    Payload = RecordPacketGivenPayload
    Result = RecordPacketGivenResult
    permission_roles = ADMIN_MANAGER_ACCOUNTANT
    # What a board was given is what a person says they gave. An agent may
    # propose a record and nothing more, whatever level is set.
    agent_may_execute = False

    @staticmethod
    def references(
        payload: RecordPacketGivenPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(BoardPacket, payload.board_packet_id)]

    @staticmethod
    def association_of(payload: RecordPacketGivenPayload) -> UUID | None:
        return association_of_packet(payload.board_packet_id)

    @staticmethod
    def handle(
        payload: RecordPacketGivenPayload, ctx: CommandContext
    ) -> RecordPacketGivenResult:
        # Only a person records: the system actor is refused as not
        # allowed, before anything is read.
        recorder_id = recording_staff_id(ctx)
        # Any version may be named, the latest or an earlier one. A day
        # before the packet was made is refused: the day it was made is the
        # UTC day of the time its row holds, and no clock is read.
        made_at = BoardPacket.objects.values_list("created_at", flat=True).get(
            pk=payload.board_packet_id
        )
        if payload.given_on < utc_day(made_at):
            raise CommandError("given_before_made")
        # One row, with the caller as the one who recorded it. Nothing is
        # locked: a later row is a new row.
        row = PacketDelivery.objects.create(
            company_id=ctx.company_id,
            packet_id=payload.board_packet_id,
            given_on=payload.given_on,
            method=payload.method,
            given_to=payload.given_to,
            recorded_by_id=recorder_id,
        )
        return RecordPacketGivenResult(delivery_id=row.id)
