"""log_invoice_coding: record what the invoice agent made of one email.

Only the system actor may call it. It has no staff role, and its name is
among the control commands, which keeps every agent out at every level: the
agent calls only the business command it proposes, and the system records
what the agent did.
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
    MAX_MODEL_LENGTH,
    MAX_REASON_LENGTH,
    InboundEmail,
    InvoiceCoding,
)

CodingOutcome = Literal["proposed", "needs_person"]
CodingDisposition = Literal[
    "coded",
    "declined",
    "invalid_answer",
    "refused",
    "truncated",
    "unparsed",
    "blocked",
]
Reason = Annotated[str, Field(min_length=1, max_length=MAX_REASON_LENGTH)]
ModelName = Annotated[str, Field(min_length=1, max_length=MAX_MODEL_LENGTH)]
# A count of tokens: an integer, zero or more.
Tokens = Annotated[int, Field(strict=True, ge=0, le=10**12)]


class LogInvoiceCodingPayload(CommandPayload):
    email_id: UUID
    agent_id: UUID
    outcome: CodingOutcome
    disposition: CodingDisposition
    proposal_id: UUID | None = None
    reason: Reason | None = None
    model: ModelName
    prompt_version: ModelName
    input_tokens: Tokens
    output_tokens: Tokens
    cache_read_tokens: Tokens
    cache_write_tokens: Tokens

    @model_validator(mode="after")
    def _fields_go_with_the_outcome(self) -> Self:
        """A proposal is named exactly when the outcome is `proposed`, a
        reason is given exactly when it is `needs_person`, and the outcome
        is `proposed` exactly when the disposition is `coded`."""
        proposed = self.outcome == "proposed"
        if proposed != (self.disposition == "coded"):
            raise PydanticCustomError(
                "disposition_not_of_outcome",
                "the outcome is proposed exactly when the disposition is coded",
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
        return self


class LogInvoiceCodingResult(BaseModel):
    coding_id: UUID


@register
class LogInvoiceCoding(Command):
    name = "log_invoice_coding"
    Payload = LogInvoiceCodingPayload
    Result = LogInvoiceCodingResult
    # No staff role may call it. The system actor passes the permission
    # step whatever the roles are.
    permission_roles = frozenset()

    @staticmethod
    def references(
        payload: LogInvoiceCodingPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        named: list[tuple[type[models.Model], UUID]] = [
            (InboundEmail, payload.email_id),
            (Agent, payload.agent_id),
        ]
        if payload.proposal_id is not None:
            named.append((Proposal, payload.proposal_id))
        return named

    @staticmethod
    def handle(
        payload: LogInvoiceCodingPayload, ctx: CommandContext
    ) -> LogInvoiceCodingResult:
        # An email is coded once. Two codings of one email that overlap are
        # stopped by the unique key, and the second ends `duplicate`.
        if InvoiceCoding.objects.filter(email_id=payload.email_id).exists():
            raise CommandError("already_coded")
        coding = InvoiceCoding.objects.create(
            company_id=ctx.company_id,
            email_id=payload.email_id,
            agent_id=payload.agent_id,
            outcome=payload.outcome,
            disposition=payload.disposition,
            proposal_id=payload.proposal_id,
            reason=payload.reason,
            model=payload.model,
            prompt_version=payload.prompt_version,
            input_tokens=payload.input_tokens,
            output_tokens=payload.output_tokens,
            cache_read_tokens=payload.cache_read_tokens,
            cache_write_tokens=payload.cache_write_tokens,
        )
        return LogInvoiceCodingResult(coding_id=coding.id)
