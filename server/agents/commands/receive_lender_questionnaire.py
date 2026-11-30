"""receive_lender_questionnaire: take in a lender's questions about one home
of an association. They are stored as they arrived and nothing is decided
about them."""

from typing import Annotated, Any
from uuid import UUID

from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from django.db import models
from pydantic import (
    AfterValidator,
    BaseModel,
    Field,
    SerializerFunctionWrapHandler,
    model_serializer,
)
from pydantic_core import PydanticCustomError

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
    MAX_CONTACT_EMAIL_LENGTH,
    MAX_CONTACT_NAME_LENGTH,
    MAX_CONTACT_PHONE_LENGTH,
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


def _an_address_as_typed(value: str) -> str:
    """An email address by Django's rule, kept as it was typed."""
    try:
        validate_email(value)
    except DjangoValidationError:
        raise PydanticCustomError("email_invalid", "is not an email address") from None
    return value


# The lender's contact (docs/specs/w1-when-it-is-due.md). The address is
# checked by the rule the registry's `Email` checks by and is not put in
# lower case: nothing signs in with it.
ContactName = Annotated[str, Field(min_length=1, max_length=MAX_CONTACT_NAME_LENGTH)]
ContactEmail = Annotated[
    str,
    Field(min_length=1, max_length=MAX_CONTACT_EMAIL_LENGTH),
    AfterValidator(_an_address_as_typed),
]
ContactPhone = Annotated[str, Field(min_length=1, max_length=MAX_CONTACT_PHONE_LENGTH)]

# The fields this payload gained after calls of the command were stored.
# Whoever adds a field here adds its name to this list.
LATER_FIELDS = ("return_by", "contact_name", "contact_email", "contact_phone")


class ReceiveLenderQuestionnairePayload(CommandPayload):
    association_id: UUID
    # The home the questions are about: a unit of that association.
    unit_id: UUID
    lender_name: LenderName
    received_date: IsoDate
    # In the lender's order.
    questions: Annotated[list[Question], Field(min_length=1, max_length=MAX_QUESTIONS)]
    # The day the lender asks for the answers by, and whom to answer. Each
    # of the four is optional and stands alone. Nothing compares the day
    # with `received_date`: it is stored as it came.
    return_by: IsoDate | None = None
    contact_name: ContactName | None = None
    contact_email: ContactEmail | None = None
    contact_phone: ContactPhone | None = None

    @model_serializer(mode="wrap")
    def _as_stored(self, handler: SerializerFunctionWrapHandler) -> dict[str, Any]:
        """What is stored and hashed. A field this payload gained after
        calls were stored is left out when it is not given, so that the
        hash of an earlier call is the one stored for it."""
        dumped: dict[str, Any] = handler(self)
        for name in LATER_FIELDS:
            if dumped.get(name) is None:
                dumped.pop(name, None)
        return dumped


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
            return_by=payload.return_by,
            contact_name=payload.contact_name,
            contact_email=payload.contact_email,
            contact_phone=payload.contact_phone,
            questions=list(payload.questions),
            received_by_type=ctx.actor.type,
            received_by_id=ctx.actor.id,
        )
        return ReceiveLenderQuestionnaireResult(questionnaire_id=questionnaire.id)
