"""bill_assessment: bill one unit its assessment for a period."""

from typing import Annotated, Self
from uuid import UUID

from django.db import models
from pydantic import BaseModel, Field, model_validator
from pydantic_core import PydanticCustomError

from actions.actor import CommandContext
from actions.commands.set_ownership import association_of_unit
from actions.registry import Cents, Command, CommandPayload, IsoDate, register
from ledger.applications import OpenCharge, plan_applications
from ledger.commands import ADMIN_ACCOUNTANT
from ledger.models import PERIOD_LABEL_PATTERN, OwnerCharge
from ledger.owner import (
    accounts_by_role,
    applied_on,
    lock_unit,
    post_prepaid_applications,
    record_applications,
    unapplied_payments,
)
from ledger.posting import Line, post_entry
from ledger.types import PositiveCents
from tenancy.models import Unit

# What the charge is for: `2025-01`, `2025-Q1` or `2025`.
PeriodLabel = Annotated[str, Field(pattern=PERIOD_LABEL_PATTERN)]


class BillAssessmentPayload(CommandPayload):
    unit_id: UUID
    period_label: PeriodLabel
    due_date: IsoDate
    amount_cents: PositiveCents
    # The part of the amount billed for the reserve fund.
    reserve_cents: Cents

    @model_validator(mode="after")
    def _reserve_is_part_of_the_amount(self) -> Self:
        if self.reserve_cents > self.amount_cents:
            raise PydanticCustomError(
                "reserve_exceeds_amount", "reserve_cents must not exceed amount_cents"
            )
        return self


class BillAssessmentResult(BaseModel):
    charge_id: UUID
    entry_id: UUID
    # What the unit's earlier payments settled of this charge.
    applied_cents: int


@register
class BillAssessment(Command):
    name = "bill_assessment"
    Payload = BillAssessmentPayload
    Result = BillAssessmentResult
    permission_roles = ADMIN_ACCOUNTANT

    @staticmethod
    def references(
        payload: BillAssessmentPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(Unit, payload.unit_id)]

    @staticmethod
    def association_of(payload: BillAssessmentPayload) -> UUID | None:
        return association_of_unit(payload.unit_id)

    @staticmethod
    def handle(
        payload: BillAssessmentPayload, ctx: CommandContext
    ) -> BillAssessmentResult:
        unit = lock_unit(payload.unit_id)
        accounts = accounts_by_role(unit.association_id)
        due_date = payload.due_date
        amount_cents, reserve_cents = payload.amount_cents, payload.reserve_cents

        # The unit's unapplied payments settle the new charge, oldest first.
        planned = plan_applications(
            [OpenCharge(None, due_date, amount_cents)], unapplied_payments(unit.id)
        )

        # The receivable is held in the operating fund. The reserve share is
        # revenue of the reserve fund, and the operating fund owes it to the
        # reserve fund until cash is moved.
        lines = [Line(accounts["assessments_receivable"], amount_cents, unit.id)]
        if amount_cents > reserve_cents:
            lines.append(
                Line(
                    accounts["operating_assessment_revenue"],
                    reserve_cents - amount_cents,
                )
            )
        if reserve_cents > 0:
            lines += [
                Line(accounts["due_to_reserve"], -reserve_cents),
                Line(accounts["due_from_operating"], reserve_cents),
                Line(accounts["reserve_assessment_revenue"], -reserve_cents),
            ]
        # Money received on or before the due date has been sitting in
        # prepaid; on the due date it settles the charge, in this entry.
        applied_when_due = applied_on(planned, due_date)
        if applied_when_due > 0:
            lines += [
                Line(accounts["prepaid_assessments"], applied_when_due, unit.id),
                Line(accounts["assessments_receivable"], -applied_when_due, unit.id),
            ]
        entry = post_entry(
            ctx,
            association_id=unit.association_id,
            entry_date=due_date,
            kind="assessment",
            memo=f"Assessment {payload.period_label}",
            command_name=BillAssessment.name,
            lines=lines,
        )
        # Money received after the due date settles the charge on the day it
        # arrived.
        entries = {
            due_date: entry,
            **post_prepaid_applications(
                ctx,
                unit=unit,
                accounts=accounts,
                command_name=BillAssessment.name,
                planned=planned,
                recorded_on=due_date,
            ),
        }

        # A second charge for the same unit, kind and period label fails
        # here on the unique key: the call ends `duplicate` and the entries
        # above are rolled back with it.
        charge = OwnerCharge.objects.create(
            company_id=ctx.company_id,
            association_id=unit.association_id,
            unit_id=unit.id,
            kind="assessment",
            period_label=payload.period_label,
            due_date=due_date,
            amount_cents=amount_cents,
            reserve_cents=reserve_cents,
            entry=entry,
        )
        record_applications(
            ctx, unit=unit, planned=planned, new_charge_id=charge.id, entries=entries
        )
        return BillAssessmentResult(
            charge_id=charge.id,
            entry_id=entry.id,
            applied_cents=sum(plan.amount_cents for plan in planned),
        )
