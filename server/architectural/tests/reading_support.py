"""What the tests of the Architectural request agent share: made-up rules
that say what a request needs, a reader that is a script of the test's, and
a request that was read (docs/specs/m4-8-architectural-request-agent.md).

Not a test module. Every name and text here is made up.
"""

import datetime
from collections.abc import Callable
from typing import Any
from uuid import UUID

from actions.actor import Actor
from actions.execute import CommandOutcome
from actions.tests.world import World
from agents.architectural_request import (
    ArchitecturalModelRequest,
    ReaderReply,
    RequestDone,
    RequestReading,
    read_requests,
)
from architectural.models import ArchitecturalReading
from architectural.tests.support import DAY
from conftest import executed, run_command
from documents.tests.support import record, section
from tenancy.context import set_company

LOG = "log_architectural_reading"
DAYS = 45
# One of the 24 made-up requests the stand-in knows: it names neither its
# colors nor its materials, and changes a patio.
PERGOLA = "Add a pergola over the back patio."

# Each section's sentence stands alone in it, and each is one the stand-in
# reads by.
LIMIT = f"The committee sends a written decision within {DAYS} days."
SILENCE = (
    "Under these rules, a request the committee fails to answer in time is "
    "treated as approved."
)
UPKEEP = (
    "Under these rules, the balconies and patios are maintained by the owner of "
    "the home."
)
ASKED = "A request states the plans, colors and materials of the change."
SECTIONS = {
    "7.1": ("Architectural Control: Review of Requests", LIMIT),
    "7.2": ("Architectural Control: Requests Left Unanswered", SILENCE),
    "8.4": ("Maintenance: Balconies and Patios", UPKEEP),
    "9": ("Architectural Requests", ASKED),
}
# The fixture's first association holds two sections in force beside them.
SECTIONS_SENT = 2 + len(SECTIONS)
TOKENS = (11, 12, 13, 14)


def record_rules_as(actor: Actor, association_id: UUID, **changed: str) -> UUID:
    """The rules, as a document of an association: its id. A section's body
    is changed by its number, written with an underscore, as `s7_1`."""
    return record(
        actor,
        association_id,
        sections=[
            section(number, heading, changed.get(f"s{number.replace('.', '_')}", body))
            for number, (heading, body) in SECTIONS.items()
        ],
    )


def record_rules(
    world: World, association_id: UUID | None = None, **changed: str
) -> UUID:
    return record_rules_as(
        world.admin, association_id or world.association_id, **changed
    )


def set_level(world: World, level: str) -> None:
    executed(
        "set_autonomy_level",
        {
            "association_id": str(world.association_id),
            "command_name": DAY,
            "level": level,
        },
        world.admin,
    )


# --- A scripted reader ------------------------------------------------------------------

Reads = Callable[[ArchitecturalModelRequest], RequestReading]


def _part(
    request: ArchitecturalModelRequest, number: str, **fields: Any
) -> dict[str, Any]:
    """A part that quotes one of the sections above, by the reference its
    document was sent under."""
    heading, body = SECTIONS[number]
    reference = next(
        document.reference
        for document in request.documents
        for sent in document.sections
        if (sent.number, sent.heading) == (number, heading)
    )
    return {"document": reference, "section": number, "quotation": body, **fields}


def found(**changed: Any) -> Reads:
    """A reading in which every part was found and the request names its
    colors and no materials. A part is changed by its name: null takes it
    out, and a dict changes some of its fields."""

    def read(request: ArchitecturalModelRequest) -> RequestReading:
        parts: dict[str, Any] = {
            "limit": _part(request, "7.1", days=DAYS),
            "silence": _part(request, "7.2", means="approved"),
            "asked": [
                _part(request, "9", things=["plans", "colors", "materials"]),
            ],
            "given": [{"thing": "colors", "state": "does_not_apply", "words": None}],
            "upkeep": _part(request, "8.4", who="owner"),
        }
        for name, value in changed.items():
            parts[name] = {**parts[name], **value} if isinstance(value, dict) else value
        return RequestReading.model_validate(parts)

    return read


class ScriptedReader:
    """A reader that returns what the test wrote, in order, the last one
    again and again. `during` runs in the middle of each call."""

    model_id = "scripted"

    def __init__(
        self,
        *replies: Reads | ReaderReply | Exception,
        during: Callable[[], object] | None = None,
    ) -> None:
        self.replies = replies
        self.during = during
        self.requests: list[ArchitecturalModelRequest] = []

    def read(self, request: ArchitecturalModelRequest) -> ReaderReply:
        self.requests.append(request)
        if self.during is not None:
            self.during()
        reply = self.replies[min(len(self.requests), len(self.replies)) - 1]
        if isinstance(reply, Exception):
            raise reply
        if isinstance(reply, ReaderReply):
            return reply
        return ReaderReply(reply(request), None, *TOKENS)


def never_called() -> ScriptedReader:
    return ScriptedReader(AssertionError("the reader was asked"))


def run(
    world: World, reader: Any, *request_ids: UUID, **options: Any
) -> list[RequestDone]:
    """A run of the runner over some requests. The world's company is left
    set."""
    waited: list[float] = []
    done = read_requests(
        world.company.id, request_ids, reader, pause=waited.append, **options
    )
    set_company(world.company.id)
    return done


def the_reading(request_id: UUID) -> ArchitecturalReading:
    return ArchitecturalReading.objects.select_related("proposal").get(
        request_id=request_id
    )


def day_after(sent_on: datetime.date | str, days: int = DAYS) -> str:
    """The day the agent proposes for a limit: counted from the day before
    the request was sent."""
    if isinstance(sent_on, str):
        sent_on = datetime.date.fromisoformat(sent_on)
    return (sent_on + datetime.timedelta(days=days - 1)).isoformat()


# --- The log's payload -------------------------------------------------------------------


def log_payload(world: World, request_id: UUID, **changed: Any) -> dict[str, Any]:
    """A request that was not read, unless told otherwise."""
    return {
        "request_id": str(request_id),
        "agent_id": str(world.company.agent_id),
        "outcome": "needs_person",
        "disposition": "call_failed",
        "sections_sent": 1,
        "model": "stand-in",
        "prompt_version": "stand-in",
        "input_tokens": 0,
        "output_tokens": 0,
        "cache_read_tokens": 0,
        "cache_write_tokens": 0,
        **changed,
    }


def log(
    world: World, request_id: UUID, actor: Actor | None = None, **changed: Any
) -> CommandOutcome:
    return run_command(
        LOG,
        log_payload(world, request_id, **changed),
        actor or Actor.system(world.company.id),
    )


def source(document_id: UUID, number: str, quotation: str | None = None) -> Any:
    return {
        "document_id": str(document_id),
        "section_number": number,
        "quotation": quotation or SECTIONS[number][1],
    }


def approve(world: World, proposal_id: UUID | None, role: str = "manager") -> Any:
    return run_command(
        "approve_proposal", {"proposal_id": str(proposal_id)}, world.actors[role]
    )


def reject(world: World, proposal_id: UUID | None, role: str = "manager") -> Any:
    return run_command(
        "reject_proposal", {"proposal_id": str(proposal_id)}, world.actors[role]
    )
