"""create_person: add an owner, resident or board member to the company."""

from uuid import UUID

from pydantic import BaseModel

from actions.actor import CommandContext
from actions.registry import (
    ADMIN_MANAGER,
    Command,
    CommandPayload,
    Email,
    Text,
    register,
)
from tenancy.models import Person


class CreatePersonPayload(CommandPayload):
    full_name: Text
    email: Email | None = None
    phone: Text | None = None


class CreatePersonResult(BaseModel):
    person_id: UUID


@register
class CreatePerson(Command):
    name = "create_person"
    Payload = CreatePersonPayload
    Result = CreatePersonResult
    permission_roles = ADMIN_MANAGER

    @staticmethod
    def handle(payload: CreatePersonPayload, ctx: CommandContext) -> CreatePersonResult:
        person = Person.objects.create(
            company_id=ctx.company_id,
            full_name=payload.full_name,
            email=payload.email,
            phone=payload.phone,
        )
        return CreatePersonResult(person_id=person.id)
