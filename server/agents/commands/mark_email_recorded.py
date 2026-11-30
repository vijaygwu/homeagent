"""mark_email_recorded: record that a person recorded an email's bill by
hand, and which bill (docs/specs/i2-a-next-step-in-the-inbox.md).

The bill itself is the ledger's own command, `record_vendor_invoice`, sent
before this one under the email's key. This command takes no bill from a
page: it names the bill that stands under that key, by the one reading of
`agents/handling.py`, and refuses when none does. It asks nothing of the
email's status, so that a bill a person recorded can always be named by its
email. It posts nothing and reads no record of a vendor.

Only a person carries it out: an agent may propose it and no more,
whatever level is set, and the system actor is refused.
"""

from uuid import UUID

from django.db import models
from pydantic import BaseModel

from actions.actor import CommandContext
from actions.registry import (
    ADMIN_MANAGER_ACCOUNTANT,
    Command,
    CommandError,
    CommandPayload,
    register,
)
from agents import handling
from agents.models import EmailHandling, InboundEmail
from ledger.models import VendorBill


class MarkEmailRecordedPayload(CommandPayload):
    email_id: UUID


class MarkEmailRecordedResult(BaseModel):
    handling_id: UUID
    bill_id: UUID


@register
class MarkEmailRecorded(Command):
    name = "mark_email_recorded"
    Payload = MarkEmailRecordedPayload
    Result = MarkEmailRecordedResult
    permission_roles = ADMIN_MANAGER_ACCOUNTANT
    # What a person did with an email is a person's to say. An agent may
    # propose it and nothing more, whatever level is set.
    agent_may_execute = False

    @staticmethod
    def references(
        payload: MarkEmailRecordedPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(InboundEmail, payload.email_id)]

    @staticmethod
    def association_of(payload: MarkEmailRecordedPayload) -> UUID | None:
        """The association of the bill under the email's key, read from the
        bill's row; none where no bill stands there."""
        bill_id = handling.bills_under_keys([payload.email_id]).get(payload.email_id)
        if bill_id is None:
            return None
        association_id: UUID | None = (
            VendorBill.objects.filter(pk=bill_id)
            .values_list("association_id", flat=True)
            .first()
        )
        return association_id

    @staticmethod
    def handle(
        payload: MarkEmailRecordedPayload, ctx: CommandContext
    ) -> MarkEmailRecordedResult:
        staff_id = handling.person(ctx)
        # An email is finished once. Two calls for one email that overlap
        # are stopped by the unique key, and the second ends `duplicate`.
        if EmailHandling.objects.filter(email_id=payload.email_id).exists():
            raise CommandError("already_finished")
        # The bill is the one under the email's key and no other: nothing
        # of the payload names it.
        bill_id = handling.bills_under_keys([payload.email_id]).get(payload.email_id)
        if bill_id is None:
            raise CommandError("no_bill")
        row = EmailHandling.objects.create(
            company_id=ctx.company_id,
            email_id=payload.email_id,
            kind="recorded_by_hand",
            bill_id=bill_id,
            staff_user_id=staff_id,
        )
        return MarkEmailRecordedResult(handling_id=row.id, bill_id=bill_id)
