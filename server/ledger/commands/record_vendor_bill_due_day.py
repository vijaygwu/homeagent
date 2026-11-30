"""record_vendor_bill_due_day: give a vendor's bill a due day
(docs/specs/w1-when-it-is-due.md). It posts nothing and changes no bill:
the day is a row of its own, and of several rows of one bill the one
recorded last stands (`ledger/due.py`). So a bill in any state may be given
a due day, also one in a closed month."""

from uuid import UUID

from django.db import models
from pydantic import BaseModel

from actions.actor import CommandContext
from actions.registry import (
    ADMIN_MANAGER_ACCOUNTANT,
    Command,
    CommandError,
    CommandPayload,
    IsoDate,
    register,
)
from ledger.commands.approve_vendor_bill import association_of_bill
from ledger.models import VendorBill, VendorBillDueDay


class RecordVendorBillDueDayPayload(CommandPayload):
    bill_id: UUID
    # The day the bill is due. Not before the bill's invoice day.
    due_date: IsoDate


class RecordVendorBillDueDayResult(BaseModel):
    due_day_id: UUID


@register
class RecordVendorBillDueDay(Command):
    name = "record_vendor_bill_due_day"
    Payload = RecordVendorBillDueDayPayload
    Result = RecordVendorBillDueDayResult
    # The roles that record an invoice.
    permission_roles = ADMIN_MANAGER_ACCOUNTANT

    @staticmethod
    def references(
        payload: RecordVendorBillDueDayPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(VendorBill, payload.bill_id)]

    @staticmethod
    def association_of(payload: RecordVendorBillDueDayPayload) -> UUID | None:
        return association_of_bill(payload.bill_id)

    @staticmethod
    def handle(
        payload: RecordVendorBillDueDayPayload, ctx: CommandContext
    ) -> RecordVendorBillDueDayResult:
        # No lock is taken and nothing is posted: a second day for the
        # same bill is a second row, and the later one stands.
        bill = VendorBill.objects.get(pk=payload.bill_id)
        if payload.due_date < bill.invoice_date:
            raise CommandError("due_before_invoice")
        row = VendorBillDueDay.objects.create(
            company_id=ctx.company_id,
            association_id=bill.association_id,
            bill=bill,
            due_date=payload.due_date,
            recorded_by_type=ctx.actor.type,
            recorded_by_id=ctx.actor.id,
        )
        return RecordVendorBillDueDayResult(due_day_id=row.id)
