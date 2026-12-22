"""Two runs of the homeowner assistant's runner at one moment, in two real
connections (criterion 13 of docs/specs/m4-3-homeowner-assistant.md).

The test uses `django_db_blocker.unblock()` and no django_db mark, makes a
company of its own for each case and leaves its rows behind: the tables are
append-only for every role. It holds a thread still blocked after a second,
so it is marked `serial`. This file holds no test that is rolled back.
"""

import threading
from typing import Any
from uuid import UUID

import pytest
from django.db import connection, transaction

from agents import homeowner_assistant as runner
from agents.homeowner_assistant import Answered, answer_questions
from agents.homeowner_assistant_model import Pick
from agents.tests.homeowner_assistant_support import (
    ScriptedHomeownerModel,
    balance_pick,
    never_called,
    no_pause,
    pets_pick,
    picked,
    proposals_of,
    the_reading,
)
from assistant.models import AssistantReading
from assistant.tests.test_real_commit import _ask, _committed_asker
from ledger.tests.closing import GIVE_UP_AFTER, STILL_BLOCKED_AFTER
from tenancy.context import set_company


def _payment_pick() -> Pick:
    return pets_pick(
        kind="figures",
        document=None,
        section=None,
        quotation=None,
        group="latest_payment",
    )


@pytest.mark.parametrize("second_reply", ["the same", "another"])
# serial: asserts that a thread is still blocked after one second, and commits rows that two threads race for
@pytest.mark.serial
def test_two_runs_that_overlap_leave_one_reading_and_one_proposal(
    django_db_blocker: Any, second_reply: str
) -> None:
    """protects=criterion 13: two runs that both called for one question
    leave one reading and one proposal, the first's;
    fails_when=two of either are left, a proposal no reading names is left,
    the second does not wait for the first, a run stops, or a run made after
    both calls the model;
    no_claim=two threads of one process, each with its own connection; the
    first is held after it wrote and before it commits.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        company_id, _, login_id, unit_id = _committed_asker(f"Two runs, {second_reply}")
        with transaction.atomic():
            asked = _ask(company_id, login_id, unit_id, "How much do I owe?")
            assert asked.result is not None
            question_id = UUID(asked.result["question_id"])
        other = balance_pick() if second_reply == "the same" else _payment_pick()
        models = {
            "a": ScriptedHomeownerModel(picked(balance_pick())),
            "b": ScriptedHomeownerModel(picked(other)),
        }
        reached, release = threading.Event(), threading.Event()
        outs: dict[str, Any] = {}

        def body(name: str) -> None:
            try:
                (outs[name],) = answer_questions(
                    company_id, [question_id], models[name], pause=no_pause
                )
            except BaseException as exc:  # reported by the test, not swallowed
                outs[name] = exc
                raise
            finally:
                connection.close()

        threads = {
            name: threading.Thread(target=body, args=(name,), name=f"thread-{name}")
            for name in ("a", "b")
        }
        real_write = runner._write

        def held_write(*handed: Any) -> Answered:
            written = real_write(*handed)
            if threading.current_thread().name == "thread-a":
                reached.set()
                assert release.wait(GIVE_UP_AFTER), "the first was never released"
            return written

        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(runner, "_write", held_write)
            try:
                threads["a"].start()
                assert reached.wait(GIVE_UP_AFTER), "the first never wrote"
                threads["b"].start()
                threads["b"].join(STILL_BLOCKED_AFTER)
                assert threads["b"].is_alive(), f"the second finished: {outs}"
            finally:
                release.set()
                for thread in threads.values():
                    if thread.ident is not None:
                        thread.join(GIVE_UP_AFTER)
        assert not any(thread.is_alive() for thread in threads.values())
        first, second = outs["a"], outs["b"]
        assert isinstance(first, Answered) and isinstance(second, Answered), outs
        assert [len(models[name].requests) for name in ("a", "b")] == [1, 1]
        assert (first.state, first.outcome) == ("recorded", "proposed")
        assert (second.state, second.why) == ("thrown_away", "gone")

        with transaction.atomic():
            set_company(company_id)
            assert AssistantReading.objects.count() == 1
            (proposal,) = proposals_of(question_id)
            assert the_reading(question_id).proposal_id == proposal.id
            assert proposal.id == first.proposal_id
            assert [pick["group"] for pick in proposal.payload["picks"]] == ["balance"]
        (late,) = answer_questions(company_id, [question_id], never_called())
        assert (late.state, late.why) == ("passed_over", "gone")
        connection.close()
