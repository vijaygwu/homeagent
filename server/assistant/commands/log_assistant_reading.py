"""log_assistant_reading: record what the assistant made of one question
(docs/specs/m4-3-homeowner-assistant.md, "The tables" and "The commands").

Only the system calls it, for the runner and for the request that answers
with the stand-in. A question is read once. The payload has no field for a
text a model wrote: it holds codes, and of a pick that was left out its
place and the rule it broke.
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
    CommandDenied,
    CommandError,
    CommandPayload,
    register,
)
from assistant.commands import lock_login, refuse_if_finished
from assistant.models import (
    MAX_CODES,
    MAX_PICKS,
    MAX_READING_MODEL_LENGTH,
    AssistantAnswer,
    AssistantReading,
    OwnerQuestion,
)

# The command a reading's proposal is of.
POST_COMMAND = "post_assistant_answer"

ReadingOutcome = Literal["answered", "proposed", "needs_person"]
ReadingDisposition = Literal[
    "usable",
    "level_off",
    "nothing_to_send",
    "tag_in_text",
    "too_large",
    "not_the_askers_home",
    "not_cleared",
    "call_failed",
    "refused",
    "truncated",
    "unparsed",
    "invalid_answer",
    "nothing_usable",
    "nothing_picked",
    "blocked",
]
PersonCode = Literal["not_answered", "report", "complaint", "request", "other"]
PickRule = Literal["malformed", "unknown_source", "false_quotation", "repeated"]
ReadingTokens = Annotated[int, Field(strict=True, ge=0, le=10**12)]
ReadingModelName = Annotated[
    str, Field(min_length=1, max_length=MAX_READING_MODEL_LENGTH)
]


class PickLeftOutPayload(CommandPayload):
    """A pick code left out: its place among the reply's, from 1, and the
    first rule it broke."""

    pick: Annotated[int, Field(strict=True, ge=1, le=MAX_PICKS)]
    rule: PickRule


class LogAssistantReadingPayload(CommandPayload):
    question_id: UUID
    agent_id: UUID
    outcome: ReadingOutcome
    disposition: ReadingDisposition
    codes: Annotated[list[PersonCode], Field(max_length=MAX_CODES)]
    left_out: Annotated[list[PickLeftOutPayload], Field(max_length=MAX_PICKS)]
    proposal_id: UUID | None = None
    answer_id: UUID | None = None
    sections_sent: Annotated[int, Field(strict=True, ge=0, le=32_767)]
    model: ReadingModelName
    prompt_version: ReadingModelName
    input_tokens: ReadingTokens
    output_tokens: ReadingTokens
    cache_read_tokens: ReadingTokens
    cache_write_tokens: ReadingTokens

    @model_validator(mode="after")
    def _fields_go_with_the_outcome(self) -> Self:
        """A person has the question exactly when nothing of the reply was
        usable; a proposal is named exactly when one waits, and an answer
        exactly when one was posted; and the picks left out are listed once
        each, in their order."""
        if (self.outcome == "needs_person") == (self.disposition == "usable"):
            raise PydanticCustomError(
                "disposition_not_of_outcome",
                "a person has the question exactly when nothing was usable",
            )
        if (self.outcome == "proposed") != (self.proposal_id is not None):
            raise PydanticCustomError(
                "proposal_not_of_outcome",
                "a proposal is named exactly when the outcome is proposed",
            )
        if (self.outcome == "answered") != (self.answer_id is not None):
            raise PydanticCustomError(
                "answer_not_of_outcome",
                "an answer is named exactly when the outcome is answered",
            )
        places = [entry.pick for entry in self.left_out]
        if places != sorted(set(places)):
            raise PydanticCustomError(
                "left_out_out_of_order",
                "the picks left out are listed once each, in their order",
            )
        return self


class LogAssistantReadingResult(BaseModel):
    reading_id: UUID


@register
class LogAssistantReading(Command):
    name = "log_assistant_reading"
    Payload = LogAssistantReadingPayload
    Result = LogAssistantReadingResult
    # No staff role: only the system calls it.
    permission_roles = frozenset()
    agent_may_execute = False

    @staticmethod
    def references(
        payload: LogAssistantReadingPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        named: list[tuple[type[models.Model], UUID]] = [
            (OwnerQuestion, payload.question_id),
            (Agent, payload.agent_id),
        ]
        if payload.proposal_id is not None:
            named.append((Proposal, payload.proposal_id))
        if payload.answer_id is not None:
            named.append((AssistantAnswer, payload.answer_id))
        return named

    @staticmethod
    def association_of(payload: LogAssistantReadingPayload) -> UUID | None:
        return OwnerQuestion.objects.values_list("association_id", flat=True).get(
            pk=payload.question_id
        )

    @staticmethod
    def handle(
        payload: LogAssistantReadingPayload, ctx: CommandContext
    ) -> LogAssistantReadingResult:
        if ctx.actor.type != "system":
            raise CommandDenied
        question = OwnerQuestion.objects.get(pk=payload.question_id)
        lock_login(question.portal_user_id)
        if AssistantReading.objects.filter(question_id=question.id).exists():
            raise CommandError("already_read")
        refuse_if_finished(question.id)
        # The proposal is the one this reading waits as: pending, of this
        # command, by this agent, and about this question.
        if payload.proposal_id is not None:
            proposal = Proposal.objects.get(pk=payload.proposal_id)
            if (
                proposal.status != "pending"
                or proposal.command_name != POST_COMMAND
                or proposal.proposed_by_agent_id != payload.agent_id
                or proposal.payload.get("question_id") != str(question.id)
            ):
                raise CommandError("proposal_mismatch")
        # The answer is the one this agent posted to this question.
        if (
            payload.answer_id is not None
            and not AssistantAnswer.objects.filter(
                pk=payload.answer_id,
                question_id=question.id,
                agent_id=payload.agent_id,
            ).exists()
        ):
            raise CommandError("answer_mismatch")
        reading = AssistantReading.objects.create(
            company_id=ctx.company_id,
            question_id=question.id,
            agent_id=payload.agent_id,
            outcome=payload.outcome,
            disposition=payload.disposition,
            codes=list(payload.codes),
            left_out=[entry.model_dump(mode="json") for entry in payload.left_out],
            proposal_id=payload.proposal_id,
            answer_id=payload.answer_id,
            sections_sent=payload.sections_sent,
            model=payload.model,
            prompt_version=payload.prompt_version,
            input_tokens=payload.input_tokens,
            output_tokens=payload.output_tokens,
            cache_read_tokens=payload.cache_read_tokens,
            cache_write_tokens=payload.cache_write_tokens,
        )
        return LogAssistantReadingResult(reading_id=reading.id)
