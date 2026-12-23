"""Where a quotation may begin and end beside a title or a list, for two parts of
the architectural request agent's reading: what the rules ask for, and who
maintains a part
(docs/specs/m4-8-architectural-request-agent.md, "Titles and lists").

`stands_in` of `agents/quoting.py` asks for whole sentences. A time to decide and
a meaning of silence are held to it alone, and so is every other agent. For the
two parts `stands_at_an_edge` also takes two forms, each written here from its
first word to its last. What is not written here is refused, true or not.

- Whole sentences right below a title. A title is a line of its own of at most
  `LONGEST_TITLE` letters, above the first mark of a list. Its words begin with a
  capital, but for a few small ones, and none is of `NO_TITLE`. A sentence ended
  before it, or another title did, or the section begins there. The next word had
  room beside it, so that the line was ended on purpose.
- A list with the words that lead to it, from the first of those words to the end
  of an entry. The words are one of `_LEADS`. The list ends the section, no other
  mark stands in it, and every entry is a few words of `_THINGS` and `_KINDS`.

This module imports no model client and reads no database.
"""

import re
from typing import Literal

from agents.quoting import SENTENCE_MARKS, one_spaced, sentence_bounds, stands_in
from agents.silence import _may_go_on

Part = Literal["asked", "upkeep"]

LONGEST_TITLE = 60
LONGEST_ENTRY = 8
# How much of the widest line a title and the next word may fill together.
ROOM = 0.75

_SMALL = frozenset(
    {"of", "the", "and", "or", "for", "to", "in", "by", "on", "a", "an", "with", "from"}
)
# Words of a sentence, of a condition or of a limit, and of no title that is taken.
NO_TITLE = frozenset(
    {"shall", "will", "may", "must", "can", "cannot", "could", "should", "would"}
    | {"is", "are", "was", "were", "be", "been", "being", "has", "have", "had"}
    | {"do", "does", "did", "deemed", "it", "its", "this", "that", "these", "those"}
    | {"any", "each", "every", "all", "such", "no", "not", "none", "never"}
    | {"neither", "nor", "nothing", "if", "unless", "except", "only", "until"}
    | {"till", "when", "where", "while", "whenever", "provided", "subject"}
    | {"notwithstanding", "without", "within", "upon", "before", "after", "during"}
    | {"because", "since", "although", "though", "than", "but", "however", "other"}
    | {"excepted", "exception", "exceptions", "excluded", "excluding", "exclusions"}
    | {"exempt", "exempted", "exemption", "exemptions", "waived", "waiver", "waivers"}
    | {"untrue", "false", "wrong", "incorrect", "repealed", "deleted", "removed"}
    | {"void", "optional", "former", "formerly", "save"}
)
# A sentence that begins with one of these may bind the one before it.
_BINDS = frozenset(
    {"only", "unless", "except", "excepting", "provided", "providing", "subject"}
    | {"but", "however", "and", "or", "nor", "then", "so", "until", "of", "not"}
    | {"notwithstanding", "if", "when", "where", "whenever", "should", "once"}
    | {"for", "in", "on", "with", "as", "after", "before", "upon", "during"}
    | {"within", "while", "this", "that", "these", "those", "it", "such"}
)
_POINTS_ON = re.compile(r"\b(?:following|follows|below|these)\b", re.IGNORECASE)
_NUMBERED = re.compile(
    r"(?:(?:section|article) )?[0-9]+(?:\.[0-9]+)*\.? ", re.IGNORECASE
)
_TITLE_WORD = re.compile(r"[^\W\d_]+(?:[&-][^\W\d_]+)*(?:['’]s?)?|&")
_WORD = re.compile(r"[^\W_]+")

# The words that may lead to a list, whole.
_FOLLOWING = r"(?: the following)?:"
_DOING = r"(?:maintaining|repairing|replacing|maintenance|repair|replacement)"
_KEEP = r"(?:maintain|repair|replace)"
_THEN = r"(?:, (?:and |or )?| and | or )"
_LEADS: dict[Part, re.Pattern[str]] = {
    "upkeep": re.compile(
        r"(?:the|each|every|an) (?:owner|association) (?:"
        rf"(?:is|shall be|must be) responsible for(?: (?:the )?{_DOING}"
        rf"(?:{_THEN}{_DOING}){{0,2}}(?: of)?)?"
        rf"|(?:shall|must) {_KEEP}(?:{_THEN}{_KEEP}){{0,2}}){_FOLLOWING}",
        re.IGNORECASE,
    ),
    "asked": re.compile(
        r"(?:the|each|every|an?) (?:owner|request|application) (?:shall|must)"
        rf" (?:submit|include|provide|contain|state){_FOLLOWING}",
        re.IGNORECASE,
    ),
}

# The words of an entry. No other word stands in one, so none that acts, limits,
# refuses or points to another entry does. No person or body is among them: with
# one, "plans" or "fences" could be what it does.
_THINGS = frozenset(
    {"address", "area", "balconies", "balcony", "brick", "building", "carport"}
    | {"ceiling", "chimney", "color", "copies", "copy", "date", "deck"}
    | {"description", "design", "dimension", "door", "downspout", "drain"}
    | {"drainage", "drawing", "driveway", "elevation", "equipment", "exterior"}
    | {"facade", "fence", "finish", "fixture", "floor", "foundation", "garage"}
    | {"gate", "glass", "grass", "gutter", "hedge", "height", "irrigation"}
    | {"landscaping", "lawn", "length", "light", "line", "list", "location"}
    | {"mailbox", "map", "material", "name", "number", "paint", "path", "patio"}
    | {"paving", "photo", "photograph", "picture", "pipe", "plan", "plant"}
    | {"planting", "plumbing", "pool", "porch", "railing", "roof", "sample"}
    | {"screen", "shape", "shingle", "shrub", "shutter", "sidewalk", "siding"}
    | {"size", "sketch", "skylight", "specification", "stain", "step"}
    | {"structure", "surface", "tree", "trim", "walk", "walkway", "wall", "width"}
    | {"window", "wiring", "wood", "work", "yard"}
)
_KINDS = frozenset(
    {"colored", "common", "concrete", "existing", "exterior", "finished"}
    | {"front", "inside", "interior", "metal", "new", "outside", "proposed"}
    | {"rear", "scaled", "side", "site", "storm", "wooden", "written"}
)
_OPENS_AN_ENTRY = frozenset(
    {"a", "all", "an", "four", "its", "one", "the", "three", "two"}
)
_JOINS = frozenset({"of", "and", "or", "showing"})
_ENTRY_ENDS = re.compile(r"(?:[,;] and|[,;.])$")

_MARK = re.compile(r"(\(?)([0-9]{1,2}|[A-Za-z]|[ivx]{2,5}|[IVX]{2,5})([.)]) ")
_BULLET = re.compile(r"([•▪◦]) ")
_ORDERS = (
    tuple("abcdefghijklmnopqrstuvwxyz"),
    ("i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x", "xi", "xii"),
    tuple(map(str, range(1, 100))),
)


def _is_thing(word: str) -> bool:
    """Whether a word is one of the things, or more than one of them."""
    return (
        word in _THINGS
        or word.endswith("s")
        and word[:-1] in _THINGS
        or word.endswith("es")
        and word[:-2] in _THINGS
    )


def _is_entry(text: str) -> bool:
    """Whether an entry, without its mark and its end, is a plain name of
    things: "samples", "a drawing of the fence", "roofs, gutters, and walls"."""
    words = text.lower().split()
    if not words or len(words) > LONGEST_ENTRY or not _is_thing(words[-1]):
        return False
    before = ""
    for word in words:
        if word in _JOINS:
            fits = before not in _JOINS | {""} and (
                word in ("and", "or") or not before.endswith(",")
            )
        elif word in _OPENS_AN_ENTRY:
            fits = before in _JOINS | {""} or before.endswith(",")
        else:
            fits = word in _KINDS or _is_thing(word.removesuffix(","))
        if not fits:
            return False
        before = word
    return True


def _are_in_order(marks: list[str]) -> bool:
    """Whether the marks of two lines or more are of one kind, from its first."""
    if len(marks) < 2:
        return False
    if _BULLET.match(marks[0]):
        return len(set(marks)) == 1
    found = [_MARK.match(mark) for mark in marks]
    labels = tuple(one.group(2) if one else "" for one in found)
    around = {(one.group(1), one.group(3)) if one else None for one in found}
    if len(around) > 1 or ("(", ".") in around:
        return False
    count = len(labels)
    return any(
        labels in (order[:count], tuple(map(str.upper, order[:count])))
        for order in _ORDERS
    )


def _looks_like_a_title(line: str) -> bool:
    words = _NUMBERED.sub("", line, count=1).split()
    return (
        bool(words)
        and len(line) <= LONGEST_TITLE
        and all(map(_TITLE_WORD.fullmatch, words))
        and NO_TITLE.isdisjoint(word.lower() for word in words)
        and words[0].lower() not in _SMALL
        and words[-1].lower() not in _SMALL
        and all(word[0].isupper() or word in _SMALL or word == "&" for word in words)
    )


class _Body:
    """A section's body as its lines with words in them, each with the place it
    has in the one-spaced text."""

    def __init__(self, body: str) -> None:
        self.lines = [line for line in map(one_spaced, body.split("\n")) if line]
        self.places: list[int] = []
        at = 0
        for line in self.lines:
            self.places.append(at)
            at += len(line) + 1
        self.text = one_spaced(body)
        self.starts, self.ends = sentence_bounds(self.text)
        found = [_MARK.match(line) or _BULLET.match(line) for line in self.lines]
        self.marks = [one.group() if one else "" for one in found]
        # The line of the first mark, or the number of the lines.
        self.first = next(
            (at for at, mark in enumerate(self.marks) if mark), len(self.lines)
        )
        self.below = self._below_titles()

    def _is_ended(self, at: int) -> bool:
        """Whether a sentence surely ended before a line."""
        place = self.places[at]
        if place == 0:
            return True
        # The number of a title, as in "7.2 Review", is looked past.
        before = self.text[max(0, place - 60) : place]
        title = _NUMBERED.sub("", self.lines[at], count=1)
        return before[-2] in SENTENCE_MARKS and not _may_go_on(
            before + title, len(before) - 1
        )

    def _below_titles(self) -> set[int]:
        """Where a sentence begins right below a title. None does where the text
        since the title before speaks of what follows it."""
        lines, places = self.lines[: self.first], self.places
        widest = max(map(len, self.lines), default=0)
        below: set[int] = set()
        since, is_led_to, was_title = 0, False, False
        for at, line in enumerate(lines[:-1]):
            following = lines[at + 1]
            beside = len(line) + 1 + len(following.split(" ", 1)[0])
            if not (
                _looks_like_a_title(line)
                and beside <= ROOM * widest
                and (was_title or self._is_ended(at))
            ):
                was_title = False
                continue
            if not was_title:
                above = self.text[since : places[at]]
                is_led_to = _POINTS_ON.search(above) is not None
            was_title, since = True, places[at + 1]
            is_sentence = following[0].isupper() and any(
                word[0].islower() and word not in _SMALL for word in following.split()
            )
            if is_sentence and not is_led_to:
                below.add(places[at + 1])
        return below

    def holds_below_a_title(self, quoted: str) -> bool:
        """Whether a quotation is whole sentences right below a title, and what
        stands after them does not surely belong to them."""
        for place in self.below:
            if not self.text.startswith(quoted, place):
                continue
            end = place + len(quoted)
            stop = end if end in self.ends else end + 1
            rest = _MARK.sub("", self.text[stop + 1 : stop + 60], count=1)
            after = _WORD.search(rest)
            if stop in self.ends and not (
                _may_go_on(self.text, stop)
                or (after is not None and after.group().lower() in _BINDS)
            ):
                return True
        return False

    def holds_a_list(self, quoted: str, part: Part) -> bool:
        """Whether a quotation is the words that lead to the list that ends the
        section, with the list or its first entries."""
        first = self.first
        if first == 0 or not _are_in_order(self.marks[first:]):
            return False
        begins = self.places[first]
        lead = max(place for place in self.starts | self.below if place < begins)
        is_whole = (
            lead == 0
            or lead in self.below
            or self.text[lead - 2] in SENTENCE_MARKS
            and not _may_go_on(self.text, lead - 1)
        )
        if (
            not is_whole
            or _LEADS[part].fullmatch(self.text[lead : begins - 1]) is None
            or _POINTS_ON.search(self.text[:lead])
            or not self.text.startswith(quoted, lead)
        ):
            return False
        stops: set[int] = set()
        for at in range(first, len(self.lines)):
            line, mark = self.lines[at], self.marks[at]
            entry = _ENTRY_ENDS.sub("", line[len(mark) :])
            if not _is_entry(entry):
                return False
            stops |= {
                self.places[at] + len(line),
                self.places[at] + len(mark) + len(entry),
            }
        return lead + len(quoted) in stops


def stands_at_an_edge(quotation: str, body: str, part: Part) -> bool:
    """Whether a quotation of one of the two parts stands in a section's body,
    letter for letter: in whole sentences, or in one of the two forms this module
    names."""
    if stands_in(quotation, body):
        return True
    quoted, section = one_spaced(quotation), _Body(body)
    return section.holds_below_a_title(quoted) or section.holds_a_list(quoted, part)
