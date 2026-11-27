"""A property of the four statements that holds across a year end, for any
sequence of calls (L9-15 of docs/specs/m1-9-year-end.md).

The association's fiscal year starts in March and its ledger in January
2025, so its first year in the books, 2024-03, has two months. At one point
of every sequence January and February are closed and then that year. Each
Hypothesis example runs inside its own nested transaction, which is rolled
back, so every example starts from the same books, as in
test_statement_properties.py, whose seven commands these are.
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
from ledger.checks import year_end_problems
from ledger.models import FiscalYearClose, JournalLine, VendorBill
from ledger.tests.books import Books
from ledger.tests.closing import close_payload
from ledger.tests.documents import (
    bill_payload,
    invoice_payload,
    new_vendor,
    payment_payload,
)
from ledger.tests.payments import approve_payload, pay_payload
from ledger.tests.reporting import assert_statements_tie, fund_of, statement
from ledger.tests.test_statement_properties import (
    COMMANDS,
    EXPENSES,
    GENERAL_PAIRS,
    INVOICE_NUMBERS,
    LABELS,
    REFUSALS,
    UNITS,
    VENDORS,
    actors,
    amounts,
    earlier,
    units,
    vendors,
)
from ledger.tests.year_end import books_from, close_year_payload, months

# The first day of the fiscal year that follows the closed one. A day
# before it is in a closed month once the two months are closed.
NEW_YEAR = "2025-03-01"
# Days that many calls share, on both sides of each month's end and of the
# year's end; and any other day from January to June. Until the close every
# one is in an open month.
BUSY_DAYS = (
    "2025-01-01",
    "2025-01-31",
    "2025-02-01",
    "2025-02-28",
    "2025-03-01",
    "2025-03-02",
    "2025-04-30",
    "2025-05-31",
    "2025-06-30",
)
MONTHS = months("2025-01", 6)

dates = st.one_of(
    st.sampled_from(BUSY_DAYS),
    st.sampled_from(BUSY_DAYS),
    st.dates(
        min_value=datetime.date(2025, 1, 1), max_value=datetime.date(2025, 6, 30)
    ).map(datetime.date.isoformat),
)

Call = tuple[Any, ...]
# The call that closes January, February and then the fiscal year 2024-03.
CLOSE: Call = ("close",)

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
    order, by two different people, so that the generated sequences pay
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
groups = st.lists(st.one_of(single_calls, single_calls, chains()), max_size=8)


@st.composite
def sequences(draw: st.DrawFn) -> list[Call]:
    """Calls in any order, with the close at one point the generator
    chooses: before the first call, between two, or after the last."""
    drawn = draw(groups)
    at = draw(st.integers(min_value=0, max_value=len(drawn)))
    with_close = [*drawn[:at], [CLOSE], *drawn[at:]]
    return [call for group in with_close for call in group]


# Every way a call of this property can end, and no other: no call ends
# `failed`. A call dated in January or February after the close ends for
# its month, unless it is refused earlier for another reason.
ENDINGS = {("executed", None)} | {
    ("rejected_invalid", code) for code in (*REFUSALS, "period_closed")
}
CLOSES = ("close january", "close february", "close the year")
# Where each kind of call carries the date its entry would be posted on,
# or, for an approval, the date it counts from.
DATE_AT = {
    "bill": 3,
    "pay": 2,
    "invoice": 3,
    "approve": 2,
    "settle": 2,
    "entry": 2,
    "reverse": 2,
}

# Run every time before the generated examples, and written out by hand.
#
# Before the close. A landscaping bill of January is approved and paid in
# February; a roofing bill of February stays open. The first unit is
# billed 30,000 in January and in February, 7,500 of each for the reserve
# fund, and pays 20,000; the second pays 5,000 ahead. 900 is spent on the
# pool and the entry is reversed, and 250 of interest is taken in on the
# year's last day. So the year 2024-03 earned 45,000 and spent 4,000 in
# the operating fund, and earned 15,250 and spent 2,500 in the reserve
# fund: its closing entry has seven lines.
#
# The close: January, February, and the year.
#
# After it. Five calls that would post an entry dated in a closed month
# end `period_closed`: an assessment, a payment, an invoice, a general
# entry and a reversal. The roofing bill is approved with a date in
# February, which is carried out, since an approval posts nothing; paying
# it in February ends `period_closed`, and paying it in March is carried
# out. An assessment and an invoice are dated the first day of the new
# year, the day the closing entry is dated. A prior-period adjustment of
# 500 lowers the operating fund balance in April. The first unit pays in
# June, and an entry that is not inside one fund is refused.
ACROSS_THE_YEAR_END: list[Call] = [
    ("invoice", 0, "expense_landscaping", "2025-01-20", 4_000, "INV-1"),
    ("invoice", 1, "expense_roofing", "2025-02-10", 2_500, "INV-1"),
    ("approve", 0, "2025-01-25", 0),
    ("settle", 0, "2025-02-03", "check", 1, 1),
    ("bill", 0, "2025-01", "2025-01-01", 30_000, True),
    ("bill", 0, "2025-02", "2025-02-01", 30_000, True),
    ("pay", 1, "2025-01-20", 5_000),
    ("pay", 0, "2025-02-27", 20_000),
    ("entry", 0, "2025-01-22", 900),
    ("reverse", -1, "2025-02-05"),
    ("entry", 3, "2025-02-28", 250),
    CLOSE,
    ("bill", 1, "2025-02", "2025-02-01", 5_000, False),  # period_closed
    ("pay", 2, "2025-01-31", 100),  # period_closed
    ("invoice", 0, "expense_plumbing", "2025-02-28", 700, "INV-2"),  # period_closed
    ("entry", 0, "2025-02-28", 10),  # period_closed
    ("reverse", -1, "2025-01-15"),  # period_closed
    ("approve", 1, "2025-02-11", 2),
    ("settle", 1, "2025-02-20", "ach", 2, 1),  # period_closed
    ("settle", 1, "2025-03-15", "ach", 2, 1),
    ("bill", 0, "2025-03", "2025-03-01", 30_000, True),
    ("invoice", 1, "expense_plumbing", "2025-03-01", 700, "INV-3"),
    ("entry", 6, "2025-04-30", 500),
    ("pay", 0, "2025-06-30", 8_000),
    ("entry", 7, "2025-05-31", 100),  # unbalanced
]
# Run every time as well: the close before anything is in the books, so
# that the year has nothing to close, and then a call in each closed month.
AN_EMPTY_YEAR: list[Call] = [
    CLOSE,
    ("entry", 0, "2025-01-31", 40),  # period_closed
    ("entry", 0, "2025-03-01", 40),
]


@pytest.mark.django_db
def test_statements_hold_across_year_end() -> None:
    """protects=the statements stay in balance and agree with the books
    across a year end, after any sequence of commands;
    fails_when=any tie fails as of any month end of either year;
    no_claim=three units, two vendors, generated data.
    """
    world = build_world(
        build_company("Alder Management", "admin@alder.example.com", "Alder")
    )
    books: Books = books_from(
        world.admin, 3, "2025-01", operating=10_000, reserve=20_000
    )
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
    executed_commands: dict[str, int] = dict.fromkeys((*COMMANDS, *CLOSES), 0)
    passed_over = 0
    # What the examples did, so that the property is not about a year end
    # that never mattered: closing entries of two lines or more, years with
    # nothing to close, approvals carried out with a date in a closed
    # month, and calls that ended for their month.
    shown = {
        "a closing entry of two lines or more": 0,
        "a year with nothing to close": 0,
        "an approval dated in a closed month": 0,
        "a call that ended period_closed": 0,
    }
    # How many lines each example's closing entry had, in the order the
    # examples ran; none for a year with nothing to close.
    closing_entry_lines: list[int | None] = []

    def close_everything() -> None:
        """January, February, and then the fiscal year 2024-03. Whatever
        the calls before it did, each of the three is carried out: the
        commands leave books that tie, and there is no bank account."""
        for name, command, payload in (
            ("close january", "close_period", close_payload(association_id, "2025-01")),
            (
                "close february",
                "close_period",
                close_payload(association_id, "2025-02"),
            ),
            (
                "close the year",
                "close_fiscal_year",
                close_year_payload(association_id, "2024-03"),
            ),
        ):
            outcome = run_command(command, payload, world.admin)
            assert (outcome.outcome, outcome.error_code) == ("executed", None), (
                name,
                outcome,
            )
            executed_commands[name] += 1
        row = FiscalYearClose.objects.get(association_id=association_id)
        assert (row.first_month.isoformat(), row.last_day.isoformat()) == (
            "2024-03-01",
            "2025-02-28",
        )
        if row.closing_entry_id is None:
            closing_entry_lines.append(None)
            shown["a year with nothing to close"] += 1
        else:
            lines = JournalLine.objects.filter(entry_id=row.closing_entry_id).count()
            assert lines >= 2
            closing_entry_lines.append(lines)
            shown["a closing entry of two lines or more"] += 1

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

    @settings(max_examples=100, deadline=None)
    @given(sequences())
    @example(ACROSS_THE_YEAR_END)
    @example(AN_EMPTY_YEAR)
    def check(sequence: list[Call]) -> None:
        nonlocal passed_over
        assert sequence.count(CLOSE) == 1
        with transaction.atomic():
            recorded: list[UUID] = []
            posted: list[str] = []
            closed = False
            for call in sequence:
                if call == CLOSE:
                    close_everything()
                    closed = True
                    continue
                outcome = run(call, recorded, posted)
                if outcome is None:
                    passed_over += 1
                    continue
                ending = (outcome.outcome, outcome.error_code)
                assert ending in ENDINGS, (call, outcome)
                seen.add(ending)
                executed_commands[call[0]] += outcome.outcome == "executed"
                in_closed_month = closed and call[DATE_AT[call[0]]] < NEW_YEAR
                if call[0] == "approve":
                    # An approval posts nothing, so its month does not
                    # matter: it never ends for it.
                    assert outcome.error_code != "period_closed", call
                    shown["an approval dated in a closed month"] += (
                        in_closed_month and outcome.outcome == "executed"
                    )
                elif in_closed_month:
                    # A call that would post an entry dated in a closed
                    # month is never carried out.
                    assert outcome.outcome == "rejected_invalid", (call, outcome)
                else:
                    assert outcome.error_code != "period_closed", (call, outcome)
                shown["a call that ended period_closed"] += (
                    outcome.error_code == "period_closed"
                )
            # As of every month end of the ledger, on both sides of the
            # year end, whichever calls were refused: every fund's balance
            # sheet is in balance, both aging statements agree with the
            # books, and each fund's year so far is the income statement's.
            assert_statements_tie(association_id, every_month=True)
            # The year is closed: the ledger's check of it reports
            # nothing, and no month from January to June shows a result of
            # earlier years, since the one earlier year is in the fund
            # balance accounts.
            assert year_end_problems(association_id) == []
            for period in MONTHS:
                sheet = statement("balance sheet", association_id, period)
                for fund in ("operating", "reserve"):
                    assert (
                        fund_of(sheet, fund)["fund_balance"]["prior_years_net_cents"]
                        == 0
                    ), (period, fund)
            transaction.set_rollback(True)

    check()
    # The explicit sequence carries out each of the seven commands, each of
    # the two closes and the close of the year; a call ended for its month;
    # an approval dated in a closed month was carried out; and the year
    # closed with an entry of two lines or more, and once with none.
    assert all(executed_commands.values()), executed_commands
    assert seen >= {
        ("executed", None),
        ("rejected_invalid", "period_closed"),
        ("rejected_invalid", "unbalanced"),
    }
    assert all(shown.values()), shown
    # The example written out by hand ran first: its year closed with the
    # seven lines worked out above it, and the second with no entry.
    assert closing_entry_lines[:2] == [7, None]
