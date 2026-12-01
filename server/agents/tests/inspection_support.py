"""Test support for the Inspection agent
(docs/specs/m4-7-2-photograph-reading.md): an association of the world
with its three rules in their own wordings, homes, rounds and photographs
drawn from scenes, a scripted model, and the answers a test hands it.

The association is the first piece's fixture for the letter, Taylor
Homeowners Association (`inspections/tests/taylor.py`), with the world's
own wordings of the rule on trash and of the rule on parking recorded
beside its declaration. A photograph is a drawing `world/pictures.py`
makes of a scene, so that the stand-in knows it.

Not a test module. Every name is made up for this project.
"""

import datetime
import hashlib
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from actions.actor import Actor
from agents.inspection import Read, read_photographs
from agents.inspection_model import (
    FoundAnswer,
    InspectionRequest,
    PhotographAnswer,
    PhotographReply,
    StandInInspectionModel,
)
from agents.model import NoOutput
from conftest import executed
from inspections.models import (
    PhotographReading,
    PhotographReadingProposal,
    PhotographReadingRule,
)
from inspections.tests.support import LAWN, ROUND, RULE, TRASH, VEHICLES, added
from inspections.tests.taylor import (
    DECLARATION_TITLE,
    FIRST_ROUND,
    SECOND_ROUND,
    SECTION_BODY,
    SECTION_HEADING,
    SECTION_NUMBER,
    Taylor,
    build_taylor,
)
from world import pictures
from world.tests.test_inspections import PARKING, TRASH_TEXTS

Json = dict[str, Any]

MODEL = "claude-opus-5-5"

# The rules document of the association, with the world's two templates'
# sections. Its title ends in the association's name, as every title of
# the world does.
RULES_TITLE = "Rules and Regulations of Taylor Homeowners Association"
PARKING_NUMBER = "3.1"
PARKING_HEADING = "Parking"
TRASH_NUMBER = "3.2"
TRASH_HEADING = "Trash and Recycling"
# The containers are collected on a Friday. Both of the fixture's rounds
# were walked on a Wednesday, which is neither that day nor the day before.
FRIDAY = 4
WEDNESDAY = 2
assert datetime.date.fromisoformat(FIRST_ROUND).weekday() == WEDNESDAY
assert datetime.date.fromisoformat(SECOND_ROUND).weekday() == WEDNESDAY

# The number of the fixture's one home, 0042 at 961 Ashlee Grove.
NUMBER = "961"

# What a scripted reply reports of its tokens.
TOKENS = {
    "input_tokens": 11,
    "output_tokens": 7,
    "cache_read_tokens": 5,
    "cache_write_tokens": 3,
}


def no_pause(seconds: float) -> None:
    """Stands in for the wait between two attempts of one call."""


def sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


# --- Scenes and answers ---------------------------------------------------------------


def scene(number: str = NUMBER, **changed: Any) -> pictures.Scene:
    """A clean home by day whose plate reads `number`, but for what
    `changed` says."""
    values: dict[str, Any] = {
        "drawing": 1,
        "number": number,
        "house": (0, 0, 0),
        "light": "day",
        "lawn": "kept",
        "containers": "none",
        "vehicles": (),
        "covered": False,
        "sign": "",
        "garden": 0,
    }
    values.update(changed)
    made = pictures.Scene(**values)
    pictures.check(made)
    return made


def found(kind: str, observation: Any = "Tall grass covers the front yard.") -> Json:
    """One entry of an answer's `found`, as a reply's JSON holds it. A
    test may hand in an observation that is no text."""
    return {"kind": kind, "observation": observation}


def answer_json(**fields: Any) -> Json:
    """A reply's JSON: a read of the fixture's home with nothing found,
    but for what `fields` says."""
    held: Json = {
        "outcome": "read",
        "reason": None,
        "number_seen": NUMBER,
        "words_seen": None,
        "found": [],
    }
    held.update(fields)
    return held


def answer(**fields: Any) -> PhotographAnswer:
    """An answer as a model returns it: a read of the fixture's home with
    nothing found, but for what `fields` says. It is built without the
    schema's own check of a kind, so that a test can hand in anything a
    reply could hold."""
    held = answer_json(**fields)
    return PhotographAnswer.model_construct(
        outcome=held["outcome"],
        reason=held["reason"],
        number_seen=held["number_seen"],
        words_seen=held["words_seen"],
        found=[
            entry
            if isinstance(entry, FoundAnswer)
            else FoundAnswer.model_construct(**entry)
            for entry in held["found"]
        ],
    )


def declines(reason: Any = "The yard and the driveway cannot be seen.") -> Any:
    """An answer that hands the photograph to a person."""
    return answer(outcome="needs_person", reason=reason, number_seen=None)


def no_answer(kind: NoOutput) -> PhotographReply:
    """A reply that holds no answer: refused, truncated, unparsed, or a
    request that was too large to send."""
    return PhotographReply(
        answer=None, no_answer=kind, model="scripted", prompt_version="v-test"
    )


# --- A scripted model -----------------------------------------------------------------

Scripted = PhotographAnswer | PhotographReply | BaseException
Script = Callable[[InspectionRequest], Scripted]


class ScriptedInspectionModel:
    """A model that answers what a test tells it to, and keeps the
    requests it was given."""

    model_id = "scripted"

    def __init__(self, *answers: Scripted | Script) -> None:
        self._answers = list(answers)
        self.requests: list[InspectionRequest] = []

    def answer(self, request: InspectionRequest) -> PhotographReply:
        self.requests.append(request)
        if not self._answers:
            raise AssertionError("the model was called more often than scripted")
        # The last answer is given again for every further call.
        given = self._answers.pop(0) if len(self._answers) > 1 else self._answers[0]
        if callable(given):
            given = given(request)
        if isinstance(given, BaseException):
            raise given
        if isinstance(given, PhotographReply):
            return given
        return PhotographReply(
            answer=given,
            no_answer=None,
            model=self.model_id,
            prompt_version=request.prompt.version,
            **TOKENS,
        )


# --- An association of the world, walked ----------------------------------------------


@dataclass
class Walk:
    """Taylor Homeowners Association with a rule line of each kind, each
    in one of the world's own wordings, and what a test adds to it."""

    taylor: Taylor
    rules_document_id: UUID
    # The rule line that stands for each kind, by kind.
    rule_ids: dict[str, UUID]
    # The scene of every picture this walk drew, by the picture's SHA-256:
    # what the stand-in knows.
    known: dict[str, pictures.Scene] = field(default_factory=dict)
    _days: int = 0

    @property
    def company_id(self) -> UUID:
        return self.taylor.company_id

    @property
    def association_id(self) -> UUID:
        return self.taylor.association_id

    @property
    def admin(self) -> Actor:
        return self.taylor.admin

    @property
    def system(self) -> Actor:
        return self.taylor.system

    @property
    def unit_id(self) -> UUID:
        """The fixture's one home, 0042 at 961 Ashlee Grove."""
        return self.taylor.unit_id

    def home(self, label: str, street: str) -> UUID:
        """One more home of the association."""
        result = executed(
            "create_unit",
            {
                "association_id": str(self.association_id),
                "label": label,
                "street": street,
                "city": "Springfield",
                "postal_code": "32003",
            },
            self.admin,
        )
        return UUID(result["unit_id"])

    def round(self, walked_on: str, association_id: UUID | None = None) -> UUID:
        """One more round, of the association or of another."""
        result = executed(
            ROUND,
            {
                "association_id": str(association_id or self.association_id),
                "walked_on": walked_on,
            },
            self.admin,
        )
        return UUID(result["round_id"])

    def photograph(
        self,
        round_id: UUID | None = None,
        unit_id: UUID | None = None,
        shown: pictures.Scene | None = None,
    ) -> UUID:
        """A photograph of a home in a round, drawn from a scene and added
        as the system actor: by default the fixture's home in its second
        round, clean. Two photographs of one scene are one picture, which
        the stand-in knows once."""
        drawn = scene() if shown is None else shown
        content = pictures.draw(drawn)
        self.known[sha256(content)] = drawn
        return added(
            self.system,
            round_id or self.taylor.second_round,
            unit_id or self.unit_id,
            content,
        )

    def rule(
        self,
        kind: str,
        section_number: str,
        *,
        document_id: UUID | None = None,
        pickup_weekday: int | None = None,
        in_force: bool = True,
    ) -> UUID:
        """Record a rule line of a kind again: it then stands."""
        result = executed(
            RULE,
            {
                "association_id": str(self.association_id),
                "kind": kind,
                "document_id": str(document_id or self.rules_document_id),
                "section_number": section_number,
                "pickup_weekday": pickup_weekday,
                "in_force": in_force,
            },
            self.admin,
        )
        self.rule_ids[kind] = UUID(result["rule_id"])
        return self.rule_ids[kind]

    def document(self, title: str, sections: list[tuple[str, str, str]]) -> UUID:
        """One more document of the association, of the kind `rules`."""
        result = executed(
            "record_document",
            {
                "association_id": str(self.association_id),
                "kind": "rules",
                "title": title,
                "effective_date": "2021-01-01",
                "sections": [
                    {"number": number, "heading": heading, "body": body}
                    for number, heading, body in sections
                ],
            },
            self.admin,
        )
        return UUID(result["document_id"])

    def set_level(
        self, command: str, level: str, association_id: UUID | None = None
    ) -> None:
        """Set a command's level for agents, for the company or for one
        association."""
        payload: Json = {"command_name": command, "level": level}
        if association_id is not None:
            payload["association_id"] = str(association_id)
        executed("set_autonomy_level", payload, self.admin)

    def stand_in(self) -> StandInInspectionModel:
        """The stand-in, which knows every picture this walk drew."""
        return StandInInspectionModel(self.known)

    def read(self, model: Any, *photograph_ids: UUID, **options: Any) -> list[Read]:
        """Run the runner on these photographs, with no wait between two
        attempts."""
        options.setdefault("pause", no_pause)
        return read_photographs(self.company_id, list(photograph_ids), model, **options)


def build_walk(
    *, trash: int = 1, parking: int = 1, pickup: int = FRIDAY, lawn: bool = True
) -> Walk:
    """The first piece's fixture with a rule line of each kind in force:
    the lawn's, which cites the declaration's section 5.8, and one for
    vehicles and one for trash containers, which cite the two sections of
    a rules document written in the world's own wordings, the first or the
    second of each by its place. With `lawn` false the lawn's rule line is
    recorded again as not in force. The company is left set."""
    taylor = build_taylor()
    walk = Walk(taylor=taylor, rules_document_id=taylor.document_id, rule_ids={})
    walk.rule_ids[LAWN] = taylor.rule_id
    walk.rules_document_id = walk.document(
        RULES_TITLE,
        [
            (PARKING_NUMBER, PARKING_HEADING, PARKING[parking]),
            (TRASH_NUMBER, TRASH_HEADING, TRASH_TEXTS[trash]),
        ],
    )
    walk.rule(VEHICLES, PARKING_NUMBER)
    walk.rule(TRASH, TRASH_NUMBER, pickup_weekday=pickup)
    if not lawn:
        walk.rule(LAWN, SECTION_NUMBER, document_id=taylor.document_id, in_force=False)
    return walk


# The words of the fixture's lawn rule, as a request sends them.
LAWN_WORDS = (SECTION_NUMBER, SECTION_HEADING, SECTION_BODY)
TITLES = (DECLARATION_TITLE, RULES_TITLE)


# --- What a reading left --------------------------------------------------------------


def reading_of(photograph_id: UUID) -> PhotographReading:
    return PhotographReading.objects.get(photograph_id=photograph_id)


def has_reading(photograph_id: UUID) -> bool:
    return PhotographReading.objects.filter(photograph_id=photograph_id).exists()


def rules_of(reading_id: UUID) -> list[tuple[str, UUID, str]]:
    """A reading's rule rows: the kind, the line and the digest of each,
    by kind."""
    return sorted(
        PhotographReadingRule.objects.filter(reading_id=reading_id).values_list(
            "kind", "rule_id", "text_sha256"
        )
    )


def proposals_of(reading_id: UUID) -> list[tuple[str, UUID]]:
    """A reading's proposal rows: the kind and the proposal of each, by
    kind."""
    return sorted(
        PhotographReadingProposal.objects.filter(reading_id=reading_id).values_list(
            "kind", "proposal_id"
        )
    )
