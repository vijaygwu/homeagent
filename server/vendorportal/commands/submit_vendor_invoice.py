"""submit_vendor_invoice: store an invoice a vendor sent from its portal
(docs/specs/m3-6-a-vendor-sends-an-invoice.md, "The commands").

The system calls it, for the vendor's endpoint (`vendorportal/submitting.py`).
It is a control command and no staff role holds it, so neither an agent nor
a staff member can send in a vendor's name. What it stores is a claim and no
bill: it reads the ledger and writes nothing there.
"""

import datetime
from typing import Annotated, Self
from uuid import UUID

from django.db import connection, models
from pydantic import BaseModel, Field, model_validator
from pydantic_core import PydanticCustomError

from actions.actor import CommandContext
from actions.registry import (
    Command,
    CommandDenied,
    CommandError,
    CommandPayload,
    IsoDate,
    Text,
    register,
)
from ledger.models import VendorBill
from ledger.types import PositiveCents
from tenancy.models import Vendor
from vendorportal.commands import lock_login
from vendorportal.models import (
    MAX_NUMBER_LENGTH,
    SUBMISSIONS_A_DAY,
    VendorPortalUser,
    VendorSubmission,
)
from vendorportal.submissions import associations_of, submissions_not_finished

# Measured after the white space at the two ends is removed, which
# CommandPayload does for every string.
SubmittedNumber = Annotated[str, Field(min_length=1, max_length=MAX_NUMBER_LENGTH)]


class SubmitVendorInvoicePayload(CommandPayload):
    login_id: UUID
    # Exactly one of the two: a name the vendor chose from its list, or one
    # it typed.
    association_name: Text | None = None
    other_association: Text | None = None
    invoice_number: SubmittedNumber
    invoice_date: IsoDate
    amount_cents: PositiveCents
    description: Text

    @model_validator(mode="after")
    def one_association(self) -> Self:
        if (self.association_name is None) == (self.other_association is None):
            raise PydanticCustomError(
                "one_association", "must name one association, chosen or typed"
            )
        return self


class SubmitVendorInvoiceResult(BaseModel):
    submission_id: UUID


def _database_date() -> datetime.date:
    with connection.cursor() as cursor:
        cursor.execute("SELECT CURRENT_DATE")
        today: datetime.date = cursor.fetchone()[0]
    return today


@register
class SubmitVendorInvoice(Command):
    name = "submit_vendor_invoice"
    Payload = SubmitVendorInvoicePayload
    Result = SubmitVendorInvoiceResult
    # No staff role: only the system calls it.
    permission_roles = frozenset()
    agent_may_execute = False

    @staticmethod
    def references(
        payload: SubmitVendorInvoicePayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(VendorPortalUser, payload.login_id)]

    @staticmethod
    def handle(
        payload: SubmitVendorInvoicePayload, ctx: CommandContext
    ) -> SubmitVendorInvoiceResult:
        if ctx.actor.type != "system":
            raise CommandDenied
        login = lock_login(payload.login_id)
        if not login.is_active:
            raise CommandError("login_disabled")
        vendor = Vendor.objects.get(pk=login.vendor_id)
        if not vendor.is_active:
            raise CommandError("vendor_inactive")
        today = _database_date()
        # A vendor east of UTC may already be in the next day.
        if payload.invoice_date > today + datetime.timedelta(days=1):
            raise CommandError("date_in_the_future")
        association = None
        if payload.association_name is not None:
            association = (
                associations_of(vendor.id).filter(name=payload.association_name).first()
            )
            if association is None:
                raise CommandError("not_your_association")
        # By the vendor's bills alone: a number the staff corrected in a
        # bill is on no bill, and may be a real invoice's.
        if VendorBill.objects.filter(
            vendor_id=vendor.id, invoice_number=payload.invoice_number
        ).exists():
            raise CommandError("already_on_record")
        sent = VendorSubmission.objects.filter(vendor_id=vendor.id)
        if sent.filter(
            submissions_not_finished(), invoice_number=payload.invoice_number
        ).exists():
            raise CommandError("already_sent")
        if sent.filter(login_id=login.id, sent_on=today).count() >= SUBMISSIONS_A_DAY:
            raise CommandError("too_many_today")
        submission = VendorSubmission.objects.create(
            company_id=ctx.company_id,
            login_id=login.id,
            vendor_id=vendor.id,
            association_id=None if association is None else association.id,
            other_association=payload.other_association,
            invoice_number=payload.invoice_number,
            invoice_date=payload.invoice_date,
            amount_cents=payload.amount_cents,
            description=payload.description,
            sent_on=today,
        )
        return SubmitVendorInvoiceResult(submission_id=submission.id)
