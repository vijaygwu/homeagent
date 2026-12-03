"""What speaks to Temporal for the work that starts by itself
(docs/specs/s2-work-on-temporal.md, "The schedule, the pass and the
worker"): the activity that is a pass's step, the worker that carries
passes out, the schedule that starts them, and what a worker ends as it
starts and as it stops.

A worker serves one company. Its task queue is the process's own, so a
pass is carried out by the worker it was started for and by no other. A
worker that starts ends the schedule and the open pass an earlier worker
of its company left, and makes the schedule anew for its own queue; a
worker that is told to stop ends its own pass and, where the schedule
still names its queue, the schedule.

For a pass Temporal is handed the names of the agents, a code for each
step and the number of a timeout, and nothing else. A command's lines and
an error's text go to the worker's output alone, and the activity raises
nothing: an exception that left it would be written into the history with
its text and its traceback.

A worker that runs on a schedule also follows its company's violations
(docs/specs/s3-a-violation-followed.md): its follower, of
`agents/follow_temporal.py`, begins once the schedule is made and is
ended where the passes' worker has been shut down, before the worker's
last line. A violation's course stands on a queue of the company's and
not of this process, is handed the violation's id alone, and is ended by
no worker: what a worker ends as it starts and as it stops are passes,
and never a course.

`manage.py work` imports this module only once it has refused a hosted
copy: the app, and a hosted copy, import nothing of `temporalio`.
"""

import asyncio
import contextlib
import secrets
from collections.abc import Awaitable, Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import timedelta
from types import TracebackType
from typing import Any, Self

from django.core.management.base import CommandError
from temporalio import activity
from temporalio.client import (
    Client,
    Schedule,
    ScheduleActionExecutionStartWorkflow,
    ScheduleActionStartWorkflow,
    ScheduleAlreadyRunningError,
    ScheduleDescription,
    ScheduleHandle,
    ScheduleIntervalSpec,
    ScheduleOverlapPolicy,
    SchedulePolicy,
    ScheduleSpec,
    WorkflowFailureError,
)
from temporalio.service import RPCError, RPCStatusCode
from temporalio.worker import Worker

from agents.follow_temporal import (
    COURSES_WORKER_NOT_STARTED,
    NOT_FOLLOWING,
    Follower,
    Kept,
    raised_as_text,
)
from agents.work import ENDINGS, TROUBLE, Work, call_agent
from agents.work_pass import (
    ACTIVITY,
    ACTIVITY_TIMEOUT,
    LOST,
    PASS_TIMEOUT,
    WORKFLOW,
    AgentsPass,
)

# The ten codes an activity can return: the nine of a step, and `lost`.
CODES: frozenset[str] = frozenset({*ENDINGS, LOST})
# The one reason every terminate of this piece gives.
ENDED_BY_A_WORKER = "work: ended by a worker"
# A time of the schedule that was missed by more than this is not made up.
CATCH_UP = timedelta(minutes=1)

NO_ANSWER = "work: Temporal gives no answer"
STOPPING = "work: Temporal gives no answer: stopping"
SAME_MOMENT = "work: another worker of this company was started at the same moment"
NO_RESULT = "work: the pass ended with no result"


def schedule_id_of(company_id: object) -> str:
    """The id of a company's one schedule, in the namespace `default`."""
    return f"work-{company_id}"


def pass_id_of(company_id: object) -> str:
    """The workflow id of a company's scheduled passes, to which the
    server adds the time of each."""
    return f"work-{company_id}-pass"


def new_task_queue(company_id: object) -> str:
    """A task queue of a worker process's own: the company's id and
    twelve hex digits the process draws as it starts."""
    return f"work-{company_id}-{secrets.token_hex(6)}"


def once_id_of(company_id: object, task_queue: str) -> str:
    """The workflow id of the one pass made with `--once`: the company's
    id and the twelve digits of its process's queue."""
    return f"work-{company_id}-once-{task_queue[-12:]}"


class _Lost:
    """A block in which a step's function is called. Whatever the function
    lets through goes no further and is kept: a `SystemExit`, a
    `KeyboardInterrupt` and a fault of the worker's own code among it.
    Nothing but a code leaves an activity."""

    def __init__(self) -> None:
        self.raised: BaseException | None = None

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        raised: BaseException | None,
        trace: TracebackType | None,
    ) -> bool:
        self.raised = raised
        return True


def step_activity(
    work: Work,
    passes: set[str],
    step: Callable[[Work, str], str] = call_agent,
) -> Callable[[str], str]:
    """The activity `call_agent` of one worker: a plain function and no
    coroutine, which the worker runs in the one thread of its executor,
    and into which nothing is thrown while it runs. It calls the step's
    function with the worker's own state and returns a code of `ENDINGS`
    or `lost`, and nothing else, whatever the function returned or
    raised: what an activity returns is written into the pass's history.
    It counts the pass it was told the run of."""

    @activity.defn(name=ACTIVITY, no_thread_cancel_exception=True)
    def call_agent_activity(name: str) -> str:
        returned: object = None
        lost = _Lost()
        with lost:
            run_id = activity.info().workflow_run_id
            if run_id is not None:
                passes.add(run_id)
            returned = step(work, name)
        if lost.raised is not None:
            # The line goes to the worker's output. Should that fail too,
            # the activity still raises nothing.
            with contextlib.suppress(Exception):
                work.say(
                    f"work: {name}: lost: {type(lost.raised).__name__}: {lost.raised}"
                )
            return LOST
        if isinstance(returned, str) and returned in CODES:
            return returned
        # Not a code: what the function returned goes no further, and is
        # not printed either.
        with contextlib.suppress(Exception):
            work.say(f"work: {name}: lost: the step returned no code")
        return LOST

    return call_agent_activity


def _not_found(error: RPCError) -> bool:
    return error.status == RPCStatusCode.NOT_FOUND


async def _described(handle: ScheduleHandle) -> ScheduleDescription | None:
    """A schedule's description, or None where no such schedule is there."""
    try:
        return await handle.describe()
    except RPCError as error:
        if _not_found(error):
            return None
        raise


async def _paused(handle: ScheduleHandle) -> bool:
    """Pause a schedule, so that it starts no other pass. False where no
    such schedule is there."""
    try:
        await handle.pause()
    except RPCError as error:
        if _not_found(error):
            return False
        raise
    return True


async def _deleted(handle: ScheduleHandle) -> None:
    """Delete a schedule. One that is not there is no error."""
    try:
        await handle.delete()
    except RPCError as error:
        if not _not_found(error):
            raise


async def _terminated(client: Client, workflow_id: str, run_id: str | None) -> None:
    """Terminate one run of a workflow, with the one reason. A run that
    has ended by the time it is terminated is no error."""
    try:
        await client.get_workflow_handle(workflow_id, run_id=run_id).terminate(
            reason=ENDED_BY_A_WORKER
        )
    except RPCError as error:
        if not _not_found(error):
            raise


async def _ended_passes_of(client: Client, description: ScheduleDescription) -> None:
    """Terminate each pass a schedule's description names as running,
    which lags behind nothing."""
    for action in description.info.running_actions:
        if isinstance(action, ScheduleActionExecutionStartWorkflow):
            await _terminated(client, action.workflow_id, action.first_execution_run_id)


def _queue_of(description: ScheduleDescription) -> str | None:
    """The task queue a schedule's action starts its passes on."""
    action = description.schedule.action
    if isinstance(action, ScheduleActionStartWorkflow):
        return action.task_queue
    return None


@dataclass
class Carrier:
    """One worker process's dealings with Temporal: it connects, ends
    what an earlier worker of its company left, starts its worker, makes
    the schedule or one pass, has its follower begin where it has one,
    and at the sign to stop ends what is its own, which no course of a
    violation is.

    The sign to stop, the wait between two askings of Temporal, what
    connects, what builds the SDK's worker, the activities' timeout and
    the step's function are handed in, for the tests."""

    work: Work
    address: str
    # Seconds from the start of one pass to the start of the next; None
    # with `--once`, which makes one pass and no schedule.
    interval: int | None
    stop: asyncio.Event
    wait: Callable[[float], Awaitable[Any]] = asyncio.sleep
    connect: Callable[[str], Awaitable[Client]] = Client.connect
    new_worker: Callable[..., Worker] = Worker
    activity_timeout: float = ACTIVITY_TIMEOUT
    step: Callable[[Work, str], str] = call_agent
    task_queue: str = ""
    # The runs of the passes of which this worker carried out a step.
    passes: set[str] = field(default_factory=set)
    # What follows the company's violations beside the passes
    # (docs/specs/s3-a-violation-followed.md, "The worker"); None with
    # `--once`. A worker with no follower is in every line what it was.
    follower: Follower | None = None

    def __post_init__(self) -> None:
        if not self.task_queue:
            self.task_queue = new_task_queue(self.work.company_id)

    @property
    def schedule_id(self) -> str:
        return schedule_id_of(self.work.company_id)

    @property
    def pass_id(self) -> str:
        return pass_id_of(self.work.company_id)

    @property
    def once_id(self) -> str:
        return once_id_of(self.work.company_id, self.task_queue)

    def arguments(self) -> list[Any]:
        """What a pass is started with, and all Temporal is handed: the
        names of the agents this worker runs, in the table's order, and
        the number of the activities' timeout."""
        return [list(self.work.agents), self.activity_timeout]

    def schedule(self) -> Schedule:
        """The company's schedule, for this worker's own task queue: one
        interval, no pass while one runs, and a missed time made up only
        within a minute."""
        if self.interval is None:
            raise RuntimeError("a worker that makes one pass makes no schedule")
        return Schedule(
            action=ScheduleActionStartWorkflow(
                AgentsPass.run,
                args=self.arguments(),
                id=self.pass_id,
                task_queue=self.task_queue,
                execution_timeout=timedelta(seconds=PASS_TIMEOUT),
            ),
            spec=ScheduleSpec(
                intervals=[ScheduleIntervalSpec(every=timedelta(seconds=self.interval))]
            ),
            policy=SchedulePolicy(
                overlap=ScheduleOverlapPolicy.SKIP, catchup_window=CATCH_UP
            ),
        )

    # --- The whole of it ----------------------------------------------------------

    async def run(self) -> None:
        """Carry passes out until told to stop, or one pass with
        `--once`. Returns where the worker ended well, and raises
        `CommandError` with one line where it did not."""
        client = await self._connected()
        if client is None:
            # Told to stop before Temporal gave an answer: nothing is its own.
            self._says_it_stopped()
            return
        if self.interval is not None:
            try:
                await self.end_what_was_left(client)
            except RPCError:
                # The worker's last line, as at every other end.
                self._says_it_stopped()
                raise CommandError(STOPPING) from None
        executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="work-step")
        try:
            worker = self.new_worker(
                client,
                task_queue=self.task_queue,
                workflows=[AgentsPass],
                activities=[step_activity(self.work, self.passes, self.step)],
                activity_executor=executor,
                # A second step is not taken while a command runs.
                max_concurrent_activities=1,
            )
            running = asyncio.ensure_future(worker.run())
            try:
                if self.interval is None:
                    await self._one_pass(client, worker, running)
                else:
                    await self._scheduled_passes(client, worker, running)
            finally:
                # However the passes ended, by a fault of this code among
                # it, the SDK's worker is shut down and not left to be
                # cancelled with the event loop: a second shutdown of a
                # worker that has ended is nothing. So is the follower's
                # worker, whose second end is nothing either.
                try:
                    await self._shut_down(worker, running)
                finally:
                    await self._end_following()
        finally:
            # The command in hand is finished, whatever else went wrong.
            executor.shutdown(wait=True)

    async def _connected(self) -> Client | None:
        """A client of the server at the worker's address. While the
        server gives no answer it is asked again every `--interval`
        seconds, and the worker says so once; with `--once` no answer is
        a refusal. None where the worker was told to stop meanwhile."""
        said = False
        while not self.stop.is_set():
            try:
                return await self.connect(self.address)
            except (RuntimeError, OSError, RPCError):
                if self.interval is None:
                    raise CommandError(
                        f"{NO_ANSWER} at {self.address}: run make work-server"
                    ) from None
                seconds = self.interval
            if not said:
                said = True
                self.work.say(NO_ANSWER)
            await self._waited(seconds)
        return None

    async def _waited(self, seconds: float) -> None:
        """Wait so many seconds, or until the sign to stop is given."""
        wait = asyncio.ensure_future(self.wait(seconds))
        stopped = asyncio.ensure_future(self.stop.wait())
        await asyncio.wait({wait, stopped}, return_when=asyncio.FIRST_COMPLETED)
        for pending in (wait, stopped):
            pending.cancel()

    # --- What an earlier worker left ----------------------------------------------

    async def end_what_was_left(self, client: Client) -> None:
        """End what an earlier worker of this company left: its schedule,
        with each pass the schedule's description names as running, and
        every scheduled pass of the company that a schedule deleted
        earlier left running. A schedule that is not there, and a pass
        that has ended by the time it is terminated, are no errors."""
        handle = client.get_schedule_handle(self.schedule_id)
        if await _paused(handle):
            description = await _described(handle)
            if description is not None:
                await _ended_passes_of(client, description)
            await _deleted(handle)
        scheduled = f"{self.pass_id}-"
        async for execution in client.list_workflows(
            f"WorkflowType = '{WORKFLOW}' AND ExecutionStatus = 'Running'"
        ):
            if execution.id.startswith(scheduled):
                await _terminated(client, execution.id, execution.run_id)

    # --- Passes by the schedule ---------------------------------------------------

    async def _scheduled_passes(
        self, client: Client, worker: Worker, running: "asyncio.Future[None]"
    ) -> None:
        """Make the schedule, carry its passes out until told to stop, and
        then end the schedule and the open pass, where they are still
        this worker's."""
        try:
            await client.create_schedule(self.schedule_id, self.schedule())
        except ScheduleAlreadyRunningError:
            await self._shut_down(worker, running)
            self._says_it_stopped()
            raise CommandError(SAME_MOMENT) from None
        except RPCError:
            await self._shut_down(worker, running)
            self._says_it_stopped()
            raise CommandError(STOPPING) from None

        # Once the schedule is made, the company's violations are
        # followed. A follower that cannot begin has ended what it
        # started, and ends the worker: the schedule is left for the next
        # worker. What was raised is said, with its class and its text,
        # on the worker's output alone, before the worker's last line,
        # and the worker ends with the line of what happened, which is
        # not that Temporal gave no answer.
        if self.follower is not None:
            began = Kept()
            with began:
                await self.follower.begin(client)
            if began.raised is not None:
                await self._shut_down(worker, running)
                with contextlib.suppress(Exception):
                    self.work.say(
                        f"{COURSES_WORKER_NOT_STARTED}: {raised_as_text(began.raised)}"
                    )
                self._says_it_stopped()
                raise CommandError(NOT_FOLLOWING)

        stopped = asyncio.ensure_future(self.stop.wait())
        either: set[asyncio.Future[Any]] = {running, stopped}
        await asyncio.wait(either, return_when=asyncio.FIRST_COMPLETED)
        if not stopped.done():
            # The worker's run() ended by itself, which it does only where
            # it raises. It has waited for the command in hand.
            stopped.cancel()
            await self._shut_down(worker, running)
            await self._end_following()
            self._says_it_stopped()
            raise CommandError(STOPPING)

        # Told to stop. The order is the founder's session's of 2026-12-03,
        # in the place of the spec's step 5: the worker is shut down
        # first, so that no step is taken after the sign, and the schedule
        # is read after.
        #
        # 1. The worker asks for no other task from this moment and waits
        # for the command in hand, with no limit of its own. While a
        # command is in hand its pass is open, so the schedule starts no
        # other; and once the worker asks for no task, the open pass
        # cannot reach its next step.
        ran_well = await self._shut_down(worker, running)
        # The courses' worker is shut down with it, which finishes the
        # look in hand and takes no other. It ends no course: a course
        # lasts longer than a worker.
        await self._end_following()
        reached = True
        try:
            # 2. The schedule is read. Where it names this worker's own
            # queue, it is paused, each pass the paused schedule's
            # description names as running is ended, a pass it started
            # between the shutdown and the pause among them, and it is
            # deleted. Where none is there, or it names another queue
            # since another worker took it, both are left alone.
            handle = client.get_schedule_handle(self.schedule_id)
            description = await _described(handle)
            its_own = (
                description is not None and _queue_of(description) == self.task_queue
            )
            if its_own and await _paused(handle):
                paused = await _described(handle)
                if paused is not None:
                    await _ended_passes_of(client, paused)
                await _deleted(handle)
            # 3. Every workflow the list names as running on this worker's
            # own queue. A pass that has ended by then is no error.
            await self._end_own_queue(client)
        except RPCError:
            reached = False
        # 4. The last line.
        self._says_it_stopped()
        if not (reached and ran_well):
            raise CommandError(STOPPING)

    # --- One pass -----------------------------------------------------------------

    async def _one_pass(
        self, client: Client, worker: Worker, running: "asyncio.Future[None]"
    ) -> None:
        """Start one pass on this worker's own queue, with no schedule,
        and wait for its result. Told to stop meanwhile, end that one
        pass. It touches no schedule and no pass of another worker."""
        try:
            handle = await client.start_workflow(
                AgentsPass.run,
                args=self.arguments(),
                id=self.once_id,
                task_queue=self.task_queue,
                execution_timeout=timedelta(seconds=PASS_TIMEOUT),
            )
        except RPCError:
            await self._shut_down(worker, running)
            self._says_it_stopped()
            raise CommandError(STOPPING) from None

        result = asyncio.ensure_future(handle.result())
        stopped = asyncio.ensure_future(self.stop.wait())
        any_of: set[asyncio.Future[Any]] = {result, stopped, running}
        await asyncio.wait(any_of, return_when=asyncio.FIRST_COMPLETED)
        if result.done():
            stopped.cancel()
            await self._shut_down(worker, running)
            self._says_it_stopped()
            try:
                ended = result.result()
            except WorkflowFailureError:
                raise CommandError(NO_RESULT) from None
            except RPCError:
                raise CommandError(STOPPING) from None
            troubled = sum(1 for _, code in ended if code in TROUBLE or code == LOST)
            if troubled:
                raise CommandError(
                    f"work: {troubled} of the {len(ended)} agents met trouble"
                )
            return
        result.cancel()
        if not stopped.done():
            # The worker's run() ended by itself: it raised.
            stopped.cancel()
            await self._shut_down(worker, running)
            self._says_it_stopped()
            raise CommandError(STOPPING)
        # Told to stop: the worker is shut down, which finishes the command
        # in hand and takes no other step, and then the one pass is ended
        # by its id.
        ran_well = await self._shut_down(worker, running)
        reached = True
        try:
            await _terminated(client, handle.id, handle.result_run_id)
        except RPCError:
            reached = False
        self._says_it_stopped()
        if not (reached and ran_well):
            raise CommandError(STOPPING)

    # --- The end ------------------------------------------------------------------

    async def _shut_down(self, worker: Worker, running: "asyncio.Future[None]") -> bool:
        """Shut the SDK's worker down, which asks for no other task and
        waits for the command in hand, with no limit of its own. False
        where its run() raised."""
        await worker.shutdown()
        (ended,) = await asyncio.gather(running, return_exceptions=True)
        return not isinstance(ended, BaseException)

    async def _end_following(self) -> None:
        """End the follower, where this worker has one: its rounds of
        starting and its SDK worker, and no course."""
        if self.follower is not None:
            await self.follower.end()

    async def _end_own_queue(self, client: Client) -> None:
        """Terminate every workflow the server's list names as running on
        this worker's own task queue."""
        async for execution in client.list_workflows(
            f"TaskQueue = '{self.task_queue}' AND ExecutionStatus = 'Running'"
        ):
            await _terminated(client, execution.id, execution.run_id)

    def _says_it_stopped(self) -> None:
        """The worker's last line."""
        self.work.say(f"work: stopped after {len(self.passes)} passes")
