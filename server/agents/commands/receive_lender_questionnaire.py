"""receive_lender_questionnaire: take in a lender's questions about one home
of an association. They are stored as they arrived and nothing is decided
about them."""

from typing import Annotated
from uuid import UUID

from django.db import models
from pydantic import BaseModel, Field

from actions.actor import CommandContext
from actions.registry import (
    ADMIN_MANAGER_ACCOUNTANT,
    Command,
    CommandError,
    CommandPayload,
    IsoDate,
    register,
)
from agents.models import (
    MAX_LENDER_NAME_LENGTH,
    MAX_QUESTION_LENGTH,
    MAX_QUESTIONS,
    LenderQuestionnaire,
)
from tenancy.models import Association, Unit

# Each length is measured after the white space at the two ends is removed,
# which CommandPayload does for every string, a question among them.
# Nothing inside a text is changed.
LenderName = Annotated[str, Field(min_length=1, max_length=MAX_LENDER_NAME_LENGTH)]
Question = Annotated[str, Field(min_length=1, max_length=MAX_QUESTION_LENGTH)]


class ReceiveLenderQuestionnairePayload(CommandPayload):
    association_id: UUID
    # The home the questions are about: a unit of that association.
    unit_id: UUID
    lender_name: LenderName
    received_date: IsoDate
    # In the lender's order.
    questions: Annotated[list[Question], Field(min_length=1, max_length=MAX_QUESTIONS)]


class ReceiveLenderQuestionnaireResult(BaseModel):
    questionnaire_id: UUID


@register
class ReceiveLenderQuestionnaire(Command):
    name = "receive_lender_questionnaire"
    Payload = ReceiveLenderQuestionnairePayload
    Result = ReceiveLenderQuestionnaireResult
    permission_roles = ADMIN_MANAGER_ACCOUNTANT

    @staticmethod
    def references(
        payload: ReceiveLenderQuestionnairePayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(Association, payload.association_id), (Unit, payload.unit_id)]

    @staticmethod
    def association_of(payload: ReceiveLenderQuestionnairePayload) -> UUID | None:
        return payload.association_id

    @staticmethod
    def handle(
        payload: ReceiveLenderQuestionnairePayload, ctx: CommandContext
    ) -> ReceiveLenderQuestionnaireResult:
        # The home is one of that association.
        if not Unit.objects.filter(
            pk=payload.unit_id, association_id=payload.association_id
        ).exists():
            raise CommandError("wrong_association")
        questionnaire = LenderQuestionnaire.objects.create(
            company_id=ctx.company_id,
            association_id=payload.association_id,
            unit_id=payload.unit_id,
            lender_name=payload.lender_name,
            received_date=payload.received_date,
            questions=list(payload.questions),
            received_by_type=ctx.actor.type,
            received_by_id=ctx.actor.id,
        )
        return ReceiveLenderQuestionnaireResult(questionnaire_id=questionnaire.id)
