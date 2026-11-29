"""log_questionnaire_draft: record what the lender questionnaire agent made
of one questionnaire.

Only the system actor may call it. It has no staff role, and its name is
among the control commands, which keeps every agent out at every level: the
agent calls only the command it proposes, and the system records what the
agent did.
"""

from typing import Annotated, Literal, Self
from uuid import UUID

from django.db import models
from pydantic import BaseModel, Field, model_validator
from pydantic_core import PydanticCustomError

from actions.actor import CommandContext
from actions.models import Agent, Proposal
from actions.registry import (
    Command,
    CommandError,
    CommandPayload,
    register,
)
from agents.models import (
    MAX_DRAFT_CALLS,
    MAX_MODEL_LENGTH,
    MAX_QUESTIONS,
    MAX_REASON_LENGTH,
    LenderQuestionnaire,
    QuestionnaireDraft,
)
from ledger.models import Period

DraftOutcome = Literal["proposed", "needs_person"]
DraftDisposition = Literal[
    "drafted",
    "invalid_answer",
    "too_large",
    "refused",
    "truncated",
    "unparsed",
    "blocked",
]
UnusableRule = Literal[
    "missing_answer",
    "text_length",
    "malformed_source",
    "unknown_document",
    "unknown_section",
    "unknown_figure",
    "replaced_section",
    "uncited_value",
    "source_without_value",
]
Reason = Annotated[str, Field(min_length=1, max_length=MAX_REASON_LENGTH)]
ModelName = Annotated[str, Field(min_length=1, max_length=MAX_MODEL_LENGTH)]
# A count of tokens: an integer, zero or more.
Tokens = Annotated[int, Field(strict=True, ge=0, le=10**12)]
# How many replies were asked for: an integer from 1 to 3.
Calls = Annotated[int, Field(strict=True, ge=1, le=MAX_DRAFT_CALLS)]


class UnusableAnswerPayload(CommandPayload):
    """One answer of a draft that was set aside: the question's number and
    the rule the answer broke."""

    question: Annotated[int, Field(strict=True, ge=1, le=MAX_QUESTIONS)]
    rule: UnusableRule


class LogQuestionnaireDraftPayload(CommandPayload):
    questionnaire_id: UUID
    agent_id: UUID
    # The closed month the data sheet was for.
    as_of_period_id: UUID
    outcome: DraftOutcome
    disposition: DraftDisposition
    proposal_id: UUID | None = None
    reason: Reason | None = None
    # In question order.
    unusable: Annotated[list[UnusableAnswerPayload], Field(max_length=MAX_QUESTIONS)]
    # Those of the reply that stands.
    model: ModelName
    prompt_version: ModelName
    # The sums over the replies that came.
    input_tokens: Tokens
    output_tokens: Tokens
    cache_read_tokens: Tokens
    cache_write_tokens: Tokens
    # How many replies the runner asked for, whether or not the last came.
    # 1 when the payload names none, so that a caller written before the
    # runner asked again still fits.
    calls: Calls = 1

    @model_validator(mode="after")
    def _fields_go_with_the_outcome(self) -> Self:
        """A proposal is named exactly when the outcome is `proposed`, a
        reason is given exactly when it is `needs_person`, the outcome is
        `proposed` exactly when the disposition is `drafted`, and answers
        are set aside only in a draft that is proposed, each question once
        and in order."""
        proposed = self.outcome == "proposed"
        if proposed != (self.disposition == "drafted"):
            raise PydanticCustomError(
                "disposition_not_of_outcome",
                "the outcome is proposed exactly when the disposition is drafted",
            )
        if proposed != (self.proposal_id is not None):
            raise PydanticCustomError(
                "proposal_not_of_outcome",
                "a proposal is named exactly when the outcome is proposed",
            )
        if proposed == (self.reason is not None):
            raise PydanticCustomError(
                "reason_not_of_outcome",
                "a reason is given exactly when the outcome is needs_person",
            )
        if not proposed and self.unusable:
            raise PydanticCustomError(
                "unusable_not_of_outcome",
                "answers are set aside only in a draft that is proposed",
            )
        numbers = [entry.question for entry in self.unusable]
        if numbers != sorted(set(numbers)):
            raise PydanticCustomError(
                "unusable_out_of_order",
                "the answers set aside are listed once each, in question order",
            )
        return self


class LogQuestionnaireDraftResult(BaseModel):
    draft_id: UUID


@register
class LogQuestionnaireDraft(Command):
    name = "log_questionnaire_draft"
    Payload = LogQuestionnaireDraftPayload
    Result = LogQuestionnaireDraftResult
    # No staff role may call it. The system actor passes the permission
    # step whatever the roles are.
    permission_roles = frozenset()

    @staticmethod
    def references(
        payload: LogQuestionnaireDraftPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        named: list[tuple[type[models.Model], UUID]] = [
            (LenderQuestionnaire, payload.questionnaire_id),
            (Agent, payload.agent_id),
            (Period, payload.as_of_period_id),
        ]
        if payload.proposal_id is not None:
            named.append((Proposal, payload.proposal_id))
        return named

    @staticmethod
    def association_of(payload: LogQuestionnaireDraftPayload) -> UUID | None:
        association_id: UUID = LenderQuestionnaire.objects.values_list(
            "association_id", flat=True
        ).get(pk=payload.questionnaire_id)
        return association_id

    @staticmethod
    def handle(
        payload: LogQuestionnaireDraftPayload, ctx: CommandContext
    ) -> LogQuestionnaireDraftResult:
        questionnaire = LenderQuestionnaire.objects.get(pk=payload.questionnaire_id)
        period = Period.objects.get(pk=payload.as_of_period_id)
        # The month is one of the questionnaire's association, and closed:
        # the figures of a closed month cannot move.
        if period.association_id != questionnaire.association_id:
            raise CommandError("wrong_association")
        if period.status != "closed":
            raise CommandError("period_open")
        # A questionnaire is drafted once. Two drafts of one questionnaire
        # that overlap are stopped by the unique key, and the second ends
        # `duplicate`.
        if QuestionnaireDraft.objects.filter(
            questionnaire_id=questionnaire.id
        ).exists():
            raise CommandError("already_drafted")
        draft = QuestionnaireDraft.objects.create(
            company_id=ctx.company_id,
            questionnaire_id=questionnaire.id,
            agent_id=payload.agent_id,
            as_of_period_id=period.id,
            outcome=payload.outcome,
            disposition=payload.disposition,
            proposal_id=payload.proposal_id,
            reason=payload.reason,
            unusable=[entry.model_dump(mode="json") for entry in payload.unusable],
            model=payload.model,
            prompt_version=payload.prompt_version,
            input_tokens=payload.input_tokens,
            output_tokens=payload.output_tokens,
            cache_read_tokens=payload.cache_read_tokens,
            cache_write_tokens=payload.cache_write_tokens,
            calls=payload.calls,
        )
        return LogQuestionnaireDraftResult(draft_id=draft.id)
