"""Splits the pasted text of a governing document into its numbered sections
(docs/specs/m5-1-association-onboarding.md, "The two forms").

`split_sections` is a plain function of the text, whether it is an
amendment's, and what the person answered so far. It stores nothing and
drops nothing: what stands in no section is returned with it, and a line of a
section that begins with a number and was not taken for one is named.

Where the text can be read two ways it asks, one question at a time, since
what a later line is can depend on the answer.

This module imports nothing of Django and no model client.
"""

import re
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field

from agents.quoting import SENTENCE_MARKS, one_spaced, sentence_bounds

# The most characters of a line that is a heading whole, and of an article's
# line after its number.
MAX_HEADING = 120
MAX_ARTICLE_TITLE = 110
# The most numbers a document can skip before one that is taken.
MAX_STEP = 3
# The marks that can open a heading, as in "Section 2. "Late Fee" means".
_OPENING = "\"'\u201c\u2018\u00ab([{"
# An amendment's text with a longer sentence names nothing.
MAX_SENTENCE = 2_000
# So many numbers that stand again with their heading are a table of contents.
CONTENTS_FROM = 3

BEFORE = "before"
ARTICLE = "article"
CONTENTS = "contents"

Number = tuple[int, ...]


@dataclass(frozen=True)
class Answers:
    """What the person answered. `twice` holds, for the first line of a
    question, the line that is the section, and `wrapped`, for a line that may
    go on from the one above it, whether it begins a section."""

    contents: bool | None = None
    twice: Mapping[int, int] = field(default_factory=dict)
    wrapped: Mapping[int, bool] = field(default_factory=dict)


@dataclass(frozen=True)
class LineNumber:
    """A line of a section's text that begins with a number."""

    number: str
    line: int


@dataclass(frozen=True)
class Renumbered:
    """The article and the number a section has in the text, where it is
    saved under another."""

    article: str
    number: str


@dataclass(frozen=True)
class SplitSection:
    number: str
    heading: str
    body: str
    line: int
    missing: tuple[str, ...] = ()
    numbers_in_text: tuple[LineNumber, ...] = ()
    # The lines of its text that look like a title.
    titles_in_text: tuple[int, ...] = ()
    renumbered: Renumbered | None = None


@dataclass(frozen=True)
class Outside:
    """Text that stands in no section, and will not be saved."""

    text: str
    line: int
    reason: str
    before_section: int


@dataclass(frozen=True)
class Twice:
    """One number at two places, of which one is the section."""

    number: str
    first_line: int
    first_heading: str
    later_line: int
    later_heading: str


@dataclass(frozen=True)
class Wrapped:
    """A line that a section can begin at, under one that ended no sentence:
    "The Board must answer within" and then "5 Business Days of the notice"."""

    number: str
    line: int
    heading: str
    above: str


@dataclass(frozen=True)
class Contents:
    """The numbers and headings begin again at a line."""

    until_line: int


@dataclass(frozen=True)
class Split:
    sections: tuple[SplitSection, ...]
    outside: tuple[Outside, ...]
    question: Twice | Wrapped | Contents | None
    begins_again: bool
    # Every line that waits for the same answer as a `Wrapped` question, that
    # one among them, as long as each begins a section.
    wrapped: tuple[Wrapped, ...] = ()


# --- The lines -----------------------------------------------------------------------

# "4.2", "Section 4.2.", "7": one or two digits a part. "2025" is none.
_NUMBERED = re.compile(
    r"\s*(?P<word>section\s+)?(?P<number>[0-9]{1,2}(?:\.[0-9]{1,2})*)(?P<stop>\.?)\s+(?P<rest>\S.*)",
    re.IGNORECASE,
)
_ARTICLE = re.compile(
    r"\s*(?:ARTICLE|Article)\s+(?P<numeral>[0-9]{1,2}|[IVXLC]+)\b(?P<rest>.*)"
)
_ROMAN = re.compile(r"(?:XC|XL|L?X{0,3})(?:IX|IV|V?I{0,3})")
_ROMAN_VALUES = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}


def begins_a_section(line: str) -> bool:
    """Whether a line begins as a section does: with a number of one or more
    parts, and then a capital letter. Whether it is one, the split says."""
    found = _NUMBERED.fullmatch(line)
    return found is not None and _follows_a_number(found["rest"].strip())


def _follows_a_number(rest: str) -> bool:
    return rest.lstrip(_OPENING)[:1].isupper() and not rest.lower().startswith(
        "of the "
    )


def _roman(numeral: str) -> int | None:
    """The number a Roman numeral writes, up to 99, or None."""
    if not numeral or _ROMAN.fullmatch(numeral) is None:
        return None
    values = [_ROMAN_VALUES[letter] for letter in numeral]
    return sum(
        -value if value < max(values[place:]) else value
        for place, value in enumerate(values)
    )


def _dotted(number: Number) -> str:
    return ".".join(map(str, number))


def _ends_a_sentence(text: str) -> bool:
    return bool(sentence_bounds(one_spaced(text))[1])


@dataclass(frozen=True)
class _Article:
    numeral: str
    number: int


@dataclass(frozen=True)
class _Start:
    """A line that can start a section, by rules 1 and 2. `number` is what it
    is saved as, once numbering that begins again is worked out."""

    line: int
    written: Number
    number: Number
    says_section: bool
    # Whether a full stop follows the number.
    has_stop: bool
    rest: str
    article: _Article | None

    @property
    def heading(self) -> str:
        """Its heading, or, of a line with none, how the line begins."""
        return _heading_and_rest(self.rest)[0] or self.rest[:MAX_HEADING].strip()

    @property
    def is_worded(self) -> bool:
        """Whether its number is a section's by its form, and not such a one
        as a list's items have too: "4.2", "Section 2"."""
        return self.says_section or len(self.written) > 1


_A_VERB = re.compile(
    r"\b(?:is|are|was|were|be|been|shall|may|must|will|can|cannot|has|have|does|do"
    r"|applies|apply|governs?|provides?|requires?|says?|states?|sets?)\b"
)


def _article_of(line: str) -> _Article | None:
    """The article a line begins, or None. "Article IV of the Declaration
    applies" begins none."""
    found = _ARTICLE.fullmatch(line)
    if found is None:
        return None
    numeral = found["numeral"]
    number = int(numeral) if numeral[0].isdigit() else _roman(numeral)
    if not number:
        return None
    title = found["rest"].removeprefix(".").strip(" \t\xa0:-\u2013\u2014")
    if len(title) > MAX_ARTICLE_TITLE or _ends_a_sentence(title):
        return None
    if title and not title.lstrip(_OPENING)[:1].isupper():
        return None
    # "Article V Assessments are due monthly" is a line of text.
    if _A_VERB.search(title):
        return None
    return _Article(numeral, number)


_INITIALS = re.compile(
    r"(?:^|\s)(?:[A-Za-z]\.)+[A-Za-z]$|(?:^|\s)(?:No|Mr|Mrs|Ms|Dr|St)$"
)


def _heading_and_rest(line: str) -> tuple[str, str]:
    """The heading of a section's first line, and what of the line is text:
    the whole line where it is short and ends no sentence, and otherwise the
    words up to the first full stop. That of "U.S." is none. Where those
    words are too many for a heading there is none, and all is text."""
    text = line.strip()
    if len(text) <= MAX_HEADING and not _ends_a_sentence(text):
        return text, ""
    for stop in re.finditer(r"\.(?=\s|$)", text[: MAX_HEADING + 2]):
        heading = text[: stop.start()].strip()
        if len(heading) <= MAX_HEADING and _INITIALS.search(heading) is None:
            return heading, text[stop.end() :].strip()
    return (text, "") if len(text) <= MAX_HEADING else ("", text)


# The words that a heading writes small.
_SMALL_WORDS = frozenset(
    {"a", "an", "and", "as", "at", "by", "for", "from", "in", "of", "on", "or"}
    | {"the", "to", "with", "without", "per"}
)
_QUOTED_TERM = re.compile(
    '["\u201c\'\u2018](?P<term>[^"\u201c\u201d]{1,118}?)["\u201d\'\u2019](?!\\w)'
)


def _is_a_sentence(text: str, is_all: bool) -> bool:
    """Whether the words up to a line's first full stop are a sentence of the
    text and no heading: they hold a verb, or, where they are all the text
    there is, a colon or a word that no heading writes small."""
    if _A_VERB.search(text) or re.search(r"\bmeans?\b", text):
        return True
    words = re.findall(r"[^\W\d_][\w'\u2019]*", text)
    return is_all and (
        ":" in text
        or any(word[0].islower() and word not in _SMALL_WORDS for word in words)
    )


def _heading_and_text(line: str, below: str) -> tuple[str, str]:
    """The heading of a section and its text, from its first line and what
    stands below it. A sentence is text, with its full stop, since only a
    whole sentence can be quoted. Its heading is then the term in quotation
    marks it opens with, as in "'Late Fee' means $25.00.", or the words
    before its colon, or none."""
    text = line.strip()
    heading, rest = _heading_and_rest(line)
    if (
        heading
        and text.startswith(f"{heading}.")
        and _is_a_sentence(heading, not rest and not below.strip())
    ):
        term = _QUOTED_TERM.match(text)
        before, colon, _ = heading.partition(":")
        if term is not None:
            heading = term["term"].strip(" ,")
        elif colon and not _A_VERB.search(before):
            heading = before.strip()
        else:
            heading = ""
        rest = text
    return heading, f"{rest}\n{below}".strip()


def _read_lines(
    lines: Sequence[str],
) -> tuple[dict[int, _Start], dict[int, _Article], bool]:
    """The lines that can start a section, those that begin an article, each
    by its place, and whether numbering begins again under each article."""
    starts: dict[int, _Start] = {}
    articles: dict[int, _Article] = {}
    under: _Article | None = None
    first_of: dict[int, Number] = {}
    for place, line in enumerate(lines):
        if article := _article_of(line):
            articles[place] = under = article
            continue
        found = _NUMBERED.fullmatch(line)
        if found is None:
            continue
        rest = found["rest"].strip()
        if not _follows_a_number(rest):
            continue
        number = tuple(map(int, found["number"].split(".")))
        starts[place] = _Start(
            place + 1,
            number,
            number,
            bool(found["word"]),
            bool(found["stop"]),
            rest,
            under,
        )
        if under is not None:
            first_of.setdefault(under.number, number)
    # Only an article whose first section is a 1 begins again: the items of a
    # list under section 4.1 stand after it.
    begins_again = sum(number == (1,) for number in first_of.values()) > 1
    if begins_again:
        for place, start in starts.items():
            if start.article is not None and len(start.written) == 1:
                starts[place] = _Start(
                    start.line,
                    start.written,
                    (start.article.number, *start.written),
                    start.says_section,
                    start.has_stop,
                    start.rest,
                    start.article,
                )
    return starts, articles, begins_again


# --- Which number may follow ---------------------------------------------------------


def _missing_before(last: Number, number: Number) -> tuple[str, ...] | None:
    """The numbers that are skipped where `number` may follow `last`, or None
    where it may not (rule 3)."""
    if number == (*last, 1):
        return ()
    for level in range(len(last)):
        kept, part = last[:level], last[level]
        after = number[level + 1 :]
        if number[:level] != kept or len(number) <= level:
            continue
        step = number[level] - part
        # What stood after the part is left out, or is 1 in the next place or
        # in each place.
        places_after = len(last) - level - 1
        if not 1 <= step <= MAX_STEP or after not in ((), (1,), (1,) * places_after):
            continue
        return tuple(_dotted((*kept, part + one)) for one in range(1, step))
    return None


# --- A table of contents -------------------------------------------------------------


def _bare(heading: str) -> str:
    """A heading with the dots and the page number at its end left aside."""
    text = one_spaced(heading).casefold()
    return text.rstrip("0123456789").rstrip(" .\u2026\u00b7_")


def _contents_until(starts: Mapping[int, _Start]) -> int | None:
    """The line at which the numbers and headings begin again, where three or
    more numbers stand again with the heading they had, or None."""
    first: dict[tuple[Number, str], int] = {}
    again: dict[tuple[Number, str], int] = {}
    for place in sorted(starts):
        key = (starts[place].number, _bare(starts[place].heading))
        if key in first:
            again.setdefault(key, place)
        else:
            first[key] = place
    if len({number for number, _ in again}) < CONTENTS_FROM:
        return None
    return again[min(again, key=lambda key: first[key])] + 1


# --- The walk ------------------------------------------------------------------------


@dataclass(frozen=True)
class _Taken:
    start: _Start
    missing: tuple[str, ...]


@dataclass(frozen=True)
class _Walk:
    """What the walk over the lines made of them."""

    taken: dict[int, _Taken]
    refused: list[int]
    question: Twice | Wrapped | None
    wrapped: tuple[Wrapped, ...]


def _items(starts: Mapping[int, _Start]) -> set[int]:
    """The lines that a list's items look like: a number of one part, not
    worded as a section, that is 1 or follows the line numbered one less."""
    items = set()
    before: Number = ()
    for place in sorted(starts):
        one = starts[place]
        if not one.is_worded and one.written[0] in (1, *(n + 1 for n in before[:1])):
            items.add(place)
        before = one.written if len(one.written) == 1 else ()
    return items


def _standing_again(
    starts: Mapping[int, _Start], left_out: Collection[int] = ()
) -> dict[int, _Start]:
    """For each line, the first later one with its number and another
    heading, but for those that are left out, where there is one. It goes
    over the lines once, from the last to the first."""
    again: dict[int, _Start] = {}
    next_of: dict[Number, tuple[int, str]] = {}
    for place in sorted(starts, reverse=True):
        one = starts[place]
        heading = _bare(one.heading)
        if one.number in next_of:
            later, its_heading = next_of[one.number]
            if its_heading != heading:
                again[place] = starts[later]
            elif later in again:
                again[place] = again[later]
        if place not in left_out:
            next_of[one.number] = place, heading
    return again


def _once_before_a_lower(starts: Mapping[int, _Start]) -> dict[int, Number]:
    """For each line whose number stands nowhere else and is greater than the
    next line's, that next number. Where such a line would skip some numbers,
    and the next one is the very number that was due, it is a wrapped line,
    as "Section 7. The Board may waive it." between 4.1 and 4.2. It is text
    then, and is named in the section it stands in."""
    times: dict[Number, int] = {}
    for start in starts.values():
        times[start.number] = times.get(start.number, 0) + 1
    places = sorted(starts)
    return {
        one: starts[then].number
        for then, one in zip(places[1:], places[:-1], strict=True)
        if times[starts[one].number] == 1 and starts[then].number < starts[one].number
    }


# A line that ends with one of these goes on, whatever begins the next.
_GOES_ON = re.compile(
    r"(?:,|\b(?:a|an|and|any|as|at|by|each|every|for|from|in|into|is|least|most|no|of"
    r"|on|or|over|per|sections?|see|than|that|the|to|under|until|upon|with|within))$",
    re.IGNORECASE,
)


# A line shorter than this was not broken because a page is so wide.
_SHORT_LINE = 40


# "7", "- 7 -", "Page 7", "Page 7 of 40".
_PAGE_NUMBER = re.compile(
    r"(?:page\s+)?[-\u2013\u2014]?\s*[0-9]{1,4}\s*[-\u2013\u2014]?(?:\s*of\s+[0-9]{1,4})?",
    re.IGNORECASE,
)


def _is_between(line: str) -> bool:
    """Whether a line is empty or is a page's number and nothing else."""
    return not line or (len(line) <= 30 and _PAGE_NUMBER.fullmatch(line) is not None)


def _unfinished_above(
    place: int,
    rows: Sequence[str],
    starts: Mapping[int, _Start],
    articles: Mapping[int, _Article],
) -> str | None:
    """The line above one that can start a section, where the two may be one
    sentence, or None. The upper one ends no sentence, and is no heading and
    no title. A number written as a section's, "4.2", "Section 5" or "5.", is
    asked about only where the line above ends as no text does, as with
    "within": rules are often written with no full stop at their end. And so
    is any number under a short line, or under an empty one.

    Empty lines, and a page's number between two pages of a PDF, are looked
    past."""
    at = place - 1
    while at >= 0 and _is_between(rows[at].strip()):
        at -= 1
    above = rows[at].strip() if at >= 0 else ""
    if not above or at in articles or _ended_a_sentence(above):
        return None
    if _GOES_ON.search(above[-20:]) is not None:
        return above
    if at < place - 1:
        return None
    start, begun = starts[place], starts.get(at)
    if start.is_worded or start.has_stop or len(above) < _SHORT_LINE:
        return None
    text = above if begun is None else begun.rest
    # The first line of a section is its heading, unless it says something.
    is_heading = begun is not None and _A_VERB.search(text) is None
    return None if is_heading or _is_worded_as_a_title(text) else above


def _walk(
    starts: Mapping[int, _Start],
    articles: Mapping[int, _Article],
    begins_again: bool,
    from_place: int,
    is_amendment: bool,
    given: Answers,
    rows: Sequence[str],
) -> _Walk:
    answers = given.twice
    taken: dict[int, _Taken] = {}
    refused: list[int] = []
    question: Twice | Wrapped | None = None
    wrapped: list[Wrapped] = []
    last: _Start | None = None
    # The last number that was refused, while nothing was taken since.
    passed: _Start | None = None
    skip_to = from_place
    chosen: set[int] = set()
    # The later lines that were not chosen, which are text.
    left: set[int] = set()
    again_of = _standing_again(starts)
    # The items of a list ask nothing about the section they stand in.
    no_item_again = _standing_again(starts, _items(starts))
    before_a_lower = _once_before_a_lower(starts)
    for place in sorted({*starts, *articles}):
        if place < from_place:
            continue
        if place in articles:
            if place >= skip_to:
                passed = None
            continue
        start = starts[place]
        if place < skip_to:
            refused.append(place)
            continue
        is_next_item = (
            passed is not None
            and len(start.written) == 1
            and len(passed.written) == 1
            and start.written[0] == passed.written[0] + 1
            and start.says_section == passed.says_section
        )
        missing: tuple[str, ...] | None
        if place in chosen or last is None:
            missing = () if last is None else _missing_before(last.number, start.number)
            missing = missing or ()
        elif is_next_item and len(last.number) > 1:
            missing = None
        elif is_amendment:
            # "5 Dollars for a key" under section 4.3 is an item of a list.
            is_item = len(last.written) > 1 and not start.is_worded
            missing = () if start.number > last.number and not is_item else None
        else:
            missing = _missing_before(last.number, start.number)
            if (
                missing is None
                and begins_again
                and start.article is not None
                and start.article != last.article
                and start.number == (start.article.number, 1)
            ):
                missing = ()
        if missing is None:
            refused.append(place)
            passed = start
            continue
        if place in left or (
            missing
            and last is not None
            and place in before_a_lower
            and before_a_lower[place] == (*last.number[:-1], last.number[-1] + 1)
        ):
            refused.append(place)
            continue
        if place not in chosen:
            # An item of a list, or a line such as "Section 4.2. The Board may
            # waive it." that names a section and is none.
            again = again_of.get(place) if is_next_item else no_item_again.get(place)
            if again is not None:
                answer = answers.get(start.line)
                if answer == again.line:
                    # The item and all that follows it, up to the line that
                    # was chosen, is text. Of a line that names a section it
                    # is that line alone, since others can stand between.
                    refused.append(place)
                    chosen.add(again.line - 1)
                    if is_next_item:
                        skip_to = again.line - 1
                    continue
                if answer == start.line:
                    left.add(again.line - 1)
                if answer != start.line and question is None:
                    question = Twice(
                        _dotted(start.number),
                        start.line,
                        start.heading,
                        again.line,
                        again.heading,
                    )
            elif (
                last is not None
                and (above := _unfinished_above(place, rows, starts, articles))
                is not None
            ):
                begins = given.wrapped.get(start.line)
                if begins is False:
                    refused.append(place)
                    continue
                if begins is None:
                    waiting = Wrapped(
                        _dotted(start.number),
                        start.line,
                        start.heading,
                        above,
                    )
                    wrapped.append(waiting)
                    question = question or waiting
        taken[place] = _Taken(start, missing)
        last, passed = start, None
    return _Walk(taken, refused, question, tuple(wrapped))


def _begins_later(
    starts: Mapping[int, _Start], walk: _Walk, is_amendment: bool
) -> int | None:
    """The place of the line that is numbered 1 or 1.1 and was refused, where
    the first line that was taken has a greater number of one part, as "12
    Oaks Homeowners Association" and "45 Elm Street"; or None."""
    first = min(walk.taken, default=None)
    if first is None or is_amendment:
        return None
    number = walk.taken[first].start.number
    if len(number) > 1 or number[0] <= 1:
        return None
    return next(
        (one for one in walk.refused if starts[one].written in ((1,), (1, 1))), None
    )


# --- A line that looks like a title --------------------------------------------------

_WORD_OF_A_LINE = re.compile(r"[^\W\d_][\w'\u2019]*")
# "(a)", "1.", "4.2", "iv)", a dot or a dash. A number alone is one as well.
_LIST_MARK = re.compile(
    r"[(\[]?(?:[0-9]+(?:\.[0-9]+)*|[a-z]|[A-Z]|[ivxlc]+|[IVXLC]+)[.)\]]\s"
    r"|[0-9]|[\u2022\u00b7\u25aa\u25cf\u25e6*\u2013\u2014-]"
)
_CLOSING = "\"'\u201d\u2019)]}"


def _ended_a_sentence(line: str) -> bool:
    return line.rstrip().rstrip(_CLOSING).endswith(SENTENCE_MARKS)


def _is_worded_as_a_title(line: str) -> bool:
    """Whether a line by itself could be a title: short, no end of a sentence,
    no mark of a list, no verb of `_A_VERB`, and each word with a capital but
    for the small ones, or all in capitals."""
    text = line.strip()
    if not text or len(text) > MAX_HEADING or _ended_a_sentence(text):
        return False
    if _LIST_MARK.match(text) or _A_VERB.search(text):
        return False
    words = _WORD_OF_A_LINE.findall(text)
    if not any(word[0].isupper() for word in words):
        return False
    return text.isupper() or all(
        # The words of "Non-profit" are two here, and it is written as one.
        word[0].isupper() or word in _SMALL_WORDS
        for word in _WORD_OF_A_LINE.findall(re.sub(r"(?<=\w)-(?=\w)", "", text))
    )


def _titles_in(body: str) -> list[int]:
    """The places of the lines of a section's text that look like a title. It
    is a hint, and errs towards asking: what such a line is, a person says."""
    lines = body.split("\n")
    found: list[int] = []
    # What stands before a line: nothing or an empty line, the end of a
    # sentence, or another such line. A line that goes on is none.
    is_free = True
    # The next line that is not empty, for each line.
    below_of = [""] * len(lines)
    for place in range(len(lines) - 1, 0, -1):
        below_of[place - 1] = lines[place].strip() or below_of[place]
    for place, line in enumerate(lines):
        if not line.strip():
            is_free = True
            continue
        below = below_of[place]
        starts_anew = (
            not below
            or below.lstrip(_OPENING)[:1].isupper()
            or _LIST_MARK.match(below) is not None
        )
        is_title = is_free and starts_anew and _is_worded_as_a_title(line)
        if is_title:
            found.append(place)
        is_free = is_title or _ended_a_sentence(line)
    return found


# --- The split -----------------------------------------------------------------------


def split_sections(
    text: str, *, is_amendment: bool = False, answers: Answers | None = None
) -> Split:
    """The sections of a pasted text, the text in none, and the one question
    that waits, if any. A line starts a section where it begins with a number
    and a capital letter, the number may follow the last one taken, and it is
    not the next item of a list.

    Until a question is answered the split is what it is with the earlier
    line as the section, or with no table of contents."""
    given = Answers() if answers is None else answers
    lines = text.removeprefix("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    rows = lines.split("\n")
    starts, articles, begins_again = _read_lines(rows)
    until = _contents_until(starts)
    from_place = until - 1 if until is not None and given.contents else 0
    walk = _walk(starts, articles, begins_again, from_place, is_amendment, given, rows)
    later = _begins_later(starts, walk, is_amendment)
    if later is not None:
        other = _walk(starts, articles, begins_again, later, is_amendment, given, rows)
        # A document can be pasted from its section 2, 3 or 4 on, with a list
        # under it. So from there each later number must be taken too.
        first = walk.taken[min(walk.taken)].start.number[0]
        if len(other.taken) > len(walk.taken) and (
            first > 1 + MAX_STEP or not other.refused
        ):
            walk = other
    question: Twice | Wrapped | Contents | None = walk.question
    if until is not None and given.contents is None:
        question = Contents(until)

    sections: list[SplitSection] = []
    outside: list[Outside] = []
    refused = set(walk.refused)
    ends = [
        place
        for place in range(len(rows))
        if place in walk.taken
        or (place in articles and place >= from_place)
        or place == from_place
    ]
    if from_place:
        ends.insert(0, 0)
    for place, end in zip(ends, [*ends[1:], len(rows)], strict=True):
        taken = walk.taken.get(place)
        if taken is None:
            kept = "\n".join(rows[place:end]).strip()
            reason = BEFORE
            if place < from_place:
                reason = CONTENTS
            elif place in articles:
                reason = ARTICLE
            if kept:
                outside.append(Outside(kept, place + 1, reason, len(sections)))
            continue
        start = taken.start
        below = "\n".join(rows[place + 1 : end])
        heading, body = _heading_and_text(start.rest, below)
        # The last line of the text is the last of the section that is not
        # empty, so its first is as many lines above it as the text has.
        last = max(
            one for one in range(place, end) if one == place or rows[one].strip()
        )
        first = last - body.count("\n") + 1
        sections.append(
            SplitSection(
                number=_dotted(start.number),
                heading=heading,
                body=body,
                line=start.line,
                missing=taken.missing,
                numbers_in_text=tuple(
                    LineNumber(_dotted(starts[one].written), one + 1)
                    for one in range(place + 1, end)
                    if one in refused
                ),
                titles_in_text=tuple(first + one for one in _titles_in(body)),
                renumbered=(
                    None
                    if start.number == start.written or start.article is None
                    else Renumbered(start.article.numeral, _dotted(start.written))
                ),
            )
        )
    return Split(tuple(sections), tuple(outside), question, begins_again, walk.wrapped)


# --- What an amendment's text says it replaces ---------------------------------------

_CHANGED = r"(?:replac|amend|delet|restat)[a-z]*"
_SECTIONS = (
    r"\bsections?\s+(?P<numbers>[0-9]+(?:\.[0-9]+)*"
    r"(?:(?:,? and |, | or )(?:section )?[0-9]+(?:\.[0-9]+)*)*)"
)
# "Amended under Section 10.1" names what allows the change and not what is
# changed, and neither does "amends the fee of Section 4.3": only these words
# stand between.
_WORD_BETWEEN = (
    r"(?:and|or|hereby|in|its|their|full|entirety|entirely|all|the|whole|text|of"
    rf"|existing|current|present|both|{_CHANGED})"
)
_BEFORE_IT = re.compile(
    rf"\b{_CHANGED}\s+(?:{_WORD_BETWEEN}\s+){{0,6}}?{_SECTIONS}", re.IGNORECASE
)
# From the section to the first "is" or "are", with no comma, no "and" and no
# other verb between.
_AFTER_IT = re.compile(
    rf"{_SECTIONS}\b(?:(?!\b(?:is|are|was|were|has|have|shall|will|may|must|can|and|or"
    r"|remains?|stays?|continues?|applies|apply)\b)[^,;:])*?\s(?:is|are)\s+"
    r"(?:(?:hereby|also|each|both|now|further|in|its|full|entirety|entirely)\s+){0,4}?"
    rf"{_CHANGED}\b",
    re.IGNORECASE,
)
# What a sentence that begins with its section can have before it, as "From
# January 1, Section 4.3 is replaced". "Under Section 4.3" is none.
_OPENS_WITH_IT = re.compile(r"(?:^\s*|[;:]\s|,\s|\band\s)$", re.IGNORECASE)
# What makes it no change, or one that may never come. In doubt nothing is
# suggested.
_NO_CHANGE = re.compile(
    r"\b(?:nothing|neither|nor|no|none|not|never|cannot|without|against|may|might"
    r"|could|can|would|should|if|unless|until|when|where|article|propos\w*|refus\w*"
    r"|reject\w*|declin\w*|fail\w*)\b|n['\u2019]t\b",
    re.IGNORECASE,
)
_ON_CONDITION = re.compile(r"\b(?:if|unless|until|only|provided)\b", re.IGNORECASE)


@dataclass(frozen=True)
class Named:
    """A section a text says it changes, and the first sentence that says
    so, as it stands in the text."""

    number: str
    sentence: str


def _is_said_outright(sentence: str, found: re.Match[str]) -> bool:
    """Whether nothing before a change that was found, and up to the colon
    after which the new text stands nothing behind it, takes it back."""
    after = sentence[found.end() :].split(":", 1)[0]
    return (
        _NO_CHANGE.search(sentence[: found.start()]) is None
        and _ON_CONDITION.search(after) is None
    )


def named_sections(body: str) -> tuple[Named, ...]:
    """The sections that a text says it replaces, amends, deletes or
    restates, whole or in part, each once, in the order they are named:
    "replace Section 4.3", "Section 4.3 of the Declaration is replaced in
    full". It suggests a number and settles nothing: what a section of an
    amendment replaces, a person says. In doubt it names none, and so it does
    where a sentence is too long to read."""
    text = one_spaced(body)
    # The places of the body's letters. White space alone differs from it in
    # the text, so a sentence is found in the body by how many come before it.
    letters = [place for place, letter in enumerate(body) if not letter.isspace()]
    named: dict[str, Named] = {}
    start = passed = 0
    for end in sorted({*sentence_bounds(text)[1], len(text)}):
        sentence = text[start:end]
        start = end
        first = passed
        passed += len(sentence) - sentence.count(" ")
        if len(sentence) > MAX_SENTENCE:
            return ()
        found = [
            (match.start("numbers"), match["numbers"])
            for match in _BEFORE_IT.finditer(sentence)
            if _is_said_outright(sentence, match)
        ]
        found += [
            (match.start("numbers"), match["numbers"])
            for match in _AFTER_IT.finditer(sentence)
            if _OPENS_WITH_IT.search(sentence[: match.start()])
            and _is_said_outright(sentence, match)
        ]
        for _, numbers in sorted(found):
            as_it_stands = body[letters[first] : letters[passed - 1] + 1]
            for number in re.findall(r"[0-9]+(?:\.[0-9]+)*", numbers):
                named.setdefault(number, Named(number, as_it_stands))
    return tuple(named.values())
