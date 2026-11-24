"""reject_proposal: turn down a command an agent proposed. A control command."""

from typing import Annotated, Literal
from uuid import UUID

from django.db import models
from django.utils import timezone
from pydantic import BaseModel, Field

from actions.actor import CommandContext
from actions.commands.approve_proposal import (
    association_of_proposal,
    deciding_staff_id,
    lock_pending_proposal,
)
from actions.models import Proposal
from actions.registry import (
    ADMIN_MANAGER_ACCOUNTANT,
    Command,
    CommandPayload,
    register,
)


class RejectProposalPayload(CommandPayload):
    proposal_id: UUID
    # Kept nowhere but the audit entry's payload.
    reason: Annotated[str, Field(max_length=2000)] | None = None


class RejectProposalResult(BaseModel):
    proposal_id: UUID
    status: Literal["rejected"]


@register
class RejectProposal(Command):
    name = "reject_proposal"
    Payload = RejectProposalPayload
    Result = RejectProposalResult
    permission_roles = ADMIN_MANAGER_ACCOUNTANT

    @staticmethod
    def references(
        payload: RejectProposalPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(Proposal, payload.proposal_id)]

    @staticmethod
    def association_of(payload: RejectProposalPayload) -> UUID | None:
        return association_of_proposal(payload.proposal_id)

    @staticmethod
    def proposal_of(payload: RejectProposalPayload) -> UUID | None:
        return payload.proposal_id

    @staticmethod
    def handle(
        payload: RejectProposalPayload, ctx: CommandContext
    ) -> RejectProposalResult:
        # Rejecting needs only this command's own roles, not the stored
        # command's: turning a proposal down runs nothing.
        staff_id = deciding_staff_id(ctx)
        proposal = lock_pending_proposal(payload.proposal_id)
        proposal.status = "rejected"
        proposal.decided_by_staff_id = staff_id
        proposal.decided_at = timezone.now()
        proposal.save(update_fields=["status", "decided_by_staff", "decided_at"])
        return RejectProposalResult(proposal_id=proposal.id, status="rejected")
