"""An owner's question and press, and what the assistant read, handed to the
action layer as the system
(docs/specs/m4-3-homeowner-assistant.md, "The commands").

An owner is no actor of a command: the system asks for them, and the
payload names their login, which is the session's and never the request
body's. This is the one module of the app that builds the system actor
(`SYSTEM_ACTOR_FILES` of actions/tests/test_permissions.py).
"""

from typing import Any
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


def ask_for_a_person(login: PortalUser, question_id: UUID) -> CommandOutcome:
    """Send an answered question to the staff, as the signed-in owner. It is
    done once for a question, so its key is the question's."""
    return execute(
        "ask_for_a_person",
        {"portal_user_id": str(login.id), "question_id": str(question_id)},
        f"owner-question:person:{question_id}",
        Actor.system(login.company_id),
    )


def log_reading(company_id: UUID, payload: dict[str, Any]) -> CommandOutcome:
    """Record what the assistant made of a question, for its runner and for
    the request that answers with the stand-in."""
    return execute(
        "log_assistant_reading",
        payload,
        f"assistant-reading:{payload['question_id']}",
        Actor.system(company_id),
    )


def create_the_agent(company_id: UUID, name: str) -> CommandOutcome:
    """Create the assistant's agent of a company, for its runner. It is done
    once for a company, so its key is the same each time."""
    return execute(
        "create_agent",
        {"name": name},
        "homeowner-assistant:create_agent",
        Actor.system(company_id),
    )
