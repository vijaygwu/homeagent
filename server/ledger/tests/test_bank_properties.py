"""A property of matching and reconciling that holds for any month and any
statement of it (the property row of the child 7 spec's Testing Plan).

Each Hypothesis example runs inside its own nested transaction, which is
rolled back, so every example starts from the same books. The books are
built once, outside the examples and without a fixture, as in
test_vendor_payment_properties.py.
"""

import datetime
from collections import defaultdict

import pytest
from django.db import transaction
from hypothesis import example, given, settings
from hypothesis import strategies as st

from actions.tests.world import build_world
from conftest import build_company, executed
from ledger.balances import fund_totals
from ledger.bank import figures
from ledger.checks import bank_problems
from ledger.models import BankStatement
from ledger.tests.banking import (
    StatementLine,
    import_statement,
    line_ids,
    match_statement,
    open_account,
    reconcile,
    record_item,
    transfer,
)
from ledger.tests.books import new_books
from ledger.tests.closing import close
from ledger.tests.documents import bill, no_problems, payment_payload, problems
from ledger.tests.payments import FAR_FUTURE, approve, new_bill, pay_bill

OPENING_OPERATING = 1_000_000
OPENING_RESERVE = 500_000
# What the operating fund owes the reserve fund from January 1: the most a
# transfer can move.
OWED = 50_000
MONTH_END = datetime.date(2025, 1, 31)

# One owner payment: (day of January, cents, method, whether the bank shows
# the deposit of its day and method, days until the deposit reaches the
# bank). The deposit of a day and method is one line for all its payments;
# the first payment of the batch says whether and when the bank shows it.
OwnerPayment = tuple[int, int, str, bool, int]
# One vendor payment: (day paid, cents, method, shown, days until it reaches
# the bank).
VendorPayment = tuple[int, int, str, bool, int]
# The month's one transfer: (day, cents, whether the operating account's
# statement shows it, whether the reserve account's does).
Transfer = tuple[int, int, bool, bool]
Month = tuple[list[OwnerPayment], list[VendorPayment], Transfer, int | None, int | None]

lags = st.integers(0, 3)
owner_payments = st.lists(
    st.tuples(
        st.integers(1, 28),
        st.integers(1, 50_000),
        st.sampled_from(("ach", "check", "card")),
        st.booleans(),
        lags,
    ),
    max_size=6,
)
vendor_payments = st.lists(
    st.tuples(
        st.integers(2, 28),
        st.integers(1, 20_000),
        st.sampled_from(("check", "ach")),
        st.booleans(),
        lags,
    ),
    max_size=4,
)
transfers = st.tuples(
    st.integers(1, 28), st.integers(1, OWED), st.booleans(), st.booleans()
)
# A fee on the operating account and interest on the reserve account, or
# neither.
bank_items = st.one_of(st.none(), st.integers(1, 5_000))
months = st.tuples(owner_payments, vendor_payments, transfers, bank_items, bank_items)

# A month in which the bank shows everything, with two payments in one
# deposit; and one in which it shows nothing at all.
EVERYTHING_SHOWN: Month = (
    [
        (10, 30_000, "check", True, 1),
        (10, 5_000, "check", False, 3),
        (10, 700, "ach", True, 0),
        (28, 20_000, "card", True, 3),
    ],
    [(20, 12_500, "check", True, 3), (28, 7_000, "ach", True, 0)],
    (25, OWED, True, True),
    1_500,
    300,
)
NOTHING_SHOWN: Month = (
    [(10, 30_000, "check", False, 1), (31 - 3, 20_000, "ach", False, 0)],
    [(20, 12_500, "check", False, 3)],
    (25, 1, False, False),
    None,
    None,
)


def _day(day_of_january: int) -> str:
    return f"2025-01-{day_of_january:02d}"


@pytest.mark.django_db
def test_any_statement_of_a_month_reconciles() -> None:
    """For any generated month of owner payments, vendor payments and one
    transfer, and a statement that shows any subset of them: after
    matching, the four figures satisfy rule 9 and are the ones worked out
    here from what the statement leaves out, and `bank_problems` reports
    nothing once reconciled. The month then closes."""
    world = build_world(
        build_company("Alder Management", "admin@alder.example.com", "Alder")
    )
    admin, manager = world.admin, world.actors["manager"]
    books = new_books(admin, operating=OPENING_OPERATING, reserve=OPENING_RESERVE)
    association_id = books.association_id
    operating = open_account(admin, books, "operating_cash", OPENING_OPERATING)
    reserve = open_account(admin, books, "reserve_cash", OPENING_RESERVE)
    unit_id = world.fresh_unit(association_id)
    bill(admin, unit_id, "2025-01", "2025-01-01", 4 * OWED, OWED)
    vendor_id = world.company.vendor_id
    cash = {
        role: books.accounts[role].id for role in ("operating_cash", "reserve_cash")
    }
    seen = {"in transit": 0, "outstanding": 0, "all at the bank": 0}

    def run(month: Month) -> None:
        received, paid, (moved_on, moved_cents, shown_out, shown_in), fee, interest = (
            month
        )
        operating_lines: list[StatementLine] = []
        reserve_lines: list[StatementLine] = []
        # What the statement leaves out, worked out here from the month.
        in_transit = outstanding = reserve_in_transit = 0

        # Owner payments, and one deposit for each day and method the bank
        # shows.
        batches: defaultdict[tuple[int, str], list[OwnerPayment]] = defaultdict(list)
        for payment in received:
            day, cents, method, _, _ = payment
            executed(
                "record_owner_payment",
                payment_payload(unit_id, _day(day), cents, method),
                admin,
            )
            batches[(day, method)].append(payment)
        for (day, method), batch in batches.items():
            total = sum(cents for _, cents, _, _, _ in batch)
            _, _, _, shown, lag = batch[0]
            if shown:
                operating_lines.append(
                    (
                        _day(min(day + lag, 31)),
                        "deposit",
                        total,
                        f"DEP-{method}-{_day(day)}",
                    )
                )
            else:
                in_transit += total

        # Vendor payments: each a bill invoiced on the 1st, approved by the
        # manager that day and paid by the admin.
        for number, (day, cents, method, shown, lag) in enumerate(paid, start=1):
            bill_id = new_bill(admin, books, vendor_id, cents, "2025-01-01")
            approve(manager, bill_id, "2025-01-01")
            if method == "check":
                pay_bill(admin, bill_id, _day(day), cents, check_number=1000 + number)
                reference = str(1000 + number)
            else:
                reference = f"ACH-{number:06d}"
                pay_bill(
                    admin, bill_id, _day(day), cents, method="ach", reference=reference
                )
            if shown:
                operating_lines.append(
                    (_day(min(day + lag, 31)), method, cents, reference)
                )
            else:
                outstanding += cents

        # The transfer: out of the operating account and into the reserve
        # account, each on its own statement or on neither.
        transfer(admin, books, _day(moved_on), moved_cents)
        if shown_out:
            operating_lines.append(
                (_day(moved_on), "transfer", moved_cents, "TRF-2025-01", "out")
            )
        else:
            outstanding += moved_cents
        if shown_in:
            reserve_lines.append(
                (_day(moved_on), "transfer", moved_cents, "TRF-2025-01", "in")
            )
        else:
            reserve_in_transit += moved_cents
        if fee is not None:
            operating_lines.append(("2025-01-31", "fee", fee, "FEE-2025-01"))
        if interest is not None:
            reserve_lines.append(("2025-01-31", "interest", interest, "INT-2025-01"))

        # What the books must hold at the month's end.
        ledger = {
            "operating_cash": OPENING_OPERATING
            + sum(cents for _, cents, _, _, _ in received)
            - sum(cents for _, cents, _, _, _ in paid)
            - moved_cents
            - (fee or 0),
            "reserve_cash": OPENING_RESERVE + moved_cents + (interest or 0),
        }
        expected = {
            operating: (ledger["operating_cash"], in_transit, outstanding),
            reserve: (ledger["reserve_cash"], reserve_in_transit, 0),
        }

        for account, opening, lines, items in (
            (operating, OPENING_OPERATING, operating_lines, fee is not None),
            (reserve, OPENING_RESERVE, reserve_lines, interest is not None),
        ):
            statement = import_statement(
                admin,
                account,
                "2025-01",
                opening,
                sorted(lines, key=lambda line: line[0]),
            )
            # Every line the bank shows is matched by the rule of its kind,
            # but the fee and the interest, which are recorded.
            assert match_statement(admin, statement) == {
                "matched": len(lines) - items,
                "unmatched": int(items),
            }, (lines, month)
            for line_id, line in zip(
                line_ids(statement),
                sorted(lines, key=lambda line: line[0]),
                strict=True,
            ):
                if line[1] in ("fee", "interest"):
                    record_item(admin, line_id)

            role = "operating_cash" if account == operating else "reserve_cash"
            found = figures(association_id, cash[role], MONTH_END)
            closing = BankStatement.objects.get(pk=statement).closing_balance_cents
            # The three figures of the books are the ones worked out above,
            # and with the statement's closing balance they satisfy rule 9.
            assert (
                found.ledger_balance_cents,
                found.deposits_in_transit_cents,
                found.outstanding_payments_cents,
            ) == expected[account], month
            assert closing == (
                found.ledger_balance_cents
                - found.deposits_in_transit_cents
                + found.outstanding_payments_cents
            ), month
            result = reconcile(admin, statement)
            assert (
                result["statement_closing_cents"],
                result["ledger_balance_cents"],
                result["deposits_in_transit_cents"],
                result["outstanding_payments_cents"],
            ) == (closing, *expected[account])

        # Once reconciled the bank check reports nothing, on any date, and
        # neither does any other check; and the month closes.
        for as_of in (MONTH_END, datetime.date.fromisoformat(FAR_FUTURE)):
            assert bank_problems(association_id, as_of) == []
            assert problems(association_id, as_of) == no_problems(), month
            assert set(fund_totals(association_id, as_of).values()) == {0}
        assert close(admin, association_id, "2025-01")["accounts"] == 26

        seen["in transit"] += in_transit > 0
        seen["outstanding"] += outstanding > 0
        seen["all at the bank"] += not (in_transit or outstanding or reserve_in_transit)

    @settings(max_examples=100, deadline=None)
    @given(months)
    @example(EVERYTHING_SHOWN)
    @example(NOTHING_SHOWN)
    def check(month: Month) -> None:
        with transaction.atomic():
            run(month)
            transaction.set_rollback(True)

    check()
    # The generated months left deposits in transit and payments
    # outstanding, and some statements showed everything.
    assert seen["in transit"] > 5 and seen["outstanding"] > 5, seen
    assert seen["all at the bank"] >= 1, seen
