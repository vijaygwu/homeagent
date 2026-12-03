"""The course of one violation as it was before it proposed: the first
stage of docs/specs/s3-a-violation-followed.md, "The workflow", kept as a
test's own file.

Not a test module, and no part of the product: nothing but the tests
imports it. It is the workflow of `agents/violation_course.py` as the
first stage's commit had it, under the same type name, `ViolationCourse`,
so that a test can run a worker of the code before the change, let a
course pass the change's place under it, and then hand the course to a
worker of the code as it is now. `histories/courses/violation-course-v1.json`
was recorded from this code. It looks and waits and proposes nothing: it
names no patch and executes no second activity.

It stays for as long as a history of it is replayed. Like the workflow's
own file it imports `temporalio` and the standard library alone: a
worker's sandbox imports it anew for every run.
"""

import math
from datetime import timedelta
from typing import Any

from temporalio import workflow
from temporalio.common import RetryPolicy
from temporalio.exceptions import ActivityError

# The workflow's type and its activity's, as Temporal names them, and the
# id every look of a course is executed under.
WORKFLOW = "ViolationCourse"
LOOK = "look_at_violation"
LOOK_ID = "look"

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
# A look whose activity failed, or whose result is no look.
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
    """One violation's course as the first stage had it: a look, a wait,
    and the look again, until a look says that nothing is left to
    follow."""

    @workflow.run
    async def run(
        self,
        violation_id: Any,
        timeout: Any = LOOK_TIMEOUT,
        lost_wait: Any = LOST_WAIT,
    ) -> str:
        """Look at the violation and wait, again and again, and return
        the code the course ended with."""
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
            await workflow.sleep(after_a_lost_look if code == LOST else seconds)
