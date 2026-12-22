"""Two admins who set the requirement at one moment, in two real
connections (criterion 3 of docs/specs/v3-insurance-required.md).

The tests use `django_db_blocker.unblock()` and no django_db mark, make a
company of their own and leave its rows behind: the table is append-only
for every role, and the fence keeps the rows from every other company.
"""

import threading
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import transaction

from actions import execute as execute_module
from actions.actor import Actor
from actions.execute import CommandOutcome, execute
from assistant.tests.test_real_commit import _at_once
from ledger.tests.books import commit_books
from ledger.tests.closing import GIVE_UP_AFTER, held_for, thread_for
from tenancy.context import set_company
from vendors.models import LiabilityRequirement
from vendors.tests.support import LEAST_EACH, LEAST_TOTAL, REQUIRE, requirement_payload


def _set(admin: Actor, **fields: Any) -> CommandOutcome:
    return execute(
        REQUIRE, requirement_payload(**fields), f"commit:{uuid4().hex}", admin
    )


def _amounts(company_id: UUID) -> list[tuple[int | None, int | None]]:
    """The amounts of every requirement of the company, the oldest first."""
    with transaction.atomic():
        set_company(company_id)
        return list(
            LiabilityRequirement.objects.order_by("id").values_list(
                "least_each_cents", "least_total_cents"
            )
        )


# serial: asserts that a thread is still blocked after one second, and commits rows that two threads race for
@pytest.mark.serial
def test_two_who_set_the_same_at_once_leave_one_row(django_db_blocker: Any) -> None:
    """protects=criterion 3: of two admins who set the same at once, one row
    is stored; and of two who set different amounts both are, in the order
    they took the lock;
    fails_when=both of the first two are stored, the second does not wait
    for the first, or it ends anything but `unchanged`;
    no_claim=two threads of one process, each with its own connection.
    """
    with django_db_blocker.unblock():
        committed = commit_books("Two requirements at once")
        admin = committed.admin
        first, second = _at_once(lambda: _set(admin), lambda: _set(admin))
        assert first.outcome == "executed", first
        assert (second.outcome, second.error_code) == ("rejected_invalid", "unchanged")
        assert _amounts(committed.company_id) == [(LEAST_EACH, LEAST_TOTAL)]

        first, second = _at_once(
            lambda: _set(admin, least_each_cents=1),
            lambda: _set(admin, least_each_cents=2),
        )
        assert first.outcome == second.outcome == "executed"
        assert _amounts(committed.company_id) == [
            (LEAST_EACH, LEAST_TOTAL),
            (1, LEAST_TOTAL),
            (2, LEAST_TOTAL),
        ]


# serial: commits rows while another thread holds the lock of the company's row
@pytest.mark.serial
def test_nobody_else_waits_for_the_requirement(django_db_blocker: Any) -> None:
    """protects=the lock of the company's row holds back another call that
    sets the requirement and no other work of the company;
    fails_when=a new vendor of the company waits until the requirement is
    committed;
    no_claim=one other command, which writes rows that name the company.
    """
    with django_db_blocker.unblock():
        admin = commit_books("A requirement and a vendor").admin
        reached, release = threading.Event(), threading.Event()
        setting: dict[str, Any] = {}
        adding: dict[str, Any] = {}

        def add_vendor() -> CommandOutcome:
            payload = {"name": f"Vendor {uuid4().hex[:10]}", "trade": "plumbing"}
            return execute("create_vendor", payload, f"commit:{uuid4().hex}", admin)

        holder = thread_for("holder", lambda: _set(admin), setting)
        other = thread_for("other", add_vendor, adding)
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(
                execute_module,
                "_conclude",
                held_for("holder", execute_module._conclude, reached, release),
            )
            try:
                holder.start()
                assert reached.wait(GIVE_UP_AFTER), "the first never wrote its row"
                other.start()
                other.join(GIVE_UP_AFTER / 2)
                waited = other.is_alive()
            finally:
                release.set()
                for thread in (holder, other):
                    if thread.ident is not None:
                        thread.join(GIVE_UP_AFTER)
        assert not waited, "the new vendor waited for the requirement"
        assert adding["result"].outcome == "executed", adding
        assert setting["result"].outcome == "executed", setting
