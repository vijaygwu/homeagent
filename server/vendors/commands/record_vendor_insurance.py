"""record_vendor_insurance: record a certificate of insurance of a vendor.

A certificate is recorded once and never changed: a newer certificate of
the same kind of cover is another row, and the row recorded last stands."""

from typing import Annotated, Literal
from uuid import UUID

from django.db import models
from pydantic import BaseModel, Field

from actions.actor import CommandContext
from actions.registry import (
    ADMIN_MANAGER_ACCOUNTANT,
    Command,
    CommandPayload,
    IsoDate,
    Text,
    register,
)
from tenancy.models import Vendor
from vendors.models import (
    MAX_NUMBER_LENGTH,
    NUMBER_PATTERN,
    VendorInsuranceCertificate,
)

InsuranceKind = Literal["general_liability", "workers_compensation"]
# 1 to 40 characters: ASCII letters and digits, and after the first also a
# space, a dot, a slash and a hyphen.
PolicyNumber = Annotated[
    str, Field(min_length=1, max_length=MAX_NUMBER_LENGTH, pattern=NUMBER_PATTERN)
]


class RecordVendorInsurancePayload(CommandPayload):
    vendor_id: UUID
    kind: InsuranceKind
    carrier: Text
    policy_number: PolicyNumber
    # The last day of the cover.
    expires_on: IsoDate


class RecordVendorInsuranceResult(BaseModel):
    certificate_id: UUID


@register
class RecordVendorInsurance(Command):
    name = "record_vendor_insurance"
    Payload = RecordVendorInsurancePayload
    Result = RecordVendorInsuranceResult
    permission_roles = ADMIN_MANAGER_ACCOUNTANT
    # What is on file for a vendor is what a person has seen. An agent may
    # propose a record and nothing more, whatever level is set.
    agent_may_execute = False

    @staticmethod
    def references(
        payload: RecordVendorInsurancePayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(Vendor, payload.vendor_id)]

    @staticmethod
    def handle(
        payload: RecordVendorInsurancePayload, ctx: CommandContext
    ) -> RecordVendorInsuranceResult:
        # One row, with the caller as the one who recorded it. Nothing is
        # locked and nothing is refused here: a newer certificate is a new
        # row.
        certificate = VendorInsuranceCertificate.objects.create(
            company_id=ctx.company_id,
            vendor_id=payload.vendor_id,
            kind=payload.kind,
            carrier=payload.carrier,
            policy_number=payload.policy_number,
            expires_on=payload.expires_on,
            recorded_by_type=ctx.actor.type,
            recorded_by_id=ctx.actor.id,
        )
        return RecordVendorInsuranceResult(certificate_id=certificate.id)
