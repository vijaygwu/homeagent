"""A violation's course with the product's own functions, on a Temporal
server of the tests' own (docs/specs/s3-a-violation-followed.md,
criteria 7 to 9 and the stop of criterion 12): the timer of days, the
whole of a course from a look to its end, what Temporal then holds, and
the command itself with a worker that follows.

These tests commit. Each uses `django_db_blocker.unblock()` and no
django_db mark, makes a company of its own, and leaves its rows behind,
as the tests of agents/tests/test_work_temporal_commit.py do. This file
holds no test that is rolled back. No test here asserts that a thread is
still blocked, so none is marked to run alone: each runs in its worker's
own copy of the database, on a company no other test is given.

The activities are the real ones, which call `look` and `propose_notice`
of agents/follow.py in the one thread of the courses' executor, and the
violations to follow are read from the database in a thread of their
own. A clock of a test is a function that gives a moment the test set.
Django refuses the database in the thread of a running event loop, so
what a test reads or writes while a course runs it does in a thread of
its own.

The server is started once for this file, from the image's own binary,
with `a_server`. No test reaches the development stack's `temporal`
service or the network. Each test is a plain function that runs one
coroutine in an event loop of its own and ends every worker it started
before that loop is closed. No test sleeps, but to wait on its own
server for a state it names, with a limit.
"""

import asyncio
import contextlib
import dataclasses
import datetime
from collections.abc import AsyncIterator, Callable, Iterator
from typing import Any
from uuid import UUID

import pytest
from django.db import connection, connections, transaction
from temporalio.client import Client

from agents.follow_temporal import Follower
from agents.inspection import AGENT_NAME
from agents.management.commands.work import asked_for, carry_out
from agents.tests.follow_support import (
    end_course,
    events_of,
    history_of,
    kinds_of,
    runs,
    steps_of,
)
from agents.tests.test_work_command import options
from agents.tests.test_work_temporal import payloads_of
from agents.tests.work_support import LIMIT, a_server, until
from agents.work import Work
from conftest import executed
from inspections.tests.support import FINDING, LAWN, NOTICE, ROUND, RULE, added, png
from inspections.tests.taylor import (
    FIRST_CURE_BY,
    FIRST_NOTICE_DATE,
    FIRST_OBSERVATION,
    FIRST_ROUND,
    SECOND_OBSERVATION,
    SECOND_ROUND,
    SECTION_BODY,
    SECTION_HEADING,
    SECTION_NUMBER,
)
from ledger.tests.actors import system_actor
from ledger.tests.books import CommittedBooks, commit_books
from tenancy.context import set_company

# A home of a test's company, made up.
HOME_LABEL = "0711"
HOME_STREET = "12 Made-up Way"


@pytest.fixture(scope="module")
def server() -> Iterator[str]:
    """A Temporal server for this file's tests, started once from the
    image's own binary, with no download: its address."""
    yield from a_server()


@dataclasses.dataclass(frozen=True)
class Followed:
    """A committed company with one violation that has a notice and is
    not closed: the home 0711, a rule line for the lawn, the round of
    2025-02-12 with the finding that opened the violation, and notice 1
    of 2025-02-14, to put right by 2025-02-28."""

    committed: CommittedBooks
    unit_id: UUID
    violation_id: UUID

    @property
    def company_id(self) -> UUID:
        return self.committed.company_id


def _a_followed_violation(label: str, *, seen_again: bool, agent: bool) -> Followed:
    """Make and commit a company with one violation to follow. With
    `seen_again`, the condition was recorded again on the round of
    2025-03-12, which was walked after the notice's day to put it right.
    With `agent`, the company has its Inspection agent."""
    committed = commit_books(label)
    association_id = str(committed.books.association_id)
    system = system_actor(committed.company_id)
    with transaction.atomic():
        set_company(committed.company_id)
        unit_id = executed(
            "create_unit",
            {
                "association_id": association_id,
                "label": HOME_LABEL,
                "street": HOME_STREET,
                "city": "Springfield",
                "postal_code": "00000",
            },
            committed.admin,
        )["unit_id"]
        document_id = executed(
            "record_document",
            {
                "association_id": association_id,
                "kind": "declaration",
                "title": "Declaration of a Made-up Place",
                "effective_date": "2020-01-01",
                "sections": [
                    {
                        "number": SECTION_NUMBER,
                        "heading": SECTION_HEADING,
                        "body": SECTION_BODY,
                    }
                ],
            },
            committed.admin,
        )["document_id"]
        executed(
            RULE,
            {
                "association_id": association_id,
                "kind": LAWN,
                "document_id": document_id,
                "section_number": SECTION_NUMBER,
                "pickup_weekday": None,
                "in_force": True,
            },
            committed.admin,
        )
        first_round = executed(
            ROUND,
            {"association_id": association_id, "walked_on": FIRST_ROUND},
            committed.admin,
        )["round_id"]
        first = added(system, first_round, unit_id, png(tail=b"February"))
        violation_id = executed(
            FINDING,
            {
                "photograph_id": str(first),
                "kind": LAWN,
                "observation": FIRST_OBSERVATION,
            },
            committed.admin,
        )["violation_id"]
        executed(
            NOTICE,
            {
                "violation_id": violation_id,
                "notice_date": FIRST_NOTICE_DATE,
                "cure_by": FIRST_CURE_BY,
            },
            system,
        )
        if seen_again:
            second_round = executed(
                ROUND,
                {"association_id": association_id, "walked_on": SECOND_ROUND},
                committed.admin,
            )["round_id"]
            second = added(system, second_round, unit_id, png(tail=b"March"))
            executed(
                FINDING,
                {
                    "photograph_id": str(second),
                    "kind": LAWN,
                    "observation": SECOND_OBSERVATION,
                },
                committed.admin,
            )
        if agent:
            executed("create_agent", {"name": AGENT_NAME}, system)
    return Followed(committed, UUID(unit_id), UUID(violation_id))


async def _in_a_thread[T](company_id: UUID, read: Callable[[], T]) -> T:
    """What `read` gives in a thread of its own, in a transaction with
    the company set, where Django lets it reach the database. The
    thread's connections are closed after it, whatever came of it."""

    def run() -> T:
        try:
            with transaction.atomic():
                set_company(company_id)
                return read()
        finally:
            connections.close_all()

    return await asyncio.to_thread(run)


@contextlib.asynccontextmanager
async def _a_follower(
    followed: Followed,
    address: str,
    moment: datetime.datetime,
    look_every: int | None,
) -> AsyncIterator[tuple[Client, Follower, list[str]]]:
    """A follower of the company with the product's own three functions,
    a clock that stands still at `moment`, and a round of starting every
    fifth of a second: a client of the server, the follower once it has
    begun, and what its worker prints. As the block ends the follower is
    ended, within the limit."""
    lines: list[str] = []
    work = Work(
        followed.company_id,
        ("close",),
        stand_in=True,
        write=lines.append,
        utc_now=lambda: moment,
    )
    follower = Follower(work=work, look_every=look_every, every=0.2)
    client = await Client.connect(address)
    await follower.begin(client)
    try:
        yield client, follower, lines
    finally:
        await asyncio.wait_for(follower.end(), LIMIT)


def test_a_course_waits_to_the_look_moment_of_the_day_after_the_notices_day(
    django_db_blocker: Any, server: str
) -> None:
    """protects=a timer of days: a course whose notice's day to put it
    right has not come makes one look and then waits, by a timer the
    server holds, to 15:00 UTC of the day after that day (criterion 7;
    the spec's decision 6);
    fails_when=with the real activities and a clock that stands still at
    09:30 UTC on 2025-02-26, two days before the notice's day, the
    course of a violation whose notice is to put right by 2025-02-28
    does not make exactly one look, that look does not give
    `before_day`, or the timer its history then holds is not of 279,000
    seconds, the time from that moment to 15:00 UTC on 2025-03-01; or
    the worker does not print that it follows one violation and that
    look's code;
    no_claim=the timer is read in the history and is not waited for: the
    test ends the course. The look's seconds are also held, by a number
    worked out by hand, in the tests of `seconds_to_wait`.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        followed = _a_followed_violation(
            "A Timer Of Days", seen_again=False, agent=True
        )
        violation = followed.violation_id
        moment = datetime.datetime(2025, 2, 26, 9, 30, tzinfo=datetime.UTC)
        # Three days from 09:30 on the 26th to 09:30 on the 1st of March,
        # and five and a half hours to 15:00.
        seconds = 3 * 86_400 + 5 * 3_600 + 1_800
        assert seconds == 279_000

        async def scene() -> None:
            async with _a_follower(followed, server, moment, None) as (client, _, said):

                async def waits() -> bool:
                    if not await runs(client, violation):
                        return False
                    history = await history_of(client, violation)
                    return "TIMER_STARTED" in kinds_of(history)

                await until(waits, "the course to wait after its first look")
                history = await history_of(client, violation)
                assert steps_of(history) == ["look", f"wait {seconds}s"]
                (done,) = events_of(history, "ACTIVITY_TASK_COMPLETED")
                assert payloads_of(done) == [["before_day", seconds]]
                assert said == [
                    "work: violations: following 1",
                    f"work: violation {violation}: before_day",
                ]
                await end_course(client, violation)

        asyncio.run(scene())
        assert not connection.in_atomic_block
        connections.close_all()


def test_a_course_with_the_real_look_ends_once_its_violation_is_closed(
    django_db_blocker: Any, server: str
) -> None:
    """protects=a course decides nothing and keeps nothing: every look
    asks the product's tables anew, so a closing a person recorded while
    it waited is what its next look gives, and ends it (the spec's
    decision 2; criterion 8's end);
    fails_when=with the real activities, a wait of one second and a day
    after the notice's day, the course of a violation that was not seen
    again does not give `not_seen_since` look after look; goes on after
    the violation was closed; or completes with another code than
    `closed`;
    no_claim=the violation is closed as withdrawn, by the company's
    admin, in a thread of the test's own; a closing as put right is
    held by the tests of the look.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        followed = _a_followed_violation("A Course Ends", seen_again=False, agent=True)
        violation = followed.violation_id
        moment = datetime.datetime(2025, 3, 20, 12, 0, tzinfo=datetime.UTC)

        def close_it() -> None:
            executed(
                "close_violation",
                {
                    "violation_id": str(violation),
                    "reason": "withdrawn",
                    "note": "Recorded by mistake.",
                },
                followed.committed.admin,
            )

        async def scene() -> None:
            async with _a_follower(followed, server, moment, 1) as (client, _, said):

                async def looked_thrice() -> bool:
                    if not await runs(client, violation):
                        return False
                    history = await history_of(client, violation)
                    return kinds_of(history).count("ACTIVITY_TASK_COMPLETED") >= 3

                await until(looked_thrice, "three looks at the violation")
                await _in_a_thread(followed.company_id, close_it)
                handle = client.get_workflow_handle(f"violation-{violation}")
                assert await asyncio.wait_for(handle.result(), LIMIT) == "closed"
                history = await history_of(client, violation)
                results = [
                    payloads_of(done)[0]
                    for done in events_of(history, "ACTIVITY_TASK_COMPLETED")
                ]
                assert results[-1] == ["closed", 1]
                assert set(map(tuple, results[:-1])) == {("not_seen_since", 1)}
                assert said[:2] == [
                    "work: violations: following 1",
                    f"work: violation {violation}: not_seen_since",
                ]
                assert f"work: violation {violation}: closed" in said

        asyncio.run(scene())
        assert not connection.in_atomic_block
        connections.close_all()


def test_the_command_follows_and_its_stop_leaves_the_course_for_the_next_worker(
    django_db_blocker: Any, server: str, settings: Any
) -> None:
    """protects=`manage.py work` with `--look-every`, the command's own
    worker with nothing in its place: a worker on a schedule follows its
    company's violations with the real activities; told to stop it ends
    well with its last line as its last and leaves the course running;
    and the command started again carries that course on (criterion 12;
    the spec's "The worker");
    fails_when=the command's worker does not start the violation's
    course on the company's queue, does not print that it follows one
    violation and its look's code, ends with an error or with another
    last line than `work: stopped after <n> passes` when it is told to
    stop, or ends the course; or a second run of the command starts a
    second run of the course, or makes no look of it;
    no_claim=the command's `carry_out` is called in the test's event
    loop with the sign to stop the test's own, where `manage.py` gives
    it SIGTERM; the worker runs the close agent alone, with the
    stand-in, on a company whose month cannot be prepared, and whatever
    its passes print stands between the lines held here.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        followed = _a_followed_violation(
            "The Command Follows", seen_again=False, agent=False
        )
        violation = followed.violation_id
        company_id = followed.company_id
        settings.TEMPORAL_ADDRESS = server
        asked = asked_for(
            options(
                company=str(company_id),
                model="stand-in",
                agents="close",
                look_every="1",
            )
        )
        assert asked.look_every == 1 and asked.interval == 15

        async def completed_looks(client: Client) -> int:
            history = await history_of(client, violation)
            return kinds_of(history).count("ACTIVITY_TASK_COMPLETED")

        async def one_worker(client: Client, at_least: int) -> list[str]:
            """Run the command until its course has so many looks, tell
            it to stop, and give what it printed."""
            lines: list[str] = []
            stop = asyncio.Event()
            running = asyncio.ensure_future(carry_out(asked, lines.append, stop))
            try:

                async def looked() -> bool:
                    if running.done():
                        running.result()
                        raise AssertionError("the worker ended before it was told to")
                    if not await runs(client, violation):
                        return False
                    return await completed_looks(client) >= at_least

                await until(looked, f"{at_least} looks at the violation")
            finally:
                stop.set()
                await asyncio.wait_for(running, LIMIT)
            return lines

        async def scene() -> None:
            client = await Client.connect(server)
            first = await one_worker(client, 2)
            assert first[0] == (
                f"work: company {company_id}; agents close; model stand-in; "
                "every 15 seconds"
            )
            assert first[-1].startswith("work: stopped after ")
            assert first[-1].endswith(" passes")
            of_the_piece = [line for line in first if "violation" in line]
            assert of_the_piece == [
                "work: violations: following 1",
                f"work: violation {violation}: not_seen_since",
            ]
            # The course runs on, with no worker.
            assert await runs(client, violation)
            began = (await history_of(client, violation))["events"][0]
            started_as = began["workflowExecutionStartedEventAttributes"]
            assert started_as["taskQueue"]["name"] == f"work-{company_id}-violations"
            made = await completed_looks(client)

            second = await one_worker(client, made + 2)
            assert [line for line in second if "violation" in line] == [
                "work: violations: following 1",
                f"work: violation {violation}: not_seen_since",
            ]
            assert second[-1].startswith("work: stopped after ")
            assert await runs(client, violation)
            runs_listed = [
                execution.run_id
                async for execution in client.list_workflows(
                    f"WorkflowId = 'violation-{violation}'"
                )
            ]
            assert len(runs_listed) == 1
            await end_course(client, violation)

        asyncio.run(scene())
        assert not connection.in_atomic_block
        connections.close_all()
