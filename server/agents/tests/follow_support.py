"""Test support for a violation that is followed
(docs/specs/s3-a-violation-followed.md, "Testing Plan"): scripted
functions in the place of the two the activities call and of the one that
gives the violations to follow, a follower of a test's own, and what the
test's server holds of a course.

Not a test module. A test with a server ends every follower it began
before its event loop is closed, by `play_following`, as `play` of
`test_work_temporal.py` ends every worker: a worker that is cancelled
with its loop, and not stopped, can hang the run where a test should
fail. Every id here is drawn for the test, and every moment is one the
test set.
"""

import asyncio
import datetime
import json
import threading
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID, uuid4

from temporalio.client import Client, WorkflowExecutionStatus
from temporalio.service import RPCError, RPCStatusCode
from temporalio.worker import Worker

from agents.follow import ENDS, Look, Proposing
from agents.follow_temporal import Follower, course_id_of, courses_queue_of
from agents.tests.test_work_temporal import payloads_of, play
from agents.tests.violation_course_first import ViolationCourse as FirstStageCourse
from agents.tests.work_support import LIMIT, until
from agents.work import Work

Json = dict[str, Any]

# A moment of a test's clock at which a notice may be proposed and a look
# is not due: noon of UTC on a day of the test's own.
NOON = datetime.datetime(2026, 6, 10, 12, 0, tzinfo=datetime.UTC)
# What a terminate of a test gives as its reason.
ENDED_BY_THE_TEST = "ended by the test"


@dataclass
class Looks:
    """The look's function of a test, in the real one's place. For each
    violation, by the text a course was handed, it holds what its looks
    give, one after another, the last again for every further look: a
    text is a look's code, an exception is raised, and anything else is
    returned as it is. A violation the test scripted nothing for is given
    `every_other`. It keeps each call, and waits where the test holds a
    violation's looks."""

    codes: dict[str, list[Any]] = field(default_factory=dict)
    every_other: Any = "before_day"
    # Each look as it was called: what was handed and the day.
    calls: list[tuple[Any, datetime.date]] = field(default_factory=list)
    # The company each look was called with.
    companies: list[UUID] = field(default_factory=list)
    held: dict[str, threading.Event] = field(default_factory=dict)
    holding: list[str] = field(default_factory=list)
    # The violations a look has given a code that ends a course: the
    # test's reading gives them no longer, as the product's tables give
    # no violation that is closed.
    ended: set[str] = field(default_factory=set)

    def __call__(self, company_id: UUID, handed: object, today: datetime.date) -> Any:
        self.calls.append((handed, today))
        self.companies.append(company_id)
        key = handed if isinstance(handed, str) else repr(handed)
        release = self.held.get(key)
        if release is not None:
            self.holding.append(key)
            assert release.wait(LIMIT), f"the look at {key} was never released"
        script = self.codes.get(key)
        if script is None:
            given = self.every_other
        else:
            given = script.pop(0) if len(script) > 1 else script[0]
        if isinstance(given, BaseException):
            raise given
        if isinstance(given, str):
            if given in ENDS:
                self.ended.add(key)
            return Look(given)
        return given

    def at(self, violation: object) -> int:
        """How many looks were made at a violation."""
        return sum(1 for handed, _ in self.calls if handed == str(violation))


@dataclass
class Proposes:
    """The proposing's function of a test, in the real one's place: what
    each call gives, one after another, the last again for every further
    call, as `Looks` holds a violation's looks, with a text taken as a
    proposing's code with no line. It keeps each call, and waits where
    the test holds it."""

    gives: list[Any] = field(default_factory=lambda: ["proposed"])
    calls: list[tuple[Any, datetime.date]] = field(default_factory=list)
    # Where the test set one, every call waits for it before it gives.
    held: threading.Event | None = None

    def __call__(self, company_id: UUID, handed: object, today: datetime.date) -> Any:
        self.calls.append((handed, today))
        if self.held is not None:
            assert self.held.wait(LIMIT), (
                f"the proposing of {handed} was never released"
            )
        given = self.gives.pop(0) if len(self.gives) > 1 else self.gives[0]
        if isinstance(given, BaseException):
            raise given
        if isinstance(given, str):
            return Proposing(given)
        return given

    def of(self, violation: object) -> int:
        """How many times a violation's notice was asked to be proposed."""
        return sum(1 for handed, _ in self.calls if handed == str(violation))


@dataclass
class Following:
    """One follower of a test: its scripted functions, the violations its
    reading gives, which the test changes as it goes, and what its worker
    printed."""

    follower: Follower
    looks: Looks
    proposes: Proposes
    violations: list[UUID]
    lines: list[str]
    # How many times the violations to follow were read.
    readings: list[UUID] = field(default_factory=list)
    # What the next readings raise, one each, before one gives again.
    reading_raises: list[BaseException] = field(default_factory=list)

    @property
    def company_id(self) -> UUID:
        return self.follower.work.company_id

    @property
    def queue(self) -> str:
        return courses_queue_of(self.company_id)


# Every follower the test in hand built, so that none outlives it.
FOLLOWING: list[Following] = []


def first_stage_worker(client: Client, **handed: Any) -> Worker:
    """What builds the SDK's worker for a follower of the code before the
    change: the first stage's workflow, under the same type name, with
    everything else, the two activities among it, as the follower hands
    it."""
    handed["workflows"] = [FirstStageCourse]
    return Worker(client, **handed)


def following(
    *,
    company_id: UUID | None = None,
    violations: list[UUID] | None = None,
    looks: Looks | None = None,
    proposes: Proposes | None = None,
    look_every: int | None = 1,
    every: float = 0.2,
    clock: Callable[[], datetime.datetime] | None = None,
    first_stage: bool = False,
    **handed_in: Any,
) -> Following:
    """A follower for a company of the test's own, with scripted
    functions in the place of the product's three, a wait of one second
    after every look and a round of starting every fifth of a second,
    unless the test says otherwise. With `first_stage` its SDK worker
    runs the workflow of the code before the change. It is not begun."""
    lines: list[str] = []
    looks = looks or Looks()
    proposes = proposes or Proposes()
    work = Work(
        company_id or uuid4(),
        ("close",),
        stand_in=True,
        write=lines.append,
        close_connections=lambda: None,
        utc_now=clock or (lambda: NOON),
    )
    if first_stage:
        handed_in.setdefault("new_worker", first_stage_worker)
    built = Following(
        follower=Follower(
            work=work,
            look_every=look_every,
            every=every,
            look=looks,
            propose=proposes,
            **handed_in,
        ),
        looks=looks,
        proposes=proposes,
        violations=list(violations or []),
        lines=lines,
    )

    def reads(company: UUID) -> list[UUID]:
        built.readings.append(company)
        if built.reading_raises:
            raise built.reading_raises.pop(0)
        # A violation whose look ended its course is followed no longer:
        # a round after it starts no second course of it.
        return [one for one in built.violations if str(one) not in looks.ended]

    built.follower.to_follow = reads
    FOLLOWING.append(built)
    return built


def play_following(scene: Callable[[], Awaitable[None]]) -> None:
    """Run a test's coroutine as `play` runs one, and before that ends
    every worker, end every follower the test built: its held looks are
    let go, and its end is waited for with a limit."""

    async def whole() -> None:
        try:
            await scene()
        finally:
            built = list(FOLLOWING)
            FOLLOWING.clear()
            for one in built:
                for release in one.looks.held.values():
                    release.set()
                if one.proposes.held is not None:
                    one.proposes.held.set()
            for one in built:
                await asyncio.wait_for(one.follower.end(), LIMIT)

    play(whole)


# --- What the test's server holds of a course ------------------------------------


async def status_of(client: Client, violation: object) -> Any:
    """The status of a violation's course as the server describes it, or
    None where no workflow of that id is there."""
    try:
        described = await client.get_workflow_handle(course_id_of(violation)).describe()
    except RPCError as error:
        if error.status == RPCStatusCode.NOT_FOUND:
            return None
        raise
    return described.status


async def runs(client: Client, violation: object) -> bool:
    """Whether a violation's course runs, as the server describes it."""
    status = await status_of(client, violation)
    return bool(status == WorkflowExecutionStatus.RUNNING)


async def history_of(client: Client, violation: object) -> Json:
    """The history of a violation's course, of its latest run, in the
    JSON form the SDK gives it."""
    history = await client.get_workflow_handle(course_id_of(violation)).fetch_history()
    held: Json = json.loads(history.to_json())
    return held


def texts_of(history: Any) -> list[str]:
    """Everything a history holds, for a search as text: each name, each
    value that is a text, every other value as it is written, and a
    payload's bytes as the JSON they decode to and not as the history's
    own JSON writes them, in base64.

    What of a history changes from one run to the next is a time, a
    number or an id, and nothing else: a time is digits with `T`, `Z`,
    hyphens, colons and a point between them, a number is digits, and an
    id is hexadecimal digits and hyphens, a worker's identity with its
    `@` among them. So a text that holds a letter from `g` to `z` beside
    another letter stands in none of them: a time has no two letters side
    by side, and an id none after `f`. Whoever searches what this gives
    writes beside the needles why each is such a text."""
    found: list[str] = []

    def walk(value: Any) -> None:
        if isinstance(value, dict):
            if set(value) == {"metadata", "data"}:
                found.append(json.dumps(payloads_of(value)))
                return
            for name, inner in value.items():
                found.append(name)
                walk(inner)
        elif isinstance(value, list):
            for inner in value:
                walk(inner)
        elif isinstance(value, str):
            found.append(value)
        elif value is not None:
            found.append(json.dumps(value))

    walk(history)
    return found


def events_of(history: Json, kind: str) -> list[Json]:
    """The attributes of every event of a kind in a history, in order."""
    name = f"EVENT_TYPE_{kind}"
    return [
        next(value for key, value in event.items() if key.endswith("Attributes"))
        for event in history["events"]
        if event["eventType"] == name
    ]


def kinds_of(history: Json) -> list[str]:
    """The kind of every event of a history, in order."""
    return [
        event["eventType"].removeprefix("EVENT_TYPE_") for event in history["events"]
    ]


def steps_of(history: Json) -> list[str]:
    """What a course did, in order, as a history holds it: the id of each
    activity it scheduled, and `wait <seconds>` for each timer."""
    done: list[str] = []
    for event in history["events"]:
        kind = event["eventType"].removeprefix("EVENT_TYPE_")
        if kind == "ACTIVITY_TASK_SCHEDULED":
            done.append(event["activityTaskScheduledEventAttributes"]["activityId"])
        elif kind == "TIMER_STARTED":
            seconds = event["timerStartedEventAttributes"]["startToFireTimeout"]
            done.append(f"wait {seconds}")
    return done


async def looked(found: Following, violation: object, times: int) -> None:
    """Wait, with the limit, until so many looks were made at a
    violation."""

    async def made() -> bool:
        return found.looks.at(violation) >= times

    await until(made, f"{times} looks at {violation}")


async def ended_with(client: Client, violation: object, limit: float = LIMIT) -> Any:
    """The result of a violation's course, waited for with the limit:
    first for a round of starting to have started it, and then for its
    end."""

    async def is_there() -> bool:
        return await status_of(client, violation) is not None

    await until(is_there, f"a course of {violation}")
    handle = client.get_workflow_handle(course_id_of(violation))
    return await asyncio.wait_for(handle.result(), limit)


async def end_course(client: Client, violation: object) -> None:
    """Terminate a violation's course, as a person could in Temporal's
    UI."""
    await client.get_workflow_handle(course_id_of(violation)).terminate(
        reason=ENDED_BY_THE_TEST
    )
