"""log_photograph_reading: record what the Inspection agent made of one
photograph (docs/specs/m4-7-2-photograph-reading.md).

Only the system actor may call it. It has no staff role, and its name is
among the control commands, which keeps every agent out at every level:
the agent calls only the command it proposes, and the system records what
the agent did. A photograph is read once.

A reading is the agent's record that it looked, kept apart from any
person's word. It holds the rule lines the picture was held against, each
with the digest of the words that were sent, and the proposals of a
finding the runner made for it.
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
from inspections.models import (
    MAX_MODEL_LENGTH,
    MAX_READING_REASON_LENGTH,
    MAX_RULES_SENT,
    NEEDS_PERSON,
    NOTHING_FOUND,
    PROPOSED,
    READ_FINDINGS,
    READ_NOTHING,
    InspectionPhotograph,
    InspectionRule,
    PhotographReading,
    PhotographReadingProposal,
    PhotographReadingRule,
)
from inspections.status import FINDING_COMMAND
from ledger.owner import lock_unit

ReadingOutcome = Literal["nothing_found", "proposed", "needs_person"]
ReadingDisposition = Literal[
    "read_nothing",
    "read_findings",
    "declined",
    "no_number",
    "wrong_number",
    "invalid_answer",
    "refused",
    "truncated",
    "unparsed",
    "too_large",
    "rejected_picture",
    "blocked",
]
RuleKind = Literal["lawn", "trash_containers", "vehicles", "weeds", "mildew", "mailbox"]
# The digits read on the home: 1 to 20 of 0 to 9.
NumberSeen = Annotated[str, Field(pattern=r"^[0-9]{1,20}$")]
Reason = Annotated[str, Field(min_length=1, max_length=MAX_READING_REASON_LENGTH)]
ModelName = Annotated[str, Field(min_length=1, max_length=MAX_MODEL_LENGTH)]
# A count of tokens: an integer, zero or more.
Tokens = Annotated[int, Field(strict=True, ge=0, le=10**12)]
# A digest of a rule's words: 64 hexadecimal characters in lower case.
Sha256 = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class ReadingRulePayload(CommandPayload):
    """One rule line the reading was held against."""

    kind: RuleKind
    rule_id: UUID
    text_sha256: Sha256


class ReadingProposalPayload(CommandPayload):
    """One finding the reading led to."""

    kind: RuleKind
    proposal_id: UUID


class LogPhotographReadingPayload(CommandPayload):
    photograph_id: UUID
    agent_id: UUID
    outcome: ReadingOutcome
    disposition: ReadingDisposition
    # How many rule lines in force the runner read for the request,
    # whether the request was sent or not. They are `rules`.
    rules_sent: Annotated[int, Field(strict=True, ge=0, le=MAX_RULES_SENT)]
    number_seen: NumberSeen | None = None
    reason: Reason | None = None
    model: ModelName
    prompt_version: ModelName
    input_tokens: Tokens
    output_tokens: Tokens
    cache_read_tokens: Tokens
    cache_write_tokens: Tokens
    rules: Annotated[list[ReadingRulePayload], Field(max_length=MAX_RULES_SENT)]
    proposals: Annotated[list[ReadingProposalPayload], Field(max_length=MAX_RULES_SENT)]

    @model_validator(mode="after")
    def _fields_go_with_the_outcome(self) -> Self:
        """The outcome is `nothing_found` exactly for `read_nothing` and
        `proposed` exactly for `read_findings`; a reason is given exactly
        when a person must look; `rules` are as many as `rules_sent`, one
        for a kind at most; a proposal is of a kind that was sent, one for
        a kind at most; a reading that proposed names one at least, one
        that found nothing none, and of the others only one that was
        blocked may name the proposals made before it was."""
        if (self.outcome == NOTHING_FOUND) != (self.disposition == READ_NOTHING) or (
            self.outcome == PROPOSED
        ) != (self.disposition == READ_FINDINGS):
            raise PydanticCustomError(
                "disposition_not_of_outcome",
                "the outcome is nothing_found exactly for read_nothing and "
                "proposed exactly for read_findings",
            )
        if (self.outcome == NEEDS_PERSON) != (self.reason is not None):
            raise PydanticCustomError(
                "reason_not_of_outcome",
                "a reason is given exactly when the outcome is needs_person",
            )
        kinds = [rule.kind for rule in self.rules]
        if len(kinds) != self.rules_sent or len(set(kinds)) != len(kinds):
            raise PydanticCustomError(
                "rules_not_as_sent",
                "the rule lines are as many as rules_sent, one for a kind at most",
            )
        proposed = [proposal.kind for proposal in self.proposals]
        if len(set(proposed)) != len(proposed) or not set(proposed) <= set(kinds):
            raise PydanticCustomError(
                "proposals_not_of_rules",
                "a proposal is of a kind that was sent, one for a kind at most",
            )
        if self.outcome == PROPOSED:
            allowed = bool(proposed)
        else:
            allowed = not proposed or self.disposition == "blocked"
        if not allowed:
            raise PydanticCustomError(
                "proposals_not_of_outcome",
                "a reading that proposed names a proposal, and no other names "
                "one but a reading that was blocked",
            )
        return self


class LogPhotographReadingResult(BaseModel):
    reading_id: UUID


@register
class LogPhotographReading(Command):
    name = "log_photograph_reading"
    Payload = LogPhotographReadingPayload
    Result = LogPhotographReadingResult
    # No staff role may call it. The system actor passes the permission
    # step whatever the roles are.
    permission_roles = frozenset()

    @staticmethod
    def references(
        payload: LogPhotographReadingPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [
            (InspectionPhotograph, payload.photograph_id),
            (Agent, payload.agent_id),
            *((InspectionRule, rule.rule_id) for rule in payload.rules),
            *((Proposal, proposal.proposal_id) for proposal in payload.proposals),
        ]

    @staticmethod
    def association_of(payload: LogPhotographReadingPayload) -> UUID | None:
        association_id: UUID = InspectionPhotograph.objects.values_list(
            "round__association_id", flat=True
        ).get(pk=payload.photograph_id)
        return association_id

    @staticmethod
    def handle(
        payload: LogPhotographReadingPayload, ctx: CommandContext
    ) -> LogPhotographReadingResult:
        photograph = InspectionPhotograph.objects.select_related("round").get(
            pk=payload.photograph_id
        )
        lock_unit(photograph.unit_id)
        # A photograph is read once. Two readings of one photograph that
        # overlap are stopped by the unique key, and the second ends
        # `duplicate`.
        if PhotographReading.objects.filter(photograph_id=photograph.id).exists():
            raise CommandError("already_read")
        # A rule line is one of the photograph's association and of the
        # kind it is named for, and a proposal is one of a finding of that
        # kind on this photograph: the record names nothing else.
        lines = InspectionRule.objects.in_bulk([rule.rule_id for rule in payload.rules])
        for rule in payload.rules:
            line = lines[rule.rule_id]
            if (
                line.kind != rule.kind
                or line.association_id != photograph.round.association_id
            ):
                raise CommandError("rule_mismatch")
        made = Proposal.objects.in_bulk(
            [proposal.proposal_id for proposal in payload.proposals]
        )
        for proposal in payload.proposals:
            row = made[proposal.proposal_id]
            if (
                row.command_name != FINDING_COMMAND
                or row.payload.get("photograph_id") != str(photograph.id)
                or row.payload.get("kind") != proposal.kind
            ):
                raise CommandError("proposal_mismatch")
        reading = PhotographReading.objects.create(
            company_id=ctx.company_id,
            photograph_id=photograph.id,
            agent_id=payload.agent_id,
            outcome=payload.outcome,
            disposition=payload.disposition,
            rules_sent=payload.rules_sent,
            number_seen=payload.number_seen,
            reason=payload.reason,
            model=payload.model,
            prompt_version=payload.prompt_version,
            input_tokens=payload.input_tokens,
            output_tokens=payload.output_tokens,
            cache_read_tokens=payload.cache_read_tokens,
            cache_write_tokens=payload.cache_write_tokens,
        )
        PhotographReadingRule.objects.bulk_create(
            PhotographReadingRule(
                company_id=ctx.company_id,
                reading_id=reading.id,
                kind=rule.kind,
                rule_id=rule.rule_id,
                text_sha256=rule.text_sha256,
            )
            for rule in payload.rules
        )
        PhotographReadingProposal.objects.bulk_create(
            PhotographReadingProposal(
                company_id=ctx.company_id,
                reading_id=reading.id,
                kind=proposal.kind,
                proposal_id=proposal.proposal_id,
            )
            for proposal in payload.proposals
        )
        return LogPhotographReadingResult(reading_id=reading.id)
