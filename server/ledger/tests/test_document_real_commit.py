"""The owner commands with calls that really overlap (L3-16): two commands
on one unit, in two real connections, never apply the same money twice.

Each test uses `django_db_blocker.unblock()` and no django_db mark, makes a
company of its own, and leaves its rows behind, as the tests in
test_real_commit.py do.
"""

import threading
from collections.abc import Callable
from types import ModuleType
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import connection, transaction

from actions.execute import CommandOutcome, execute
from conftest import executed
from ledger.commands import bill_assessment, record_owner_payment
from ledger.models import OwnerApplication
from ledger.tests.books import CommittedBooks, commit_books
from ledger.tests.documents import (
    assert_ties,
    bill_payload,
    open_cents,
    payment_payload,
    unapplied_cents,
    unit_balances,
)
from tenancy.context import set_company
from tenancy.models import Residency

# Long enough for a thread that is not blocked to have finished many times
# over: a command takes a few milliseconds.
STILL_BLOCKED_AFTER = 1.0
GIVE_UP_AFTER = 30.0
# A call that must not be blocked is given this long to finish.
DONE_WITHIN = 10.0


def _in_own_transaction(call: Callable[[], Any], out: dict[str, Any]) -> None:
    """Thread body: run one call in its own transaction, on the thread's own
    connection, and keep what it returned or raised."""
    try:
        with transaction.atomic():
            out["result"] = call()
    except BaseException as exc:  # reported by the test, not swallowed
        out["error"] = exc
        raise
    finally:
        connection.close()


def _race_for_the_unit(
    module: ModuleType,
    first: Callable[[], CommandOutcome],
    second: Callable[[], CommandOutcome],
    bystander: Callable[[], Any],
) -> tuple[CommandOutcome, CommandOutcome]:
    """Run `first` and `second` so that they overlap, and `bystander` while
    `first` is still open.

    `first` runs in thread A and is held inside `module.post_entry`, that is
    after its handler has locked the unit row and read what the unit has
    open or unapplied, and before it commits. `bystander` writes a row that
    references the same unit: it must finish while A is held, which a plain
    FOR UPDATE on the unit would prevent. `second` must still be waiting
    after a second; it finishes once A is released and has committed.
    """
    a_holds_the_lock = threading.Event()
    release_a = threading.Event()
    real_post_entry = module.post_entry

    def held_post_entry(*args: Any, **kwargs: Any) -> Any:
        if threading.current_thread().name == "thread-a":
            a_holds_the_lock.set()
            assert release_a.wait(GIVE_UP_AFTER), "thread A was never released"
        return real_post_entry(*args, **kwargs)

    outs: dict[str, dict[str, Any]] = {"a": {}, "b": {}, "c": {}}
    threads = {
        name: threading.Thread(
            target=_in_own_transaction, args=(call, outs[name]), name=f"thread-{name}"
        )
        for name, call in (("a", first), ("b", second), ("c", bystander))
    }
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(module, "post_entry", held_post_entry)
        try:
            threads["a"].start()
            assert a_holds_the_lock.wait(GIVE_UP_AFTER), "A never reached post_entry"
            # The no-key lock lets an insert that references the unit through.
            threads["c"].start()
            threads["c"].join(DONE_WITHIN)
            assert not threads["c"].is_alive(), "blocked by A's lock on the unit"
            # The second command on the same unit waits for A.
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


def _a_unit_and_a_person(committed: CommittedBooks) -> tuple[UUID, UUID]:
    """Commit a new unit in the books' association, and a person."""
    with transaction.atomic():
        set_company(committed.company_id)
        unit_id = executed(
            "create_unit",
            {
                "association_id": str(committed.books.association_id),
                "label": "101",
                "street": "101 Concurrent Way",
                "city": "Springfield",
                "postal_code": "00000",
            },
            committed.admin,
        )["unit_id"]
        person_id = executed(
            "create_person", {"full_name": "Concurrent Resident"}, committed.admin
        )["person_id"]
    return UUID(unit_id), UUID(person_id)


def _move_in(
    committed: CommittedBooks, unit_id: UUID, person_id: UUID
) -> Callable[[], UUID]:
    """A write that references the unit row and takes no lock on it of its
    own: one residency row, inserted directly."""

    def move_in() -> UUID:
        set_company(committed.company_id)
        return Residency.objects.create(
            company_id=committed.company_id,
            unit_id=unit_id,
            person_id=person_id,
            start_date="2025-01-01",
        ).id

    return move_in


# serial: asserts that a thread is still blocked after one second, which a thread starved by other workers would pass as well
@pytest.mark.serial
def test_concurrent_payments_one_charge(django_db_blocker: Any) -> None:
    """protects=two payments at once cannot both settle the same charge;
    fails_when=applications to the charge exceed its amount;
    no_claim=two connections on one machine.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        committed = commit_books("Concurrent Payments")
        admin, company_id, books = (
            committed.admin,
            committed.company_id,
            committed.books,
        )
        unit_id, person_id = _a_unit_and_a_person(committed)
        with transaction.atomic():
            billed = execute(
                "bill_assessment",
                bill_payload(unit_id, "2025-03", "2025-03-01", 100),
                uuid4().hex,
                admin,
            )
        assert billed.outcome == "executed" and billed.result is not None
        charge_id = UUID(billed.result["charge_id"])

        def pay(received_date: str, cents: int) -> Callable[[], CommandOutcome]:
            payload = payment_payload(unit_id, received_date, cents)
            return lambda: execute("record_owner_payment", payload, uuid4().hex, admin)

        # Each of the two would settle most of the charge on its own.
        first, second = _race_for_the_unit(
            record_owner_payment,
            pay("2025-03-05", 80),
            pay("2025-03-06", 70),
            _move_in(committed, unit_id, person_id),
        )

        assert (first.outcome, second.outcome) == ("executed", "executed")
        assert first.result is not None and second.result is not None
        # The first took what it asked for; the second found 20 still open,
        # and the rest of it is prepaid.
        assert (first.result["applied_cents"], first.result["prepaid_cents"]) == (80, 0)
        assert (second.result["applied_cents"], second.result["prepaid_cents"]) == (
            20,
            50,
        )
        with transaction.atomic():
            set_company(company_id)
            applied = list(
                OwnerApplication.objects.filter(charge_id=charge_id)
                .order_by("id")
                .values_list("payment_id", "amount_cents")
            )
            assert applied == [
                (UUID(first.result["payment_id"]), 80),
                (UUID(second.result["payment_id"]), 20),
            ]
            # At most the charge's amount in total.
            assert sum(cents for _, cents in applied) == 100
            assert open_cents(charge_id) == 0
            assert unapplied_cents(UUID(second.result["payment_id"])) == 50
            assert unit_balances(books, unit_id, "2025-03-06") == (0, 50)
            assert_ties(books.association_id)
            assert Residency.objects.filter(unit_id=unit_id).count() == 1
        assert not connection.in_atomic_block
        connection.close()


# serial: asserts that a thread is still blocked after one second, which a thread starved by other workers would pass as well
@pytest.mark.serial
def test_concurrent_bills_one_payment(django_db_blocker: Any) -> None:
    """Two bill_assessment calls for one unit, run at the same time in two
    real connections over one payment sitting in prepaid, apply at most the
    payment's amount in total; the rest of the second charge stays open."""
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        committed = commit_books("Concurrent Bills")
        admin, company_id, books = (
            committed.admin,
            committed.company_id,
            committed.books,
        )
        unit_id, person_id = _a_unit_and_a_person(committed)
        with transaction.atomic():
            paid = execute(
                "record_owner_payment",
                payment_payload(unit_id, "2025-03-01", 100),
                uuid4().hex,
                admin,
            )
        assert paid.outcome == "executed" and paid.result is not None
        payment_id = UUID(paid.result["payment_id"])

        def bill(label: str, due_date: str, cents: int) -> Callable[[], CommandOutcome]:
            payload = bill_payload(unit_id, label, due_date, cents)
            return lambda: execute("bill_assessment", payload, uuid4().hex, admin)

        first, second = _race_for_the_unit(
            bill_assessment,
            bill("2025-03", "2025-03-10", 80),
            bill("2025-04", "2025-04-01", 70),
            _move_in(committed, unit_id, person_id),
        )

        assert (first.outcome, second.outcome) == ("executed", "executed")
        assert first.result is not None and second.result is not None
        assert (first.result["applied_cents"], second.result["applied_cents"]) == (
            80,
            20,
        )
        with transaction.atomic():
            set_company(company_id)
            applied = list(
                OwnerApplication.objects.filter(payment_id=payment_id)
                .order_by("id")
                .values_list("charge_id", "amount_cents")
            )
            assert applied == [
                (UUID(first.result["charge_id"]), 80),
                (UUID(second.result["charge_id"]), 20),
            ]
            # At most the payment's amount in total.
            assert sum(cents for _, cents in applied) == 100
            assert unapplied_cents(payment_id) == 0
            assert open_cents(UUID(second.result["charge_id"])) == 50
            assert unit_balances(books, unit_id, "2025-04-01") == (50, 0)
            assert_ties(books.association_id)
        assert not connection.in_atomic_block
        connection.close()
