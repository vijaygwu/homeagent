"""record_insurance_certificate: record a vendor's certificate of insurance
with what stands on it (docs/specs/v3-insurance-required.md).

One certificate can hold both kinds of cover. Each cover is a row of
`vendor_insurance_certificate`, as `record_vendor_insurance` writes one,
and a row of `vendor_insurance_detail` with its first day, its amounts and
the names on it, all in one transaction.

What the paper says is recorded as it is: a total below the amount for each
occurrence is no reason to refuse it."""

from typing import Annotated, Self
from uuid import UUID

from django.db import models
from pydantic import BaseModel, Field, field_validator, model_validator
from pydantic_core import PydanticCustomError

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
from vendors.commands.record_vendor_insurance import InsuranceKind, PolicyNumber
from vendors.commands.set_liability_requirement import CoverCents
from vendors.models import (
    INSURANCE_KINDS,
    LIABILITY,
    MAX_ALSO_INSURED,
    VendorInsuranceCertificate,
    VendorInsuranceDetail,
)


class InsuranceCoverIn(CommandPayload):
    """One kind of cover of the certificate."""

    kind: InsuranceKind
    carrier: Text
    policy_number: PolicyNumber
    # The first and the last day of the cover.
    begins_on: IsoDate
    expires_on: IsoDate
    # Null where the certificate states none, and for workers'
    # compensation always.
    each_occurrence_cents: CoverCents | None
    total_cents: CoverCents | None

    @model_validator(mode="after")
    def _the_cover_holds_together(self) -> Self:
        if self.kind != LIABILITY and (
            self.each_occurrence_cents is not None or self.total_cents is not None
        ):
            raise PydanticCustomError(
                "amount_not_of_kind", "only general liability has amounts here"
            )
        if self.begins_on > self.expires_on:
            raise PydanticCustomError(
                "begins_after_it_ends", "the first day is not after the last"
            )
        return self


class RecordInsuranceCertificatePayload(CommandPayload):
    vendor_id: UUID
    # The name the certificate gives the insured, and who else it names as
    # insured, as written.
    insured_name: Text
    also_insured: Annotated[list[Text], Field(max_length=MAX_ALSO_INSURED)]
    covers: Annotated[
        list[InsuranceCoverIn], Field(min_length=1, max_length=len(INSURANCE_KINDS))
    ]

    @field_validator("covers")
    @classmethod
    def _one_of_a_kind(cls, value: list[InsuranceCoverIn]) -> list[InsuranceCoverIn]:
        if len({cover.kind for cover in value}) != len(value):
            raise PydanticCustomError("repeated_kind", "must not repeat a kind")
        return value


class RecordInsuranceCertificateResult(BaseModel):
    # In the order of the payload's covers.
    certificate_ids: list[UUID]


@register
class RecordInsuranceCertificate(Command):
    name = "record_insurance_certificate"
    Payload = RecordInsuranceCertificatePayload
    Result = RecordInsuranceCertificateResult
    permission_roles = ADMIN_MANAGER_ACCOUNTANT
    # What is on file for a vendor is what a person has seen. An agent may
    # propose a record and nothing more, whatever level is set.
    agent_may_execute = False

    @staticmethod
    def references(
        payload: RecordInsuranceCertificatePayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(Vendor, payload.vendor_id)]

    @staticmethod
    def handle(
        payload: RecordInsuranceCertificatePayload, ctx: CommandContext
    ) -> RecordInsuranceCertificateResult:
        # Nothing is locked and nothing is refused here: a newer
        # certificate is new rows. The rows go together, since the action
        # layer runs a handler in one transaction.
        certificate_ids = []
        for cover in payload.covers:
            certificate = VendorInsuranceCertificate.objects.create(
                company_id=ctx.company_id,
                vendor_id=payload.vendor_id,
                kind=cover.kind,
                carrier=cover.carrier,
                policy_number=cover.policy_number,
                expires_on=cover.expires_on,
                recorded_by_type=ctx.actor.type,
                recorded_by_id=ctx.actor.id,
            )
            VendorInsuranceDetail.objects.create(
                company_id=ctx.company_id,
                certificate_id=certificate.id,
                begins_on=cover.begins_on,
                each_occurrence_cents=cover.each_occurrence_cents,
                total_cents=cover.total_cents,
                insured_name=payload.insured_name,
                also_insured=payload.also_insured,
                recorded_by_type=ctx.actor.type,
                recorded_by_id=ctx.actor.id,
            )
            certificate_ids.append(certificate.id)
        return RecordInsuranceCertificateResult(certificate_ids=certificate_ids)
