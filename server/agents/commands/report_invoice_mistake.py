"""report_invoice_mistake: a mistake a person found later in a bill that
was recorded from the agent's reading (docs/specs/a1-agent-track-record.md).

It is counted in the agent's record and changes no bill. Whether a bill
came of the agent's reading is asked of its proposal, which was approved or
was not, and of nothing in the books: a bill a person recorded by hand from
the same email is not the agent's, and a bill that is taken back later was.

Only a person carries it out. An agent can never call it, and the system
actor is refused.
"""

from typing import Annotated, Self
from uuid import UUID

from django.db import models
from pydantic import BaseModel, Field, field_validator, model_validator
from pydantic_core import PydanticCustomError

from actions.actor import CommandContext
from actions.registry import (
    ADMIN_MANAGER_ACCOUNTANT,
    Command,
    CommandError,
    CommandPayload,
    register,
)
from agents import checks, handling
from agents.checks import CheckField
from agents.models import (
    CHECK_FIELDS,
    MAX_MISTAKE_NOTE_LENGTH,
    InboundEmail,
    InvoiceCoding,
    InvoiceMistake,
)

MistakeNote = Annotated[str, Field(min_length=1, max_length=MAX_MISTAKE_NOTE_LENGTH)]


class ReportInvoiceMistakePayload(CommandPayload):
    email_id: UUID
    fields: list[CheckField]
    note: MistakeNote | None

    @field_validator("fields")
    @classmethod
    def _each_once_and_in_order(cls, value: list[CheckField]) -> list[CheckField]:
        """A field is named once. They are stored in the one order they
        have, so that two calls that name the same are the same call."""
        if len(set(value)) != len(value):
            raise PydanticCustomError("repeated_field", "must not repeat a field")
        return sorted(value, key=CHECK_FIELDS.index)

    @model_validator(mode="after")
    def _says_something(self) -> Self:
        if not self.fields and self.note is None:
            raise PydanticCustomError(
                "mistake_says_nothing", "a mistake names a field or has a note"
            )
        return self


class ReportInvoiceMistakeResult(BaseModel):
    mistake_id: UUID


@register
class ReportInvoiceMistake(Command):
    name = "report_invoice_mistake"
    Payload = ReportInvoiceMistakePayload
    Result = ReportInvoiceMistakeResult
    permission_roles = ADMIN_MANAGER_ACCOUNTANT
    # A mistake is what a person says of the agent's work.
    agent_may_execute = False

    # `association_of` stays the base's None. The entry of a call that is
    # refused, for an email whose answer is hidden, would give the agent's
    # association away.

    @staticmethod
    def references(
        payload: ReportInvoiceMistakePayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(InboundEmail, payload.email_id)]

    @staticmethod
    def handle(
        payload: ReportInvoiceMistakePayload, ctx: CommandContext
    ) -> ReportInvoiceMistakeResult:
        staff_id = handling.person(ctx)
        checks.lock_record()
        if not InvoiceCoding.objects.filter(
            email_id=payload.email_id, proposal__status="approved"
        ).exists():
            raise CommandError("not_carried_out")
        if InvoiceMistake.objects.filter(email_id=payload.email_id).exists():
            raise CommandError("already_reported")
        row = InvoiceMistake.objects.create(
            company_id=ctx.company_id,
            email_id=payload.email_id,
            fields=list(payload.fields),
            note=payload.note,
            staff_user_id=staff_id,
        )
        return ReportInvoiceMistakeResult(mistake_id=row.id)
