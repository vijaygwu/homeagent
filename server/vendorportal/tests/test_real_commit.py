"""One vendor's link used twice at the same time, in two real connections,
and two vendors of one address using their links at the same time.

The sibling of `portal/tests/test_real_commit.py`, the owner's. That file
has one test, in three parts: a forced order on a first link, the same on a
reset link, and two uses that start together. Each has its meaning for a
vendor and is here, on the vendor's row and its lock, `lock_vendor`. A
fourth part stands here that the owner's file does not have: two vendors of
one company with one address, each with a link of its own, where no lock is
shared and the key that makes an address one login within a company decides.

The test uses `django_db_blocker.unblock()` and no django_db mark, makes a
company of its own, and leaves its rows behind, as the other tests that
really commit do.

No token and no password is printed: no assertion here holds one, nor a
call that takes one.
"""

import secrets
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import partial
from typing import Any
from uuid import UUID

import pytest
from django.db import connection, transaction

from accounts.bootstrap import create_company
from accounts.models import StaffUser
from audit.models import AuditEntry
from conftest import PASSWORD, ApiClient, executed, staff_actor
from ledger.tests.closing import GIVE_UP_AFTER, STILL_BLOCKED_AFTER, held_for
from tenancy.context import set_company
from vendorportal import logins
from vendorportal.models import VendorPortalUser
from vendorportal.tests.support import (
    NOT_FOUND,
    OTHER_PASSWORD,
    VENDOR_PASSWORD,
    activate,
    invite,
)

ME = "/api/vendor-portal/me"
# The three passwords of this file, in the order a login is asked about them.
PASSWORDS = (VENDOR_PASSWORD, OTHER_PASSWORD, PASSWORD)


@dataclass(frozen=True)
class Invited:
    """A committed vendor with an address and a usable invite."""

    company_id: UUID
    vendor_id: UUID
    email: str
    # No part of what is printed of one: pytest prints the arguments of the
    # function a failure is raised in.
    token: str = field(repr=False)


def _commit_invited(emails: list[str]) -> list[Invited]:
    """Create and commit a company with a vendor for each address, each
    invited. Two vendors may be given one address."""
    with transaction.atomic():
        company_id, admin_id = create_company(
            "Concurrent Vendor Activation Management",
            f"commit-{secrets.token_hex(8)}@example.com",
            PASSWORD,
        )
        admin = staff_actor(admin_id)
        invited = []
        for number, email in enumerate(emails):
            vendor_id = UUID(
                executed(
                    "create_vendor",
                    {
                        "name": f"Concurrent Vendor {number}",
                        "trade": "plumbing",
                        "email": email,
                    },
                    admin,
                )["vendor_id"]
            )
            invite_id = invite(admin, vendor_id)
            invited.append(
                Invited(
                    company_id,
                    vendor_id,
                    email,
                    logins.invite_token(company_id, invite_id),
                )
            )
    return invited


def _in_own_connection(call: Callable[[], Any], out: dict[str, Any]) -> None:
    """Thread body: make one request on the thread's own connection, as a
    worker of the server does, and keep what it answered or raised. The
    request commits by itself."""
    try:
        out["result"] = call()
    except BaseException as exc:  # reported by the test, not swallowed
        out["error"] = exc
        raise
    finally:
        connection.close()


def _thread(
    name: str, call: Callable[[], Any], out: dict[str, Any]
) -> threading.Thread:
    return threading.Thread(
        target=_in_own_connection, args=(call, out), name=f"thread-{name}"
    )


def _logins(invited: Invited) -> list[VendorPortalUser]:
    with transaction.atomic():
        set_company(invited.company_id)
        return list(VendorPortalUser.objects.filter(vendor_id=invited.vendor_id))


def _holds(login: VendorPortalUser) -> list[bool]:
    """Which of this file's three passwords a login answers to, in the
    order of PASSWORDS: a yes or a no for each, and no password."""
    return [login.check_password(password) for password in PASSWORDS]


def _activations(invited: Invited) -> int:
    with transaction.atomic():
        set_company(invited.company_id)
        return AuditEntry.objects.filter(
            command_name="activate_vendor_login",
            payload__vendor_id=str(invited.vendor_id),
        ).count()


def _held_then_second(
    invited: Invited, first: ApiClient, second: ApiClient
) -> tuple[Any, Any]:
    """Use one link in two threads so that the uses overlap.

    The first use, with VENDOR_PASSWORD, is held after it has locked the
    vendor's row and found the invite usable, just before it reads the
    vendor's login: nothing is written yet. The second, with OTHER_PASSWORD,
    must still be waiting after a second; it finishes once the first is
    released and has committed. Returns the two answers.
    """
    a_holds_the_lock = threading.Event()
    release_a = threading.Event()
    outs: dict[str, dict[str, Any]] = {"a": {}, "b": {}}
    threads = {
        "a": _thread(
            "a", lambda: activate(first, invited.token, VENDOR_PASSWORD), outs["a"]
        ),
        "b": _thread(
            "b", lambda: activate(second, invited.token, OTHER_PASSWORD), outs["b"]
        ),
    }
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(
            logins,
            "login_of",
            held_for("a", logins.login_of, a_holds_the_lock, release_a),
        )
        try:
            threads["a"].start()
            assert a_holds_the_lock.wait(GIVE_UP_AFTER), "A never got the lock"
            threads["b"].start()
            threads["b"].join(STILL_BLOCKED_AFTER)
            assert threads["b"].is_alive(), (
                f"B finished before A committed: {sorted(outs['b'])}"
            )
            assert "result" not in outs["b"]
        finally:
            # Always let A go, or a failed assertion would leave it waiting.
            release_a.set()
            for thread in threads.values():
                if thread.ident is not None:
                    thread.join(GIVE_UP_AFTER)
    assert not any(thread.is_alive() for thread in threads.values())
    for name in ("a", "b"):
        assert "error" not in outs[name], (name, type(outs[name].get("error")))
    return outs["a"]["result"], outs["b"]["result"]


def _together(
    links: dict[str, Invited], clients: dict[str, ApiClient]
) -> dict[str, int]:
    """Use a link in each of two threads that start together, in no forced
    order: `a` its vendor's link with VENDOR_PASSWORD and `b` its vendor's
    with OTHER_PASSWORD, which may be the one link twice. Returns the status
    each was answered with."""
    start = threading.Barrier(2)
    passwords = {"a": VENDOR_PASSWORD, "b": OTHER_PASSWORD}
    outs: dict[str, dict[str, Any]] = {"a": {}, "b": {}}

    def use(name: str) -> Any:
        # The CSRF cookie is fetched first, so that the two uses themselves
        # start as close together as they can.
        clients[name].csrf_token()
        start.wait(GIVE_UP_AFTER)
        return activate(clients[name], links[name].token, passwords[name])

    racing = [_thread(name, partial(use, name), outs[name]) for name in ("a", "b")]
    for thread in racing:
        thread.start()
    for thread in racing:
        thread.join(GIVE_UP_AFTER)
    assert not any(thread.is_alive() for thread in racing)
    for name in ("a", "b"):
        assert "error" not in outs[name], (name, type(outs[name].get("error")))
    return {name: outs[name]["result"].status_code for name in ("a", "b")}


# serial: asserts that a thread is still blocked after one second, which a thread starved by other workers would pass as well
@pytest.mark.serial
def test_concurrent_activation(django_db_blocker: Any) -> None:
    """protects=one link used twice at once makes one login with one
    password, the two uses taking turns on the vendor's row, and one
    address used by two vendors at once is the login of one of them;
    fails_when=the second use of a link does not wait for the first, both
    uses succeed, two logins exist, the password is the loser's, or two
    vendors of one address each get a login;
    no_claim=two connections on one machine.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        shared = f"vendor-{secrets.token_hex(8)}@example.com"
        held, reset, *raced, one, other = _commit_invited(
            [f"vendor-{secrets.token_hex(8)}@example.com" for _ in range(5)]
            + [shared, shared]
        )

        # A forced order, on a vendor's first link.
        first, second = ApiClient(), ApiClient()
        assert _logins(held) == []
        won, lost = _held_then_second(held, first, second)
        assert won.status_code == 200
        assert won.json()["email"] == held.email
        assert lost.status_code == 404
        assert lost.json() == NOT_FOUND
        # One login, with the password of the use that won, and one record.
        (login,) = _logins(held)
        holds = _holds(login)
        assert holds == [True, False, False]
        assert _activations(held) == 1
        # The winner is signed in and the loser is not.
        assert first.get(ME).status_code == 200
        assert second.get(ME).status_code == 401

        # The same on a reset link, where no key of the table stands in the
        # way of the second use: without the lock both would set a password.
        set_first = activate(ApiClient(), reset.token, PASSWORD).status_code
        assert set_first == 200
        with transaction.atomic():
            set_company(reset.company_id)
            admin = staff_actor(
                StaffUser.objects.values_list("id", flat=True).get(role="admin")
            )
            reset_token = logins.invite_token(
                reset.company_id, invite(admin, reset.vendor_id)
            )
        again = Invited(reset.company_id, reset.vendor_id, reset.email, reset_token)
        won, lost = _held_then_second(again, ApiClient(), ApiClient())
        assert (won.status_code, lost.status_code) == (200, 404)
        (login,) = _logins(again)
        holds = _holds(login)
        assert holds == [True, False, False]
        assert _activations(again) == 2

        # No forced order: both uses start together, three times over.
        assert len(raced) == 3
        for invited in raced:
            clients = {"a": ApiClient(), "b": ApiClient()}
            statuses = _together({"a": invited, "b": invited}, clients)
            assert sorted(statuses.values()) == [200, 404], statuses
            winner = "a" if statuses["a"] == 200 else "b"
            (login,) = _logins(invited)
            holds = _holds(login)
            assert holds == [winner == "a", winner == "b", False], statuses
            assert _activations(invited) == 1
            assert clients[winner].get(ME).status_code == 200

        # Two vendors of one company with one address, each with a link of
        # its own, used together. Each use takes its own vendor's row, so
        # neither waits for the other's lock, and the key that makes an
        # address one login within a company decides: one of the two gets
        # the login, and the other is told that the address is in use.
        assert one.email == other.email and one.vendor_id != other.vendor_id
        vendors = {"a": one, "b": other}
        clients = {"a": ApiClient(), "b": ApiClient()}
        statuses = _together(vendors, clients)
        assert sorted(statuses.values()) == [200, 409], statuses
        winner, loser = ("a", "b") if statuses["a"] == 200 else ("b", "a")
        (login,) = _logins(vendors[winner])
        assert login.email == shared
        holds = _holds(login)
        assert holds == [winner == "a", winner == "b", False], statuses
        assert _logins(vendors[loser]) == []
        assert _activations(vendors[winner]) == 1
        assert _activations(vendors[loser]) == 0
        assert clients[winner].get(ME).status_code == 200
        assert clients[loser].get(ME).status_code == 401
        with transaction.atomic():
            set_company(one.company_id)
            of_the_address = VendorPortalUser.objects.filter(email=shared).count()
        assert of_the_address == 1
