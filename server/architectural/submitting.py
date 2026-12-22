"""An owner's architectural request, handed to the action layer as the
system (docs/specs/m2-3-architectural-requests.md, "The commands").

An owner is no actor of a command: the system sends for them, and the
payload names their login, which is the session's and never the request
body's. This module and `reading_log.py` are the two of the app that build the
system actor (`SYSTEM_ACTOR_FILES` of actions/tests/test_permissions.py).
"""

from typing import Any
from uuid import UUID

from actions.actor import Actor
from actions.execute import CommandOutcome, execute
from portal.models import PortalUser


def submit(login: PortalUser, fields: dict[str, Any], press_id: UUID) -> CommandOutcome:
    """Send a request as the signed-in owner. `press_id` is the page's own,
    made for one press: the same press sent twice sends one."""
    return execute(
        "submit_architectural_request",
        {**fields, "portal_user_id": str(login.id)},
        f"architectural-request:{login.id}:{press_id}",
        Actor.system(login.company_id),
    )
