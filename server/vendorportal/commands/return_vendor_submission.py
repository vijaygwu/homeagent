"""return_vendor_submission: give an invoice a vendor sent back to it, with
a reason the vendor reads (docs/specs/m3-6-a-vendor-sends-an-invoice.md).

Only a person returns one: an agent may propose it and no more, whatever
level is set, and the system actor is refused. Nothing is sent to anyone:
the reason is stored, and the vendor's page shows it.
"""

from typing import Annotated
from uuid import UUID

from django.db import models
from pydantic import BaseModel, Field

from actions.actor import CommandContext
from actions.registry import (
    ADMIN_MANAGER_ACCOUNTANT,
    Command,
    CommandError,
    CommandPayload,
    register,
)
from vendorportal.commands import lock_login, staff_member_id
from vendorportal.models import (
    MAX_REASON_LENGTH,
    VendorSubmission,
    VendorSubmissionReturn,
)
from vendorportal.submissions import bills_of, returns_of, submission_status

ReturnReason = Annotated[str, Field(min_length=1, max_length=MAX_REASON_LENGTH)]


class ReturnVendorSubmissionPayload(CommandPayload):
    submission_id: UUID
    reason: ReturnReason


class ReturnVendorSubmissionResult(BaseModel):
    return_id: UUID


@register
class ReturnVendorSubmission(Command):
    name = "return_vendor_submission"
    Payload = ReturnVendorSubmissionPayload
    Result = ReturnVendorSubmissionResult
    permission_roles = ADMIN_MANAGER_ACCOUNTANT
    agent_may_execute = False

    @staticmethod
    def references(
        payload: ReturnVendorSubmissionPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(VendorSubmission, payload.submission_id)]

    @staticmethod
    def association_of(payload: ReturnVendorSubmissionPayload) -> UUID | None:
        # None for a submission whose association the vendor typed.
        return VendorSubmission.objects.values_list("association_id", flat=True).get(
            pk=payload.submission_id
        )

    @staticmethod
    def handle(
        payload: ReturnVendorSubmissionPayload, ctx: CommandContext
    ) -> ReturnVendorSubmissionResult:
        staff_id = staff_member_id(ctx)
        submission = VendorSubmission.objects.get(pk=payload.submission_id)
        lock_login(submission.login_id)
        status = submission_status(
            bills_of([submission]).get(submission.id),
            returns_of([submission]).get(submission.id),
        )
        if status == "recorded":
            raise CommandError("already_on_record")
        if status == "returned":
            raise CommandError("already_returned")
        row = VendorSubmissionReturn.objects.create(
            company_id=ctx.company_id,
            submission_id=submission.id,
            reason=payload.reason,
            staff_user_id=staff_id,
        )
        return ReturnVendorSubmissionResult(return_id=row.id)
