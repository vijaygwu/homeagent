"""mark_email_set_aside: finish an email with nothing recorded in the books
(docs/specs/i2-a-next-step-in-the-inbox.md).

A person gives one of four reasons, and a few words for `other` alone. The
command refuses an email a person has finished, an email that does not
wait, and an email under whose key a bill stands. It posts nothing, reads
no ledger table and no record of a vendor, and does not ask the rule of a
possible duplicate.

Whether the email waits is asked of `agents/handling.py`, and not of the
one rule of a status in `agents/api.py`: no command module depends on an
API module. A test holds the two together.

Only a person carries it out: an agent may propose it and no more,
whatever level is set, and the system actor is refused.
"""

from typing import Annotated, Literal, Self
from uuid import UUID

from django.db import models
from pydantic import BaseModel, Field, model_validator
from pydantic_core import PydanticCustomError

from actions.actor import CommandContext
from actions.registry import (
    ADMIN_MANAGER_ACCOUNTANT,
    Command,
    CommandError,
    CommandPayload,
    register,
)
from agents import handling
from agents.models import MAX_NOTE_LENGTH, EmailHandling, InboundEmail

# The four of `SET_ASIDE_REASONS` of agents/models.py, in its order. A test
# holds the two and the database's check to one list.
SetAsideReason = Literal["not_invoice", "duplicate", "wrong_company", "other"]
# A few words, measured after the white space at the two ends is removed,
# which CommandPayload does for every string.
Note = Annotated[str, Field(min_length=1, max_length=MAX_NOTE_LENGTH)]


class MarkEmailSetAsidePayload(CommandPayload):
    email_id: UUID
    reason: SetAsideReason
    note: Note | None = None

    @model_validator(mode="after")
    def _a_note_goes_with_other(self) -> Self:
        """A note is given exactly when the reason is `other`."""
        if (self.reason == "other") != (self.note is not None):
            raise PydanticCustomError(
                "note_not_of_reason",
                "a note is given exactly when the reason is other",
            )
        return self


class MarkEmailSetAsideResult(BaseModel):
    handling_id: UUID


@register
class MarkEmailSetAside(Command):
    name = "mark_email_set_aside"
    Payload = MarkEmailSetAsidePayload
    Result = MarkEmailSetAsideResult
    permission_roles = ADMIN_MANAGER_ACCOUNTANT
    # What a person did with an email is a person's to say. An agent may
    # propose it and nothing more, whatever level is set.
    agent_may_execute = False

    # `association_of` stays the base's None: an email that is set aside
    # concerns no association.

    @staticmethod
    def references(
        payload: MarkEmailSetAsidePayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(InboundEmail, payload.email_id)]

    @staticmethod
    def handle(
        payload: MarkEmailSetAsidePayload, ctx: CommandContext
    ) -> MarkEmailSetAsideResult:
        staff_id = handling.person(ctx)
        # An email is finished once. Two calls for one email that overlap
        # are stopped by the unique key, and the second ends `duplicate`.
        if EmailHandling.objects.filter(email_id=payload.email_id).exists():
            raise CommandError("already_finished")
        # Only an email that is new or needs a person is set aside: one
        # whose proposal waits is decided, and a decided one is finished.
        if not handling.waits_for_a_person(payload.email_id):
            raise CommandError("not_waiting")
        # A bill a person recorded from this email is named by the email,
        # not set aside with it.
        if payload.email_id in handling.bills_under_keys([payload.email_id]):
            raise CommandError("bill_recorded")
        row = EmailHandling.objects.create(
            company_id=ctx.company_id,
            email_id=payload.email_id,
            kind="set_aside",
            reason=payload.reason,
            note=payload.note,
            staff_user_id=staff_id,
        )
        return MarkEmailSetAsideResult(handling_id=row.id)
