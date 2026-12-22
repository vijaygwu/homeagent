"""What the agent found for an architectural request, handed to the action
layer as the system (docs/specs/m4-8-architectural-request-agent.md, "The
reading's path").

The agent proposes a day under its own name. That a request was read, and
that a company has the agent, are recorded by the system: this module builds
the system actor for those two calls and for no other
(`SYSTEM_ACTOR_FILES` of actions/tests/test_permissions.py).
"""

from typing import Any
from uuid import UUID

from actions.actor import Actor
from actions.execute import CommandOutcome, execute


def log_reading(company_id: UUID, payload: dict[str, Any]) -> CommandOutcome:
    """Record what the agent made of a request, for its runner and for the
    request that is read by the stand-in as it arrives."""
    return execute(
        "log_architectural_reading",
        payload,
        f"architectural-reading:{payload['request_id']}",
        Actor.system(company_id),
    )


def create_the_agent(company_id: UUID, name: str) -> CommandOutcome:
    """Create the agent of a company, for its runner. It is done once for a
    company, so its key is the same each time."""
    return execute(
        "create_agent",
        {"name": name},
        "architectural-request-agent:create_agent",
        Actor.system(company_id),
    )
