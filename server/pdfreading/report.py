"""Makes the answer a person sees from what the child says of a PDF
(docs/specs/m5-2-a-pdf-that-holds-text.md, "What each kind of file looks like
to a person" and "Making the text").

Plain functions, with no process, no file and no database. What the child
says is held to its exact shape first: the child read a stranger's file, and
is believed in nothing else. The text in it is the stranger's whatever its
shape, and is data for whoever shows it.

Nothing is left out here and nothing is put right. A line that repeats, a
word that is broken and a page to doubt are marked, and a person decides. A
sign that is no letter is written as one that a person can see.
"""

import re
import unicodedata
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import islice, pairwise
from typing import Annotated, Literal, NamedTuple

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError

from onboarding.splitting import begins_a_section

MOST_PAGES = 300
MOST_TEXT_BYTES = 500_000

# A page with fewer letters gave little text.
ENOUGH_LETTERS = 200
# So many dots are a page that was scanned.
DOTS_OF_A_SCAN = 1_000_000
# One sign in so many that is no letter of any alphabet, and the page is said
# to hold letters that make no words. Any one such sign is told of.
ONE_BAD_IN = 50

RefusedCode = Literal[
    "not_a_pdf",
    "pdf_protected",
    "pdf_broken",
    "pdf_is_a_scan",
    "pdf_has_no_text",
    "pdf_too_many_pages",
    "pdf_too_much_text",
    "pdf_too_slow",
    "pdf_too_slow_to_arrive",
    "pdf_reader_busy",
    "pdf_reader_failed",
    "pdf_reader_unavailable",
]
State = Literal["read", "little", "none", "failed", "unreadable"]
Doubt = Literal[
    "picture_text",
    "columns_or_table",
    "drawn_later",
    "not_read_parts",
    "signs_not_read",
    "raised_number",
    "may_be_missing",
]
Suggested = Literal["joined", "kept"]


@dataclass(frozen=True)
class Refused:
    code: RefusedCode
    # How many pages, or bytes of text, where there are too many.
    number: int | None = None


@dataclass(frozen=True)
class Line:
    text: str
    repeated: bool


@dataclass(frozen=True)
class Page:
    page: int
    lines: tuple[Line, ...]
    state: State
    doubts: tuple[Doubt, ...]
    has_picture: bool
    # The lines, from 1, with a small raised number that stands right behind
    # another number. A space was put between the two.
    raised: tuple[int, ...] = ()


@dataclass(frozen=True)
class Hyphen:
    """A word that is broken at the end of a line, by the line's place on its
    page, from 1; the two ways to write it; and what the document says."""

    page: int
    line: int
    joined: str
    kept: str
    suggested: Suggested | None


@dataclass(frozen=True)
class Reading:
    pages: tuple[Page, ...]
    hyphens: tuple[Hyphen, ...]
    repaired: bool
    attachments: bool


# --- What the child says -------------------------------------------------------------


class _Said(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class PageSaid(_Said):
    text: str
    failed: bool
    hidden: bool
    pictures: Annotated[int, Field(ge=0)]
    dots: Annotated[int, Field(ge=0)]
    columns: bool
    late: bool
    parts: bool
    faults: bool


class ReadSaid(_Said):
    pages: Annotated[list[PageSaid], Field(min_length=1, max_length=MOST_PAGES)]
    repaired: bool
    attachments: bool


class RefusedSaid(_Said):
    refused: Literal["protected", "broken", "too_many_pages", "too_much_text"]
    number: Annotated[int, Field(ge=0, lt=1 << 53)] | None


_SAID: TypeAdapter[ReadSaid | RefusedSaid] = TypeAdapter(ReadSaid | RefusedSaid)
_CODES: dict[str, RefusedCode] = {
    "protected": "pdf_protected",
    "broken": "pdf_broken",
    "too_many_pages": "pdf_too_many_pages",
    "too_much_text": "pdf_too_much_text",
}


def answer(said: bytes) -> Reading | Refused:
    """The answer from what the child wrote, or why there is none."""
    try:
        found = _SAID.validate_json(said)
    except ValidationError:
        return Refused("pdf_reader_failed")
    if isinstance(found, RefusedSaid):
        return Refused(_CODES[found.refused], found.number)
    return reading_of(found)


def reading_of(said: ReadSaid) -> Reading | Refused:
    read = [_lines(page.text) for page in said.pages]
    texts = [[line.text for line in lines] for lines in read]
    repeated = _repeated(texts)
    pages = tuple(
        _page(at, page, lines, repeated)
        for at, (page, lines) in enumerate(zip(said.pages, read, strict=True))
    )
    refused = _refusal(pages, any(any(map(str.strip, lines)) for lines in texts))
    if refused is not None:
        return refused
    size = sum(
        len(line.text.encode("utf-8", "replace")) + 1
        for page in pages
        for line in page.lines
        if not line.repeated
    )
    if size > MOST_TEXT_BYTES:
        return Refused("pdf_too_much_text", size)
    soft = {
        (at, place)
        for at, lines in enumerate(read, 1)
        for place, line in enumerate(lines, 1)
        if line.ends_soft
    }
    inside = any(line.is_soft_inside for lines in read for line in lines)
    return Reading(
        pages, _hyphens(pages, soft, inside), said.repaired, said.attachments
    )


# --- The lines -----------------------------------------------------------------------

_SOFT = "\u00ad"
# Stands before a small raised number that follows another number; `child.py`
# holds the same one.
RAISED = "\ufdd0"
# The sign that is drawn for a letter that was not read.
UNREAD = "\ufffd"
_JOINED_LETTERS = {
    "\ufb00": "ff",
    "\ufb01": "fi",
    "\ufb02": "fl",
    "\ufb03": "ffi",
    "\ufb04": "ffl",
    "\ufb05": "st",
    "\ufb06": "st",
}
# The kinds of sign that show a person nothing, or stand for no letter: those
# that control a printer or the direction of a line, those with no width, those
# left to each font to fill, and numbers that no letter has.
_NO_LETTER = frozenset(("Cc", "Cf", "Co", "Cn", "Cs", "Zl", "Zp"))


class _Line(NamedTuple):
    text: str
    ends_soft: bool
    is_soft_inside: bool
    is_raised: bool


def _lines(text: str) -> list[_Line]:
    """A page's lines, with where a soft hyphen and a small raised number
    stood. Letters that are drawn
    as one sign are written as the letters. A soft hyphen is a hyphen to who
    sees the page, and many programs write each hyphen so: it is written as
    one. A sign that would show a person nothing is written as the sign of a
    letter that was not read. No other sign is changed."""
    whole = text.replace("\r\n", "\n").replace("\r", "\n")
    changed = {
        sign: UNREAD
        for sign in set(whole)
        if sign not in "\t\n" and unicodedata.category(sign) in _NO_LETTER
    }
    changed |= {**_JOINED_LETTERS, _SOFT: "-", RAISED: " "}
    table = str.maketrans(changed)
    return [
        _Line(
            line.translate(table).rstrip(),
            line.endswith(_SOFT),
            _SOFT in line[:-1],
            RAISED in line,
        )
        for line in map(str.rstrip, whole.split("\n"))
    ]


# --- Lines that repeat ---------------------------------------------------------------

# The first and the last lines of a page, among which a header or a footer is.
_AT_AN_END = 3
_ON_AT_LEAST = 3
# Each number of a line is looked at with all the rest of it, which takes a
# while of a line without an end. No header counts among more numbers.
_MOST_NUMBERS = 10

# A number that counts by itself: no part of "4.2", "1,000", "3-12" or "5/6".
_COUNTS = re.compile(r"(?<![0-9])(?<![0-9][.,/-])[0-9]{1,4}(?![0-9]|[.,/-][0-9])")
_NUMBER_ALONE = re.compile(r"\W*[0-9]+\W*")
# "4." and "(4)" are the number of a rule, and "- 4 -" is that of a page.
_NUMBER_OF_A_RULE = re.compile(r"[0-9]\s*[.):]|[(#\u00a7]\s*[0-9]")
_HEADING = re.compile(
    r"\u00a7|\b(?:articles?|sections?|sec\.?|rules?|chapters?|parts?|paragraphs?|para\.?"
    r"|clauses?|items?|exhibits?|schedules?|appendix|amendments?|lots?|units?|phases?"
    r"|buildings?|tracts?|parcels?|steps?|tables?|figures?|no\.?|number)"
    r"(?:\s*[0-9]+|\s+(?:[ivxlc]+|[a-z]))\b",
    re.IGNORECASE,
)
_MONTHS = (
    r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?"
    r"|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
)
# What a rule turns on: money, a share, a time or a date.
_AMOUNT_OR_DATE = re.compile(
    r"[$\u20ac\u00a3\u00a2%]"
    r"|\b(?:dollars?|cents?|usd|percent|hours?|days?|weeks?|months?|years?)\b"
    rf"|\b{_MONTHS}\.?\s*[0-9]|[0-9](?:st|nd|rd|th)?\s+(?:day\s+of\s+)?{_MONTHS}\b"
    r"|[0-9]{1,4}[/.-][0-9]{1,2}[/.-][0-9]{1,4}|\b[0-9]{1,2}/[0-9]{4}\b"
    r"|\b(?:1[89]|20)[0-9]{2}\b",
    re.IGNORECASE,
)

# What a line is on each page it repeats on: at which end of the page it
# stands, its words, and how far a number in it is ahead of the page's place
# in the file, with the number's place among the words.
_Same = tuple[str, str, int | None]


def _ends_of(lines: Sequence[str]) -> tuple[list[int], list[int]]:
    """The places of a page's first three lines and of its last three, each
    from the edge of the page inwards."""
    places = [at for at, line in enumerate(lines) if line.strip()]
    return places[:_AT_AN_END], places[: -_AT_AN_END - 1 : -1]


def _may_repeat(line: str) -> bool:
    """Whether a line can be a header, a footer or a page's number at all. One
    that a rule can turn on is none, whatever it repeats: left in the text, a
    header is a line too many, and a rule that is left out is lost."""
    if _NUMBER_ALONE.fullmatch(line):
        return _NUMBER_OF_A_RULE.search(line) is None
    return not (
        begins_a_section(line) or _HEADING.search(line) or _AMOUNT_OR_DATE.search(line)
    )


def _same_as(end: str, line: str, page: int) -> list[_Same]:
    """What the line would be on another page: the same, or, for each number
    in it, the same with that number as much greater as the page is later."""
    words = " ".join(line.split())
    same: list[_Same] = []
    if not _NUMBER_ALONE.fullmatch(words):
        same.append((end, words, None))
    numbers = list(islice(_COUNTS.finditer(words), _MOST_NUMBERS + 1))
    for found in numbers if len(numbers) <= _MOST_NUMBERS else ():
        but_for_it = f"{words[: found.start()]}#{words[found.end() :]}"
        same.append((end, but_for_it, int(found[0]) - page))
    return same


def _is_on_enough(on: set[int], pages: int) -> bool:
    """Whether a line stands on half of the pages, half a page counted as one,
    and on three at least. Or, since headers can take turns, on each page of
    the odd ones alone or of the even ones, but for a first page without."""
    if len(on) < _ON_AT_LEAST:
        return False
    if len(on) * 2 >= pages:
        return True
    of_its_kind = set(range(min(on) % 2, pages, 2))
    return on <= of_its_kind and of_its_kind - on <= {0}


def _repeated(texts: Sequence[Sequence[str]]) -> set[tuple[int, int]]:
    """The page and the place of each line that stands at an end of its page
    and is the same on enough of them, or the same but for one number that
    goes up with the pages. In doubt a line is none."""
    on: dict[_Same, dict[int, int]] = {}
    for page, lines in enumerate(texts):
        for end, places in zip(("top", "bottom"), _ends_of(lines), strict=True):
            for at in places:
                if _may_repeat(lines[at]):
                    for same in _same_as(end, lines[at], page):
                        # Of two on one page, the one at the edge.
                        on.setdefault(same, {}).setdefault(page, at)
    return {
        place
        for places in on.values()
        if _is_on_enough(set(places), len(texts))
        for place in places.items()
    }


# --- A page --------------------------------------------------------------------------

_COMMON = frozenset(("the", "of", "and", "to", "in", "a", "is", "for", "or", "shall"))
_WORDS = re.compile(r"[^\W\d_]+")


def _letters(text: str) -> int:
    return sum(not one.isspace() for one in text)


def _makes_no_words(text: str, letters: int) -> bool:
    bad = text.count(UNREAD)
    if bad and bad * ONE_BAD_IN >= letters:
        return True
    return letters >= ENOUGH_LETTERS and _COMMON.isdisjoint(
        word.casefold() for word in _WORDS.findall(text)
    )


def _page(
    at: int,
    said: PageSaid,
    lines: Sequence[_Line],
    repeated: set[tuple[int, int]],
) -> Page:
    made = tuple(
        Line(line.text, (at, place) in repeated) for place, line in enumerate(lines)
    )
    raised = tuple(place for place, line in enumerate(lines, 1) if line.is_raised)
    own = "\n".join(line.text for line in made if not line.repeated)
    letters = _letters(own)
    state: State = "read"
    if said.failed:
        state = "failed"
    elif _makes_no_words(own, letters):
        state = "unreadable"
    elif letters == 0:
        state = "none"
    elif letters < ENOUGH_LETTERS:
        state = "little"
    doubts: list[Doubt] = []
    if said.hidden or (letters >= ENOUGH_LETTERS and said.dots >= DOTS_OF_A_SCAN):
        doubts.append("picture_text")
    if said.columns:
        doubts.append("columns_or_table")
    elif said.late:
        # Of columns it is said already that their words can be out of order.
        doubts.append("drawn_later")
    if said.parts:
        doubts.append("not_read_parts")
    if any(UNREAD in line.text for line in made):
        doubts.append("signs_not_read")
    if raised:
        doubts.append("raised_number")
    if said.faults:
        doubts.append("may_be_missing")
    return Page(at + 1, made, state, tuple(doubts), said.pictures > 0, raised)


def _refusal(pages: Sequence[Page], has_text: bool) -> Refused | None:
    """A file of pictures, or one with nothing to show. A page that could not
    be read may have held text, so of a file with one it is not said that
    there was none."""
    letters = [
        _letters("".join(line.text for line in page.lines if not line.repeated))
        for page in pages
    ]
    failed = any(page.state == "failed" for page in pages)
    if (
        not failed
        and max(letters) < ENOUGH_LETTERS
        and any(page.has_picture for page in pages)
    ):
        return Refused("pdf_is_a_scan")
    if not has_text:
        return Refused("pdf_reader_failed" if failed else "pdf_has_no_text")
    return None


# --- Words that are broken at a line's end -------------------------------------------

_LONGEST_WORD = 100
_WORD = re.compile(r"\w+(?:[-\u2010'\u2019]\w+)*")
_BROKEN = re.compile(r"(?P<word>\w+(?:[-\u2010'\u2019]\w+)*)[-\u2010]$")
_GOES_ON = re.compile(r"(?P<word>[^\W_]\w*(?:[-\u2010'\u2019]\w+)*)")


def _spelled(word: str) -> str:
    return word.casefold().replace("\u2010", "-").replace("\u2019", "'")


def _hyphens(
    pages: Sequence[Page], soft: set[tuple[int, int]], inside: bool
) -> tuple[Hyphen, ...]:
    """Each word that a line's end breaks, a page's end too, with the way it
    stands elsewhere in the document. Where neither way does, or both do, it
    is the person's. A soft hyphen says that the word is one, unless the
    document has them `inside` its lines too, where a hyphen is meant.

    A number is never put together unasked: "10-" and "15 days" are not 1015
    days. A line that a plain hyphen ends and a number follows is no broken
    word, as "pages 12-" and "14", and stays as it is."""
    lines = [
        (page.page, place, line.text)
        for page in pages
        for place, line in enumerate(page.lines, 1)
        if not line.repeated and line.text.strip()
    ]
    stands = Counter(
        _spelled(word) for _, _, text in lines for word in _WORD.findall(text)
    )
    found = []
    for (page, place, text), (_, _, below) in pairwise(lines):
        # Only so much of each line is looked at: a word is short, and a line
        # without an end would be looked through once for each of its letters.
        broken = _BROKEN.search(text[-_LONGEST_WORD:])
        goes_on = _GOES_ON.match(below.lstrip()[:_LONGEST_WORD])
        if broken is None or goes_on is None:
            continue
        before, after = broken["word"], goes_on["word"]
        is_soft = (page, place) in soft
        if after[0].isdigit() and not is_soft:
            continue
        if _LONGEST_WORD in (len(broken[0]), len(goes_on[0])):
            continue
        joined, kept = f"{before}{after}", f"{before}-{after}"
        suggested: Suggested | None = None
        as_joined, as_kept = stands[_spelled(joined)], stands[_spelled(kept)]
        if bool(as_joined) != bool(as_kept):
            suggested = "joined" if as_joined else "kept"
        elif is_soft and not inside and not as_kept:
            suggested = "joined"
        if suggested == "joined" and (before[-1].isdigit() or after[0].isdigit()):
            suggested = None
        found.append(Hyphen(page, place, joined, kept, suggested))
    return tuple(found)
