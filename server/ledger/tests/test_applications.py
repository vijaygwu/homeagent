"""The application walk: which payment meets which charge, for how much and
from what date. A pure function over amounts and dates; no test here needs
the database."""

import datetime
import itertools
from uuid import UUID

from hypothesis import given
from hypothesis import strategies as st

from ledger.applications import (
    OpenCharge,
    Planned,
    UnappliedPayment,
    plan_applications,
)


def d(text: str) -> datetime.date:
    return datetime.date.fromisoformat(text)


def uid(number: int) -> UUID:
    return UUID(int=number)


def test_exact_payment_settles_one_charge() -> None:
    """A payment equal to the one open charge is applied to it in full, from
    the day it arrived."""
    planned = plan_applications(
        [OpenCharge(uid(1), d("2025-01-01"), 34_700)],
        [UnappliedPayment(None, d("2025-01-05"), 34_700)],
    )
    assert planned == [Planned(uid(1), None, 34_700, d("2025-01-05"))]


def test_partial_payment_settles_the_oldest_due_date_first() -> None:
    """A payment smaller than what is open goes to the oldest due date
    first, whatever order the charges are given in, and what is left of it to
    the next."""
    newer = OpenCharge(uid(1), d("2025-02-01"), 100)
    older = OpenCharge(uid(2), d("2025-01-01"), 100)
    payment = UnappliedPayment(None, d("2025-02-10"), 150)
    expected = [
        Planned(uid(2), None, 100, d("2025-02-10")),
        Planned(uid(1), None, 50, d("2025-02-10")),
    ]
    assert plan_applications([newer, older], [payment]) == expected
    assert plan_applications([older, newer], [payment]) == expected


def test_overpayment_is_applied_only_up_to_what_is_open() -> None:
    """A payment larger than everything open is applied up to the open
    amounts, and the rest is planned against nothing."""
    planned = plan_applications(
        [
            OpenCharge(uid(1), d("2025-01-01"), 100),
            OpenCharge(uid(2), d("2025-02-01"), 40),
        ],
        [UnappliedPayment(None, d("2025-02-01"), 500)],
    )
    assert planned == [
        Planned(uid(1), None, 100, d("2025-02-01")),
        Planned(uid(2), None, 40, d("2025-02-01")),
    ]
    assert sum(plan.amount_cents for plan in planned) == 140


def test_nothing_open_or_nothing_unapplied_plans_nothing() -> None:
    """With no open charge, no unapplied payment, or neither, nothing is
    planned; a charge with nothing open and a payment with nothing unapplied
    are passed over."""
    charge = OpenCharge(uid(1), d("2025-01-01"), 100)
    payment = UnappliedPayment(uid(2), d("2025-01-05"), 100)
    assert plan_applications([], [payment]) == []
    assert plan_applications([charge], []) == []
    assert plan_applications([], []) == []
    settled = OpenCharge(uid(3), d("2024-12-01"), 0)
    used = UnappliedPayment(uid(4), d("2024-12-05"), 0)
    assert plan_applications([settled], [payment]) == []
    assert plan_applications([charge], [used]) == []
    assert plan_applications([settled, charge], [used, payment]) == [
        Planned(uid(1), uid(2), 100, d("2025-01-05"))
    ]


def test_payment_before_the_due_date_takes_effect_on_the_due_date() -> None:
    """Money received early settles a charge on the charge's due date, not
    before: the effective date is the later of the two."""
    planned = plan_applications(
        [
            OpenCharge(uid(1), d("2025-01-01"), 100),
            OpenCharge(uid(2), d("2025-02-01"), 100),
            OpenCharge(uid(3), d("2025-03-01"), 100),
        ],
        [UnappliedPayment(None, d("2025-01-20"), 250)],
    )
    assert planned == [
        # Already due when the money arrived.
        Planned(uid(1), None, 100, d("2025-01-20")),
        # Due later: from the due date.
        Planned(uid(2), None, 100, d("2025-02-01")),
        Planned(uid(3), None, 50, d("2025-03-01")),
    ]


def test_charge_billed_late_is_settled_by_earlier_payments_oldest_first() -> None:
    """A charge being billed, which has no id yet, takes the unit's
    unapplied payments oldest received first; one received after its due
    date takes effect on the day it was received."""
    planned = plan_applications(
        [OpenCharge(None, d("2025-01-10"), 300)],
        [
            UnappliedPayment(uid(3), d("2025-01-25"), 120),
            UnappliedPayment(uid(2), d("2025-01-02"), 100),
            UnappliedPayment(uid(1), d("2025-01-15"), 500),
        ],
    )
    assert planned == [
        Planned(None, uid(2), 100, d("2025-01-10")),
        Planned(None, uid(1), 200, d("2025-01-15")),
    ]


def test_equal_dates_are_taken_in_ascending_id_order_with_no_id_last() -> None:
    """Charges due on one day are settled in ascending id order, and
    payments received on one day are used in ascending id order; the row
    that has no id yet comes after every row of its date that has one."""
    same_day = d("2025-01-01")
    charges = [
        OpenCharge(None, same_day, 10),
        OpenCharge(uid(9), same_day, 10),
        OpenCharge(uid(2), same_day, 10),
    ]
    planned = plan_applications(charges, [UnappliedPayment(uid(7), same_day, 25)])
    assert [(plan.charge_id, plan.amount_cents) for plan in planned] == [
        (uid(2), 10),
        (uid(9), 10),
        (None, 5),
    ]
    payments = [
        UnappliedPayment(None, same_day, 10),
        UnappliedPayment(uid(8), same_day, 10),
        UnappliedPayment(uid(3), same_day, 10),
    ]
    planned = plan_applications([OpenCharge(uid(1), same_day, 25)], payments)
    assert [(plan.payment_id, plan.amount_cents) for plan in planned] == [
        (uid(3), 10),
        (uid(8), 10),
        (None, 5),
    ]
    # The date comes before the id: an older row with a larger id is first,
    # and a row with no id is not held back behind a later date.
    planned = plan_applications(
        [
            OpenCharge(uid(1), d("2025-02-01"), 10),
            OpenCharge(None, d("2025-01-15"), 10),
            OpenCharge(uid(5), d("2025-01-01"), 10),
        ],
        [UnappliedPayment(uid(7), d("2025-01-01"), 30)],
    )
    assert [plan.charge_id for plan in planned] == [uid(5), None, uid(1)]


def test_several_payments_walk_several_charges() -> None:
    """The walk moves along both lists at once: each step takes the smaller
    of what the charge has open and what the payment has left."""
    planned = plan_applications(
        [
            OpenCharge(uid(1), d("2025-01-01"), 100),
            OpenCharge(uid(2), d("2025-02-01"), 100),
            OpenCharge(uid(3), d("2025-03-01"), 100),
        ],
        [
            UnappliedPayment(uid(11), d("2025-01-10"), 60),
            UnappliedPayment(uid(12), d("2025-01-20"), 90),
            UnappliedPayment(uid(13), d("2025-02-15"), 70),
        ],
    )
    assert planned == [
        Planned(uid(1), uid(11), 60, d("2025-01-10")),
        Planned(uid(1), uid(12), 40, d("2025-01-20")),
        Planned(uid(2), uid(12), 50, d("2025-02-01")),
        Planned(uid(2), uid(13), 50, d("2025-02-15")),
        Planned(uid(3), uid(13), 20, d("2025-03-01")),
    ]


dates = st.dates(min_value=d("2025-01-01"), max_value=d("2025-03-31"))
cents = st.integers(min_value=0, max_value=10**12)


@given(
    st.lists(st.tuples(dates, cents), max_size=6),
    st.lists(st.tuples(dates, cents), max_size=6),
)
def test_the_walk_applies_as_much_as_it_can_and_never_more(
    charge_rows: list[tuple[datetime.date, int]],
    payment_rows: list[tuple[datetime.date, int]],
) -> None:
    """For any charges and payments: every planned amount is above zero and
    dated the later of its two dates, no charge is applied beyond what it has
    open, no payment beyond what it has unapplied, the total is the smaller
    of the two sides, and an older charge is settled before a newer one is
    touched."""
    charges = [
        OpenCharge(uid(number), due, open_cents)
        for number, (due, open_cents) in enumerate(charge_rows, start=1)
    ]
    payments = [
        UnappliedPayment(uid(number), received, unapplied)
        for number, (received, unapplied) in enumerate(payment_rows, start=101)
    ]
    planned = plan_applications(charges, payments)

    charge_of = {charge.id: charge for charge in charges}
    payment_of = {payment.id: payment for payment in payments}
    to_charge = dict.fromkeys(charge_of, 0)
    from_payment = dict.fromkeys(payment_of, 0)
    for plan in planned:
        assert plan.amount_cents > 0
        charge, payment = charge_of[plan.charge_id], payment_of[plan.payment_id]
        assert plan.effective_date == max(charge.due_date, payment.received_date)
        to_charge[plan.charge_id] += plan.amount_cents
        from_payment[plan.payment_id] += plan.amount_cents
    assert all(to_charge[c.id] <= c.open_cents for c in charges)
    assert all(from_payment[p.id] <= p.unapplied_cents for p in payments)
    assert sum(plan.amount_cents for plan in planned) == min(
        sum(c.open_cents for c in charges), sum(p.unapplied_cents for p in payments)
    )
    # Oldest first: a charge is touched only when every older one is settled.
    in_order = sorted(charges, key=lambda c: (c.due_date, c.id))
    for older, newer in itertools.pairwise(in_order):
        if to_charge[newer.id] > 0:
            assert to_charge[older.id] == older.open_cents
