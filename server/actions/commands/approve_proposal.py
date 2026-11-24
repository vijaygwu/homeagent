"""approve_proposal: run a command an agent proposed. A control command."""

from typing import Any, Literal
from uuid import UUID

from django.db import models
from django.utils import timezone
from pydantic import BaseModel, ValidationError

from accounts.models import StaffUser
from actions.actor import CommandContext
from actions.models import Proposal
from actions.registry import (
    ADMIN_MANAGER_ACCOUNTANT,
    Command,
    CommandDenied,
    CommandError,
    CommandPayload,
    get_command,
    payload_error_detail,
    references_exist,
    register,
)
from audit.models import AuditEntry


class ApproveProposalPayload(CommandPayload):
    proposal_id: UUID


class ApproveProposalResult(BaseModel):
    proposal_id: UUID
    status: Literal["approved"]
    # The stored command's own result.
    result: dict[str, Any]


def association_of_proposal(proposal_id: UUID) -> UUID | None:
    """The association a proposal concerns, or None for the whole company."""
    association_id: UUID | None = Proposal.objects.values_list(
        "association_id", flat=True
    ).get(pk=proposal_id)
    return association_id


def deciding_staff_id(ctx: CommandContext) -> UUID:
    """The staff user deciding a proposal. A system actor is refused: it has
    no staff user to record as the decider."""
    if ctx.actor.type != "staff" or ctx.actor.id is None:
        raise CommandDenied
    return ctx.actor.id


def lock_pending_proposal(proposal_id: UUID) -> Proposal:
    """Lock a proposal for a decision.

    Shared by approval and rejection. Both take the row lock, so when the two
    race, the second to get it finds the proposal already decided.
    """
    proposal = Proposal.objects.select_for_update().get(pk=proposal_id)
    if proposal.status != "pending":
        raise CommandError("proposal_not_pending")
    return proposal


@register
class ApproveProposal(Command):
    name = "approve_proposal"
    Payload = ApproveProposalPayload
    Result = ApproveProposalResult
    permission_roles = ADMIN_MANAGER_ACCOUNTANT

    @staticmethod
    def references(
        payload: ApproveProposalPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(Proposal, payload.proposal_id)]

    @staticmethod
    def association_of(payload: ApproveProposalPayload) -> UUID | None:
        return association_of_proposal(payload.proposal_id)

    @staticmethod
    def proposal_of(payload: ApproveProposalPayload) -> UUID | None:
        return payload.proposal_id

    @staticmethod
    def handle(
        payload: ApproveProposalPayload, ctx: CommandContext
    ) -> ApproveProposalResult:
        staff_id = deciding_staff_id(ctx)
        proposal = lock_pending_proposal(payload.proposal_id)
        stored = get_command(proposal.command_name)

        # The approver must be allowed to run the stored command themselves.
        role = (
            StaffUser.objects.filter(pk=staff_id, is_active=True)
            .values_list("role", flat=True)
            .first()
        )
        if role not in stored.permission_roles:
            raise CommandDenied

        # The stored payload was valid when it was proposed. The world may
        # have changed since, so it is checked again. Whatever fails here
        # ends the approval with the stored command's own outcome, and this
        # block's rollback leaves the proposal pending.
        try:
            stored_payload = stored.Payload.model_validate(proposal.payload)
        except ValidationError as exc:
            raise CommandError(
                "validation_error", payload_error_detail(exc.errors())
            ) from exc
        if not references_exist(stored, stored_payload):
            raise CommandError("not_found")
        result = stored.handle(stored_payload, ctx).model_dump(mode="json")

        # The stored command ran, so it gets its own audit entry: the
        # approving staff user as actor, and no idempotency key of its own.
        AuditEntry.objects.create(
            company_id=ctx.company_id,
            association_id=stored.association_of(stored_payload),
            actor_type=ctx.actor.type,
            actor_id=staff_id,
            command_name=stored.name,
            payload=stored_payload.model_dump(mode="json"),
            outcome="executed",
            proposal_id=proposal.id,
            request_id=ctx.request_id,
        )

        proposal.status = "approved"
        proposal.decided_by_staff_id = staff_id
        proposal.decided_at = timezone.now()
        proposal.save(update_fields=["status", "decided_by_staff", "decided_at"])
        return ApproveProposalResult(
            proposal_id=proposal.id, status="approved", result=result
        )
