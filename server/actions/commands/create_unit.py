"""create_unit: add a unit to an association."""

from uuid import UUID

from django.db import models
from pydantic import BaseModel

from actions.actor import CommandContext
from actions.registry import ADMIN_MANAGER, Command, CommandPayload, Text, register
from tenancy.models import Association, Unit


class CreateUnitPayload(CommandPayload):
    association_id: UUID
    label: Text
    street: Text
    city: Text
    postal_code: Text


class CreateUnitResult(BaseModel):
    unit_id: UUID


@register
class CreateUnit(Command):
    name = "create_unit"
    Payload = CreateUnitPayload
    Result = CreateUnitResult
    permission_roles = ADMIN_MANAGER

    @staticmethod
    def references(payload: CreateUnitPayload) -> list[tuple[type[models.Model], UUID]]:
        return [(Association, payload.association_id)]

    @staticmethod
    def association_of(payload: CreateUnitPayload) -> UUID | None:
        return payload.association_id

    @staticmethod
    def handle(payload: CreateUnitPayload, ctx: CommandContext) -> CreateUnitResult:
        # A label already used in the association is reported as `duplicate`.
        unit = Unit.objects.create(
            company_id=ctx.company_id,
            association_id=payload.association_id,
            label=payload.label,
            street=payload.street,
            city=payload.city,
            postal_code=payload.postal_code,
        )
        return CreateUnitResult(unit_id=unit.id)
