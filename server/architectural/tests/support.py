"""What the tests of architectural requests share: an owner signed in to the
portal, a request sent through the endpoint, and a person's two commands.

Not a test module. Every name and text here is made up.
"""

import datetime
from typing import Any
from uuid import UUID, uuid4

from actions.actor import Actor
from actions.execute import CommandOutcome
from actions.tests.world import World
from architectural.models import ArchitecturalRequest
from assistant.tests.support import (
    MISSING,
    NOT_FOUND,
    UNAUTHORIZED,
    Asker,
    ended,
    new_asker,
    staff_id,
)
from conftest import run_command
from portal.tests.support import read_today
from tenancy.context import set_company

__all__ = [
    "MISSING",
    "NOT_FOUND",
    "UNAUTHORIZED",
    "Asker",
    "ended",
    "new_asker",
    "staff_id",
]

OWN = "/api/portal/architectural-requests"
STAFF = "/api/architectural-requests"
SUBMIT = "submit_architectural_request"
DAY = "record_architectural_decide_by_day"
DECIDE = "decide_architectural_request"

TEXT = "A cedar fence, five feet high, along the back."
REASON = "The fence is higher than the rules allow."
CONDITIONS = "Stain it brown, and keep it one foot from the lot line."
NEEDED = "Say how high the fence is."
CLOSING = "This change needs no approval."

# The five outcomes of a first record, each with the text that goes with it.
FIRST_OUTCOMES = {
    "approved": None,
    "approved_with_conditions": CONDITIONS,
    "denied": REASON,
    "more_information": NEEDED,
    "closed": CLOSING,
}
DECIDED = ("approved", "approved_with_conditions", "denied")


def day(days: int = 0) -> str:
    """A day by the database's date, so many days from today."""
    return read_today().plus(days)


def post_request(
    asker: Asker,
    text: str = TEXT,
    unit_id: UUID | None = None,
    press_id: UUID | None = None,
    follows_id: UUID | None = None,
    kind: str = "fence",
) -> Any:
    """POST a request as the owner's page does, under a press of its own
    unless one is given."""
    return asker.client.post(
        OWN,
        {
            "press_id": str(press_id or uuid4()),
            "unit_id": str(unit_id or asker.unit_id),
            "kind": kind,
            "text": text,
            "follows_id": None if follows_id is None else str(follows_id),
        },
    )


def sent(
    world: World, asker: Asker, text: str = TEXT, follows_id: UUID | None = None
) -> UUID:
    """A request that must be sent: its id. The world's company is left
    set."""
    response = post_request(asker, text, follows_id=follows_id)
    assert response.status_code == 200, response.content
    set_company(world.company.id)
    return UUID(response.json()["id"])


def stored(world: World, asker: Asker, **columns: Any) -> ArchitecturalRequest:
    """A request written through the ORM: a day takes five by the
    command."""
    return ArchitecturalRequest.objects.create(
        **{
            "company_id": world.company.id,
            "portal_user_id": asker.login_id,
            "unit_id": asker.unit_id,
            "association_id": world.company.association_ids[0],
            "kind": "fence",
            "text": TEXT,
            "sent_on": read_today().date,
            **columns,
        }
    )


def decision(
    world: World,
    request_id: UUID,
    outcome: str = "denied",
    replaces_id: UUID | None = None,
    **changed: Any,
) -> dict[str, Any]:
    """A payload whose fields are those of its outcome. A decision rests on
    the first section of the fixture's declaration, which is in force."""
    payload: dict[str, Any] = {
        "request_id": str(request_id),
        "replaces_id": None if replaces_id is None else str(replaces_id),
        "outcome": outcome,
        "decided_by": None,
        "decided_on": None,
        "document_id": None,
        "section_number": None,
        "text": FIRST_OUTCOMES.get(outcome),
    }
    if outcome in DECIDED:
        payload |= {
            "decided_by": "committee",
            "decided_on": day(),
            "document_id": str(world.company.document_id),
            "section_number": "1",
        }
    return payload | changed


def decide(
    world: World,
    request_id: UUID,
    outcome: str = "denied",
    replaces_id: UUID | None = None,
    actor: Actor | None = None,
    **changed: Any,
) -> CommandOutcome:
    return run_command(
        DECIDE,
        decision(world, request_id, outcome, replaces_id, **changed),
        actor or world.actors["manager"],
    )


def decided(
    world: World,
    request_id: UUID,
    outcome: str = "denied",
    replaces_id: UUID | None = None,
    **changed: Any,
) -> UUID:
    """A record that must be carried out: its id."""
    ran = decide(world, request_id, outcome, replaces_id, **changed)
    assert ran.outcome == "executed" and ran.result is not None, ran
    return UUID(ran.result["decision_id"])


def record_day(
    world: World,
    request_id: UUID,
    on: str | datetime.date,
    actor: Actor | None = None,
) -> CommandOutcome:
    return run_command(
        DAY,
        {"request_id": str(request_id), "day": str(on)},
        actor or world.actors["manager"],
    )
