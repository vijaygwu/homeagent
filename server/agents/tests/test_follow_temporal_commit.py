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
import re
import secrets
from collections.abc import AsyncIterator, Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from typing import Any
from uuid import UUID

import pytest
from django.db import connection, connections, transaction
from temporalio.client import Client

from accounts.bootstrap import create_staff
from actions.actor import Actor
from actions.models import Proposal
from agents import follow
from agents.follow_temporal import Follower, Said, look_activity, propose_activity
from agents.inspection import AGENT_NAME
from agents.management.commands.work import asked_for, carry_out
from agents.tests.follow_support import (
    end_course,
    events_of,
    history_of,
    kinds_of,
    runs,
    steps_of,
    texts_of,
)
from agents.tests.test_work_command import options
from agents.tests.test_work_temporal import payloads_of
from agents.tests.work_support import LIMIT, a_server, until
from agents.work import Work
from conftest import PASSWORD, executed, staff_actor
from inspections.models import Violation, ViolationNotice
from inspections.rules import NoticeDraft, notice_draft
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

# A home of a test's company, made up. Its label holds a letter that no
# hexadecimal digit is and no time holds: a label of digits alone, as the
# world's homes have, stands by chance in the fraction of a second of an
# event's time or in an id, some runs in a hundred, and the search of a
# history for it would then fail with nothing wrong.
HOME_LABEL = "K711"
HOME_STREET = "12 Made-up Way"


@pytest.fixture(scope="module")
def server() -> Iterator[str]:
    """A Temporal server for this file's tests, started once from the
    image's own binary, with no download: its address."""
    yield from a_server()


@dataclasses.dataclass(frozen=True)
class Followed:
    """A committed company with one violation that has a notice and is
    not closed: the home K711, a rule line for the lawn, the round of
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


def _notices_proposed(violation: UUID) -> list[Proposal]:
    """The proposals of a notice for a violation, whatever became of
    them, the earliest first. The company must be set."""
    return list(
        Proposal.objects.filter(
            command_name="make_violation_notice",
            payload__violation_id=str(violation),
        ).order_by("id")
    )


def _a_manager(followed: Followed) -> Actor:
    """One more staff member of the company, a manager, committed."""
    with transaction.atomic():
        staff_id = create_staff(
            followed.company_id,
            f"manager-{secrets.token_hex(8)}@example.com",
            "manager",
            PASSWORD,
        )
        return staff_actor(staff_id)


async def _looks_after_the_proposing(client: Client, violation: UUID) -> list[Any]:
    """What the looks after a course's one proposing gave, in order, as
    its history holds them; none while it has not proposed."""
    history = await history_of(client, violation)
    results = [
        payloads_of(done)[0] for done in events_of(history, "ACTIVITY_TASK_COMPLETED")
    ]
    if "proposed" not in results:
        return []
    return results[results.index("proposed") + 1 :]


def test_the_whole_of_a_course_from_a_proposed_notice_to_the_closing(
    django_db_blocker: Any, server: str
) -> None:
    """protects=the whole of a course with the product's own functions:
    where the condition was recorded again after the notice's day, the
    worker proposes the next notice once, as the Inspection agent; the
    course then waits for a person with nothing sent to it and proposes
    nothing more; after a manager's approval, which makes the letter
    that was proposed, it waits for the new notice's day; and it ends
    when the violation is closed (criterion 8; the spec's decisions 5, 8
    and 9);
    fails_when=with the real activities, a wait of one second and a
    clock at noon of UTC on 2025-03-20, the course's first look does not
    give `seen_again`, or the activity `propose_violation_notice` does
    not leave exactly one pending proposal of `make_violation_notice` by
    the Inspection agent, dated 2025-03-20, to put right by 2025-04-03,
    fourteen days as notice 1 gave, with the digest of the letter as it
    would be made; a look after it gives another code than
    `notice_waits` while the proposal waits; the history holds a second
    proposing after three such looks, or a second proposal is there; a
    notice is made before a person approves; after a manager's approval
    notice 2 is not the letter of that draft, or the next looks do not
    give `before_day`; or the course does not complete with `closed`
    once the violation is closed;
    no_claim=one worker, one violation, and a clock that stands still;
    the approval and the closing are a manager's and the admin's own
    calls, made in a thread of the test's; no page is drawn here.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        followed = _a_followed_violation(
            "The Whole Of A Course", seen_again=True, agent=True
        )
        violation = followed.violation_id
        company_id = followed.company_id
        manager = _a_manager(followed)
        moment = datetime.datetime(2025, 3, 20, 12, 0, tzinfo=datetime.UTC)
        day, cure_by = datetime.date(2025, 3, 20), datetime.date(2025, 4, 3)

        def the_draft() -> NoticeDraft:
            return notice_draft(Violation.objects.get(pk=violation), day, cure_by)

        def proposed() -> list[tuple[str, dict[str, Any], str]]:
            return [
                (one.status, one.payload, one.proposed_by_agent.name)
                for one in _notices_proposed(violation)
            ]

        def notices() -> list[tuple[int, str, str, str]]:
            return [
                (one.number, str(one.notice_date), str(one.cure_by), one.letter)
                for one in ViolationNotice.objects.filter(
                    violation_id=violation
                ).order_by("number")
            ]

        def approve() -> None:
            (waiting,) = _notices_proposed(violation)
            executed("approve_proposal", {"proposal_id": str(waiting.id)}, manager)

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
                draft = await _in_a_thread(company_id, the_draft)
                assert draft.number == 2

                # 1. A look `seen_again`, and the proposing leaves one
                # proposal. Three looks go by while it waits.
                async def waited_through_three_looks() -> bool:
                    if not await runs(client, violation):
                        return False
                    return len(await _looks_after_the_proposing(client, violation)) >= 3

                await until(
                    waited_through_three_looks, "three looks after the proposing"
                )
                history = await history_of(client, violation)
                steps = steps_of(history)
                assert steps[:3] == ["look", "propose", "wait 1s"]
                assert steps.count("propose") == 1
                after = await _looks_after_the_proposing(client, violation)
                assert set(map(tuple, after)) == {("notice_waits", 1)}
                assert await _in_a_thread(company_id, proposed) == [
                    (
                        "pending",
                        {
                            "violation_id": str(violation),
                            "notice_date": "2025-03-20",
                            "cure_by": "2025-04-03",
                            "letter_sha256": draft.letter_sha256,
                        },
                        AGENT_NAME,
                    )
                ]
                # No notice was made for the agent.
                assert [
                    number for number, *_ in await _in_a_thread(company_id, notices)
                ] == [1]

                # 2. A manager approves: the letter that was proposed is
                # made, and the next looks wait for its day.
                await _in_a_thread(company_id, approve)
                made = await _in_a_thread(company_id, notices)
                assert made[1] == (2, "2025-03-20", "2025-04-03", draft.letter)

                async def waits_for_the_new_day() -> bool:
                    looks = await _looks_after_the_proposing(client, violation)
                    return looks[-2:] == [["before_day", 1], ["before_day", 1]]

                await until(waits_for_the_new_day, "two looks that give before_day")

                # 3. The violation is closed, and the course ends.
                await _in_a_thread(company_id, close_it)
                handle = client.get_workflow_handle(f"violation-{violation}")
                assert await asyncio.wait_for(handle.result(), LIMIT) == "closed"
                history = await history_of(client, violation)
                assert steps_of(history).count("propose") == 1
                looks = await _looks_after_the_proposing(client, violation)
                codes = [look[0] for look in looks]
                waited = codes.index("before_day")
                assert set(codes[:waited]) == {"notice_waits"}
                assert set(codes[waited:-1]) == {"before_day"}
                assert codes[-1] == "closed"
                assert await _in_a_thread(company_id, proposed) == [
                    (
                        "approved",
                        {
                            "violation_id": str(violation),
                            "notice_date": "2025-03-20",
                            "cure_by": "2025-04-03",
                            "letter_sha256": draft.letter_sha256,
                        },
                        AGENT_NAME,
                    )
                ]
                (proposal,) = await _in_a_thread(
                    company_id, lambda: _notices_proposed(violation)
                )
                # A round of starting that comes after the closing says
                # that nothing is followed, before or after the last
                # look's line.
                no_more = "work: violations: following 0"
                assert [line for line in said if line != no_more] == [
                    "work: violations: following 1",
                    f"work: violation {violation}: seen_again",
                    (
                        f"work: violation {violation}: notice 2 proposed for "
                        f"2025-03-20, to put right by 2025-04-03, proposal {proposal.id}"
                    ),
                    f"work: violation {violation}: notice_waits",
                    f"work: violation {violation}: before_day",
                    f"work: violation {violation}: closed",
                ]

        asyncio.run(scene())
        assert not connection.in_atomic_block
        connections.close_all()


def _named(history: Any, name: str) -> list[Any]:
    """Every value a history holds under a name, at any depth."""
    found: list[Any] = []

    def walk(value: Any) -> None:
        if isinstance(value, dict):
            for key, inner in value.items():
                if key == name:
                    found.append(inner)
                walk(inner)
        elif isinstance(value, list):
            for inner in value:
                walk(inner)

    walk(history)
    return found


# The words of a letter that a course's own codes hold too: `notice`,
# as in `notice_waits`, and `seen` and `again`, as in `seen_again`.
THE_CODES_OWN_WORDS = {"notice", "seen", "again"}
# The letters no hexadecimal digit is: an id is written without them.
PAST_F = set("ghijklmnopqrstuvwxyz")


def test_temporal_holds_an_id_codes_and_numbers_and_no_word_of_a_letter(
    django_db_blocker: Any, server: str
) -> None:
    """protects=what Temporal is handed of a violation that is followed:
    its id, codes and numbers of seconds, with the patch's own id beside
    them, and nothing of the letter, the home or a day (criterion 9;
    worker rule 7);
    fails_when=the history of a course that proposed, read from the
    test's server, holds a payload that is not the violation's id, 300,
    3,600, a look's code with its seconds, a code, the patch's marker
    `{"id": "proposes-a-notice", "deprecated": false}` or the search
    attribute's list of that id; holds a memo or a header; is described
    with a memo, or with a search attribute beside `TemporalChangeVersion`
    and the server's own `BuildIds`; or holds, in any text of it or in
    the bytes of any payload, a word of the proposed letter, the
    company's or the association's name, the home's label or street, or
    one of the days of the two notices, as a date or in words;
    no_claim=one course, of one violation, with the product's own
    functions and a clock that stands still; a word of the letter that a
    course's own codes hold too, `notice`, `seen` and `again`, is not
    searched for, and no word shorter than four letters is. What a
    function raises and what it returns that is no code are held by the
    tests with scripted functions.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        followed = _a_followed_violation("A Quiet Corner", seen_again=True, agent=True)
        violation = followed.violation_id
        company_id = followed.company_id
        moment = datetime.datetime(2025, 3, 20, 12, 0, tzinfo=datetime.UTC)
        day, cure_by = datetime.date(2025, 3, 20), datetime.date(2025, 4, 3)

        def the_letter() -> str:
            return notice_draft(
                Violation.objects.get(pk=violation), day, cure_by
            ).letter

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
                letter = await _in_a_thread(company_id, the_letter)

                async def waits() -> bool:
                    if not await runs(client, violation):
                        return False
                    return len(await _looks_after_the_proposing(client, violation)) >= 1

                await until(waits, "a look after the proposing")
                handle = client.get_workflow_handle(f"violation-{violation}")
                described = await handle.describe()
                assert set(described.search_attributes) <= {
                    "TemporalChangeVersion",
                    "BuildIds",
                }
                assert described.search_attributes["TemporalChangeVersion"] == [
                    "proposes-a-notice"
                ]
                assert await described.memo() == {}
                await _in_a_thread(company_id, close_it)
                assert await asyncio.wait_for(handle.result(), LIMIT) == "closed"
                history = await history_of(client, violation)
                # A sentence of the worker's own words with the test's
                # day: the ids in a line, which alone change from run to
                # run, hold no word of it.
                assert any("notice 2 proposed for 2025-03-20" in line for line in said)

            # Every payload, by what its bytes decode to.
            allowed: list[Any] = [
                str(violation),
                300,
                3_600,
                ["seen_again", 1],
                "proposed",
                ["notice_waits", 1],
                ["closed", 1],
                "closed",
                {"id": "proposes-a-notice", "deprecated": False},
                ["proposes-a-notice"],
            ]
            held = payloads_of(history)
            assert all(payload in allowed for payload in held), held
            for needed in allowed:
                assert needed in held, needed
            began = history["events"][0]["workflowExecutionStartedEventAttributes"]
            assert payloads_of(began["input"]) == [str(violation), 300, 3_600]
            # No memo and no header, anywhere.
            assert [memo for memo in _named(history, "memo") if memo] == []
            assert [header for header in _named(history, "header") if header] == []
            # One search attribute, the SDK's own for a patch.
            (upsert,) = events_of(history, "UPSERT_WORKFLOW_SEARCH_ATTRIBUTES")
            assert set(upsert["searchAttributes"]["indexedFields"]) == {
                "TemporalChangeVersion"
            }
            assert not began.get("searchAttributes")
            (marker,) = events_of(history, "MARKER_RECORDED")
            assert marker["markerName"] == "core_patch"
            assert set(marker["details"]) == {"patch-data"}

            # No word of the letter, of the home or of a day. The whole
            # history is searched as text, in small letters, each text of
            # it on a line of its own. What changes in it from run to run
            # is a time, a number or an id (`texts_of`): digits, the
            # letters `a` to `f`, hyphens, colons and a point, and in a
            # time `t` and `z`, each between digits or at its end. Three
            # lists of needles follow, and beside each why none of its
            # needles can stand in such a text by chance.
            searched = "\n".join(texts_of(history)).lower()

            # 1. The words of the letter: four characters or more, of
            # letters, apostrophes and hyphens. A run of the letters `a`
            # to `f` alone, as the made-up name of the association ends
            # in, is left out, since an id is written in them. Every
            # other word holds a letter after `f`, which is held below:
            # an id has none, and a time has `t` and `z` alone, with no
            # letter beside either. So none stands in a time, a number
            # or an id.
            words = {
                word.lower()
                for word in re.findall(r"[A-Za-z][A-Za-z'-]{3,}", letter)
                if not set(word.lower()) <= set("abcdef")
            } - THE_CODES_OWN_WORDS
            assert {"quiet", "corner", "made-up", "weeds", "landscaping"} <= words
            assert len(words) > 40
            for word in sorted(words):
                assert set(word) & PAST_F, word
                assert word not in searched, word

            # 2. What the letter says of the home and of its two days in
            # words. Each holds a letter that neither an id nor a time
            # holds, one after `f` that is not `t` or `z`, which is held
            # below: the `k` of the home's label, which the label was
            # given for this, and `m`, `p` or `r` in each of the others.
            # So none stands in a time, a number or an id.
            for of_the_letter in (
                HOME_LABEL,
                HOME_STREET,
                "Springfield",
                "March 20, 2025",
                "April 3, 2025",
            ):
                assert of_the_letter in letter
                assert set(of_the_letter.lower()) & (PAST_F - set("tz")), of_the_letter
                assert of_the_letter.lower() not in searched, of_the_letter

            # 3. The days of the rounds and of the two notices, as dates,
            # and one in words. A date is four digits, a hyphen, two
            # digits, a hyphen and two digits. An id has no group of two
            # between two hyphens: its groups are of eight, four, four,
            # four and twelve. A number has no hyphen. A time holds one
            # date, the day the test runs, which is none of these days
            # of 2025; so a date of these stands in a history only where
            # it was written there. The day in words holds `february`.
            for a_day in (
                FIRST_NOTICE_DATE,
                FIRST_CURE_BY,
                FIRST_ROUND,
                SECOND_ROUND,
                "2025-03-20",
                "2025-04-03",
            ):
                assert re.fullmatch(r"2025-\d\d-\d\d", a_day), a_day
                assert a_day not in searched, a_day
            assert "february 28, 2025" not in searched
            # The check sees what it looks for.
            assert str(violation) in searched and "seen_again" in searched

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
            # The piece's lines are chosen by the word `violation`, here
            # and for the second worker below. What changes in a
            # worker's line from run to run is an id of the company or
            # of the violation and a count of passes: hexadecimal digits,
            # hyphens and digits, which hold no `v`, `i`, `o`, `l`, `t`
            # or `n`.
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


# --- The round of repairs: no session of the database is held ------------------------


def _in_one_thread[T](asked: Callable[[], T]) -> T:
    """What `asked` gives in a new thread, which has no connection of
    its own until it asks the database, as the one thread of the courses'
    executor and the thread of a reading have none."""
    with ThreadPoolExecutor(max_workers=1) as one_thread:
        return one_thread.submit(asked).result(LIMIT)


def test_the_courses_thread_holds_no_session_between_two_looks(
    django_db_blocker: Any,
) -> None:
    """protects=the one thread of the courses holds no session of the
    database from one look to the next, for up to a day: with the
    product's own look, proposing and closing of the old connections,
    the thread's connection is closed when each activity returns (the
    round of repairs of S3, C2);
    fails_when=in one thread, with the real functions and a committed
    company, the thread still holds an open connection after
    `look_at_violation` has returned `seen_again`, after
    `propose_violation_notice` has proposed, after a look that then gave
    `notice_waits`, or after a look whose function raised once it had
    asked the database and so was lost; or one of the four returns
    anything else;
    no_claim=the activities are called as the plain functions they are,
    in a thread of the test's own, with no server; the clock stands
    still at noon of UTC on 2025-03-20, and every wait is one second, as
    with `--look-every 1`.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        followed = _a_followed_violation(
            "No Session Is Held", seen_again=True, agent=True
        )
        violation = str(followed.violation_id)
        moment = datetime.datetime(2025, 3, 20, 12, 0, tzinfo=datetime.UTC)
        lines: list[str] = []
        work = Work(
            followed.company_id,
            ("close",),
            stand_in=True,
            write=lines.append,
            utc_now=lambda: moment,
        )

        def looks_and_fails(company_id: UUID, handed: object, today: Any) -> Any:
            assert follow.look(company_id, handed, today).code == "notice_waits"
            raise RuntimeError("the look failed once it had asked")

        said = Said()
        look = look_activity(work, said, look_every=1)
        propose = propose_activity(work, said, look_every=1)
        fails = look_activity(work, said, looks_and_fails, 1)

        def in_the_thread() -> list[tuple[Any, bool]]:
            assert connection.connection is None
            seen: list[tuple[Any, bool]] = []
            for call in (look, propose, look, fails):
                answer = call(violation)
                seen.append((answer, connection.connection is None))
            return seen

        assert _in_one_thread(in_the_thread) == [
            (["seen_again", 1], True),
            ("proposed", True),
            (["notice_waits", 1], True),
            (["lost", 1], True),
        ]
        assert lines[0] == f"work: violation {violation}: seen_again"
        assert lines[-1] == (
            f"work: violation {violation}: lost: RuntimeError: the look failed "
            "once it had asked"
        )
        assert not connection.in_atomic_block
        connections.close_all()


def test_the_reading_of_the_violations_to_follow_leaves_its_thread_no_session(
    django_db_blocker: Any,
) -> None:
    """protects=the violations to follow are read in a thread whose
    connection is closed after the reading, whatever came of it: a
    worker that reads every ten minutes holds no session of the database
    between two rounds of starting (the round of repairs of S3, B7; the
    spec's "The worker");
    fails_when=after the follower's reading in a thread, with the
    product's own `to_follow` and a committed company, that thread still
    holds an open connection: where the reading gave the company's one
    violation, or where the function that reads raised once it had asked
    the database; or the reading gives anything but that violation, or
    keeps what was raised;
    no_claim=the thread is the test's own, where the follower's is one
    the event loop hands it; no server is started and no follower begun.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        followed = _a_followed_violation(
            "A Reading Leaves Nothing", seen_again=False, agent=False
        )
        lines: list[str] = []
        work = Work(followed.company_id, ("close",), stand_in=True, write=lines.append)

        def asks_and_fails(company_id: UUID) -> list[UUID]:
            assert follow.to_follow(company_id) == [followed.violation_id]
            raise RuntimeError("the reading failed once it had asked")

        reads = Follower(work=work)
        fails = Follower(work=work, to_follow=asks_and_fails)

        def in_the_thread() -> tuple[list[UUID], bool, str, bool]:
            assert connection.connection is None
            given = reads._read()
            closed = connection.connection is None
            raised = ""
            try:
                fails._read()
            except RuntimeError as error:
                raised = str(error)
            return given, closed, raised, connection.connection is None

        assert _in_one_thread(in_the_thread) == (
            [followed.violation_id],
            True,
            "the reading failed once it had asked",
            True,
        )
        assert not connection.in_atomic_block
        connections.close_all()
