"""Three changed copies of the pass, for the tests of the replay
(docs/specs/s2-work-on-temporal.md, "Changing the pass"). Each is
registered under the pass's own name, `AgentsPass`, in the place of the
real workflow, and replayed against a recorded history.

Two change what a replay holds, which activities a workflow calls, by
their type and their id, and in which order: one leaves an agent out and
one exchanges two. The third changes what a replay does not hold, an
activity's argument and its timeout.

Not a test module. Like the real workflow's file it imports `temporalio`
and the standard library alone: the sandbox imports it anew for a run.
"""

from datetime import timedelta
from typing import Any

from temporalio import workflow
from temporalio.common import RetryPolicy
from temporalio.exceptions import ActivityError

NAME = "AgentsPass"
ACTIVITY = "call_agent"


async def _steps(
    names: list[str], seconds: float, argument_of: Any = None
) -> list[list[str]]:
    """The pass's own loop, over the names it is handed."""
    ended: list[list[str]] = []
    for name in names:
        try:
            code = await workflow.execute_activity(
                ACTIVITY,
                name if argument_of is None else argument_of(name),
                activity_id=name,
                start_to_close_timeout=timedelta(seconds=seconds),
                retry_policy=RetryPolicy(maximum_attempts=1),
                result_type=str,
            )
        except ActivityError:
            code = "lost"
        ended.append([name, code])
    return ended


@workflow.defn(name=NAME)
class LeavesAnAgentOut:
    """The pass without its first agent."""

    @workflow.run
    async def run(self, names: list[str], timeout: Any = 7_200) -> list[list[str]]:
        return await _steps(names[1:], 7_200)


@workflow.defn(name=NAME)
class ExchangesTwoAgents:
    """The pass with its first two agents in each other's place."""

    @workflow.run
    async def run(self, names: list[str], timeout: Any = 7_200) -> list[list[str]]:
        return await _steps([names[1], names[0], *names[2:]], 7_200)


@workflow.defn(name=NAME)
class HandsOnAnotherArgumentAndTimeout:
    """The pass with the same steps, each handed another argument and
    given another timeout."""

    @workflow.run
    async def run(self, names: list[str], timeout: Any = 7_200) -> list[list[str]]:
        return await _steps(names, 60, lambda name: f"{name}, changed")
