"""Two calls at one moment for one violation, in a test that commits
(docs/specs/s3-a-violation-followed.md, criterion 5: "Of two calls at one
moment for one violation, in two threads of a test that commits, one
proposes and the other gives `notice_waits`").

Two threads each call `propose_notice` of agents/follow.py for one
violation that was seen again, each on a connection of its own. The first
is held inside its transaction just after the action layer has stored its
proposal, where nothing of it is committed and the home's lock is still
its own. Then the second is started. It must be still blocked a second
later, waiting for the home's lock, which is the first thing the
proposing takes: so it has read nothing of the violation yet, and when
the first has ended it looks under the lock, finds the notice that
waits, and proposes nothing.

The test uses `django_db_blocker.unblock()` and no django_db mark, makes
a company of its own, and leaves its rows behind, as the tests of
agents/tests/test_work_real_commit.py do: a proposal, an agent's row and
an audit entry are never deleted, and each is a row of a company no
other test is given. This file holds no test that is rolled back. It
makes the one-second check, so homeagent/tests/test_gate.py holds its
test to the marker that runs it alone, under its reason. It imports
nothing of `temporalio` and starts no server.
"""

import datetime
import threading
from collections.abc import Callable
from typing import Any
from uuid import UUID

import pytest
from django.db import connection, transaction

from actions.execute import execute
from actions.models import CommandResult, Proposal
from agents import follow
from agents.follow import Proposing, propose_notice
from agents.tests.follow_rows import key_of, place_in, seen_again
from audit.models import AuditEntry
from inspections.models import ViolationNotice
from inspections.tests.support import NOTICE
from ledger.tests.books import commit_books
from ledger.tests.closing import GIVE_UP_AFTER, STILL_BLOCKED_AFTER
from tenancy.context import set_company

# The two calls, by the names of their threads: `thread-a` and `thread-b`.
FIRST, SECOND = "a", "b"
# The day both calls are handed: two days after the round of March.
DAY = datetime.date(2025, 3, 14)
# Where the second call waits for the first, as the first words of the
# statement its session waits in for a lock: the read that locks the
# home's row. A read that locks nothing never waits for a lock.
AT_THE_HOMES_LOCK = 'SELECT "unit".'


def _committed[T](company_id: UUID, read: Callable[[], T]) -> T:
    """What `read` gives in a transaction of its own with the company
    set, on this thread's connection: what is committed, and nothing
    another connection has written and not committed."""
    with transaction.atomic():
        set_company(company_id)
        return read()


def _audited(company_id: UUID) -> dict[UUID, tuple[str, str]]:
    """Every committed audit entry of a company: its command and how the
    call ended, by the entry's id."""
    return _committed(
        company_id,
        lambda: {
            entry_id: (command, outcome)
            for entry_id, command, outcome in AuditEntry.objects.values_list(
                "id", "command_name", "outcome"
            )
        },
    )


def _waits_in(session: int) -> str | None:
    """The statement in which a session of the database waits for a lock
    that another session holds, as the database's own list of its
    sessions gives it; None where that session waits for no lock."""
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT query FROM pg_stat_activity "
            "WHERE pid = %s AND wait_event_type = 'Lock'",
            [session],
        )
        row = cursor.fetchone()
    return None if row is None else str(row[0])


def _proposes(
    name: str,
    company_id: UUID,
    handed: str,
    out: dict[str, Any],
    sessions: dict[str, int],
    began: threading.Event,
) -> None:
    """Thread body: one call of `propose_notice`, on the thread's own
    connection and in the call's own transaction. It says which session
    of the database is its own before it calls, and keeps what the call
    gave or raised."""
    try:
        connection.ensure_connection()
        sessions[name] = connection.connection.info.backend_pid
        began.set()
        out["result"] = propose_notice(company_id, handed, DAY)
    except BaseException as exc:  # reported by the test, not swallowed
        out["error"] = exc
        raise
    finally:
        connection.close()


def _held_after(
    real: Callable[..., Any], reached: threading.Event, release: threading.Event
) -> Callable[..., Any]:
    """`real`, the action layer's `execute`, except that the first thread
    stops just after it, inside the proposing's transaction, where its
    proposal is written and not committed: it sets `reached` and waits
    for `release`. Every other thread goes straight through."""

    def held(*arguments: Any) -> Any:
        outcome = real(*arguments)
        if threading.current_thread().name == f"thread-{FIRST}":
            reached.set()
            assert release.wait(GIVE_UP_AFTER), "the first was never released"
        return outcome

    return held


# serial: asserts that a thread is still blocked after one second, and commits rows that two threads race for
@pytest.mark.serial
def test_of_two_calls_at_one_moment_one_proposes_and_the_other_finds_it_waiting(
    django_db_blocker: Any,
) -> None:
    """protects=criterion 5, two calls at one moment: two workers of one
    company that come to propose the next notice of one violation at the
    same moment leave one proposal, and the second is told that a notice
    waits, since the proposing takes the home's lock before it reads
    anything of the violation and looks under it;
    fails_when=two calls of `propose_notice` at one moment for one
    violation leave two proposals, no proposal, or more than the one
    audit entry and the one stored result of the first; the second is
    not held while the first has not committed, or waits anywhere but at
    the home's lock; either call raises; the first gives another code
    than `proposed` or another line; the second gives another code than
    `notice_waits`, `proposed_before` among them, which is what a look
    made before the lock would leave it with; or a call made after both
    proposes;
    no_claim=two threads of one process, each with a connection of its
    own; the first is held after the action layer's `execute` has
    returned to the proposing and before the proposing's transaction
    ends. Two workers of two processes, and a Temporal server between
    them, are held by the tests of criterion 11.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        committed = commit_books("Two Calls, a Notice")
        company_id = committed.company_id
        with transaction.atomic():
            set_company(company_id)
            place = place_in(
                company_id, committed.admin, committed.books.association_id
            )
            seen = seen_again(place)
            agent_id = place.agent().id
        handed = str(seen.violation_id)
        key = key_of(seen.violation_id, seen.second_finding)
        before = _audited(company_id)

        def stored() -> tuple[int, int, int]:
            """How many proposals of a notice, stored results under the
            notice's key and notices the company holds, as committed."""
            return _committed(
                company_id,
                lambda: (
                    Proposal.objects.filter(command_name=NOTICE).count(),
                    CommandResult.objects.filter(idempotency_key=key).count(),
                    ViolationNotice.objects.count(),
                ),
            )

        assert stored() == (0, 0, 1)
        reached, release = threading.Event(), threading.Event()
        began = {FIRST: threading.Event(), SECOND: threading.Event()}
        outs: dict[str, dict[str, Any]] = {FIRST: {}, SECOND: {}}
        sessions: dict[str, int] = {}
        threads = {
            name: threading.Thread(
                target=_proposes,
                args=(name, company_id, handed, outs[name], sessions, began[name]),
                name=f"thread-{name}",
            )
            for name in (FIRST, SECOND)
        }
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(follow, "execute", _held_after(execute, reached, release))
            try:
                threads[FIRST].start()
                assert reached.wait(GIVE_UP_AFTER), (
                    f"the first never proposed: {outs[FIRST]}"
                )
                # The first has proposed and has not committed.
                assert stored() == (0, 0, 1)
                threads[SECOND].start()
                assert began[SECOND].wait(GIVE_UP_AFTER), (
                    f"the second never began: {outs[SECOND]}"
                )
                # The second waits for the first, at the home's lock.
                threads[SECOND].join(STILL_BLOCKED_AFTER)
                assert threads[SECOND].is_alive(), f"the second ended: {outs[SECOND]}"
                assert "result" not in outs[SECOND]
                waiting = _waits_in(sessions[SECOND])
                assert waiting is not None and waiting.startswith(AT_THE_HOMES_LOCK), (
                    waiting
                )
                assert stored() == (0, 0, 1)
            finally:
                release.set()
                for thread in threads.values():
                    if thread.ident is not None:
                        thread.join(GIVE_UP_AFTER)
        assert not any(thread.is_alive() for thread in threads.values())
        for name in (FIRST, SECOND):
            assert "error" not in outs[name], (name, outs[name])
        first, second = outs[FIRST]["result"], outs[SECOND]["result"]

        # One proposal, by the company's Inspection agent, which waits.
        assert stored() == (1, 1, 1)
        with transaction.atomic():
            set_company(company_id)
            (proposal,) = Proposal.objects.filter(command_name=NOTICE)
            assert (proposal.status, proposal.proposed_by_agent_id) == (
                "pending",
                agent_id,
            )
            assert proposal.payload["violation_id"] == handed
            assert (proposal.payload["notice_date"], proposal.payload["cure_by"]) == (
                "2025-03-14",
                "2025-03-28",
            )
        assert first == Proposing(
            "proposed",
            "notice 2 proposed for 2025-03-14, to put right by 2025-03-28, "
            f"proposal {proposal.id}",
        )
        # The second looked under the lock, once the first had ended.
        assert second == Proposing("notice_waits")
        # One call was kept, the first one's, and nothing of the second.
        kept = [(NOTICE, "proposed")]
        assert [
            entry
            for entry_id, entry in _audited(company_id).items()
            if entry_id not in before
        ] == kept

        # A call made after both finds the notice waiting too.
        assert propose_notice(company_id, handed, DAY) == Proposing("notice_waits")
        assert stored() == (1, 1, 1)
        assert len(_audited(company_id)) == len(before) + 1
        assert not connection.in_atomic_block
        connection.close()
