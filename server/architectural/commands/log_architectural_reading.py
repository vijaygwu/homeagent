"""log_architectural_reading: record what the agent found for one
architectural request in its association's documents
(docs/specs/m4-8-architectural-request-agent.md, "The table, the command and
the readings").

Only the system calls it, for the runner and for the request that is read
by the stand-in as it arrives. A request is read once. The payload has no
field for a sentence a model wrote: it holds quotations, codes and numbers,
and of a part that was dropped its name and the rule it broke. Each
quotation is held here once more to the section it names, by the rule the agent
holds it to, which must be one of the request's own
association. What silence means is held once more too: a
meaning the strict rule could not tell says so in the payload, which the
audit entry keeps, and one that does not say so is refused.
"""

from typing import Annotated, Any, Literal, Self
from uuid import UUID

from django.db import models
from pydantic import (
    BaseModel,
    Field,
    SerializerFunctionWrapHandler,
    model_serializer,
    model_validator,
)
from pydantic_core import PydanticCustomError

from actions.actor import CommandContext
from actions.models import Agent, Proposal
from actions.registry import (
    Command,
    CommandDenied,
    CommandError,
    CommandPayload,
    IsoDate,
    register,
)
from agents import papers
from agents.quoting import stands_in
from agents.silence_held import held_meaning
from architectural.commands import association_of_request, lock_login
from architectural.models import (
    MAX_ASKED,
    MAX_DROPPED,
    MAX_LIMIT_DAYS,
    MAX_QUOTATION_LENGTH,
    MAX_READING_MODEL_LENGTH,
    NAMED_THINGS,
    NO_LIMIT,
    ArchitecturalReading,
    ArchitecturalRequest,
    AskedThing,
    DropRule,
    NamedThing,
    ReadingDisposition,
    ReadingOutcome,
    ReadingPart,
    SilenceMeans,
    UpkeepWho,
    WithheldRule,
)
from documents.models import Document

# The command a reading's proposal is of.
DAY_COMMAND = "record_architectural_decide_by_day"

ReadingTokens = Annotated[int, Field(strict=True, ge=0, le=10**12)]
ReadingModelName = Annotated[
    str, Field(min_length=1, max_length=MAX_READING_MODEL_LENGTH)
]


class ReadSourcePayload(CommandPayload):
    """The sentence a part rests on, and the section it stands in."""

    document_id: UUID
    section_number: Annotated[str, Field(min_length=1, max_length=200)]
    quotation: Annotated[str, Field(min_length=1, max_length=MAX_QUOTATION_LENGTH)]


class ReadLimitPayload(CommandPayload):
    source: ReadSourcePayload
    # The number of days, or null, and then the rule it was withheld by.
    days: Annotated[int, Field(strict=True, ge=1, le=MAX_LIMIT_DAYS)] | None
    withheld: WithheldRule | None

    @model_validator(mode="after")
    def _days_or_why_not(self) -> Self:
        if (self.days is None) == (self.withheld is None):
            raise PydanticCustomError(
                "withheld_not_of_days",
                "a rule is named exactly when there are no days",
            )
        return self


class ReadSilencePayload(CommandPayload):
    source: ReadSourcePayload
    means: SilenceMeans
    # Given only where the meaning is a model's and the strict rule could not
    # tell. The table has no column for it: it is worked out again from the
    # quotation and its section wherever the meaning is read.
    unconfirmed: Literal[True] | None = None

    @model_serializer(mode="wrap")
    def _as_stored(self, handler: SerializerFunctionWrapHandler) -> dict[str, Any]:
        """What is stored and hashed: the later field is left out where it is
        not given, so that an earlier call keeps its hash."""
        dumped: dict[str, Any] = handler(self)
        if dumped.get("unconfirmed") is None:
            dumped.pop("unconfirmed", None)
        return dumped


class ReadAskedPayload(CommandPayload):
    source: ReadSourcePayload
    things: Annotated[list[AskedThing], Field(min_length=1, max_length=5)]


class ReadUpkeepPayload(CommandPayload):
    source: ReadSourcePayload
    who: UpkeepWho


class DroppedPartPayload(CommandPayload):
    """A part code dropped, and the first rule it broke."""

    part: ReadingPart
    rule: DropRule


class LogArchitecturalReadingPayload(CommandPayload):
    request_id: UUID
    agent_id: UUID
    outcome: ReadingOutcome
    disposition: ReadingDisposition
    limit: ReadLimitPayload | None = None
    # The day worked out from the limit, or null.
    day: IsoDate | None = None
    silence: ReadSilencePayload | None = None
    asked: list[ReadAskedPayload] = Field(default_factory=list, max_length=MAX_ASKED)
    given_read: Annotated[bool, Field(strict=True)] = False
    missing: list[NamedThing] = Field(default_factory=list, max_length=2)
    upkeep: ReadUpkeepPayload | None = None
    dropped: list[DroppedPartPayload] = Field(
        default_factory=list, max_length=MAX_DROPPED
    )
    proposal_id: UUID | None = None
    sections_sent: Annotated[int, Field(strict=True, ge=0, le=32_767)]
    model: ReadingModelName
    prompt_version: ReadingModelName
    input_tokens: ReadingTokens
    output_tokens: ReadingTokens
    cache_read_tokens: ReadingTokens
    cache_write_tokens: ReadingTokens

    @property
    def sources(self) -> list[ReadSourcePayload]:
        parts = (self.limit, self.silence, *self.asked, self.upkeep)
        return [part.source for part in parts if part is not None]

    @model_validator(mode="after")
    def _fields_go_together(self) -> Self:
        """A request was read exactly when its reply was usable, and one that
        was not holds nothing found; a day stands exactly where a number of
        days does, and only a day is proposed; and what is called missing is
        asked for, in order, of a request that was read for what it names."""
        if (self.outcome == "read") != (self.disposition == "usable"):
            raise PydanticCustomError(
                "disposition_not_of_outcome",
                "a request was read exactly when the reply was usable",
            )
        if self.outcome != "read" and (self.sources or self.given_read or self.dropped):
            raise PydanticCustomError(
                "found_not_of_outcome",
                "a request that was not read holds nothing found",
            )
        days = None if self.limit is None else self.limit.days
        if (days is None) != (self.day is None):
            raise PydanticCustomError(
                "day_not_of_limit",
                "a day is given exactly when the limit has a number of days",
            )
        if self.proposal_id is not None and self.day is None:
            raise PydanticCustomError(
                "proposal_not_of_day", "a proposal is named only where a day is given"
            )
        things = [thing for part in self.asked for thing in part.things]
        if len(things) != len(set(things)):
            raise PydanticCustomError(
                "thing_repeated", "a thing that is asked for is named once"
            )
        in_order = [thing for thing in NAMED_THINGS if thing in self.missing]
        if self.missing and (
            not self.given_read
            or self.missing != in_order
            or not set(self.missing) <= set(things)
        ):
            raise PydanticCustomError(
                "missing_not_asked",
                "what is missing is asked for, in order, and the request was read",
            )
        return self


class LogArchitecturalReadingResult(BaseModel):
    reading_id: UUID


def _refuse_what_does_not_stand(
    payload: LogArchitecturalReadingPayload, association_id: UUID
) -> None:
    """Refuse a source that names no section of a document of the
    association, or whose quotation does not stand in it; and a meaning of
    silence the strict rule is against, or whose mark is not the one it has
    by that rule."""
    sources, silence = payload.sources, payload.silence
    # What is asked for and who maintains a part may stand beside a title or in a
    # list. A time and a meaning of silence are whole sentences.
    edges: dict[int, Literal["asked", "upkeep"]] = {
        id(asked.source): "asked" for asked in payload.asked
    }
    if payload.upkeep is not None:
        edges[id(payload.upkeep.source)] = "upkeep"
    documents = {
        document_id: papers.read(document_id)
        for document_id in dict.fromkeys(source.document_id for source in sources)
    }
    for source in sources:
        document = documents[source.document_id]
        if document is None or document.association_id != association_id:
            raise CommandError("unknown_source")
        section = document.section(source.section_number)
        if section is None:
            raise CommandError("unknown_source")
        if not (
            stands_in(source.quotation, section.body)
            or (part := edges.get(id(source))) is not None
            and section.holds_beside_an_edge(source.quotation, part)
        ):
            raise CommandError("false_quotation")
        if silence is not None and source is silence.source:
            held = held_meaning(silence.means, source.quotation, section.body)
            if held != (silence.means, silence.unconfirmed is True):
                raise CommandError("meaning_not_held")


def _no_day(payload: LogArchitecturalReadingPayload) -> str | None:
    """Why a request that was read has no day, or None where it has one or
    was not read."""
    if payload.outcome != "read":
        return None
    return NO_LIMIT if payload.limit is None else payload.limit.withheld


def _source(
    part: ReadLimitPayload | ReadSilencePayload | ReadUpkeepPayload | None,
) -> dict[str, Any] | None:
    return None if part is None else part.source.model_dump(mode="json")


@register
class LogArchitecturalReading(Command):
    name = "log_architectural_reading"
    Payload = LogArchitecturalReadingPayload
    Result = LogArchitecturalReadingResult
    # No staff role: only the system calls it.
    permission_roles = frozenset()
    agent_may_execute = False

    @staticmethod
    def references(
        payload: LogArchitecturalReadingPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        named: list[tuple[type[models.Model], UUID]] = [
            (ArchitecturalRequest, payload.request_id),
            (Agent, payload.agent_id),
        ]
        if payload.proposal_id is not None:
            named.append((Proposal, payload.proposal_id))
        named += [
            (Document, document_id)
            for document_id in dict.fromkeys(
                source.document_id for source in payload.sources
            )
        ]
        return named

    @staticmethod
    def association_of(payload: LogArchitecturalReadingPayload) -> UUID | None:
        return association_of_request(payload.request_id)

    @staticmethod
    def handle(
        payload: LogArchitecturalReadingPayload, ctx: CommandContext
    ) -> LogArchitecturalReadingResult:
        if ctx.actor.type != "system":
            raise CommandDenied
        request = ArchitecturalRequest.objects.get(pk=payload.request_id)
        lock_login(request.portal_user_id)
        if ArchitecturalReading.objects.filter(request_id=request.id).exists():
            raise CommandError("already_read")
        # The proposal is the one this reading waits as: pending, by this
        # agent, of the day it worked out for this request.
        if payload.proposal_id is not None:
            proposal = Proposal.objects.get(pk=payload.proposal_id)
            if (
                proposal.status != "pending"
                or proposal.command_name != DAY_COMMAND
                or proposal.proposed_by_agent_id != payload.agent_id
                or proposal.payload.get("request_id") != str(request.id)
                or proposal.payload.get("day") != str(payload.day)
            ):
                raise CommandError("proposal_mismatch")
        _refuse_what_does_not_stand(payload, request.association_id)
        reading = ArchitecturalReading.objects.create(
            company_id=ctx.company_id,
            request_id=request.id,
            association_id=request.association_id,
            agent_id=payload.agent_id,
            outcome=payload.outcome,
            disposition=payload.disposition,
            limit_source=_source(payload.limit),
            limit_days=None if payload.limit is None else payload.limit.days,
            day=payload.day,
            no_day=_no_day(payload),
            silence_source=_source(payload.silence),
            silence_means=None if payload.silence is None else payload.silence.means,
            asked=[part.model_dump(mode="json") for part in payload.asked],
            given_read=payload.given_read,
            missing=list(payload.missing),
            upkeep_source=_source(payload.upkeep),
            upkeep_who=None if payload.upkeep is None else payload.upkeep.who,
            dropped=[part.model_dump(mode="json") for part in payload.dropped],
            proposal_id=payload.proposal_id,
            sections_sent=payload.sections_sent,
            model=payload.model,
            prompt_version=payload.prompt_version,
            input_tokens=payload.input_tokens,
            output_tokens=payload.output_tokens,
            cache_read_tokens=payload.cache_read_tokens,
            cache_write_tokens=payload.cache_write_tokens,
        )
        return LogArchitecturalReadingResult(reading_id=reading.id)
