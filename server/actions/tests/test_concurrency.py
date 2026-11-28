"""Two calls with one key that really overlap. This test commits."""

import secrets
import threading
from collections.abc import Callable
from typing import Any
from uuid import UUID

import pytest
from django.db import connection, transaction

from accounts.bootstrap import create_company
from actions.actor import Actor, CommandContext
from actions.commands.create_vendor import (
    CreateVendor,
    CreateVendorPayload,
    CreateVendorResult,
)
from actions.execute import CommandOutcome, execute
from actions.models import CommandResult
from audit.models import AuditEntry
from conftest import PASSWORD, staff_actor
from tenancy.context import set_company
from tenancy.models import Vendor

# Long enough for a thread that is not blocked to have finished many times
# over: a command takes a few milliseconds.
STILL_BLOCKED_AFTER = 1.0
GIVE_UP_AFTER = 30.0


def _in_own_transaction(
    call: Callable[[], CommandOutcome], out: dict[str, Any]
) -> None:
    """Thread body: run one execute() in its own transaction, on the
    thread's own connection, and keep what it returned or raised."""
    try:
        with transaction.atomic():
            out["outcome"] = call()
    except BaseException as exc:  # reported by the test, not swallowed
        out["error"] = exc
        raise
    finally:
        connection.close()


def _race(
    admin: Actor, key: str, payload: dict[str, str], a_raises: bool
) -> tuple[CommandOutcome, CommandOutcome]:
    """Run A and B with the same key so that they overlap. A's handler
    waits until released; B starts while A holds the key."""
    a_in_handler = threading.Event()
    release_a = threading.Event()
    real_handle = CreateVendor.handle
    calls: list[str] = []

    def patched(
        payload: CreateVendorPayload, ctx: CommandContext
    ) -> CreateVendorResult:
        calls.append(threading.current_thread().name)
        if threading.current_thread().name == "thread-a":
            a_in_handler.set()
            assert release_a.wait(GIVE_UP_AFTER), "thread A was never released"
            if a_raises:
                raise RuntimeError("A's handler failed once released")
        return real_handle(payload, ctx)

    def call() -> CommandOutcome:
        return execute("create_vendor", payload, key, admin)

    a_out: dict[str, Any] = {}
    b_out: dict[str, Any] = {}
    thread_a = threading.Thread(
        target=_in_own_transaction, args=(call, a_out), name="thread-a"
    )
    thread_b = threading.Thread(
        target=_in_own_transaction, args=(call, b_out), name="thread-b"
    )
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(CreateVendor, "handle", staticmethod(patched))
        try:
            thread_a.start()
            # A is inside its handler, so it has claimed the key and not
            # committed.
            assert a_in_handler.wait(GIVE_UP_AFTER), (
                "thread A never reached its handler"
            )
            thread_b.start()
            thread_b.join(STILL_BLOCKED_AFTER)
            # B must still be running: it is waiting on A's uncommitted claim.
            assert thread_b.is_alive(), f"B finished before A committed: {b_out}"
            assert "outcome" not in b_out
            assert calls == ["thread-a"]
        finally:
            # Always let A go, or a failed assertion would leave it waiting.
            release_a.set()
            thread_a.join(GIVE_UP_AFTER)
            if thread_b.ident is not None:
                thread_b.join(GIVE_UP_AFTER)
    assert not thread_a.is_alive() and not thread_b.is_alive()
    assert "error" not in a_out, a_out
    assert "error" not in b_out, b_out
    # B's handler runs only when A's call did not keep the key.
    assert calls == (["thread-a", "thread-b"] if a_raises else ["thread-a"])
    return a_out["outcome"], b_out["outcome"]


# serial: asserts that a thread is still blocked after one second, which a thread starved by other workers would pass as well
@pytest.mark.serial
def test_concurrent_same_key(django_db_blocker: Any) -> None:
    """protects=two overlapping calls with one key take effect once, and a
    failed first call frees the key;
    fails_when=B finishes before A commits, two rows are created, or B does
    not get A's stored result;
    no_claim=two threads, with the overlap forced by a patched handler; not
    a load test.
    """
    with django_db_blocker.unblock():
        # No wrapping test transaction: each thread really commits.
        assert not connection.in_atomic_block
        email = f"commit-{secrets.token_hex(8)}@example.com"
        with transaction.atomic():
            company_id, admin_id = create_company(
                "Concurrent Management", email, PASSWORD
            )
            admin = staff_actor(admin_id)

        def committed(key: str, name: str) -> tuple[int, int, int]:
            """(vendors with the name, stored results, audit entries) for
            the key, as another transaction now sees them."""
            with transaction.atomic():
                set_company(company_id)
                return (
                    Vendor.objects.filter(name=name).count(),
                    CommandResult.objects.filter(idempotency_key=key).count(),
                    AuditEntry.objects.filter(idempotency_key=key).count(),
                )

        # Case 1: A commits. B waits for it, then gets A's stored result.
        first, second = _race(
            admin,
            "same-key-commit",
            {"name": "Concurrent Paving", "trade": "paving"},
            a_raises=False,
        )
        assert (first.outcome, first.replayed) == ("executed", False)
        assert (second.outcome, second.replayed) == ("executed", True)
        assert second.audit_id == first.audit_id
        assert second.result == first.result
        assert first.result is not None
        assert isinstance(first.audit_id, UUID)
        assert committed("same-key-commit", "Concurrent Paving") == (1, 1, 1)

        # Case 2: A's handler raises once released. A ends failed and frees
        # the key; B, which was waiting, then claims it and executes.
        first, second = _race(
            admin,
            "same-key-failed",
            {"name": "Concurrent Roofing", "trade": "roofing"},
            a_raises=True,
        )
        assert (first.outcome, first.error_code) == ("failed", "internal_error")
        assert (second.outcome, second.replayed) == ("executed", False)
        assert second.audit_id != first.audit_id
        # One vendor, one stored result (B's), and one audit entry each.
        assert committed("same-key-failed", "Concurrent Roofing") == (1, 1, 2)

        assert not connection.in_atomic_block
        connection.close()
