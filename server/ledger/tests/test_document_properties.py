"""A property of the three document commands that holds for any sequence of
calls (L3-13).

Each Hypothesis example runs inside its own nested transaction, which is
rolled back, so every example starts from the same books. The books are
built once, outside the examples and without a fixture, as in
test_properties.py.
"""

import datetime
from collections import defaultdict
from typing import Any
from uuid import UUID

import pytest
from django.db import transaction
from hypothesis import example, given, settings
from hypothesis import strategies as st

from actions.execute import CommandOutcome
from actions.tests.world import build_world
from conftest import build_company, run_command
from ledger.balances import fund_totals
from ledger.models import JournalLine
from ledger.tests.books import Books, journal, new_books
from ledger.tests.documents import (
    bill_payload,
    document_rows,
    invoice_payload,
    new_vendor,
    no_problems,
    payment_payload,
    problems,
)

UNITS = 3
VENDORS = 2
# Days that many calls share, so that charges and payments often fall on the
# same day, the day before and the day after; and any other day of the year.
BUSY_DAYS = (
    "2025-01-01",
    "2025-01-15",
    "2025-01-31",
    "2025-02-01",
    "2025-02-02",
    "2025-03-01",
    "2025-12-31",
)
LABELS = ("2025-01", "2025-02", "2025-03", "2025-04", "2025-Q1", "2025-Q2", "2025")
EXPENSES = (
    "expense_landscaping",
    "expense_plumbing",
    "expense_roofing",
    "expense_paving",
)
INVOICE_NUMBERS = ("INV-1", "INV-2", "INV-3", "INV-4", "INV-5", "INV-6")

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


@st.composite
def bills(draw: st.DrawFn) -> tuple[Any, ...]:
    amount_cents = draw(amounts)
    reserve_cents = draw(
        st.one_of(
            st.sampled_from((0, amount_cents, amount_cents // 4)),
            st.integers(min_value=0, max_value=amount_cents),
        )
    )
    return (
        "bill",
        draw(units),
        draw(st.sampled_from(LABELS)),
        draw(dates),
        amount_cents,
        reserve_cents,
    )


payments = st.tuples(st.just("pay"), units, dates, amounts)
invoices = st.tuples(
    st.just("invoice"),
    st.integers(min_value=0, max_value=VENDORS - 1),
    st.sampled_from(EXPENSES),
    dates,
    amounts,
    st.sampled_from(INVOICE_NUMBERS),
)
calls = st.lists(st.one_of(bills(), bills(), payments, payments, invoices), max_size=12)

Call = tuple[Any, ...]

# Run every time before the generated examples: the out-of-order sequence of
# L3-9a on the first unit, a prepayment and an overpayment on the second, a
# late-billed charge over several payments on the third, a repeated period
# label, a repeated invoice number, and an invoice in each fund.
EVERY_CASE: list[Call] = [
    ("bill", 0, "2025-02", "2025-02-01", 100, 25),
    ("pay", 0, "2025-01-15", 100),
    ("bill", 0, "2025-01", "2025-01-01", 100, 0),
    ("pay", 0, "2025-02-02", 100),
    ("bill", 1, "2025-03", "2025-03-01", 34_700, 8_675),
    ("pay", 1, "2025-02-01", 50_000),
    ("bill", 1, "2025-03", "2025-04-01", 34_700, 8_675),  # duplicate
    ("pay", 2, "2025-01-31", 60),
    ("pay", 2, "2025-01-01", 30),
    ("pay", 2, "2025-03-01", 10**12),
    ("bill", 2, "2025", "2025-01-15", 250, 250),
    ("invoice", 0, "expense_landscaping", "2025-01-15", 4_100, "INV-1"),
    ("invoice", 1, "expense_roofing", "2025-12-31", 10**12, "INV-1"),
    ("invoice", 0, "expense_paving", "2025-02-02", 1, "INV-1"),  # duplicate
]


@pytest.mark.django_db
def test_owner_and_vendor_ledgers_tie() -> None:
    """protects=owner and vendor documents agree with the journal after any
    sequence of commands;
    fails_when=a check function reports a problem, a fund is out of balance,
    or a balance goes negative;
    no_claim=three units, two vendors, generated data.
    """
    world = build_world(
        build_company("Alder Management", "admin@alder.example.com", "Alder")
    )
    books: Books = new_books(world.admin, operating=10_000, reserve=20_000)
    association_id = books.association_id
    unit_ids = [world.fresh_unit(association_id) for _ in range(UNITS)]
    vendor_ids = [world.company.vendor_id, new_vendor(world.admin, "roofing")]
    assert len(vendor_ids) == VENDORS
    month_ends = sorted(period.last_day for period in books.periods.values())
    assert len(month_ends) == 12
    receivable = books.accounts["assessments_receivable"].id
    prepaid = books.accounts["prepaid_assessments"].id
    seen: set[tuple[str, str | None]] = set()
    executed_calls = 0
    applications = 0

    def run(call: Call) -> CommandOutcome:
        if call[0] == "bill":
            _, unit, label, due_date, amount_cents, reserve_cents = call
            return run_command(
                "bill_assessment",
                bill_payload(
                    unit_ids[unit], label, due_date, amount_cents, reserve_cents
                ),
                world.admin,
            )
        if call[0] == "pay":
            _, unit, received_date, amount_cents = call
            return run_command(
                "record_owner_payment",
                payment_payload(unit_ids[unit], received_date, amount_cents),
                world.admin,
            )
        _, vendor, role, invoice_date, amount_cents, number = call
        return run_command(
            "record_vendor_invoice",
            invoice_payload(
                books, vendor_ids[vendor], role, invoice_date, amount_cents, number
            ),
            world.admin,
        )

    def state() -> tuple[Any, ...]:
        return journal(association_id), document_rows(association_id)

    def unit_balances_never_negative() -> None:
        """For every unit, as of every date on which one of its entries is
        dated: its receivable lines sum to zero or more and its prepaid lines
        to zero or less."""
        by_unit: defaultdict[UUID, list[tuple[datetime.date, UUID, int]]]
        by_unit = defaultdict(list)
        for unit_id, entry_date, account_id, cents in JournalLine.objects.filter(
            association_id=association_id, unit_id__isnull=False
        ).values_list("unit_id", "entry__entry_date", "account_id", "amount_cents"):
            by_unit[unit_id].append((entry_date, account_id, cents))
        for unit_id, rows in by_unit.items():
            sums = {receivable: 0, prepaid: 0}
            rows.sort(key=lambda row: row[0])
            for index, (entry_date, account_id, cents) in enumerate(rows):
                sums[account_id] += cents
                last_of_its_date = (
                    index + 1 == len(rows) or rows[index + 1][0] != entry_date
                )
                if last_of_its_date:
                    assert sums[receivable] >= 0, (unit_id, entry_date)
                    assert sums[prepaid] <= 0, (unit_id, entry_date)

    @settings(max_examples=100, deadline=None)
    @given(calls)
    @example(EVERY_CASE)
    def check(sequence: list[Call]) -> None:
        nonlocal executed_calls, applications
        with transaction.atomic():
            for call in sequence:
                before = state()
                outcome = run(call)
                seen.add((outcome.outcome, outcome.error_code))
                if outcome.outcome == "executed":
                    executed_calls += 1
                    assert outcome.result is not None
                    applications += outcome.result.get("applied_cents", 0) > 0
                    # Every fund's total is zero after every call.
                    totals = fund_totals(association_id, month_ends[-1])
                    assert len(totals) == 2
                    assert set(totals.values()) == {0}, call
                else:
                    # A repeated period label or invoice number, and nothing
                    # else: no call ends `failed`.
                    assert (outcome.outcome, outcome.error_code) == (
                        "rejected_invalid",
                        "duplicate",
                    ), (call, outcome)
                    assert state() == before, call
            # The four checks return no problem as of every month end.
            for month_end in month_ends:
                assert problems(association_id, month_end) == no_problems(), (
                    month_end,
                    sequence,
                )
                assert set(fund_totals(association_id, month_end).values()) == {0}
            unit_balances_never_negative()
            transaction.set_rollback(True)

    check()
    # The generated sequences post documents and make applications too, not
    # only the explicit one, which posts twelve and applies four times.
    assert executed_calls > 12
    assert applications > 5
    assert seen == {("executed", None), ("rejected_invalid", "duplicate")}
