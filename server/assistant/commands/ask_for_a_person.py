"""ask_for_a_person: an owner sends a question the assistant answered to the
staff (docs/specs/m4-3-homeowner-assistant.md, "The commands").

The system calls it, for the portal's endpoint (`assistant/asking.py`). The
answer stays where it is: this adds that its owner wants a person, once.
"""

from uuid import UUID

from django.db import models
from pydantic import BaseModel

from actions.actor import CommandContext
from actions.registry import (
    Command,
    CommandDenied,
    CommandError,
    CommandPayload,
    register,
)
from assistant.commands import lock_login, refuse_if_finished
from assistant.models import AssistantAnswer, OwnerQuestion, PersonAsked
from portal.models import PortalUser


class AskForAPersonPayload(CommandPayload):
    # The session's login. A question of another login is refused.
    portal_user_id: UUID
    question_id: UUID


class AskForAPersonResult(BaseModel):
    person_asked_id: UUID


@register
class AskForAPerson(Command):
    name = "ask_for_a_person"
    Payload = AskForAPersonPayload
    Result = AskForAPersonResult
    # No staff role: only the system calls it.
    permission_roles = frozenset()
    agent_may_execute = False

    @staticmethod
    def references(
        payload: AskForAPersonPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [
            (PortalUser, payload.portal_user_id),
            (OwnerQuestion, payload.question_id),
        ]

    @staticmethod
    def association_of(payload: AskForAPersonPayload) -> UUID | None:
        return OwnerQuestion.objects.values_list("association_id", flat=True).get(
            pk=payload.question_id
        )

    @staticmethod
    def handle(
        payload: AskForAPersonPayload, ctx: CommandContext
    ) -> AskForAPersonResult:
        if ctx.actor.type != "system":
            raise CommandDenied
        question = OwnerQuestion.objects.get(pk=payload.question_id)
        if question.portal_user_id != payload.portal_user_id:
            raise CommandDenied
        lock_login(question.portal_user_id)
        refuse_if_finished(question.id)
        if not AssistantAnswer.objects.filter(question_id=question.id).exists():
            raise CommandError("not_answered")
        if PersonAsked.objects.filter(question_id=question.id).exists():
            raise CommandError("already_asked")
        row = PersonAsked.objects.create(
            company_id=ctx.company_id, question_id=question.id
        )
        return AskForAPersonResult(person_asked_id=row.id)
