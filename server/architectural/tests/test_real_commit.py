"""Two calls about one owner's requests at one moment, in two real
connections (criteria 7 and 8 of
docs/specs/m2-3-architectural-requests.md, and "The commands").

The tests use `django_db_blocker.unblock()` and no django_db mark, make a
company of their own and leave its rows behind: the tables are append-only
for every role, and the fence keeps the rows from every other company.
Each holds a thread still blocked after a second, so each is marked
`serial`. This file holds no test that is rolled back.
"""

from collections.abc import Callable
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import transaction

from actions.actor import Actor
from actions.execute import CommandOutcome, execute
from architectural.models import (
    REQUESTS_A_DAY,
    ArchitecturalDecision,
    ArchitecturalRequest,
)
from architectural.tests.support import DAY, DECIDE, SUBMIT
from assistant.tests.test_real_commit import _at_once, _committed_asker
from ledger.tests.actors import system_actor
from tenancy.context import set_company


def _send(
    company_id: UUID,
    login_id: UUID,
    unit_id: UUID,
    text: str,
    press: str | None = None,
    follows_id: str | None = None,
) -> CommandOutcome:
    return execute(
        SUBMIT,
        {
            "portal_user_id": str(login_id),
            "unit_id": str(unit_id),
            "kind": "fence",
            "text": text,
            "follows_id": follows_id,
        },
        press or f"commit:{uuid4().hex}",
        system_actor(company_id),
    )


def _id(outcome: CommandOutcome, name: str) -> str:
    assert outcome.outcome == "executed" and outcome.result is not None, outcome
    return str(outcome.result[name])


def _record(
    actor: Actor, request_id: str, text: str, replaces_id: str | None = None
) -> Callable[[], CommandOutcome]:
    """A call that closes a request, which needs no document."""
    return lambda: execute(
        DECIDE,
        {
            "request_id": request_id,
            "replaces_id": replaces_id,
            "outcome": "more_information",
            "text": text,
        },
        f"commit:{uuid4().hex}",
        actor,
    )


# serial: asserts that a thread is still blocked after one second, and commits rows that two threads race for
@pytest.mark.serial
def test_two_at_once_cannot_both_be_the_fifth(django_db_blocker: Any) -> None:
    """protects=criterion 7: the sixth of a day is refused also when two
    are sent at once, and one press sent twice at once stores one;
    fails_when=both are stored, the second does not wait, or it ends
    anything but `too_many_today` and, for one press, the first's result;
    no_claim=two threads of one process, each with its own connection.
    """
    with django_db_blocker.unblock():
        company_id, _, login_id, unit_id = _committed_asker("The fifth request")
        press = f"commit:{uuid4().hex}"
        first, second = _at_once(
            lambda: _send(company_id, login_id, unit_id, "One press.", press),
            lambda: _send(company_id, login_id, unit_id, "One press.", press),
        )
        assert _id(first, "request_id") == _id(second, "request_id")
        with transaction.atomic():
            for number in range(REQUESTS_A_DAY - 2):
                _id(_send(company_id, login_id, unit_id, f"{number}."), "request_id")
        first, second = _at_once(
            lambda: _send(company_id, login_id, unit_id, "The fifth."),
            lambda: _send(company_id, login_id, unit_id, "The sixth."),
        )
        assert first.outcome == "executed"
        assert (second.outcome, second.error_code) == (
            "rejected_invalid",
            "too_many_today",
        )
        with transaction.atomic():
            set_company(company_id)
            rows = ArchitecturalRequest.objects.filter(portal_user_id=login_id)
            assert rows.count() == REQUESTS_A_DAY


# serial: asserts that a thread is still blocked after one second, and commits rows that two threads race for
@pytest.mark.serial
def test_two_who_record_at_once_leave_one(django_db_blocker: Any) -> None:
    """protects=criterion 8: two first decisions at once leave one, and so
    do two corrections of one row, and a day waits for a decision;
    fails_when=two are stored, the second does not wait, or it ends
    anything but `already_decided`: the lock and not the unique key
    decides;
    no_claim=what the second person reads is the page's test.
    """
    with django_db_blocker.unblock():
        company_id, admin, login_id, unit_id = _committed_asker("Two who record")
        with transaction.atomic():
            request_id = _id(
                _send(company_id, login_id, unit_id, "A fence."), "request_id"
            )
        refused = ("rejected_invalid", "already_decided")
        first, second = _at_once(
            _record(admin, request_id, "First."), _record(admin, request_id, "Second.")
        )
        standing = _id(first, "decision_id")
        assert (second.outcome, second.error_code) == refused
        first, second = _at_once(
            _record(admin, request_id, "Third.", standing),
            _record(admin, request_id, "Fourth.", standing),
        )
        _id(first, "decision_id")
        assert (second.outcome, second.error_code) == refused
        with transaction.atomic():
            other = _id(_send(company_id, login_id, unit_id, "A roof."), "request_id")
        first, second = _at_once(
            _record(admin, other, "Fifth."),
            lambda: execute(
                DAY,
                {"request_id": other, "day": "2099-01-01"},
                f"commit:{uuid4().hex}",
                admin,
            ),
        )
        _id(first, "decision_id")
        assert (second.outcome, second.error_code) == refused
        with transaction.atomic():
            set_company(company_id)
            texts = ArchitecturalDecision.objects.order_by("id").values_list(
                "text", flat=True
            )
            assert list(texts) == ["First.", "Third.", "Fifth."]


# serial: asserts that a thread is still blocked after one second, and commits rows that two threads race for
@pytest.mark.serial
def test_a_request_is_sent_again_or_corrected_and_not_both(
    django_db_blocker: Any,
) -> None:
    """protects=criteria 10 and 11 and rule 3: the owner's press and a
    correction take turns, whichever comes first;
    fails_when=a correction is carried out after the request was sent
    again, a request that no longer asks for more is followed, or two
    follow one;
    no_claim=two threads of one process, each with its own connection.
    """
    with django_db_blocker.unblock():
        company_id, admin, login_id, unit_id = _committed_asker("Sent again at once")

        def asked_for_more(text: str) -> tuple[str, str]:
            with transaction.atomic():
                request_id = _id(
                    _send(company_id, login_id, unit_id, text), "request_id"
                )
            with transaction.atomic():
                ran = _record(admin, request_id, "How high?")()
            return request_id, _id(ran, "decision_id")

        def follow(request_id: str) -> Callable[[], CommandOutcome]:
            return lambda: _send(
                company_id, login_id, unit_id, "Again.", follows_id=request_id
            )

        def close(request_id: str, standing: str) -> Callable[[], CommandOutcome]:
            payload = {
                "request_id": request_id,
                "replaces_id": standing,
                "outcome": "closed",
                "text": "No approval is needed.",
            }
            return lambda: execute(DECIDE, payload, f"commit:{uuid4().hex}", admin)

        request_id, standing = asked_for_more("Followed first.")
        first, second = _at_once(follow(request_id), close(request_id, standing))
        assert (first.outcome, second.error_code) == ("executed", "already_followed")
        request_id, standing = asked_for_more("Corrected first.")
        first, second = _at_once(close(request_id, standing), follow(request_id))
        assert (first.outcome, second.error_code) == ("executed", "cannot_be_followed")
        request_id, _ = asked_for_more("Followed twice.")
        first, second = _at_once(follow(request_id), follow(request_id))
        assert (first.outcome, second.error_code) == ("executed", "already_followed")
