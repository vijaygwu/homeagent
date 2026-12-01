"""log_closing_proposal: record a closing the Inspection agent's runner
proposed (docs/specs/m4-7-2-photograph-reading.md).

Only the system actor may call it. It has no staff role, and its name is
among the control commands, which keeps every agent out at every level:
the agent calls only `close_violation`, which is proposed, and the system
records that the runner proposed it. A closing is proposed from a
photograph once: one that was proposed and rejected is not proposed again
from it.
"""

from uuid import UUID

from django.db import models
from pydantic import BaseModel

from actions.actor import CommandContext
from actions.models import Agent, Proposal
from actions.registry import (
    Command,
    CommandError,
    CommandPayload,
    register,
)
from inspections.models import (
    InspectionPhotograph,
    Violation,
    ViolationClosingProposal,
)
from inspections.status import CLOSING_COMMAND
from ledger.owner import lock_unit


class LogClosingProposalPayload(CommandPayload):
    violation_id: UUID
    # The photograph the closing was proposed from.
    photograph_id: UUID
    agent_id: UUID
    # The proposal of `close_violation`.
    proposal_id: UUID


class LogClosingProposalResult(BaseModel):
    closing_proposal_id: UUID


@register
class LogClosingProposal(Command):
    name = "log_closing_proposal"
    Payload = LogClosingProposalPayload
    Result = LogClosingProposalResult
    # No staff role may call it. The system actor passes the permission
    # step whatever the roles are.
    permission_roles = frozenset()

    @staticmethod
    def references(
        payload: LogClosingProposalPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [
            (Violation, payload.violation_id),
            (InspectionPhotograph, payload.photograph_id),
            (Agent, payload.agent_id),
            (Proposal, payload.proposal_id),
        ]

    @staticmethod
    def association_of(payload: LogClosingProposalPayload) -> UUID | None:
        association_id: UUID = Violation.objects.values_list(
            "association_id", flat=True
        ).get(pk=payload.violation_id)
        return association_id

    @staticmethod
    def handle(
        payload: LogClosingProposalPayload, ctx: CommandContext
    ) -> LogClosingProposalResult:
        violation = Violation.objects.get(pk=payload.violation_id)
        lock_unit(violation.unit_id)
        # A closing is proposed from a photograph once. Two that overlap
        # are stopped by the unique key, and the second ends `duplicate`.
        if ViolationClosingProposal.objects.filter(
            violation_id=violation.id, photograph_id=payload.photograph_id
        ).exists():
            raise CommandError("already_proposed")
        # The proposal is one to close this violation from this
        # photograph: the record names nothing else.
        proposal = Proposal.objects.get(pk=payload.proposal_id)
        if (
            proposal.command_name != CLOSING_COMMAND
            or proposal.payload.get("violation_id") != str(violation.id)
            or proposal.payload.get("photograph_id") != str(payload.photograph_id)
        ):
            raise CommandError("proposal_mismatch")
        row = ViolationClosingProposal.objects.create(
            company_id=ctx.company_id,
            violation_id=violation.id,
            photograph_id=payload.photograph_id,
            agent_id=payload.agent_id,
            proposal_id=payload.proposal_id,
        )
        return LogClosingProposalResult(closing_proposal_id=row.id)
