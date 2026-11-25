"""What `bill_assessment` and `record_owner_payment` share: the lock on the
unit, what the unit has open and unapplied, and the posting and recording of
the applications a command makes.

Both commands work in the order docs/specs/m1-3-owner-vendor-ledgers.md
gives: lock the unit, read and plan, post every entry, then insert the
document and the applications, each with the id of the entry that records it.
"""

from collections import defaultdict
from collections.abc import Sequence
from datetime import date
from uuid import UUID

from django.db.models import Sum

from actions.actor import CommandContext
from actions.registry import CommandError
from ledger.applications import OpenCharge, Planned, UnappliedPayment
from ledger.models import (
    Account,
    JournalEntry,
    OwnerApplication,
    OwnerCharge,
    OwnerPayment,
)
from ledger.posting import Line, post_entry
from tenancy.models import Unit


def lock_unit(unit_id: UUID) -> Unit:
    """Lock the unit row, so that two commands on one unit run one after the
    other and never apply the same money twice. The lock is the no-key kind:
    it does not block an insert that references the unit."""
    return Unit.objects.select_for_update(no_key=True).get(pk=unit_id)


def accounts_by_role(association_id: UUID) -> dict[str, Account]:
    """The association's accounts by role. Raises CommandError `not_set_up`
    if it has no ledger."""
    accounts = {
        account.role: account
        for account in Account.objects.filter(association_id=association_id)
    }
    if not accounts:
        raise CommandError("not_set_up")
    return accounts


def _applied_cents(unit_id: UUID, column: str) -> dict[UUID, int]:
    """What has been applied so far, by the charge or the payment in `column`."""
    sums = (
        OwnerApplication.objects.filter(unit_id=unit_id)
        .values_list(column)
        .annotate(total=Sum("amount_cents"))
    )
    return {row_id: int(total) for row_id, total in sums}


def open_charges(unit_id: UUID) -> list[OpenCharge]:
    """The unit's charges that are not fully settled, with what each has open:
    its amount less its applications."""
    applied = _applied_cents(unit_id, "charge_id")
    charges = OwnerCharge.objects.filter(unit_id=unit_id).values_list(
        "id", "due_date", "amount_cents"
    )
    return [
        OpenCharge(charge_id, due_date, amount_cents - applied.get(charge_id, 0))
        for charge_id, due_date, amount_cents in charges
        if amount_cents > applied.get(charge_id, 0)
    ]


def unapplied_payments(unit_id: UUID) -> list[UnappliedPayment]:
    """The unit's payments that are not fully used, with what each has
    unapplied: its amount less its applications."""
    applied = _applied_cents(unit_id, "payment_id")
    payments = OwnerPayment.objects.filter(unit_id=unit_id).values_list(
        "id", "received_date", "amount_cents"
    )
    return [
        UnappliedPayment(
            payment_id, received_date, amount_cents - applied.get(payment_id, 0)
        )
        for payment_id, received_date, amount_cents in payments
        if amount_cents > applied.get(payment_id, 0)
    ]


def applied_on(planned: Sequence[Planned], day: date) -> int:
    """The total of the planned applications that take effect on `day`."""
    return sum(plan.amount_cents for plan in planned if plan.effective_date == day)


def post_prepaid_applications(
    ctx: CommandContext,
    *,
    unit: Unit,
    accounts: dict[str, Account],
    command_name: str,
    planned: Sequence[Planned],
    recorded_on: date,
) -> dict[date, JournalEntry]:
    """Post one `prepaid_application` entry per effective date for the planned
    applications that the command's own entry, dated `recorded_on`, does not
    record: debit prepaid, credit the receivable, both for the unit. Returns
    the entries by effective date, oldest first."""
    totals: defaultdict[date, int] = defaultdict(int)
    for plan in planned:
        if plan.effective_date != recorded_on:
            totals[plan.effective_date] += plan.amount_cents
    return {
        day: post_entry(
            ctx,
            association_id=unit.association_id,
            entry_date=day,
            kind="prepaid_application",
            memo="Prepaid applied",
            command_name=command_name,
            lines=[
                Line(accounts["prepaid_assessments"], totals[day], unit_id=unit.id),
                Line(accounts["assessments_receivable"], -totals[day], unit_id=unit.id),
            ],
        )
        for day in sorted(totals)
    }


def record_applications(
    ctx: CommandContext,
    *,
    unit: Unit,
    planned: Sequence[Planned],
    new_charge_id: UUID | None = None,
    new_payment_id: UUID | None = None,
    entries: dict[date, JournalEntry],
) -> None:
    """Insert the application rows. A planned application without a charge id
    or a payment id is for the row the command has just inserted. Each row
    names the entry whose lines record it: the one dated its effective date."""
    for plan in planned:
        charge_id = plan.charge_id or new_charge_id
        payment_id = plan.payment_id or new_payment_id
        if charge_id is None or payment_id is None:
            raise RuntimeError("a planned application has no charge or no payment")
        OwnerApplication.objects.create(
            company_id=ctx.company_id,
            association_id=unit.association_id,
            unit_id=unit.id,
            charge_id=charge_id,
            payment_id=payment_id,
            amount_cents=plan.amount_cents,
            effective_date=plan.effective_date,
            entry=entries[plan.effective_date],
        )
