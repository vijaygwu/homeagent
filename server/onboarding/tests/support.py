"""What the tests of an association's rule sheet share: a made-up
association with its six documents, a press of Read the documents, a reader
that does something in the middle of its call, and the calls of a person
(docs/specs/m5-1-association-onboarding.md).

The association is the demo's own, Quillmere Commons, recorded here by a
company's admin: 29 of its 32 rules are found, `fine_first_cents` has two
answers and two rules have none. Not a test module. Every name and text is
made up.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from uuid import UUID, uuid4

from actions.actor import Actor
from actions.execute import CommandOutcome, execute
from actions.models import Proposal
from actions.tests.world import World
from agents.model import ModelRetryable
from agents.onboarding import ReaderReply, SheetDone, SheetModelRequest, read_sheets
from agents.onboarding_stand_in import StandInSheetReader, stand_in_reading
from conftest import executed, run_command
from onboarding.models import AssociationRule, SheetReading
from tenancy.context import set_company
from world import quillmere

ASK = "request_sheet_reading"
RECORD = "record_association_rules"
LOG = "log_sheet_reading"
REFUSED = "rejected_invalid"
FOUND = 29
CONTRADICTED = "fine_first_cents"
NOTHING_ON = ("hearing_notice_days", "maintenance_heating_and_cooling")
TOKENS = (11, 12, 13, 14)


@dataclass(frozen=True)
class Commons:
    """The association, and its documents' ids by their key's last word."""

    association_id: UUID
    documents: dict[str, UUID]


def new_commons(actor: Actor, name: str = quillmere.NAME) -> Commons:
    """Quillmere Commons with its documents and no home, recorded by a
    person. The company must be set."""
    association_id = executed(
        "create_association",
        {"name": name, "kind": quillmere.KIND, "state": quillmere.STATE},
        actor,
    )["association_id"]
    recorded: dict[str, str] = {}
    for line in quillmere.documents():
        amends = line["amends"]
        recorded[line["key"]] = executed(
            "record_document",
            {
                "association_id": association_id,
                "kind": line["kind"],
                "title": line["title"],
                "effective_date": line["effective_date"],
                "amends_document_id": None if amends is None else recorded[amends],
                "sections": line["sections"],
            },
            actor,
        )["document_id"]
    return Commons(
        UUID(association_id),
        {key.split(":")[1]: UUID(value) for key, value in recorded.items()},
    )


def add_document(actor: Actor, commons: Commons, body: str = "A lamp is green.") -> str:
    """One more document, which states no rule unless told to: its id."""
    result = executed(
        "record_document",
        {
            "association_id": str(commons.association_id),
            "kind": "rules",
            "title": f"More rules {uuid4().hex[:8]}",
            "effective_date": "2024-01-01",
            "amends_document_id": None,
            "sections": [{"number": "1", "heading": "More", "body": body}],
        },
        actor,
    )
    return str(result["document_id"])


# --- Asking and reading -----------------------------------------------------------------


def ask(actor: Actor, association_id: UUID) -> CommandOutcome:
    return run_command(ASK, {"association_id": str(association_id)}, actor)


def asked(actor: Actor, association_id: UUID) -> UUID:
    """A press the test needs to succeed: the request's id."""
    result = executed(ASK, {"association_id": str(association_id)}, actor)
    return UUID(result["request_id"])


def reading_of(request_id: UUID) -> SheetReading:
    return SheetReading.objects.select_related("request").get(request_id=request_id)


def proposals_of(reading: SheetReading) -> dict[str, Proposal]:
    """The proposal of each group, by the group's name."""
    return {
        group: Proposal.objects.get(pk=proposal_id)
        for group, proposal_id in reading.proposals.items()
    }


class ScriptedReader:
    """A reader that answers as the stand-in does, or with what the test
    hands it, the last one again and again. `during` runs in the middle of
    each call."""

    model_id = "scripted"

    def __init__(
        self,
        *replies: ReaderReply | Exception,
        during: Callable[[], object] | None = None,
    ) -> None:
        self.replies = replies
        self.during = during
        self.requests: list[SheetModelRequest] = []

    def read(self, request: SheetModelRequest) -> ReaderReply:
        self.requests.append(request)
        if self.during is not None:
            self.during()
        if not self.replies:
            return ReaderReply(stand_in_reading(request), None, *TOKENS)
        reply = self.replies[min(len(self.requests), len(self.replies)) - 1]
        if isinstance(reply, Exception):
            raise reply
        return reply


def never_called() -> ScriptedReader:
    return ScriptedReader(AssertionError("the reader was asked"))


def no_answer_yet() -> ModelRetryable:
    """What a transport raises where a call may be tried again."""
    return ModelRetryable("the call was cut off")


def run(
    world: World, reader: Any, *request_ids: UUID, **options: Any
) -> list[SheetDone]:
    """A run of the runner over some requests, with no wait between two
    attempts. The world's company is left set."""
    waited: list[float] = []
    try:
        return read_sheets(
            world.company.id, request_ids, reader, pause=waited.append, **options
        )
    finally:
        set_company(world.company.id)


def read_by_the_stand_in(world: World, request_id: UUID) -> SheetReading:
    run(world, StandInSheetReader(), request_id)
    return reading_of(request_id)


# --- What a person does -----------------------------------------------------------------


def approve(actor: Actor, proposal: Proposal | UUID | str) -> CommandOutcome:
    proposal_id = proposal.id if isinstance(proposal, Proposal) else proposal
    return run_command("approve_proposal", {"proposal_id": str(proposal_id)}, actor)


def reject(actor: Actor, proposal: Proposal | UUID | str) -> CommandOutcome:
    proposal_id = proposal.id if isinstance(proposal, Proposal) else proposal
    return run_command("reject_proposal", {"proposal_id": str(proposal_id)}, actor)


def typed(
    rule: str, number: int, kind: str = "cents", stands_id: UUID | None = None
) -> dict[str, Any]:
    """A rule as a person types it, with no sentence."""
    return {
        "rule": rule,
        "value": {"kind": kind, "number": number, "choice": None, "text": None},
        "source": None,
        "sheet_request_id": None,
        "stands_id": None if stands_id is None else str(stands_id),
    }


def record_rules(
    actor: Actor, association_id: UUID, *rules: dict[str, Any], key: str | None = None
) -> CommandOutcome:
    return execute(
        RECORD,
        {"association_id": str(association_id), "rules": list(rules)},
        key or uuid4().hex,
        actor,
    )


def standing(association_id: UUID) -> dict[str, AssociationRule]:
    """The row that stands for each rule, worked out here: the last of each
    in the order of their ids."""
    return {
        row.rule: row
        for row in AssociationRule.objects.filter(
            association_id=association_id
        ).order_by("id")
    }


def set_level(actor: Actor, association_id: UUID, level: str) -> CommandOutcome:
    return run_command(
        "set_autonomy_level",
        {
            "association_id": str(association_id),
            "command_name": RECORD,
            "level": level,
        },
        actor,
    )
