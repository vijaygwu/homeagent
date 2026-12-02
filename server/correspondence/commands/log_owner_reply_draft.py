"""log_owner_reply_draft: record what the Owner reply agent made of one
owner's email (docs/specs/m4-2-2-owner-reply-agent.md, "The table and its
command").

Only the system actor may call it. It has no staff role, and its name is
among the control commands, which keeps every agent out at every level: the
agent calls only the command it proposes, `finalize_owner_reply`, and the
system records what the agent did. An email is drafted once.

A draft is the agent's record: the association whose sections were sent,
the home whose sheet was sent or none, the proposal that waits for a
person or why none does, the parts of the reply that code left out, each
with the rule it broke, and the points the reply left for a person. The
draft's own parts are not here: they are the stored payload of the
proposal. A stored reason holds no character of an email or of a reply.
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
from correspondence.models import (
    MAX_DRAFT_MODEL_LENGTH,
    MAX_DRAFT_REASON_LENGTH,
    MAX_LEFT_OPEN,
    MAX_OPEN_POINT_LENGTH,
    MAX_PARTS,
    MAX_POINT_LENGTH,
    OwnerEmail,
    OwnerEmailHandling,
    OwnerReplyDraft,
)
from tenancy.models import Association, Unit

# The command a draft's proposal is of.
FINALIZE_COMMAND = "finalize_owner_reply"

OwnerDraftOutcome = Literal["proposed", "needs_person"]
OwnerDraftDisposition = Literal[
    "drafted",
    "nothing_to_cite",
    "nothing_usable",
    "invalid_answer",
    "refused",
    "truncated",
    "unparsed",
    "too_large",
    "tag_in_text",
    "blocked",
]
UnusablePartRule = Literal[
    "unusable_text",
    "no_source",
    "malformed_source",
    "unknown_source",
    "unpaired_quotation",
    "false_quotation",
    "unquoted_section",
    "figure_not_stated",
    "uncited_figure",
    "stray_digit",
]
DraftReason = Annotated[str, Field(min_length=1, max_length=MAX_DRAFT_REASON_LENGTH)]
DraftModelName = Annotated[str, Field(min_length=1, max_length=MAX_DRAFT_MODEL_LENGTH)]
# A count of tokens: an integer, zero or more.
DraftTokens = Annotated[int, Field(strict=True, ge=0, le=10**12)]
# How many sections in force the request held: what the column can hold.
SectionsSent = Annotated[int, Field(strict=True, ge=0, le=32_767)]
# A point the reply left for a person, in the model's words: 1 to 200
# characters.
OpenPoint = Annotated[str, Field(min_length=1, max_length=MAX_OPEN_POINT_LENGTH)]


class UnusablePartPayload(CommandPayload):
    """One part of a reply that code left out: its place among the reply's
    parts, counted from 1, the rule it broke, and its point where that was
    a usable text."""

    part: Annotated[int, Field(strict=True, ge=1, le=MAX_PARTS)]
    rule: UnusablePartRule
    point: Annotated[str, Field(min_length=1, max_length=MAX_POINT_LENGTH)] | None = (
        None
    )


class LogOwnerReplyDraftPayload(CommandPayload):
    email_id: UUID
    agent_id: UUID
    # The association whose sections were sent, or would have been.
    association_id: UUID
    # The home whose sheet was sent, or none.
    unit_id: UUID | None = None
    sections_sent: SectionsSent
    outcome: OwnerDraftOutcome
    disposition: OwnerDraftDisposition
    proposal_id: UUID | None = None
    reason: DraftReason | None = None
    # In the order of the reply's parts.
    unusable: Annotated[list[UnusablePartPayload], Field(max_length=MAX_PARTS)]
    left_open: Annotated[list[OpenPoint], Field(max_length=MAX_LEFT_OPEN)]
    model: DraftModelName
    prompt_version: DraftModelName
    input_tokens: DraftTokens
    output_tokens: DraftTokens
    cache_read_tokens: DraftTokens
    cache_write_tokens: DraftTokens

    @model_validator(mode="after")
    def _fields_go_with_the_outcome(self) -> Self:
        """The outcome is `proposed` exactly when the disposition is
        `drafted`, a proposal is named exactly when the outcome is
        `proposed`, a reason is given exactly when it is `needs_person`,
        and the parts that were left out are listed once each, in the
        order of the parts."""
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
        places = [entry.part for entry in self.unusable]
        if places != sorted(set(places)):
            raise PydanticCustomError(
                "unusable_out_of_order",
                "the parts left out are listed once each, in the order of the parts",
            )
        return self


class LogOwnerReplyDraftResult(BaseModel):
    draft_id: UUID


@register
class LogOwnerReplyDraft(Command):
    name = "log_owner_reply_draft"
    Payload = LogOwnerReplyDraftPayload
    Result = LogOwnerReplyDraftResult
    # No staff role may call it. The system actor passes the permission
    # step whatever the roles are.
    permission_roles = frozenset()

    @staticmethod
    def references(
        payload: LogOwnerReplyDraftPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        named: list[tuple[type[models.Model], UUID]] = [
            (OwnerEmail, payload.email_id),
            (Agent, payload.agent_id),
            (Association, payload.association_id),
        ]
        if payload.unit_id is not None:
            named.append((Unit, payload.unit_id))
        if payload.proposal_id is not None:
            named.append((Proposal, payload.proposal_id))
        return named

    @staticmethod
    def association_of(payload: LogOwnerReplyDraftPayload) -> UUID | None:
        return payload.association_id

    @staticmethod
    def handle(
        payload: LogOwnerReplyDraftPayload, ctx: CommandContext
    ) -> LogOwnerReplyDraftResult:
        # 1. An email is finished once, and a finished email is not
        # drafted.
        if OwnerEmailHandling.objects.filter(email_id=payload.email_id).exists():
            raise CommandError("already_finished")
        # 2. An email is drafted once. Two drafts of one email that
        # overlap are stopped by the unique key, and the second ends
        # `duplicate`.
        if OwnerReplyDraft.objects.filter(email_id=payload.email_id).exists():
            raise CommandError("already_drafted")
        # 3. The home is a home of the association. The database holds it
        # too, by a key of the draft's row; this refusal comes first, with
        # a code of its own.
        if (
            payload.unit_id is not None
            and not Unit.objects.filter(
                pk=payload.unit_id, association_id=payload.association_id
            ).exists()
        ):
            raise CommandError("wrong_association")
        # 4. The proposal is the one this draft waits as: a pending
        # proposal of `finalize_owner_reply`, by this agent, whose stored
        # payload names this email.
        if payload.proposal_id is not None:
            proposal = Proposal.objects.get(pk=payload.proposal_id)
            if (
                proposal.status != "pending"
                or proposal.command_name != FINALIZE_COMMAND
                or proposal.proposed_by_agent_id != payload.agent_id
                or proposal.payload.get("email_id") != str(payload.email_id)
            ):
                raise CommandError("proposal_mismatch")
        draft = OwnerReplyDraft.objects.create(
            company_id=ctx.company_id,
            email_id=payload.email_id,
            agent_id=payload.agent_id,
            association_id=payload.association_id,
            unit_id=payload.unit_id,
            sections_sent=payload.sections_sent,
            outcome=payload.outcome,
            disposition=payload.disposition,
            proposal_id=payload.proposal_id,
            reason=payload.reason,
            unusable=[entry.model_dump(mode="json") for entry in payload.unusable],
            left_open=list(payload.left_open),
            model=payload.model,
            prompt_version=payload.prompt_version,
            input_tokens=payload.input_tokens,
            output_tokens=payload.output_tokens,
            cache_read_tokens=payload.cache_read_tokens,
            cache_write_tokens=payload.cache_write_tokens,
        )
        return LogOwnerReplyDraftResult(draft_id=draft.id)
