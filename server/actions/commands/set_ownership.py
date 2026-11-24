"""set_ownership: replace a unit's owners from a date on."""

import datetime
from typing import Annotated
from uuid import UUID

from django.db import models
from django.db.models import Max
from pydantic import AfterValidator, BaseModel, Field

from actions.actor import CommandContext
from actions.registry import (
    ADMIN_MANAGER,
    Command,
    CommandError,
    CommandPayload,
    IsoDate,
    register,
    unique_ids,
)
from tenancy.models import Ownership, Person, Residency, Unit


class SetOwnershipPayload(CommandPayload):
    unit_id: UUID
    person_ids: Annotated[
        list[UUID], Field(min_length=1, max_length=4), AfterValidator(unique_ids)
    ]
    start_date: IsoDate


class SetOwnershipResult(BaseModel):
    ownership_ids: list[UUID]


def association_of_unit(unit_id: UUID) -> UUID:
    """The association a unit belongs to."""
    association_id: UUID = Unit.objects.values_list("association_id", flat=True).get(
        pk=unit_id
    )
    return association_id


def replace_occupants(
    model: type[Ownership] | type[Residency],
    unit_id: UUID,
    person_ids: list[UUID],
    start_date: datetime.date,
    company_id: UUID,
) -> list[UUID]:
    """End a unit's open rows at `start_date` and open one row per person.

    Shared by set_ownership and set_residency. The unit row is locked, so two
    calls for one unit run one after the other, and the new start must be
    after everything already recorded, so a unit's rows never overlap.
    """
    Unit.objects.select_for_update().get(pk=unit_id)
    rows = model._default_manager.filter(unit_id=unit_id)
    latest = rows.aggregate(start=Max("start_date"), end=Max("end_date"))
    if (latest["start"] is not None and start_date <= latest["start"]) or (
        latest["end"] is not None and start_date < latest["end"]
    ):
        raise CommandError("start_not_after_current")
    rows.filter(end_date__isnull=True).update(end_date=start_date)
    return [
        model._default_manager.create(
            company_id=company_id,
            unit_id=unit_id,
            person_id=person_id,
            start_date=start_date,
        ).id
        for person_id in person_ids
    ]


@register
class SetOwnership(Command):
    name = "set_ownership"
    Payload = SetOwnershipPayload
    Result = SetOwnershipResult
    permission_roles = ADMIN_MANAGER

    @staticmethod
    def references(
        payload: SetOwnershipPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [
            (Unit, payload.unit_id),
            *((Person, person_id) for person_id in payload.person_ids),
        ]

    @staticmethod
    def association_of(payload: SetOwnershipPayload) -> UUID | None:
        return association_of_unit(payload.unit_id)

    @staticmethod
    def handle(payload: SetOwnershipPayload, ctx: CommandContext) -> SetOwnershipResult:
        return SetOwnershipResult(
            ownership_ids=replace_occupants(
                Ownership,
                payload.unit_id,
                payload.person_ids,
                payload.start_date,
                ctx.company_id,
            )
        )
