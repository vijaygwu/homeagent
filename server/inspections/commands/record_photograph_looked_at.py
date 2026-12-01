"""record_photograph_looked_at: a person's word that they looked at a
photograph and recorded what there was to record
(docs/specs/m4-7-2-photograph-reading.md).

A photograph is marked once, by a staff member and nothing else: a look
is a person's, and a reading that found nothing is never shown or counted
as one. It takes any photograph that is not withdrawn, whatever its
state, and a note of the person's own."""

from typing import Annotated
from uuid import UUID

from django.db import models
from pydantic import BaseModel, Field

from actions.actor import CommandContext
from actions.registry import (
    ADMIN_MANAGER,
    Command,
    CommandError,
    CommandPayload,
    register,
)
from inspections.commands import looking_staff_id
from inspections.models import (
    MAX_LOOK_NOTE_LENGTH,
    InspectionPhotograph,
    PhotographLook,
)
from inspections.rules import is_withdrawn
from ledger.owner import lock_unit


class RecordPhotographLookedAtPayload(CommandPayload):
    photograph_id: UUID
    # Whatever the person adds: nothing, or up to 300 characters.
    note: Annotated[str, Field(max_length=MAX_LOOK_NOTE_LENGTH)] = ""


class RecordPhotographLookedAtResult(BaseModel):
    look_id: UUID


@register
class RecordPhotographLookedAt(Command):
    name = "record_photograph_looked_at"
    Payload = RecordPhotographLookedAtPayload
    Result = RecordPhotographLookedAtResult
    permission_roles = ADMIN_MANAGER
    # A look is a person's word. An agent may propose one and nothing
    # more, whatever level is set.
    agent_may_execute = False

    @staticmethod
    def references(
        payload: RecordPhotographLookedAtPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(InspectionPhotograph, payload.photograph_id)]

    @staticmethod
    def association_of(payload: RecordPhotographLookedAtPayload) -> UUID | None:
        association_id: UUID = InspectionPhotograph.objects.values_list(
            "round__association_id", flat=True
        ).get(pk=payload.photograph_id)
        return association_id

    @staticmethod
    def handle(
        payload: RecordPhotographLookedAtPayload, ctx: CommandContext
    ) -> RecordPhotographLookedAtResult:
        staff_user_id = looking_staff_id(ctx)
        photograph = InspectionPhotograph.objects.get(pk=payload.photograph_id)
        # Under the home's lock, as the runner's write is: a look and a
        # reading of one photograph run one after the other.
        lock_unit(photograph.unit_id)
        if is_withdrawn(photograph.id):
            raise CommandError("withdrawn")
        if PhotographLook.objects.filter(photograph_id=photograph.id).exists():
            raise CommandError("already_looked_at")
        look = PhotographLook.objects.create(
            company_id=ctx.company_id,
            photograph_id=photograph.id,
            staff_user_id=staff_user_id,
            note=payload.note,
        )
        return RecordPhotographLookedAtResult(look_id=look.id)
