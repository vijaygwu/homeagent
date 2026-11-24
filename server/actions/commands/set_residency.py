"""set_residency: replace a unit's residents from a date on."""

from typing import Annotated
from uuid import UUID

from django.db import models
from pydantic import AfterValidator, BaseModel, Field

from actions.actor import CommandContext
from actions.commands.set_ownership import association_of_unit, replace_occupants
from actions.registry import (
    ADMIN_MANAGER,
    Command,
    CommandPayload,
    IsoDate,
    register,
    unique_ids,
)
from tenancy.models import Person, Residency, Unit


class SetResidencyPayload(CommandPayload):
    unit_id: UUID
    # Empty is allowed: it ends the open rows and leaves the unit vacant.
    person_ids: Annotated[list[UUID], Field(max_length=8), AfterValidator(unique_ids)]
    start_date: IsoDate


class SetResidencyResult(BaseModel):
    residency_ids: list[UUID]


@register
class SetResidency(Command):
    name = "set_residency"
    Payload = SetResidencyPayload
    Result = SetResidencyResult
    permission_roles = ADMIN_MANAGER

    @staticmethod
    def references(
        payload: SetResidencyPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [
            (Unit, payload.unit_id),
            *((Person, person_id) for person_id in payload.person_ids),
        ]

    @staticmethod
    def association_of(payload: SetResidencyPayload) -> UUID | None:
        return association_of_unit(payload.unit_id)

    @staticmethod
    def handle(payload: SetResidencyPayload, ctx: CommandContext) -> SetResidencyResult:
        return SetResidencyResult(
            residency_ids=replace_occupants(
                Residency,
                payload.unit_id,
                payload.person_ids,
                payload.start_date,
                ctx.company_id,
            )
        )
