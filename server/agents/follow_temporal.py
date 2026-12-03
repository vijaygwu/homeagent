"""What speaks to Temporal for a violation that is followed
(docs/specs/s3-a-violation-followed.md, "The worker"): the two activities
of a course, what the worker prints of them, and the follower, which
starts a course for each violation to follow and runs the worker that
carries the courses out.

A company's courses have one task queue of the company's, which is not a
process's own: a course lasts longer than a worker, and the next worker
of the company carries it on. Every ten minutes, and when it starts, a
worker asks the product's tables for the violations to follow and starts
a course for each, which starts nothing where one runs. Nothing is kept
about which run. No worker ends a course: a course ends when its
violation is closed.

Temporal is handed a violation's id, codes and numbers of seconds, and
nothing else: no word of a letter, no home, no person's name and no day.
A line of the proposing and an error's text go to the worker's output
alone, and an activity raises nothing: where its function failed, or
returned what is no code, it returns `lost`.

`manage.py work` imports this module only once it has refused a hosted
copy: the app, and a hosted copy, import nothing of `temporalio`.
"""

import asyncio
import contextlib
import datetime
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from types import TracebackType
from typing import Any, Self
from uuid import UUID

from django.db import connection as default_connection
from temporalio import activity
from temporalio.client import Client
from temporalio.common import WorkflowIDConflictPolicy
from temporalio.worker import Worker

from agents import follow
from agents.follow import (
    LEVEL_OFF,
    LONGEST_WAIT,
    LOOK_CODES,
    LOST,
    NO_AGENT,
    NOT_NOW,
    PROPOSING_CODES,
    Look,
    Proposing,
    id_of,
    may_propose,
    seconds_to_wait,
)
from agents.violation_course import (
    LOOK,
    LOOK_TIMEOUT,
    LOST_WAIT,
    PROPOSE,
    WORKFLOW,
    ViolationCourse,
)
from agents.work import Work

# The seconds between two rounds of starting: ten minutes.
ROUND_EVERY = 600

COURSES_WORKER_STOPPED = (
    "work: violations: the courses' worker stopped; no violation is followed "
    "until this worker is started again"
)
# What a worker says where the courses' SDK worker's `run()` raised, with
# the class and the text of what was raised after it, directly before the
# line above.
COURSES_WORKER_RAISED = "work: violations: the courses' worker raised"
# What a worker says where its follower could not begin, with the class
# and the text of what was raised after it, before its last line; and the
# line it then ends with, which holds no text of an error.
COURSES_WORKER_NOT_STARTED = (
    "work: violations: the courses' worker could not be started"
)
NOT_FOLLOWING = f"{COURSES_WORKER_NOT_STARTED}: stopping"


def courses_queue_of(company_id: object) -> str:
    """The task queue of a company's courses: the company's, and no
    process's own."""
    return f"work-{company_id}-violations"


def course_id_of(violation_id: object) -> str:
    """The workflow id of a violation's course."""
    return f"violation-{violation_id}"


def printed_id(handed: object) -> str:
    """What a course was handed, as the worker prints it: the text of an
    id as it came, and `?` for anything else."""
    return handed if isinstance(handed, str) and id_of(handed) is not None else "?"


def _day_of(moment: datetime.datetime) -> datetime.date:
    """The day of UTC of a moment."""
    return moment.astimezone(datetime.UTC).date()


class Kept:
    """A block in which something that may fail is called. What it raised
    goes no further and is kept: an `Exception` alone, so that a cancel
    passes, or, with `whatever`, everything, a `SystemExit` and a
    `KeyboardInterrupt` among it. Nothing but a code leaves an activity."""

    def __init__(self, whatever: bool = False) -> None:
        self.raised: BaseException | None = None
        self._whatever = whatever

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        raised: BaseException | None,
        trace: TracebackType | None,
    ) -> bool:
        if raised is not None and (self._whatever or isinstance(raised, Exception)):
            self.raised = raised
            return True
        return False


@dataclass
class Said:
    """What one worker process printed last of each violation and of the
    violations it follows, so that a line is printed only where it is
    another than the last. It is the process's own memory, kept nowhere
    else. The one thread of the courses' activities writes the first two,
    and the worker's event loop the third."""

    # The last code printed of a violation's look, by the id as printed.
    looks: dict[str, str] = field(default_factory=dict)
    # The last line or code printed of a violation's proposing.
    proposings: dict[str, str] = field(default_factory=dict)
    # The last number printed of the violations that are followed.
    following: int | None = None


def raised_as_text(raised: BaseException) -> str:
    """The class and the text of what was raised, for the worker's output
    alone: Temporal is handed neither."""
    return f"{type(raised).__name__}: {raised}"


def _lost(work: Work, name: str, what: str) -> None:
    """The line of a look or a proposing that was lost, to the worker's
    output. Should that fail too, the activity still raises nothing."""
    with contextlib.suppress(Exception):
        work.say(f"work: violation {name}: lost: {what}")


def _closed_after(work: Work, name: str) -> None:
    """Close the old connections again once an activity's function has
    returned or raised, whatever came of it, so that the one thread of
    the courses holds no session of the database from one look to the
    next. What the closing raises leaves the activity no more than
    anything else does: it is said on the worker's output, and the
    activity returns the code it had."""
    kept = Kept(whatever=True)
    with kept:
        work.close_connections()
    if kept.raised is not None:
        with contextlib.suppress(Exception):
            work.say(
                f"work: violation {name}: its session was not closed: "
                f"{raised_as_text(kept.raised)}"
            )


def look_activity(
    work: Work,
    said: Said,
    look: Callable[[UUID, object, datetime.date], Look] = follow.look,
    look_every: int | None = None,
) -> Callable[[Any], list[Any]]:
    """The activity `look_at_violation` of one worker: a plain function
    and no coroutine, which the worker runs in the one thread of the
    courses' executor, and into which nothing is thrown while it runs.

    It closes the old connections, takes the worker's moment of UTC,
    calls the look with the worker's company and the day of that moment,
    and returns the look's code with the seconds to wait: a code of the
    ten and a whole number from 1 to `LONGEST_WAIT`, and nothing else,
    whatever the function returned or raised. Where it raised, or
    returned what is no look, the activity returns `lost` with 1 beside
    it. The code is printed where it is another than the last this
    process printed for that violation. Once the look has returned or
    raised, the old connections are closed again: the thread holds no
    session of the database until the next look."""

    @activity.defn(name=LOOK, no_thread_cancel_exception=True)
    def look_at_violation(handed: Any) -> list[Any]:
        name = printed_id(handed)
        answer: list[Any] | None = None
        # A `SystemExit` and a fault of the worker's own code among what
        # is kept: an exception that left the activity would be written
        # into the course's history with its text and its traceback.
        kept = Kept(whatever=True)
        with kept:
            work.close_connections()
            now = work.utc_now()
            looked = look(work.company_id, handed, _day_of(now))
            if isinstance(looked, Look) and looked.code in LOOK_CODES:
                seconds = seconds_to_wait(looked.code, looked.cure_by, now, look_every)
                if type(seconds) is int and 1 <= seconds <= LONGEST_WAIT:
                    if said.looks.get(name) != looked.code:
                        work.say(f"work: violation {name}: {looked.code}")
                        said.looks[name] = looked.code
                    answer = [looked.code, seconds]
        _closed_after(work, name)
        if kept.raised is not None:
            _lost(work, name, f"{type(kept.raised).__name__}: {kept.raised}")
            return [LOST, 1]
        if answer is None:
            # Not a look: what the function returned goes no further, and
            # is not printed either.
            _lost(work, name, "the step returned no code")
            return [LOST, 1]
        return answer

    return look_at_violation


def propose_activity(
    work: Work,
    said: Said,
    propose: Callable[[UUID, object, datetime.date], Proposing] = follow.propose_notice,
    look_every: int | None = None,
) -> Callable[[Any], str]:
    """The activity `propose_violation_notice` of one worker, a plain
    function as the look's is.

    It closes the old connections and takes the worker's moment of UTC.
    Outside the hours in which a notice may be proposed it returns
    `not_now` and calls nothing. Otherwise it calls the proposing with
    the worker's company and the day of that moment and returns its code:
    a code of the proposing, `not_now` or `lost`, and nothing else,
    whatever the function returned or raised. The line the proposing
    gave is printed, and where it gave none the code, for `level_off`,
    `no_agent` and `not_now` alone, each where it is another than the
    last this process printed of that violation's proposing. Before it
    returns, the old connections are closed again, as after a look."""

    def says(name: str, text: str) -> None:
        if said.proposings.get(name) != text:
            work.say(f"work: violation {name}: {text}")
            said.proposings[name] = text

    @activity.defn(name=PROPOSE, no_thread_cancel_exception=True)
    def propose_violation_notice(handed: Any) -> str:
        name = printed_id(handed)
        answer: str | None = None
        kept = Kept(whatever=True)
        with kept:
            work.close_connections()
            now = work.utc_now()
            if not may_propose(now, look_every):
                says(name, NOT_NOW)
                answer = NOT_NOW
            else:
                proposing = propose(work.company_id, handed, _day_of(now))
                if (
                    isinstance(proposing, Proposing)
                    and proposing.code in PROPOSING_CODES
                    and (proposing.line is None or isinstance(proposing.line, str))
                ):
                    if proposing.line is not None:
                        says(name, proposing.line)
                    elif proposing.code in (LEVEL_OFF, NO_AGENT):
                        says(name, proposing.code)
                    answer = proposing.code
        _closed_after(work, name)
        if kept.raised is not None:
            _lost(work, name, f"{type(kept.raised).__name__}: {kept.raised}")
            return LOST
        if answer is None:
            _lost(work, name, "the step returned no code")
            return LOST
        return answer

    return propose_violation_notice


@dataclass
class Follower:
    """One worker process's following of its company's violations: the
    SDK worker that carries the courses out, on the company's queue, and
    the rounds of starting.

    What builds the SDK's worker, the function that gives the violations
    to follow, the two functions the activities call and the seconds
    between two rounds are handed in, for the tests."""

    work: Work
    # `--look-every`: every wait of a course this worker makes a look of
    # is that number of seconds, and a notice is proposed at any hour.
    look_every: int | None = None
    # The seconds between two rounds of starting.
    every: float = ROUND_EVERY
    new_worker: Callable[..., Worker] = Worker
    to_follow: Callable[[UUID], list[UUID]] = follow.to_follow
    look: Callable[[UUID, object, datetime.date], Look] = follow.look
    propose: Callable[[UUID, object, datetime.date], Proposing] = follow.propose_notice
    said: Said = field(default_factory=Said)
    _executor: ThreadPoolExecutor | None = None
    _worker: Worker | None = None
    _running: "asyncio.Future[None] | None" = None
    _rounds: "asyncio.Future[None] | None" = None
    _ended: bool = False

    @property
    def task_queue(self) -> str:
        return courses_queue_of(self.work.company_id)

    async def begin(self, client: Client) -> None:
        """Start the SDK worker of the courses, with the workflow, the
        two activities and one thread of its own for them, so that a
        worker makes one look at a time; and the task that makes a round
        of starting at once and then every `every` seconds. Where it
        raises, it has ended what it started."""
        if self._worker is not None:
            raise RuntimeError("a follower begins once")
        executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="work-look")
        try:
            worker = self.new_worker(
                client,
                task_queue=self.task_queue,
                workflows=[ViolationCourse],
                activities=[
                    look_activity(self.work, self.said, self.look, self.look_every),
                    propose_activity(
                        self.work, self.said, self.propose, self.look_every
                    ),
                ],
                activity_executor=executor,
                # A second look is not made while one is in hand.
                max_concurrent_activities=1,
            )
        except BaseException:
            executor.shutdown(wait=True)
            raise
        self._executor = executor
        self._worker = worker
        self._running = asyncio.ensure_future(worker.run())
        self._running.add_done_callback(self._stopped_by_itself)
        self._rounds = asyncio.ensure_future(self._rounds_of_starting(client))

    def _stopped_by_itself(self, running: "asyncio.Future[None]") -> None:
        """Where the SDK worker's `run()` ends before this follower was
        told to end, which it does only where it raises: the follower
        says what was raised, with its class and its text, and then,
        once, that no violation is followed, starts no further course,
        and the passes go on."""
        # Looked at, so that asyncio does not say it never was.
        raised = None if running.cancelled() else running.exception()
        if self._ended:
            return
        if self._rounds is not None:
            self._rounds.cancel()
        with contextlib.suppress(Exception):
            if raised is not None:
                self.work.say(f"{COURSES_WORKER_RAISED}: {raised_as_text(raised)}")
            self.work.say(COURSES_WORKER_STOPPED)

    def _read(self) -> list[UUID]:
        """The violations to follow, read in a thread of its own, whose
        connection is closed after the reading, whatever came of it, as
        the command reads the company's row."""
        try:
            return self.to_follow(self.work.company_id)
        finally:
            default_connection.close()

    async def _round(self, client: Client) -> None:
        """One round of starting: a course for each violation to follow,
        which starts nothing where one runs. Nothing is kept about which
        run, and a course is handed its violation's id and the two
        numbers, with no memo, no search attribute and no timeout of the
        execution."""
        violations = await asyncio.to_thread(self._read)
        for violation_id in violations:
            await client.start_workflow(
                WORKFLOW,
                args=[str(violation_id), LOOK_TIMEOUT, LOST_WAIT],
                id=course_id_of(violation_id),
                task_queue=self.task_queue,
                id_conflict_policy=WorkflowIDConflictPolicy.USE_EXISTING,
            )
        # Said once the courses are started: the first time only where
        # there is one, and then where the number is another.
        number = len(violations)
        if number != (self.said.following or 0):
            self.work.say(f"work: violations: following {number}")
        self.said.following = number

    async def _rounds_of_starting(self, client: Client) -> None:
        """A round at once and then every `every` seconds. Whatever a
        round raises, of the database or of Temporal, is said once until
        a round ends well, and the next round tries again."""
        failed = False
        while True:
            # A cancel passes: it is how the rounds are ended.
            kept = Kept()
            with kept:
                await self._round(client)
            if kept.raised is None:
                failed = False
            elif not failed:
                failed = True
                with contextlib.suppress(Exception):
                    self.work.say(
                        "work: violations: a round of starting failed: "
                        f"{type(kept.raised).__name__}"
                    )
            await asyncio.sleep(self.every)

    async def end(self) -> None:
        """Cancel the rounds of starting and shut the SDK worker down,
        which finishes the look in hand. It ends no course. A second
        call does nothing, and neither does a call of a follower that
        never began."""
        if self._worker is None or self._ended:
            return
        self._ended = True
        if self._rounds is not None:
            self._rounds.cancel()
            await asyncio.gather(self._rounds, return_exceptions=True)
        await self._worker.shutdown()
        if self._running is not None:
            await asyncio.gather(self._running, return_exceptions=True)
        if self._executor is not None:
            self._executor.shutdown(wait=True)
