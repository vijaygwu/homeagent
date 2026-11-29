"""log_close_preparation: record what the close agent made of one open
month of an association: the steps that close it, each a proposal that
waits, or the reason a person must look first.

Only the system actor may call it. It has no staff role, and its name is
among the control commands, which keeps every agent out at every level: the
agent calls only the ledger's four commands of a close, which it can do no
more than propose, and the system records what the agent did.
"""

from typing import Annotated, Any, Literal, Self
from uuid import UUID

from django.db import models
from pydantic import BaseModel, Field, model_validator
from pydantic_core import PydanticCustomError

from actions.actor import CommandContext
from actions.models import Proposal
from actions.registry import Command, CommandError, CommandPayload, register
from agents.close_sheet import CLOSE_COMMAND, sha256_of
from agents.models import ClosePreparation
from ledger.commands.close_period import first_day_of
from ledger.models import Period
from ledger.types import Month
from tenancy.models import Association

CloseOutcome = Literal["prepared", "needs_person"]
CloseReason = Literal["prior_year_open", "not_tied", "unplaced_line", "out_of_balance"]
StepCommand = Literal[
    "match_bank_statement",
    "record_bank_item",
    "reconcile_bank_account",
    "close_period",
]
# The most steps one close can have: an association has at most two bank
# accounts, a statement at most 500 lines, each of which could be a fee or
# an interest line to record, and each account one matching and one
# reconciliation; then the close itself.
MAX_STEPS = 2 * (1 + 500 + 1) + 1


class CloseStepPayload(CommandPayload):
    """One step of a prepared close: the command, and the proposal of it."""

    command: StepCommand
    proposal_id: UUID


class LogClosePreparationPayload(CommandPayload):
    association_id: UUID
    # The open month that was prepared.
    period: Month
    # From 1: one more than the month's preparations so far.
    number: Annotated[int, Field(strict=True, ge=1, le=10**6)]
    outcome: CloseOutcome
    reason: CloseReason | None = None
    # In the order the steps are to be carried out.
    steps: Annotated[list[CloseStepPayload], Field(max_length=MAX_STEPS)]
    # What was hashed, as named values.
    sheet: dict[str, Any] | None = None
    figures_sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")] | None = None

    @model_validator(mode="after")
    def _fields_go_with_the_outcome(self) -> Self:
        """A prepared month has steps, a sheet and its hash, and no reason;
        a month that needs a person has a reason and none of the three."""
        prepared = self.outcome == "prepared"
        if prepared != bool(self.steps):
            raise PydanticCustomError(
                "steps_not_of_outcome",
                "steps are given exactly when the outcome is prepared",
            )
        if prepared != (self.sheet is not None):
            raise PydanticCustomError(
                "sheet_not_of_outcome",
                "a sheet is given exactly when the outcome is prepared",
            )
        if prepared != (self.figures_sha256 is not None):
            raise PydanticCustomError(
                "hash_not_of_outcome",
                "a hash is given exactly when the outcome is prepared",
            )
        if prepared == (self.reason is not None):
            raise PydanticCustomError(
                "reason_not_of_outcome",
                "a reason is given exactly when the outcome is needs_person",
            )
        return self


class LogClosePreparationResult(BaseModel):
    preparation_id: UUID


def has_open_preparation(association_id: UUID, period_id: UUID) -> bool:
    """Whether a month has an open preparation: one with a step whose
    proposal is pending. The runner leaves such a month as it is, and this
    command refuses to log another beside it."""
    proposal_ids = [
        step["proposal_id"]
        for steps in ClosePreparation.objects.filter(
            association_id=association_id, period_id=period_id, outcome="prepared"
        ).values_list("steps", flat=True)
        for step in steps
    ]
    return (
        bool(proposal_ids)
        and Proposal.objects.filter(pk__in=proposal_ids, status="pending").exists()
    )


def are_the_months_proposals(
    steps: list[CloseStepPayload], association_id: UUID, period: str
) -> bool:
    """Whether each step names a pending proposal of its command for that
    association, no proposal twice, and the last of them is the proposal
    to close that month: what a person who approves them in order carries
    out is then the close the preparation shows."""
    proposals = {
        proposal.id: proposal
        for proposal in Proposal.objects.filter(
            pk__in=[step.proposal_id for step in steps]
        )
    }
    if len(proposals) != len(steps):
        return False
    for step in steps:
        proposal = proposals[step.proposal_id]
        if (
            proposal.command_name != step.command
            or proposal.status != "pending"
            or proposal.association_id != association_id
        ):
            return False
    last = proposals[steps[-1].proposal_id]
    return bool(
        last.command_name == CLOSE_COMMAND
        and last.payload == {"association_id": str(association_id), "period": period}
    )


@register
class LogClosePreparation(Command):
    name = "log_close_preparation"
    Payload = LogClosePreparationPayload
    Result = LogClosePreparationResult
    # No staff role may call it. The system actor passes the permission
    # step whatever the roles are.
    permission_roles = frozenset()

    @staticmethod
    def references(
        payload: LogClosePreparationPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        named: list[tuple[type[models.Model], UUID]] = [
            (Association, payload.association_id)
        ]
        named.extend((Proposal, step.proposal_id) for step in payload.steps)
        return named

    @staticmethod
    def association_of(payload: LogClosePreparationPayload) -> UUID | None:
        return payload.association_id

    @staticmethod
    def handle(
        payload: LogClosePreparationPayload, ctx: CommandContext
    ) -> LogClosePreparationResult:
        association_id = payload.association_id
        # The month is one the ledger has, and open: a closed month has
        # nothing left to prepare.
        period = Period.objects.filter(
            association_id=association_id, first_day=first_day_of(payload.period)
        ).first()
        if period is None:
            raise CommandError("no_period")
        if period.status != "open":
            raise CommandError("period_closed")
        # A month has one open preparation at most. The runner locks the
        # association before it reads this, so two runs take turns; a
        # second row of one number is stopped by the unique key, and ends
        # `duplicate`.
        if has_open_preparation(association_id, period.id):
            raise CommandError("already_prepared")
        if payload.outcome == "prepared" and not (
            payload.sheet is not None
            and payload.figures_sha256 == sha256_of(payload.sheet)
            and are_the_months_proposals(payload.steps, association_id, payload.period)
        ):
            raise CommandError("proposal_mismatch")
        preparation = ClosePreparation.objects.create(
            company_id=ctx.company_id,
            association_id=association_id,
            period_id=period.id,
            number=payload.number,
            outcome=payload.outcome,
            reason=payload.reason,
            steps=[step.model_dump(mode="json") for step in payload.steps],
            sheet=payload.sheet,
            figures_sha256=payload.figures_sha256,
        )
        return LogClosePreparationResult(preparation_id=preparation.id)
