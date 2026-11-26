"""approve_vendor_bill: approve a vendor's bill for payment. It posts
nothing, so a bill may be approved whatever the state of its month."""

import datetime
from uuid import UUID

from django.db import connection, models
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
from ledger.models import VendorBill, VendorBillApproval
from tenancy.models import Association


class ApproveVendorBillPayload(CommandPayload):
    bill_id: UUID
    # The day the approval counts from. Left out or null, it is the
    # database's current date.
    approved_on: IsoDate | None = None


class ApproveVendorBillResult(BaseModel):
    approval_id: UUID
    approved_on: datetime.date


def association_of_bill(bill_id: UUID) -> UUID:
    """The association a bill belongs to."""
    association_id: UUID = VendorBill.objects.values_list(
        "association_id", flat=True
    ).get(pk=bill_id)
    return association_id


def database_date() -> datetime.date:
    """The database's current date, in the connection's time zone, which is
    UTC. No clock of the server is read."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT CURRENT_DATE")
        today: datetime.date = cursor.fetchone()[0]
    return today


@register
class ApproveVendorBill(Command):
    name = "approve_vendor_bill"
    Payload = ApproveVendorBillPayload
    Result = ApproveVendorBillResult
    permission_roles = ADMIN_MANAGER_ACCOUNTANT

    @staticmethod
    def references(
        payload: ApproveVendorBillPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(VendorBill, payload.bill_id)]

    @staticmethod
    def association_of(payload: ApproveVendorBillPayload) -> UUID | None:
        return association_of_bill(payload.bill_id)

    @staticmethod
    def handle(
        payload: ApproveVendorBillPayload, ctx: CommandContext
    ) -> ApproveVendorBillResult:
        bill = VendorBill.objects.get(pk=payload.bill_id)
        # A bill's row cannot be locked: the app role has no UPDATE on it.
        # The association row is locked instead, so of two approvals of one
        # bill the second waits here and then finds the first. The no-key
        # kind does not block an insert that references the association.
        Association.objects.select_for_update(no_key=True).get(pk=bill.association_id)
        if VendorBillApproval.objects.filter(bill_id=bill.id).exists():
            raise CommandError("already_approved")
        approved_on = payload.approved_on or database_date()
        if approved_on < bill.invoice_date:
            raise CommandError("approved_before_invoice")
        approval = VendorBillApproval.objects.create(
            company_id=ctx.company_id,
            association_id=bill.association_id,
            bill=bill,
            approved_on=approved_on,
            approved_by_type=ctx.actor.type,
            approved_by_id=ctx.actor.id,
        )
        return ApproveVendorBillResult(approval_id=approval.id, approved_on=approved_on)
