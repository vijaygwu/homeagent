"""One link used twice at the same time, in two real connections (P1-9).

The test uses `django_db_blocker.unblock()` and no django_db mark, makes a
company of its own, and leaves its rows behind, as the other tests that
really commit do.
"""

import secrets
import threading
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from typing import Any
from uuid import UUID

import pytest
from django.db import connection, transaction

from accounts.bootstrap import create_company
from accounts.models import StaffUser
from audit.models import AuditEntry
from conftest import PASSWORD, ApiClient, executed, staff_actor
from ledger.tests.books import new_association
from ledger.tests.closing import GIVE_UP_AFTER, STILL_BLOCKED_AFTER, held_for
from portal import logins
from portal.models import PortalUser
from portal.tests.support import (
    NOT_FOUND,
    OTHER_PASSWORD,
    OWNER_PASSWORD,
    activate,
    invite,
    new_person,
    set_owners,
)
from tenancy.context import set_company


@dataclass(frozen=True)
class Invited:
    """A committed person who owns a unit and has a usable invite."""

    company_id: UUID
    person_id: UUID
    email: str
    token: str


def _commit_invited(count: int) -> list[Invited]:
    """Create and commit a company with `count` owners, each invited."""
    with transaction.atomic():
        company_id, admin_id = create_company(
            "Concurrent Activation Management",
            f"commit-{secrets.token_hex(8)}@example.com",
            PASSWORD,
        )
        admin = staff_actor(admin_id)
        association_id = new_association(admin)
        invited = []
        for number in range(count):
            email = f"owner-{secrets.token_hex(8)}@example.com"
            person_id = new_person(admin, email)
            unit_id = UUID(
                executed(
                    "create_unit",
                    {
                        "association_id": str(association_id),
                        "label": f"C{number}",
                        "street": f"{number} Concurrent Way",
                        "city": "Springfield",
                        "postal_code": "00000",
                    },
                    admin,
                )["unit_id"]
            )
            set_owners(admin, unit_id, [person_id])
            invite_id = invite(admin, person_id)
            invited.append(
                Invited(
                    company_id,
                    person_id,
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


def _logins(invited: Invited) -> list[PortalUser]:
    with transaction.atomic():
        set_company(invited.company_id)
        return list(PortalUser.objects.filter(person_id=invited.person_id))


def _activations(invited: Invited) -> int:
    with transaction.atomic():
        set_company(invited.company_id)
        return AuditEntry.objects.filter(
            command_name="activate_portal_login",
            payload__person_id=str(invited.person_id),
        ).count()


def _held_then_second(
    invited: Invited, first: ApiClient, second: ApiClient
) -> tuple[Any, Any]:
    """Use one link in two threads so that the uses overlap.

    The first use, with OWNER_PASSWORD, is held after it has locked the
    person's row and found the invite usable, just before it reads the
    person's login: nothing is written yet. The second, with OTHER_PASSWORD,
    must still be waiting after a second; it finishes once the first is
    released and has committed. Returns the two answers.
    """
    a_holds_the_lock = threading.Event()
    release_a = threading.Event()
    outs: dict[str, dict[str, Any]] = {"a": {}, "b": {}}
    threads = {
        "a": _thread(
            "a", partial(activate, first, invited.token, OWNER_PASSWORD), outs["a"]
        ),
        "b": _thread(
            "b", partial(activate, second, invited.token, OTHER_PASSWORD), outs["b"]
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


def _together(invited: Invited, clients: dict[str, ApiClient]) -> dict[str, int]:
    """Use one link in two threads that start together, in no forced order:
    `a` with OWNER_PASSWORD and `b` with OTHER_PASSWORD. Returns the status
    each was answered with."""
    start = threading.Barrier(2)
    passwords = {"a": OWNER_PASSWORD, "b": OTHER_PASSWORD}
    outs: dict[str, dict[str, Any]] = {"a": {}, "b": {}}

    def use(name: str) -> Any:
        # The CSRF cookie is fetched first, so that the two uses of the link
        # itself start as close together as they can.
        clients[name].csrf_token()
        start.wait(GIVE_UP_AFTER)
        return activate(clients[name], invited.token, passwords[name])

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
    """protects=one link used twice at once makes one login;
    fails_when=both uses succeed or two logins exist;
    no_claim=two connections on one machine.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        held, reset, *raced = _commit_invited(5)

        # A forced order, on a person's first link.
        first, second = ApiClient(), ApiClient()
        assert _logins(held) == []
        won, lost = _held_then_second(held, first, second)
        assert won.status_code == 200
        assert won.json()["email"] == held.email
        assert lost.status_code == 404
        assert lost.json() == NOT_FOUND
        # One login, with the password of the use that won, and one record.
        (login,) = _logins(held)
        assert login.check_password(OWNER_PASSWORD)
        assert not login.check_password(OTHER_PASSWORD)
        assert _activations(held) == 1
        # The winner is signed in and the loser is not.
        assert first.get("/api/portal/me").status_code == 200
        assert second.get("/api/portal/me").status_code == 401

        # The same on a reset link, where no key of the table stands in the
        # way of the second use: without the lock both would set a password.
        assert activate(ApiClient(), reset.token, PASSWORD).status_code == 200
        with transaction.atomic():
            set_company(reset.company_id)
            admin = staff_actor(
                StaffUser.objects.values_list("id", flat=True).get(role="admin")
            )
            reset_token = logins.invite_token(
                reset.company_id, invite(admin, reset.person_id)
            )
        again = Invited(reset.company_id, reset.person_id, reset.email, reset_token)
        won, lost = _held_then_second(again, ApiClient(), ApiClient())
        assert (won.status_code, lost.status_code) == (200, 404)
        (login,) = _logins(again)
        assert login.check_password(OWNER_PASSWORD)
        assert not login.check_password(OTHER_PASSWORD)
        assert not login.check_password(PASSWORD)
        assert _activations(again) == 2

        # No forced order: both uses start together, three times over.
        assert len(raced) == 3
        for invited in raced:
            clients = {"a": ApiClient(), "b": ApiClient()}
            statuses = _together(invited, clients)
            assert sorted(statuses.values()) == [200, 404], statuses
            winner = "a" if statuses["a"] == 200 else "b"
            (login,) = _logins(invited)
            assert login.check_password(
                OWNER_PASSWORD if winner == "a" else OTHER_PASSWORD
            )
            assert _activations(invited) == 1
            assert clients[winner].get("/api/portal/me").status_code == 200
