"""Makes the answer a person sees from what the child says of a PDF
(docs/specs/m5-2-a-pdf-that-holds-text.md, "What each kind of file looks like
to a person" and "Making the text").

Plain functions, with no process, no file and no database. What the child
says is held to its exact shape first: the child read a stranger's file, and
is believed in nothing else. The text in it is the stranger's whatever its
shape, and is data for whoever shows it.

Nothing is left out here and nothing is put right. A line that repeats, a
word that is broken and a page to doubt are marked, and a person decides.
"""

import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError

from onboarding.splitting import begins_a_section

MOST_PAGES = 300
MOST_TEXT_BYTES = 500_000

# A page with fewer letters gave little text.
ENOUGH_LETTERS = 200
# So many dots are a page that was scanned.
DOTS_OF_A_SCAN = 1_000_000
# One sign in so many that is no letter of any alphabet makes a page doubtful.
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
    "pdf_reader_failed",
    "pdf_reader_unavailable",
]
State = Literal["read", "little", "none", "failed", "unreadable"]
Doubt = Literal["picture_text", "columns_or_table", "not_read_parts"]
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
    parts: bool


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
    texts = [_lines(page.text) for page in said.pages]
    repeated = _repeated(texts)
    pages = tuple(
        _page(at, page, lines, repeated)
        for at, (page, lines) in enumerate(zip(said.pages, texts, strict=True))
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
    return Reading(pages, _hyphens(pages), said.repaired, said.attachments)


# --- The lines -----------------------------------------------------------------------

_SOFT = "\u00ad"
_JOINED_LETTERS = {
    "\ufb00": "ff",
    "\ufb01": "fi",
    "\ufb02": "fl",
    "\ufb03": "ffi",
    "\ufb04": "ffl",
    "\ufb05": "st",
    "\ufb06": "st",
}
_CHANGED = str.maketrans({**_JOINED_LETTERS, "\x00": "\ufffd"})
# A soft hyphen between two letters of one line says where the word could
# have been broken, and was not.
_SOFT_INSIDE = re.compile(rf"(?<=\w){_SOFT}(?=\w)")


def _lines(text: str) -> list[str]:
    """A page's lines. Letters that are drawn as one sign are written as the
    letters, a NUL, which cannot be saved, as the sign of a letter that was
    not read, and no other sign is changed."""
    whole = text.replace("\r\n", "\n").replace("\r", "\n").translate(_CHANGED)
    return [_SOFT_INSIDE.sub("", line).rstrip() for line in whole.split("\n")]


# --- Lines that repeat ---------------------------------------------------------------

# The first and the last lines of a page, among which a header or a footer is.
_AT_AN_END = 3
_ON_AT_LEAST = 3


def _ends_of(lines: Sequence[str]) -> list[int]:
    """The places of a page's first three and last three lines."""
    places = [at for at, line in enumerate(lines) if line.strip()]
    return sorted({*places[:_AT_AN_END], *places[-_AT_AN_END:]})


def _but_for_digits(line: str) -> str:
    return re.sub(r"[0-9]+", "#", " ".join(line.split()))


def _number_alone(line: str) -> int | None:
    """The number of a line that is a page's number and nothing else, as "12"
    or "- 12 -", or None."""
    found = re.fullmatch(r"\W*([0-9]{1,4})\W*", line)
    return None if found is None else int(found[1])


def _repeated(texts: Sequence[Sequence[str]]) -> set[tuple[int, int]]:
    """The page and the place of each line that stands at an end of its page
    and is the same, but for its digits, on half of the pages or more, and on
    three at least; and of each number alone that goes up with the pages. A
    line that begins a section is none, whatever it repeats."""
    ends = [
        (page, at, lines[at])
        for page, lines in enumerate(texts)
        for at in _ends_of(lines)
        if not begins_a_section(lines[at])
    ]
    on: dict[str, set[int]] = {}
    ahead: dict[int, set[int]] = {}
    for page, _, line in ends:
        number = _number_alone(line)
        if number is None:
            on.setdefault(_but_for_digits(line), set()).add(page)
        else:
            # How far the number is ahead of the page's place in the file.
            ahead.setdefault(number - page, set()).add(page)
    # Of an odd number of pages, half is the smaller half: a header of the
    # even pages stands on no more.
    enough = max(_ON_AT_LEAST, len(texts) // 2)
    found = set()
    for page, at, line in ends:
        number = _number_alone(line)
        if number is None:
            repeats = len(on[_but_for_digits(line)]) >= enough
        else:
            repeats = len(ahead[number - page]) >= _ON_AT_LEAST
        if repeats:
            found.add((page, at))
    return found


# --- A page --------------------------------------------------------------------------

_COMMON = frozenset(("the", "of", "and", "to", "in", "a", "is", "for", "or", "shall"))
_WORDS = re.compile(r"[^\W\d_]+")
# Signs that stand for no letter: the one put where a letter was not read,
# those left to each font to fill, and those that control a printer.
_NO_LETTER = re.compile(
    "[\ufffd\ue000-\uf8ff\U000f0000-\U0010ffff\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]"
)


def _letters(text: str) -> int:
    return sum(not one.isspace() for one in text)


def _makes_no_words(text: str, letters: int) -> bool:
    bad = len(_NO_LETTER.findall(text))
    if bad and bad * ONE_BAD_IN >= letters:
        return True
    return letters >= ENOUGH_LETTERS and _COMMON.isdisjoint(
        word.casefold() for word in _WORDS.findall(text)
    )


def _page(
    at: int, said: PageSaid, lines: Sequence[str], repeated: set[tuple[int, int]]
) -> Page:
    made = tuple(
        Line(line, (at, place) in repeated) for place, line in enumerate(lines)
    )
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
    if said.parts:
        doubts.append("not_read_parts")
    return Page(at + 1, made, state, tuple(doubts), said.pictures > 0)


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
_BROKEN = re.compile(
    rf"(?P<word>\w+(?:[-\u2010'\u2019]\w+)*)(?P<sign>[-\u2010{_SOFT}])$"
)
_GOES_ON = re.compile(r"(?P<word>[^\W\d_]\w*(?:[-\u2010'\u2019]\w+)*)")


def _spelled(word: str) -> str:
    return word.casefold().replace("\u2010", "-").replace("\u2019", "'")


def _hyphens(pages: Sequence[Page]) -> tuple[Hyphen, ...]:
    """Each word that a line's end breaks, a page's end too, with the way it
    stands elsewhere in the document. Where neither way does, or both do, it
    is the person's."""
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
        if _LONGEST_WORD in (len(broken[0]), len(goes_on[0])):
            continue
        joined, kept = f"{before}{after}", f"{before}-{after}"
        suggested: Suggested | None = None
        if broken["sign"] == _SOFT:
            suggested = "joined"
        elif bool(stands[_spelled(joined)]) != bool(stands[_spelled(kept)]):
            suggested = "joined" if stands[_spelled(joined)] else "kept"
        found.append(Hyphen(page, place, joined, kept, suggested))
    return tuple(found)
