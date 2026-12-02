"""set_owner_email_aside: finish an owner's email with no reply
(docs/specs/m4-2-1-owner-emails.md).

A person gives one of five reasons, and a few words for `other` alone. The
command refuses an email that is finished. It reads nothing of the email's
text.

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
from correspondence.commands import person
from correspondence.models import MAX_NOTE_LENGTH, OwnerEmail, OwnerEmailHandling

# The five of `SET_ASIDE_REASONS` of correspondence/models.py, in its
# order. A test holds the two and the database's check to one list.
OwnerSetAsideReason = Literal[
    "no_reply_needed", "not_for_us", "answered_another_way", "duplicate", "other"
]
# A few words, measured after the white space at the two ends is removed,
# which CommandPayload does for every string.
Note = Annotated[str, Field(min_length=1, max_length=MAX_NOTE_LENGTH)]


class SetOwnerEmailAsidePayload(CommandPayload):
    email_id: UUID
    reason: OwnerSetAsideReason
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


class SetOwnerEmailAsideResult(BaseModel):
    handling_id: UUID


@register
class SetOwnerEmailAside(Command):
    name = "set_owner_email_aside"
    Payload = SetOwnerEmailAsidePayload
    Result = SetOwnerEmailAsideResult
    permission_roles = ADMIN_MANAGER_ACCOUNTANT
    # What finished an email is a person's to say. An agent may propose it
    # and nothing more, whatever level is set.
    agent_may_execute = False

    # `association_of` stays the base's None: an email names no
    # association.

    @staticmethod
    def references(
        payload: SetOwnerEmailAsidePayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(OwnerEmail, payload.email_id)]

    @staticmethod
    def handle(
        payload: SetOwnerEmailAsidePayload, ctx: CommandContext
    ) -> SetOwnerEmailAsideResult:
        staff_id = person(ctx)
        # An email is finished once. Two calls for one email that overlap
        # are stopped by the unique key, and the second ends `duplicate`.
        if OwnerEmailHandling.objects.filter(email_id=payload.email_id).exists():
            raise CommandError("already_finished")
        row = OwnerEmailHandling.objects.create(
            company_id=ctx.company_id,
            email_id=payload.email_id,
            kind="set_aside",
            reason=payload.reason,
            note=payload.note,
            staff_user_id=staff_id,
        )
        return SetOwnerEmailAsideResult(handling_id=row.id)
