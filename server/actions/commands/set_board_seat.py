"""set_board_seat: give a person a board title in an association."""

import datetime
from typing import Literal
from uuid import UUID

from django.db import models
from pydantic import BaseModel, ValidationInfo, field_validator
from pydantic_core import PydanticCustomError

from actions.actor import CommandContext
from actions.registry import (
    ADMIN_MANAGER,
    Command,
    CommandPayload,
    IsoDate,
    register,
)
from tenancy.models import Association, BoardSeat, Person


class SetBoardSeatPayload(CommandPayload):
    association_id: UUID
    person_id: UUID
    title: Literal["president", "vice_president", "treasurer", "secretary", "director"]
    start_date: IsoDate
    end_date: IsoDate | None = None

    @field_validator("end_date")
    @classmethod
    def _end_after_start(
        cls, value: datetime.date | None, info: ValidationInfo
    ) -> datetime.date | None:
        start = info.data.get("start_date")
        if value is not None and start is not None and value <= start:
            raise PydanticCustomError("end_not_after_start", "must be after start_date")
        return value


class SetBoardSeatResult(BaseModel):
    board_seat_id: UUID


@register
class SetBoardSeat(Command):
    name = "set_board_seat"
    Payload = SetBoardSeatPayload
    Result = SetBoardSeatResult
    permission_roles = ADMIN_MANAGER

    @staticmethod
    def references(
        payload: SetBoardSeatPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(Association, payload.association_id), (Person, payload.person_id)]

    @staticmethod
    def association_of(payload: SetBoardSeatPayload) -> UUID | None:
        return payload.association_id

    @staticmethod
    def handle(payload: SetBoardSeatPayload, ctx: CommandContext) -> SetBoardSeatResult:
        # A person has at most one open seat per association. If there is one
        # it is overwritten; a closed seat is history and is left alone.
        seat = (
            BoardSeat.objects.select_for_update()
            .filter(
                association_id=payload.association_id,
                person_id=payload.person_id,
                end_date__isnull=True,
            )
            .first()
        )
        if seat is None:
            seat = BoardSeat(
                company_id=ctx.company_id,
                association_id=payload.association_id,
                person_id=payload.person_id,
            )
        seat.title = payload.title
        seat.start_date = payload.start_date
        seat.end_date = payload.end_date
        seat.save()
        return SetBoardSeatResult(board_seat_id=seat.id)
