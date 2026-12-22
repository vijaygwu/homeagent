"""ask_owner_question: store a question an owner asked in the portal
(docs/specs/m4-3-homeowner-assistant.md, "The commands").

The system calls it, for the portal's endpoint (`assistant/asking.py`). It
is a control command and no staff role holds it, so neither an agent nor a
staff member can ask in an owner's name. The text is data: it is stored,
and nothing here reads it.
"""

from typing import Annotated
from uuid import UUID

from django.db import models
from pydantic import BaseModel, Field

from actions.actor import CommandContext
from actions.registry import (
    Command,
    CommandDenied,
    CommandError,
    CommandPayload,
    register,
)
from assistant.commands import lock_login
from assistant.models import MAX_QUESTION_LENGTH, QUESTIONS_A_DAY, OwnerQuestion
from portal import ownership
from portal.models import PortalUser
from tenancy.models import Unit

# Measured after the white space at the two ends is removed, which
# CommandPayload does for every string.
QuestionText = Annotated[str, Field(min_length=1, max_length=MAX_QUESTION_LENGTH)]


class AskOwnerQuestionPayload(CommandPayload):
    portal_user_id: UUID
    unit_id: UUID
    text: QuestionText


class AskOwnerQuestionResult(BaseModel):
    question_id: UUID


@register
class AskOwnerQuestion(Command):
    name = "ask_owner_question"
    Payload = AskOwnerQuestionPayload
    Result = AskOwnerQuestionResult
    # No staff role: only the system calls it.
    permission_roles = frozenset()
    agent_may_execute = False

    @staticmethod
    def references(
        payload: AskOwnerQuestionPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(PortalUser, payload.portal_user_id), (Unit, payload.unit_id)]

    @staticmethod
    def association_of(payload: AskOwnerQuestionPayload) -> UUID | None:
        return Unit.objects.values_list("association_id", flat=True).get(
            pk=payload.unit_id
        )

    @staticmethod
    def handle(
        payload: AskOwnerQuestionPayload, ctx: CommandContext
    ) -> AskOwnerQuestionResult:
        if ctx.actor.type != "system":
            raise CommandDenied
        login = lock_login(payload.portal_user_id)
        if not login.is_active:
            raise CommandError("login_disabled")
        if payload.unit_id not in ownership.units_owned_today(login.person_id):
            raise CommandError("not_the_askers_home")
        today = ownership.database_date()
        asked = OwnerQuestion.objects.filter(portal_user_id=login.id, asked_on=today)
        if asked.count() >= QUESTIONS_A_DAY:
            raise CommandError("too_many_today")
        unit = Unit.objects.get(pk=payload.unit_id)
        question = OwnerQuestion.objects.create(
            company_id=ctx.company_id,
            portal_user_id=login.id,
            unit_id=unit.id,
            association_id=unit.association_id,
            asked_on=today,
            text=payload.text,
        )
        return AskOwnerQuestionResult(question_id=question.id)
