"""create_association: add an association to the company."""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from actions.actor import CommandContext
from actions.registry import ADMIN, Command, CommandPayload, Text, register
from tenancy.models import Association


class CreateAssociationPayload(CommandPayload):
    name: Text
    kind: Literal["hoa", "condo", "townhome"]
    state: Annotated[str, Field(pattern=r"^[A-Z]{2}$")]
    fiscal_year_start_month: Annotated[int, Field(strict=True, ge=1, le=12)] = 1


class CreateAssociationResult(BaseModel):
    association_id: UUID


@register
class CreateAssociation(Command):
    name = "create_association"
    Payload = CreateAssociationPayload
    Result = CreateAssociationResult
    permission_roles = ADMIN

    @staticmethod
    def handle(
        payload: CreateAssociationPayload, ctx: CommandContext
    ) -> CreateAssociationResult:
        # A name already used in the company violates the unique constraint,
        # which execute() reports as `duplicate`.
        association = Association.objects.create(
            company_id=ctx.company_id,
            name=payload.name,
            kind=payload.kind,
            state=payload.state,
            fiscal_year_start_month=payload.fiscal_year_start_month,
        )
        return CreateAssociationResult(association_id=association.id)
