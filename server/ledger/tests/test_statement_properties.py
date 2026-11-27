"""A property of the four statements that holds for any sequence of calls
(L8-13).

Each Hypothesis example runs inside its own nested transaction, which is
rolled back, so every example starts from the same books. The books are
built once, outside the examples and without a fixture, as in
test_document_properties.py.
"""

import datetime
from typing import Any
from uuid import UUID

import pytest
from django.db import transaction
from hypothesis import example, given, settings
from hypothesis import strategies as st

from actions.actor import Actor
from actions.execute import CommandOutcome
from actions.tests.world import build_world
from conftest import build_company, run_command
from ledger.models import VendorBill
from ledger.tests.books import Books, new_books
from ledger.tests.documents import (
    bill_payload,
    invoice_payload,
    new_vendor,
    payment_payload,
)
from ledger.tests.payments import approve_payload, pay_payload
from ledger.tests.reporting import (
    assert_statements_tie,
    fund_of,
    statement,
)

UNITS = 3
VENDORS = 2
# Days that many calls share, on both sides of a month's end and of the
# four age columns' edges; and any other day of the year. Every one is in
# an open month.
BUSY_DAYS = (
    "2025-01-01",
    "2025-01-31",
    "2025-02-01",
    "2025-02-28",
    "2025-03-01",
    "2025-03-02",
    "2025-04-30",
    "2025-05-31",
    "2025-12-31",
)
LABELS = ("2025-01", "2025-02", "2025-03", "2025-04", "2025-Q1", "2025")
EXPENSES = (
    "expense_landscaping",
    "expense_plumbing",
    "expense_roofing",
    "expense_paving",
)
INVOICE_NUMBERS = ("INV-1", "INV-2", "INV-3", "INV-4", "INV-5", "INV-6")
# The pairs a general entry debits and credits. The last is not inside one
# fund, so it is refused as unbalanced.
GENERAL_PAIRS = (
    ("expense_pool", "operating_cash"),
    ("operating_cash", "operating_assessment_revenue"),
    ("operating_assessment_revenue", "operating_cash"),
    ("reserve_cash", "reserve_interest_income"),
    ("reserve_interest_income", "reserve_cash"),
    ("expense_painting", "reserve_cash"),
    ("operating_fund_balance", "operating_cash"),
    ("expense_pool", "reserve_cash"),
)

dates = st.one_of(
    st.sampled_from(BUSY_DAYS),
    st.sampled_from(BUSY_DAYS),
    st.dates(
        min_value=datetime.date(2025, 1, 1), max_value=datetime.date(2025, 12, 31)
    ).map(datetime.date.isoformat),
)
units = st.integers(min_value=0, max_value=UNITS - 1)
vendors = st.integers(min_value=0, max_value=VENDORS - 1)
amounts = st.one_of(
    st.sampled_from((100, 250, 4_000, 34_700)),
    st.integers(min_value=1, max_value=60_000),
)
# Which of the bills, or of the general entries, recorded so far, counted
# round, with -1 for the last: with none yet, the call is passed over.
earlier = st.integers(min_value=-1, max_value=5)
# Who approves and who pays, of three actors.
actors = st.integers(min_value=0, max_value=2)

Call = tuple[Any, ...]

charges = st.tuples(
    st.just("bill"), units, st.sampled_from(LABELS), dates, amounts, st.booleans()
)
receipts = st.tuples(st.just("pay"), units, dates, amounts)
invoices = st.tuples(
    st.just("invoice"),
    vendors,
    st.sampled_from(EXPENSES),
    dates,
    amounts,
    st.sampled_from(INVOICE_NUMBERS),
)
approvals = st.tuples(st.just("approve"), earlier, dates, actors)
settlements = st.tuples(
    st.just("settle"),
    earlier,
    dates,
    st.sampled_from(("check", "ach")),
    st.integers(min_value=1, max_value=8),
    actors,
)
entries = st.tuples(
    st.just("entry"),
    st.integers(min_value=0, max_value=len(GENERAL_PAIRS) - 1),
    dates,
    amounts,
)
reversals = st.tuples(st.just("reverse"), earlier, dates)


@st.composite
def chains(draw: st.DrawFn) -> list[Call]:
    """An invoice, the approval of that bill and its payment, dated in that
    order, by two different people. Calls drawn one by one seldom line up
    into a payment that is made; with these, the generated sequences pay
    bills as well as leave them owed."""
    invoiced, approved, paid = sorted(draw(st.tuples(dates, dates, dates)))
    return [
        (
            "invoice",
            draw(vendors),
            draw(st.sampled_from(EXPENSES)),
            invoiced,
            draw(st.integers(min_value=1, max_value=5_000)),
            draw(st.sampled_from(INVOICE_NUMBERS)),
        ),
        ("approve", -1, approved, 0),
        ("settle", -1, paid, "check", draw(st.integers(min_value=1, max_value=8)), 1),
    ]


single_calls = st.one_of(
    charges, receipts, invoices, approvals, settlements, entries, reversals
).map(lambda call: [call])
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
    "paid_before_approval",
    "insufficient_cash",
    "unbalanced",
    "already_reversed",
)
ENDINGS = {("executed", None)} | {("rejected_invalid", code) for code in REFUSALS}
COMMANDS = (
    "bill",
    "pay",
    "invoice",
    "approve",
    "settle",
    "entry",
    "reverse",
)

# Run every time before the generated examples. Every one of the seven
# commands is carried out, in both funds, with dates out of order; a bill
# is paid in a later month than it was invoiced in and another is never
# paid; a unit owes four months, another pays ahead, and a third pays part;
# a general entry is reversed in a later month; and a call is refused in
# each of six ways.
EVERY_CASE: list[Call] = [
    ("invoice", 0, "expense_landscaping", "2025-01-20", 4_000, "INV-1"),
    ("invoice", 1, "expense_roofing", "2025-02-10", 2_500, "INV-1"),
    ("invoice", 1, "expense_plumbing", "2025-01-05", 700, "INV-2"),
    ("invoice", 0, "expense_paving", "2025-03-01", 1, "INV-1"),  # duplicate
    ("settle", 0, "2025-02-03", "check", 1, 1),  # not_approved
    ("approve", 0, "2025-01-25", 0),
    ("approve", 0, "2025-01-26", 2),  # already_approved
    ("settle", 0, "2025-02-03", "check", 1, 0),  # same_person
    ("settle", 0, "2025-02-03", "check", 1, 1),
    ("approve", 1, "2025-02-11", 2),
    ("settle", 1, "2025-03-15", "ach", 2, 1),
    ("bill", 0, "2025-01", "2025-01-01", 30_000, True),
    ("bill", 0, "2025-02", "2025-02-01", 30_000, True),
    ("bill", 0, "2025-03", "2025-03-01", 30_000, False),
    ("bill", 0, "2025-04", "2025-04-01", 30_000, True),
    ("pay", 1, "2025-01-20", 5_000),
    ("bill", 1, "2025-02", "2025-02-01", 5_000, False),
    ("bill", 1, "2025-01", "2025-01-10", 3_000, True),
    ("bill", 2, "2025-Q1", "2025-01-01", 20_000, False),
    ("pay", 2, "2025-03-03", 8_000),
    ("entry", 0, "2025-01-22", 900),
    ("reverse", -1, "2025-02-05"),
    ("reverse", -1, "2025-02-06"),  # already_reversed
    ("entry", 4, "2025-03-03", 300),
    ("entry", 3, "2025-12-31", 250),
    ("entry", 7, "2025-06-30", 100),  # unbalanced
    ("entry", 6, "2025-05-31", 60_000),
]
# Run every time as well: one roofing invoice and nothing else, so that the
# reserve fund has spent and not earned, and shows a loss for the year.
A_LOSS: list[Call] = [("invoice", 1, "expense_roofing", "2025-01-15", 2_500, "INV-1")]


@pytest.mark.django_db
def test_statements_hold_for_any_sequence() -> None:
    """protects=the statements stay in balance and agree with the books
    after any sequence of commands;
    fails_when=any of the three ties fails as of any month end;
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
    people: list[Actor] = [
        world.admin,
        world.actors["accountant"],
        Actor.system(world.company.id),
    ]
    seen: set[tuple[str, str | None]] = set()
    executed_commands: dict[str, int] = dict.fromkeys(COMMANDS, 0)
    passed_over = 0
    # What the examples made the statements show, so that the property is
    # not about empty statements: months in which a unit owed, a unit was
    # in credit, a vendor was owed, and a fund had a loss for the year.
    shown = {"owing": 0, "in credit": 0, "vendors owed": 0, "a loss": 0}

    def run(
        call: Call, recorded: list[UUID], posted: list[str]
    ) -> CommandOutcome | None:
        """Run one call. `recorded` holds the bills and `posted` the general
        entries of this example so far; a call about one is passed over
        while there is none."""
        kind = call[0]
        if kind == "bill":
            _, unit, label, due_date, cents, with_reserve = call
            return run_command(
                "bill_assessment",
                bill_payload(
                    unit_ids[unit], label, due_date, cents, cents // 4 * with_reserve
                ),
                world.admin,
            )
        if kind == "pay":
            _, unit, received_date, cents = call
            return run_command(
                "record_owner_payment",
                payment_payload(unit_ids[unit], received_date, cents),
                world.admin,
            )
        if kind == "invoice":
            _, vendor, role, invoice_date, cents, number = call
            outcome = run_command(
                "record_vendor_invoice",
                invoice_payload(
                    books, vendor_ids[vendor], role, invoice_date, cents, number
                ),
                world.admin,
            )
            if outcome.outcome == "executed":
                assert outcome.result is not None
                recorded.append(UUID(outcome.result["bill_id"]))
            return outcome
        if kind == "entry":
            _, pair, entry_date, cents = call
            debit, credit = GENERAL_PAIRS[pair]
            outcome = run_command(
                "post_journal_entry",
                books.entry(
                    (debit, "debit", cents),
                    (credit, "credit", cents),
                    entry_date=entry_date,
                ),
                world.admin,
            )
            if outcome.outcome == "executed":
                assert outcome.result is not None
                posted.append(outcome.result["entry_id"])
            return outcome
        if kind == "reverse":
            if not posted:
                return None
            return run_command(
                "reverse_journal_entry",
                {
                    "entry_id": posted[call[1] % len(posted)],
                    "entry_date": call[2],
                    "memo": "Reversed",
                },
                world.admin,
            )
        if not recorded:
            return None
        bill_id = recorded[call[1] % len(recorded)]
        if kind == "approve":
            return run_command(
                "approve_vendor_bill",
                approve_payload(bill_id, call[2]),
                people[call[3]],
            )
        _, _, paid_date, method, number, payer = call
        return run_command(
            "pay_vendor_bill",
            pay_payload(
                bill_id,
                paid_date,
                VendorBill.objects.values_list("amount_cents", flat=True).get(
                    pk=bill_id
                ),
                method,
                check_number=number,
                reference=f"ACH-{number}",
            ),
            people[payer],
        )

    def look() -> None:
        """Count what the statements of this example show."""
        for period in ("2025-01", "2025-03", "2025-06", "2025-12"):
            owners = statement("owners' balances by age", association_id, period)
            shown["owing"] += owners["units_owing"] > 0
            shown["in credit"] += owners["units_in_credit"] > 0
            bills = statement("vendors' bills by age", association_id, period)
            shown["vendors owed"] += any(fund["items"] for fund in bills["funds"])
            position = statement("balance sheet", association_id, period)
            shown["a loss"] += any(
                fund_of(position, fund)["fund_balance"]["net_income_ytd_cents"] < 0
                for fund in ("operating", "reserve")
            )

    @settings(max_examples=100, deadline=None)
    @given(calls)
    @example(EVERY_CASE)
    @example(A_LOSS)
    def check(sequence: list[Call]) -> None:
        nonlocal passed_over
        with transaction.atomic():
            recorded: list[UUID] = []
            posted: list[str] = []
            for call in sequence:
                outcome = run(call, recorded, posted)
                if outcome is None:
                    passed_over += 1
                    continue
                ending = (outcome.outcome, outcome.error_code)
                assert ending in ENDINGS, (call, outcome)
                seen.add(ending)
                executed_commands[call[0]] += outcome.outcome == "executed"
            # As of every month end of the ledger, whichever calls were
            # refused: every fund's balance sheet is in balance, both aging
            # statements agree with the books, and each fund's year so far
            # is the income statement's.
            assert_statements_tie(association_id, every_month=True)
            look()
            transaction.set_rollback(True)

    check()
    # The explicit sequence carries out each of the seven commands and is
    # refused in six ways, and the statements of the two explicit sequences
    # were not empty: a unit owed, a unit was in credit, a vendor was owed
    # and a fund showed a loss.
    assert all(executed_commands.values()), executed_commands
    assert seen >= {
        ("executed", None),
        ("rejected_invalid", "duplicate"),
        ("rejected_invalid", "not_approved"),
        ("rejected_invalid", "already_approved"),
        ("rejected_invalid", "same_person"),
        ("rejected_invalid", "already_reversed"),
        ("rejected_invalid", "unbalanced"),
    }
    assert all(shown.values()), shown
