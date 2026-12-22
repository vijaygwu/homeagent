"""close_owner_question: finish an owner's question without a written reply
(docs/specs/m4-3-homeowner-assistant.md).

The owner's page then says that the staff closed it. Only a person closes
one: an agent may propose it and no more, whatever level is set, and the
system actor is refused.
"""

from uuid import UUID

from django.db import models
from pydantic import BaseModel

from actions.actor import CommandContext
from actions.registry import (
    ADMIN_MANAGER_ACCOUNTANT,
    Command,
    CommandError,
    register,
)
from assistant.commands import (
    FinishingPayload,
    lock_login,
    person,
    refuse_if_answered_meanwhile,
    refuse_if_finished,
)
from assistant.models import OwnerQuestion, OwnerQuestionHandling
from assistant.status import owner_question_status, standings_of


class CloseOwnerQuestionPayload(FinishingPayload):
    """The question alone, and the answer the page showed."""


class CloseOwnerQuestionResult(BaseModel):
    handling_id: UUID


@register
class CloseOwnerQuestion(Command):
    name = "close_owner_question"
    Payload = CloseOwnerQuestionPayload
    Result = CloseOwnerQuestionResult
    permission_roles = ADMIN_MANAGER_ACCOUNTANT
    agent_may_execute = False

    @staticmethod
    def references(
        payload: CloseOwnerQuestionPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(OwnerQuestion, payload.question_id)]

    @staticmethod
    def association_of(payload: CloseOwnerQuestionPayload) -> UUID | None:
        return OwnerQuestion.objects.values_list("association_id", flat=True).get(
            pk=payload.question_id
        )

    @staticmethod
    def handle(
        payload: CloseOwnerQuestionPayload, ctx: CommandContext
    ) -> CloseOwnerQuestionResult:
        staff_id = person(ctx)
        question = OwnerQuestion.objects.get(pk=payload.question_id)
        lock_login(question.portal_user_id)
        refuse_if_finished(question.id)
        refuse_if_answered_meanwhile(question.id, payload.answer_seen)
        # The assistant answered it and nothing is left: nothing to close.
        standing = standings_of([question.id])[question.id]
        if owner_question_status(standing) == "answered":
            raise CommandError("nothing_open")
        row = OwnerQuestionHandling.objects.create(
            company_id=ctx.company_id,
            question_id=question.id,
            kind="closed",
            reply=None,
            staff_user_id=staff_id,
        )
        return CloseOwnerQuestionResult(handling_id=row.id)
