"""The rules of a staff member's name (docs/specs/n1-names-and-records.md).

A name is stored in one form, which `shape_name` gives it, and beside it
the same name folded for comparing, which `fold_name` gives. What a name
may not be is written here once: the words a page or the log says of an
actor that is no named person, the nine runners' names for their
agents, and the characters that are not drawn. The command that sets a
name asks this module, and a test holds the database's check to it,
character by character.

This file is written in ASCII alone: a character it needs is written by
its number, so that every character can be seen and typed. It imports the
standard library's `unicodedata` and nothing of the project.
"""

import unicodedata

# The most characters a name holds, counted after it is shaped.
MAX_STAFF_NAME_LENGTH = 100

# The words a page or the log says of an actor that is no named person,
# each as `fold_name` folds it. A name that folds to one is refused.
ACTOR_WORDS = (
    "system",
    "the system",
    "agent",
    "an agent",
    "staff",
    "a staff member",
)

# The nine runners' own names for their agents: `AGENT_NAME` of
# agents/invoice.py, questionnaire.py, report.py, close.py, inspection.py,
# owner_reply.py, homeowner_assistant.py, architectural_request.py and
# onboarding.py. This app does not import the runners; a test holds the
# tuple to the nine.
RUNNER_AGENT_NAMES = (
    "Invoice agent",
    "Lender questionnaire agent",
    "Board report agent",
    "Close agent",
    "Inspection agent",
    "Owner reply agent",
    "Homeowner assistant",
    "Architectural request agent",
    "Onboarding agent",
)

# The characters that are drawn as nothing though their category is none
# of the five below, written out by their numbers: the combining grapheme
# joiner, the two Hangul fillers, the two Khmer inherent vowels, the
# Mongolian variation selectors, the blank braille pattern, the variation
# selectors, the Khitan small script filler, the musical null notehead and
# the variation selectors of the supplement.
UNDRAWN_OTHERS = frozenset(
    chr(number)
    for number in (
        0x034F,
        0x115F,
        0x1160,
        0x17B4,
        0x17B5,
        *range(0x180B, 0x180D + 1),
        0x180F,
        0x2800,
        *range(0xFE00, 0xFE0F + 1),
        0x16FE4,
        0x1D159,
        *range(0xE0100, 0xE01EF + 1),
    )
)

# Unicode's categories of control, format, surrogate, private-use and
# unassigned characters, as `unicodedata.category` names them.
UNDRAWN_CATEGORIES = frozenset({"Cc", "Cf", "Cs", "Co", "Cn"})

# The rules `shape_name` refuses a text by, in the order it asks them.
NAME_RULES = ("name_empty", "name_too_long", "name_has_at", "name_not_drawn")


class NameRefused(ValueError):
    """A text that cannot be a name. `rule` is the name of the rule that
    refused it, one of `NAME_RULES`, and nothing of the text is kept."""

    def __init__(self, rule: str) -> None:
        super().__init__(rule)
        self.rule = rule


def never_stored(character: str) -> bool:
    """Whether a character is never in a stored name: white space but the
    space U+0020, which `shape_name` makes a space, and a character of the
    five categories or of `UNDRAWN_OTHERS`, which it refuses. It is the one
    test of a character, which `shape_name` and the test of the migration's
    class both ask."""
    if character == " ":
        return False
    return (
        character.isspace()
        or unicodedata.category(character) in UNDRAWN_CATEGORIES
        or character in UNDRAWN_OTHERS
    )


def in_one_form(text: str) -> str:
    """A text in Unicode's compatibility form, NFKC, with each run of white
    space made one space, U+0020, and none at its ends. White space is
    every character `str.isspace` says is one, a tab and a line break
    among them. Nothing is refused here: it is the first two steps of
    `shape_name`, and what an agent's name is brought to before it is
    compared with a staff member's."""
    composed = unicodedata.normalize("NFKC", text)
    spaced = "".join(
        " " if character.isspace() else character for character in composed
    )
    return " ".join(word for word in spaced.split(" ") if word)


def shape_name(text: str) -> str:
    """A name in its one form, which is what is stored and shown; or
    `NameRefused`, with the name of the rule that refused the text.

    Three things, in this order: the text is brought to NFKC; each run of
    white space is made one space and the white space at both ends is
    taken off; and what is left is refused where it is empty, where it is
    longer than `MAX_STAFF_NAME_LENGTH` characters, where it holds `@`, so
    that a name is never an email address, and where it holds a character
    that is not drawn."""
    name = in_one_form(text)
    if name == "":
        raise NameRefused("name_empty")
    if len(name) > MAX_STAFF_NAME_LENGTH:
        raise NameRefused("name_too_long")
    if "@" in name:
        raise NameRefused("name_has_at")
    if any(never_stored(character) for character in name):
        raise NameRefused("name_not_drawn")
    return name


def fold_name(name: str) -> str:
    """A name folded for comparing: its case folded with `str.casefold`
    and the result brought to NFKC again, and both once more, since a fold
    can undo a form. Two names are the same name when they fold alike."""
    folded = name
    for _ in range(2):
        folded = unicodedata.normalize("NFKC", folded.casefold())
    return folded
