"""A property of the ledger commands that holds for any sequence of calls.

Each Hypothesis example runs inside its own nested transaction, which is
rolled back, so every example starts from the same books. The books are
built once, outside the examples and without a fixture: the test uses the
django_db mark only, so Hypothesis has no function-scoped fixture to object
to.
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
from ledger.balances import account_balances, fund_totals
from ledger.chart import ACCOUNTS, INTERFUND_ROLES
from ledger.models import JournalEntry
from ledger.tests.books import Books, books_of, close_period, journal

ROLES = tuple(row.role for row in ACCOUNTS)
# Accounts a general entry can always use: no sub-ledger, and not one of the
# two interfund accounts, which must move together.
PLAIN = tuple(
    row
    for row in ACCOUNTS
    if row.subledger == "none" and row.role not in INTERFUND_ROLES
)
# February is closed before the examples run; 2024-12-31 and 2026-01-01 have
# no period.
OPEN_DATES = ("2025-01-31", "2025-03-01", "2025-03-10", "2025-06-30", "2025-12-31")
DATES = (*OPEN_DATES, "2025-02-14", "2024-12-31", "2026-01-01")
AS_OF = datetime.date(2026, 12, 31)

Rows = list[tuple[str, str, int]]
amounts = st.integers(min_value=1, max_value=10**12)
line = st.tuples(st.sampled_from(ROLES), st.sampled_from(("debit", "credit")), amounts)
dates = st.one_of(st.sampled_from(OPEN_DATES), st.sampled_from(DATES))


@st.composite
def balanced_lines(draw: st.DrawFn, plain_only: bool) -> Rows:
    """One to four pairs, each a debit and a credit of one amount inside one
    fund, so the entry balances in every fund. With `plain_only` it can
    always be posted. Without, it may name a sub-ledger account or one of
    the interfund accounts on its own, and is then refused."""
    rows: Rows = []
    for _ in range(draw(st.integers(min_value=1, max_value=4))):
        fund = draw(st.sampled_from(("operating", "reserve")))
        in_fund = [
            row.role for row in (PLAIN if plain_only else ACCOUNTS) if row.fund == fund
        ]
        cents = draw(amounts)
        rows.append((draw(st.sampled_from(in_fund)), "debit", cents))
        rows.append((draw(st.sampled_from(in_fund)), "credit", cents))
    if plain_only and draw(st.booleans()):
        # What the operating fund owes the reserve fund, moved on both sides.
        cents = draw(amounts)
        up = draw(st.booleans())
        rows += [
            ("operating_assessment_revenue", "debit" if up else "credit", cents),
            ("due_to_reserve", "credit" if up else "debit", cents),
            ("due_from_operating", "debit" if up else "credit", cents),
            ("reserve_assessment_revenue", "credit" if up else "debit", cents),
        ]
    shuffled: Rows = draw(st.permutations(rows))
    return shuffled


# One call: ("post", date, lines), or ("reverse", n, date) for the entry that
# is n-th from the last.
post = st.tuples(
    st.just("post"),
    dates,
    st.one_of(
        balanced_lines(plain_only=True),
        balanced_lines(plain_only=True),
        balanced_lines(plain_only=False),
        st.lists(line, min_size=2, max_size=6),
    ),
)
reverse = st.tuples(st.just("reverse"), st.integers(min_value=1, max_value=6), dates)
calls = st.lists(st.one_of(post, post, reverse), max_size=12)

Call = tuple[Any, ...]

# Run every time before the generated examples, so the property is always
# checked on a sequence that posts, reverses, and is refused in every way.
EVERY_ENDING: list[Call] = [
    (
        "post",
        "2025-03-10",
        [("expense_pool", "debit", 900), ("operating_cash", "credit", 900)],
    ),
    ("reverse", 1, "2025-03-11"),  # executed: the entry just posted
    ("reverse", 2, "2025-03-12"),  # already_reversed: the same entry
    ("reverse", 1, "2025-03-12"),  # not_reversible: a reversal
    ("reverse", 5, "2025-03-12"),  # not_reversible: the opening entry
    (  # unbalanced: off by a cent
        "post",
        "2025-03-10",
        [("expense_pool", "debit", 900), ("operating_cash", "credit", 899)],
    ),
    (  # unbalanced: zero in total, not inside each fund
        "post",
        "2025-03-10",
        [("operating_cash", "debit", 5), ("reserve_cash", "credit", 5)],
    ),
    (  # unbalanced: one interfund account without the other
        "post",
        "2025-03-10",
        [("due_from_operating", "debit", 5), ("reserve_cash", "credit", 5)],
    ),
    (  # subledger_account
        "post",
        "2025-03-10",
        [("assessments_receivable", "debit", 5), ("operating_cash", "credit", 5)],
    ),
    (  # period_closed
        "post",
        "2025-02-14",
        [("expense_pool", "debit", 5), ("operating_cash", "credit", 5)],
    ),
    (  # no_period
        "post",
        "2026-01-01",
        [("expense_pool", "debit", 5), ("operating_cash", "credit", 5)],
    ),
    (  # executed: the largest amount, through both interfund accounts
        "post",
        "2025-12-31",
        [
            ("operating_assessment_revenue", "debit", 10**12),
            ("due_to_reserve", "credit", 10**12),
            ("due_from_operating", "debit", 10**12),
            ("reserve_assessment_revenue", "credit", 10**12),
        ],
    ),
    ("reverse", 1, "2025-02-14"),  # period_closed: the entry just posted
]


@pytest.mark.django_db
def test_ledger_commands_keep_funds_balanced() -> None:
    """protects=no sequence of commands unbalances a fund;
    fails_when=after an executed call a fund's total is not zero, or a
    refused call changed the journal;
    no_claim=generated lines on one association; 100 examples.
    """
    world = build_world(
        build_company("Alder Management", "admin@alder.example.com", "Alder")
    )
    books: Books = books_of(world.association_id)
    close_period(books.periods["2025-02"].id)
    seen: set[tuple[str, str | None]] = set()
    executed_calls = 0

    def run(call: Call) -> CommandOutcome:
        if call[0] == "post":
            _, entry_date, rows = call
            return run_command(
                "post_journal_entry",
                books.entry(*rows, entry_date=entry_date),
                world.admin,
            )
        _, back, entry_date = call
        entries = list(
            JournalEntry.objects.filter(association_id=books.association_id)
            .order_by("-id")
            .values_list("id", flat=True)
        )
        return run_command(
            "reverse_journal_entry",
            {
                "entry_id": str(entries[(back - 1) % len(entries)]),
                "entry_date": entry_date,
                "memo": "Property reversal",
            },
            world.admin,
        )

    @settings(max_examples=100, deadline=None)
    @given(calls)
    @example(EVERY_ENDING)
    def check(sequence: list[Call]) -> None:
        nonlocal executed_calls
        with transaction.atomic():
            for call in sequence:
                before = journal(books.association_id)
                outcome = run(call)
                seen.add((outcome.outcome, outcome.error_code))
                after = journal(books.association_id)
                if outcome.outcome == "executed":
                    executed_calls += 1
                    assert len(after[0]) == len(before[0]) + 1
                    assert after[0][: len(before[0])] == before[0]
                    assert after[1][: len(before[1])] == before[1]
                    totals = fund_totals(books.association_id, AS_OF)
                    assert len(totals) == 2
                    assert set(totals.values()) == {0}, call
                    # The two interfund accounts still mirror each other.
                    balances = account_balances(books.association_id, AS_OF)
                    assert (
                        balances[books.accounts["due_to_reserve"].id]
                        + balances[books.accounts["due_from_operating"].id]
                        == 0
                    )
                else:
                    assert outcome.outcome == "rejected_invalid", (call, outcome)
                    assert after == before, call
            transaction.set_rollback(True)

    check()
    # The generated sequences post entries too, not only the explicit one,
    # which posts three.
    assert executed_calls > 3
    # The explicit example alone reaches every way a call can end, and no
    # call ends any other way: none is `failed`.
    assert seen == {
        ("executed", None),
        ("rejected_invalid", "unbalanced"),
        ("rejected_invalid", "subledger_account"),
        ("rejected_invalid", "period_closed"),
        ("rejected_invalid", "no_period"),
        ("rejected_invalid", "already_reversed"),
        ("rejected_invalid", "not_reversible"),
    }
