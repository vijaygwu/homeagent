"""How payments meet charges: the application walk.

A pure function over amounts and dates. It reads nothing and writes nothing;
`bill_assessment` and `record_owner_payment` hand it what is open and what is
unapplied, and post what it plans. The rules are those of "How a payment
meets a charge" in docs/specs/m1-3-owner-vendor-ledgers.md.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from uuid import UUID


@dataclass(frozen=True)
class OpenCharge:
    # None for the charge being billed, which has no row yet.
    id: UUID | None
    due_date: date
    open_cents: int


@dataclass(frozen=True)
class UnappliedPayment:
    # None for the payment being recorded.
    id: UUID | None
    received_date: date
    unapplied_cents: int


@dataclass(frozen=True)
class Planned:
    """One application to make: part of one payment against one charge."""

    charge_id: UUID | None
    payment_id: UUID | None
    amount_cents: int
    # The later of the charge's due date and the payment's received date.
    effective_date: date


def _oldest_first(day: date, row_id: UUID | None) -> tuple[date, bool, int]:
    """Sort key: by date, then ascending id, with the row that has no id yet
    after every row of the same date that has one."""
    return (day, row_id is None, 0 if row_id is None else row_id.int)


def plan_applications(
    charges: Sequence[OpenCharge], payments: Sequence[UnappliedPayment]
) -> list[Planned]:
    """Apply the payments to the charges, oldest first on both sides.

    Charges are taken by `(due_date, id)` and payments by `(received_date,
    id)`. Each step applies the smaller of what the charge has open and what
    the payment has unapplied, until one of the two lists is used up. A
    charge with nothing open and a payment with nothing unapplied are passed
    over.
    """
    open_charges = sorted(
        (charge for charge in charges if charge.open_cents > 0),
        key=lambda charge: _oldest_first(charge.due_date, charge.id),
    )
    unapplied = sorted(
        (payment for payment in payments if payment.unapplied_cents > 0),
        key=lambda payment: _oldest_first(payment.received_date, payment.id),
    )
    planned: list[Planned] = []
    charge_index = payment_index = 0
    still_open = open_charges[0].open_cents if open_charges else 0
    still_unapplied = unapplied[0].unapplied_cents if unapplied else 0
    while charge_index < len(open_charges) and payment_index < len(unapplied):
        charge, payment = open_charges[charge_index], unapplied[payment_index]
        amount_cents = min(still_open, still_unapplied)
        planned.append(
            Planned(
                charge_id=charge.id,
                payment_id=payment.id,
                amount_cents=amount_cents,
                effective_date=max(charge.due_date, payment.received_date),
            )
        )
        still_open -= amount_cents
        still_unapplied -= amount_cents
        if still_open == 0:
            charge_index += 1
            if charge_index < len(open_charges):
                still_open = open_charges[charge_index].open_cents
        if still_unapplied == 0:
            payment_index += 1
            if payment_index < len(unapplied):
                still_unapplied = unapplied[payment_index].unapplied_cents
    return planned
