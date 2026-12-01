"""withdraw_inspection_photograph: take back a photograph that was added
by mistake.

A withdrawn photograph is shown to nobody and usable for nothing. Its row
and its bytes stay: nothing here is deleted. A photograph that holds a
finding, taken back or not, or that a notice or a closing names, is not
withdrawn: it is put right through its violation. Neither is one that a
waiting proposal names, of a finding on it or of a closing from it: that
proposal would wait for good on a photograph nobody can open. What keeps
a photograph is one function, `photograph_in_use` of
`inspections/rules.py`, which the photograph's reading asks too."""

from typing import Annotated
from uuid import UUID

from django.db import models
from pydantic import BaseModel, Field

from actions.actor import CommandContext
from actions.registry import (
    ADMIN_MANAGER,
    Command,
    CommandError,
    CommandPayload,
    register,
)
from inspections.models import (
    MAX_WHY_LENGTH,
    InspectionPhotograph,
    InspectionPhotographWithdrawal,
)
from inspections.rules import is_withdrawn, photograph_in_use, uploads_off
from ledger.owner import lock_unit


class WithdrawInspectionPhotographPayload(CommandPayload):
    photograph_id: UUID
    why: Annotated[str, Field(min_length=1, max_length=MAX_WHY_LENGTH)]


class WithdrawInspectionPhotographResult(BaseModel):
    withdrawal_id: UUID


@register
class WithdrawInspectionPhotograph(Command):
    name = "withdraw_inspection_photograph"
    Payload = WithdrawInspectionPhotographPayload
    Result = WithdrawInspectionPhotographResult
    permission_roles = ADMIN_MANAGER
    # A person takes a photograph back. An agent may propose it and nothing
    # more, whatever level is set.
    agent_may_execute = False

    @staticmethod
    def references(
        payload: WithdrawInspectionPhotographPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(InspectionPhotograph, payload.photograph_id)]

    @staticmethod
    def association_of(payload: WithdrawInspectionPhotographPayload) -> UUID | None:
        association_id: UUID = InspectionPhotograph.objects.values_list(
            "round__association_id", flat=True
        ).get(pk=payload.photograph_id)
        return association_id

    @staticmethod
    def handle(
        payload: WithdrawInspectionPhotographPayload, ctx: CommandContext
    ) -> WithdrawInspectionPhotographResult:
        photograph = InspectionPhotograph.objects.get(pk=payload.photograph_id)
        lock_unit(photograph.unit_id)
        if uploads_off(ctx.actor):
            raise CommandError("uploads_off")
        if is_withdrawn(photograph.id):
            raise CommandError("already_withdrawn")
        if photograph_in_use(photograph.id):
            raise CommandError("in_use")
        withdrawal = InspectionPhotographWithdrawal.objects.create(
            company_id=ctx.company_id,
            photograph_id=photograph.id,
            why=payload.why,
            withdrawn_by_type=ctx.actor.type,
            withdrawn_by_id=ctx.actor.id,
        )
        return WithdrawInspectionPhotographResult(withdrawal_id=withdrawal.id)
