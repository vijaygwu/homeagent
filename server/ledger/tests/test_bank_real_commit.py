"""The bank commands with calls that really overlap (L7-11a, and the cash a
transfer and a payment share): two recordings of one fee, two matches of
one journal line, an opening and a close of the ledger's first month, and
a transfer and a vendor payment that together exceed the cash, each in two
real connections.

Each test uses `django_db_blocker.unblock()` and no django_db mark, makes a
company of its own, and leaves its rows behind, as the tests in
test_real_commit.py do.
"""

from collections.abc import Callable
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import connection, transaction

from actions.execute import CommandOutcome, execute
from conftest import add_staff, staff_actor
from ledger.commands import (
    close_period,
    match_bank_line,
    open_bank_account,
    pay_vendor_bill,
    record_bank_item,
    transfer_between_funds,
)
from ledger.models import BankAccount, BankMatch, JournalEntry, Period
from ledger.tests.banking import (
    cash_balance,
    cash_line,
    import_statement,
    line_ids,
    match_line_payload,
    open_account,
    open_payload,
    transfer_payload,
)
from ledger.tests.books import CommittedBooks, commit_books
from ledger.tests.closing import close_payload
from ledger.tests.documents import assert_ties, bill, new_vendor, pay
from ledger.tests.payments import approve, new_bill, pay_payload
from ledger.tests.test_vendor_payment_real_commit import _race_for_the_association
from tenancy.context import set_company
from tenancy.models import Unit


def _a_new_unit(committed: CommittedBooks) -> Callable[[], UUID]:
    """A write that references the association row and takes no lock on it
    of its own: one unit row, inserted directly. It must not be held up by
    a command that has locked the association."""

    def insert() -> UUID:
        set_company(committed.company_id)
        return Unit.objects.create(
            company_id=committed.company_id,
            association_id=committed.books.association_id,
            label=f"U-{uuid4().hex[:8]}",
            street="1 Concurrent Way",
            city="Springfield",
            postal_code="00000",
        ).id

    return insert


def _call(
    name: str, payload: dict[str, Any], actor: Any
) -> Callable[[], CommandOutcome]:
    """One command under a key of its own, to be run in a thread."""
    return lambda: execute(name, payload, uuid4().hex, actor)


def _one_fee_twice(committed: CommittedBooks) -> tuple[Any, ...]:
    """Two `record_bank_item` calls for one fee line. The first is held just
    before it posts: it has locked the association and found the line
    unmatched."""
    admin, books = committed.admin, committed.books
    with transaction.atomic():
        set_company(committed.company_id)
        account = open_account(admin, books, "operating_cash", 10_000)
        statement = import_statement(
            admin, account, "2025-01", 10_000, [("2025-01-31", "fee", 25, "FEE")]
        )
        (fee,) = line_ids(statement)
    payload = {"bank_line_id": str(fee)}
    first, second = _race_for_the_association(
        record_bank_item,
        "post_entry",
        _call("record_bank_item", payload, admin),
        _call("record_bank_item", payload, admin),
        _a_new_unit(committed),
    )
    with transaction.atomic():
        set_company(committed.company_id)
        # One fee entry, one match, and the fee out of the cash once.
        entries = JournalEntry.objects.filter(
            association_id=books.association_id, kind="bank_item"
        )
        assert entries.count() == 1
        assert BankMatch.objects.filter(bank_line_id=fee).count() == 1
        assert cash_balance(books, "operating_cash", "2025-12-31") == 9_975
    return first, second, "already_matched"


def _one_journal_line_for_two_bank_lines(committed: CommittedBooks) -> tuple[Any, ...]:
    """Two `match_bank_line` calls that name the same journal line for two
    bank lines. The first is held just before it inserts its match."""
    admin, books = committed.admin, committed.books
    with transaction.atomic():
        set_company(committed.company_id)
        account = open_account(admin, books, "operating_cash", 10_000)
        unit_id = Unit.objects.create(
            company_id=committed.company_id,
            association_id=books.association_id,
            label="101",
            street="101 Concurrent Way",
            city="Springfield",
            postal_code="00000",
        ).id
        received = cash_line(pay(admin, unit_id, "2025-01-10", 100)["entry_id"])
        statement = import_statement(
            admin,
            account,
            "2025-01",
            10_000,
            [
                ("2025-01-11", "deposit", 100, "Counter deposit 1"),
                ("2025-01-11", "deposit", 100, "Counter deposit 2"),
            ],
        )
        one, other = line_ids(statement)
    first, second = _race_for_the_association(
        match_bank_line,
        "insert_matches",
        _call("match_bank_line", match_line_payload(one, [received]), admin),
        _call("match_bank_line", match_line_payload(other, [received]), admin),
        _a_new_unit(committed),
    )
    with transaction.atomic():
        set_company(committed.company_id)
        assert list(
            BankMatch.objects.filter(journal_line_id=received).values_list(
                "bank_line_id", flat=True
            )
        ) == [one]
        assert not BankMatch.objects.filter(bank_line_id=other).exists()
    return first, second, "already_matched"


def _open_before_close(committed: CommittedBooks) -> tuple[Any, ...]:
    """An `open_bank_account` that holds the first month's row while a
    `close_period` of that month arrives: the account is opened, and the
    close finds it without a statement."""
    admin, books = committed.admin, committed.books
    first, second = _race_for_the_association(
        open_bank_account,
        "opening_cash_cents",
        _call(
            "open_bank_account", open_payload(books, "operating_cash", 10_000), admin
        ),
        _call("close_period", close_payload(books.association_id, "2025-01"), admin),
        _a_new_unit(committed),
    )
    return first, second, "not_reconciled"


def _close_before_open(committed: CommittedBooks) -> tuple[Any, ...]:
    """A `close_period` of the first month that has run its checks and holds
    the month's row while an `open_bank_account` arrives: the month closes,
    and the opening finds it closed."""
    admin, books = committed.admin, committed.books
    first, second = _race_for_the_association(
        close_period,
        "period_figures",
        _call("close_period", close_payload(books.association_id, "2025-01"), admin),
        _call(
            "open_bank_account", open_payload(books, "operating_cash", 10_000), admin
        ),
        _a_new_unit(committed),
    )
    return first, second, "period_closed"


CASES: dict[str, Callable[[CommittedBooks], tuple[Any, ...]]] = {
    "one fee twice": _one_fee_twice,
    "one journal line for two bank lines": _one_journal_line_for_two_bank_lines,
    "an opening before a close": _open_before_close,
    "a close before an opening": _close_before_open,
}


# serial: asserts that a thread is still blocked after one second, which a thread starved by other workers would pass as well
@pytest.mark.serial
@pytest.mark.parametrize("case", CASES)
def test_concurrent_bank_commands(django_db_blocker: Any, case: str) -> None:
    """protects=two bank commands at once cannot match one line twice,
    record one fee twice, or put a bank account behind a closed month;
    fails_when=any of the three pairs of L7-11a ends with both calls
    executed;
    no_claim=two connections on one machine.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        committed = commit_books("Concurrent Bank", operating=10_000)
        books = committed.books

        first, second, refusal = CASES[case](committed)

        # The call that held the lock went through; the one that waited
        # found what it had done.
        assert (first.outcome, first.error_code) == ("executed", None), case
        assert (second.outcome, second.error_code) == ("rejected_invalid", refusal)
        with transaction.atomic():
            set_company(committed.company_id)
            # Never a closed month with a bank account behind it.
            closed = Period.objects.get(pk=books.periods["2025-01"].id).status
            accounts = BankAccount.objects.filter(
                association_id=books.association_id
            ).count()
            assert (closed, accounts) in {("open", 1), ("closed", 0)}, case
            assert (closed == "closed") == (case == "a close before an opening")
            assert_ties(books.association_id)
            # The bystander's unit was written while the first call was
            # held.
            assert Unit.objects.filter(association_id=books.association_id).exists()
        assert not connection.in_atomic_block
        connection.close()


# serial: asserts that a thread is still blocked after one second, which a thread starved by other workers would pass as well
@pytest.mark.serial
@pytest.mark.parametrize("first_call", ["transfer", "payment"])
def test_concurrent_transfer_and_payment(
    django_db_blocker: Any, first_call: str
) -> None:
    """A transfer and a vendor payment that together exceed the operating
    cash, at the same time in two connections, in either order: one ends
    `executed`, the other `insufficient_cash`, and the cash never goes
    below zero. They share the association lock."""
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        # 1,000 cents of operating cash from January 1; 600 owed to the
        # reserve fund from March 1; and an approved bill of 600.
        committed = commit_books("Concurrent Transfer", operating=1_000)
        admin, books = committed.admin, committed.books
        with transaction.atomic():
            set_company(committed.company_id)
            accountant_id, _ = add_staff(committed.company_id, "accountant")
            accountant = staff_actor(accountant_id)
            unit_id = Unit.objects.create(
                company_id=committed.company_id,
                association_id=books.association_id,
                label="101",
                street="101 Concurrent Way",
                city="Springfield",
                postal_code="00000",
            ).id
            bill(admin, unit_id, "2025-03", "2025-03-01", 2_400, 600)
            bill_id = new_bill(admin, books, new_vendor(admin), 600)
            approve(admin, bill_id, "2025-03-11")

        moving = _call(
            "transfer_between_funds",
            transfer_payload(books, "2025-03-20", 600),
            accountant,
        )
        paying = _call(
            "pay_vendor_bill",
            pay_payload(bill_id, "2025-03-20", 600, check_number=1),
            accountant,
        )
        # The first is held just before it posts: it has locked the
        # association and found the cash.
        if first_call == "transfer":
            first, second = _race_for_the_association(
                transfer_between_funds,
                "post_entry",
                moving,
                paying,
                _a_new_unit(committed),
            )
        else:
            first, second = _race_for_the_association(
                pay_vendor_bill, "post_entry", paying, moving, _a_new_unit(committed)
            )

        assert (first.outcome, first.error_code) == ("executed", None)
        assert (second.outcome, second.error_code) == (
            "rejected_invalid",
            "insufficient_cash",
        )
        with transaction.atomic():
            set_company(committed.company_id)
            # One of the two took its 600, and only one.
            assert cash_balance(books, "operating_cash", "2025-03-19") == 1_000
            assert cash_balance(books, "operating_cash", "2025-12-31") == 400
            kinds = set(
                JournalEntry.objects.filter(
                    association_id=books.association_id, entry_date="2025-03-20"
                ).values_list("kind", flat=True)
            )
            assert kinds == {
                "interfund_transfer" if first_call == "transfer" else "vendor_payment"
            }
            assert_ties(books.association_id)
        assert not connection.in_atomic_block
        connection.close()
