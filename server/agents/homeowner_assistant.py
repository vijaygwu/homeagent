"""The homeowner assistant: what a request holds and what of a reply is
usable (docs/specs/m4-3-homeowner-assistant.md).

`build_request` is the one place that says what a request holds: the
question's day and text, the sections in force of one association's
documents and, where they are handed in, the figures of one home. It reads
no database: whoever calls it hands in what was read.

`check_reply` is the one place that says what of a reply is usable, for
the runner and for the eval. The model is not trusted. A pick stays only
where it names what was sent and, for a section, quotes it in whole
sentences, word for word. A pick that breaks a rule is left out alone, and
of it only its place and the rule are kept, since its quotation may be a
model's own words. What a usable pick holds is what was sent, and never a
text of the reply's.

What is left open is worked out by code and not by the model alone: a
person is needed where the reply gives a code, where a pick was left out
and where none is usable.

What the checks do not hold: that the sentence answers the question, and
that no other section limits it. The eval grades the first, and the owner,
who can ask for a person under every answer, stands behind the second.

Nothing here logs, and no error raised here holds a character of a
question or of a reply.
"""

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from agents.homeowner_assistant_model import (
    CURRENT_HOMEOWNER_PROMPT,
    MAX_REQUEST_BYTES,
    AssistantReply,
    HomeownerPrompt,
    HomeownerRequest,
    QuestionSent,
    holds_a_tag,
    system_texts,
    user_text,
)

# A document and a section as they were read are the Owner reply agent's
# own, and so is the rule of what is in force.
from agents.owner_reply import DocumentGiven, in_force
from agents.owner_reply_model import DocumentSent, SectionSent
from agents.quoting import one_spaced, stands_in
from assistant.models import MAX_CODES, MAX_PICKS, MAX_QUOTATION_LENGTH, PERSON_CODES
from correspondence.sheet import Figure

# The agent's name, as a proposal of it and the Agents page show it.
AGENT_NAME = "Homeowner assistant"

# What became of a question, `READING_DISPOSITIONS` of
# `assistant/models.py`: `usable` where an answer was proposed or posted,
# and every other where a person has the question.
USABLE = "usable"
LEVEL_OFF = "level_off"
NOTHING_TO_SEND = "nothing_to_send"
TAG_IN_TEXT = "tag_in_text"
TOO_LARGE = "too_large"
NOT_THE_ASKERS_HOME = "not_the_askers_home"
NOT_CLEARED = "not_cleared"
CALL_FAILED = "call_failed"
REFUSED = "refused"
TRUNCATED = "truncated"
UNPARSED = "unparsed"
INVALID_ANSWER = "invalid_answer"
NOTHING_USABLE = "nothing_usable"
NOTHING_PICKED = "nothing_picked"
BLOCKED = "blocked"
# What `no_reply` of a reply can name: each is a disposition as it stands.
NO_REPLY = (REFUSED, TRUNCATED, UNPARSED, TOO_LARGE)

# The four rules a pick can break, `PICK_RULES` of `assistant/models.py`,
# in the order they are tried.
MALFORMED = "malformed"
UNKNOWN_SOURCE = "unknown_source"
FALSE_QUOTATION = "false_quotation"
REPEATED = "repeated"

SECTION = "section"
FIGURES = "figures"
# The code an entry is read as that is none of the five.
OTHER = "other"

# What a request's body holds beside its texts, in bytes, and more: the
# schema, the names of the API's fields, the model's id and the numbers. A
# test holds the estimate to the body a transport is sent.
FRAME_ALLOWANCE_BYTES = 4_000


# --- The request ---------------------------------------------------------------------


def why_not_sent(
    question: QuestionSent,
    documents: Sequence[DocumentGiven],
    figures: Sequence[Figure] | None,
) -> str | None:
    """Why no request is built for a question, or None where one is. The
    first of two that holds: `nothing_to_send`, the association has no
    section in force and no figure is handed in; `tag_in_text`, the
    question's text, or the title of a document that would be sent, or a
    number, a heading or a body of its sections in force, holds one of the
    frame's tags as written."""
    sent = [document for document in documents if in_force(document)]
    # A sheet with no figure is no sheet.
    if not sent and not figures:
        return NOTHING_TO_SEND
    texts = [question.text]
    for document in sent:
        texts.append(document.title)
        for section in in_force(document):
            texts += [section.number, section.heading, section.body]
    return TAG_IN_TEXT if any(holds_a_tag(text) for text in texts) else None


def build_request(
    question: QuestionSent,
    documents: Sequence[DocumentGiven],
    figures: Sequence[Figure] | None,
    *,
    purpose: Mapping[str, str] | None = None,
    prompt: HomeownerPrompt = CURRENT_HOMEOWNER_PROMPT,
) -> HomeownerRequest:
    """The request for one question: a plain function of the question's day
    and text, the association's documents as they were read and the figures
    of the home, or None, which reads no database.

    It names what a request holds. Of the question: the day and the text.
    Of the documents: each one that has a section in force, in the order
    handed in, under the reference `D` and its place among those that are
    sent, counted from 1, with its kind, its title and its sections in
    force. Of the account: the figures handed in, which are sent by their
    groups, or none. Nothing else: no name, no address, no home's label, no
    other home, no earlier question and no earlier answer.

    Raises ValueError where `why_not_sent` gives a reason. A request that is
    too large is built, and `is_too_large` tells it."""
    reason = why_not_sent(question, documents, figures)
    if reason is not None:
        raise ValueError(f"no request is built for this question: {reason}")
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
    return HomeownerRequest(
        prompt=prompt,
        documents=tuple(sent),
        figures=tuple(figures) if figures else None,
        question=question,
        purpose={} if purpose is None else purpose,
    )


def request_bytes(request: HomeownerRequest) -> int:
    """At least how many bytes the body of a request takes, worked out with
    no client: its three texts as JSON writes them, and a fixed allowance
    for everything else."""
    texts = [*system_texts(request), user_text(request)]
    return FRAME_ALLOWANCE_BYTES + sum(
        len(json.dumps(text, ensure_ascii=False).encode("utf-8")) for text in texts
    )


def is_too_large(request: HomeownerRequest) -> bool:
    """Whether a request is over the most bytes that are sent, by the
    estimate. The client measures the body itself and refuses it as well."""
    return request_bytes(request) > MAX_REQUEST_BYTES


# --- Checking a reply, with no database ----------------------------------------------


@dataclass(frozen=True)
class SectionPick:
    """A usable quotation: the id its document was handed in under, the
    section's number, and the quotation with each run of white space made
    one space, which is then letter for letter the section's."""

    document_id: str
    section_number: str
    quotation: str

    def as_payload(self) -> dict[str, Any]:
        """The pick as `post_assistant_answer` takes it."""
        return {
            "kind": SECTION,
            "document_id": self.document_id,
            "section_number": self.section_number,
            "quotation": self.quotation,
        }


@dataclass(frozen=True)
class FiguresPick:
    """A usable group of figures: its name and its two values as sent, in
    the group's order."""

    group: str
    values: tuple[str, str]

    def as_payload(self) -> dict[str, Any]:
        """The pick as `post_assistant_answer` takes it."""
        return {"kind": FIGURES, "group": self.group, "values": list(self.values)}


UsablePick = SectionPick | FiguresPick


@dataclass(frozen=True)
class Checked:
    """What the check made of a reply. `usable` holds the picks that
    passed, in the reply's order; `left_out` the place, counted from 1, and
    the rule of each that did not; `codes` what the reply leaves to a
    person, each once; and `invalid` says that the reply held more than one
    may and is no answer at all, so that the other three are empty."""

    usable: tuple[UsablePick, ...] = ()
    left_out: tuple[tuple[int, str], ...] = ()
    codes: tuple[str, ...] = ()
    invalid: bool = False

    @property
    def disposition(self) -> str:
        """What the reply came to, as a reading records it."""
        if self.invalid:
            return INVALID_ANSWER
        if self.usable:
            return USABLE
        return NOTHING_USABLE if self.left_out else NOTHING_PICKED

    @property
    def needs_person(self) -> bool:
        """Whether something is left open: the reply gave a code, a pick
        was left out, or none is usable. An answer can be shown and a
        person still be needed for the rest."""
        return bool(self.codes) or bool(self.left_out) or not self.usable


def _named(text: object) -> str:
    """A field of a pick with the white space at its ends removed. A field
    that is null, or that holds no text, is empty."""
    return text.strip() if isinstance(text, str) else ""


def _checked(pick: Any, request: HomeownerRequest) -> UsablePick | str:
    """A pick as it is used, held to what was sent, or the first of the
    first three rules it breaks."""
    kind = getattr(pick, "kind", None)
    reference = _named(getattr(pick, "document", None))
    number = _named(getattr(pick, "section", None))
    quotation = _named(getattr(pick, "quotation", None))
    name = _named(getattr(pick, "group", None))
    if kind == SECTION:
        if not (reference and number and quotation) or name:
            return MALFORMED
        if len(quotation) > MAX_QUOTATION_LENGTH:
            return MALFORMED
        document = request.document(reference)
        section = None if document is None else document.section(number)
        if document is None or section is None:
            return UNKNOWN_SOURCE
        if not stands_in(quotation, section.body):
            return FALSE_QUOTATION
        return SectionPick(document.id, section.number, one_spaced(quotation))
    if kind == FIGURES:
        if not name or reference or number or quotation:
            return MALFORMED
        group = request.group(name)
        if group is None:
            return UNKNOWN_SOURCE
        first, second = group
        return FiguresPick(name, (first.value, second.value))
    return MALFORMED


def check_reply(reply: AssistantReply, request: HomeownerRequest) -> Checked:
    """What the runner and the eval make of a reply that is one.

    The reply as a whole: one with more than six picks, or more than five
    codes, is no answer, and nothing of it is kept.

    Each pick: one that breaks a rule is left out and listed by its place
    and the first rule it broke. `repeated` is a pick that is the same as a
    usable one before it.

    The codes are kept once each, in the reply's order."""
    picks, codes = list(reply.answers), list(reply.for_a_person)
    if len(picks) > MAX_PICKS or len(codes) > MAX_CODES:
        return Checked(invalid=True)
    usable: list[UsablePick] = []
    left_out: list[tuple[int, str]] = []
    for place, pick in enumerate(picks, start=1):
        made = _checked(pick, request)
        if isinstance(made, str):
            left_out.append((place, made))
        elif made in usable:
            left_out.append((place, REPEATED))
        else:
            usable.append(made)
    known = [code if code in PERSON_CODES else OTHER for code in codes]
    return Checked(
        usable=tuple(usable),
        left_out=tuple(left_out),
        codes=tuple(dict.fromkeys(known)),
    )
