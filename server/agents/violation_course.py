"""The course of one violation, from its notice to its closing, as a
Temporal workflow (docs/specs/s3-a-violation-followed.md, "The
workflow").

A course is handed a violation's id and nothing else of it. It loops: it
executes one activity, `look_at_violation`, which asks the product's
tables what holds for the violation on the worker's day and returns a
code and a number of seconds; a code that says nothing is left to follow
ends the course, with that code as its result; otherwise the course
sleeps that number of seconds and looks again. Where a look says that
the condition was seen again after the notice's day to put it right, the
course first executes a second activity, `propose_violation_notice`,
which proposes the next notice as the Inspection agent, for a person to
approve or reject: its result decides nothing, and the next look reads
what became of it. A look that is lost, since its activity failed or
returned what is no look, is made again after an hour, by this loop. The
course decides nothing and holds nothing of the violation: no day, no
home, no word of a letter.

This file imports `temporalio` and the standard library and nothing of
Django or of this project. The workflow's sandbox imports it anew for
every run, and with it `agents/__init__.py`, which holds a docstring
alone. So the codes the course acts on and the longest wait are named
here a second time, and a test holds them to those of `agents/follow.py`.

Changing the course. A course lasts as long as its violation is open,
which can be longer than a worker and than a version of this file, and
the worker that carries it on replays its history against the code it
then has. A replay holds a step to its activity's type and id, and a wait
to being a timer: a step is added only behind `workflow.patched`, with a
recorded history of the code before it and one after it in
`agents/tests/histories/courses/`, and the workflow of the code before
stays as a test's file while a history of it is replayed.

The proposing is such a step. The first stage of this file looked and
waited and proposed nothing (`violation-course-v1.json`, and
`agents/tests/violation_course_first.py`); the proposing was added
behind the patch `proposes-a-notice` (`violation-course-v2.json`). The
patch is asked only where a look gives `seen_again`, and a run keeps the
answer of its first call: a run whose first `seen_again` was answered by
the first stage's code, with the wait after it in its history, meets the
patch's place first in a replay, is answered false, and keeps the first
stage's steps to its end. Every other run proposes: one that started
under this code, and one that began under the first stage and met no
`seen_again` there.
"""

import math
from datetime import timedelta
from typing import Any

from temporalio import workflow
from temporalio.common import RetryPolicy
from temporalio.exceptions import ActivityError

# The workflow's type and its two activities', as Temporal names them,
# and the ids every look and every proposing of a course are executed
# under.
WORKFLOW = "ViolationCourse"
LOOK = "look_at_violation"
LOOK_ID = "look"
PROPOSE = "propose_violation_notice"
PROPOSE_ID = "propose"
# The patch behind which the proposing was added to a course's steps.
PATCH = "proposes-a-notice"

# How long a look may take, in seconds, unless the course is handed
# another number from 1 to `LONGEST_TIMEOUT`.
LOOK_TIMEOUT = 300
LONGEST_TIMEOUT = 3_600
# How long a course waits after a look that was lost, in seconds: an
# hour, unless it is handed another whole number from 1 to `LONGEST_WAIT`.
LOST_WAIT = 3_600
# The longest wait between two looks, in seconds: seven days.
LONGEST_WAIT = 604_800

# The three codes of a look that end a course.
NOT_FOUND = "not_found"
CLOSED = "closed"
NO_NOTICE = "no_notice"
ENDS = (NOT_FOUND, CLOSED, NO_NOTICE)
# The code of a look after which a notice is proposed.
SEEN_AGAIN = "seen_again"
# A look whose activity failed, or whose result is no look; and a
# proposing whose activity failed.
LOST = "lost"


def timeout_of(seconds: object) -> float:
    """The activities' timeout a course was handed, in seconds: a value
    that is not a number from 1 to `LONGEST_TIMEOUT` is read as
    `LOOK_TIMEOUT`."""
    if isinstance(seconds, bool) or not isinstance(seconds, (int, float)):
        return LOOK_TIMEOUT
    if not math.isfinite(seconds) or not 1 <= seconds <= LONGEST_TIMEOUT:
        return LOOK_TIMEOUT
    return seconds


def lost_wait_of(seconds: object) -> int:
    """The wait after a lost look a course was handed, in seconds: a
    value that is not a whole number from 1 to `LONGEST_WAIT` is read as
    `LOST_WAIT`."""
    if isinstance(seconds, bool) or not isinstance(seconds, int):
        return LOST_WAIT
    if not 1 <= seconds <= LONGEST_WAIT:
        return LOST_WAIT
    return seconds


def looked(result: object) -> tuple[str, int]:
    """What a look's activity returned, as its code and its seconds. A
    result that is not a list of a text and a whole number from 1 to
    `LONGEST_WAIT` is the code `lost`, with one second beside it that
    nothing waits."""
    if (
        isinstance(result, list)
        and len(result) == 2
        and isinstance(result[0], str)
        and isinstance(result[1], int)
        and not isinstance(result[1], bool)
        and 1 <= result[1] <= LONGEST_WAIT
    ):
        return result[0], result[1]
    return LOST, 1


@workflow.defn(name=WORKFLOW)
class ViolationCourse:
    """One violation's course: a look, the proposing of a notice where
    the look says that the condition was seen again, a wait, and the look
    again, until a look says that nothing is left to follow."""

    # Each argument is typed `Any` on purpose: the SDK's converter then
    # hands in whatever the course was started with, and the three
    # functions above decide. With a narrower hint a value of another kind
    # fails the workflow's task, which the server tries again without end.
    @workflow.run
    async def run(
        self,
        violation_id: Any,
        timeout: Any = LOOK_TIMEOUT,
        lost_wait: Any = LOST_WAIT,
    ) -> str:
        """Look at the violation and wait, again and again, and return
        the code the course ended with. The id is handed on as it came.
        An activity is tried once and has no heartbeat. Where it times
        out, or fails all the same, which the server or the SDK says and
        no function of the product, the look is `lost`."""
        allowed = timedelta(seconds=timeout_of(timeout))
        after_a_lost_look = lost_wait_of(lost_wait)
        while True:
            try:
                result = await workflow.execute_activity(
                    LOOK,
                    violation_id,
                    activity_id=LOOK_ID,
                    start_to_close_timeout=allowed,
                    retry_policy=RetryPolicy(maximum_attempts=1),
                )
            except ActivityError:
                result = None
            code, seconds = looked(result)
            if code in ENDS:
                return code
            # The step the change added, behind its patch, which is asked
            # nowhere else: a run that passed this place under the code
            # before keeps that code's steps.
            if code == SEEN_AGAIN and workflow.patched(PATCH):
                # The result decides nothing: the next look reads what
                # the proposing left.
                await self._proposes(violation_id, allowed)
            await workflow.sleep(after_a_lost_look if code == LOST else seconds)

    async def _proposes(self, violation_id: Any, allowed: timedelta) -> object:
        """Execute the proposing of the violation's next notice, in the
        same way as a look, and give its code: the activity's own, or
        `lost` where the activity failed all the same."""
        try:
            return await workflow.execute_activity(
                PROPOSE,
                violation_id,
                activity_id=PROPOSE_ID,
                start_to_close_timeout=allowed,
                retry_policy=RetryPolicy(maximum_attempts=1),
            )
        except ActivityError:
            return LOST
