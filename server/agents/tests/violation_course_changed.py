"""A changed copy of a violation's course, for the test that shows that
the replay of a recorded history can fail
(docs/specs/s3-a-violation-followed.md, criterion 10).

Not a test module, and no part of the product. The one workflow here is
registered under the type of the real one, `ViolationCourse`, and is the
course as it is now with the patch's condition taken out: it proposes
after every look that gives `seen_again`, also in a run that passed that
place under the code before. The recorded history of the first stage,
which holds no proposing, does not replay against it.

Like the workflow's own file it imports `temporalio`, the standard
library and, of this project, that file alone, which imports no more.
"""

from datetime import timedelta
from typing import Any

from temporalio import workflow
from temporalio.common import RetryPolicy
from temporalio.exceptions import ActivityError

from agents.violation_course import (
    ENDS,
    LOOK,
    LOOK_ID,
    LOOK_TIMEOUT,
    LOST,
    LOST_WAIT,
    PROPOSE,
    PROPOSE_ID,
    SEEN_AGAIN,
    WORKFLOW,
    looked,
    lost_wait_of,
    timeout_of,
)


@workflow.defn(name=WORKFLOW)
class ProposesWithNoPatch:
    """The course with the proposing added and no patch asked."""

    @workflow.run
    async def run(
        self,
        violation_id: Any,
        timeout: Any = LOOK_TIMEOUT,
        lost_wait: Any = LOST_WAIT,
    ) -> str:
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
            if code == SEEN_AGAIN:
                await self._proposes(violation_id, allowed)
            await workflow.sleep(after_a_lost_look if code == LOST else seconds)

    async def _proposes(self, violation_id: Any, allowed: timedelta) -> object:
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
