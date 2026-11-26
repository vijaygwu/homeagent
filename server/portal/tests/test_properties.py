"""A property of what an owner reads that holds for any sequence of billing
and paying (P1-18).

Each Hypothesis example runs inside its own nested transaction, which is
rolled back, so every example starts from the same books. The books and the
three owners are made once, outside the examples and without a fixture, as
in the ledger's property tests.
"""

import datetime
from typing import Any

import pytest
from django.db import transaction
from hypothesis import example, given, settings
from hypothesis import strategies as st

from actions.execute import CommandOutcome
from actions.tests.world import build_world
from conftest import build_company, run_command
from ledger.balances import account_balances
from ledger.tests.books import Books, new_books
from ledger.tests.documents import bill_payload, day, payment_payload
from portal.balances import unit_figures
from portal.ownership import units_owned_today
from portal.tests.support import new_person, set_owners

UNITS = 3
# The day each unit's owner of today became its owner: the first has owned
# since before the books began, the second bought on March 1 and the third
# in the middle of July.
OWNED_SINCE = ("2024-01-01", "2025-03-01", "2025-07-15")
# Days that many calls share, so that charges and payments often fall on the
# day an ownership began, the day before and the day after, and on a month
# end; and any other day of the year.
BUSY_DAYS = (
    "2025-01-01",
    "2025-01-31",
    "2025-02-28",
    "2025-03-01",
    "2025-03-02",
    "2025-07-14",
    "2025-07-15",
    "2025-07-31",
    "2025-12-31",
)
LABELS = ("2025-01", "2025-02", "2025-03", "2025-07", "2025-Q1", "2025-Q3", "2025")

dates = st.one_of(
    st.sampled_from(BUSY_DAYS),
    st.dates(
        min_value=datetime.date(2025, 1, 1), max_value=datetime.date(2025, 12, 31)
    ).map(datetime.date.isoformat),
)
# Round amounts, so that a payment often equals a charge exactly, and any
# amount a payload can carry.
amounts = st.one_of(
    st.sampled_from((100, 100, 250, 34_700)),
    st.integers(min_value=1, max_value=1_000),
    st.integers(min_value=1, max_value=10**12),
)
units = st.integers(min_value=0, max_value=UNITS - 1)
bills = st.tuples(st.just("bill"), units, st.sampled_from(LABELS), dates, amounts)
payments = st.tuples(st.just("pay"), units, dates, amounts)
calls = st.lists(st.one_of(bills, bills, payments, payments), max_size=12)

Call = tuple[Any, ...]

# Run every time before the generated examples: on the first unit a payment
# before its charge and a repeated period label, which is refused; on the
# second a charge and a payment on each side of the day its owner bought,
# and on that day; on the third a prepayment before its owner bought and the
# largest amounts a payload carries.
EVERY_CASE: list[Call] = [
    ("pay", 0, "2025-01-15", 100),
    ("bill", 0, "2025-01", "2025-02-01", 100),
    ("bill", 0, "2025-01", "2025-03-01", 250),  # duplicate
    ("bill", 1, "2025-02", "2025-02-28", 34_700),
    ("pay", 1, "2025-02-28", 10_000),
    ("bill", 1, "2025-03", "2025-03-01", 34_700),
    ("pay", 1, "2025-03-01", 60_000),
    ("pay", 1, "2025-03-02", 1),
    ("pay", 2, "2025-07-14", 10**12),
    ("bill", 2, "2025-07", "2025-07-15", 10**12),
    ("bill", 2, "2025-Q3", "2025-07-31", 10**12),
    ("bill", 2, "2025", "2025-12-31", 1),
]


@pytest.mark.django_db
def test_owner_balances_hold_for_any_sequence() -> None:
    """protects=every owner's balance agrees with the documents and the
    control accounts after any sequence of billing and paying;
    fails_when=a balance differs as of any month end;
    no_claim=three units, generated data.
    """
    world = build_world(
        build_company("Alder Management", "admin@alder.example.com", "Alder")
    )
    admin = world.admin
    books: Books = new_books(admin, operating=10_000, reserve=20_000)
    association_id = books.association_id
    unit_ids = [world.fresh_unit(association_id) for _ in range(UNITS)]
    # Three owners, one for each unit. The second and the third bought from
    # an earlier owner, so each has a day before which the unit's history is
    # not theirs.
    earlier = new_person(admin)
    owners = [new_person(admin) for _ in range(UNITS)]
    for unit_id, owner, since in zip(unit_ids, owners, OWNED_SINCE, strict=True):
        if since != OWNED_SINCE[0]:
            set_owners(admin, unit_id, [earlier], OWNED_SINCE[0])
        set_owners(admin, unit_id, [owner], since)
    # What each owner is shown is read through their own ownership.
    owned = [units_owned_today(owner) for owner in owners]
    assert owned == [
        {unit_id: day(since)}
        for unit_id, since in zip(unit_ids, OWNED_SINCE, strict=True)
    ]
    month_ends = sorted(period.last_day for period in books.periods.values())
    assert len(month_ends) == 12
    receivable = books.accounts["assessments_receivable"].id
    prepaid = books.accounts["prepaid_assessments"].id
    seen: set[tuple[str, str | None]] = set()
    credits = debits = brought_forward = 0

    def run(call: Call) -> CommandOutcome:
        if call[0] == "bill":
            _, unit, label, due_date, amount_cents = call
            return run_command(
                "bill_assessment",
                bill_payload(unit_ids[unit], label, due_date, amount_cents),
                admin,
            )
        _, unit, received_date, amount_cents = call
        return run_command(
            "record_owner_payment",
            payment_payload(unit_ids[unit], received_date, amount_cents),
            admin,
        )

    @settings(max_examples=100, deadline=None)
    @given(calls)
    @example(EVERY_CASE)
    def check(sequence: list[Call]) -> None:
        nonlocal credits, debits, brought_forward
        with transaction.atomic():
            # What the test knows was recorded: (unit, date, signed cents),
            # a charge above zero and a payment below.
            recorded: list[tuple[int, datetime.date, int]] = []
            for call in sequence:
                outcome = run(call)
                seen.add((outcome.outcome, outcome.error_code))
                if outcome.outcome != "executed":
                    # A repeated period label, and nothing else.
                    assert (outcome.outcome, outcome.error_code) == (
                        "rejected_invalid",
                        "duplicate",
                    ), (call, outcome)
                    continue
                if call[0] == "bill":
                    recorded.append((call[1], day(call[3]), call[4]))
                else:
                    recorded.append((call[1], day(call[2]), -call[3]))
            for month_end in month_ends:
                balances = []
                for index, unit_id in enumerate(unit_ids):
                    since = owned[index][unit_id]
                    figure = unit_figures(unit_id, since, month_end)
                    dated = [
                        (when, cents)
                        for unit, when, cents in recorded
                        if unit == index and when <= month_end
                    ]
                    # Each owner's balance is the unit's charges less its
                    # payments, whichever calls were refused.
                    assert figure.balance_cents == sum(cents for _, cents in dated), (
                        index,
                        month_end,
                        sequence,
                    )
                    # And the figure brought forward is what was charged
                    # less what was paid before the owner's first day.
                    assert figure.brought_forward_cents == sum(
                        cents for when, cents in dated if when < since
                    ), (index, month_end, sequence)
                    assert figure.has_ledger is True
                    balances.append(figure.balance_cents)
                    credits += figure.balance_cents < 0
                    debits += figure.balance_cents > 0
                    brought_forward += figure.brought_forward_cents != 0
                # The three together are the receivable account less the
                # prepaid account: a debit is above zero and a credit below.
                accounts = account_balances(association_id, month_end)
                assert sum(balances) == accounts[receivable] + accounts[prepaid], (
                    month_end,
                    sequence,
                )
                assert accounts[receivable] >= 0 >= accounts[prepaid]
            transaction.set_rollback(True)

    check()
    # The generated sequences reached what the property is about: units that
    # owe, units in credit, and history from before an owner's first day.
    assert credits > 12 and debits > 12 and brought_forward > 12
    assert seen == {("executed", None), ("rejected_invalid", "duplicate")}
