"""record_owner_payment: record money received from a unit's owner and apply
it to what the unit owes."""

from typing import Literal
from uuid import UUID

from django.db import models
from pydantic import BaseModel

from actions.actor import CommandContext
from actions.commands.set_ownership import association_of_unit
from actions.registry import Command, CommandPayload, IsoDate, Text, register
from ledger.applications import UnappliedPayment, plan_applications
from ledger.commands import ADMIN_ACCOUNTANT
from ledger.models import OwnerPayment
from ledger.owner import (
    accounts_by_role,
    applied_on,
    lock_unit,
    open_charges,
    post_prepaid_applications,
    record_applications,
)
from ledger.posting import Line, post_entry
from ledger.types import PositiveCents
from tenancy.models import Unit

PaymentMethod = Literal["ach", "check", "card"]


class RecordOwnerPaymentPayload(CommandPayload):
    unit_id: UUID
    received_date: IsoDate
    amount_cents: PositiveCents
    method: PaymentMethod
    # The payer's own reference, such as a check number.
    reference: Text | None = None


class RecordOwnerPaymentResult(BaseModel):
    payment_id: UUID
    entry_id: UUID
    # Everything applied to any charge, whenever it takes effect.
    applied_cents: int
    # What remains unapplied, waiting for a charge.
    prepaid_cents: int


@register
class RecordOwnerPayment(Command):
    name = "record_owner_payment"
    Payload = RecordOwnerPaymentPayload
    Result = RecordOwnerPaymentResult
    permission_roles = ADMIN_ACCOUNTANT

    @staticmethod
    def references(
        payload: RecordOwnerPaymentPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(Unit, payload.unit_id)]

    @staticmethod
    def association_of(payload: RecordOwnerPaymentPayload) -> UUID | None:
        return association_of_unit(payload.unit_id)

    @staticmethod
    def handle(
        payload: RecordOwnerPaymentPayload, ctx: CommandContext
    ) -> RecordOwnerPaymentResult:
        unit = lock_unit(payload.unit_id)
        accounts = accounts_by_role(unit.association_id)
        received_date, amount_cents = payload.received_date, payload.amount_cents

        # The payment settles the unit's open charges, oldest first, until it
        # is used up.
        planned = plan_applications(
            open_charges(unit.id),
            [UnappliedPayment(None, received_date, amount_cents)],
        )

        # A charge already due is settled today. Everything else is a
        # liability until a charge falls due: what is applied to a charge
        # due later, and what is applied to nothing yet.
        applied_today = applied_on(planned, received_date)
        lines = [Line(accounts["operating_cash"], amount_cents)]
        if applied_today > 0:
            lines.append(
                Line(accounts["assessments_receivable"], -applied_today, unit.id)
            )
        if amount_cents > applied_today:
            lines.append(
                Line(
                    accounts["prepaid_assessments"],
                    applied_today - amount_cents,
                    unit.id,
                )
            )
        entry = post_entry(
            ctx,
            association_id=unit.association_id,
            entry_date=received_date,
            kind="owner_payment",
            memo="Payment received",
            command_name=RecordOwnerPayment.name,
            lines=lines,
        )
        # What is applied to a charge due later leaves prepaid on that
        # charge's due date.
        entries = {
            received_date: entry,
            **post_prepaid_applications(
                ctx,
                unit=unit,
                accounts=accounts,
                command_name=RecordOwnerPayment.name,
                planned=planned,
                recorded_on=received_date,
            ),
        }

        payment = OwnerPayment.objects.create(
            company_id=ctx.company_id,
            association_id=unit.association_id,
            unit_id=unit.id,
            received_date=received_date,
            amount_cents=amount_cents,
            method=payload.method,
            reference=payload.reference,
            entry=entry,
        )
        record_applications(
            ctx, unit=unit, planned=planned, new_payment_id=payment.id, entries=entries
        )
        applied_cents = sum(plan.amount_cents for plan in planned)
        return RecordOwnerPaymentResult(
            payment_id=payment.id,
            entry_id=entry.id,
            applied_cents=applied_cents,
            prepaid_cents=amount_cents - applied_cents,
        )
