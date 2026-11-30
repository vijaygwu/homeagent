"""mark_emails_different: record that a person said two emails are
different invoices (docs/specs/i2-a-next-step-in-the-inbox.md).

After it neither email is marked as a possible duplicate of the other, on
any later day: it cannot be undone, and the page asks before it sends. It
is the one command that asks the rule of `agents/duplicates.py`, to refuse
two emails the rule does not give as a pair. The row holds the pair in its
one form, the smaller id first. It posts nothing and reads no record of a
vendor.

Only a person carries it out: an agent may propose it and no more,
whatever level is set, and the system actor is refused.
"""

from typing import Self
from uuid import UUID

from django.db import models
from pydantic import BaseModel, model_validator
from pydantic_core import PydanticCustomError

from actions.actor import CommandContext
from actions.registry import (
    ADMIN_MANAGER_ACCOUNTANT,
    Command,
    CommandError,
    CommandPayload,
    register,
)
from agents import duplicates, handling
from agents.models import DifferentInvoices, InboundEmail


class MarkEmailsDifferentPayload(CommandPayload):
    # The email that was open when the person said so, and the other.
    email_id: UUID
    other_email_id: UUID

    @model_validator(mode="after")
    def _two_emails(self) -> Self:
        """The two ids are of two emails."""
        if self.email_id == self.other_email_id:
            raise PydanticCustomError("same_email", "the two emails must not be one")
        return self


class MarkEmailsDifferentResult(BaseModel):
    different_invoices_id: UUID


@register
class MarkEmailsDifferent(Command):
    name = "mark_emails_different"
    Payload = MarkEmailsDifferentPayload
    Result = MarkEmailsDifferentResult
    permission_roles = ADMIN_MANAGER_ACCOUNTANT
    # That two emails are different invoices is a person's to say. An agent
    # may propose it and nothing more, whatever level is set.
    agent_may_execute = False

    # `association_of` stays the base's None: a pair of emails concerns no
    # association.

    @staticmethod
    def references(
        payload: MarkEmailsDifferentPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [
            (InboundEmail, payload.email_id),
            (InboundEmail, payload.other_email_id),
        ]

    @staticmethod
    def handle(
        payload: MarkEmailsDifferentPayload, ctx: CommandContext
    ) -> MarkEmailsDifferentResult:
        staff_id = handling.person(ctx)
        # A pair is recorded once, in whichever order it is named. Two
        # calls for one pair that overlap are stopped by the unique key,
        # and the second ends `duplicate`.
        if duplicates.called_different(payload.email_id, payload.other_email_id):
            raise CommandError("already_different")
        # Only two emails the rule marks can be called different.
        if not duplicates.are_a_pair(payload.email_id, payload.other_email_id):
            raise CommandError("not_a_pair")
        first, second = duplicates.ordered(payload.email_id, payload.other_email_id)
        row = DifferentInvoices.objects.create(
            company_id=ctx.company_id,
            first_email_id=first,
            second_email_id=second,
            staff_user_id=staff_id,
        )
        return MarkEmailsDifferentResult(different_invoices_id=row.id)
