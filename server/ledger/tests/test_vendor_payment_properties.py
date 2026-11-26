"""A property of the vendor payment commands that holds for any sequence of
calls (L6-12).

Each Hypothesis example runs inside its own nested transaction, which is
rolled back, so every example starts from the same books. The books are
built once, outside the examples and without a fixture, as in
test_document_properties.py.
"""

import datetime
from collections import defaultdict
from typing import Any
from uuid import UUID

import pytest
from django.db import transaction
from django.db.models import Sum
from hypothesis import example, given, settings
from hypothesis import strategies as st

from actions.actor import Actor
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
from ledger.tests.payments import (
    FAR_FUTURE,
    approve_payload,
    pay_payload,
    payment_rows,
)

UNITS = 3
VENDORS = 2
# Days that many calls share, so that an invoice, its approval and its
# payment often fall on the same day, the day before and the day after; and
# any other day of the year. Every one is in an open month.
BUSY_DAYS = (
    "2025-01-01",
    "2025-01-15",
    "2025-01-31",
    "2025-02-01",
    "2025-02-02",
    "2025-03-01",
    "2025-12-31",
)
LABELS = ("2025-01", "2025-02", "2025-03", "2025-Q1", "2025")
EXPENSES = (
    "expense_landscaping",
    "expense_plumbing",
    "expense_roofing",
    "expense_paving",
)
INVOICE_NUMBERS = ("INV-1", "INV-2", "INV-3", "INV-4", "INV-5", "INV-6")
# Few enough that a check number and a reference are sometimes used twice.
CHECK_NUMBERS = (1, 2, 3, 4, 5, 6)
REFERENCES = ("ACH-1", "ACH-2", "ACH-3", "ACH-4")
# The operating account opens with 10,000 cents and the reserve account with
# 20,000, so the largest invoice is more than either can spare until owners
# have paid.
INVOICE_AMOUNTS = (100, 250, 4_000, 60_000)

dates = st.one_of(
    st.sampled_from(BUSY_DAYS),
    st.sampled_from(BUSY_DAYS),
    st.dates(
        min_value=datetime.date(2025, 1, 1), max_value=datetime.date(2025, 12, 31)
    ).map(datetime.date.isoformat),
)
units = st.integers(min_value=0, max_value=UNITS - 1)
vendors = st.integers(min_value=0, max_value=VENDORS - 1)
owner_amounts = st.one_of(
    st.sampled_from((100, 250, 34_700)), st.integers(min_value=1, max_value=100_000)
)
invoice_amounts = st.one_of(
    st.sampled_from(INVOICE_AMOUNTS), st.integers(min_value=1, max_value=20_000)
)
# Which of the bills recorded so far, counted round, with -1 for the last:
# with none yet, the call is passed over.
bill_numbers = st.integers(min_value=-1, max_value=5)
# Who approves, of four actors, and who pays, of the first three of them.
approvers = st.integers(min_value=0, max_value=3)
payers = st.integers(min_value=0, max_value=2)
methods = st.sampled_from(("check", "ach"))
numbers = st.integers(min_value=0, max_value=len(CHECK_NUMBERS) - 1)

Call = tuple[Any, ...]

bills = st.tuples(
    st.just("bill"), units, st.sampled_from(LABELS), dates, owner_amounts, st.just(0)
)
payments = st.tuples(st.just("pay"), units, dates, owner_amounts)
invoices = st.tuples(
    st.just("invoice"),
    vendors,
    st.sampled_from(EXPENSES),
    dates,
    invoice_amounts,
    st.sampled_from(INVOICE_NUMBERS),
)
# (bill, date or None for today, who approves).
approvals = st.tuples(
    st.just("approve"),
    bill_numbers,
    st.one_of(dates, dates, dates, st.none()),
    approvers,
)
# (bill, date, cents more or less than the bill, method, which number or
# reference, who pays).
settlements = st.tuples(
    st.just("settle"),
    bill_numbers,
    dates,
    st.sampled_from((0, 0, 0, 0, -1, 1)),
    methods,
    numbers,
    payers,
)


@st.composite
def chains(draw: st.DrawFn) -> list[Call]:
    """An invoice, the approval of that bill and its payment, dated in that
    order. Calls drawn one by one seldom line up into a payment that is
    made; with these, the generated sequences pay bills as well as have
    payments refused."""
    invoiced, approved, paid = sorted(draw(st.tuples(dates, dates, dates)))
    return [
        (
            "invoice",
            draw(vendors),
            draw(st.sampled_from(EXPENSES)),
            invoiced,
            draw(invoice_amounts),
            draw(st.sampled_from(INVOICE_NUMBERS)),
        ),
        ("approve", -1, approved, draw(approvers)),
        ("settle", -1, paid, 0, draw(methods), draw(numbers), draw(payers)),
    ]


single_calls = st.one_of(invoices, approvals, settlements, bills, payments).map(
    lambda call: [call]
)
calls = st.lists(st.one_of(single_calls, single_calls, chains()), max_size=8).map(
    lambda groups: [call for group in groups for call in group]
)

# Every way a call of this property can end, and no other: no call ends
# `failed`. All dates are in open months, so none ends for its month.
REFUSALS = (
    "duplicate",
    "already_approved",
    "approved_before_invoice",
    "not_approved",
    "already_paid",
    "same_person",
    "amount_mismatch",
    "paid_before_approval",
    "insufficient_cash",
)
ENDINGS = {("executed", None)} | {("rejected_invalid", code) for code in REFUSALS}

# Run every time before the generated examples. It ends in each of the ten
# ways, pays a bill in each fund and by each method, and holds a payment
# that waits for an owner's money. The approvers are 0 the admin, 1 the
# accountant, 2 the system actor and 3 the manager; the payers are the first
# three.
EVERY_CASE: list[Call] = [
    ("invoice", 0, "expense_landscaping", "2025-01-15", 4_000, "INV-1"),
    ("invoice", 1, "expense_roofing", "2025-02-10", 250, "INV-1"),
    ("invoice", 0, "expense_paving", "2025-02-02", 1, "INV-1"),  # duplicate
    ("settle", 0, "2025-01-20", 0, "check", 0, 0),  # not_approved
    ("approve", 0, "2025-01-14", 0),  # approved_before_invoice
    ("approve", 0, "2025-01-16", 0),
    ("approve", 0, "2025-01-17", 1),  # already_approved
    ("settle", 0, "2025-01-20", 0, "check", 0, 0),  # same_person
    ("settle", 0, "2025-01-20", 1, "check", 0, 1),  # amount_mismatch
    ("settle", 0, "2025-01-15", 0, "check", 0, 1),  # paid_before_approval
    ("settle", 0, "2025-01-20", 0, "check", 0, 1),
    ("settle", 0, "2025-01-21", 0, "check", 1, 1),  # already_paid
    ("invoice", 0, "expense_plumbing", "2025-01-05", 100, "INV-2"),
    ("approve", 2, "2025-01-05", 2),
    ("settle", 2, "2025-01-06", 0, "check", 1, 2),  # same_person: the system twice
    ("settle", 2, "2025-01-06", 0, "check", 0, 1),  # duplicate: the check number
    ("settle", 2, "2025-01-06", 0, "ach", 0, 1),
    ("invoice", 1, "expense_plumbing", "2025-03-01", 60_000, "INV-3"),
    ("approve", 3, "2025-03-01", 3),
    ("settle", 3, "2025-03-02", 0, "check", 2, 0),  # insufficient_cash
    ("pay", 0, "2025-03-10", 60_000),
    ("settle", 3, "2025-03-05", 0, "check", 2, 0),  # insufficient_cash: too early
    ("settle", 3, "2025-03-10", 0, "check", 2, 0),
    ("approve", 1, "2025-02-10", 1),
    ("settle", 1, "2025-02-11", 0, "ach", 0, 0),  # reserve cash: the reference is free
    ("invoice", 1, "expense_paving", "2025-04-01", 250, "INV-4"),
    ("approve", 4, None, 0),  # dated today, after every month of the books
    ("settle", 4, "2025-12-31", 0, "ach", 1, 1),  # paid_before_approval
    ("bill", 1, "2025-03", "2025-03-01", 34_700, 0),
    ("pay", 1, "2025-02-01", 50_000),
]


@pytest.mark.django_db
def test_vendor_ledger_ties_with_payments() -> None:
    """protects=what each vendor is owed agrees with the journal after any
    sequence of invoices, approvals and payments;
    fails_when=a check reports a problem or a fund is out of balance;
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
    approvers: list[Actor] = [
        world.admin,
        world.actors["accountant"],
        Actor.system(world.company.id),
        world.actors["manager"],
    ]
    payers = approvers[:3]
    month_ends = sorted(period.last_day for period in books.periods.values())
    assert len(month_ends) == 12
    cash = {books.accounts[role].id for role in ("operating_cash", "reserve_cash")}
    payable = {
        books.accounts[role].id for role in ("operating_payable", "reserve_payable")
    }
    seen: set[tuple[str, str | None]] = set()
    paid_bills = 0
    passed_over = 0

    def run(call: Call, recorded: list[tuple[UUID, int]]) -> CommandOutcome | None:
        """Run one call. `recorded` holds the bills of this example so far,
        as (id, amount); a call about a bill is passed over while it is
        empty."""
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
        if call[0] == "invoice":
            _, vendor, role, invoice_date, amount_cents, number = call
            outcome = run_command(
                "record_vendor_invoice",
                invoice_payload(
                    books, vendor_ids[vendor], role, invoice_date, amount_cents, number
                ),
                world.admin,
            )
            if outcome.outcome == "executed":
                assert outcome.result is not None
                recorded.append((UUID(outcome.result["bill_id"]), amount_cents))
            return outcome
        if not recorded:
            return None
        bill_id, bill_cents = recorded[call[1] % len(recorded)]
        if call[0] == "approve":
            _, _, approved_on, approver = call
            return run_command(
                "approve_vendor_bill",
                approve_payload(bill_id, approved_on),
                approvers[approver],
            )
        _, _, paid_date, more_cents, method, number, payer = call
        return run_command(
            "pay_vendor_bill",
            pay_payload(
                bill_id,
                paid_date,
                # One cent less than a bill of one cent is not an amount.
                max(1, bill_cents + more_cents),
                method,
                check_number=CHECK_NUMBERS[number],
                reference=REFERENCES[number % len(REFERENCES)],
            ),
            payers[payer],
        )

    def state() -> tuple[Any, ...]:
        return (
            journal(association_id),
            document_rows(association_id),
            payment_rows(association_id),
        )

    def nothing_is_overdrawn() -> None:
        """As of every date on which it has a line: each cash account holds
        zero or more, and no vendor has been paid more than it was owed on
        either payable account."""
        by_account: defaultdict[tuple[UUID, UUID | None], list[tuple[Any, int]]]
        by_account = defaultdict(list)
        for account_id, vendor_id, entry_date, total in (
            JournalLine.objects.filter(
                association_id=association_id, account_id__in=cash | payable
            )
            .values_list("account_id", "vendor_id", "entry__entry_date")
            .annotate(total=Sum("amount_cents"))
        ):
            by_account[(account_id, vendor_id)].append((entry_date, int(total)))
        assert {account_id for account_id, _ in by_account} >= cash
        for (account_id, vendor_id), rows in by_account.items():
            balance = 0
            for entry_date, total in sorted(rows):
                balance += total
                if account_id in cash:
                    assert balance >= 0, (account_id, entry_date, balance)
                else:
                    assert balance <= 0, (account_id, vendor_id, entry_date, balance)

    @settings(max_examples=100, deadline=None)
    @given(calls)
    @example(EVERY_CASE)
    def check(sequence: list[Call]) -> None:
        nonlocal paid_bills, passed_over
        with transaction.atomic():
            recorded: list[tuple[UUID, int]] = []
            for call in sequence:
                before = state()
                outcome = run(call, recorded)
                if outcome is None:
                    passed_over += 1
                    continue
                ending = (outcome.outcome, outcome.error_code)
                assert ending in ENDINGS, (call, outcome)
                seen.add(ending)
                if outcome.outcome == "executed":
                    paid_bills += call[0] == "settle"
                    # Every fund's total is zero after every call.
                    totals = fund_totals(association_id, month_ends[-1])
                    assert len(totals) == 2
                    assert set(totals.values()) == {0}, call
                else:
                    # A refused call changes nothing.
                    assert state() == before, call
            # The four checks return no problem as of every month end, and
            # as of a date after any approval the database dated today.
            for as_of in (*month_ends, datetime.date.fromisoformat(FAR_FUTURE)):
                assert problems(association_id, as_of) == no_problems(), (
                    as_of,
                    sequence,
                )
                assert set(fund_totals(association_id, as_of).values()) == {0}
            nothing_is_overdrawn()
            transaction.set_rollback(True)

    check()
    # The explicit sequence ends in every way a call can end and pays four
    # bills; the generated sequences pay bills too.
    assert seen == ENDINGS
    assert paid_bills > 4
