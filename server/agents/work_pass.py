"""The pass of the work that starts by itself, as a Temporal workflow
(docs/specs/s2-work-on-temporal.md, "The schedule, the pass and the
worker").

A pass takes the names of the agents its worker runs and, for each in
turn, executes one activity, `call_agent`, which calls that agent's own
command in the worker's process and returns a code. The pass returns each
name with its code and holds nothing else: no line a command printed, no
text of an error, no figure and no person's name. It reads no clock, draws
no random number and sleeps nowhere: the time between two passes is the
schedule's.

This file imports `temporalio` and the standard library and nothing of
Django or of this project. The workflow's sandbox imports it anew for
every run, and with it `agents/__init__.py`, which holds a docstring
alone. A test holds both.

Changing the pass. A replay holds a step to its activity's type and id
and to nothing else, which is why a step's id is its agent's name: an
agent taken out, put in or exchanged with another fails the replay of
`agents/tests/histories/agents-pass-v1.json`. Whoever changes the steps
guards the change with `workflow.patched` or records a history beside the
first.
"""

import math
from datetime import timedelta
from typing import Any

from temporalio import workflow
from temporalio.common import RetryPolicy
from temporalio.exceptions import ActivityError

# The workflow's type and its one activity's, as Temporal names them.
WORKFLOW = "AgentsPass"
ACTIVITY = "call_agent"

# How long one step, a call of an agent's command, may take: two hours.
ACTIVITY_TIMEOUT = 7_200
# How long a pass may stay open, in seconds: a day. A pass no worker is
# left for ends by itself. Every start of a pass hands it to the server.
PASS_TIMEOUT = 86_400

# The tenth code. A step returns one of the nine of `ENDINGS` of
# `agents/work.py`; the activity returns this one where the step's own
# function failed, and the pass gives it where the activity did, by its
# timeout among them. It rests nobody.
LOST = "lost"


def timeout_of(seconds: object) -> float:
    """The activities' timeout a pass was handed, in seconds: a value that
    is no positive number is taken as `ACTIVITY_TIMEOUT`."""
    if isinstance(seconds, bool) or not isinstance(seconds, (int, float)):
        return ACTIVITY_TIMEOUT
    if not math.isfinite(seconds) or seconds <= 0:
        return ACTIVITY_TIMEOUT
    return seconds


@workflow.defn(name=WORKFLOW)
class AgentsPass:
    """One pass: a step for each agent it was started with, in the order
    handed, one after another."""

    # The timeout is typed `Any` on purpose: the SDK's converter then hands
    # in whatever the pass was started with, and `timeout_of` decides. With
    # a narrower hint a value of another kind fails the workflow's task,
    # which the server tries again until the pass's own timeout.
    @workflow.run
    async def run(
        self, names: list[str], timeout: Any = ACTIVITY_TIMEOUT
    ) -> list[list[str]]:
        """Call the step of each name in turn and return each name with
        the code its step ended with. An activity is tried once and has no
        heartbeat. Where it times out, or fails all the same, which the
        server or the SDK says and no command, its agent's code is `lost`
        and the pass goes on to the next."""
        allowed = timedelta(seconds=timeout_of(timeout))
        ended: list[list[str]] = []
        for name in names:
            try:
                code = await workflow.execute_activity(
                    ACTIVITY,
                    name,
                    activity_id=name,
                    start_to_close_timeout=allowed,
                    retry_policy=RetryPolicy(maximum_attempts=1),
                    result_type=str,
                )
            except ActivityError:
                code = LOST
            ended.append([name, code])
        return ended
