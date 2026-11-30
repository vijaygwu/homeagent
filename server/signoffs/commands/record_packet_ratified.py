"""record_packet_ratified: record that the board's review of a version of
a board packet was ratified, on the day of the meeting a person states.

The record is that person's word. A row is never changed: a wrong one is
put right by recording the right one after it, which then stands. The
packet is read and not changed."""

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
    register,
)
from packets.models import BoardPacket
from signoffs.commands import recording_staff_id, utc_day
from signoffs.commands.record_packet_given import association_of_packet
from signoffs.models import PacketRatification


class RecordPacketRatifiedPayload(CommandPayload):
    board_packet_id: UUID
    # The day of the meeting. Any day from the day the packet was made on:
    # a day in the future is accepted, as the ledger's commands accept one.
    ratified_on: IsoDate


class RecordPacketRatifiedResult(BaseModel):
    ratification_id: UUID


@register
class RecordPacketRatified(Command):
    name = "record_packet_ratified"
    Payload = RecordPacketRatifiedPayload
    Result = RecordPacketRatifiedResult
    permission_roles = ADMIN_MANAGER_ACCOUNTANT
    # What a board ratified is what a person says it did. An agent may
    # propose a record and nothing more, whatever level is set.
    agent_may_execute = False

    @staticmethod
    def references(
        payload: RecordPacketRatifiedPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(BoardPacket, payload.board_packet_id)]

    @staticmethod
    def association_of(payload: RecordPacketRatifiedPayload) -> UUID | None:
        return association_of_packet(payload.board_packet_id)

    @staticmethod
    def handle(
        payload: RecordPacketRatifiedPayload, ctx: CommandContext
    ) -> RecordPacketRatifiedResult:
        # Only a person records: the system actor is refused as not
        # allowed, before anything is read.
        recorder_id = recording_staff_id(ctx)
        # Any version may be named. A day before the packet was made is
        # refused: the day it was made is the UTC day of the time its row
        # holds, and no clock is read. The day is not held against the day
        # the packet was given: this command does not read that table.
        made_at = BoardPacket.objects.values_list("created_at", flat=True).get(
            pk=payload.board_packet_id
        )
        if payload.ratified_on < utc_day(made_at):
            raise CommandError("ratified_before_made")
        # One row, with the caller as the one who recorded it. Nothing is
        # locked: a later row is a new row.
        row = PacketRatification.objects.create(
            company_id=ctx.company_id,
            packet_id=payload.board_packet_id,
            ratified_on=payload.ratified_on,
            recorded_by_id=recorder_id,
        )
        return RecordPacketRatifiedResult(ratification_id=row.id)
