"""Two calls about one vendor's invoices at one moment, in two real
connections (criteria 5, 7 and 8 of
docs/specs/m3-6-a-vendor-sends-an-invoice.md, and "The commands").

The tests use `django_db_blocker.unblock()` and no django_db mark, make a
company of their own and leave its rows behind: the tables are append-only
for every role, and the fence keeps the rows from every other company.
Each holds a thread still blocked after a second, so each is marked
`serial`. This file holds no test that is rolled back.
"""

import threading
from collections.abc import Callable
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import transaction

from actions import execute as execute_module
from actions.actor import Actor
from actions.execute import CommandOutcome, execute
from conftest import executed
from ledger.models import VendorBill
from ledger.tests.actors import system_actor
from ledger.tests.books import Books, commit_books
from ledger.tests.closing import (
    GIVE_UP_AFTER,
    STILL_BLOCKED_AFTER,
    held_for,
    thread_for,
)
from ledger.tests.documents import invoice_payload
from tenancy.context import set_company
from vendorportal.models import (
    SUBMISSIONS_A_DAY,
    VendorSubmission,
    VendorSubmissionReturn,
)
from vendorportal.submissions import bill_key
from vendorportal.tests.raw_rows import insert_login
from vendorportal.tests.submission_support import RECORD, RETURN, SUBMIT, TYPED


def _committed_login(label: str) -> tuple[UUID, Actor, Books, UUID, UUID]:
    """A committed company with a vendor and its login: the company, its
    admin, its books, the vendor and the login."""
    committed = commit_books(label)
    with transaction.atomic():
        set_company(committed.company_id)
        vendor_id = UUID(
            executed(
                "create_vendor",
                {"name": f"Committed {uuid4().hex[:8]}", "trade": "plumbing"},
                committed.admin,
            )["vendor_id"]
        )
        login_id = insert_login(committed.company_id, vendor_id)
    return committed.company_id, committed.admin, committed.books, vendor_id, login_id


def _send(
    company_id: UUID, login_id: UUID, number: str, press: str | None = None
) -> CommandOutcome:
    return execute(
        SUBMIT,
        {
            "login_id": str(login_id),
            "other_association": TYPED,
            "invoice_number": number,
            "invoice_date": "2025-03-10",
            "amount_cents": 12_500,
            "description": "Made-up work",
        },
        press or f"commit:{uuid4().hex}",
        system_actor(company_id),
    )


def _sent_id(outcome: CommandOutcome) -> str:
    assert outcome.outcome == "executed" and outcome.result is not None, outcome
    return str(outcome.result["submission_id"])


def _at_once(
    first: Callable[[], CommandOutcome], second: Callable[[], CommandOutcome]
) -> tuple[CommandOutcome, CommandOutcome]:
    """Send the second while the first has written its rows and not
    committed: the second must wait. How each ended."""
    reached, release = threading.Event(), threading.Event()
    outs: dict[str, dict[str, Any]] = {"a": {}, "b": {}}
    threads = {
        "a": thread_for("a", first, outs["a"]),
        "b": thread_for("b", second, outs["b"]),
    }
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(
            execute_module,
            "_conclude",
            held_for("a", execute_module._conclude, reached, release),
        )
        try:
            threads["a"].start()
            assert reached.wait(GIVE_UP_AFTER), "the first never wrote its rows"
            threads["b"].start()
            threads["b"].join(STILL_BLOCKED_AFTER)
            assert threads["b"].is_alive(), f"the second finished: {outs['b']}"
        finally:
            release.set()
            for thread in threads.values():
                if thread.ident is not None:
                    thread.join(GIVE_UP_AFTER)
    for name in ("a", "b"):
        assert "error" not in outs[name], (name, outs[name])
    return outs["a"]["result"], outs["b"]["result"]


# serial: asserts that a thread is still blocked after one second, and commits rows that two threads race for
@pytest.mark.serial
def test_two_of_one_number_at_once_leave_one(django_db_blocker: Any) -> None:
    """protects=criterion 5: of two presses with one number sent at once
    one is stored, and the same press sent twice at once stores one;
    fails_when=two are stored, the second does not wait, or it ends
    anything but `already_sent` and, for one press, the first's result;
    no_claim=two threads of one process, each with its own connection.
    """
    with django_db_blocker.unblock():
        company_id, _, _, _, login_id = _committed_login("One number at once")
        first, second = _at_once(
            lambda: _send(company_id, login_id, "N-1"),
            lambda: _send(company_id, login_id, "N-1"),
        )
        assert first.outcome == "executed"
        assert (second.outcome, second.error_code) == (
            "rejected_invalid",
            "already_sent",
        )
        press = f"commit:{uuid4().hex}"
        first, second = _at_once(
            lambda: _send(company_id, login_id, "N-2", press),
            lambda: _send(company_id, login_id, "N-2", press),
        )
        assert _sent_id(first) == _sent_id(second)
        with transaction.atomic():
            set_company(company_id)
            assert VendorSubmission.objects.filter(login_id=login_id).count() == 2


# serial: asserts that a thread is still blocked after one second, and commits rows that two threads race for
@pytest.mark.serial
def test_two_at_once_cannot_both_be_the_twentieth(django_db_blocker: Any) -> None:
    """protects=criterion 5: the twenty-first of a day is refused, also
    when two are sent at once;
    fails_when=both are stored, the second does not wait, or it ends
    anything but `too_many_today`;
    no_claim=two threads of one process, each with its own connection.
    """
    with django_db_blocker.unblock():
        company_id, _, _, _, login_id = _committed_login("The twentieth at once")
        with transaction.atomic():
            for number in range(SUBMISSIONS_A_DAY - 1):
                _sent_id(_send(company_id, login_id, f"DAY-{number}"))
        first, second = _at_once(
            lambda: _send(company_id, login_id, "THE-TWENTIETH"),
            lambda: _send(company_id, login_id, "THE-TWENTY-FIRST"),
        )
        assert first.outcome == "executed"
        assert (second.outcome, second.error_code) == (
            "rejected_invalid",
            "too_many_today",
        )
        with transaction.atomic():
            set_company(company_id)
            rows = VendorSubmission.objects.filter(login_id=login_id)
            assert rows.count() == SUBMISSIONS_A_DAY


# serial: asserts that a thread is still blocked after one second, and commits rows that two threads race for
@pytest.mark.serial
def test_two_returns_at_once_leave_one(django_db_blocker: Any) -> None:
    """protects=criterion 8 and "The commands": both commands take the
    login's row first, so the second return reads the first;
    fails_when=two are stored, the second does not wait, or it ends
    anything but `already_returned`: the lock and not the unique key
    decides;
    no_claim=a return and a recording at once can both stand.
    """
    with django_db_blocker.unblock():
        company_id, admin, _, _, login_id = _committed_login("Two returns at once")
        with transaction.atomic():
            submission_id = UUID(_sent_id(_send(company_id, login_id, "R-1")))

        def giving_back(reason: str) -> Callable[[], CommandOutcome]:
            payload = {"submission_id": str(submission_id), "reason": reason}
            return lambda: execute(RETURN, payload, f"commit:{uuid4().hex}", admin)

        first, second = _at_once(giving_back("First."), giving_back("Second."))
        assert first.outcome == "executed"
        assert (second.outcome, second.error_code) == (
            "rejected_invalid",
            "already_returned",
        )
        with transaction.atomic():
            set_company(company_id)
            row = VendorSubmissionReturn.objects.get(submission_id=submission_id)
            assert row.reason == "First."


# serial: asserts that a thread is still blocked after one second, and commits rows that two threads race for
@pytest.mark.serial
@pytest.mark.parametrize("second_number", ["B-1", "B-1-CORRECTED"])
def test_two_who_record_at_once_leave_one_bill(
    django_db_blocker: Any, second_number: str
) -> None:
    """protects=criterion 7: two people who record one submission at once,
    with one number or with two, leave one bill, by the submission's key;
    fails_when=two bills are stored, or the second is carried out;
    no_claim=the ledger's command is as it was and knows no submission.
    """
    with django_db_blocker.unblock():
        company_id, admin, books, vendor_id, login_id = _committed_login(
            f"Two who record {second_number}"
        )
        with transaction.atomic():
            submission_id = UUID(_sent_id(_send(company_id, login_id, "B-1")))

        def recording(number: str, description: str) -> Callable[[], CommandOutcome]:
            payload = {
                **invoice_payload(books, vendor_id, invoice_number=number),
                "description": description,
            }
            return lambda: execute(RECORD, payload, bill_key(submission_id), admin)

        first, second = _at_once(
            recording("B-1", "The first"), recording(second_number, "The second")
        )
        assert first.outcome == "executed"
        assert (second.outcome, second.error_code) == (
            "rejected_invalid",
            "key_reuse_mismatch",
        )
        with transaction.atomic():
            set_company(company_id)
            bill = VendorBill.objects.get(vendor_id=vendor_id)
            assert bill.invoice_number == "B-1"
