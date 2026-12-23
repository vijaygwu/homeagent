"""The onboarding agent: what a request to a model holds, what of a reply is
usable, the state of each answer, and the runner that reads an association's
documents, one call for all of them
(docs/specs/m5-1-association-onboarding.md).

`build_request` is the one place that says what a request holds: every
section in force of one association's documents and nothing the product has
recorded. It reads no database: whoever calls it hands in what was read.

`check_sheet` is the one place that says what of a reply is usable, for the
runner and for the eval. The model is not trusted. An entry stays only where
it names a rule and a section that was sent, quotes that section in whole
sentences, word for word, and gives a value its sentence holds by the one
table of `onboarding/rules.py`. What an entry that stands holds is what was
sent, and never a text of the reply's.

An entry that is dropped is not silent where it could have been the other
half of a contradiction: where its sentence does stand in its section, that
sentence is kept, and its rule is `not_certain` and never `found`, unless
the sentence is accounted for.

What the checks do not hold: that a sentence is about the rule it is given
for and not about a near one, and that every sentence that states a rule was
given. The eval grades both, and the person who confirms reads the sentence.

Nothing here logs, and no error raised here holds a character of a document
or of a reply.
"""

import dataclasses
import json
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol
from uuid import UUID

from django.db import transaction
from pydantic import BaseModel, ConfigDict, Field

from actions.actor import Actor
from actions.execute import CommandOutcome, autonomy_level, execute
from actions.models import Agent
from agents import papers
from agents.invoice import (
    MAX_ATTEMPTS,
    RETRY_PAUSE_CAP,
    RETRY_PAUSES,
    RunStopped,
    wait_between_attempts,
)
from agents.model import STAND_IN_MODEL, ModelNoAnswer, ModelRejected, ModelRetryable

# A document and a section as they were read are the Owner reply agent's
# own, and so are the rule of what is in force and the words around them.
from agents.owner_reply import DocumentGiven, SectionGiven, in_force
from agents.owner_reply_model import (
    DOCUMENT_CLOSE,
    DOCUMENT_LINE,
    DOCUMENT_OPEN,
    DOCUMENTS_CLOSE,
    DOCUMENTS_OPEN,
    HEADING_LINE,
    KIND_LINE,
    SECTION_CLOSE,
    SECTION_LINE,
    SECTION_OPEN,
    TITLE_LINE,
    DocumentSent,
    SectionSent,
)
from agents.quoting import one_spaced, stands_in
from onboarding import reading_log, standing
from onboarding.models import NEEDS_PERSON, READ, AssociationRule, SheetRequest
from onboarding.rules import (
    DENIAL_NOT_QUOTED,
    GROUPS,
    LEASE_RULE,
    NO_RULE,
    OTHER,
    RULE_NAMES,
    RULES,
    SHORT_TERM_RULE,
    VALUE_NOT_QUOTED,
    WRONG_KIND,
    Kind,
    Value,
    rule_of,
    rules_of,
    same_value,
    sentences_held,
    split_quotation,
    why_not_held,
)
from tenancy.context import set_company

# Why no request is built, in the order they are tried, what one that is too
# large is recorded as, and what a reply that is no answer is.
NOTHING_TO_SEND = "nothing_to_send"
TAG_IN_TEXT = "tag_in_text"
TOO_LARGE = "too_large"
INVALID_ANSWER = "invalid_answer"

# The rules an entry is dropped by, in the order they are tried. Of the
# first three no sentence is kept: it stands nowhere, or nowhere that is
# known. Of the last three it is.
UNKNOWN_RULE = "unknown_rule"
UNKNOWN_SOURCE = "unknown_source"
FALSE_QUOTATION = "false_quotation"
DROP_RULES = (
    UNKNOWN_RULE,
    UNKNOWN_SOURCE,
    FALSE_QUOTATION,
    WRONG_KIND,
    VALUE_NOT_QUOTED,
    DENIAL_NOT_QUOTED,
)

# The most entries of a reply. One that holds more is no answer.
MAX_ENTRIES = 100
# The largest request that is sent, in bytes, as the homeowner assistant's,
# and what its body holds beside the documents, and more: the instructions,
# the schema and the names of the API's fields.
MAX_REQUEST_BYTES = 200_000
FRAME_ALLOWANCE_BYTES = 20_000


# --- What a model returns ------------------------------------------------------------

# The docstring of each class below, and the description of each field, is
# written for the model: the third build sends the schema of `SheetReading`.
# The schema holds no length and no count, so that one entry too many does
# not lose the call before code has seen it.


class _Read(BaseModel):
    model_config = ConfigDict(extra="forbid")


class FoundRead(_Read):
    """One sentence that states one rule."""

    rule: str = Field(description="The name of the rule, from the list.")
    document: str = Field(description="The reference of the document.")
    section: str = Field(description="The number of the section.")
    quotation: str = Field(
        description="The sentence that states the rule, exactly as it stands."
    )
    kind: Kind = Field(
        description=(
            "What the value is. no_rule where the sentence says that no rule is "
            "set. other where it states the rule in a form no kind holds."
        )
    )
    number: int | None = Field(
        description=(
            "The number of a value that is one: cents for an amount, 1 to 12 for "
            "a month. Otherwise null."
        )
    )
    choice: str | None = Field(
        description="With kind choice: one of the rule's choices. Otherwise null."
    )


class SheetReading(_Read):
    """Every sentence of the documents that states one of the rules."""

    found: list[FoundRead]


# --- The request ---------------------------------------------------------------------

# The six tags of the frame. A text that holds one of them, letter for
# letter, cannot be marked as data between them.
TAGS = (
    DOCUMENTS_OPEN,
    DOCUMENTS_CLOSE,
    DOCUMENT_OPEN,
    DOCUMENT_CLOSE,
    SECTION_OPEN,
    SECTION_CLOSE,
)


def holds_a_tag(text: str) -> bool:
    """Whether a text holds one of the six tags of the frame, letter for
    letter. The tags are no fence, and what holds is the check of a reply."""
    return any(tag in text for tag in TAGS)


@dataclass(frozen=True)
class SheetModelRequest:
    """Everything one call is built from: the documents in the order they
    were handed in, each with its sections in force."""

    prompt_version: str
    documents: tuple[DocumentSent, ...]
    # What the call is for, as the spend ledger records it. It is never sent.
    purpose: Mapping[str, str]

    def document(self, reference: str) -> DocumentSent | None:
        """The document that was sent under that reference, or None."""
        return next(
            (
                document
                for document in self.documents
                if document.reference == reference
            ),
            None,
        )

    @property
    def sections_sent(self) -> int:
        """How many sections in force the request holds."""
        return sum(len(document.sections) for document in self.documents)


def why_not_sent(documents: Sequence[DocumentGiven]) -> str | None:
    """Why no request is built, or None where one is. The first of two that
    holds: `nothing_to_send`, the association has no section in force;
    `tag_in_text`, the title of a document that would be sent, or a number, a
    heading or a body of its sections in force, holds one of the frame's tags
    as written."""
    sent = [document for document in documents if in_force(document)]
    if not sent:
        return NOTHING_TO_SEND
    texts = []
    for document in sent:
        texts.append(document.title)
        for section in in_force(document):
            texts += [section.number, section.heading, section.body]
    return TAG_IN_TEXT if any(map(holds_a_tag, texts)) else None


def build_request(
    documents: Sequence[DocumentGiven],
    *,
    purpose: Mapping[str, str] | None = None,
    prompt: str = STAND_IN_MODEL,
) -> SheetModelRequest:
    """The request for one association's documents as they were read: a plain
    function that reads no database.

    It names what a request holds: each document that has a section in force,
    in the order handed in, under the reference `D` and its place among those
    that are sent, counted from 1, with its kind, its title and its sections
    in force. Nothing else: no owner, no home, no figure of the books and
    nothing the product has recorded. A section an amendment replaced is not
    sent, so an entry that cites it names no source.

    Raises ValueError where `why_not_sent` gives a reason. A request that is
    too large is built, and `is_too_large` tells it."""
    reason = why_not_sent(documents)
    if reason is not None:
        raise ValueError(f"no request is built for these documents: {reason}")
    sent: list[DocumentSent] = []
    for document in documents:
        sections = in_force(document)
        if not sections:
            continue
        sent.append(
            DocumentSent(
                reference=f"D{len(sent) + 1}",
                id=document.id,
                kind=document.kind,
                title=document.title,
                sections=tuple(
                    SectionSent(section.number, section.heading, section.body)
                    for section in sections
                ),
            )
        )
    return SheetModelRequest(
        prompt_version=prompt,
        documents=tuple(sent),
        purpose={} if purpose is None else purpose,
    )


def documents_text(request: SheetModelRequest) -> str:
    """The association's documents as they are sent, byte for byte as the
    homeowner assistant sends the same documents."""
    lines = [DOCUMENTS_OPEN]
    for document in request.documents:
        lines.append(DOCUMENT_LINE.format(reference=document.reference))
        lines.append(KIND_LINE.format(kind=document.kind))
        lines.append(TITLE_LINE.format(title=document.title))
        for section in document.sections:
            lines.append(SECTION_LINE.format(number=section.number))
            lines.append(HEADING_LINE.format(heading=section.heading))
            lines.append(section.body)
            lines.append(SECTION_CLOSE)
        lines.append(DOCUMENT_CLOSE)
    lines.append(DOCUMENTS_CLOSE)
    return "\n".join(lines)


def request_bytes(request: SheetModelRequest) -> int:
    """At least how many bytes the body of a request takes, worked out with
    no client: the documents as JSON writes them, and a fixed allowance for
    everything else."""
    text = json.dumps(documents_text(request), ensure_ascii=False)
    return FRAME_ALLOWANCE_BYTES + len(text.encode("utf-8"))


def is_too_large(request: SheetModelRequest) -> bool:
    """Whether a request is over the most bytes that are sent, by the
    estimate."""
    return request_bytes(request) > MAX_REQUEST_BYTES


# --- What the check makes of a reading -----------------------------------------------


@dataclass(frozen=True)
class Source:
    """A quotation that stands in a section that was sent: the id its
    document was handed in under, the section's number, and the quotation
    with each run of white space made one space, which is then letter for
    letter the section's."""

    document_id: str
    section_number: str
    quotation: str


@dataclass(frozen=True)
class Stood:
    """An entry that passed."""

    rule: str
    value: Value
    source: Source


@dataclass(frozen=True)
class Dropped:
    """An entry that broke a rule. `rule` is None where it named none of the
    34, since the name is then the model's own word. `source` is None for the
    first three of `DROP_RULES`, since the quotation may be so too."""

    rule: str | None
    broke: str
    source: Source | None


@dataclass(frozen=True)
class Other:
    """A sentence that states a rule in a form no kind holds."""

    rule: str
    source: Source


# The state of an answer, as far as one reading says. "Recorded otherwise"
# and "Settled" rest on what a person recorded, and are worked out with the
# rows.
FOUND = "found"
NO_RULE_SET = "no_rule"
TWO_ANSWERS = "two_answers"
NOT_CERTAIN = "not_certain"
NOTHING_FOUND = "nothing_found"


@dataclass(frozen=True)
class Given:
    """One value of a rule, with each sentence that gives it, in the order of
    the documents. The first is shown."""

    value: Value
    sources: tuple[Source, ...]


@dataclass(frozen=True)
class Answer:
    """What a reading says of one rule: `given` holds one value where the
    state is `found`, `no_rule` or `not_certain`, two or more where it is
    `two_answers`, and none where nothing was found. `open` holds the
    sentences that may speak of the rule and could not be checked, which two
    answers can have as well."""

    rule: str
    state: str
    given: tuple[Given, ...] = ()
    open: tuple[Source, ...] = ()

    @property
    def value(self) -> Value | None:
        """The one value, or None where there is none or more than one."""
        return self.given[0].value if len(self.given) == 1 else None

    @property
    def sentences(self) -> frozenset[Source]:
        """Every sentence of the answer, by document, section and text: what
        tells whether a later reading brings another."""
        return frozenset(
            {*self.open, *(source for one in self.given for source in one.sources)}
        )


@dataclass(frozen=True)
class CheckedSheet:
    """What the check made of a reading: the entries that stood, those that
    were dropped and those of no kind, each in the order of the documents.
    `invalid` says that the reply held more than one may and is no answer at
    all, so that everything else is empty."""

    stood: tuple[Stood, ...] = ()
    dropped: tuple[Dropped, ...] = ()
    other: tuple[Other, ...] = ()
    invalid: bool = False

    @property
    def answers(self) -> tuple[Answer, ...]:
        """The answer of each of the 34 rules, in the table's order, or none
        where the reply is no answer."""
        if self.invalid:
            return ()
        return answers_of(self.stood, self.dropped, self.other)

    def answer(self, rule: str) -> Answer:
        """The answer of one rule."""
        return next(answer for answer in self.answers if answer.rule == rule)


def _named(text: object) -> str:
    """A field with the white space at its ends removed. A field that is
    null, or that holds no text, is empty."""
    return text.strip() if isinstance(text, str) else ""


def _source(entry: Any, request: SheetModelRequest) -> Source | str:
    """The source of an entry, held to what was sent, or the rule it
    breaks."""
    document = request.document(_named(getattr(entry, "document", None)))
    number = _named(getattr(entry, "section", None))
    section = None if document is None else document.section(number)
    if document is None or section is None:
        return UNKNOWN_SOURCE
    quotation = _named(getattr(entry, "quotation", None))
    if not stands_in(quotation, section.body):
        return FALSE_QUOTATION
    return Source(document.id, section.number, one_spaced(quotation))


def _checked(entry: Any, request: SheetModelRequest) -> Stood | Dropped | Other:
    """One entry, by the first rule it breaks."""
    rule = rule_of(_named(getattr(entry, "rule", None)))
    if rule is None:
        return Dropped(None, UNKNOWN_RULE, None)
    source = _source(entry, request)
    if isinstance(source, str):
        return Dropped(rule.name, source, None)
    kind = _named(getattr(entry, "kind", None))
    if kind == OTHER:
        return Other(rule.name, source)
    value = Value(kind, getattr(entry, "number", None), getattr(entry, "choice", None))
    body = next(
        section.body
        for document in request.documents
        if document.id == source.document_id
        for section in document.sections
        if section.number == source.section_number
    )
    broke = why_not_held(rule, value, source.quotation, body)
    if broke is not None:
        return Dropped(rule.name, broke, source)
    return Stood(rule.name, value, source)


def check_sheet(reading: SheetReading, request: SheetModelRequest) -> CheckedSheet:
    """What the runner and the eval make of a reading. One with more than a
    hundred entries is no answer, and nothing of it is kept. Of each entry
    the first rule it breaks is kept, and its sentence where that sentence
    does stand in its section. An entry that is there twice is kept once."""
    entries = list(getattr(reading, "found", None) or ())
    if len(entries) > MAX_ENTRIES:
        return CheckedSheet(invalid=True)
    order: dict[tuple[str, str], tuple[int, int, str]] = {
        (document.id, section.number): (at, place, one_spaced(section.body))
        for at, document in enumerate(request.documents)
        for place, section in enumerate(document.sections)
    }

    def place_of(one: Stood | Dropped | Other) -> tuple[int, int, int]:
        if one.source is None:
            return (len(request.documents), 0, 0)
        at, place, body = order[one.source.document_id, one.source.section_number]
        return (at, place, body.find(one.source.quotation))

    made = sorted((_checked(entry, request) for entry in entries), key=place_of)
    return CheckedSheet(
        stood=tuple(dict.fromkeys(one for one in made if isinstance(one, Stood))),
        # Two entries dropped with no sentence are two, and are counted.
        dropped=tuple(one for one in made if isinstance(one, Dropped)),
        other=tuple(dict.fromkeys(one for one in made if isinstance(one, Other))),
    )


# --- The state of each answer --------------------------------------------------------


def _rests_on(stood: Iterable[Stood]) -> set[Source]:
    """Each sentence that a value of these entries rests on. A sentence that
    was only quoted beside it is none of them."""
    held = set()
    for one in stood:
        rule = rule_of(one.rule)
        assert rule is not None
        for sentence in sentences_held(rule, one.value, one.source.quotation):
            held.add(dataclasses.replace(one.source, quotation=sentence))
    return held


def _is_within(source: Source, sentences: set[Source]) -> bool:
    """Whether every sentence of a quotation is among some sentences."""
    return all(
        dataclasses.replace(source, quotation=sentence) in sentences
        for sentence in split_quotation(source.quotation)
    )


# The one written list of what is exempt: a sentence that passed for the
# first rule and was given for the second too, as a shortest lease of months
# rules short stays out. An `other` is never exempt.
EXEMPT = {SHORT_TERM_RULE: LEASE_RULE}


def answers_of(
    stood: Sequence[Stood], dropped: Sequence[Dropped], other: Sequence[Other]
) -> tuple[Answer, ...]:
    """The answer of each of the 34 rules, from the entries as they were kept
    and in their order. It asks nothing of the documents, so that a page
    works it out from what was stored."""
    answers = []
    for name in RULE_NAMES:
        own = [one for one in stood if one.rule == name]
        given: list[tuple[Value, list[Source]]] = []
        for one in own:
            for value, sources in given:
                if same_value(value, one.value):
                    if one.source not in sources:
                        sources.append(one.source)
                    break
            else:
                given.append((one.value, [one.source]))
        accounted = _rests_on(own)
        exempt = _rests_on(one for one in stood if one.rule == EXEMPT.get(name))
        # What is open: each sentence of no kind, and each whose value did
        # not pass, but for one that is exempt. A sentence the rule's own
        # value rests on is open too where it was read a second time with
        # another value the rule can have, or as of no kind: the two readings
        # differ, and which is right the person reads. Only a kind that the
        # rule never has says nothing there.
        unsure = [one.source for one in other if one.rule == name] + [
            one.source
            for one in dropped
            if one.rule == name
            and one.source is not None
            and not _is_within(one.source, exempt)
            and not (
                one.broke == WRONG_KIND and _is_within(one.source, accounted | exempt)
            )
        ]
        answers.append(
            Answer(
                rule=name,
                state=_state([value for value, _ in given], bool(unsure)),
                given=tuple(Given(value, tuple(sources)) for value, sources in given),
                open=tuple(dict.fromkeys(unsure)),
            )
        )
    return tuple(answers)


def _state(values: Sequence[Value], is_open: bool) -> str:
    if not values:
        return NOTHING_FOUND
    if len(values) > 1:
        return TWO_ANSWERS
    if is_open:
        return NOT_CERTAIN
    return NO_RULE_SET if values[0].kind == NO_RULE else FOUND


def to_propose(checked: CheckedSheet) -> dict[str, tuple[Answer, ...]]:
    """The answers one press can confirm, by group in the sheet's order: each
    rule that was found and each that is none. What needs a person is in no
    group, and neither is what is read and never recorded."""
    answers = {answer.rule: answer for answer in checked.answers}
    groups = {
        group.name: tuple(
            answers[rule.name]
            for rule in rules_of(group.name)
            if rule.name in answers and answers[rule.name].state in (FOUND, NO_RULE_SET)
        )
        for group in GROUPS
    }
    return {name: found for name, found in groups.items() if found}


# --- What a row keeps ----------------------------------------------------------------


def stored(checked: CheckedSheet) -> dict[str, list[dict[str, Any]]]:
    """The entries as JSON holds them: those that stood, those that were
    dropped and those of no kind. Of a dropped entry with no source only the
    names are there."""
    return {
        "stood": [dataclasses.asdict(one) for one in checked.stood],
        "dropped": [dataclasses.asdict(one) for one in checked.dropped],
        "other": [dataclasses.asdict(one) for one in checked.other],
    }


def from_stored(kept: Mapping[str, Any]) -> CheckedSheet:
    """The same entries, read back from what `stored` made."""
    return CheckedSheet(
        stood=tuple(
            Stood(one["rule"], Value(**one["value"]), Source(**one["source"]))
            for one in kept["stood"]
        ),
        dropped=tuple(
            Dropped(
                one["rule"],
                one["broke"],
                None if one["source"] is None else Source(**one["source"]),
            )
            for one in kept["dropped"]
        ),
        other=tuple(
            Other(one["rule"], Source(**one["source"])) for one in kept["other"]
        ),
    )


def rules_text() -> str:
    """The list of the 34 names, one a line, with what each asks for, the
    kinds its value can have and its choices: a part of the fixed text."""
    lines = []
    for rule in RULES:
        kinds = [*rule.kinds, *([NO_RULE] if rule.may_be_none else [])]
        line = f"{rule.name}: {rule.asks} Kind: {' or '.join(kinds)}."
        # The two letters of a state need no list.
        if rule.choices and rule.name != "state":
            line += f" Choices: {', '.join(rule.choices)}."
        lines.append(line)
    return "\n".join(lines)


# --- The reader ----------------------------------------------------------------------


@dataclass(frozen=True)
class ReaderReply:
    """The reading as a reader returned it, or the reason there is none, and
    the four token counts. `reading` holds a model's own words until the
    check has read it: it is never logged, stored or put into an error."""

    reading: SheetReading | None
    no_reply: str | None
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0


class SheetReader(Protocol):
    """What the runner needs of a model, or of the stand-in for one."""

    model_id: str

    def read(self, request: SheetModelRequest) -> ReaderReply: ...


# --- The run

# The name the agent is created under, kept from staff members by
# `accounts/names.py`.
AGENT_NAME = "Onboarding agent"

# What a request is recorded as beside `TAG_IN_TEXT`, `TOO_LARGE`,
# `INVALID_ANSWER` and what a reader names itself: `READING_DISPOSITIONS` of
# `onboarding/models.py`.
USABLE = "usable"
LEVEL_OFF = "level_off"
CALL_FAILED = "call_failed"
# What moved while a request waited or was read. None of the three proposes
# anything.
DOCUMENTS_CHANGED = "documents_changed"
LEVEL_CHANGED = "level_changed"
SUPERSEDED = "superseded"

# What became of a request in a run: a reading was recorded; it had one; or
# somebody else recorded one first.
RECORDED = "recorded"
PASSED_OVER = "passed_over"
SKIPPED = "skipped"
# How the log's refusal says that a reading stands already.
ALREADY_CODES = ("already_read", "duplicate", "key_reuse_mismatch")


@dataclass(frozen=True)
class SheetDone:
    """What became of one request. `called` says that the reader was asked,
    and `stopped` why the run ends after it."""

    request_id: UUID
    state: str
    reading_id: UUID | None = None
    outcome: str | None = None
    disposition: str | None = None
    # The id of each group's proposal, by the group's name.
    proposals: Mapping[str, UUID] = dataclasses.field(default_factory=dict)
    called: bool = False
    stopped: str | None = None


def requests_to_read(company_id: UUID) -> list[UUID]:
    """The company's requests with no reading, oldest first."""
    with transaction.atomic():
        set_company(company_id)
        return list(
            SheetRequest.objects.filter(sheetreading__isnull=True)
            .order_by("id")
            .values_list("id", flat=True)
        )


def group_key(request_id: UUID, group: str) -> str:
    """The key the agent's proposal of a group is stored under."""
    return f"sheet-rules:{request_id}:{group}"


def _ended(outcome: CommandOutcome) -> str:
    """How a call ended: its error code, or the outcome where it has
    none."""
    return outcome.error_code or outcome.outcome


def _agent(company_id: UUID) -> Agent:
    """The company's agent of this name, created as the system if there is
    none. The company must be set."""
    agent = Agent.objects.filter(name=AGENT_NAME).first()
    if agent is not None:
        return agent
    outcome = reading_log.create_the_agent(company_id, AGENT_NAME)
    if outcome.outcome != "executed" or outcome.result is None:
        raise RunStopped(f"create_agent: {AGENT_NAME} {_ended(outcome)}")
    return Agent.objects.get(pk=outcome.result["agent_id"])


@dataclass(frozen=True)
class _Ground:
    """What a request is read from, taken before the call: the level the
    agent has, and what the reader is sent."""

    request: SheetRequest
    level: str
    sent: SheetModelRequest


def _request(request_id: UUID) -> SheetRequest:
    request = SheetRequest.objects.filter(pk=request_id).first()
    if request is None:
        raise RunStopped(f"{request_id} is not a sheet request of this company")
    return request


def _has_a_reading(request_id: UUID) -> bool:
    return SheetRequest.objects.filter(
        pk=request_id, sheetreading__isnull=False
    ).exists()


def _documents(association_id: UUID) -> tuple[DocumentGiven, ...]:
    return tuple(
        DocumentGiven(
            id=str(document.id),
            kind=document.kind,
            title=document.title,
            sections=tuple(
                SectionGiven(
                    section.number, section.heading, section.body, section.is_replaced
                )
                for section in document.sections
            ),
        )
        for document in papers.documents_of(association_id)
    )


def _level(request: SheetRequest) -> str:
    return autonomy_level(request.association_id, standing.RULES_COMMAND)


def _moved(request: SheetRequest) -> str | None:
    """Why a request is not read, or its reply not used, whatever it says: a
    later request of its association follows it, or its documents are not the
    ones it was asked of. The company must be set."""
    last = standing.last_request(request.association_id)
    if last is None or last.id != request.id:
        return SUPERSEDED
    if request.document_ids != standing.document_ids(request.association_id):
        return DOCUMENTS_CHANGED
    return None


def _ground(request: SheetRequest, prompt: str) -> _Ground | str:
    """What a request is read from, or what it is recorded as with no call.
    The company must be set."""
    moved = _moved(request)
    if moved is not None:
        return moved
    level = _level(request)
    if level == "off":
        return LEVEL_OFF
    documents = _documents(request.association_id)
    reason = why_not_sent(documents)
    if reason == NOTHING_TO_SEND:
        # A request names one document or more, and no document is deleted.
        raise RunStopped(f"sheet request {request.id} has no section in force")
    if reason is not None:
        return reason
    sent = build_request(documents, purpose={"request": str(request.id)}, prompt=prompt)
    return TOO_LARGE if is_too_large(sent) else _Ground(request, level, sent)


def ask_reader(
    reader: SheetReader,
    request: SheetModelRequest,
    pause: Callable[[float], None],
) -> ReaderReply | str:
    """The reader's reply, or why there is none after the last attempt. A
    failure with no answer, and a request the API refused outright, raise
    RunStopped."""
    failure = ""
    for attempt in range(MAX_ATTEMPTS):
        try:
            return reader.read(request)
        except ModelRetryable as exc:
            failure = exc.reason
            if attempt + 1 < MAX_ATTEMPTS:
                wait = max(RETRY_PAUSES[attempt], exc.retry_after or 0.0)
                pause(min(wait, RETRY_PAUSE_CAP))
        except (ModelNoAnswer, ModelRejected) as exc:
            raise RunStopped(exc.reason) from None
    return failure


class _NothingKept(Exception):
    """Raised inside a transaction of the runner to roll it back: somebody
    else recorded a reading of the request first."""


def read_sheets(
    company_id: UUID,
    request_ids: Iterable[UUID],
    reader: SheetReader,
    *,
    limit: int | None = None,
    on_read: Callable[[SheetDone], None] | None = None,
    pause: Callable[[float], None] | None = None,
    prompt: str = STAND_IN_MODEL,
) -> list[SheetDone]:
    """Answer the requests given, in their order, one call at a time, and
    return what became of each one reached. One that needs no call is
    recorded with none. The run ends once the reader was asked for as many
    requests as `limit` says. `on_read` is called as each is done. `pause`
    waits between two attempts of one call; left out, it sleeps.

    Raises RunStopped where a call brought no reply, once its request is
    recorded as one whose call failed, and where a group's rules did not end
    as a proposal, with nothing of that request recorded. A request whose
    call failed is not read again without a person's press."""
    wait = wait_between_attempts if pause is None else pause
    done: list[SheetDone] = []
    calls = 0
    for request_id in request_ids:
        if limit is not None and calls >= limit:
            break
        one = _read_one(company_id, request_id, reader, wait, prompt)
        done.append(one)
        calls += one.called
        if on_read is not None:
            on_read(one)
        if one.stopped is not None:
            raise RunStopped(one.stopped)
    return done


def record_failure(company_id: UUID, request_id: UUID, model_id: str) -> None:
    """Record a request whose reading failed inside its own press as one
    whose call failed, so that a person can ask again at once."""
    set_company(company_id)
    standing.lock_association(_request(request_id).association_id)
    _log(company_id, _agent(company_id), request_id, CALL_FAILED, model_id, model_id)


def _look(
    company_id: UUID, request_id: UUID, model_id: str, prompt: str
) -> tuple[Agent, _Ground] | SheetDone:
    """The first look at a request, in one transaction: the agent and what
    the request is read from, or what became of one that needs no call. The
    association's lock is taken first, as every command of the sheet takes
    it, and is held for this transaction alone."""
    try:
        with transaction.atomic():
            set_company(company_id)
            request = _request(request_id)
            standing.lock_association(request.association_id)
            if _has_a_reading(request_id):
                return SheetDone(request_id, PASSED_OVER)
            ground = _ground(request, prompt)
            agent = _agent(company_id)
            if isinstance(ground, _Ground):
                return agent, ground
            return _log(company_id, agent, request_id, ground, model_id, prompt)
    except _NothingKept:
        return SheetDone(request_id, SKIPPED)


def _read_one(
    company_id: UUID,
    request_id: UUID,
    reader: SheetReader,
    pause: Callable[[float], None],
    prompt: str,
) -> SheetDone:
    # 1. What the request is read from, in one transaction.
    looked = _look(company_id, request_id, reader.model_id, prompt)
    if isinstance(looked, SheetDone):
        return looked
    agent, ground = looked

    # 2. The call, with no transaction of this module open.
    reply: ReaderReply | None = None
    stopped: str | None = None
    try:
        asked = ask_reader(reader, ground.sent, pause)
    except RunStopped as exc:
        stopped = exc.reason
    else:
        if isinstance(asked, str):
            stopped = asked
        else:
            reply = asked

    # 3. The second look and the writing, in another.
    try:
        with transaction.atomic():
            set_company(company_id)
            # No document is added, no rule recorded and no later request
            # stored between this look and the commit: each takes this lock.
            standing.lock_association(ground.request.association_id)
            done = _write(company_id, agent, ground, reply, reader, prompt)
    except _NothingKept:
        done = SheetDone(request_id, SKIPPED)
    return dataclasses.replace(done, called=True, stopped=stopped)


def _write(
    company_id: UUID,
    agent: Agent,
    ground: _Ground,
    reply: ReaderReply | None,
    reader: SheetReader,
    prompt: str,
) -> SheetDone:
    """Look again, propose each group's rules as the agent, and record the
    reading as the system. The company must be set and the lock taken."""
    request = ground.request
    if _has_a_reading(request.id):
        raise _NothingKept
    checked: CheckedSheet | None = None
    disposition = _moved(request)
    if disposition is None and _level(request) != ground.level:
        disposition = LEVEL_CHANGED
    if disposition is None:
        if reply is None:
            disposition = CALL_FAILED
        elif reply.reading is None:
            disposition = reply.no_reply or INVALID_ANSWER
        else:
            checked = check_sheet(reply.reading, ground.sent)
            disposition = INVALID_ANSWER if checked.invalid else USABLE
    if checked is None or checked.invalid:
        return _log(
            company_id,
            agent,
            request.id,
            disposition,
            reader.model_id,
            prompt,
            reply=reply,
        )
    return _log(
        company_id,
        agent,
        request.id,
        disposition,
        reader.model_id,
        prompt,
        checked=checked,
        proposals=_propose(request, checked, agent),
        reply=reply,
    )


def _propose(
    request: SheetRequest, checked: CheckedSheet, agent: Agent
) -> dict[str, UUID]:
    """Propose, as the agent, one call for each group with a rule to record:
    the proposals' ids by group. A rule that needs a person is in none:
    `to_propose` holds the found and the unset rules alone, and one that a
    person typed or changed is left out here. Any other end than a proposal
    rolls back everything of the request and stops the run."""
    rows = standing.standing_rows(request.association_id)
    proposals: dict[str, UUID] = {}
    for group, answers in to_propose(checked).items():
        rules = [
            _proposed(request, answer, rows.get(answer.rule))
            for answer in answers
            if answer.value is not None
            and standing.left_to_propose(answer.value, rows.get(answer.rule))
        ]
        if not rules:
            continue
        outcome = execute(
            standing.RULES_COMMAND,
            {"association_id": str(request.association_id), "rules": rules},
            group_key(request.id, group),
            Actor.for_agent(agent),
        )
        if outcome.outcome != "proposed" or outcome.result is None:
            raise RunStopped(
                f"{standing.RULES_COMMAND} ended {_ended(outcome)} for sheet "
                f"request {request.id}, where the agent may only propose; "
                "nothing of it is kept"
            )
        proposals[group] = UUID(outcome.result["proposal_id"])
    return proposals


def _proposed(
    request: SheetRequest, answer: Answer, row: AssociationRule | None
) -> dict[str, Any]:
    """One rule of a proposal: the value, the first sentence that gives it,
    the request it answers and the row that stands."""
    given = answer.given[0]
    source = given.sources[0]
    return {
        "rule": answer.rule,
        "value": {
            "kind": given.value.kind,
            "number": given.value.number,
            "choice": given.value.choice,
            "text": None,
        },
        "source": {
            "document_id": source.document_id,
            "section_number": source.section_number,
            "quotation": source.quotation,
        },
        "sheet_request_id": str(request.id),
        "stands_id": None if row is None else str(row.id),
    }


def _log(
    company_id: UUID,
    agent: Agent,
    request_id: UUID,
    disposition: str,
    model_id: str,
    prompt: str,
    *,
    checked: CheckedSheet | None = None,
    proposals: Mapping[str, UUID] | None = None,
    reply: ReaderReply | None = None,
) -> SheetDone:
    """Record what became of a request."""
    outcome = READ if disposition == USABLE else NEEDS_PERSON
    kept = {} if checked is None else stored(checked)
    logged = reading_log.log_reading(
        company_id,
        {
            "request_id": str(request_id),
            "agent_id": str(agent.id),
            "outcome": outcome,
            "disposition": disposition,
            **kept,
            "proposals": {
                group: str(proposal_id)
                for group, proposal_id in (proposals or {}).items()
            },
            "model": model_id,
            # The stand-in is sent no fixed text and goes by its own name.
            "prompt_version": STAND_IN_MODEL if model_id == STAND_IN_MODEL else prompt,
            "input_tokens": 0 if reply is None else reply.input_tokens,
            "output_tokens": 0 if reply is None else reply.output_tokens,
            "cache_read_tokens": 0 if reply is None else reply.cache_read_tokens,
            "cache_write_tokens": 0 if reply is None else reply.cache_write_tokens,
        },
    )
    if logged.outcome != "executed" or logged.result is None:
        if logged.error_code in ALREADY_CODES:
            raise _NothingKept
        raise RunStopped(f"log_sheet_reading: {request_id} {_ended(logged)}")
    return SheetDone(
        request_id=request_id,
        state=RECORDED,
        reading_id=UUID(logged.result["reading_id"]),
        outcome=outcome,
        disposition=disposition,
        proposals=dict(proposals or {}),
    )
