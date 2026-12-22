"""Test support for the homeowner assistant's runner: a model that answers
what a test tells it to, picks of the fixture's documents, owners who ask in
the portal, and what a run left in the database.

The fixture's company (`two_companies` of the shared conftest) gives the
ground: its first association has books, a declaration whose section 1 is in
force and whose section 2 an amendment has replaced, and the amendment, whose
own section 2 is in force. So a request for a question about a home of it
holds two documents, `D1` with the section `1` and `D2` with the section `2`,
and the figures of that home.

Not a test module. Every name and text here is made up.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from actions.models import CommandResult, Proposal
from actions.tests.world import World
from agents.homeowner_assistant import Answered, answer_key, answer_questions
from agents.homeowner_assistant_model import (
    CURRENT_HOMEOWNER_PROMPT,
    AssistantReply,
    HomeownerReply,
    HomeownerRequest,
    Pick,
)
from assistant.models import AssistantReading, OwnerQuestion
from assistant.status import OWNER_QUESTION_STATUSES, owner_questions_with_status
from assistant.tests.support import POST, Asker, asked, new_asker
from conftest import executed

# The sentence of the amendment's section 2, which is in force.
PETS = "A home may keep a cat, a dog or a caged bird."
TOKENS = (11, 7, 5, 3)


def pets_pick(**changed: Any) -> Pick:
    """A usable pick of the amendment's rule, unless told otherwise. It is
    built with no validation, as a reply can hold what the checks refuse."""
    fields = {
        "kind": "section",
        "document": "D2",
        "section": "2",
        "quotation": PETS,
        "group": None,
        **changed,
    }
    return Pick.model_construct(**fields)


def balance_pick() -> Pick:
    return pets_pick(
        kind="figures", document=None, section=None, quotation=None, group="balance"
    )


def picked(*picks: Pick, codes: tuple[str, ...] = ()) -> AssistantReply:
    return AssistantReply.model_construct(answers=list(picks), for_a_person=list(codes))


def no_reply(kind: Any) -> HomeownerReply:
    """A reply that holds none: refused, truncated, unparsed or too large."""
    return HomeownerReply(
        reply=None,
        no_reply=kind,
        model="scripted",
        prompt_version=CURRENT_HOMEOWNER_PROMPT.version,
    )


Scripted = AssistantReply | HomeownerReply | BaseException
Script = Callable[[HomeownerRequest], Scripted]


class ScriptedHomeownerModel:
    """A model that answers what a test tells it to, and keeps the requests
    it was given. With no answer it fails the test where it is called."""

    model_id = "scripted"

    def __init__(self, *answers: Scripted | Script) -> None:
        self._answers = list(answers)
        self.requests: list[HomeownerRequest] = []

    def answer(self, request: HomeownerRequest) -> HomeownerReply:
        self.requests.append(request)
        if not self._answers:
            raise AssertionError("the model was called more often than scripted")
        # The last answer is given again for every further call.
        given = self._answers.pop(0) if len(self._answers) > 1 else self._answers[0]
        if callable(given):
            given = given(request)
        if isinstance(given, BaseException):
            raise given
        if isinstance(given, HomeownerReply):
            return given
        return HomeownerReply(
            reply=given,
            no_reply=None,
            model=self.model_id,
            prompt_version=request.prompt.version,
            input_tokens=TOKENS[0],
            output_tokens=TOKENS[1],
            cache_read_tokens=TOKENS[2],
            cache_write_tokens=TOKENS[3],
        )


def never_called() -> ScriptedHomeownerModel:
    return ScriptedHomeownerModel()


def no_pause(seconds: float) -> None:
    """Wait no time between two attempts of one call."""


@dataclass
class Portal:
    """The fixture's company as the assistant works on its owners'
    questions. The setting is the test's: with the stand-in on, a question
    asked here is read as it is asked."""

    world: World
    askers: list[Asker] = field(default_factory=list)

    @property
    def company_id(self) -> UUID:
        return self.world.company.id

    def asker(self, association_id: UUID | None = None) -> Asker:
        """A new owner of a new home, signed in to the portal."""
        made = new_asker(self.world, association_id)
        self.askers.append(made)
        return made

    def ask(
        self, text: str = "Which pets may I keep?", by: Asker | None = None
    ) -> UUID:
        """Ask in the portal, as a new owner unless one is given."""
        return asked(self.world, by or self.asker(), text)

    def run(self, model: Any, *question_ids: UUID, **options: Any) -> list[Answered]:
        return answer_questions(
            self.company_id,
            list(question_ids),
            model,
            **{"pause": no_pause, **options},
        )

    def set_level(self, level: str, association_id: UUID | None = None) -> None:
        """Set the level agents have for `post_assistant_answer`."""
        executed(
            "set_autonomy_level",
            {
                "association_id": str(association_id or self.world.association_id),
                "command_name": POST,
                "level": level,
            },
            self.world.admin,
        )

    def record(
        self,
        association_id: UUID | None = None,
        body: str = "A made-up rule.",
        **more: Any,
    ) -> UUID:
        """Record a document of the first association, or of another."""
        payload = {
            "association_id": str(association_id or self.world.association_id),
            "kind": "rules",
            "title": "More Made-up Rules",
            "effective_date": "2024-06-01",
            "sections": [{"number": "1", "heading": "A Heading", "body": body}],
            **more,
        }
        result = executed("record_document", payload, self.world.admin)
        return UUID(result["document_id"])

    def amend(self) -> UUID:
        """Replace the fixture's declaration's section 1, which is in
        force."""
        return self.record(
            kind="amendment",
            title="A Second Made-up Amendment",
            amends_document_id=str(self.world.company.document_id),
        )

    def pay(self, unit_id: UUID, cents: int = 2_500) -> None:
        executed(
            "record_owner_payment",
            {
                "unit_id": str(unit_id),
                "received_date": "2025-02-20",
                "amount_cents": cents,
                "method": "check",
                "reference": f"Made-up check {self.world.number()}",
            },
            self.world.admin,
        )


# --- What a run left -----------------------------------------------------------------


def reading_of(question_id: UUID) -> AssistantReading | None:
    return AssistantReading.objects.filter(question_id=question_id).first()


def the_reading(question_id: UUID) -> AssistantReading:
    return AssistantReading.objects.get(question_id=question_id)


def became(question_id: UUID) -> tuple[str, str]:
    """The outcome and the disposition of a question's reading."""
    reading = the_reading(question_id)
    return reading.outcome, reading.disposition


def proposals_of(question_id: UUID) -> list[Proposal]:
    """Every proposal of an answer to the question, whatever became of it."""
    return list(
        Proposal.objects.filter(
            command_name=POST, payload__question_id=str(question_id)
        ).order_by("id")
    )


def nothing_of(question_id: UUID) -> bool:
    """Whether a run left no reading, no proposal and no stored key."""
    return (
        reading_of(question_id) is None
        and proposals_of(question_id) == []
        and not CommandResult.objects.filter(
            idempotency_key__in=[
                answer_key(question_id),
                f"assistant-reading:{question_id}",
            ]
        ).exists()
    )


def status_of(question_id: UUID) -> str:
    """A question's status, by the one rule's conditions for a statement."""
    (status,) = [
        status
        for status in OWNER_QUESTION_STATUSES
        if OwnerQuestion.objects.filter(
            owner_questions_with_status(status), pk=question_id
        ).exists()
    ]
    return status
