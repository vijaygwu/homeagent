"""record_vendor_license: record a license of a vendor.

A license is recorded once and never changed: a newer row of the same
license number is another row, and the row recorded last stands."""

from typing import Annotated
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
from vendors.models import MAX_NUMBER_LENGTH, NUMBER_PATTERN, VendorLicense

# 1 to 40 characters: ASCII letters and digits, and after the first also a
# space, a dot, a slash and a hyphen.
LicenseNumber = Annotated[
    str, Field(min_length=1, max_length=MAX_NUMBER_LENGTH, pattern=NUMBER_PATTERN)
]


class RecordVendorLicensePayload(CommandPayload):
    vendor_id: UUID
    license_number: LicenseNumber
    issued_by: Text
    # The last day of the license.
    expires_on: IsoDate


class RecordVendorLicenseResult(BaseModel):
    license_id: UUID


@register
class RecordVendorLicense(Command):
    name = "record_vendor_license"
    Payload = RecordVendorLicensePayload
    Result = RecordVendorLicenseResult
    permission_roles = ADMIN_MANAGER_ACCOUNTANT
    # What is on file for a vendor is what a person has seen. An agent may
    # propose a record and nothing more, whatever level is set.
    agent_may_execute = False

    @staticmethod
    def references(
        payload: RecordVendorLicensePayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(Vendor, payload.vendor_id)]

    @staticmethod
    def handle(
        payload: RecordVendorLicensePayload, ctx: CommandContext
    ) -> RecordVendorLicenseResult:
        # One row, with the caller as the one who recorded it. Nothing is
        # locked and nothing is refused here: a newer row is a new row.
        row = VendorLicense.objects.create(
            company_id=ctx.company_id,
            vendor_id=payload.vendor_id,
            license_number=payload.license_number,
            issued_by=payload.issued_by,
            expires_on=payload.expires_on,
            recorded_by_type=ctx.actor.type,
            recorded_by_id=ctx.actor.id,
        )
        return RecordVendorLicenseResult(license_id=row.id)
