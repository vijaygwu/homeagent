"""Two people who act on one bill to check at the same moment (criterion 9 of
docs/specs/a1-agent-track-record.md), in two real connections: two checks,
a check beside an approval, in each of the two orders, two rulings on one
check, and two reports of a mistake in one bill.

The tests use `django_db_blocker.unblock()` and no django_db mark, make a
company of their own, and leave their rows behind, as the tests in
agents/tests/test_inbox_real_commit.py do. Each holds a thread still
blocked after a second, and so each is marked `serial`: the gate runs them
after the side-by-side tests, alone. This file holds no test that is
rolled back.
"""

import secrets
import threading
from collections.abc import Callable
from types import SimpleNamespace
from typing import Any
from uuid import UUID

import pytest
from django.db import connection, transaction

from accounts.bootstrap import create_staff
from actions import execute as execute_module
from actions.actor import Actor
from actions.execute import CommandOutcome, execute
from actions.models import Proposal
from agents.models import InvoiceCheck, InvoiceCheckRuling, InvoiceMistake
from agents.tests.check_support import (
    Read,
    approve,
    as_read,
    check,
    opened,
    read_bill,
)
from agents.tests.support import Inbox
from conftest import PASSWORD, ApiClient, executed, staff_actor
from ledger.models import VendorBill
from ledger.tests.books import commit_books
from ledger.tests.closing import (
    GIVE_UP_AFTER,
    STILL_BLOCKED_AFTER,
    held_for,
    thread_for,
)
from tenancy.context import set_company

Call = Callable[[], CommandOutcome]


def _committed_bill(label: str) -> tuple[Inbox, Read, ApiClient]:
    """A committed company with one bill that waits for a check, an
    accountant and a manager to act on it, and a client signed in."""
    committed = commit_books(label, operating=1_000_000)
    with transaction.atomic():
        set_company(committed.company_id)
        emails = {
            role: f"commit-{secrets.token_hex(8)}@example.com"
            for role in ("accountant", "manager")
        }
        actors: dict[str, Actor] = {
            role: staff_actor(create_staff(committed.company_id, email, role, PASSWORD))
            for role, email in emails.items()
        }
        vendor_id = executed(
            "create_vendor",
            {"name": "Concurrent Lawn Care", "trade": "landscaping"},
            committed.admin,
        )["vendor_id"]
        # What the inbox's helpers ask of a world: a company, its admin and
        # an actor by role.
        world: Any = SimpleNamespace(
            company=SimpleNamespace(id=committed.company_id),
            admin=committed.admin,
            actors={"admin": committed.admin, **actors},
        )
        inbox = Inbox(
            world=world,
            association_id=committed.books.association_id,
            association_name="Concurrent Association",
            bare_association_id=committed.books.association_id,
            vendor_id=UUID(vendor_id),
            vendor_name="Concurrent Lawn Care",
            vendor_email="concurrent@example.com",
        )
        read = read_bill(inbox)
    client = ApiClient()
    assert client.login(emails["accountant"]).status_code == 200
    return inbox, read, client


def _check(inbox: Inbox, read: Read, role: str, key: str, **change: Any) -> Call:
    return lambda: execute(
        "check_invoice_coding",
        {
            "email_id": str(read.email_id),
            "not_a_bill": False,
            "bill": as_read(read, **change),
        },
        key,
        inbox.world.actors[role],
    )


def _approve(inbox: Inbox, read: Read) -> Call:
    return lambda: execute(
        "approve_proposal",
        {"proposal_id": str(read.proposal_id)},
        "commit:approve",
        inbox.world.actors["manager"],
    )


def _held_then_second(first: Call, second: Call) -> tuple[CommandOutcome, Any]:
    """Both calls at once, in this order: the first is held where its handler
    has done its work and nothing is committed, and the second must still
    wait for it a second later. What each ended with."""
    reached, release = threading.Event(), threading.Event()
    outs: dict[str, dict[str, Any]] = {"a": {}, "b": {}}
    threads = {
        "a": thread_for("a", first, outs["a"]),
        "b": thread_for("b", second, outs["b"]),
    }
    real = execute_module._conclude
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(
            execute_module, "_conclude", held_for("a", real, reached, release)
        )
        try:
            threads["a"].start()
            assert reached.wait(GIVE_UP_AFTER), "the first never did its work"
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
    return outs["a"]["result"], outs["b"]["result"]


def _ended(outcome: CommandOutcome) -> tuple[str, str | None]:
    return outcome.outcome, outcome.error_code


def _stored(inbox: Inbox, read: Read) -> tuple[list[list[str]], str, int]:
    """In what each stored check of the email differs, the proposal's status
    and how many bills its association has, as a new transaction sees them."""
    with transaction.atomic():
        set_company(inbox.company_id)
        return (
            list(
                InvoiceCheck.objects.filter(email_id=read.email_id).values_list(
                    "differs", flat=True
                )
            ),
            Proposal.objects.get(pk=read.proposal_id).status,
            VendorBill.objects.filter(association_id=inbox.association_id).count(),
        )


# serial: asserts that a thread is still blocked after one second, which a thread starved by other workers would pass as well
@pytest.mark.serial
def test_two_checks_at_once_of_one_bill_leave_one(django_db_blocker: Any) -> None:
    """protects=criterion 9: a bill is checked once, by one person who had
    not been told the answer;
    fails_when=two people who check one email at once leave two checks, or
    the later one's; the second is not held while the first's is not
    committed; or once it is, the second ends anything but
    `already_checked`, which is what the page has words for;
    no_claim=two threads of one process, each with a connection of its own.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        inbox, read, client = _committed_bill("Concurrent Checks")
        first, second = _held_then_second(
            _check(inbox, read, "accountant", "commit:check:1"),
            _check(inbox, read, "manager", "commit:check:2", amount_cents=1),
        )
        assert _ended(first) == ("executed", None)
        assert _ended(second) == ("rejected_invalid", "already_checked")
        assert _stored(inbox, read) == ([[]], "pending", 0)
        assert opened(client, read.email_id)["check_state"] == "right"
        assert not connection.in_atomic_block
        connection.close()


# serial: asserts that a thread is still blocked after one second, which a thread starved by other workers would pass as well
@pytest.mark.serial
@pytest.mark.parametrize(
    ("change", "differs", "state"),
    [({}, [], "right"), ({"amount_cents": 1}, ["amount"], "to_settle")],
    ids=["the same", "another amount"],
)
def test_an_approval_that_waited_for_a_check_goes_through(
    django_db_blocker: Any, change: dict[str, Any], differs: list[str], state: str
) -> None:
    """protects=criterion 9: a check that came first counts, whatever is
    decided at the same moment;
    fails_when=an approval sent while a check is not committed is not held,
    or is refused once it is; the check is lost; the bill is not recorded
    once; or the state is `skipped`, which is of a bill decided with no
    check, instead of what the check came to;
    no_claim=a check that is the same and one that differs; `wrong` needs a
    ruling, which is a later call.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        inbox, read, client = _committed_bill("Concurrent Check First")
        checked, approved = _held_then_second(
            _check(inbox, read, "accountant", "commit:check", **change),
            _approve(inbox, read),
        )
        assert _ended(checked) == ("executed", None)
        assert _ended(approved) == ("executed", None)
        assert _stored(inbox, read) == ([differs], "approved", 1)
        assert opened(client, read.email_id)["check_state"] == state
        assert not connection.in_atomic_block
        connection.close()


# serial: asserts that a thread is still blocked after one second, which a thread starved by other workers would pass as well
@pytest.mark.serial
def test_a_check_that_waited_for_an_approval_is_refused(
    django_db_blocker: Any,
) -> None:
    """protects=criterion 9: a bill that was decided first is a skipped one,
    and no check made after counts for the agent;
    fails_when=a check sent while an approval is not committed is not held;
    it is stored once the approval is, or ends anything but
    `proposal_not_pending`; or the state is anything but `skipped`;
    no_claim=an approval; a rejection takes the same lock by the same
    function.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        inbox, read, client = _committed_bill("Concurrent Approval First")
        approved, checked = _held_then_second(
            _approve(inbox, read), _check(inbox, read, "accountant", "commit:check")
        )
        assert _ended(approved) == ("executed", None)
        assert _ended(checked) == ("rejected_invalid", "proposal_not_pending")
        assert _stored(inbox, read) == ([], "approved", 1)
        assert opened(client, read.email_id)["check_state"] == "skipped"
        assert not connection.in_atomic_block
        connection.close()


# serial: asserts that a thread is still blocked after one second, which a thread starved by other workers would pass as well
@pytest.mark.serial
@pytest.mark.parametrize(
    ("role", "verdict", "own_key", "code"),
    [
        ("manager", "agent_wrong", True, "same_verdict"),
        ("accountant", "agent_right", True, "same_person"),
        ("manager", "agent_right", False, "key_reuse_mismatch"),
    ],
    ids=["another person", "one person twice", "under the key the page sends"],
)
def test_two_rulings_at_once_on_one_check_leave_one(
    django_db_blocker: Any, role: str, verdict: str, own_key: bool, code: str
) -> None:
    """protects=criteria 8 and 9: a second ruling is judged by the first, also
    one that was not committed when it was sent;
    fails_when=of two rulings at once two are stored, or the later one's; the
    second is not held while the first's is not committed; it ends in
    anything but the command's own words for it, as `duplicate`, which the
    page has none for; or, under the one key the page sends for a first
    ruling, one that says otherwise becomes a second ruling unseen;
    no_claim=two rulings that differ under two keys are a first and a second,
    which is allowed and is no race.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        inbox, read, client = _committed_bill("Concurrent Rulings")
        with transaction.atomic():
            set_company(inbox.company_id)
            check_id = check(inbox, read, amount_cents=1)
        key = opened(client, read.email_id)["check"]["ruling_key"]

        def rule(role: str, verdict: str, key: str) -> Call:
            return lambda: execute(
                "settle_invoice_check",
                {"check_id": str(check_id), "verdict": verdict},
                key,
                inbox.world.actors[role],
            )

        first, second = _held_then_second(
            rule("accountant", "agent_wrong", key),
            rule(role, verdict, "commit:ruling:2" if own_key else key),
        )
        assert _ended(first) == ("executed", None)
        assert _ended(second) == ("rejected_invalid", code)
        with transaction.atomic():
            set_company(inbox.company_id)
            assert list(
                InvoiceCheckRuling.objects.filter(
                    invoice_check_id=check_id
                ).values_list("number", "verdict", "staff_user_id")
            ) == [(1, "agent_wrong", inbox.world.actors["accountant"].id)]
        assert opened(client, read.email_id)["check_state"] == "wrong"
        assert not connection.in_atomic_block
        connection.close()


# serial: asserts that a thread is still blocked after one second, which a thread starved by other workers would pass as well
@pytest.mark.serial
def test_two_reports_at_once_of_a_mistake_in_one_bill_leave_one(
    django_db_blocker: Any,
) -> None:
    """protects=criteria 8 and 9: a mistake is reported once for a bill;
    fails_when=two people who report one at once leave two rows, or the later
    one's; the second is not held while the first's is not committed; or once
    it is, the second ends anything but `already_reported`, as `duplicate`,
    which the page has no words for;
    no_claim=two threads of one process, each with a connection of its own.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        inbox, read, client = _committed_bill("Concurrent Reports")
        with transaction.atomic():
            set_company(inbox.company_id)
            check(inbox, read)
            approve(inbox, read)

        def report(role: str, field: str) -> Call:
            return lambda: execute(
                "report_invoice_mistake",
                {"email_id": str(read.email_id), "fields": [field], "note": None},
                f"commit:report:{role}",
                inbox.world.actors[role],
            )

        first, second = _held_then_second(
            report("accountant", "amount"), report("manager", "vendor")
        )
        assert _ended(first) == ("executed", None)
        assert _ended(second) == ("rejected_invalid", "already_reported")
        with transaction.atomic():
            set_company(inbox.company_id)
            assert list(
                InvoiceMistake.objects.filter(email_id=read.email_id).values_list(
                    "fields", "staff_user_id"
                )
            ) == [(["amount"], inbox.world.actors["accountant"].id)]
        assert opened(client, read.email_id)["check_state"] == "wrong"
        assert not connection.in_atomic_block
        connection.close()
