"""log_invoice_coding: record what the invoice agent made of one email.

Only the system actor may call it. It has no staff role, and its name is
among the control commands, which keeps every agent out at every level: the
agent calls only the business command it proposes, and the system records
what the agent did.
"""

from typing import Annotated, Any, Literal, Self
from uuid import UUID

from django.db import models
from pydantic import (
    BaseModel,
    Field,
    SerializerFunctionWrapHandler,
    model_serializer,
    model_validator,
)
from pydantic_core import PydanticCustomError

from actions.actor import CommandContext
from actions.draw import drawn as is_drawn
from actions.models import Agent, Proposal
from actions.registry import (
    Command,
    CommandError,
    CommandPayload,
    register,
)
from agents.handling import agent_key
from agents.model import STAND_IN_MODEL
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

# The payload's field that came after calls were stored, left out of what is
# stored and hashed where it is not given (due day rule 3).
LATER_FIELDS = ("drawn",)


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
    # Whether the proposal was picked for a blind check; none for a coding
    # that is no part of any record of checks.
    drawn: bool | None = None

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

    @model_serializer(mode="wrap")
    def _as_stored(self, handler: SerializerFunctionWrapHandler) -> dict[str, Any]:
        """What is stored and hashed. A field this payload gained after
        calls were stored is left out where it was not given, so that the
        hash of an earlier call is the one it was (due day rule 3)."""
        dumped: dict[str, Any] = handler(self)
        for name in LATER_FIELDS:
            if dumped.get(name) is None:
                dumped.pop(name, None)
        return dumped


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
        # Nobody hands in a draw of their own: it is the one the server's
        # secret gives for the agent's own call. The stand-in is no agent to
        # be judged, and the demo's step picks its emails by hand. A coding
        # that proposed nothing has no answer to check.
        if payload.drawn is not None:
            if payload.model != STAND_IN_MODEL and payload.drawn != is_drawn(
                ctx.company_id, agent_key(payload.email_id)
            ):
                raise CommandError("wrong_draw")
            if payload.drawn and payload.outcome != "proposed":
                raise CommandError("wrong_draw")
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
            drawn=payload.drawn,
        )
        return LogInvoiceCodingResult(coding_id=coding.id)
