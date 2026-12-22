"""An owner's question, handed to the action layer as the system
(docs/specs/m4-3-homeowner-assistant.md, "The commands").

An owner is no actor of a command: the system asks for them, and the
payload names their login, which is the session's and never the request
body's. This is the one module of the app that builds the system actor
(`SYSTEM_ACTOR_FILES` of actions/tests/test_permissions.py).
"""

from uuid import UUID

from actions.actor import Actor
from actions.execute import CommandOutcome, execute
from portal.models import PortalUser


def ask(login: PortalUser, unit_id: UUID, text: str, press_id: UUID) -> CommandOutcome:
    """Ask a question as the signed-in owner. `press_id` is the page's own,
    made for one press: the same press sent twice asks once."""
    return execute(
        "ask_owner_question",
        {
            "portal_user_id": str(login.id),
            "unit_id": str(unit_id),
            "text": text,
        },
        f"owner-question:{login.id}:{press_id}",
        Actor.system(login.company_id),
    )
