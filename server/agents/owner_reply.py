"""The Owner reply agent: what a request holds, what of a reply is usable,
and the runner that drafts replies to owners' emails, one model call each
unless an answer is asked for again
(docs/specs/m4-2-2-owner-reply-agent.md,
docs/specs/m4-2-3-owner-reply-repair.md).

`draft_replies(company_id, email_ids, model)` is the runner's one entry
point. It drafts exactly the emails it is given, and passes over, saying
why, one that code cannot place in one association, one that is finished
or drafted already, and one for which nothing can be sent. Nothing is
stored about work to do: a person, a script or the worker
(`server/agents/work.py`) runs it, through `manage.py
draft_owner_replies` or the seed.

A run is made with a repair or with none. With none, which is how the
loop is switched off, an email gets one call, and this module imports
nothing of the graph. With one, an answer that the checks left out is
asked for once more, for at most three answers of a reply, by the graph
of `agents/owner_reply_graph.py`, and what comes back is held by the same
checks. The stand-in is never asked again.

The agent proposes and no more. It calls `finalize_owner_reply`, which no
agent can carry out at any level, and a person finalizes what an owner is
told: where a call of it ends `executed` all the same, the runner rolls
everything of that email back and stops. Code, and never the model or an
email's text, says which association and which home an email is about,
by the one rule of `correspondence/sender.py`, asked through
`correspondence/drafting.py`. The model is sent a home's figures only
where the sender's address is on the record of someone who owns exactly
that one home today, and nothing of any other home or person.

The company fence is set per transaction, so the runner works in short
transactions with the company set in each: one to read the email, its
sender, the documents and the home's sheet, none while the model is
called, and one to write. The writing transaction reads again what the
first read: a reply that no longer holds is thrown away, nothing is
written, and a later run takes the email up afresh. Nothing here locks a
row: the app role may not update these tables, and what two writers may
not both do is held by the unique keys.

This module joins the files that may build the system actor: the system
records what the agent did, through `log_owner_reply_draft`, which no
agent and no staff member may call. The seeding command gets the actor
from here.

`build_request` is the one place that says what a request holds: the
email's day, subject and text, the sections in force of the association's
documents and, where they are handed in, the six figures of the sender's
home. It reads no database: the runner hands it what it read, and the
eval what a golden case and the world's files hold.

`check_reply` is the one place that says what of a reply is usable. The
model is not trusted. A part reaches a person only if it cites what the
model was sent, quotes each section it cites in whole sentences, word for
word, states each figure it cites under that figure's own name, and holds
no digit that is not quoted, a cited figure's or a cited section's
number. A part that breaks a rule is left out alone and listed, so that
one slip costs one answer; a reply that leaves nothing usable goes to a
person. It reads no database either, and nothing in an email can reach a
command except through the fields it has checked.

What the checks do not hold: that the quoted sentence answers the
question, and that the answer's own words say what the quotation says. A
person reads the two, and the eval grades the first.
"""

import dataclasses
import os
import re
import unicodedata
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from django.db import transaction
from pydantic import ValidationError

from actions.actor import Actor
from actions.execute import CommandOutcome, execute
from actions.models import Agent

# The switch is read on its module when a run starts.
from agents import owner_reply_repair, papers
from agents.invoice import (
    MAX_ATTEMPTS,
    RETRY_PAUSE_CAP,
    RETRY_PAUSES,
    RunStopped,
    wait_between_attempts,
)
from agents.model import (
    STAND_IN_MODEL,
    TOO_LARGE,
    ModelNoAnswer,
    ModelRejected,
    ModelRetryable,
)
from agents.owner_reply_model import (
    CURRENT_OWNER_REPLY_PROMPT,
    QUOTATION_MARKS,
    DocumentSent,
    DraftPart,
    EmailSent,
    OwnerReply,
    OwnerReplyDraft,
    OwnerReplyModel,
    OwnerReplyPrompt,
    OwnerReplyRequest,
    SectionSent,
    documents_text,
    holds_a_tag,
    outside_quotations,
    quotations_of,
    stands_in,
)
from agents.owner_reply_repair import (
    FROM_THE_SWITCH,
    MENDED,
    FromTheSwitch,
    OwnerRepairModel,
    Repair,
    RepairMade,
    runs_with,
    why_the_loop_cannot_run,
)
from correspondence import drafting, sender

# What stops a reply, and the home's sheet, are each reached on their
# module at the time they are asked.
from correspondence import rules as reply_rules
from correspondence import sheet as home_sheets
from correspondence.commands.finalize_owner_reply import ReplyPartPayload
from correspondence.models import (
    MAX_ANSWER_LENGTH,
    MAX_DRAFT_REASON_LENGTH,
    MAX_LEFT_OPEN,
    MAX_OPEN_POINT_LENGTH,
    MAX_PARTS,
    MAX_POINT_LENGTH,
    MAX_SOURCES,
    OwnerEmail,
)
from correspondence.sheet import FIGURE_TEXTS, Figure
from correspondence.status import owner_emails_with_status

# The portal's date is reached on its module at the time it is asked.
from portal import ownership
from tenancy.context import set_company

AGENT_NAME = "Owner reply agent"
FINALIZE_COMMAND = "finalize_owner_reply"
LOG_COMMAND = "log_owner_reply_draft"

# The outcome of a draft, and what it came to: the ten dispositions of
# `correspondence/models.py`, `drafted` with `proposed` and every other
# with `needs_person`.
PROPOSED = "proposed"
NEEDS_PERSON = "needs_person"
DRAFTED = "drafted"
NOTHING_TO_CITE = "nothing_to_cite"
NOTHING_USABLE = "nothing_usable"
INVALID_ANSWER = "invalid_answer"
TAG_IN_TEXT = "tag_in_text"
BLOCKED = "blocked"

# The reasons the system writes for a person, each kept in the draft's
# row and shown as text. None holds a character of an email or of a
# reply. The reason of a blocked draft is `BLOCKED_REASON` and then how
# the call that was not taken ended.
REASONS = {
    NOTHING_TO_CITE: "the reply held no answer",
    NOTHING_USABLE: "no answer of the reply could be used",
    INVALID_ANSWER: "the reply held more than a draft may",
    "refused": "the model declined to answer",
    "truncated": "the reply was cut short",
    "unparsed": "the reply could not be read",
    TOO_LARGE: "the request was too large to send",
    TAG_IN_TEXT: "the email holds a line that is never sent",
}
BLOCKED_REASON = "the proposal was not taken: "

# Why nothing is sent for an email, of what would be sent: the association
# has no section in force and no sheet can be sent; a document that would
# be sent holds a tag of the frame as written; or the email's own text
# does.
NOTHING_TO_SEND = "nothing_to_send"
TAG_IN_DOCUMENT = "tag_in_document"

# The ten rules a part can break, by name, in the order they are tried:
# `UNUSABLE_PART_RULES` of `correspondence/models.py`.
UNUSABLE_TEXT = "unusable_text"
NO_SOURCE = "no_source"
MALFORMED_SOURCE = "malformed_source"
UNKNOWN_SOURCE = "unknown_source"
UNPAIRED_QUOTATION = "unpaired_quotation"
FALSE_QUOTATION = "false_quotation"
UNQUOTED_SECTION = "unquoted_section"
FIGURE_NOT_STATED = "figure_not_stated"
UNCITED_FIGURE = "uncited_figure"
STRAY_DIGIT = "stray_digit"

SECTION = "section"
FIGURE = "figure"


# --- The request ---------------------------------------------------------------------


@dataclass(frozen=True)
class SectionGiven:
    """One section of a document as it was read, with whether an
    amendment has replaced it."""

    number: str
    heading: str
    body: str
    is_replaced: bool = False


@dataclass(frozen=True)
class DocumentGiven:
    """One document of the association as it was read, with every section
    of it. `id` is what whoever read it knows it by, as text: the id of
    its row for the runner, and its key in the world's file for the eval.
    It is never sent."""

    id: str
    kind: str
    title: str
    sections: tuple[SectionGiven, ...]


def in_force(document: DocumentGiven) -> tuple[SectionGiven, ...]:
    """The sections of a document that no amendment has replaced."""
    return tuple(section for section in document.sections if not section.is_replaced)


def why_not_sent(
    email: EmailSent,
    documents: Sequence[DocumentGiven],
    figures: Sequence[Figure] | None,
) -> str | None:
    """Why no request is sent for an email, of what the request would
    hold, or None where one is sent. The first of three that holds:
    `nothing_to_send`, the association has no section in force and no
    figure is handed in; `tag_in_document`, a section's number, heading or
    body that would be sent, or the title of its document, holds one of
    the frame's tags as written; `tag_in_text`, the email's subject or
    body does."""
    sent = [document for document in documents if in_force(document)]
    # A sheet with no figure is no sheet.
    if not sent and not figures:
        return NOTHING_TO_SEND
    for document in sent:
        texts = [document.title]
        for section in in_force(document):
            texts += [section.number, section.heading, section.body]
        if any(holds_a_tag(text) for text in texts):
            return TAG_IN_DOCUMENT
    if holds_a_tag(email.subject) or holds_a_tag(email.body):
        return TAG_IN_TEXT
    return None


def build_request(
    email: EmailSent,
    documents: Sequence[DocumentGiven],
    figures: Sequence[Figure] | None,
    *,
    purpose: dict[str, str] | None = None,
    prompt: OwnerReplyPrompt = CURRENT_OWNER_REPLY_PROMPT,
) -> OwnerReplyRequest:
    """The request for one email: a plain function of the email's day,
    subject and body, the association's documents as they were read and
    the figures of the sender's home, or None, which reads no database.
    The runner hands it what it read, and the eval what a golden case and
    the world's files hold.

    It names what a request holds. Of the email: the received day, the
    subject and the body. Of the documents: each one that has a section
    in force, in the order handed in, under the reference `D` and its
    place among those that are sent, counted from 1, with its kind, its
    title and its sections in force. A replaced section is not sent, and
    neither is a document all of whose sections are replaced. Of the
    account: the figures handed in, in their order, or none. Nothing
    else: no sender's line, no person, no home's label and no other home.

    Raises ValueError where `why_not_sent` gives a reason: such a request
    is never built."""
    reason = why_not_sent(email, documents, figures)
    if reason is not None:
        raise ValueError(f"no request is sent for this email: {reason}")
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
    return OwnerReplyRequest(
        prompt=prompt,
        documents=tuple(sent),
        figures=tuple(figures) if figures else None,
        email=email,
        purpose={} if purpose is None else purpose,
    )


# --- Checking a reply, with no database ----------------------------------------------


@dataclass(frozen=True)
class CheckedSource:
    """A source of a usable part, held to what was sent: a section by the
    id its document was handed in under, its document's reference, its
    number and its body as sent; or a figure by its name, with the text
    and the value the sheet gave."""

    kind: str
    document_id: str | None = None
    reference: str | None = None
    section: str | None = None
    body: str | None = None
    figure: str | None = None
    text: str | None = None
    value: str | None = None

    @property
    def statement(self) -> str:
        """A figure as the sheet states it: its text, a colon, one space
        and its value."""
        return f"{self.text}: {self.value}"

    def as_payload(self) -> dict[str, Any]:
        """The source as `finalize_owner_reply` takes it."""
        if self.kind == SECTION:
            return {
                "kind": SECTION,
                "document_id": self.document_id,
                "section": self.section,
            }
        return {"kind": FIGURE, "figure": self.figure, "value": self.value}


@dataclass(frozen=True)
class CheckedPart:
    """A part the checks passed: its place in the reply, counted from 1,
    its point and its answer with the white space at their ends removed,
    and its sources."""

    place: int
    point: str
    answer: str
    sources: tuple[CheckedSource, ...]

    @property
    def cites_a_figure(self) -> bool:
        return any(source.kind == FIGURE for source in self.sources)

    @property
    def quotations(self) -> list[str]:
        """The quotations of the answer, in order. A usable part's marks
        pair."""
        return quotations_of(self.answer) or []

    def quotations_in(self, source: CheckedSource) -> list[str]:
        """The quotations of the answer that stand in a cited section's
        body: what the grading asks, to tell whether the sentence that was
        quoted from a section holds a clause. None stands in a figure."""
        if source.kind != SECTION or source.body is None:
            return []
        return [
            quotation
            for quotation in self.quotations
            if stands_in(quotation, source.body)
        ]

    def as_payload(self) -> dict[str, Any]:
        """The part as `finalize_owner_reply` takes it."""
        return {
            "point": self.point,
            "answer": self.answer,
            "sources": [source.as_payload() for source in self.sources],
        }


@dataclass(frozen=True)
class Unusable:
    """A part that was left out: its place in the reply, counted from 1,
    the first rule it broke, and its point where that is a usable text."""

    part: int
    rule: str
    point: str | None

    def as_payload(self) -> dict[str, Any]:
        """The entry as `log_owner_reply_draft` takes it."""
        return {"part": self.part, "rule": self.rule, "point": self.point}


@dataclass(frozen=True)
class Checked:
    """What the check made of a reply: what it came to, the reason kept
    where it goes to a person, the parts that passed, the parts that were
    left out and the usable points the reply left open. A reply that was
    no draft holds none of the three."""

    disposition: str
    reason: str | None = None
    parts: tuple[CheckedPart, ...] = ()
    unusable: tuple[Unusable, ...] = ()
    left_open: tuple[str, ...] = ()

    @property
    def outcome(self) -> str:
        """`proposed` for a draft with a usable part, else `needs_person`."""
        return PROPOSED if self.disposition == DRAFTED else NEEDS_PERSON

    @property
    def is_draft(self) -> bool:
        """Whether the reply was a draft: it was read, and held no more
        than a draft may. A draft with no part, or with none usable, is
        one."""
        return self.disposition in (DRAFTED, NOTHING_TO_CITE, NOTHING_USABLE)

    @property
    def cites_a_figure(self) -> bool:
        """Whether a usable part cites a figure of the account."""
        return any(part.cites_a_figure for part in self.parts)


# The classes of character no text of a reply may hold: control and format
# characters, surrogates, and the two separators of lines and paragraphs.
# An answer is one paragraph, with no line break of any kind; a NUL
# character and half of a surrogate pair could not be stored at all.
_NOT_IN_A_TEXT = ("Cc", "Cf", "Cs", "Zl", "Zp")
# The classes of a digit: decimal digits, letter numbers and other
# numbers, a superscript two and a vulgar half among them.
_DIGITS = ("Nd", "Nl", "No")
# How code begins the line it writes under an answer, in lower case. A
# window can wrap an answer so that a line begins there.
_SOURCE_LINE = "source:"


def is_digit(character: str) -> bool:
    """Whether a character is a digit by the check's rule: one of
    Unicode's categories `Nd`, `Nl` and `No`."""
    return unicodedata.category(character) in _DIGITS


def _stripped(text: object) -> str:
    """A text with the white space at its two ends removed, as a command's
    payload removes it. Anything that is no text is empty."""
    return text.strip() if isinstance(text, str) else ""


def usable_text(text: object, most: int) -> str | None:
    """A text of a reply with the white space at its ends removed, where
    it is usable: 1 to `most` characters, none of them a control or a
    format character, a surrogate or a separator of lines or paragraphs.
    None for any other, and for what is no text."""
    stripped = _stripped(text)
    if not 1 <= len(stripped) <= most:
        return None
    if any(unicodedata.category(character) in _NOT_IN_A_TEXT for character in stripped):
        return None
    return stripped


def usable_point(text: object, most: int = MAX_POINT_LENGTH) -> str | None:
    """A point, or an entry of what a reply left open, where it is usable:
    a usable text that holds no quotation mark and no digit. They are a
    model's words shown to the staff beside the form, and so are held more
    closely than an answer."""
    stripped = usable_text(text, most)
    if stripped is None:
        return None
    if any(
        character in QUOTATION_MARKS or is_digit(character) for character in stripped
    ):
        return None
    return stripped


def usable_answer(text: object) -> str | None:
    """An answer where it is a usable text: 1 to 4,000 characters on one
    line, which nowhere holds the word "Source" and a colon, in any letter
    case."""
    stripped = usable_text(text, MAX_ANSWER_LENGTH)
    if stripped is None or _SOURCE_LINE in stripped.lower():
        return None
    return stripped


def _sources(part: DraftPart) -> list[Any]:
    """A part's sources as a list, whatever a reply that was written out
    holds in their place."""
    sources = part.sources
    return list(sources) if isinstance(sources, (list, tuple)) else []


def _source_key(source: Any) -> tuple[str, ...] | None:
    """What a source names, with the white space at the ends of each name
    removed, as the lender's checks hold a source: a section by its
    document's reference and its number, a figure by its name. None for a
    source that lacks a name of its kind, or whose kind is neither."""
    kind = getattr(source, "kind", None)
    if kind == SECTION:
        reference = _stripped(getattr(source, "document", None))
        number = _stripped(getattr(source, "section", None))
        return (SECTION, reference, number) if reference and number else None
    if kind == FIGURE:
        name = _stripped(getattr(source, "figure", None))
        return (FIGURE, name) if name else None
    return None


def _sent(key: tuple[str, ...], request: OwnerReplyRequest) -> CheckedSource | None:
    """A source held to what was sent, or None where the request holds no
    such document, no such section of it, or no such figure: every figure
    where no sheet was sent."""
    if key[0] == SECTION:
        document = request.document(key[1])
        section = None if document is None else document.section(key[2])
        if document is None or section is None:
            return None
        return CheckedSource(
            kind=SECTION,
            document_id=document.id,
            reference=document.reference,
            section=section.number,
            body=section.body,
        )
    figure = request.figure(key[1])
    if figure is None:
        return None
    return CheckedSource(
        kind=FIGURE, figure=figure.name, text=figure.text, value=figure.value
    )


def _places(text: str, found: str) -> list[int]:
    """Every place a text is found in another, those that overlap among
    them."""
    places = []
    place = text.find(found)
    while place != -1:
        places.append(place)
        place = text.find(found, place + 1)
    return places


def _section_number_places(stretch: str, number: str) -> list[int]:
    """The places in a stretch of an answer where a section's number
    stands as one: directly after the word `section`, in any letter case,
    and one space, where the character after the number is no digit and
    is no point that a digit follows. So `14.3`, `4.35` and `4.3.1` are
    not taken for the section `4.3`, and neither is `4.3` with no such
    word before it. The word stands by itself: no letter and no digit
    stands directly before it."""
    places = []
    for match in re.finditer(rf"(?i:section) {re.escape(number)}", stretch):
        before = stretch[match.start() - 1 : match.start()]
        if before.isalnum():
            continue
        after = stretch[match.end() : match.end() + 1]
        then = stretch[match.end() + 1 : match.end() + 2]
        if after and is_digit(after):
            continue
        if after == "." and then and is_digit(then):
            continue
        places.append(match.end() - len(number))
    return places


def _holds_a_stray_digit(
    stretch: str, figures: Sequence[CheckedSource], numbers: Sequence[str]
) -> bool:
    """Whether a stretch of an answer outside its quotations holds a digit
    that is neither within a cited figure's value, where that value stands
    after its figure's text, a colon and a space, nor within a cited
    section's number, where that number stands as one."""
    accounted: set[int] = set()
    for figure in figures:
        statement = figure.statement
        value = len(str(figure.value))
        for place in _places(stretch, statement):
            end = place + len(statement)
            accounted.update(range(end - value, end))
    for number in numbers:
        for place in _section_number_places(stretch, number):
            accounted.update(range(place, place + len(number)))
    return any(
        is_digit(character) and place not in accounted
        for place, character in enumerate(stretch)
    )


def broken_rule(part: DraftPart, request: OwnerReplyRequest) -> str | None:
    """The first rule a part breaks, in the order of
    `UNUSABLE_PART_RULES`, or None for a part that is usable. So a part
    that cites a section that was not sent and holds a stray digit breaks
    `unknown_source`."""
    # 1. The point or the answer is no usable text.
    answer = usable_answer(part.answer)
    if usable_point(part.point) is None or answer is None:
        return UNUSABLE_TEXT
    # 2. The part has no source.
    sources = _sources(part)
    if not sources:
        return NO_SOURCE
    # 3. A source that lacks a name of its kind, a kind that is neither,
    # more sources than a part may hold, or one source twice.
    keys = [_source_key(source) for source in sources]
    named = [key for key in keys if key is not None]
    if (
        len(named) != len(keys)
        or len(keys) > MAX_SOURCES
        or len(set(named)) != len(named)
    ):
        return MALFORMED_SOURCE
    # 4. A document that was not sent, a section that document was not
    # sent with, or a figure that is not on the sheet that was sent.
    sent = [_sent(key, request) for key in named]
    cited = [source for source in sent if source is not None]
    if len(cited) != len(sent):
        return UNKNOWN_SOURCE
    sections = [source for source in cited if source.kind == SECTION]
    figures = [source for source in cited if source.kind == FIGURE]
    # 5. The quotation marks do not pair.
    quotations = quotations_of(answer)
    outside = outside_quotations(answer)
    if quotations is None or outside is None:
        return UNPAIRED_QUOTATION
    # 6. A quotation that stands in none of the sections the part cites.
    bodies = [str(section.body) for section in sections]
    if any(
        not any(stands_in(quotation, body) for body in bodies)
        for quotation in quotations
    ):
        return FALSE_QUOTATION
    # 7. A cited section in which no quotation stands.
    if any(
        not any(stands_in(quotation, body) for quotation in quotations)
        for body in bodies
    ):
        return UNQUOTED_SECTION
    # 8. A cited figure that the answer does not state as the sheet does,
    # outside the quotations. Each stretch between quotations is read by
    # itself: nothing joins across a quotation.
    if any(
        not any(figure.statement in stretch for stretch in outside)
        for figure in figures
    ):
        return FIGURE_NOT_STATED
    # 9. The text of one of the sheet's six figures and a colon, outside
    # the quotations, where the part does not cite that figure. The six
    # texts are the sheet's own, whether or not a sheet was sent.
    cited_names = {figure.figure for figure in figures}
    if any(
        f"{text}:" in stretch
        for name, text in FIGURE_TEXTS.items()
        if name not in cited_names
        for stretch in outside
    ):
        return UNCITED_FIGURE
    # 10. A digit outside the quotations that is neither a cited figure's
    # value nor a cited section's number.
    numbers = [str(section.section) for section in sections]
    if any(_holds_a_stray_digit(stretch, figures, numbers) for stretch in outside):
        return STRAY_DIGIT
    return None


def _checked(place: int, part: DraftPart, request: OwnerReplyRequest) -> CheckedPart:
    """A usable part as it is proposed: its texts with the white space at
    their ends removed, and each source as it was sent."""
    sources = []
    for source in _sources(part):
        key = _source_key(source)
        sent = None if key is None else _sent(key, request)
        if sent is None:
            raise ValueError("a part that is usable cites only what was sent")
        sources.append(sent)
    return CheckedPart(
        place=place,
        point=_stripped(part.point),
        answer=_stripped(part.answer),
        sources=tuple(sources),
    )


def check_draft(draft: OwnerReplyDraft, request: OwnerReplyRequest) -> Checked:
    """What can be checked from a reply that is a draft and from what was
    sent.

    The reply as a whole: one with more than 12 parts, or more than 5
    points left open, is no draft, and nothing of it is kept.

    Each part: a part that breaks a rule is left out and listed, with its
    place, the first rule it broke and its point where that is a usable
    text. An entry of what was left open that is no usable text is left
    out, and nothing else of the reply changes.

    Then: a draft with a usable part is `drafted`; one with no part at all
    is `nothing_to_cite`; and one whose parts all broke a rule is
    `nothing_usable`. The last two go to a person, and still hold the
    parts that were left out and the usable points left open."""
    parts = list(draft.parts) if isinstance(draft.parts, (list, tuple)) else []
    left = list(draft.left_open) if isinstance(draft.left_open, (list, tuple)) else []
    if len(parts) > MAX_PARTS or len(left) > MAX_LEFT_OPEN:
        return Checked(INVALID_ANSWER, REASONS[INVALID_ANSWER])
    usable: list[CheckedPart] = []
    unusable: list[Unusable] = []
    for place, part in enumerate(parts, start=1):
        rule = broken_rule(part, request)
        if rule is None:
            usable.append(_checked(place, part, request))
        else:
            unusable.append(Unusable(place, rule, usable_point(part.point)))
    left_open = tuple(
        text
        for text in (usable_point(entry, MAX_OPEN_POINT_LENGTH) for entry in left)
        if text is not None
    )
    if usable:
        disposition = DRAFTED
    elif not parts:
        disposition = NOTHING_TO_CITE
    else:
        disposition = NOTHING_USABLE
    return Checked(
        disposition=disposition,
        reason=REASONS.get(disposition),
        parts=tuple(usable),
        unusable=tuple(unusable),
        left_open=left_open,
    )


def check_reply(reply: OwnerReply, request: OwnerReplyRequest) -> Checked:
    """What the runner and the eval make of a reply: a draft to propose,
    or an email for a person. A refusal, a reply cut off for length, a
    reply that does not parse and a request that was too large to send
    are no drafts."""
    if reply.draft is None:
        kind = reply.no_draft or "unparsed"
        return Checked(kind, REASONS[kind])
    return check_draft(reply.draft, request)


# --- What became of an email ---------------------------------------------------------

# The states of an email a run was given. `recorded`: a draft was logged,
# for an email that was sent, and for one whose own text holds a tag,
# which is recorded as needing a person with no call. `passed_over`:
# something stood in the way before any call; nothing was written and the
# email stays new. `left`: the model's call failed after its last attempt;
# nothing was written, and a later run takes the email up. `thrown_away`:
# the reply no longer held when it was to be written; nothing was written,
# and a later run takes the email up afresh. `skipped`: the email gained a
# draft or was finished in the moment the log was sent; nothing of this
# run was kept, its proposal included.
RECORDED = "recorded"
PASSED_OVER = "passed_over"
LEFT = "left"
THROWN_AWAY = "thrown_away"
SKIPPED = "skipped"
STATES = (RECORDED, PASSED_OVER, LEFT, THROWN_AWAY, SKIPPED)

# Why an email is passed over, in the order it is asked: the four of
# `correspondence/drafting.py`, which the email's reading asks too, and
# then the two of what would be sent.
GONE = drafting.GONE
NO_ASSOCIATION = drafting.NO_ASSOCIATION
SEVERAL_ASSOCIATIONS = drafting.SEVERAL_ASSOCIATIONS
LEVEL_OFF = drafting.LEVEL_OFF
PASSED_OVER_REASONS = (
    GONE,
    NO_ASSOCIATION,
    SEVERAL_ASSOCIATIONS,
    LEVEL_OFF,
    NOTHING_TO_SEND,
    TAG_IN_DOCUMENT,
)
# Why a reply is thrown away, beside those six and the code `reply_draft`
# refused with: the association, the home or a figure's value is no longer
# what the request held, or the documents' block built again is not the
# block that was sent.
CHANGED = "changed"

# How `log_owner_reply_draft` ends when the email was drafted or finished
# in the moment since the second look: the command found the draft
# (`already_drafted`) or the handling (`already_finished`), the unique key
# did (`duplicate`), or another run of this runner logged it under the
# same key with other content (`key_reuse_mismatch`).
ALREADY_CODES = (
    "already_drafted",
    "already_finished",
    "duplicate",
    "key_reuse_mismatch",
)
# The one refusal of `reply_draft` that makes a draft `blocked`: every
# other means that something moved after the second look.
LETTER_TOO_LONG = "letter_too_long"


@dataclass(frozen=True)
class Drafted:
    """What became of one email the runner was given."""

    email_id: UUID
    # One of STATES.
    state: str
    # Why an email was passed over, one of PASSED_OVER_REASONS; why its
    # call was left, in the model client's words; why its reply was thrown
    # away, one of PASSED_OVER_REASONS, CHANGED or the code `reply_draft`
    # refused with; or how the log ended for one that was skipped.
    why: str | None = None
    # What the row holds, for an email that was recorded.
    draft_id: UUID | None = None
    outcome: str | None = None
    disposition: str | None = None
    proposal_id: UUID | None = None
    reason: str | None = None
    unusable: tuple[Unusable, ...] = ()
    left_open: tuple[str, ...] = ()
    # The reply as the model returned it, where one came: also for a reply
    # that was thrown away or whose email was skipped. With a repair it is
    # the first reply.
    reply: OwnerReply | None = None
    # For an email that was recorded: for how many answers the agent asked
    # again with a request that was sent, and how many then passed the
    # checks. Both are 0 where the run had no repair.
    repair_calls: int = 0
    repaired: int = 0
    # The error a repair's call stopped the run with, or None. The email
    # was written first, where there was something to write, and the run
    # raises this once `on_drafted` was called for the email: whatever the
    # email's state came to.
    stopped: BaseException | None = None

    @property
    def counts(self) -> bool:
        """Whether the email counts toward a run's limit: every email that
        was sent or recorded does, a call that was left among them, and
        one that was passed over does not."""
        return self.state != PASSED_OVER


def system_actor(company_id: UUID) -> Actor:
    """The system actor for a company: what records a draft and creates
    the agent."""
    return Actor.system(company_id)


# --- The run -------------------------------------------------------------------------


def emails_to_draft(company_id: UUID) -> list[UUID]:
    """The company's emails a run takes up: those whose status is `new`,
    by the one rule of `correspondence/status.py`, oldest first by the
    moment they were taken in and then by id. What stands in the way of a
    draft is the runner's to ask, email by email: an email that is passed
    over stays among these."""
    with transaction.atomic():
        set_company(company_id)
        return list(
            OwnerEmail.objects.filter(owner_emails_with_status("new"))
            .order_by("created_at", "id")
            .values_list("id", flat=True)
        )


def _agent(company_id: UUID) -> Agent:
    """The company's agent named "Owner reply agent", created as the
    system actor if there is none. The company must be set."""
    agent = Agent.objects.filter(name=AGENT_NAME).first()
    if agent is not None:
        return agent
    outcome = execute(
        "create_agent",
        {"name": AGENT_NAME},
        "owner-reply-agent:create_agent",
        system_actor(company_id),
    )
    if outcome.outcome != "executed" or outcome.result is None:
        raise RunStopped(f"create_agent: {AGENT_NAME} {_ended(outcome)}")
    return Agent.objects.get(pk=outcome.result["agent_id"])


def _ended(outcome: CommandOutcome) -> str:
    """How a call ended, as a reason: the outcome, and its error code when
    that says more."""
    code = outcome.error_code
    if code is None or code == outcome.outcome:
        return outcome.outcome
    return f"{outcome.outcome} ({code})"


@dataclass(frozen=True)
class _Ground:
    """What the runner read of an email before the model was called, and
    reads again before it writes: the email, the one association of its
    sender's homes, the sender's one home or none, the home's sheet or
    none, the association's documents as they are recorded, and whether
    the email's own text holds a tag."""

    email: OwnerEmail
    association_id: UUID
    # The sender's one home, where the sender owns exactly one; none for
    # an owner of several, whatever home the email names.
    home: sender.SenderHome | None
    # The six figures of that home, or None where there is no home or its
    # association has no books.
    figures: tuple[Figure, ...] | None
    documents: tuple[DocumentGiven, ...]
    tag_in_text: bool

    @property
    def home_id(self) -> UUID | None:
        return None if self.home is None else self.home.unit_id

    @property
    def email_sent(self) -> EmailSent:
        """The email's parts a request holds: the received day, the
        subject and the body, as stored. The sender's line is not among
        them."""
        return EmailSent(self.email.received_date, self.email.subject, self.email.body)


def _ground(email_id: UUID) -> _Ground | str:
    """What an email is drafted from, or why it is passed over: the first
    of the six reasons that holds. The company must be set.

    Code says which association and which home the email is about, from
    the sender the one rule gives: nothing of the email's text is read
    for it."""
    email = OwnerEmail.objects.filter(pk=email_id).first()
    if email is None:
        raise RunStopped(f"{email_id} is not an owner's email of this company")
    found = sender.sender_of(email.from_address)
    why = drafting.why_no_draft(email, found)
    if why is not None:
        return why
    association_id = drafting.association_of(found)
    if association_id is None:
        # `why_no_draft` passes no sender with no association or several.
        raise RunStopped(f"the sender of {email_id} has no one association")
    home = drafting.home_of(found)
    figures: tuple[Figure, ...] | None = None
    if home is not None:
        of_home = home_sheets.home_sheet(
            home.unit_id, home.owned_since, ownership.database_date()
        )
        figures = None if of_home is None else tuple(of_home)
    documents = tuple(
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
    not_sent = why_not_sent(
        EmailSent(email.received_date, email.subject, email.body), documents, figures
    )
    if not_sent in (NOTHING_TO_SEND, TAG_IN_DOCUMENT):
        return not_sent
    return _Ground(
        email=email,
        association_id=association_id,
        home=home,
        figures=figures,
        documents=documents,
        tag_in_text=not_sent == TAG_IN_TEXT,
    )


def ask_model(
    model: OwnerReplyModel,
    request: OwnerReplyRequest,
    pause: Callable[[float], None],
) -> OwnerReply | str:
    """The model's reply, or why there is none after the last attempt. A
    failure with no answer, and a request the API refused outright, stop
    the run. It is one of the two ways this agent's model is called, the
    one for a draft: the runner calls it for an email, the graph of a run
    with a repair for its first step, and the eval for a case, so that a
    call that can be tried again is tried the same way by all. The other
    is `ask_repair` of `agents/owner_reply_repair.py`, for an answer that
    is asked for again, which tries a call the same way."""
    failure = ""
    for attempt in range(MAX_ATTEMPTS):
        try:
            return model.answer(request)
        except ModelRetryable as exc:
            failure = exc.reason
            if attempt + 1 < MAX_ATTEMPTS:
                wait = max(RETRY_PAUSES[attempt], exc.retry_after or 0.0)
                pause(min(wait, RETRY_PAUSE_CAP))
        except (ModelNoAnswer, ModelRejected) as exc:
            raise RunStopped(exc.reason) from None
    return failure


def draft_replies(
    company_id: UUID,
    email_ids: Iterable[UUID],
    model: OwnerReplyModel,
    *,
    limit: int | None = None,
    purpose_of: Callable[[UUID], dict[str, str]] | None = None,
    on_drafted: Callable[[Drafted], None] | None = None,
    pause: Callable[[float], None] | None = None,
    prompt: OwnerReplyPrompt = CURRENT_OWNER_REPLY_PROMPT,
    repair: Repair | None | FromTheSwitch = FROM_THE_SWITCH,
) -> list[Drafted]:
    """Draft a reply to the emails given, in their order, one model call
    at a time, and return what became of each one reached. An email that
    something stands in the way of is passed over, saying what: the model
    is not called for it and nothing is written. The run stops once as
    many emails as `limit` says were sent or recorded: an email that is
    passed over uses none of it. `on_drafted` is called as each email is
    done. `pause` waits between two attempts of one call; left out, it
    sleeps.

    `repair` is the repair the run is made with, or None for none. Left
    out, the run takes the switch, `CURRENT_REPAIR` of
    `agents/owner_reply_repair.py`, as it stands when the run starts.
    Whatever it is handed, a run whose model is the stand-in runs with
    none. With a repair, an answer the checks left out is asked for once
    more, for at most three answers of a reply, so an email costs at most
    four calls.

    Raises RunStopped, or the spend guard's own error, when the run cannot
    go on; the emails not yet reached get no draft. With a repair it
    raises RunStopped before its first email where the loop cannot run:
    no model is called and nothing is written. Where a repair's call
    stops the run, the email in hand is written first, with the draft as
    it stood, `on_drafted` is called for it, and the error is raised
    then.
    """
    wait = wait_between_attempts if pause is None else pause
    if isinstance(repair, FromTheSwitch):
        repair = owner_reply_repair.CURRENT_REPAIR
    repair = runs_with(repair, model)
    if repair is not None:
        reason = why_the_loop_cannot_run(repair, prompt, model, os.environ)
        if reason is not None:
            raise RunStopped(reason)
    done: list[Drafted] = []
    counted = 0
    for email_id in email_ids:
        if limit is not None and counted >= limit:
            break
        drafted = _draft_one(
            company_id, email_id, model, purpose_of, wait, prompt, repair
        )
        done.append(drafted)
        if drafted.counts:
            counted += 1
        if on_drafted is not None:
            on_drafted(drafted)
        if drafted.stopped is not None:
            # A repair's call stopped the run. The email in hand is
            # recorded, where there was something to record, and the run
            # stops as it would have.
            raise drafted.stopped
    return done


def _draft_one(
    company_id: UUID,
    email_id: UUID,
    model: OwnerReplyModel,
    purpose_of: Callable[[UUID], dict[str, str]] | None,
    pause: Callable[[float], None],
    prompt: OwnerReplyPrompt,
    repair: Repair | None,
) -> Drafted:
    # 1. The agent, what stands in the way, and the request: one
    # transaction with the company set.
    with transaction.atomic():
        set_company(company_id)
        agent = _agent(company_id)
        ground = _ground(email_id)
        if isinstance(ground, str):
            # No model is called and nothing is logged: what stands in
            # the way can change, and the email stays new.
            return Drafted(email_id, PASSED_OVER, why=ground)
        request: OwnerReplyRequest | None = None
        if not ground.tag_in_text:
            purpose = (
                {"email": str(email_id)} if purpose_of is None else purpose_of(email_id)
            )
            request = build_request(
                ground.email_sent,
                ground.documents,
                ground.figures,
                purpose=purpose,
                prompt=prompt,
            )

    # 2. The calls, with no transaction of this function open, and what
    # can be checked with no database. An email whose own text holds a
    # tag is never sent: it is recorded as needing a person. With no
    # repair there is one call. With one, the graph makes the draft's
    # call and asks again for the answers the checks left out.
    reply: OwnerReply | None = None
    repairs: tuple[RepairMade, ...] = ()
    stopped: BaseException | None = None
    if request is None:
        checked = Checked(TAG_IN_TEXT, REASONS[TAG_IN_TEXT])
    elif repair is None:
        asked = ask_model(model, request, pause)
        if isinstance(asked, str):
            return Drafted(email_id, LEFT, why=asked)
        reply = asked
        checked = check_reply(reply, request)
    else:
        # The one place of the runner that imports the graph, and with it
        # LangGraph: a run with no repair never comes here.
        from agents import owner_reply_graph

        if not isinstance(model, OwnerRepairModel):
            # `draft_replies` asked before the first email.
            raise RunStopped("the model cannot be asked for an answer again")
        ended = owner_reply_graph.run(model, request, repair, pause)
        if ended.left is not None:
            return Drafted(email_id, LEFT, why=ended.left)
        if ended.reply is None or ended.checked is None:
            raise RunStopped(f"the steps of a draft of {email_id} ended with no reply")
        reply, checked = ended.reply, ended.checked
        repairs, stopped = ended.repairs, ended.stopped

    # 3. Everything that needs the database, inside the fence.
    try:
        with transaction.atomic():
            set_company(company_id)
            drafted = _write(
                company_id,
                agent,
                ground,
                request,
                reply,
                checked,
                model,
                prompt,
                repair,
                repairs,
            )
    except _ThrownAway as thrown:
        if request is None:
            # Nothing was sent, so there is no reply to throw away.
            drafted = Drafted(email_id, PASSED_OVER, why=thrown.why)
        else:
            drafted = Drafted(email_id, THROWN_AWAY, why=thrown.why, reply=reply)
    except _Skipped as skipped:
        drafted = Drafted(email_id, SKIPPED, why=skipped.why, reply=reply)
    if stopped is None:
        return drafted
    # A repair's call stopped the run. The email was written first, as any
    # email is, and the error is held whatever the writing came to: also
    # where the second look threw the reply away or the email was skipped.
    return dataclasses.replace(drafted, stopped=stopped)


class _ThrownAway(Exception):
    """Raised inside the writing transaction to roll it back: what the
    reply was made from no longer holds."""

    def __init__(self, why: str) -> None:
        super().__init__(why)
        self.why = why


class _Skipped(Exception):
    """Raised inside the writing transaction to roll it back, the
    proposal with it: the email was drafted or finished meanwhile."""

    def __init__(self, why: str) -> None:
        super().__init__(why)
        self.why = why


def _write(
    company_id: UUID,
    agent: Agent,
    ground: _Ground,
    request: OwnerReplyRequest | None,
    reply: OwnerReply | None,
    checked: Checked,
    model: OwnerReplyModel,
    prompt: OwnerReplyPrompt,
    repair: Repair | None = None,
    repairs: tuple[RepairMade, ...] = (),
) -> Drafted:
    """Propose the draft as the agent, if the reply is one with a usable
    part, and log what became of the email as the system actor. The
    company must be set, inside the transaction that both belong to: a
    draft that cannot be logged leaves no proposal behind.

    `repairs` are the repairs that were entered for the email and ended,
    of a run with the repair `repair`. Where one of them ended with a
    request that was sent, the log holds three fields more: how many did,
    how many ended `mended`, and the repair's version; and the four
    counts of tokens are the sums over the draft's call and every repair
    call that returned a reply. Where none did, the log is sent what it
    was sent before there was a repair, field for field."""
    email = ground.email
    # The second look: what stood in the way is asked again, and the
    # sender, the sheet and the sections are read again. Where anything
    # now stands in the way, or the association, the home or a figure's
    # value is no longer what the request held, the reply is thrown away.
    again = _ground(email.id)
    if isinstance(again, str):
        raise _ThrownAway(again)
    if (
        again.association_id != ground.association_id
        or again.home_id != ground.home_id
        or again.figures != ground.figures
        or again.tag_in_text != ground.tag_in_text
    ):
        raise _ThrownAway(CHANGED)
    if request is not None:
        # The documents' block built again from what is recorded now is,
        # byte for byte, the block that was sent: so a document recorded
        # while the model was called is seen, whether or not it replaces
        # a section.
        now = build_request(
            again.email_sent, again.documents, again.figures, prompt=prompt
        )
        if documents_text(now) != documents_text(request):
            raise _ThrownAway(CHANGED)

    proposal_id: str | None = None
    if checked.disposition == DRAFTED:
        proposed = _propose(ground, checked, agent)
        if isinstance(proposed, Checked):
            checked = proposed
        else:
            proposal_id = proposed

    # A request that was too large was built and never sent, and an email
    # whose own text holds a tag was not sent either: such a draft holds
    # the model and the version the run was made with, four zeros, no
    # home and no section sent.
    sent = request is not None and reply is not None and reply.no_draft != TOO_LARGE
    # The tokens of the repair calls that returned a reply: all zero for a
    # run with no repair, and for one that asked for no answer again.
    more = [sum(made.tokens[place] for made in repairs) for place in range(4)]
    payload: dict[str, Any] = {
        "email_id": str(email.id),
        "agent_id": str(agent.id),
        "association_id": str(ground.association_id),
        # The home whose sheet was sent, or none.
        "unit_id": (
            str(ground.home.unit_id)
            if sent and ground.home is not None and ground.figures is not None
            else None
        ),
        "sections_sent": request.sections_sent if sent and request else 0,
        "outcome": checked.outcome,
        "disposition": checked.disposition,
        "proposal_id": proposal_id,
        "reason": checked.reason,
        "unusable": [entry.as_payload() for entry in checked.unusable],
        "left_open": list(checked.left_open),
        "model": reply.model if sent and reply else model.model_id,
        "prompt_version": (
            reply.prompt_version if sent and reply else _version(model, prompt)
        ),
        "input_tokens": (reply.input_tokens if sent and reply else 0) + more[0],
        "output_tokens": (reply.output_tokens if sent and reply else 0) + more[1],
        "cache_read_tokens": (
            (reply.cache_read_tokens if sent and reply else 0) + more[2]
        ),
        "cache_write_tokens": (
            (reply.cache_write_tokens if sent and reply else 0) + more[3]
        ),
    }
    # How many repairs ended with a request that was sent, which is every
    # ending but `too_large`, and how many of them ended `mended`. The
    # three fields are sent only where an answer was asked for again: a
    # run with no repair, and the stand-in's, send what they sent.
    repair_calls = sum(1 for made in repairs if made.was_sent)
    repaired = sum(1 for made in repairs if made.ending == MENDED)
    if repair_calls and repair is not None:
        payload["repair_calls"] = repair_calls
        payload["repaired"] = repaired
        payload["repair_version"] = repair.version
    logged = execute(
        LOG_COMMAND,
        payload,
        f"owner-reply-agent:log:{email.id}",
        system_actor(company_id),
    )
    if logged.outcome != "executed" or logged.result is None:
        if logged.error_code in ALREADY_CODES:
            # The email was drafted or finished meanwhile. Nothing of this
            # run is kept, its proposal included.
            raise _Skipped(str(logged.error_code))
        raise RunStopped(f"{LOG_COMMAND}: {email.id} {_ended(logged)}")
    return Drafted(
        email_id=email.id,
        state=RECORDED,
        draft_id=UUID(logged.result["draft_id"]),
        outcome=checked.outcome,
        disposition=checked.disposition,
        proposal_id=None if proposal_id is None else UUID(proposal_id),
        reason=checked.reason,
        unusable=checked.unusable,
        left_open=checked.left_open,
        reply=reply,
        repair_calls=repair_calls if repair is not None else 0,
        repaired=repaired if repair is not None else 0,
    )


def _blocked(checked: Checked, code: str) -> Checked:
    """A draft whose proposal was not taken: it goes to a person, with a
    reason that holds the code alone and no character of the email or of
    the reply, and still holds the parts that were left out and the
    points left open."""
    return dataclasses.replace(
        checked,
        disposition=BLOCKED,
        reason=f"{BLOCKED_REASON}{code}"[:MAX_DRAFT_REASON_LENGTH],
    )


def _propose(ground: _Ground, checked: Checked, agent: Agent) -> str | Checked:
    """Call `finalize_owner_reply` as the agent, with the draft's usable
    parts and the digest of the letter they make today, and return the
    proposal's id; or the draft as one that goes to a person, where the
    letter is too long or the call was not taken. The company must be
    set. Raises `_ThrownAway` where something moved after the second
    look."""
    email = ground.email
    # The proposal names a home only where a usable part cites a figure,
    # so that a proposal that cites sections alone is not refused at its
    # approval because the sender has sold the home since.
    unit_id = (
        ground.home.unit_id
        if checked.cites_a_figure and ground.home is not None
        else None
    )
    parts = [part.as_payload() for part in checked.parts]
    try:
        valid = [ReplyPartPayload.model_validate(part) for part in parts]
    except ValidationError:
        # The command would refuse these parts as not valid.
        return _blocked(checked, "validation_error")
    # The letter's digest, by the one function the command asks: each
    # section source by its document's id and each figure source with
    # the sheet's value.
    drafted = reply_rules.reply_draft(email, ground.association_id, unit_id, valid)
    if isinstance(drafted, reply_rules.Refusal):
        if drafted.code == LETTER_TOO_LONG:
            return _blocked(checked, drafted.code)
        # Something moved after the second look: a payment or an
        # amendment that committed in that moment among it.
        raise _ThrownAway(drafted.code)
    outcome = execute(
        FINALIZE_COMMAND,
        {
            "email_id": str(email.id),
            "association_id": str(ground.association_id),
            "unit_id": None if unit_id is None else str(unit_id),
            "parts": parts,
            "letter_sha256": drafted.letter_sha256,
        },
        f"owner-reply-agent:{email.id}",
        Actor.for_agent(agent),
    )
    if outcome.outcome == "proposed" and outcome.result is not None:
        proposal_id: str = outcome.result["proposal_id"]
        return proposal_id
    if outcome.outcome == "executed":
        # The command can never be carried out for an agent. If it was,
        # raising rolls the whole transaction back, the reply included.
        raise RunStopped(
            f"{FINALIZE_COMMAND} was carried out for email {email.id} by the "
            "agent, which may only propose it; nothing of this email is kept"
        )
    if outcome.outcome == "blocked_off":
        # The level was set to `off` in the moment after the second look.
        raise _ThrownAway(LEVEL_OFF)
    # Any other refusal: the draft goes to a person.
    return _blocked(checked, outcome.error_code or outcome.outcome)


def _version(model: OwnerReplyModel, prompt: OwnerReplyPrompt) -> str:
    """The name of the fixed text a draft holds where nothing was sent:
    the stand-in's own name for the stand-in, which is sent none, and the
    prompt's version otherwise."""
    return STAND_IN_MODEL if model.model_id == STAND_IN_MODEL else prompt.version
