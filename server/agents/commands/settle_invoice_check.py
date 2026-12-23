"""settle_invoice_check: who was right where a person's check and the
agent's answer differ (docs/specs/a1-agent-track-record.md).

The one who checked may rule. Another person may rule once more, and
otherwise: the second ruling stands, and both are kept. A ruling changes
the record alone: it moves no proposal and no bill.

Only a person carries it out. An agent can never call it, and the system
actor is refused.
"""

from uuid import UUID

from django.db import models
from pydantic import BaseModel

from actions.actor import CommandContext
from actions.registry import (
    ADMIN_MANAGER_ACCOUNTANT,
    Command,
    CommandError,
    CommandPayload,
    register,
)
from agents import checks, handling
from agents.checks import Verdict
from agents.models import InvoiceCheck, InvoiceCheckRuling


class SettleInvoiceCheckPayload(CommandPayload):
    check_id: UUID
    verdict: Verdict


class SettleInvoiceCheckResult(BaseModel):
    ruling_id: UUID


@register
class SettleInvoiceCheck(Command):
    name = "settle_invoice_check"
    Payload = SettleInvoiceCheckPayload
    Result = SettleInvoiceCheckResult
    permission_roles = ADMIN_MANAGER_ACCOUNTANT
    # A ruling is what a person says of the agent's work.
    agent_may_execute = False

    # `association_of` stays the base's None: a ruling concerns the agent's
    # record and no association.

    @staticmethod
    def references(
        payload: SettleInvoiceCheckPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(InvoiceCheck, payload.check_id)]

    @staticmethod
    def handle(
        payload: SettleInvoiceCheckPayload, ctx: CommandContext
    ) -> SettleInvoiceCheckResult:
        staff_id = handling.person(ctx)
        checks.lock_record()
        check = InvoiceCheck.objects.get(pk=payload.check_id)
        if not check.differs:
            raise CommandError("nothing_to_settle")
        rulings = list(
            InvoiceCheckRuling.objects.filter(invoice_check_id=check.id).order_by(
                "number"
            )
        )
        if len(rulings) > 1:
            raise CommandError("already_settled")
        if rulings:
            if rulings[0].staff_user_id == staff_id:
                raise CommandError("same_person")
            if rulings[0].verdict == payload.verdict:
                raise CommandError("same_verdict")
        row = InvoiceCheckRuling.objects.create(
            company_id=ctx.company_id,
            invoice_check_id=check.id,
            number=len(rulings) + 1,
            verdict=payload.verdict,
            staff_user_id=staff_id,
        )
        return SettleInvoiceCheckResult(ruling_id=row.id)
