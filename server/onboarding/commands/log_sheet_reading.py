"""log_sheet_reading: record what became of a request to read an
association's documents (docs/specs/m5-1-association-onboarding.md, "Tables
and commands").

Only the system calls it, for the runner and for the request that is
answered by the stand-in as it is made. A request is answered once. The
payload has no field for a sentence a model wrote: it holds rules by name,
values, and quotations that stand in their sections, which are held here once
more to the documents of the request's own association. Of an entry that
named no rule or no section, or whose quotation stands nowhere, only the rule
it broke is kept.
"""

from typing import Annotated, Any, Literal, Self
from uuid import UUID

from django.db import models
from pydantic import AfterValidator, BaseModel, Field, model_validator
from pydantic_core import PydanticCustomError

from actions.actor import CommandContext
from actions.models import Agent, Proposal
from actions.registry import (
    Command,
    CommandDenied,
    CommandError,
    CommandPayload,
    register,
)
from agents import papers
from agents.onboarding import (
    FALSE_QUOTATION,
    MAX_ENTRIES,
    UNKNOWN_RULE,
    UNKNOWN_SOURCE,
    CheckedSheet,
    Source,
    from_stored,
    to_propose,
)
from agents.quoting import stands_in
from documents.models import MAX_NUMBER_LENGTH, Document
from onboarding import standing
from onboarding.models import (
    CHOICE,
    MAX_NAME_LENGTH,
    MAX_QUOTATION_LENGTH,
    NUMBER_KINDS,
    READ,
    TEXT,
    ReadingDisposition,
    ReadingOutcome,
    SheetReading,
    SheetRequest,
    ValueKind,
)
from onboarding.rules import GROUPS, MAX_NUMBER, RULE_NAMES, Value, same_value

ReadingTokens = Annotated[int, Field(strict=True, ge=0, le=10**12)]
ReadingName = Annotated[str, Field(min_length=1, max_length=MAX_NAME_LENGTH)]

BrokenRule = Literal[
    "unknown_rule",
    "unknown_source",
    "false_quotation",
    "wrong_kind",
    "value_not_quoted",
    "denial_not_quoted",
]
# The ones whose entry keeps no sentence.
WITHOUT_A_SENTENCE = (UNKNOWN_RULE, UNKNOWN_SOURCE, FALSE_QUOTATION)


def _is_read(name: str) -> str:
    """Field validator: one of the 34 rules a reading answers."""
    if name not in RULE_NAMES:
        raise PydanticCustomError("unknown_rule", "is not a rule that is read")
    return name


def _is_group(name: str) -> str:
    """Field validator: one of the sheet's groups."""
    if name not in {group.name for group in GROUPS}:
        raise PydanticCustomError("unknown_group", "is not a group of the sheet")
    return name


RuleRead = Annotated[str, AfterValidator(_is_read)]


class SheetSourcePayload(CommandPayload):
    """A sentence, and the section it stands in."""

    document_id: UUID
    section_number: Annotated[str, Field(min_length=1, max_length=MAX_NUMBER_LENGTH)]
    quotation: Annotated[str, Field(min_length=1, max_length=MAX_QUOTATION_LENGTH)]


class ReadValuePayload(CommandPayload):
    """A value that was read. It is never a text: a person alone gives
    one."""

    kind: ValueKind
    number: Annotated[int, Field(strict=True, ge=0, le=MAX_NUMBER)] | None
    choice: Annotated[str, Field(min_length=1, max_length=200)] | None
    text: None = None

    @model_validator(mode="after")
    def _as_its_kind_has_it(self) -> Self:
        given = (self.number is not None, self.choice is not None)
        if self.kind == TEXT or given != (
            self.kind in NUMBER_KINDS,
            self.kind == CHOICE,
        ):
            raise PydanticCustomError(
                "value_not_of_kind", "the value is not given as its kind has it"
            )
        return self


class StoodEntryPayload(CommandPayload):
    rule: RuleRead
    value: ReadValuePayload
    source: SheetSourcePayload


class DroppedEntryPayload(CommandPayload):
    """An entry code dropped, by the first rule it broke."""

    rule: RuleRead | None
    broke: BrokenRule
    source: SheetSourcePayload | None

    @model_validator(mode="after")
    def _what_it_may_keep(self) -> Self:
        if (self.rule is None) != (self.broke == UNKNOWN_RULE):
            raise PydanticCustomError(
                "rule_not_of_drop", "a rule is named exactly where it was known"
            )
        if (self.source is None) != (self.broke in WITHOUT_A_SENTENCE):
            raise PydanticCustomError(
                "source_not_of_drop",
                "a sentence is kept exactly where it stands in its section",
            )
        return self


class OtherEntryPayload(CommandPayload):
    """A sentence that states a rule in a form no kind holds."""

    rule: RuleRead
    source: SheetSourcePayload


class LogSheetReadingPayload(CommandPayload):
    request_id: UUID
    agent_id: UUID
    outcome: ReadingOutcome
    disposition: ReadingDisposition
    stood: list[StoodEntryPayload] = Field(default_factory=list, max_length=MAX_ENTRIES)
    dropped: list[DroppedEntryPayload] = Field(
        default_factory=list, max_length=MAX_ENTRIES
    )
    other: list[OtherEntryPayload] = Field(default_factory=list, max_length=MAX_ENTRIES)
    # The id of each group's proposal, by the group's name.
    proposals: dict[Annotated[str, AfterValidator(_is_group)], UUID] = Field(
        default_factory=dict
    )
    model: ReadingName
    prompt_version: ReadingName
    input_tokens: ReadingTokens
    output_tokens: ReadingTokens
    cache_read_tokens: ReadingTokens
    cache_write_tokens: ReadingTokens

    @property
    def sources(self) -> list[SheetSourcePayload]:
        return [
            *(entry.source for entry in self.stood),
            *(entry.source for entry in self.dropped if entry.source is not None),
            *(entry.source for entry in self.other),
        ]

    @model_validator(mode="after")
    def _fields_go_together(self) -> Self:
        """The documents were read exactly where the reply was usable, and a
        request whose documents were not read holds nothing found."""
        if (self.outcome == READ) != (self.disposition == "usable"):
            raise PydanticCustomError(
                "disposition_not_of_outcome",
                "documents were read exactly when the reply was usable",
            )
        entries = len(self.stood) + len(self.dropped) + len(self.other)
        if self.outcome != READ and (entries or self.proposals):
            raise PydanticCustomError(
                "found_not_of_outcome",
                "a request that was not read holds nothing found",
            )
        if entries > MAX_ENTRIES:
            raise PydanticCustomError(
                "too_many_entries", "a reply holds at most a hundred entries"
            )
        return self

    def kept(self) -> dict[str, list[dict[str, Any]]]:
        """The entries as the row keeps them: what `stored` of
        `agents/onboarding.py` makes."""
        return {
            "stood": [entry.model_dump(mode="json") for entry in self.stood],
            "dropped": [entry.model_dump(mode="json") for entry in self.dropped],
            "other": [entry.model_dump(mode="json") for entry in self.other],
        }


class LogSheetReadingResult(BaseModel):
    reading_id: UUID


def _is_of_the_reading(
    proposal: Proposal,
    group: str,
    checked: CheckedSheet,
    request: SheetRequest,
    agent_id: UUID,
) -> bool:
    """Whether a proposal waits, is this agent's for this request, and holds
    nothing but values that one press can confirm: each one that this reading
    found, or found to be none, in that group, with a sentence that gave it.
    So no rule that needs a person is ever in a proposal the sheet offers."""
    if (
        proposal.status != "pending"
        or proposal.command_name != standing.RULES_COMMAND
        or proposal.proposed_by_agent_id != agent_id
        or proposal.payload.get("association_id") != str(request.association_id)
    ):
        return False
    found = {
        answer.rule: given
        for answer in to_propose(checked).get(group, ())
        for given in answer.given
    }
    for rule in proposal.payload["rules"]:
        given = found.get(rule["rule"])
        if (
            given is None
            or rule["sheet_request_id"] != str(request.id)
            or not same_value(given.value, Value(**rule["value"]))
            or rule["source"] is None
            or Source(**rule["source"]) not in given.sources
        ):
            return False
    return True


def _refuse_what_does_not_stand(
    sources: list[SheetSourcePayload], association_id: UUID
) -> None:
    """Refuse a source that names no section of a document of the
    association, or whose quotation does not stand in it."""
    documents = {
        document_id: papers.read(document_id)
        for document_id in dict.fromkeys(source.document_id for source in sources)
    }
    for source in sources:
        document = documents[source.document_id]
        if document is None or document.association_id != association_id:
            raise CommandError(UNKNOWN_SOURCE)
        section = document.section(source.section_number)
        if section is None:
            raise CommandError(UNKNOWN_SOURCE)
        if not stands_in(source.quotation, section.body):
            raise CommandError(FALSE_QUOTATION)


@register
class LogSheetReading(Command):
    name = "log_sheet_reading"
    Payload = LogSheetReadingPayload
    Result = LogSheetReadingResult
    # No staff role: only the system calls it.
    permission_roles = frozenset()
    agent_may_execute = False

    @staticmethod
    def references(
        payload: LogSheetReadingPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        documents = dict.fromkeys(source.document_id for source in payload.sources)
        return [
            (SheetRequest, payload.request_id),
            (Agent, payload.agent_id),
            *((Proposal, one) for one in dict.fromkeys(payload.proposals.values())),
            *((Document, one) for one in documents),
        ]

    @staticmethod
    def association_of(payload: LogSheetReadingPayload) -> UUID | None:
        return (
            SheetRequest.objects.filter(pk=payload.request_id)
            .values_list("association_id", flat=True)
            .first()
        )

    @staticmethod
    def handle(
        payload: LogSheetReadingPayload, ctx: CommandContext
    ) -> LogSheetReadingResult:
        if ctx.actor.type != "system":
            raise CommandDenied
        request = SheetRequest.objects.get(pk=payload.request_id)
        standing.lock_association(request.association_id)
        if SheetReading.objects.filter(request_id=request.id).exists():
            raise CommandError("already_read")
        kept = payload.kept()
        checked = from_stored(kept)
        proposals = Proposal.objects.in_bulk(list(payload.proposals.values()))
        if len(proposals) != len(payload.proposals) or not all(
            _is_of_the_reading(
                proposals[proposal_id], group, checked, request, payload.agent_id
            )
            for group, proposal_id in payload.proposals.items()
        ):
            raise CommandError("proposal_mismatch")
        _refuse_what_does_not_stand(payload.sources, request.association_id)
        reading = SheetReading.objects.create(
            company_id=ctx.company_id,
            request_id=request.id,
            association_id=request.association_id,
            agent_id=payload.agent_id,
            outcome=payload.outcome,
            disposition=payload.disposition,
            stood=kept["stood"],
            dropped=kept["dropped"],
            other=kept["other"],
            proposals={
                group: str(proposal_id)
                for group, proposal_id in payload.proposals.items()
            },
            model=payload.model,
            prompt_version=payload.prompt_version,
            input_tokens=payload.input_tokens,
            output_tokens=payload.output_tokens,
            cache_read_tokens=payload.cache_read_tokens,
            cache_write_tokens=payload.cache_write_tokens,
        )
        return LogSheetReadingResult(reading_id=reading.id)
