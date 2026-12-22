"""What the tests of the Homeowner assistant's card and of its runs share: a
desk where an owner's question is asked and read, in each way a reading can
end (docs/specs/m4-3-homeowner-assistant.md, "The Agents page").

A question is asked through the action layer, as the portal's endpoint asks
it, and not through the endpoint itself, which would have the stand-in read
it at once. A reading is logged by the command its runner uses. Only an
answer the assistant posted alone is written as a row: no command carries
one out for an agent before part three, and the table and the record have
their place for it. Not a test module. Every name and text is made up.
"""

from dataclasses import dataclass, field
from typing import Any
from uuid import UUID, uuid4

from actions.tests.world import World
from assistant import asking
from assistant.models import QUESTIONS_A_DAY, AssistantAnswer, AssistantReading
from assistant.tests.support import (
    Asker,
    close,
    decide,
    drafted,
    log,
    new_asker,
    posted,
    reply,
)
from portal.models import PortalUser
from tenancy.context import set_company

KIND = "assistant_reading"
AGENT = "Homeowner assistant"
# The text every question of this desk holds: no run and no record may hold
# a word of it.
QUESTION_TEXT = "May a wombat live in my shed?"
# The words no run and no record may hold: of the question, of the quoted
# section and of its heading, and a figure's text.
NOT_IN_A_STEP = ("wombat", "caged bird", "QUOTATION", "$0.00")


@dataclass(frozen=True)
class Read:
    """A question that was read, and the row the reading is."""

    question_id: UUID
    reading_id: UUID
    proposal_id: UUID | None = None

    @property
    def run_id(self) -> str:
        return f"assistant-reading:{self.reading_id}"


@dataclass
class AssistantDesk:
    world: World
    _askers: list[Asker] = field(default_factory=list)
    _asked: int = 0
    # The login each question was asked under.
    _login: dict[UUID, UUID] = field(default_factory=dict)

    @property
    def asker(self) -> Asker:
        """The owner who asks next: a new one once the last has asked as
        many as a day allows."""
        if self._asked % QUESTIONS_A_DAY == 0:
            self._askers.append(new_asker(self.world))
        return self._askers[-1]

    def question(self, text: str = QUESTION_TEXT) -> UUID:
        """A question nothing has read."""
        asker = self.asker
        login = PortalUser.objects.get(pk=asker.login_id)
        outcome = asking.ask(login, asker.unit_id, text, uuid4())
        assert outcome.outcome == "executed" and outcome.result, outcome
        self._asked += 1
        self._login[UUID(outcome.result["question_id"])] = login.id
        return UUID(outcome.result["question_id"])

    def _read(self, question_id: UUID) -> Read:
        reading = AssistantReading.objects.get(question_id=question_id)
        return Read(question_id, reading.id, reading.proposal_id)

    def stopped(self, **changed: Any) -> Read:
        """A reading that led to no answer: the question needs a person."""
        question_id = self.question()
        outcome = log(self.world, question_id, **changed)
        assert outcome.outcome == "executed", outcome
        return self._read(question_id)

    def drafted(self, *picks: dict[str, Any], **changed: Any) -> Read:
        """An answer the agent proposed, which waits."""
        question_id = self.question()
        drafted(self.world, question_id, *picks, **changed)
        return self._read(question_id)

    def posted_alone(self, **changed: Any) -> Read:
        """An answer the assistant posted with no person between."""
        question_id = self.question()
        answer = AssistantAnswer.objects.create(
            company_id=self.world.company.id,
            question_id=question_id,
            agent_id=self.world.company.agent_id,
            as_of="2026-01-05",
            parts=[
                {
                    "kind": "section",
                    "document_id": str(self.world.company.amendment_id),
                    "title": "QUOTATION",
                    "section_number": "2",
                    "heading": "QUOTATION",
                    "quotation": "QUOTATION",
                }
            ],
        )
        outcome = log(
            self.world,
            question_id,
            **{
                "outcome": "answered",
                "disposition": "usable",
                "codes": [],
                "answer_id": str(answer.id),
                **changed,
            },
        )
        assert outcome.outcome == "executed", outcome
        return self._read(question_id)

    def approve(self, read: Read) -> Read:
        self._decide("approve_proposal", read)
        return read

    def reject(self, read: Read) -> Read:
        self._decide("reject_proposal", read)
        return read

    def _decide(self, command: str, read: Read) -> None:
        assert read.proposal_id is not None
        outcome = decide(self.world, command, read.proposal_id)
        assert outcome.outcome == "executed", outcome

    def post_by_hand(self, read: Read) -> None:
        """A person posts an answer of their own beside the one that
        waits."""
        posted(self.world, read.question_id)

    def reply(self, read: Read) -> None:
        outcome = reply(self.world.actors["manager"], read.question_id)
        assert outcome.outcome == "executed", outcome

    def close(self, read: Read) -> None:
        outcome = close(self.world.actors["accountant"], read.question_id)
        assert outcome.outcome == "executed", outcome

    def ask_for_a_person(self, read: Read) -> None:
        """Its owner asks for a person, as the portal's press does."""
        login = PortalUser.objects.get(pk=self._login[read.question_id])
        outcome = asking.ask_for_a_person(login, read.question_id)
        assert outcome.outcome == "executed", outcome


def build_assistant_desk(world: World) -> AssistantDesk:
    """A desk of the world's company, which is left set."""
    set_company(world.company.id)
    return AssistantDesk(world)
