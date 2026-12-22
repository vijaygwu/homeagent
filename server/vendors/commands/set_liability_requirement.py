"""set_liability_requirement: say what general liability insurance every
vendor of the company must carry (docs/specs/v3-insurance-required.md).

A requirement is recorded once and never changed: a newer one is another
row, and the row recorded last stands. The product suggests no amount."""

from typing import Annotated, Self
from uuid import UUID

from pydantic import BaseModel, Field, StrictBool, model_validator
from pydantic_core import PydanticCustomError

from accounts.models import Company
from actions.actor import CommandContext
from actions.registry import (
    ADMIN,
    Command,
    CommandError,
    CommandPayload,
    register,
)
from vendors.models import MAX_COVER_CENTS, LiabilityRequirement

# An amount of cover is whole cents, from one cent to a billion dollars.
CoverCents = Annotated[int, Field(strict=True, ge=1, le=MAX_COVER_CENTS)]


class SetLiabilityRequirementPayload(CommandPayload):
    certificate_required: StrictBool
    # The least amount for each occurrence and in total. Null asks for no
    # amount of that kind.
    least_each_cents: CoverCents | None
    least_total_cents: CoverCents | None

    @model_validator(mode="after")
    def _the_amounts_are_of_a_certificate(self) -> Self:
        """An amount is asked only of a certificate, and in total no less
        than for each occurrence."""
        each, total = self.least_each_cents, self.least_total_cents
        if not self.certificate_required and (each is not None or total is not None):
            raise PydanticCustomError(
                "amount_without_certificate",
                "an amount is asked only where a certificate is",
            )
        if each is not None and total is not None and total < each:
            raise PydanticCustomError(
                "total_below_each",
                "the total is not less than the amount for each occurrence",
            )
        return self


class SetLiabilityRequirementResult(BaseModel):
    requirement_id: UUID


@register
class SetLiabilityRequirement(Command):
    name = "set_liability_requirement"
    Payload = SetLiabilityRequirementPayload
    Result = SetLiabilityRequirementResult
    permission_roles = ADMIN
    # What the company asks of its vendors is an admin's to say. An agent
    # may propose it and nothing more, whatever level is set.
    agent_may_execute = False

    @staticmethod
    def handle(
        payload: SetLiabilityRequirementPayload, ctx: CommandContext
    ) -> SetLiabilityRequirementResult:
        # The lock comes before the row that stands is read, so of two
        # admins at once the second reads what the first wrote. It is the
        # weaker of the two that conflict with themselves: another
        # command's insert, whose reference asks only that the company's
        # key stays, does not wait for it.
        Company.objects.select_for_update(no_key=True).get(pk=ctx.company_id)
        asked = (
            payload.certificate_required,
            payload.least_each_cents,
            payload.least_total_cents,
        )
        stands = (
            LiabilityRequirement.objects.order_by("-id")
            .values_list(
                "certificate_required", "least_each_cents", "least_total_cents"
            )
            .first()
        )
        if stands == asked:
            raise CommandError("unchanged")
        row = LiabilityRequirement.objects.create(
            company_id=ctx.company_id,
            certificate_required=payload.certificate_required,
            least_each_cents=payload.least_each_cents,
            least_total_cents=payload.least_total_cents,
            recorded_by_type=ctx.actor.type,
            recorded_by_id=ctx.actor.id,
        )
        return SetLiabilityRequirementResult(requirement_id=row.id)
