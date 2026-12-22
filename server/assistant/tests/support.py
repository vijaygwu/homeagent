"""What the tests of owners' questions share: an owner signed in to the
portal, a question asked through the endpoint, and a person's two commands.

Not a test module. Every name and text here is made up.
"""

from dataclasses import dataclass
from typing import Any
from uuid import UUID, uuid4

from actions.actor import Actor
from actions.execute import CommandOutcome
from actions.tests.world import World
from conftest import ApiClient, run_command
from portal.models import PortalUser
from portal.tests.support import Owner, new_owner, signed_up
from tenancy.context import set_company

OWN = "/api/portal/questions"
STAFF = "/api/owner-questions"
ASK = "ask_owner_question"
REPLY = "reply_to_owner_question"
CLOSE = "close_owner_question"

NOT_FOUND = {"detail": "not found"}
UNAUTHORIZED = {"detail": "Unauthorized"}
MISSING = UUID("01960000-0000-7000-8000-00000000dead")
TEXT = "May I paint my front door blue?"


@dataclass(frozen=True)
class Asker:
    """An owner of a home, their login and a client signed in as them."""

    owner: Owner
    login_id: UUID
    client: ApiClient

    @property
    def unit_id(self) -> UUID:
        return self.owner.unit_id


def new_asker(world: World, association_id: UUID | None = None) -> Asker:
    """A new owner of a new home, signed in. The world's company is left
    set."""
    owner = new_owner(world, association_id=association_id)
    client = signed_up(world, owner)
    set_company(world.company.id)
    login = PortalUser.objects.get(person_id=owner.person_id)
    return Asker(owner, login.id, client)


def post_question(
    asker: Asker,
    text: str = TEXT,
    unit_id: UUID | None = None,
    press_id: UUID | None = None,
    csrf: bool = True,
) -> Any:
    """POST a question as the owner's page does, under a press of its own
    unless one is given."""
    return asker.client.post(
        OWN,
        {
            "press_id": str(press_id or uuid4()),
            "unit_id": str(unit_id or asker.unit_id),
            "text": text,
        },
        csrf=csrf,
    )


def asked(world: World, asker: Asker, text: str = TEXT) -> UUID:
    """A question that must be asked: its id. The world's company is left
    set."""
    response = post_question(asker, text)
    assert response.status_code == 200, response.content
    set_company(world.company.id)
    return UUID(response.json()["id"])


def reply(
    actor: Actor, question_id: UUID, text: str = "Yes, any colour."
) -> CommandOutcome:
    return run_command(REPLY, {"question_id": str(question_id), "reply": text}, actor)


def close(actor: Actor, question_id: UUID) -> CommandOutcome:
    return run_command(CLOSE, {"question_id": str(question_id)}, actor)


def staff_id(world: World, role: str) -> UUID:
    """The staff member of that role."""
    found = world.actors[role].id
    assert found is not None
    return found


def ended(outcome: CommandOutcome) -> tuple[str, str | None]:
    return outcome.outcome, outcome.error_code
