"""An answer and a person's own act on one question at one moment, in two
real connections (criterion 13 of docs/specs/m4-3-homeowner-assistant.md, and
"One lock").

Like test_real_commit.py, whose helpers these are: the tests make a company
of their own and leave its rows behind, and each holds a thread still
blocked after a second, so each is marked `serial`. This file holds no test
that is rolled back.
"""

from collections.abc import Callable
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import transaction

from actions.actor import Actor
from actions.execute import CommandOutcome, execute
from actions.models import Proposal
from assistant.models import (
    AssistantAnswer,
    AssistantReading,
    OwnerQuestionHandling,
    PersonAsked,
)
from assistant.tests.support import (
    CLOSE,
    PERSON,
    POST,
    READ,
    REPLY,
    answer_payload,
    balance_pick,
)
from assistant.tests.test_real_commit import _ask, _at_once, _committed_asker
from conftest import agent_actor, executed
from ledger.tests.actors import system_actor
from tenancy.context import set_company


class _Waiting:
    """A committed question whose answer waits as a proposal."""

    def __init__(self, label: str) -> None:
        self.company_id, self.admin, self.login_id, unit_id = _committed_asker(label)
        with transaction.atomic():
            set_company(self.company_id)
            asked = _ask(self.company_id, self.login_id, unit_id, "How much?")
            assert asked.result is not None
            self.question_id = UUID(asked.result["question_id"])
            self.agent_id = UUID(
                executed("create_agent", {"name": "A Made-up Agent"}, self.admin)[
                    "agent_id"
                ]
            )
            self.picks = answer_payload(self.question_id, balance_pick())
            proposed = self.call(POST, self.picks, agent_actor(self.agent_id))
            assert proposed.outcome == "proposed" and proposed.result is not None
            self.proposal_id = UUID(proposed.result["proposal_id"])

    def call(self, command: str, payload: Any, actor: Actor) -> CommandOutcome:
        return execute(command, payload, f"commit:{uuid4().hex}", actor)

    def approve(self) -> CommandOutcome:
        return self.call(
            "approve_proposal", {"proposal_id": str(self.proposal_id)}, self.admin
        )

    def close(self) -> CommandOutcome:
        return self.call(CLOSE, {"question_id": str(self.question_id)}, self.admin)

    def reply(self) -> CommandOutcome:
        return self.call(
            REPLY,
            {"question_id": str(self.question_id), "reply": "Nothing is owed."},
            self.admin,
        )

    def ask_for_a_person(self) -> CommandOutcome:
        return self.call(
            PERSON,
            {
                "portal_user_id": str(self.login_id),
                "question_id": str(self.question_id),
            },
            system_actor(self.company_id),
        )

    def log(self) -> CommandOutcome:
        return self.call(
            READ,
            {
                "question_id": str(self.question_id),
                "agent_id": str(self.agent_id),
                "outcome": "proposed",
                "disposition": "usable",
                "codes": [],
                "left_out": [],
                "proposal_id": str(self.proposal_id),
                "sections_sent": 1,
                "model": "stand-in",
                "prompt_version": "v1",
                "input_tokens": 0,
                "output_tokens": 0,
                "cache_read_tokens": 0,
                "cache_write_tokens": 0,
            },
            system_actor(self.company_id),
        )


def _answers_and_handlings(waiting: _Waiting) -> tuple[int, int]:
    with transaction.atomic():
        set_company(waiting.company_id)
        return AssistantAnswer.objects.count(), OwnerQuestionHandling.objects.count()


@pytest.mark.parametrize("act", ["close", "reply"])
@pytest.mark.parametrize("answer_first", [True, False])
# serial: asserts that a thread is still blocked after one second, and commits rows that two threads race for
@pytest.mark.serial
def test_an_approval_and_a_persons_own_act_leave_one(
    django_db_blocker: Any, act: str, answer_first: bool
) -> None:
    """protects=criterion 13: an approval and a closing, or an approval and
    a reply, sent at once leave one of the two, whichever took the lock
    first;
    fails_when=both are stored, the second does not wait, or it ends in
    another code;
    no_claim=nothing more.
    """
    with django_db_blocker.unblock():
        waiting = _Waiting(f"answer-{act}-{answer_first}")
        person: Callable[[], CommandOutcome] = getattr(waiting, act)
        pair = (waiting.approve, person) if answer_first else (person, waiting.approve)
        first, second = _at_once(*pair)
        assert first.outcome == "executed", first
        assert (second.outcome, second.error_code) == (
            "rejected_invalid",
            "answered_meanwhile" if answer_first else "already_finished",
        )
        held = _answers_and_handlings(waiting)
        assert held == ((1, 0) if answer_first else (0, 1))
        with transaction.atomic():
            set_company(waiting.company_id)
            status = Proposal.objects.get(pk=waiting.proposal_id).status
        assert status == ("approved" if answer_first else "pending")


# serial: asserts that a thread is still blocked after one second, and commits rows that two threads race for
@pytest.mark.serial
def test_two_readings_at_once_leave_one(django_db_blocker: Any) -> None:
    """protects=criterion 13: two runs that overlap leave one reading;
    fails_when=two are stored, or the second fails in another way than by
    its code;
    no_claim=the runner's own rolling back is its test's.
    """
    with django_db_blocker.unblock():
        waiting = _Waiting("two-readings")
        first, second = _at_once(waiting.log, waiting.log)
        assert first.outcome == "executed", first
        assert (second.outcome, second.error_code) == (
            "rejected_invalid",
            "already_read",
        )
        with transaction.atomic():
            set_company(waiting.company_id)
            assert AssistantReading.objects.count() == 1


# serial: asserts that a thread is still blocked after one second, and commits rows that two threads race for
@pytest.mark.serial
def test_a_person_is_asked_for_once_at_one_moment(django_db_blocker: Any) -> None:
    """protects=criterion 16: two presses at once send a question on once;
    fails_when=two rows are stored, or the second ends in another code;
    no_claim=the page sends one key, whose second call is a replay: these
    are two keys.
    """
    with django_db_blocker.unblock():
        waiting = _Waiting("two-presses")
        with transaction.atomic():
            assert waiting.approve().outcome == "executed"
        first, second = _at_once(waiting.ask_for_a_person, waiting.ask_for_a_person)
        assert first.outcome == "executed", first
        assert (second.outcome, second.error_code) == (
            "rejected_invalid",
            "already_asked",
        )
        with transaction.atomic():
            set_company(waiting.company_id)
            assert PersonAsked.objects.count() == 1
