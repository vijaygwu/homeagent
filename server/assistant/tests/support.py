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
from assistant.models import OwnerQuestion
from conftest import ApiClient, executed, run_command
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


# --- The assistant's part ------------------------------------------------------------

POST = "post_assistant_answer"
PERSON = "ask_for_a_person"
READ = "log_assistant_reading"

# The sentence of the fixture's amendment, which stands in the place of the
# second section of the declaration, and that section's own.
QUOTATION = "A home may keep a cat, a dog or a caged bird."
REPLACED_QUOTATION = "A home may keep a cat or a dog, on a leash outdoors."


def section_pick(world: World, **changed: Any) -> dict[str, Any]:
    """The fixture's rule on pets, as it stands."""
    return {
        "kind": "section",
        "document_id": str(world.company.amendment_id),
        "section_number": "2",
        "quotation": QUOTATION,
        **changed,
    }


def balance_pick(owed: str = "$0.00", ahead: str = "$0.00") -> dict[str, Any]:
    """The balance of a home nothing was billed to, unless told otherwise."""
    return {"kind": "figures", "group": "balance", "values": [owed, ahead]}


def answer_payload(question_id: UUID, *picks: dict[str, Any]) -> dict[str, Any]:
    question = OwnerQuestion.objects.get(pk=question_id)
    return {
        "question_id": str(question_id),
        "unit_id": str(question.unit_id),
        "association_id": str(question.association_id),
        "picks": list(picks),
    }


def reading_payload(world: World, question_id: UUID, **changed: Any) -> dict[str, Any]:
    """A reading that found nothing, unless told otherwise."""
    return {
        "question_id": str(question_id),
        "agent_id": str(world.company.agent_id),
        "outcome": "needs_person",
        "disposition": "nothing_picked",
        "codes": ["not_answered"],
        "left_out": [],
        "sections_sent": 1,
        "model": "stand-in",
        "prompt_version": "v1",
        "input_tokens": 0,
        "output_tokens": 0,
        "cache_read_tokens": 0,
        "cache_write_tokens": 0,
        **changed,
    }


def log(world: World, question_id: UUID, **changed: Any) -> CommandOutcome:
    return run_command(
        READ,
        reading_payload(world, question_id, **changed),
        Actor.system(world.company.id),
    )


def posted(world: World, question_id: UUID, *picks: dict[str, Any]) -> UUID:
    """An answer the manager posted, which must be carried out: its id."""
    result = executed(
        POST,
        answer_payload(question_id, *(picks or (section_pick(world),))),
        world.actors["manager"],
    )
    return UUID(result["answer_id"])


def drafted(
    world: World, question_id: UUID, *picks: dict[str, Any], **changed: Any
) -> UUID:
    """An answer the agent proposed, with the reading that names it: the
    proposal's id."""
    proposal_id = world.propose(
        POST, answer_payload(question_id, *(picks or (section_pick(world),)))
    )
    outcome = log(
        world,
        question_id,
        **{
            "outcome": "proposed",
            "disposition": "usable",
            "codes": [],
            "proposal_id": str(proposal_id),
            **changed,
        },
    )
    assert ended(outcome) == ("executed", None), outcome
    return proposal_id


def decide(world: World, command: str, proposal_id: UUID) -> CommandOutcome:
    """The manager approves or rejects a proposal."""
    return run_command(
        command, {"proposal_id": str(proposal_id)}, world.actors["manager"]
    )
