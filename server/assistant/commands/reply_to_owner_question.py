"""reply_to_owner_question: a person's reply to an owner's question, which
the owner reads in the portal (docs/specs/m4-3-homeowner-assistant.md).

Only a person replies: an agent may propose it and no more, whatever level
is set, and the system actor is refused. Nothing is sent to anyone: the
reply is stored, and the owner's page shows it.
"""

from typing import Annotated
from uuid import UUID

from django.db import models
from pydantic import BaseModel, Field

from actions.actor import CommandContext
from actions.registry import (
    ADMIN_MANAGER_ACCOUNTANT,
    Command,
    register,
)
from assistant.commands import (
    FinishingPayload,
    lock_login,
    person,
    refuse_if_answered_meanwhile,
    refuse_if_finished,
)
from assistant.models import MAX_REPLY_LENGTH, OwnerQuestion, OwnerQuestionHandling

QuestionReply = Annotated[str, Field(min_length=1, max_length=MAX_REPLY_LENGTH)]


class ReplyToOwnerQuestionPayload(FinishingPayload):
    reply: QuestionReply


class ReplyToOwnerQuestionResult(BaseModel):
    handling_id: UUID


@register
class ReplyToOwnerQuestion(Command):
    name = "reply_to_owner_question"
    Payload = ReplyToOwnerQuestionPayload
    Result = ReplyToOwnerQuestionResult
    permission_roles = ADMIN_MANAGER_ACCOUNTANT
    agent_may_execute = False

    @staticmethod
    def references(
        payload: ReplyToOwnerQuestionPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(OwnerQuestion, payload.question_id)]

    @staticmethod
    def association_of(payload: ReplyToOwnerQuestionPayload) -> UUID | None:
        return OwnerQuestion.objects.values_list("association_id", flat=True).get(
            pk=payload.question_id
        )

    @staticmethod
    def handle(
        payload: ReplyToOwnerQuestionPayload, ctx: CommandContext
    ) -> ReplyToOwnerQuestionResult:
        staff_id = person(ctx)
        question = OwnerQuestion.objects.get(pk=payload.question_id)
        lock_login(question.portal_user_id)
        refuse_if_finished(question.id)
        refuse_if_answered_meanwhile(question.id, payload.answer_seen)
        row = OwnerQuestionHandling.objects.create(
            company_id=ctx.company_id,
            question_id=question.id,
            kind="replied",
            reply=payload.reply,
            staff_user_id=staff_id,
        )
        return ReplyToOwnerQuestionResult(handling_id=row.id)
