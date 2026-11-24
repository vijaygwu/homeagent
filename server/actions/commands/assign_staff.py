"""assign_staff: record, or stop recording, who looks after an association."""

from uuid import UUID

from django.db import models
from pydantic import BaseModel, StrictBool

from accounts.models import StaffUser
from actions.actor import CommandContext
from actions.registry import ADMIN, Command, CommandPayload, register
from tenancy.models import Association, StaffAssignment


class AssignStaffPayload(CommandPayload):
    association_id: UUID
    staff_user_id: UUID
    assigned: StrictBool


class AssignStaffResult(BaseModel):
    assigned: bool


@register
class AssignStaff(Command):
    name = "assign_staff"
    Payload = AssignStaffPayload
    Result = AssignStaffResult
    permission_roles = ADMIN

    @staticmethod
    def references(
        payload: AssignStaffPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [
            (Association, payload.association_id),
            (StaffUser, payload.staff_user_id),
        ]

    @staticmethod
    def association_of(payload: AssignStaffPayload) -> UUID | None:
        return payload.association_id

    @staticmethod
    def handle(payload: AssignStaffPayload, ctx: CommandContext) -> AssignStaffResult:
        # A call that matches the current state succeeds and changes nothing.
        pair = {
            "association_id": payload.association_id,
            "staff_user_id": payload.staff_user_id,
        }
        if payload.assigned:
            StaffAssignment.objects.get_or_create(
                **pair, defaults={"company_id": ctx.company_id}
            )
        else:
            StaffAssignment.objects.filter(**pair).delete()
        return AssignStaffResult(assigned=payload.assigned)
