"""Two runs of the close agent's runner that really overlap (CD-4): two
preparations of one month, in two real connections.

The test uses `django_db_blocker.unblock()` and no django_db mark, makes a
company of its own, and leaves its rows behind, as the tests in
ledger/tests/test_real_commit.py do. It holds a thread still blocked after
a second, as the board report agent's does, and so it is marked `serial`:
the gate runs it after the side-by-side tests, alone.
"""

import threading
from typing import Any

import pytest
from django.db import connection, transaction

from actions.models import Proposal
from agents import close
from agents.close import PASSED, PREPARED, prepare_month
from agents.close_sheet import CLOSE_COMMAND
from agents.models import ClosePreparation
from agents.tests.close_support import AFTER_JANUARY, JANUARY
from ledger.models import Period
from ledger.tests.books import commit_books
from ledger.tests.closing import (
    DONE_WITHIN,
    GIVE_UP_AFTER,
    STILL_BLOCKED_AFTER,
    held_for,
    thread_for,
)
from ledger.tests.test_bank_real_commit import _a_new_unit
from tenancy.context import set_company
from tenancy.models import Unit


# serial: asserts that a thread is still blocked after one second, which a thread starved by other workers would pass as well
@pytest.mark.serial
def test_two_runs_at_once_leave_one_preparation(django_db_blocker: Any) -> None:
    """protects=a month is prepared once, and each of its steps proposed
    once, whatever runs at the same time;
    fails_when=two runs of one month at once leave two preparations or two
    proposals of a step, or a run that holds the association's lock holds
    up a write that only references the association;
    no_claim=two threads of one process, each with a connection of its
    own; an association with no bank account, whose close is one step.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        committed = commit_books("Concurrent Closes", operating=100_000)
        company_id = committed.company_id
        association_id = committed.books.association_id
        with transaction.atomic():
            set_company(company_id)
            # The agent is there before the two runs start, so that the
            # second waits for the first at the association's lock and
            # nowhere before it.
            close._agent(company_id)

        def one_run() -> Any:
            return prepare_month(company_id, association_id, today=AFTER_JANUARY)

        # The first run is held just before it proposes its steps: it has
        # locked the association and found the month ready and unprepared.
        reached, release = threading.Event(), threading.Event()
        outs: dict[str, dict[str, Any]] = {"a": {}, "b": {}, "c": {}}
        threads = {
            name: thread_for(name, call, outs[name])
            for name, call in (
                ("a", one_run),
                ("b", one_run),
                ("c", _a_new_unit(committed)),
            )
        }
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(
                close, "_propose", held_for("a", close._propose, reached, release)
            )
            try:
                threads["a"].start()
                assert reached.wait(GIVE_UP_AFTER), "the first run never proposed"
                # The lock is the no-key kind: a write that references the
                # association goes through.
                threads["c"].start()
                threads["c"].join(DONE_WITHIN)
                assert not threads["c"].is_alive(), "blocked by the run's lock"
                # The second run waits for the first.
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
        for name in ("a", "b", "c"):
            assert "error" not in outs[name], (name, outs[name])
        first, second = outs["a"]["result"], outs["b"]["result"]

        assert (first.state, first.number, first.steps) == (PREPARED, 1, 1)
        # The second waited, then found the first one's preparation, and
        # kept nothing of its own.
        assert (second.state, second.why) == (
            PASSED,
            "it has a preparation whose steps wait for a person",
        )
        with transaction.atomic():
            set_company(company_id)
            (preparation,) = ClosePreparation.objects.filter(
                association_id=association_id
            )
            (proposal,) = Proposal.objects.filter(association_id=association_id)
            assert preparation.id == first.preparation_id
            assert preparation.steps == [
                {"command": CLOSE_COMMAND, "proposal_id": str(proposal.id)}
            ]
            assert (proposal.command_name, proposal.status) == (
                CLOSE_COMMAND,
                "pending",
            )
            # Nothing was carried out: the month is open.
            assert (
                Period.objects.get(
                    association_id=association_id, first_day=f"{JANUARY}-01"
                ).status
                == "open"
            )
            # The bystander's unit went in while the first held the lock.
            assert Unit.objects.filter(association_id=association_id).count() == 1
        assert not connection.in_atomic_block
        connection.close()
