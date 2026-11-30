"""Two people who act on one email at the same moment (I2-3 of
docs/specs/i2-a-next-step-in-the-inbox.md), in two real connections: two
bills recorded by hand from one email, and one email set aside twice.

The tests use `django_db_blocker.unblock()` and no django_db mark, make a
company of their own, and leave their rows behind, as the tests in
agents/tests/test_close_real_commit.py do. Each holds a thread still
blocked after a second, and so each is marked `serial`: the gate runs them
after the side-by-side tests, alone. This file holds no test that is
rolled back.
"""

import secrets
import threading
from typing import Any
from uuid import UUID

import pytest
from django.db import connection, transaction

from accounts.bootstrap import create_staff
from actions import execute as execute_module
from actions.actor import Actor
from actions.execute import execute
from agents.handling import bill_key, bills_under_keys
from agents.models import EmailHandling
from conftest import PASSWORD, executed, staff_actor
from ledger.commands import record_vendor_invoice
from ledger.models import JournalEntry, VendorBill
from ledger.posting import post_entry
from ledger.tests.books import CommittedBooks, commit_books
from ledger.tests.closing import (
    GIVE_UP_AFTER,
    STILL_BLOCKED_AFTER,
    held_for,
    thread_for,
)
from tenancy.context import set_company


def _committed_inbox(label: str) -> tuple[CommittedBooks, Actor, UUID, UUID]:
    """A committed company with a ledger, a second staff member, a vendor
    and one new email: the books, the second person, the vendor's id and
    the email's."""
    committed = commit_books(label, operating=100_000)
    with transaction.atomic():
        set_company(committed.company_id)
        accountant = staff_actor(
            create_staff(
                committed.company_id,
                f"commit-{secrets.token_hex(8)}@example.com",
                "accountant",
                PASSWORD,
            )
        )
        vendor_id = UUID(
            executed(
                "create_vendor",
                {"name": "Concurrent Lawn Care", "trade": "landscaping"},
                committed.admin,
            )["vendor_id"]
        )
        email_id = UUID(
            executed(
                "receive_invoice_email",
                {
                    "source_key": "commit:1",
                    "received_date": "2025-03-10",
                    "from_address": "Concurrent Lawn Care <billing@example.com>",
                    "subject": "Invoice CC-1",
                    "body": "Invoice number: CC-1\nAmount due: $50.00",
                },
                committed.admin,
            )["email_id"]
        )
    return committed, accountant, vendor_id, email_id


# serial: asserts that a thread is still blocked after one second, which a thread starved by other workers would pass as well
@pytest.mark.serial
def test_two_bills_at_once_from_one_email_leave_one(django_db_blocker: Any) -> None:
    """protects=I2-3 and design rule 1: one email leads to one bill by
    hand, whatever is sent at the same moment;
    fails_when=two people who record a bill from one email at once, with
    two amounts, leave two bills or two entries; the second is not held
    while the first holds the email's key; or once the first has committed
    the second ends anything but `key_reuse_mismatch`;
    no_claim=two threads of one process, each with a connection of its
    own; the first is held just before it posts its entry, with the key
    claimed and nothing committed.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        committed, accountant, vendor_id, email_id = _committed_inbox(
            "Concurrent Bills"
        )
        books = committed.books
        payload = {
            "association_id": str(books.association_id),
            "vendor_id": str(vendor_id),
            "invoice_number": "CC-1",
            "invoice_date": "2025-03-10",
            "amount_cents": 5_000,
            "expense_account_id": books.account_id("expense_landscaping"),
            "description": "Mowing",
        }

        def record(actor: Actor, amount: int) -> Any:
            return lambda: execute(
                "record_vendor_invoice",
                {**payload, "amount_cents": amount},
                bill_key(email_id),
                actor,
            )

        reached, release = threading.Event(), threading.Event()
        outs: dict[str, dict[str, Any]] = {"a": {}, "b": {}}
        threads = {
            "a": thread_for("a", record(committed.admin, 5_000), outs["a"]),
            "b": thread_for("b", record(accountant, 5_001), outs["b"]),
        }
        with pytest.MonkeyPatch.context() as patch:
            # The first is held where it has claimed the email's key and
            # has posted nothing yet.
            patch.setattr(
                record_vendor_invoice,
                "post_entry",
                held_for("a", post_entry, reached, release),
            )
            try:
                threads["a"].start()
                assert reached.wait(GIVE_UP_AFTER), "the first never posted"
                # The second waits for the first at the key.
                threads["b"].start()
                threads["b"].join(STILL_BLOCKED_AFTER)
                assert threads["b"].is_alive(), f"the second finished: {outs['b']}"
                assert "result" not in outs["b"]
            finally:
                release.set()
                for thread in threads.values():
                    if thread.ident is not None:
                        thread.join(GIVE_UP_AFTER)
        assert not any(thread.is_alive() for thread in threads.values())
        for name in ("a", "b"):
            assert "error" not in outs[name], (name, outs[name])
        first, second = outs["a"]["result"], outs["b"]["result"]

        assert first.outcome == "executed"
        # The second waited, then found the first one's result under the
        # key: another call, so it is refused, and posts nothing.
        assert (second.outcome, second.error_code) == (
            "rejected_invalid",
            "key_reuse_mismatch",
        )
        with transaction.atomic():
            set_company(committed.company_id)
            (bill,) = VendorBill.objects.filter(association_id=books.association_id)
            assert (str(bill.id), bill.amount_cents) == (
                first.result["bill_id"],
                5_000,
            )
            assert bills_under_keys([email_id]) == {email_id: bill.id}
            (entry,) = JournalEntry.objects.filter(
                association_id=books.association_id, kind="vendor_invoice"
            )
            assert str(entry.id) == first.result["entry_id"]
        assert not connection.in_atomic_block
        connection.close()


# serial: asserts that a thread is still blocked after one second, and commits rows that two threads race for
@pytest.mark.serial
def test_one_email_set_aside_twice_at_once_is_finished_once(
    django_db_blocker: Any,
) -> None:
    """protects=I2-3: an email is finished once, whatever is sent at the
    same moment: the unique key on a handling's email stops the second;
    fails_when=two calls that set one email aside at once leave two rows
    of `email_handling`; the second is not held while the first's row is
    not committed; or the second ends anything but `already_finished` or
    `duplicate`;
    no_claim=two threads of one process, each with a connection of its
    own; the first is held after its handler wrote the row and before its
    transaction ends.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        committed, accountant, _, email_id = _committed_inbox("Concurrent Set Asides")

        def set_aside(actor: Actor, reason: str) -> Any:
            return lambda: execute(
                "mark_email_set_aside",
                {"email_id": str(email_id), "reason": reason, "note": None},
                f"commit:set-aside:{reason}",
                actor,
            )

        reached, release = threading.Event(), threading.Event()
        outs: dict[str, dict[str, Any]] = {"a": {}, "b": {}}
        threads = {
            "a": thread_for("a", set_aside(committed.admin, "not_invoice"), outs["a"]),
            "b": thread_for("b", set_aside(accountant, "duplicate"), outs["b"]),
        }
        with pytest.MonkeyPatch.context() as patch:
            # The first is held where its handler has written the row and
            # the call has not ended: the row is not committed.
            patch.setattr(
                execute_module,
                "_conclude",
                held_for("a", execute_module._conclude, reached, release),
            )
            try:
                threads["a"].start()
                assert reached.wait(GIVE_UP_AFTER), "the first never wrote its row"
                # The second does not see the first one's row, writes its
                # own, and waits at the unique key.
                threads["b"].start()
                threads["b"].join(STILL_BLOCKED_AFTER)
                assert threads["b"].is_alive(), f"the second finished: {outs['b']}"
                assert "result" not in outs["b"]
            finally:
                release.set()
                for thread in threads.values():
                    if thread.ident is not None:
                        thread.join(GIVE_UP_AFTER)
        assert not any(thread.is_alive() for thread in threads.values())
        for name in ("a", "b"):
            assert "error" not in outs[name], (name, outs[name])
        first, second = outs["a"]["result"], outs["b"]["result"]

        assert first.outcome == "executed"
        assert second.outcome == "rejected_invalid"
        assert second.error_code in ("already_finished", "duplicate")
        with transaction.atomic():
            set_company(committed.company_id)
            (row,) = EmailHandling.objects.filter(email_id=email_id)
            assert (str(row.id), row.kind, row.reason, row.staff_user_id) == (
                first.result["handling_id"],
                "set_aside",
                "not_invoice",
                committed.admin.id,
            )
        assert not connection.in_atomic_block
        connection.close()
