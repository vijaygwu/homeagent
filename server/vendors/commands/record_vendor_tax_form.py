"""record_vendor_tax_form: record that a vendor's tax form is on file, the
day it was received and the classification the vendor gave on it.

The payload has no text field, so no taxpayer number, and no part of one,
can be put into it. A form is recorded once and never changed: a newer form
is another row, and the row recorded last stands."""

from typing import Literal
from uuid import UUID

from django.db import models
from pydantic import BaseModel

from actions.actor import CommandContext
from actions.registry import (
    ADMIN_MANAGER_ACCOUNTANT,
    Command,
    CommandPayload,
    IsoDate,
    register,
)
from tenancy.models import Vendor
from vendors.models import VendorTaxForm

# The seven of `vendors/settings.py`, in its order. A test holds the two
# and the database's check to one list.
TaxClassification = Literal[
    "individual",
    "c_corporation",
    "s_corporation",
    "partnership",
    "trust_or_estate",
    "limited_liability_company",
    "other",
]


class RecordVendorTaxFormPayload(CommandPayload):
    vendor_id: UUID
    # The day the form was received.
    received_on: IsoDate
    tax_classification: TaxClassification


class RecordVendorTaxFormResult(BaseModel):
    tax_form_id: UUID


@register
class RecordVendorTaxForm(Command):
    name = "record_vendor_tax_form"
    Payload = RecordVendorTaxFormPayload
    Result = RecordVendorTaxFormResult
    permission_roles = ADMIN_MANAGER_ACCOUNTANT
    # What is on file for a vendor is what a person has seen. An agent may
    # propose a record and nothing more, whatever level is set.
    agent_may_execute = False

    @staticmethod
    def references(
        payload: RecordVendorTaxFormPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(Vendor, payload.vendor_id)]

    @staticmethod
    def handle(
        payload: RecordVendorTaxFormPayload, ctx: CommandContext
    ) -> RecordVendorTaxFormResult:
        # One row, with the caller as the one who recorded it. Nothing is
        # locked and nothing is refused here: a newer form is a new row.
        form = VendorTaxForm.objects.create(
            company_id=ctx.company_id,
            vendor_id=payload.vendor_id,
            received_on=payload.received_on,
            tax_classification=payload.tax_classification,
            recorded_by_type=ctx.actor.type,
            recorded_by_id=ctx.actor.id,
        )
        return RecordVendorTaxFormResult(tax_form_id=form.id)
