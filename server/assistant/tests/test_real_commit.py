"""Two calls about one owner's questions at one moment, in two real
connections (criteria 3 and 13 of docs/specs/m4-3-homeowner-assistant.md,
part 1a's share, and "One lock").

The tests use `django_db_blocker.unblock()` and no django_db mark, make a
company of their own and leave its rows behind: both tables are
append-only for every role, and the fence keeps the rows from every other
company. Each holds a thread still blocked after a second, so each is
marked `serial`. This file holds no test that is rolled back.
"""

import secrets
import threading
from collections.abc import Callable
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import transaction

from actions import execute as execute_module
from actions.actor import Actor
from actions.execute import CommandOutcome, execute
from assistant.models import QUESTIONS_A_DAY, OwnerQuestion, OwnerQuestionHandling
from assistant.tests.support import ASK, CLOSE, REPLY
from conftest import executed
from ledger.tests.actors import system_actor
from ledger.tests.books import commit_books
from ledger.tests.closing import (
    GIVE_UP_AFTER,
    STILL_BLOCKED_AFTER,
    held_for,
    thread_for,
)
from portal import logins
from portal.models import PortalUser
from portal.tests.support import invite, new_person, set_owners, token_of
from tenancy.context import set_company

OWNER_PASSWORD = "synthetic-owner-pass-2026"


def _committed_asker(label: str) -> tuple[UUID, Actor, UUID, UUID]:
    """A committed company with an owner of one home and their login: the
    company, its admin, the login and the home."""
    committed = commit_books(label)
    with transaction.atomic():
        set_company(committed.company_id)
        unit_id = UUID(
            executed(
                "create_unit",
                {
                    "association_id": str(committed.books.association_id),
                    "label": f"Q{secrets.token_hex(3)}",
                    "street": "1 Made-up Way",
                    "city": "Springfield",
                    "postal_code": "00000",
                },
                committed.admin,
            )["unit_id"]
        )
        person_id = new_person(committed.admin)
        set_owners(committed.admin, unit_id, [person_id])
        token = token_of(invite(committed.admin, person_id))
        company_id, invite_id = logins.read_token(token)
        logins.set_password(company_id, invite_id, OWNER_PASSWORD)
        login_id = PortalUser.objects.values_list("id", flat=True).get(
            person_id=person_id
        )
    return committed.company_id, committed.admin, login_id, unit_id


def _ask(company_id: UUID, login_id: UUID, unit_id: UUID, text: str) -> CommandOutcome:
    return execute(
        ASK,
        {"portal_user_id": str(login_id), "unit_id": str(unit_id), "text": text},
        f"commit:{uuid4().hex}",
        system_actor(company_id),
    )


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
def test_two_questions_at_once_cannot_both_be_the_tenth(
    django_db_blocker: Any,
) -> None:
    """protects=criterion 3: the eleventh question of a day is refused,
    also when two are sent at once;
    fails_when=both are stored, the second does not wait for the first, or
    it ends anything but `too_many_today`;
    no_claim=two threads of one process, each with its own connection.
    """
    with django_db_blocker.unblock():
        company_id, _, login_id, unit_id = _committed_asker("Two questions at once")
        with transaction.atomic():
            for number in range(QUESTIONS_A_DAY - 1):
                assert (
                    _ask(company_id, login_id, unit_id, f"Number {number}?").outcome
                    == "executed"
                )
        first, second = _at_once(
            lambda: _ask(company_id, login_id, unit_id, "The tenth?"),
            lambda: _ask(company_id, login_id, unit_id, "The eleventh?"),
        )
        assert first.outcome == "executed"
        assert (second.outcome, second.error_code) == (
            "rejected_invalid",
            "too_many_today",
        )
        with transaction.atomic():
            set_company(company_id)
            asked = OwnerQuestion.objects.filter(portal_user_id=login_id)
            assert asked.count() == QUESTIONS_A_DAY
            assert not asked.filter(text="The eleventh?").exists()


# serial: asserts that a thread is still blocked after one second, and commits rows that two threads race for
@pytest.mark.serial
@pytest.mark.parametrize(
    ("first_command", "second_command"),
    [(REPLY, CLOSE), (CLOSE, REPLY), (REPLY, REPLY)],
)
def test_two_endings_at_once_leave_one(
    django_db_blocker: Any, first_command: str, second_command: str
) -> None:
    """protects=criterion 13: of a reply and a closing sent at once one
    stands, whichever took the lock first;
    fails_when=both are stored, the second does not wait, or it ends
    anything but `already_finished`: the lock and not the unique key
    decides;
    no_claim=two threads of one process, each with its own connection.
    """
    with django_db_blocker.unblock():
        company_id, admin, login_id, unit_id = _committed_asker(
            f"{first_command} and {second_command}"
        )
        with transaction.atomic():
            outcome = _ask(company_id, login_id, unit_id, "Finished once?")
            assert outcome.result is not None
            question_id = outcome.result["question_id"]

        def sending(command: str, text: str) -> Callable[[], CommandOutcome]:
            payload = {"question_id": question_id}
            if command == REPLY:
                payload["reply"] = text
            return lambda: execute(command, payload, f"commit:{uuid4().hex}", admin)

        first, second = _at_once(
            sending(first_command, "The first."), sending(second_command, "The second.")
        )
        assert first.outcome == "executed"
        assert (second.outcome, second.error_code) == (
            "rejected_invalid",
            "already_finished",
        )
        with transaction.atomic():
            set_company(company_id)
            row = OwnerQuestionHandling.objects.get(question_id=question_id)
            assert row.reply == ("The first." if first_command == REPLY else None)
