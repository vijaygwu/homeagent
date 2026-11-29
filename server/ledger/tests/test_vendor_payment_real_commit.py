"""The two vendor payment commands with calls that really overlap (L6-8):
two approvals of one bill, two payments of one bill, and two payments that
together exceed the cash, each in two real connections.

Each test uses `django_db_blocker.unblock()` and no django_db mark, makes a
company of its own, and leaves its rows behind, as the tests in
test_real_commit.py do.
"""

import threading
from collections.abc import Callable
from dataclasses import dataclass
from types import ModuleType
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import connection, transaction

from actions.actor import Actor
from actions.execute import CommandOutcome, execute
from conftest import add_staff, staff_actor
from ledger.commands import approve_vendor_bill, pay_vendor_bill
from ledger.models import VendorBillApproval, VendorPayment
from ledger.tests.books import Books, CommittedBooks, commit_books
from ledger.tests.closing import (
    DONE_WITHIN,
    GIVE_UP_AFTER,
    STILL_BLOCKED_AFTER,
    held_for,
    thread_for,
)
from ledger.tests.documents import assert_ties, new_vendor
from ledger.tests.payments import (
    approve,
    approve_payload,
    balance,
    new_bill,
    pay_payload,
)
from tenancy.context import set_company
from tenancy.models import Unit


def _race_for_the_association(
    module: ModuleType,
    held_at: str,
    first: Callable[[], CommandOutcome],
    second: Callable[[], CommandOutcome],
    bystander: Callable[[], Any],
) -> tuple[CommandOutcome, CommandOutcome]:
    """Run `first` and `second` so that they overlap, and `bystander` while
    `first` is still open.

    `first` runs in thread A and is held just before `module.<held_at>`,
    which its handler calls after it has locked the association row and
    read what the bill has, and before it writes or commits. `bystander`
    writes a row that references the same association: it must finish while
    A is held, which a plain FOR UPDATE on the association would prevent.
    `second` must still be waiting after a second; it finishes once A is
    released and has committed.
    """
    a_holds_the_lock = threading.Event()
    release_a = threading.Event()
    outs: dict[str, dict[str, Any]] = {"a": {}, "b": {}, "c": {}}
    threads = {
        name: thread_for(name, call, outs[name])
        for name, call in (("a", first), ("b", second), ("c", bystander))
    }
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(
            module,
            held_at,
            held_for("a", getattr(module, held_at), a_holds_the_lock, release_a),
        )
        try:
            threads["a"].start()
            assert a_holds_the_lock.wait(GIVE_UP_AFTER), f"A never reached {held_at}"
            # The no-key lock lets an insert that references the association
            # through.
            threads["c"].start()
            threads["c"].join(DONE_WITHIN)
            assert not threads["c"].is_alive(), "blocked by A's lock on the association"
            # The second command on the same association waits for A.
            threads["b"].start()
            threads["b"].join(STILL_BLOCKED_AFTER)
            assert threads["b"].is_alive(), (
                f"B finished before A committed: {outs['b']}"
            )
            assert "result" not in outs["b"]
        finally:
            # Always let A go, or a failed assertion would leave it waiting.
            release_a.set()
            for thread in threads.values():
                if thread.ident is not None:
                    thread.join(GIVE_UP_AFTER)
    assert not any(thread.is_alive() for thread in threads.values())
    for name in ("a", "b", "c"):
        assert "error" not in outs[name], (name, outs[name])
    return outs["a"]["result"], outs["b"]["result"]


@dataclass(frozen=True)
class Payables:
    """Committed books with a vendor, and a second staff member, so that one
    person approves and another pays."""

    committed: CommittedBooks
    accountant: Actor
    vendor_id: UUID

    @property
    def books(self) -> Books:
        return self.committed.books

    def bill(self, amount_cents: int, approved: bool = True) -> UUID:
        """Commit a bill dated March 10, approved by the admin on March 11
        unless `approved` is false."""
        with transaction.atomic():
            set_company(self.committed.company_id)
            bill_id = new_bill(
                self.committed.admin, self.books, self.vendor_id, amount_cents
            )
            if approved:
                approve(self.committed.admin, bill_id, "2025-03-11")
        return bill_id

    def a_new_unit(self) -> Callable[[], UUID]:
        """A write that references the association row and takes no lock on
        it of its own: one unit row, inserted directly."""

        def insert() -> UUID:
            set_company(self.committed.company_id)
            return Unit.objects.create(
                company_id=self.committed.company_id,
                association_id=self.books.association_id,
                label=f"U-{uuid4().hex[:8]}",
                street="1 Concurrent Way",
                city="Springfield",
                postal_code="00000",
            ).id

        return insert


def _payables(label: str, operating: int) -> Payables:
    committed = commit_books(label, operating=operating)
    with transaction.atomic():
        set_company(committed.company_id)
        accountant_id, _ = add_staff(committed.company_id, "accountant")
        accountant = staff_actor(accountant_id)
        vendor_id = new_vendor(committed.admin)
    return Payables(committed, accountant, vendor_id)


# serial: asserts that a thread is still blocked after one second, which a thread starved by other workers would pass as well
@pytest.mark.serial
def test_concurrent_approvals_of_one_bill(django_db_blocker: Any) -> None:
    """Two `approve_vendor_bill` calls for one bill at the same time, in two
    real connections: one ends `executed` and the other `already_approved`,
    never `duplicate`, and the bill has one approval."""
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        payables = _payables("Concurrent Approvals", operating=10_000)
        admin, accountant = payables.committed.admin, payables.accountant
        bill_id = payables.bill(500, approved=False)

        # The first leaves the date out, so its handler asks the database
        # for today's date after it has locked the association and found no
        # approval: that is where it is held.
        first, second = _race_for_the_association(
            approve_vendor_bill,
            "database_date",
            lambda: execute(
                "approve_vendor_bill", approve_payload(bill_id), uuid4().hex, admin
            ),
            lambda: execute(
                "approve_vendor_bill",
                approve_payload(bill_id, "2025-03-12"),
                uuid4().hex,
                accountant,
            ),
            payables.a_new_unit(),
        )

        assert (first.outcome, first.error_code) == ("executed", None)
        assert (second.outcome, second.error_code) == (
            "rejected_invalid",
            "already_approved",
        )
        with transaction.atomic():
            set_company(payables.committed.company_id)
            approval = VendorBillApproval.objects.get(bill_id=bill_id)
            assert (approval.approved_by_type, approval.approved_by_id) == (
                "staff",
                admin.id,
            )
            assert first.result is not None
            assert str(approval.id) == first.result["approval_id"]
            assert (
                Unit.objects.filter(
                    association_id=payables.books.association_id
                ).count()
                == 1
            )
        assert not connection.in_atomic_block
        connection.close()


# serial: asserts that a thread is still blocked after one second, which a thread starved by other workers would pass as well
@pytest.mark.serial
@pytest.mark.parametrize("case", ["one bill twice", "two bills over the cash"])
def test_concurrent_payments(django_db_blocker: Any, case: str) -> None:
    """protects=two payments at once cannot pay one bill twice or spend the
    same cash;
    fails_when=both calls post;
    no_claim=two connections on one machine.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        # 1,000 cents of operating cash from January 1, and bills of 600.
        payables = _payables("Concurrent Payments", operating=1_000)
        accountant, books = payables.accountant, payables.books
        first_bill = payables.bill(600)
        second_bill = first_bill if case == "one bill twice" else payables.bill(600)

        def pay(bill_id: UUID, check_number: int) -> Callable[[], CommandOutcome]:
            payload = pay_payload(bill_id, "2025-03-20", 600, check_number=check_number)
            return lambda: execute("pay_vendor_bill", payload, uuid4().hex, accountant)

        # The first is held just before it posts: it has locked the
        # association, found the bill approved and unpaid, and found the
        # cash.
        first, second = _race_for_the_association(
            pay_vendor_bill,
            "post_entry",
            pay(first_bill, 1),
            pay(second_bill, 2),
            payables.a_new_unit(),
        )

        assert (first.outcome, first.error_code) == ("executed", None)
        # The second found what the first had done: the bill paid, or the
        # cash gone.
        assert (second.outcome, second.error_code) == (
            "rejected_invalid",
            "already_paid" if case == "one bill twice" else "insufficient_cash",
        )
        with transaction.atomic():
            set_company(payables.committed.company_id)
            payments = VendorPayment.objects.filter(association_id=books.association_id)
            assert list(payments.values_list("bill_id", "check_number")) == [
                (first_bill, 1)
            ]
            # One payment's worth of cash left the account, and it never
            # went below zero.
            assert balance(books, "operating_cash", "2025-03-19") == 1_000
            assert balance(books, "operating_cash", "2025-12-31") == 400
            assert balance(
                books, "operating_payable", "2025-12-31", payables.vendor_id
            ) == (0 if case == "one bill twice" else -600)
            assert_ties(books.association_id)
            assert Unit.objects.filter(association_id=books.association_id).count() == 1
        assert not connection.in_atomic_block
        connection.close()
