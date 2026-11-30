"""start_inspection_round: record one walk of an association on one day.

An association has one round for a day. No clock is read: a day in the
future is not refused."""

from uuid import UUID

from django.db import models
from pydantic import BaseModel

from actions.actor import CommandContext
from actions.registry import (
    ADMIN_MANAGER,
    Command,
    CommandError,
    CommandPayload,
    IsoDate,
    register,
)
from inspections.models import InspectionRound
from tenancy.models import Association


class StartInspectionRoundPayload(CommandPayload):
    association_id: UUID
    # The day the association was walked.
    walked_on: IsoDate


class StartInspectionRoundResult(BaseModel):
    round_id: UUID


@register
class StartInspectionRound(Command):
    name = "start_inspection_round"
    Payload = StartInspectionRoundPayload
    Result = StartInspectionRoundResult
    permission_roles = ADMIN_MANAGER
    # A person walks a community. An agent may propose a round and nothing
    # more, whatever level is set.
    agent_may_execute = False

    @staticmethod
    def references(
        payload: StartInspectionRoundPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(Association, payload.association_id)]

    @staticmethod
    def association_of(payload: StartInspectionRoundPayload) -> UUID | None:
        return payload.association_id

    @staticmethod
    def handle(
        payload: StartInspectionRoundPayload, ctx: CommandContext
    ) -> StartInspectionRoundResult:
        if InspectionRound.objects.filter(
            association_id=payload.association_id, walked_on=payload.walked_on
        ).exists():
            raise CommandError("round_exists")
        # Two calls at once for one day: the second meets the unique key,
        # and ends `duplicate`.
        started = InspectionRound.objects.create(
            company_id=ctx.company_id,
            association_id=payload.association_id,
            walked_on=payload.walked_on,
            started_by_type=ctx.actor.type,
            started_by_id=ctx.actor.id,
        )
        return StartInspectionRoundResult(round_id=started.id)
