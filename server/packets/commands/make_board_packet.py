"""make_board_packet: make the board packet of a closed month, with a note,
and save it as it is made. Making the same month again adds a version. The
command posts nothing and changes nothing in the books."""

import datetime
from typing import Annotated, Any
from uuid import UUID

from django.db import models
from django.db.models import Max
from pydantic import BaseModel, Field

from actions.actor import CommandContext
from actions.registry import (
    ADMIN_MANAGER_ACCOUNTANT,
    Command,
    CommandError,
    CommandPayload,
    register,
)
from ledger.models import Fund, Period
from ledger.types import Month
from packets.content import build_content
from packets.models import CONTENT_VERSION, MAX_NOTE_LENGTH, BoardPacket
from tenancy.models import Association


class MakeBoardPacketPayload(CommandPayload):
    association_id: UUID
    period: Month
    # Plain text. Like every payload string it is stripped of surrounding
    # white space first, and what is left must hold a character: line breaks
    # and spaces inside it are kept. Left out or null when there is none.
    note: Annotated[str, Field(min_length=1, max_length=MAX_NOTE_LENGTH)] | None = None


class MakeBoardPacketResult(BaseModel):
    # The content is not here: a command's result is stored a second time,
    # and the packet is read through its own endpoint.
    board_packet_id: UUID
    version: int


def first_day_of(period: str) -> datetime.date:
    """The first day of a Month, which is written YYYY-MM."""
    return datetime.date(int(period[:4]), int(period[5:]), 1)


@register
class MakeBoardPacket(Command):
    name = "make_board_packet"
    Payload = MakeBoardPacketPayload
    Result = MakeBoardPacketResult
    permission_roles = ADMIN_MANAGER_ACCOUNTANT
    # It moves no money and changes nothing in the books, so an agent may
    # carry it out at the level `auto`.

    @staticmethod
    def references(
        payload: MakeBoardPacketPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(Association, payload.association_id)]

    @staticmethod
    def association_of(payload: MakeBoardPacketPayload) -> UUID | None:
        return payload.association_id

    @staticmethod
    def handle(
        payload: MakeBoardPacketPayload, ctx: CommandContext
    ) -> MakeBoardPacketResult:
        association_id = payload.association_id
        # 1. Two calls for one association take turns: the second waits
        # here, then finds the first one's packet and takes the next
        # version. The lock is the no-key kind, so it does not block inserts
        # that reference the row.
        Association.objects.select_for_update(no_key=True).get(pk=association_id)
        # 2. No fund: the association has no ledger.
        if not Fund.objects.filter(association_id=association_id).exists():
            raise CommandError("not_set_up")
        # 3. The month is one the ledger has.
        period = Period.objects.filter(
            association_id=association_id, first_day=first_day_of(payload.period)
        ).first()
        if period is None:
            raise CommandError("no_period")
        # 4. A packet is made for a closed month only: its figures can then
        # never change.
        if period.status != "closed":
            raise CommandError("period_open")
        # 5. The figures themselves, as they stand now.
        content = build_content(association_id, period)
        # 6. The next version for that month, with the caller as its maker.
        latest = BoardPacket.objects.filter(
            association_id=association_id, period_id=period.id
        ).aggregate(latest=Max("version"))["latest"]
        packet = insert_packet(payload, ctx, period, (latest or 0) + 1, content)
        return MakeBoardPacketResult(board_packet_id=packet.id, version=packet.version)


def insert_packet(
    payload: MakeBoardPacketPayload,
    ctx: CommandContext,
    period: Period,
    version: int,
    content: dict[str, Any],
) -> BoardPacket:
    """Insert the packet of `period` under `version`, with the note as it
    was given and the caller as the one who made it."""
    return BoardPacket.objects.create(
        company_id=ctx.company_id,
        association_id=payload.association_id,
        period=period,
        version=version,
        note=payload.note,
        content_version=CONTENT_VERSION,
        content=content,
        made_by_type=ctx.actor.type,
        made_by_id=ctx.actor.id,
    )
