"""The rules of a staff member's name, with no database (N1-2 of
docs/specs/n1-names-and-records.md): one form and one fold, the two tuples
held to the runners and to the migrations' fifteen words, the migration's
class of characters held to `accounts/names.py` character by character, and
the bytes of the ten files that are written in ASCII alone.

This file is written in ASCII alone too: a character it needs is written
as an escape, or worked out from its number. No test here asks for a
database.
"""

import ast
import itertools
import re
import sys
import unicodedata
from pathlib import Path

from accounts.names import (
    ACTOR_WORDS,
    MAX_STAFF_NAME_LENGTH,
    NAME_RULES,
    RUNNER_AGENT_NAMES,
    UNDRAWN_CATEGORIES,
    UNDRAWN_OTHERS,
    NameRefused,
    fold_name,
    in_one_form,
    never_stored,
    shape_name,
)
from agents import (
    architectural_request,
    close,
    homeowner_assistant,
    inspection,
    invoice,
    onboarding,
    owner_reply,
    questionnaire,
    report,
)

SERVER = Path(__file__).resolve().parents[2]
NAMES_MODULE = SERVER / "accounts" / "names.py"
MIGRATION = SERVER / "accounts" / "migrations" / "0003_staff_name.py"
# The migration that made the check on the folded column again, with the
# fifth runner's name (docs/specs/m4-7-2-photograph-reading.md).
FOURTH_MIGRATION = SERVER / "accounts" / "migrations" / "0004_inspection_agent_name.py"
# The migration that made it once more, with the sixth runner's name
# (docs/specs/m4-2-2-owner-reply-agent.md).
FIFTH_MIGRATION = SERVER / "accounts" / "migrations" / "0005_owner_reply_agent_name.py"
# The migration after it, with the seventh runner's name
# (docs/specs/m4-3-homeowner-assistant.md).
SIXTH_MIGRATION = (
    SERVER / "accounts" / "migrations" / "0006_homeowner_assistant_name.py"
)
# The one after that, with the eighth runner's name
# (docs/specs/m4-8-architectural-request-agent.md).
SEVENTH_MIGRATION = (
    SERVER / "accounts" / "migrations" / "0007_architectural_request_agent_name.py"
)
# And the one that made it last, with the ninth runner's name
# (docs/specs/m5-1-association-onboarding.md): the check as it stands.
FOLDED_MIGRATION = SERVER / "accounts" / "migrations" / "0008_onboarding_agent_name.py"
# The ten files that hold no byte above 127.
ASCII_FILES = (
    MIGRATION,
    FOURTH_MIGRATION,
    FIFTH_MIGRATION,
    SIXTH_MIGRATION,
    SEVENTH_MIGRATION,
    FOLDED_MIGRATION,
    NAMES_MODULE,
    SERVER / "accounts" / "tests" / "test_names.py",
    SERVER / "accounts" / "tests" / "test_staff_name.py",
    SERVER / "accounts" / "tests" / "test_name_guards.py",
)

NAME = "Dana Whitcombe"

# The characters this file needs, each written as an escape.
NO_BREAK_SPACE = "\u00a0"
SOFT_HYPHEN = "\u00ad"
SHARP_S = "\u00df"
CAPITAL_I_WITH_DOT = "\u0130"
CAPITAL_SIGMA = "\u03a3"
FINAL_SIGMA = "\u03c2"
ZERO_WIDTH_SPACE = "\u200b"
KELVIN_SIGN = "\u212a"
IDEOGRAPHIC_SPACE = "\u3000"
HANGUL_FILLER = "\u3164"
LIGATURE_FI = "\ufb01"
FULL_WIDTH_AT = "\uff20"
KHITAN_FILLER = "\U00016fe4"
# A name in Greek letters, with an accent and a final sigma.
GREEK_NAME = "\u039c\u03b1\u03c1\u03af\u03b1 \u03a3\u03bf\u03c6\u03cc\u03c2"

# `UNDRAWN_OTHERS` as the spec writes it out: single numbers and ranges,
# both ends counted.
UNDRAWN_OTHERS_OF_THE_SPEC = (
    (0x034F, 0x034F),
    (0x115F, 0x1160),
    (0x17B4, 0x17B5),
    (0x180B, 0x180D),
    (0x180F, 0x180F),
    (0x2800, 0x2800),
    (0xFE00, 0xFE0F),
    (0x16FE4, 0x16FE4),
    (0x1D159, 0x1D159),
    (0xE0100, 0xE01EF),
)

# An escape as the migration's class writes one: four hexadecimal digits
# after a small u, or eight after a capital U.
_ESCAPE = r"\\u[0-9A-F]{4}|\\U[0-9A-F]{8}"


def full_width(text: str) -> str:
    """A text of ASCII in full-width letters, a space as the ideographic
    space: each character's number moved, and none written here."""
    return "".join(
        IDEOGRAPHIC_SPACE if character == " " else chr(ord(character) + 0xFEE0)
        for character in text
    )


def rule_that_refuses(text: str) -> str | None:
    """The name of the rule `shape_name` refuses a text by, or None for a
    text it shapes."""
    try:
        shape_name(text)
    except NameRefused as refused:
        assert str(refused) == refused.rule
        return refused.rule
    return None


def class_of_the_migration() -> list[tuple[int, int]]:
    """The ranges of the class of characters of the migration's check, read
    from the file's text: the first and the last number of each, a single
    character as a range of one."""
    text = MIGRATION.read_text(encoding="ascii")
    found = re.findall(r"name !~ '\[([^\]']*)\]'", text)
    assert len(found) == 1, found
    body = found[0]
    # Escapes and hyphens, and nothing else.
    assert re.fullmatch(rf"(?:(?:{_ESCAPE})(?:-(?:{_ESCAPE}))?)+", body), body
    ranges = []
    for first, last in re.findall(rf"({_ESCAPE})(?:-({_ESCAPE}))?", body):
        low = _number_of(first)
        high = _number_of(last) if last else low
        ranges.append((low, high))
    return ranges


def _number_of(escape: str) -> int:
    """The number an escape of the class names: its hexadecimal digits,
    after the backslash and the letter."""
    return int(escape.lstrip("\\uU"), 16)


def test_a_name_has_one_form() -> None:
    """protects=N1-2: a name is stored in one form, whatever a person typed
    around it and between its words, so that one name is one text;
    fails_when=`shape_name` gives another text than "Dana Whitcombe" for
    that name with a tab before it, three spaces, a no-break space, a line
    break or any other white space between its words, or a space after it,
    or for the name in full-width letters; leaves two spaces inside a name
    or one at an end; gives a text that is not in NFKC; or shapes a shaped
    name into another text;
    no_claim=the texts tried here; a letter of another script that looks
    like one of these is another name, which the test of the guards holds.
    """
    for typed in (
        NAME,
        "\t" + NAME,
        "Dana   Whitcombe",
        "Dana" + NO_BREAK_SPACE + "Whitcombe",
        "Dana\nWhitcombe",
        "Dana\r\nWhitcombe",
        NAME + " ",
        "\t Dana" + NO_BREAK_SPACE + " \n" + IDEOGRAPHIC_SPACE + "Whitcombe \n",
        full_width(NAME),
    ):
        assert shape_name(typed) == NAME, ascii(typed)
        assert in_one_form(typed) == NAME, ascii(typed)
    # Every character `str.isspace` calls white space, between the words
    # and at both ends: one space between, and none at an end.
    spaces = [chr(n) for n in range(sys.maxunicode + 1) if chr(n).isspace()]
    assert {"\t", "\n", " ", NO_BREAK_SPACE, IDEOGRAPHIC_SPACE} < set(spaces)
    for space in spaces:
        assert shape_name(space + "Dana" + space + space + "Whitcombe" + space) == NAME
    # The compatibility form: a ligature is its letters.
    assert shape_name("So" + LIGATURE_FI + "a Brandt") == "Sofia Brandt"
    # What is stored is in NFKC, holds no two spaces and none at an end,
    # and is its own shape.
    for typed in (
        "  Mei-Ling   Zhao ",
        "D'Arcy O'Neil",
        "Stra" + SHARP_S + "er",
        full_width("Tomas Villaseca"),
        GREEK_NAME,
    ):
        shaped = shape_name(typed)
        assert unicodedata.is_normalized("NFKC", shaped)
        assert "  " not in shaped and shaped == shaped.strip()
        assert shape_name(shaped) == shaped
    # A hyphen, an apostrophe, a sharp s and Greek letters are kept.
    assert shape_name("Mei-Ling Zhao") == "Mei-Ling Zhao"
    assert shape_name("D'Arcy O'Neil") == "D'Arcy O'Neil"
    assert shape_name(GREEK_NAME) == GREEK_NAME


def test_what_a_name_cannot_be() -> None:
    """protects=N1-2: a name holds a character, at most 100 of them, no `@`
    and no character that is not drawn, each refused under the name of its
    own rule;
    fails_when=`shape_name` shapes a text of white space alone, a text of
    101 characters after shaping, a text that holds `@` or the full-width
    at sign, or a text that holds any one character of the categories of
    control, format, surrogate, private-use and unassigned characters or
    of `UNDRAWN_OTHERS`, each tried in a name of its own; refuses one of
    them under another rule's name; refuses 101 characters that shape to
    100; or looks for `@` before it brings the text to NFKC;
    no_claim=a control character that is white space, as a tab, is made a
    space and not refused; the rules are tried on the Unicode of the Python
    that runs the test.
    """
    assert NAME_RULES == (
        "name_empty",
        "name_too_long",
        "name_has_at",
        "name_not_drawn",
    )
    assert MAX_STAFF_NAME_LENGTH == 100

    # Empty, and white space alone.
    for nothing in ("", " ", "   ", "\t\n", NO_BREAK_SPACE + IDEOGRAPHIC_SPACE):
        assert rule_that_refuses(nothing) == "name_empty", ascii(nothing)

    # Length is counted after shaping.
    assert shape_name("n" * 100) == "n" * 100
    assert rule_that_refuses("n" * 101) == "name_too_long"
    # 101 characters as typed that shape to 100 are a name.
    assert shape_name("n" * 100 + " ") == "n" * 100
    assert shape_name("n" * 50 + "  " + "n" * 49) == "n" * 50 + " " + "n" * 49
    # 100 characters as typed that shape to 101 are not: a ligature is two
    # letters.
    assert rule_that_refuses("n" * 99 + LIGATURE_FI) == "name_too_long"

    # No `@`, as typed or after the form: a name is never an email address.
    assert rule_that_refuses("Dana@Whitcombe") == "name_has_at"
    assert rule_that_refuses("dana@example.com") == "name_has_at"
    assert rule_that_refuses("Dana" + FULL_WIDTH_AT + "Whitcombe") == "name_has_at"
    assert unicodedata.normalize("NFKC", FULL_WIDTH_AT) == "@"

    # The rules are asked in their order.
    assert rule_that_refuses("@" * 101) == "name_too_long"
    assert rule_that_refuses("@" + ZERO_WIDTH_SPACE) == "name_has_at"

    # Every character of the five categories, one by one, each in a name
    # of its own. The few that are white space are made a space instead.
    tried = dict.fromkeys(sorted(UNDRAWN_CATEGORIES), 0)
    assert list(tried) == ["Cc", "Cf", "Cn", "Co", "Cs"]
    for number in range(sys.maxunicode + 1):
        character = chr(number)
        category = unicodedata.category(character)
        if category not in tried:
            continue
        typed = "Dana" + character + "Whitcombe"
        if character.isspace():
            assert category == "Cc"
            assert shape_name(typed) == NAME, hex(number)
            continue
        tried[category] += 1
        assert rule_that_refuses(typed) == "name_not_drawn", hex(number)
    # Each of the five was tried: the controls but the ten that are white
    # space, the surrogates and the private-use characters all, and format
    # and unassigned characters as this Unicode has them.
    assert tried["Cc"] == 65 - 10
    assert tried["Cs"] == 2_048
    assert tried["Co"] == 6_400 + 2 * 65_534
    assert tried["Cf"] > 150 and tried["Cn"] > 800_000

    # Every character of UNDRAWN_OTHERS, one by one. None is of the five
    # categories, which is why they are written out.
    assert UNDRAWN_OTHERS == {
        chr(number)
        for first, last in UNDRAWN_OTHERS_OF_THE_SPEC
        for number in range(first, last + 1)
    }
    assert len(UNDRAWN_OTHERS) == 268
    for character in sorted(UNDRAWN_OTHERS):
        assert unicodedata.category(character) not in UNDRAWN_CATEGORIES
        typed = "Dana" + character + "Whitcombe"
        assert rule_that_refuses(typed) == "name_not_drawn", ascii(character)
    assert KHITAN_FILLER in UNDRAWN_OTHERS
    # A filler that the compatibility form turns into one of them is
    # refused as that one is.
    assert unicodedata.normalize("NFKC", HANGUL_FILLER) in UNDRAWN_OTHERS
    assert rule_that_refuses("Dana" + HANGUL_FILLER) == "name_not_drawn"
    assert rule_that_refuses("Dana" + SOFT_HYPHEN + "Whitcombe") == "name_not_drawn"

    # `never_stored` is the one test of a character: a space is stored,
    # every other white space and every character refused above is not,
    # and a letter, a hyphen and an apostrophe are.
    assert not never_stored(" ")
    assert all(never_stored(space) for space in ("\t", "\n", NO_BREAK_SPACE))
    assert never_stored(ZERO_WIDTH_SPACE) and never_stored(KHITAN_FILLER)
    assert not any(never_stored(character) for character in "Mei-Ling O'Neil")


def test_a_name_has_one_fold() -> None:
    """protects=N1-2: two names are the same name when they fold alike, by
    case and by width, so that one person's name cannot be taken in another
    case or in full-width letters;
    fails_when=`fold_name`, handed each text as typed and not shaped first,
    gives more than one text for a name in capitals, in small letters and
    in full-width letters; folding a folded name changes it, for one of the
    names tried or for a letter of Unicode alone, before a letter or after
    one; or the fold is not in NFKC;
    no_claim=a letter of another script that looks like one of these folds
    to another text, by design; the fold is that of the Python that runs
    the test.
    """
    typed = (
        "DANA WHITCOMBE",
        "dana whitcombe",
        NAME,
        "dAnA wHiTcOmBe",
        full_width("Dana Whitcombe"),
        full_width("DANA WHITCOMBE"),
        full_width("dana whitcombe"),
    )
    assert {fold_name(text) for text in typed} == {"dana whitcombe"}
    # As typed, and not shaped first: the full-width text is none of the
    # others before it is folded.
    assert full_width("dana whitcombe") != "dana whitcombe"
    assert full_width("dana whitcombe").lower() != "dana whitcombe"

    # A fold can undo a form, which is why it is done twice: a sharp s
    # folds to two letters, a capital I with a dot to a letter and a mark,
    # a Kelvin sign to a letter, and a final sigma to the sigma.
    assert fold_name("Stra" + SHARP_S + "er") == "strasser"
    assert fold_name(KELVIN_SIGN + "ai") == "kai"
    assert fold_name(GREEK_NAME) == fold_name(GREEK_NAME.upper())
    assert FINAL_SIGMA not in fold_name(GREEK_NAME)
    assert fold_name(CAPITAL_SIGMA) == fold_name(FINAL_SIGMA)
    assert fold_name("Invoice agent") != fold_name(CAPITAL_I_WITH_DOT + "nvoice agent")

    # Folding a folded name changes nothing.
    names = [
        *typed,
        "Stra" + SHARP_S + "er",
        "STRASSER",
        GREEK_NAME,
        GREEK_NAME.upper(),
        CAPITAL_I_WITH_DOT + "nvoice agent",
        "So" + LIGATURE_FI + "a Brandt",
        KELVIN_SIGN + "ai Lindgren",
        "Mei-Ling Zhao",
        "D'Arcy O'Neil",
        *RUNNER_AGENT_NAMES,
        *ACTOR_WORDS,
    ]
    for name in names:
        once = fold_name(name)
        assert fold_name(once) == once, ascii(name)
        assert unicodedata.is_normalized("NFKC", once), ascii(name)
    # And for every letter, mark, number, sign and space of Unicode, alone
    # and beside a letter.
    for number in range(sys.maxunicode + 1):
        character = chr(number)
        if unicodedata.category(character)[0] not in "LMNPSZ":
            continue
        for text in (character, "a" + character, character + "a"):
            once = fold_name(text)
            assert fold_name(once) == once, hex(number)


def test_the_two_tuples_and_the_migrations_fifteen_words() -> None:
    """protects=N1-2: the words a name may not be are written once in the
    code and once in the database, and the two agree with each other and
    with the nine runners;
    fails_when=`RUNNER_AGENT_NAMES` is not the nine runners' `AGENT_NAME`,
    in the order of the cards; a word of `ACTOR_WORDS` is not its own fold,
    or the tuple is not the six words the pages and the log say of an actor
    that is no named person; or the list of the check on the folded column,
    as the migration that made it last writes it, is not `ACTOR_WORDS` and
    then the folds of `RUNNER_AGENT_NAMES`; or the list that migration puts
    back when it is taken back, which is the seventh migration's own, is not
    those words less the ninth runner's; or the list the seventh migration
    puts back, or the sixth migration's own, is not those less the eighth
    runner's; or the list the sixth migration
    puts back, or the fifth migration's own, is not those less the seventh
    runner's; or the list the fifth migration
    puts back, or the fourth migration's own, is not those less the sixth's; or the list the fourth migration
    puts back, or the third migration's own, is not those less the fifth
    runner's as well;
    no_claim=the pages' words are held to `ACTOR_WORDS` by
    web/src/names.test.ts, which reads this module as text.
    """
    assert RUNNER_AGENT_NAMES == (
        invoice.AGENT_NAME,
        questionnaire.AGENT_NAME,
        report.AGENT_NAME,
        close.AGENT_NAME,
        inspection.AGENT_NAME,
        owner_reply.AGENT_NAME,
        homeowner_assistant.AGENT_NAME,
        architectural_request.AGENT_NAME,
        onboarding.AGENT_NAME,
    )
    assert ACTOR_WORDS == (
        "system",
        "the system",
        "agent",
        "an agent",
        "staff",
        "a staff member",
    )
    for word in ACTOR_WORDS:
        assert fold_name(word) == word
        assert shape_name(word) == word
    # No runner's name folds to a word of an actor.
    assert not {fold_name(name) for name in RUNNER_AGENT_NAMES} & set(ACTOR_WORDS)

    # The fifteen words of the check as it stands, read from the text of the
    # migration that made it again: its first list is the check it makes,
    # and its second the check it puts back when it is taken back.
    text = FOLDED_MIGRATION.read_text(encoding="ascii")
    lists = re.findall(r"name_folded NOT IN \(([^)]*)\)", text)
    assert len(lists) == 2, lists
    words = re.findall(r"'([^']*)'", lists[0])
    assert words == [*ACTOR_WORDS, *(fold_name(name) for name in RUNNER_AGENT_NAMES)]
    assert len(words) == 15
    # The list it puts back is the seventh migration's own: those fifteen
    # less the ninth runner's name.
    assert re.findall(r"'([^']*)'", lists[1]) == words[:14]
    seventh = re.findall(
        r"name_folded NOT IN \(([^)]*)\)",
        SEVENTH_MIGRATION.read_text(encoding="ascii"),
    )
    assert len(seventh) == 2, seventh
    assert re.findall(r"'([^']*)'", seventh[0]) == words[:14]
    # The list the seventh puts back is the sixth's own: those fourteen less
    # the eighth runner's name.
    assert re.findall(r"'([^']*)'", seventh[1]) == words[:13]
    sixth = re.findall(
        r"name_folded NOT IN \(([^)]*)\)", SIXTH_MIGRATION.read_text(encoding="ascii")
    )
    assert len(sixth) == 2, sixth
    assert re.findall(r"'([^']*)'", sixth[0]) == words[:13]
    # The list the sixth puts back is the fifth's own: those thirteen less
    # the seventh runner's name.
    assert re.findall(r"'([^']*)'", sixth[1]) == words[:12]
    fifth = re.findall(
        r"name_folded NOT IN \(([^)]*)\)", FIFTH_MIGRATION.read_text(encoding="ascii")
    )
    assert len(fifth) == 2, fifth
    assert re.findall(r"'([^']*)'", fifth[0]) == words[:12]
    # The list the fifth puts back is the fourth's own: those twelve less
    # the sixth runner's name.
    assert re.findall(r"'([^']*)'", fifth[1]) == words[:11]
    fourth = re.findall(
        r"name_folded NOT IN \(([^)]*)\)", FOURTH_MIGRATION.read_text(encoding="ascii")
    )
    assert len(fourth) == 2, fourth
    assert re.findall(r"'([^']*)'", fourth[0]) == words[:11]
    # The ten words of the third migration, read from its text, are those
    # eleven less the fifth runner's name, and so is the list the fourth
    # puts back.
    third = re.findall(
        r"name_folded NOT IN \(([^)]*)\)", MIGRATION.read_text(encoding="ascii")
    )
    assert len(third) == 1, third
    assert re.findall(r"'([^']*)'", third[0]) == words[:10]
    assert re.findall(r"'([^']*)'", fourth[1]) == words[:10]
    # Nothing but the quoted words, commas and white space stands in a
    # list.
    for held in (*lists, *seventh, *sixth, *fifth, *fourth, *third):
        assert re.sub(r"'[^']*'|[,\s]", "", held) == ""


def test_the_module_imports_nothing_of_the_project() -> None:
    """protects=N1-2 and name rule 5: the rules of a name stand in one
    module that anything may ask, with nothing of the project behind it;
    fails_when=`accounts/names.py` imports anything but the standard
    library's `unicodedata`;
    no_claim=the imports are read from the file's text; what imports the
    module is not held here.
    """
    tree = ast.parse(NAMES_MODULE.read_text(encoding="ascii"))
    imported: set[str | None] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.add(node.module)
    assert imported == {"unicodedata"}


def test_the_class_of_the_check_and_the_code_refuse_the_same_characters() -> None:
    """protects=N1-2 and name rule 6: the database's class of characters
    that are never stored and the code's `never_stored` are one rule
    written twice, so that a row written around the command holds no
    character the command would refuse, and the database throws back no
    name the command let through;
    fails_when=the class in the migration's text holds anything but
    escapes and hyphens; a character of one of its ranges, tried one by
    one, is one `never_stored` says may be stored; a character from U+0001
    to U+10FFFF whose category is control, format or private use, or which
    is in `UNDRAWN_OTHERS`, or which is white space NFKC leaves as it is,
    but for U+0020, is not in the class; U+16FE4 is missing from either;
    the class holds a surrogate; or its ranges are not in the order of
    their numbers;
    no_claim=the Unicode of the Python that runs the test: where a later
    Python knows a format character the class lacks, this test fails and
    the character is added in a new migration. The surrogates and the
    unassigned characters outside the class's ranges are the code's alone
    to refuse. That the database reads the escapes as these characters is
    held by the test of N1-1, on the database.
    """
    ranges = class_of_the_migration()
    assert len(ranges) == 31
    # In the order of their numbers, and no two overlap.
    assert all(low <= high for low, high in ranges)
    assert all(earlier[1] < later[0] for earlier, later in itertools.pairwise(ranges))
    in_class = {number for low, high in ranges for number in range(low, high + 1)}

    # Every character of every range is one that is never stored.
    for number in sorted(in_class):
        assert never_stored(chr(number)), hex(number)
        # A text of the database cannot hold a surrogate.
        assert not 0xD800 <= number <= 0xDFFF, hex(number)
    assert 0x20 not in in_class and 0x00 not in in_class

    # Every character the code refuses for its category of control, format
    # or private use, for being one of UNDRAWN_OTHERS, or as white space
    # the compatibility form leaves, is in the class.
    wanted = 0
    for number in range(1, sys.maxunicode + 1):
        if _wanted_by_the_code(number):
            wanted += 1
            assert number in in_class, hex(number)
    # What the class holds beyond those is unassigned: the ranges run over
    # it.
    beyond = [number for number in in_class if not _wanted_by_the_code(number)]
    assert len(in_class) == wanted + len(beyond)
    assert {unicodedata.category(chr(number)) for number in beyond} == {"Cn"}

    # U+16FE4 is in both.
    assert 0x16FE4 in in_class and KHITAN_FILLER in UNDRAWN_OTHERS
    # The white space the compatibility form leaves, beside the controls.
    assert {0x1680, 0x2028, 0x2029} <= in_class


def _wanted_by_the_code(number: int) -> bool:
    """Whether the class must hold a character: one whose category is
    control, format or private use, one of `UNDRAWN_OTHERS`, or white space
    the compatibility form leaves as it is, but for U+0020."""
    character = chr(number)
    return (
        unicodedata.category(character) in ("Cc", "Cf", "Co")
        or character in UNDRAWN_OTHERS
        or (
            character != " "
            and character.isspace()
            and unicodedata.normalize("NFKC", character) == character
        )
    )


def test_the_five_files_are_written_in_ascii_alone() -> None:
    """protects=N1-2: every character of the rules of a name can be seen
    and typed, in the module, in the migration and in the tests of both: a
    character that is not drawn, or one that turns a line round, is never
    in a file as itself;
    fails_when=one of the ten files holds a byte above 127, as a character
    of the migration's class written as itself and not as an escape;
    no_claim=the ten files by their paths; an escape is not held to name
    the character its comment says.
    """
    for path in ASCII_FILES:
        held = path.read_bytes()
        above = [index for index, byte in enumerate(held) if byte > 127]
        assert above == [], (path.name, above[:5])
