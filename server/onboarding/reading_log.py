"""What the onboarding agent made of an association's documents, handed to
the action layer as the system (docs/specs/m5-1-association-onboarding.md,
"Tables and commands").

The agent proposes rules under its own name. That a request was answered, and
that a company has the agent, are recorded by the system: this module builds
the system actor for those two calls and for no other
(`SYSTEM_ACTOR_FILES` of actions/tests/test_permissions.py).
"""

from typing import Any
from uuid import UUID

from actions.actor import Actor
from actions.execute import CommandOutcome, execute


def log_reading(company_id: UUID, payload: dict[str, Any]) -> CommandOutcome:
    """Record what became of a request, for the runner and for the request
    that is answered by the stand-in as it is made."""
    return execute(
        "log_sheet_reading",
        payload,
        f"sheet-reading:{payload['request_id']}",
        Actor.system(company_id),
    )


def create_the_agent(company_id: UUID, name: str) -> CommandOutcome:
    """Create the agent of a company, for its runner. It is done once for a
    company, so its key is the same each time."""
    return execute(
        "create_agent",
        {"name": name},
        "onboarding-agent:create_agent",
        Actor.system(company_id),
    )
