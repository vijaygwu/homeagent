"""The architectural request agent: what a request to a model holds, what of
a reply is usable, and the runner that reads owners' requests to change
their homes, one call each
(docs/specs/m4-8-architectural-request-agent.md).

`build_request` is the one place that says what a request holds: the kind
and the text of what an owner asks, and the sections in force of one
association's documents. It reads no database: whoever calls it hands in
what was read.

`check_reading` is the one place that says what of a reply is usable, for
the runner and for the eval. The model is not trusted. A part stays only
where it names what was sent and quotes it in whole sentences, word for
word; a part that breaks a rule is dropped alone, and of it only its name
and the rule are kept, since its quotation may be a model's own words. A
number of days is held to the quoted sentence, and a code is lowered to what
the quoted words bear. What silence means is held to two rules, and where the
strict one cannot tell and the words bear it, the meaning stands marked as
unconfirmed (`agents/silence_held.py`). What a part that stands holds is what
was sent, and never a text of the reply's.

A doubt withholds a statement. A dropped part says that nothing was found, a
limit that is no plain number of days gives no day, and where one entry of
what the owner named was dropped nothing is called missing.

What the checks do not hold: that a sentence is the right one, that no other
section limits it, and who is the right party where a sentence names both.
The eval grades the first and the last, and the person who reads the
sentence stands behind all three.

Nothing here says whether to approve a request. Nothing here logs, and no
error raised here holds a character of a request or of a reply.
"""

import dataclasses
import datetime
import json
import re
import unicodedata
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal, Protocol, get_args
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
from agents.list_edges import Part, stands_at_an_edge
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
from agents.silence_held import held_meaning
from architectural import due, reading_log
from architectural.commands import lock_login
from architectural.models import ArchitecturalRequest
from architectural.status import requests_with_status

# What an owner owns and the database's date are reached on their module at
# the time they are asked.
from portal import ownership
from tenancy.context import set_company

# Why no request is built for an owner's request, in the order they are
# tried, and what a request that is too large is recorded as.
NOTHING_TO_SEND = "nothing_to_send"
TAG_IN_TEXT = "tag_in_text"
TOO_LARGE = "too_large"

# The parts of a reading, as a dropped one is named.
LIMIT = "limit"
SILENCE = "silence"
ASKED = "asked"
GIVEN = "given"
UPKEEP = "upkeep"
PARTS = (LIMIT, SILENCE, ASKED, GIVEN, UPKEEP)

# The rules a part is dropped by, in the order they are tried. The fourth is
# for `given` alone and the fifth for `upkeep`.
MALFORMED = "malformed"
UNKNOWN_SOURCE = "unknown_source"
FALSE_QUOTATION = "false_quotation"
WORDS_NOT_GIVEN = "words_not_given"
WHO_NOT_QUOTED = "who_not_quoted"
DROP_RULES = (
    MALFORMED,
    UNKNOWN_SOURCE,
    FALSE_QUOTATION,
    WORDS_NOT_GIVEN,
    WHO_NOT_QUOTED,
)

# The rules that keep the sentence of a limit and withhold its day, in the
# order they are tried.
NO_PLAIN_DAYS = "no_plain_days"
NUMBER_NOT_QUOTED = "number_not_quoted"
OTHER_NUMBER = "other_number"
OUT_OF_RANGE = "out_of_range"
DAY_RULES = (NO_PLAIN_DAYS, NUMBER_NOT_QUOTED, OTHER_NUMBER, OUT_OF_RANGE)

MIN_DAYS = 1
MAX_DAYS = 365
MAX_QUOTATION_LENGTH = 2_000
# The most entries of two lists. A reply that holds more is no answer.
MAX_ASKED = 3
MAX_GIVEN = 6

# The largest request that is sent, in bytes, as the homeowner assistant's.
MAX_REQUEST_BYTES = 200_000
# What a request's body holds beside the documents and the owner's request,
# in bytes, and more: the instructions, which the second build writes and
# then counts by themselves, the schema, the names of the API's fields and
# the model's id.
FRAME_ALLOWANCE_BYTES = 20_000


# --- What a model returns ------------------------------------------------------------

# The docstring of each class below that a schema is made of, and the
# description of each field, is written for the model: the second build
# sends the schema of `RequestReading`. What a developer needs to know is in
# comments like this one.
#
# A reference, a number, a quotation and the owner's words are the only
# texts. Everything else is a number or one of a few codes, so that no field
# takes a sentence of the model's own. The schema holds no length, so that
# one long quotation does not lose the whole reply; code checks the lengths.

Means = Literal["approved", "denied", "other"]
Thing = Literal["plans", "drawings", "samples", "colors", "materials"]
NamedThing = Literal["colors", "materials"]
State = Literal["named", "does_not_apply"]
Who = Literal["association", "owner", "shared"]

THINGS: tuple[str, ...] = get_args(Thing)
# What the product takes no file of: a person checks for them by hand, and
# they are never called missing.
BY_HAND = ("plans", "drawings", "samples")
# What a request can name in words.
NAMED_THINGS: tuple[str, ...] = get_args(NamedThing)


class _Read(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LimitRead(_Read):
    """The time the association has to decide a request."""

    document: str = Field(description="The reference of the document.")
    section: str = Field(description="The number of the section.")
    quotation: str = Field(
        description="The sentence that states the time, exactly as it stands."
    )
    days: int | None = Field(
        description=(
            "The number of days the sentence states. Null where the time is not "
            "a plain number of days, as in months or business days."
        )
    )


class SilenceRead(_Read):
    """What becomes of a request that nobody answers in time."""

    document: str = Field(description="The reference of the document.")
    section: str = Field(description="The number of the section.")
    quotation: str = Field(description="The sentence that says it, exactly.")
    means: Means = Field(description="What the sentence says the request counts as.")


class AskedRead(_Read):
    """What one section asks a request to hold."""

    document: str = Field(description="The reference of the document.")
    section: str = Field(description="The number of the section.")
    quotation: str = Field(description="The sentence that asks for it, exactly.")
    things: list[Thing] = Field(description="Each thing the sentence asks for.")


class GivenRead(_Read):
    """Whether the owner's request names its colors or its materials."""

    thing: NamedThing
    state: State = Field(
        description=(
            "Named where the request names it. Does not apply where the change has none."
        )
    )
    words: str | None = Field(
        description="With state named: the owner's own words, exactly. Otherwise null."
    )


class UpkeepRead(_Read):
    """Who maintains the part of the home the request changes."""

    document: str = Field(description="The reference of the document.")
    section: str = Field(description="The number of the section.")
    quotation: str = Field(description="The sentence that says who, exactly.")
    who: Who


class RequestReading(_Read):
    """What the documents say of one request, and what the request names."""

    limit: LimitRead | None
    silence: SilenceRead | None
    asked: list[AskedRead]
    given: list[GivenRead]
    upkeep: UpkeepRead | None


# The stand-in's alone. `given` is null where what the owner named was not
# read, which no schema a model is sent can say.
class StandInReading(RequestReading):
    """What the stand-in returns."""

    given: list[GivenRead] | None  # type: ignore[assignment]


# --- The request ---------------------------------------------------------------------

REQUEST_OPEN = "<untrusted_request>"
REQUEST_CLOSE = "</untrusted_request>"
# The eight tags of the frame. A text that holds one of them, letter for
# letter, cannot be marked as data between them.
TAGS = (
    DOCUMENTS_OPEN,
    DOCUMENTS_CLOSE,
    DOCUMENT_OPEN,
    DOCUMENT_CLOSE,
    SECTION_OPEN,
    SECTION_CLOSE,
    REQUEST_OPEN,
    REQUEST_CLOSE,
)


def holds_a_tag(text: str) -> bool:
    """Whether a text holds one of the eight tags of the frame, letter for
    letter. A tag in another letter case, or with a space in it, is text:
    the tags are no fence, and what holds is the check of a reply."""
    return any(tag in text for tag in TAGS)


@dataclass(frozen=True)
class RequestSent:
    """What the model is shown of an owner's request: its kind and its
    text, as stored."""

    kind: str
    text: str


@dataclass(frozen=True)
class ArchitecturalModelRequest:
    """Everything one call is built from: the documents in the order they
    were handed in, each with its sections in force, and the owner's
    request."""

    prompt_version: str
    documents: tuple[DocumentSent, ...]
    request: RequestSent
    # What the call is for, as the spend ledger records it: the run and the
    # case in an eval, or the request otherwise. It is never sent.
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


def why_not_sent(
    request: RequestSent, documents: Sequence[DocumentGiven]
) -> str | None:
    """Why no request is built, or None where one is. The first of two that
    holds: `nothing_to_send`, the association has no section in force;
    `tag_in_text`, the owner's text, or the title of a document that would
    be sent, or a number, a heading or a body of its sections in force,
    holds one of the frame's tags as written."""
    sent = [document for document in documents if in_force(document)]
    if not sent:
        return NOTHING_TO_SEND
    texts = [request.kind, request.text]
    for document in sent:
        texts.append(document.title)
        for section in in_force(document):
            texts += [section.number, section.heading, section.body]
    return TAG_IN_TEXT if any(map(holds_a_tag, texts)) else None


def build_request(
    request: RequestSent,
    documents: Sequence[DocumentGiven],
    *,
    purpose: Mapping[str, str] | None = None,
    prompt: str = STAND_IN_MODEL,
) -> ArchitecturalModelRequest:
    """The request for one owner's request: a plain function of its kind and
    text and of the association's documents as they were read, which reads no
    database.

    It names what a request holds. Of the owner's request: the kind and the
    text. Of the documents: each one that has a section in force, in the
    order handed in, under the reference `D` and its place among those that
    are sent, counted from 1, with its kind, its title and its sections in
    force. Nothing else: no name, no address, no home's label, no day, no
    figure, no earlier request and no decision.

    Raises ValueError where `why_not_sent` gives a reason. A request that is
    too large is built, and `is_too_large` tells it."""
    reason = why_not_sent(request, documents)
    if reason is not None:
        raise ValueError(f"no request is built for this owner's request: {reason}")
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
    return ArchitecturalModelRequest(
        prompt_version=prompt,
        documents=tuple(sent),
        request=request,
        purpose={} if purpose is None else purpose,
    )


def documents_text(request: ArchitecturalModelRequest) -> str:
    """The association's documents as they are sent, byte for byte as the
    homeowner assistant sends the same documents. It holds nothing of the
    owner's request."""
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


def request_text(request: ArchitecturalModelRequest) -> str:
    """The owner's request as it is sent, marked as untrusted text: its
    kind, a blank line and its text as it is stored."""
    return "\n".join(
        [
            REQUEST_OPEN,
            KIND_LINE.format(kind=request.request.kind),
            "",
            request.request.text,
            REQUEST_CLOSE,
        ]
    )


def request_bytes(request: ArchitecturalModelRequest) -> int:
    """At least how many bytes the body of a request takes, worked out with
    no client: its two texts as JSON writes them, and a fixed allowance for
    everything else."""
    texts = [documents_text(request), request_text(request)]
    return FRAME_ALLOWANCE_BYTES + sum(
        len(json.dumps(text, ensure_ascii=False).encode("utf-8")) for text in texts
    )


def is_too_large(request: ArchitecturalModelRequest) -> bool:
    """Whether a request is over the most bytes that are sent, by the
    estimate."""
    return request_bytes(request) > MAX_REQUEST_BYTES


# --- The numbers of a sentence -------------------------------------------------------

_UNITS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6}
_UNITS |= {"seven": 7, "eight": 8, "nine": 9}
_TEENS = {"ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14}
_TEENS |= {"fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18}
_TEENS |= {"nineteen": 19}
_TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60}
_TENS |= {"seventy": 70, "eighty": 80, "ninety": 90}
# "The thirtieth day" is a day and no number of days: it is looked for so
# that a sentence that holds one beside a number is not taken for plain.
_ORDINALS = {"first": "one", "second": "two", "third": "three", "fifth": "five"}
_ORDINALS |= {"eighth": "eight", "ninth": "nine", "twelfth": "twelve"}
_ORDINALS |= {
    word + "th": word
    for word in ("four", "six", "seven", "hundred", *_TEENS)
    if word != "twelve"
}
_ORDINALS |= {word[:-1] + "ieth": word for word in _TENS}
_NUMBER_WORDS = frozenset(
    {*_UNITS, *_TEENS, *_TENS, "hundred", "thousand", "zero", *_ORDINALS}
)

_DAY_WORDS = frozenset({"day", "days"})
_TIME_WORDS = _DAY_WORDS | {"week", "weeks", "month", "months", "year", "years"}
# Days that are no plain ones, each in one word.
_TIME_WORDS |= {"weekday", "weekdays", "workday", "workdays"}
# What may stand between a number and the word for a time. "Calendar" alone
# leaves a number of days a plain one.
_CALENDAR = "calendar"
_BETWEEN = frozenset(
    {
        *(_CALENDAR, "business", "working", "work", "week", "banking", "court"),
        *("consecutive", "successive", "full", "clear", "whole", "additional"),
        *("further", "more", "extra", "other"),
    }
)
# What joins two numbers that share one word for a time: "30 or 45 days".
_JOINING = frozenset({"to", "or", "and", "through"})
_DASHES = frozenset("-\u2010\u2011\u2012\u2013\u2014\u2212")
_BRACKETS = frozenset("()[]")
# What makes a number with no word for a time plainly none: a place in a
# document or money before it, a body of so many before its "of", or what it
# counts after it. The lists are short on purpose: a number they do not know,
# the day of a date among them, is taken for a second time, and no day is
# worked out.
_PLACES = frozenset(
    {"section", "sections", "article", "articles", "paragraph", "paragraphs"}
    | {"rule", "rules", "clause", "clauses", "exhibit", "schedule", "chapter"}
    | {"page", "part", "form", "resolution", "number", "lot", "unit", "§"}
)
_MONEY = frozenset("$€£")
_BODIES = frozenset({"board", "committee", "panel", "quorum", "majority", "group"})
_COUNTED = frozenset(
    {"member", "members", "person", "persons", "people", "owner", "owners"}
    | {"director", "directors", "trustee", "trustees", "officer", "officers"}
    | {"vote", "votes", "signature", "signatures", "thirds"}
    | {"copy", "copies", "set", "sets", "plan", "plans", "drawing", "drawings"}
    | {"sample", "samples", "color", "colors", "page", "pages", "notice", "notices"}
    | {"home", "homes", "lot", "lots", "unit", "units", "story", "stories"}
    | {"tree", "trees", "foot", "feet", "inch", "inches", "yard", "yards"}
    | {"acre", "acres", "gallon", "gallons", "dollar", "dollars", "percent", "%"}
)
# What may stand between a number and what it counts: "two of its three
# members", "3 written copies", "a six-foot fence".
_OF_THE_COUNTED = _DASHES | frozenset(
    {"of", "the", "its", "their", "written", "affirmative", "voting", "elected"}
    | {"square", "cubic", "linear", "printed", "complete", "separate"}
)
# What follows an ordinal that is a day: "by the 15th of the month", "by the
# fifteenth." Before another word it puts a thing in order: "a second notice".
_AFTER_A_DATE = frozenset(
    {"for", "in", "if", "when", "where", "on", "from", "after", "with", "otherwise"}
    | {"of", "or", "and", ",", ";", ":", "."}
)
_YEAR = re.compile(r"(?:19|20)[0-9]{2}")

# --- What makes a number of days another number than it says ---

# Days that are counted apart, each in one word or before a word for days.
_DAYS_APART = re.compile(
    r"\b(?:weekends?|holidays?|saturdays?|sundays?|weekdays?|workdays?"
    r"|(?:business|working|work|banking|court)[ -]days?)\b"
)
# Days left out of the count, whichever they are.
_NOT_COUNTED = re.compile(
    r"\b(?:exclud(?:e|es|ed|ing)|exclusive of|except(?:ing)?|omit(?:s|ted|ting)?"
    r"|disregard(?:s|ed|ing)?|skip(?:s|ped|ping)?|leaving out"
    r"|(?:not?|never|without|cannot|\w+n['’]t)(?: be| been)?"
    r" (?:count|includ|run)(?:s|e|es|ed|ing|ning)?)\b"
)
# "Including weekends" counts every day, as a plain number does.
_COUNTED_IN = re.compile(r"\b(?:including|inclusive of|counting)\b")
_A_DAY = re.compile(r"\b(?:days?|time|period)\b")
_MULTIPLIED = re.compile(r"\b(?:doubled|tripled|trebled|halved)\b")
_TIMES_OVER = frozenset({"twice", "thrice", "double", "triple", "times", "half"})
_SENTENCE_MARKS = frozenset(",;:.")

_TOKEN = re.compile(
    # "30th"; "1,030", "7.1" and "30/45", each one token; a word.
    r"[0-9]+(?:st|nd|rd|th)\b|[0-9](?:[0-9.,/]*[0-9])?|[^\W\d_]+|\S"
)
_FIGURES = re.compile(r"[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+")


def number_in_words(words: Sequence[str]) -> int | None:
    """The whole number some English words write, from one to nine hundred
    and ninety-nine, or None: "forty five", "one hundred and twenty". An
    "and" stands only after "hundred"."""
    rest = list(words)
    total = 0
    if "hundred" in rest[:2]:
        # "A hundred" is written with a word that is no number's.
        many = _UNITS.get(rest.pop(0)) if rest[0] != "hundred" else 1
        if many is None:
            return None
        rest.pop(0)
        total = 100 * many
        if rest[:1] == ["and"]:
            rest.pop(0)
            if not rest:
                return None
        if not rest:
            return total
    match rest:
        case [one] if one in _UNITS or one in _TEENS or one in _TENS:
            return total + (_UNITS | _TEENS | _TENS)[one]
        case [tens, unit] if tens in _TENS and unit in _UNITS:
            return total + _TENS[tens] + _UNITS[unit]
    return None


@dataclass(frozen=True)
class _Number:
    """A number that counts a time. `value` is None where one stands there
    that is no whole number this module can read, and `plain` says that it
    counts days, or calendar days, and nothing else. `unit` says that a word
    for a time stands behind it; without one it is never plain."""

    value: int | None
    plain: bool
    unit: bool = True


def _number_ending_at(tokens: Sequence[str], end: int) -> tuple[int, _Number] | None:
    """The number whose last token is at `end`, with the place it begins at,
    or None where that token is no number's. Of a number in words the
    longest run is taken, so that "one hundred and twenty" is never read as
    twenty."""
    last = tokens[end]
    if last[0].isascii() and last[0].isdigit():
        if last[-1].isalpha():
            return end, _Number(int(last[:-2]), plain=False)
        whole = _FIGURES.fullmatch(last)
        value = int(last.replace(",", "")) if whole else None
        return end, _Number(value, plain=True)
    if last not in _NUMBER_WORDS:
        return None
    start = end
    words = [last]
    while start > 0:
        before = tokens[start - 1]
        if (
            before in _NUMBER_WORDS
            or before == "and"
            and tokens[max(0, start - 2)] in ("hundred", "thousand")
        ):
            words.insert(0, before)
        elif not (before in _DASHES and tokens[max(0, start - 2)] in _NUMBER_WORDS):
            break
        start -= 1
    is_ordinal = last in _ORDINALS
    words[-1] = _ORDINALS.get(last, last)
    return start, _Number(number_in_words(words), plain=not is_ordinal)


def _counts_no_time(tokens: Sequence[str], start: int, end: int) -> bool:
    """Whether the number from `start` to `end`, which no word for a time
    follows, plainly counts none. A number written twice, as "five (5)", is
    looked at as one. Any doubt is a no."""
    last = tokens[end]
    # Where another writing of the same number stands beside it, in brackets
    # or before them, what counts is before the first and after the second.
    if start >= 2 and tokens[start - 1] in _BRACKETS:
        before = _number_ending_at(tokens, start - 2)
        start = start if before is None else before[0]
    after = end + 1
    if after < len(tokens) and tokens[after] in _BRACKETS:
        after += 1
        while after < len(tokens) and _number_ending_at(tokens, after) is not None:
            after += 1
        if after < len(tokens) and tokens[after] in _BRACKETS:
            after += 1
    earlier = tokens[max(0, start - 2) : start]
    just_before = earlier[-1] if earlier else ""
    if last in _ORDINALS or last[-1].isalpha() and last[0].isdigit():
        follows = tokens[after] if after < len(tokens) else "."
        return follows not in _AFTER_A_DATE
    if just_before in _PLACES or just_before in _MONEY:
        return True
    if just_before == "of" and earlier[0] in _BODIES:
        return True
    # "7.1" is a place, and "2026" a year.
    if last[0].isdigit() and ("." in last or _YEAR.fullmatch(last)):
        return True
    while after < len(tokens) and (
        tokens[after] in _OF_THE_COUNTED or _number_ending_at(tokens, after) is not None
    ):
        after += 1
    return after < len(tokens) and tokens[after] in _COUNTED


def _is_counted_otherwise(text: str) -> bool:
    """Whether a text in lower case says that some days are not counted, or
    that the number is multiplied. Weekends, holidays and business days
    named with a number of days are taken for days left out, unless the
    text says they are counted in."""
    if _MULTIPLIED.search(text):
        return True
    left_out = _NOT_COUNTED.search(text)
    if _DAYS_APART.search(text) and (left_out or not _COUNTED_IN.search(text)):
        return True
    # "Excluding the day of receipt", "the time does not run in August".
    return left_out is not None and any(
        _A_DAY.search(near)
        for near in (
            " ".join(text[left_out.end() :].split()[:4]),
            " ".join(text[: left_out.start()].split()[-4:])
            if left_out.group().startswith(("not", "never", "cannot"))
            else "",
        )
    )


def _is_changed(tokens: Sequence[str], start: int) -> bool:
    """Whether what stands before the number at `start` makes it another:
    a currency sign, a word such as "twice", or a number of periods."""
    if start and unicodedata.category(tokens[start - 1][0]) == "Sc":
        return True
    for before in reversed(tokens[max(0, start - 3) : start]):
        if before in _SENTENCE_MARKS:
            return False
        if before in _TIMES_OVER:
            return True
    return False


def times_in(quotation: str) -> list[_Number]:
    """Every number of a quotation that stands before a word for days,
    weeks, months or years: in figures, in words, or in both, as in
    "forty-five (45) days". Two numbers that share one such word, as in "30
    or 45 days", are both given. So is, beside one that has such a word,
    every number that has none and does not plainly count something else, as
    in "sixty (60) days for an addition and thirty (30) for all else"."""
    tokens = _TOKEN.findall(one_spaced(quotation).lower())
    found: list[_Number] = []
    read_at: set[int] = set()
    for place, token in enumerate(tokens):
        if token not in _TIME_WORDS:
            continue
        plain = token in _DAY_WORDS
        at = place - 1
        # Whether anything stands between the last number read and this
        # token that lets another number belong to the same word.
        may_follow = True
        joined = False
        while at >= 0:
            before = tokens[at]
            number = _number_ending_at(tokens, at)
            if number is not None:
                if not may_follow:
                    break
                start, read = number
                changed = _is_changed(tokens, start)
                found.append(_Number(read.value, plain and read.plain and not changed))
                read_at |= set(range(start, at + 1))
                may_follow, at = False, start - 1
                continue
            if before in _BETWEEN:
                plain = plain and before == _CALENDAR
            elif before in _BRACKETS or before in _DASHES:
                may_follow = True
            elif before in _JOINING:
                may_follow = joined = True
            elif before == "," and joined:
                may_follow = True
            else:
                break
            at -= 1
    if not found:
        return found
    for at in range(len(tokens) - 1, -1, -1):
        number = None if at in read_at else _number_ending_at(tokens, at)
        if number is None:
            continue
        start, read = number
        read_at |= set(range(start, at + 1))
        # "One" is as often a word for somebody as a number.
        if tokens[start : at + 1] != ["one"] and not _counts_no_time(tokens, start, at):
            found.append(_Number(read.value, plain=False, unit=False))
    return found


# --- Checking a reading, with no database --------------------------------------------


@dataclass(frozen=True)
class Source:
    """A usable quotation: the id its document was handed in under, the
    section's number, and the quotation with each run of white space made
    one space, which is then letter for letter the section's."""

    document_id: str
    section_number: str
    quotation: str


@dataclass(frozen=True)
class Limit:
    """The time to decide. `withheld` is one of `DAY_RULES`, exactly where
    `days` is None."""

    source: Source
    days: int | None
    withheld: str | None


@dataclass(frozen=True)
class Silence:
    """What silence means, no more than the quoted words bear. `unconfirmed`
    says that the strict rule could not tell: it is shown marked, and nothing
    may take it as settled."""

    source: Source
    means: str
    unconfirmed: bool = False


@dataclass(frozen=True)
class Asked:
    """What one section asks for that no section before it asks for."""

    source: Source
    things: tuple[str, ...]


@dataclass(frozen=True)
class Upkeep:
    """Who maintains the part of the home the request changes."""

    source: Source
    who: str


@dataclass(frozen=True)
class CheckedReading:
    """What the check made of a reading: the parts that stood, `dropped`
    with the name and the rule of each that did not, and what code worked
    out of them. `missing` is empty where what the owner named was not read.
    `invalid` says that the reply held more than one may and is no answer at
    all, so that everything else is empty."""

    limit: Limit | None = None
    silence: Silence | None = None
    asked: tuple[Asked, ...] = ()
    given_read: bool = False
    missing: tuple[str, ...] = ()
    upkeep: Upkeep | None = None
    dropped: tuple[tuple[str, str], ...] = ()
    invalid: bool = False

    @property
    def by_hand(self) -> tuple[str, ...]:
        """What the rules ask for that a person has to look for, since the
        product takes no file."""
        asked = {thing for entry in self.asked for thing in entry.things}
        return tuple(thing for thing in BY_HAND if thing in asked)


def _named(text: object) -> str:
    """A field with the white space at its ends removed. A field that is
    null, or that holds no text, is empty."""
    return text.strip() if isinstance(text, str) else ""


def _source(
    part: Any, request: ArchitecturalModelRequest, edges: Part | None = None
) -> Source | str:
    """The source of a part, held to what was sent, or the first of the
    first three rules it breaks. It is of whole sentences, and for the part
    `edges` names it may also stand beside a title or in a list."""
    reference = _named(getattr(part, "document", None))
    number = _named(getattr(part, "section", None))
    quotation = _named(getattr(part, "quotation", None))
    if not (reference and number and quotation):
        return MALFORMED
    if len(quotation) > MAX_QUOTATION_LENGTH:
        return MALFORMED
    document = request.document(reference)
    section = None if document is None else document.section(number)
    if document is None or section is None:
        return UNKNOWN_SOURCE
    if not (
        stands_in(quotation, section.body)
        or edges is not None
        and stands_at_an_edge(quotation, section.body, edges)
    ):
        return FALSE_QUOTATION
    return Source(document.id, section.number, one_spaced(quotation))


def why_no_day(quotation: str, days: int | None) -> str | None:
    """The first of the four rules by which no day is worked out from a
    limit, or None where the number is plain and stands in the sentence. A
    number of days that are not all counted is no plain one."""
    if days is None:
        return NO_PLAIN_DAYS
    times = times_in(quotation)
    if days not in {time.value for time in times if time.plain}:
        return NUMBER_NOT_QUOTED
    # Another number, or the same one in another unit: "30 business days, or
    # 30 days after an appeal".
    if any(time.value != days or time.unit and not time.plain for time in times):
        return OTHER_NUMBER
    if _is_counted_otherwise(one_spaced(quotation).lower()):
        return NUMBER_NOT_QUOTED
    if not MIN_DAYS <= days <= MAX_DAYS:
        return OUT_OF_RANGE
    return None


_MISSING = object()


def _limit(part: Any, request: ArchitecturalModelRequest) -> Limit | str:
    days = getattr(part, "days", _MISSING)
    if days is not None and (not isinstance(days, int) or isinstance(days, bool)):
        return MALFORMED
    source = _source(part, request)
    if isinstance(source, str):
        return source
    withheld = why_no_day(source.quotation, days)
    return Limit(source, days if withheld is None else None, withheld)


def _silence(part: Any, request: ArchitecturalModelRequest) -> Silence | str:
    means = _named(getattr(part, "means", None))
    if means not in get_args(Means):
        return MALFORMED
    source = _source(part, request)
    if isinstance(source, str):
        return source
    # The whole section is read too: it can limit the sentence quoted, and the
    # quotation can stop at the dot of an abbreviation, before the condition.
    body = next(
        section.body
        for document in request.documents
        if document.id == source.document_id
        for section in document.sections
        if section.number == source.section_number
    )
    held = held_meaning(means, source.quotation, body)
    return Silence(source, held.means, held.unconfirmed)


# Drawings of the sides of a building, in the plural alone: "the front elevation"
# is as often the front of the house. The word right before tells the height of
# the ground or of a floor, which is no drawing.
_HEIGHT_OF = frozenset(
    {"ground", "grade", "finished", "floor", "existing", "spot", "topographic"}
)


def _names_elevations(quotation: str) -> bool:
    """Whether "elevations" stands in a quotation as a word for drawings."""
    words = re.findall(r"\w+", quotation.lower())
    return any(
        word == "elevations" and before not in _HEIGHT_OF
        for before, word in zip(["", *words], words, strict=False)
    )


def _stands_in_number(thing: str, quotation: str) -> bool:
    """Whether the word of a thing stands in a quotation, in the singular or
    in the plural. Elevations count as drawings."""
    if thing == "drawings" and _names_elevations(quotation):
        return True
    return (
        re.search(rf"\b{thing.removesuffix('s')}s?\b", quotation, re.IGNORECASE)
        is not None
    )


def _asked(part: Any, request: ArchitecturalModelRequest) -> Asked | str:
    """What one entry asks for, each thing only where its word stands in the
    quotation. It can be left with none."""
    things = getattr(part, "things", None)
    if not isinstance(things, list) or any(thing not in THINGS for thing in things):
        return MALFORMED
    source = _source(part, request, "asked")
    if isinstance(source, str):
        return source
    return Asked(
        source,
        tuple(
            thing
            for thing in THINGS
            if thing in things and _stands_in_number(thing, source.quotation)
        ),
    )


def _joined(
    entries: Iterable[Asked], request: ArchitecturalModelRequest
) -> tuple[Asked, ...]:
    """The entries in the order of the documents, each with the things no
    entry before it asks for, and none that is left with nothing."""
    order = {
        (document.id, section.number): (at, place)
        for at, document in enumerate(request.documents)
        for place, section in enumerate(document.sections)
    }
    taken: set[str] = set()
    joined = []
    for entry in sorted(
        entries,
        key=lambda one: order[one.source.document_id, one.source.section_number],
    ):
        things = tuple(thing for thing in entry.things if thing not in taken)
        taken |= set(things)
        if things:
            joined.append(Asked(entry.source, things))
    return tuple(joined)


def _whole_words(words: str, text: str) -> bool:
    """Whether some words are whole words of a text, letter for letter, with
    each run of white space made one space."""
    quoted = one_spaced(words)
    if not any(character.isalnum() for character in quoted):
        return False
    pattern = rf"(?<!\w){re.escape(quoted)}(?!\w)"
    return re.search(pattern, one_spaced(text)) is not None


def _why_not_given(entry: Any, request: ArchitecturalModelRequest) -> str | None:
    """The rule an entry of `given` breaks, or None where it stands."""
    if getattr(entry, "thing", None) not in NAMED_THINGS:
        return MALFORMED
    state = getattr(entry, "state", None)
    if state not in get_args(State):
        return MALFORMED
    words = _named(getattr(entry, "words", None))
    if state == "named" and not _whole_words(words, request.request.text):
        return WORDS_NOT_GIVEN
    return None


_ASSOCIATION = re.compile(r"\bassociation\b", re.IGNORECASE)
# "The Owners Association" names the association and no owner.
_OWNER = re.compile(r"\bowners?\b(?!['’]?\s+association\b)", re.IGNORECASE)
_PARTIES = {
    "association": (_ASSOCIATION,),
    "owner": (_OWNER,),
    "shared": (_ASSOCIATION, _OWNER),
}


def _upkeep(part: Any, request: ArchitecturalModelRequest) -> Upkeep | str:
    who = _named(getattr(part, "who", None))
    if who not in get_args(Who):
        return MALFORMED
    source = _source(part, request, "upkeep")
    if isinstance(source, str):
        return source
    if not all(party.search(source.quotation) for party in _PARTIES[who]):
        return WHO_NOT_QUOTED
    return Upkeep(source, who)


def check_reading(
    reading: RequestReading, request: ArchitecturalModelRequest
) -> CheckedReading:
    """What the runner and the eval make of a reading.

    The reading as a whole: one with more than three entries of `asked`, or
    more than six of `given`, is no answer, and nothing of it is kept.

    Each part: one that breaks a rule is dropped, and listed by its name and
    the first rule it broke. A limit that is no plain number of days keeps
    its sentence and gives no day. What silence means, and what a sentence
    asks for, are lowered to what the quoted words bear, where "elevations"
    bears drawings. A meaning of silence the strict rule cannot tell is marked
    as unconfirmed, and one it is against is `other`.

    What the request does not name is worked out only where every entry of
    `given` stood and `given` was read."""
    entries = list(getattr(reading, "asked", None) or ())
    given = getattr(reading, "given", None)
    if len(entries) > MAX_ASKED or len(given or ()) > MAX_GIVEN:
        return CheckedReading(invalid=True)
    dropped: list[tuple[str, str]] = []

    def kept[Part](name: str, made: Part | str) -> Part | None:
        if isinstance(made, str):
            dropped.append((name, made))
            return None
        return made

    limit_read = getattr(reading, "limit", None)
    limit = None if limit_read is None else kept(LIMIT, _limit(limit_read, request))
    silence_read = getattr(reading, "silence", None)
    silence = (
        None if silence_read is None else kept(SILENCE, _silence(silence_read, request))
    )
    stood = [kept(ASKED, _asked(entry, request)) for entry in entries]
    asked = _joined((entry for entry in stood if entry is not None), request)
    broken = [_why_not_given(entry, request) for entry in given or ()]
    dropped += [(GIVEN, rule) for rule in broken if rule is not None]
    given_read = given is not None and not any(broken)
    upkeep_read = getattr(reading, "upkeep", None)
    upkeep = (
        None if upkeep_read is None else kept(UPKEEP, _upkeep(upkeep_read, request))
    )

    missing: tuple[str, ...] = ()
    if given is not None and given_read:
        # A thing that is named and one that does not apply are both not
        # missing, so an entry of each kind for one thing needs no choice.
        spoken_of = {entry.thing for entry in given}
        wanted = {thing for entry in asked for thing in entry.things}
        missing = tuple(
            thing
            for thing in NAMED_THINGS
            if thing in wanted and thing not in spoken_of
        )
    return CheckedReading(
        limit=limit,
        silence=silence,
        asked=asked,
        given_read=given_read,
        missing=missing,
        upkeep=upkeep,
        dropped=tuple(dropped),
    )


def proposed_day(sent_on: datetime.date, days: int) -> datetime.date:
    """The day to decide by: `sent_on`, less one day, plus the number of
    days. The stored day is a day of UTC, and a request sent on an evening
    in the United States is stored under the next date, so the count begins
    at the earliest day it can have been sent. The day can be early and is
    never late."""
    return sent_on + datetime.timedelta(days=days - 1)


# --- The reader ----------------------------------------------------------------------


@dataclass(frozen=True)
class ReaderReply:
    """The reading as a reader returned it, or the reason there is none, and
    the four token counts. `reading` holds a model's own words until the
    check has read it: it is never logged, stored or put into an error."""

    reading: RequestReading | None
    no_reply: str | None
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0


class RequestReader(Protocol):
    """What the runner needs of a model, or of the stand-in for one."""

    model_id: str

    def read(self, request: ArchitecturalModelRequest) -> ReaderReply: ...


# --- The run

# The name the agent is created under, kept from staff members by
# `accounts/names.py`.
AGENT_NAME = "Architectural request agent"
# The command the agent proposes a day by. Its level is the agent's level for
# everything it does: at `off` nothing is read.
DAY_COMMAND = "record_architectural_decide_by_day"
# How long after it was sent a request is still taken, in days, so that
# switching the agent on does not read a company's whole past.
TAKEN_FOR_DAYS = 30

# What a reading's outcome and disposition can be, `READING_OUTCOMES` and
# `READING_DISPOSITIONS` of `architectural/models.py`, beside those that
# `why_not_sent`, `TOO_LARGE` and a reader's `no_reply` name themselves.
READ = "read"
NEEDS_PERSON = "needs_person"
USABLE = "usable"
LEVEL_OFF = "level_off"
CALL_FAILED = "call_failed"
UNPARSED = "unparsed"
INVALID_ANSWER = "invalid_answer"

# What became of a request in a run: a reading was recorded; it was not one
# to take; the reply was thrown away, and a later pass takes it; or somebody
# else recorded a reading first.
RECORDED = "recorded"
PASSED_OVER = "passed_over"
THROWN_AWAY = "thrown_away"
SKIPPED = "skipped"
# Why, where nothing was recorded: the request no longer waits, was read or
# is too old; or what it was read from moved.
GONE = "gone"
CHANGED = "changed"
# How the log's refusal says that a reading stands already.
ALREADY_CODES = ("already_read", "duplicate", "key_reuse_mismatch")


@dataclass(frozen=True)
class RequestDone:
    """What became of one request. `called` says that the reader was asked,
    and `stopped` why the run ends after it."""

    request_id: UUID
    state: str
    why: str | None = None
    reading_id: UUID | None = None
    outcome: str | None = None
    disposition: str | None = None
    day: datetime.date | None = None
    proposal_id: UUID | None = None
    called: bool = False
    stopped: str | None = None


def _to_take() -> Any:
    """The requests a run takes, by the one rule of `architectural/status.py`
    for those that wait: with no reading, and sent in the last thirty days by
    the database's date. The company must be set."""
    since = ownership.database_date() - datetime.timedelta(days=TAKEN_FOR_DAYS)
    return ArchitecturalRequest.objects.filter(
        requests_with_status("waiting"),
        architecturalreading__isnull=True,
        sent_on__gte=since,
    )


def requests_to_read(company_id: UUID) -> list[UUID]:
    """The company's requests a run takes, oldest first."""
    with transaction.atomic():
        set_company(company_id)
        return list(_to_take().order_by("id").values_list("id", flat=True))


def day_key(request_id: UUID) -> str:
    """The key the agent's proposal of a day is stored under."""
    return f"architectural-day:{request_id}"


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
    """What a request is read from, taken before the call and again before
    the writing: the level the agent has, and what the reader is sent, which
    holds the owner's text and the documents."""

    request: ArchitecturalRequest
    level: str
    sent: ArchitecturalModelRequest


def _request(request_id: UUID) -> ArchitecturalRequest:
    request = ArchitecturalRequest.objects.filter(pk=request_id).first()
    if request is None:
        raise RunStopped(
            f"{request_id} is not an architectural request of this company"
        )
    return request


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


def _ground(request_id: UUID, prompt: str) -> _Ground | str:
    """What a request is read from, or why no call is made for it: `gone`,
    or the disposition it is recorded with. The company must be set."""
    request = _request(request_id)
    if not _to_take().filter(pk=request_id).exists():
        return GONE
    level = autonomy_level(request.association_id, DAY_COMMAND)
    if level == "off":
        return LEVEL_OFF
    documents = _documents(request.association_id)
    owners = RequestSent(request.kind, request.text)
    reason = why_not_sent(owners, documents)
    if reason is not None:
        return reason
    sent = build_request(
        owners, documents, purpose={"request": str(request_id)}, prompt=prompt
    )
    return TOO_LARGE if is_too_large(sent) else _Ground(request, level, sent)


def ask_reader(
    reader: RequestReader,
    request: ArchitecturalModelRequest,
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
    """Raised inside a transaction of the runner to roll it back, a
    proposal with it."""

    def __init__(self, state: str, why: str) -> None:
        super().__init__(why)
        self.state = state
        self.why = why


def read_requests(
    company_id: UUID,
    request_ids: Iterable[UUID],
    reader: RequestReader,
    *,
    limit: int | None = None,
    on_read: Callable[[RequestDone], None] | None = None,
    pause: Callable[[float], None] | None = None,
    prompt: str = STAND_IN_MODEL,
) -> list[RequestDone]:
    """Read the requests given, in their order, one call at a time, and
    return what became of each one reached. One that needs no call is
    recorded with none. The run ends once the reader was asked for as many
    requests as `limit` says. `on_read` is called as each is done. `pause`
    waits between two attempts of one call; left out, it sleeps.

    Raises RunStopped where a call brought no reply, once its request is
    recorded as needing a person, and where the day the agent worked out did
    not end as a proposal, with nothing of that request recorded. The
    requests not yet reached stay as they are."""
    wait = wait_between_attempts if pause is None else pause
    done: list[RequestDone] = []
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


def _look(
    company_id: UUID, request_id: UUID, model_id: str, prompt: str
) -> tuple[Agent, _Ground] | RequestDone:
    """The first look at a request, in one transaction: the agent and what
    the request is read from, or what became of one that needs no call."""
    try:
        with transaction.atomic():
            set_company(company_id)
            ground = _ground(request_id, prompt)
            if isinstance(ground, str) and ground != GONE:
                # A row is to be written: the lock of the login that sent it
                # first, as every command of the request takes it and as the
                # third step does, and then what stands is asked again. Taken
                # after a key of a call, it could wait for a run that holds
                # the lock and waits for the key.
                lock_login(_request(request_id).portal_user_id)
                ground = _ground(request_id, prompt)
            if ground == GONE:
                return RequestDone(request_id, PASSED_OVER, why=GONE)
            agent = _agent(company_id)
            if isinstance(ground, _Ground):
                return agent, ground
            return _log(
                company_id,
                agent,
                request_id,
                NEEDS_PERSON,
                ground,
                model_id=model_id,
                prompt=prompt,
            )
    except _NothingKept as kept:
        return RequestDone(request_id, kept.state, why=kept.why)


def _read_one(
    company_id: UUID,
    request_id: UUID,
    reader: RequestReader,
    pause: Callable[[float], None],
    prompt: str,
) -> RequestDone:
    # 1. What the request is read from, in one transaction.
    looked = _look(company_id, request_id, reader.model_id, prompt)
    if isinstance(looked, RequestDone):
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
            # Every command of this request takes the lock of the login that
            # sent it first, so what is looked at here stands until this
            # commits: no day and no decision is recorded in between.
            lock_login(ground.request.portal_user_id)
            if reply is None:
                done = _write_no_reply(company_id, agent, ground, reader, prompt)
            else:
                done = _write(company_id, agent, ground, reply, reader, prompt)
    except _NothingKept as kept:
        done = RequestDone(request_id, kept.state, why=kept.why)
    return dataclasses.replace(done, called=True, stopped=stopped)


def _write_no_reply(
    company_id: UUID,
    agent: Agent,
    ground: _Ground,
    reader: RequestReader,
    prompt: str,
) -> RequestDone:
    """Give a request whose call brought no reply to a person. Nothing was
    made from what it was sent, so of the second look only whether it is
    still one to take is asked."""
    if not _to_take().filter(pk=ground.request.id).exists():
        raise _NothingKept(SKIPPED, GONE)
    return _log(
        company_id,
        agent,
        ground.request.id,
        NEEDS_PERSON,
        CALL_FAILED,
        model_id=reader.model_id,
        prompt=prompt,
        sections_sent=ground.sent.sections_sent,
    )


def _write(
    company_id: UUID,
    agent: Agent,
    ground: _Ground,
    reply: ReaderReply,
    reader: RequestReader,
    prompt: str,
) -> RequestDone:
    """Look again, propose the day as the agent where one was worked out and
    none is recorded, and record the reading as the system. The company must
    be set and the lock taken."""
    request = ground.request
    again = _ground(request.id, prompt)
    if isinstance(again, str):
        raise _NothingKept(THROWN_AWAY, again)
    # What is built again is what was sent: the same sections in force,
    # letter for letter.
    if again.level != ground.level or again.sent != ground.sent:
        raise _NothingKept(THROWN_AWAY, CHANGED)

    checked: CheckedReading | None = None
    if reply.reading is None:
        disposition = reply.no_reply or UNPARSED
    else:
        checked = check_reading(reply.reading, ground.sent)
        disposition = INVALID_ANSWER if checked.invalid else USABLE
    # The client refuses a request that is too large: it was not sent.
    sections_sent = 0 if disposition == TOO_LARGE else ground.sent.sections_sent
    if checked is None or checked.invalid:
        return _log(
            company_id,
            agent,
            request.id,
            NEEDS_PERSON,
            disposition,
            model_id=reader.model_id,
            prompt=prompt,
            sections_sent=sections_sent,
            reply=reply,
        )
    day: datetime.date | None = None
    if checked.limit is not None and checked.limit.days is not None:
        day = proposed_day(request.sent_on, checked.limit.days)
    proposal_id: UUID | None = None
    if day is not None and due.row_of(request.id) is None:
        proposal_id = _propose(request, day, agent)
    return _log(
        company_id,
        agent,
        request.id,
        READ,
        disposition,
        model_id=reader.model_id,
        prompt=prompt,
        found=_found(checked),
        day=day,
        proposal_id=proposal_id,
        sections_sent=sections_sent,
        reply=reply,
    )


def _propose(request: ArchitecturalRequest, day: datetime.date, agent: Agent) -> UUID:
    """Propose the day as the agent, for a request with none: the proposal's
    id. Any other end rolls back everything of the request and stops the
    run."""
    outcome = execute(
        DAY_COMMAND,
        {
            "request_id": str(request.id),
            "day": day.isoformat(),
            "none_recorded": True,
        },
        day_key(request.id),
        Actor.for_agent(agent),
    )
    if outcome.outcome != "proposed" or outcome.result is None:
        raise RunStopped(
            f"{DAY_COMMAND} ended {_ended(outcome)} for request {request.id}, "
            "where the agent may only propose; nothing of it is kept"
        )
    return UUID(outcome.result["proposal_id"])


def _source_of(source: Source) -> dict[str, str]:
    return {
        "document_id": source.document_id,
        "section_number": source.section_number,
        "quotation": source.quotation,
    }


def _found(checked: CheckedReading) -> dict[str, Any]:
    """What stood after the checks, as `log_architectural_reading` takes it.
    Of a part that was dropped only its name and its rule are handed on."""
    limit, silence, upkeep = checked.limit, checked.silence, checked.upkeep
    return {
        "limit": None
        if limit is None
        else {
            "source": _source_of(limit.source),
            "days": limit.days,
            "withheld": limit.withheld,
        },
        "silence": None
        if silence is None
        else {
            "source": _source_of(silence.source),
            "means": silence.means,
            # Named only where it is so, as the command stores it.
            **({"unconfirmed": True} if silence.unconfirmed else {}),
        },
        "asked": [
            {"source": _source_of(part.source), "things": list(part.things)}
            for part in checked.asked
        ],
        "given_read": checked.given_read,
        "missing": list(checked.missing),
        "upkeep": None
        if upkeep is None
        else {"source": _source_of(upkeep.source), "who": upkeep.who},
        "dropped": [{"part": part, "rule": rule} for part, rule in checked.dropped],
    }


def _log(
    company_id: UUID,
    agent: Agent,
    request_id: UUID,
    outcome: str,
    disposition: str,
    *,
    model_id: str,
    prompt: str,
    found: dict[str, Any] | None = None,
    day: datetime.date | None = None,
    proposal_id: UUID | None = None,
    sections_sent: int = 0,
    reply: ReaderReply | None = None,
) -> RequestDone:
    """Record what became of a request."""
    logged = reading_log.log_reading(
        company_id,
        {
            "request_id": str(request_id),
            "agent_id": str(agent.id),
            "outcome": outcome,
            "disposition": disposition,
            **(found or {}),
            "day": None if day is None else day.isoformat(),
            "proposal_id": None if proposal_id is None else str(proposal_id),
            "sections_sent": sections_sent,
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
            raise _NothingKept(SKIPPED, str(logged.error_code))
        raise RunStopped(f"log_architectural_reading: {request_id} {_ended(logged)}")
    return RequestDone(
        request_id=request_id,
        state=RECORDED,
        reading_id=UUID(logged.result["reading_id"]),
        outcome=outcome,
        disposition=disposition,
        day=day,
        proposal_id=proposal_id,
    )
