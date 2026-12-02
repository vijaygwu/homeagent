"""The letter of a notice (docs/specs/m4-7-1-inspections.md, "The
letter"): a day in words, the letter of the spec's fixture character by
character, the second notice's four differences, one sentence for each
later sighting, the words after "about", the words a letter never holds,
and the digest that binds a draft.

No test here asks a database: `inspections/letter.py` is handed every word
and every day. The fixture's texts stand in `taylor.py`, written out.
"""

import ast
import datetime
import hashlib
import inspect
import re
import sys
from dataclasses import fields
from pathlib import Path
from typing import Any
from uuid import UUID

from inspections import letter as letter_module
from inspections.letter import (
    Home,
    Quoted,
    Seen,
    day_in_words,
    notice_letter,
    notice_sha256,
)
from inspections.tests.taylor import (
    ASSOCIATION,
    CITY,
    COMPANY,
    DECLARATION_TITLE,
    FIRST_LETTER,
    FIRST_OBSERVATION,
    FOUR_DIFFERENCES,
    LABEL,
    POSTAL_CODE,
    SECOND_LETTER,
    SECOND_OBSERVATION,
    SECTION_BODY,
    SECTION_HEADING,
    SECTION_NUMBER,
    STREET,
)

FEBRUARY_12 = datetime.date(2025, 2, 12)
MARCH_12 = datetime.date(2025, 3, 12)

# The SHA-256 of the first letter of the spec's fixture followed by one
# line with the id 0193b2f4-5a6b-7c8d-9e0f-a1b2c3d4e5f6. It was worked out
# once with `shasum`, from the eighteen lines of the spec's own block and
# that line, and not by the code under test: so it also holds the letter
# written out in `taylor.py` to the spec's block, byte by byte.
DIGEST_OF_THE_FIRST_LETTER = (
    "7340e29ccd603a07a6d2b674e5a60e01dc61064b848210fb3e93173ab7373a44"
)

# The words a letter never states, with the form each takes for more than
# one. A letter holds none of them but where the rule's own text or an
# observation brings one.
NEVER_STATED = (
    ("fine", "fines"),
    ("hearing", "hearings"),
    ("lien", "liens"),
    ("attorney", "attorneys"),
    ("court", "courts"),
    ("statute", "statutes"),
    ("law", "laws"),
    ("penalty", "penalties"),
)


def _letter(**changed: Any) -> str:
    """The first notice of the spec's fixture, with the values a test
    changes."""
    values: dict[str, Any] = {
        "company": COMPANY,
        "association": ASSOCIATION,
        "home": Home(label=LABEL, street=STREET, city=CITY, postal_code=POSTAL_CODE),
        "number": 1,
        "kind": "lawn",
        "notice_date": datetime.date(2025, 2, 14),
        "cure_by": datetime.date(2025, 2, 28),
        "sightings": [Seen(day=FEBRUARY_12, observation=FIRST_OBSERVATION)],
        "rule": Quoted(
            title=DECLARATION_TITLE,
            number=SECTION_NUMBER,
            heading=SECTION_HEADING,
            body=SECTION_BODY,
        ),
    }
    values.update(changed)
    return notice_letter(**values)


def _words(text: str) -> set[str]:
    """Every word of a text, in lower case: its runs of letters."""
    return set(re.findall(r"[a-z]+", text.lower()))


def test_a_day_is_written_in_words() -> None:
    """protects=a letter carries its days as a person reads them: the
    month's English name, the day with no zero before it, a comma and the
    year;
    fails_when=a month has another name or stands in another place, a day
    below ten is written with a zero, the comma or a space is missing, or
    the year is cut;
    no_claim=the twelve months and nine days written out here; a year
    below 1000 is not held.
    """
    assert [day_in_words(datetime.date(2025, month, 1)) for month in range(1, 13)] == [
        "January 1, 2025",
        "February 1, 2025",
        "March 1, 2025",
        "April 1, 2025",
        "May 1, 2025",
        "June 1, 2025",
        "July 1, 2025",
        "August 1, 2025",
        "September 1, 2025",
        "October 1, 2025",
        "November 1, 2025",
        "December 1, 2025",
    ]
    for day, words in (
        (datetime.date(2025, 2, 12), "February 12, 2025"),
        (datetime.date(2025, 2, 14), "February 14, 2025"),
        (datetime.date(2025, 2, 28), "February 28, 2025"),
        (datetime.date(2025, 3, 9), "March 9, 2025"),
        (datetime.date(2025, 3, 10), "March 10, 2025"),
        (datetime.date(2024, 2, 29), "February 29, 2024"),
        (datetime.date(2026, 12, 31), "December 31, 2026"),
        (datetime.date(1999, 1, 1), "January 1, 1999"),
        (datetime.date(9999, 12, 31), "December 31, 9999"),
    ):
        assert day_in_words(day) == words


def test_the_first_notice_of_the_specs_fixture_character_by_character() -> None:
    """protects=a notice is the letter the spec writes: who writes and on
    whose behalf, the day, the home, the number and the kind, what was
    seen and when, the rule's own section, the day to put it right by and
    the last line, with nothing more;
    fails_when=one character of the letter for the spec's fixture differs
    from the text written out in `taylor.py`: a word, a comma, a space, an
    empty line, a line break inside a paragraph, or anything after the
    last full stop;
    no_claim=the letter as the function writes it from values handed in;
    that a stored notice is this letter is test_notice.py's. That the text
    written out is the spec's own block is held by the digest in the last
    test of this file, which was worked out from the spec's lines.
    """
    written = _letter()
    assert written == FIRST_LETTER
    # Its paragraphs are divided by one empty line, and the first two
    # lines are one paragraph.
    paragraphs = written.split("\n\n")
    assert len(paragraphs) == 9
    assert paragraphs[0] == (
        "Example Management\nOn behalf of Taylor Homeowners Association"
    )
    assert all("\n" not in paragraph for paragraph in paragraphs[1:])
    assert all(paragraph == paragraph.strip() != "" for paragraph in paragraphs)
    assert paragraphs[1] == "February 14, 2025"
    assert paragraphs[8] == (
        "If you have put it right already, or if you believe this notice is a "
        "mistake, contact Example Management."
    )


def test_the_second_notice_differs_in_four_places_and_no_other() -> None:
    """protects=a second notice, made after a second sighting, is the
    first with its own date, "Notice 2", its own day to put it right by,
    and one more sentence at the end of the paragraph of what was seen,
    after a space;
    fails_when=the second letter differs from the first anywhere else, the
    sentence stands in a paragraph of its own or without its space, its
    day or its observation is another, or one of the four is missing;
    no_claim=the two letters as the function writes them; the stored
    second notice is test_notice.py's.
    """
    # The text written out holds the four differences and no other.
    expected = FIRST_LETTER
    for before, after in FOUR_DIFFERENCES:
        assert expected.count(before) == 1, before
        expected = expected.replace(before, after)
    assert expected == SECOND_LETTER
    assert len(FOUR_DIFFERENCES) == 4

    second = _letter(
        number=2,
        notice_date=datetime.date(2025, 3, 14),
        cure_by=datetime.date(2025, 3, 28),
        sightings=[
            Seen(day=FEBRUARY_12, observation=FIRST_OBSERVATION),
            Seen(day=MARCH_12, observation=SECOND_OBSERVATION),
        ],
    )
    assert second == SECOND_LETTER
    # Each of the four alone changes its own place and nothing else.
    alone: tuple[dict[str, Any], ...] = (
        {"notice_date": datetime.date(2025, 3, 14)},
        {"number": 2},
        {"cure_by": datetime.date(2025, 3, 28)},
        {
            "sightings": [
                Seen(day=FEBRUARY_12, observation=FIRST_OBSERVATION),
                Seen(day=MARCH_12, observation=SECOND_OBSERVATION),
            ]
        },
    )
    for change, (before, after) in zip(alone, FOUR_DIFFERENCES, strict=True):
        assert _letter(**change) == FIRST_LETTER.replace(before, after), change


def test_each_later_sighting_adds_one_sentence_in_its_order() -> None:
    """protects=a notice reports every sighting it was made from: the
    first as the paragraph begins, and one sentence more for each later
    one, in their order;
    fails_when=a later sighting is left out or written twice, the
    sentences stand in another order than the sightings handed in, a
    sentence lacks the space before it, or a later sighting changes
    another paragraph;
    no_claim=the order is the order handed in; that the command hands
    them in by their rounds' days is test_notice.py's.
    """
    third = Seen(
        day=datetime.date(2025, 4, 9),
        observation="The lawn is knee high along the walk.",
    )
    second = Seen(day=MARCH_12, observation=SECOND_OBSERVATION)
    first = Seen(day=FEBRUARY_12, observation=FIRST_OBSERVATION)
    opening = (
        "On February 12, 2025, during an inspection of the community, this was "
        "seen at the home: The front lawn has not been mowed and weeds stand "
        "above the door's sill."
    )
    march = (
        " It was seen again on March 12, 2025: Grass and weeds still stand "
        "above the door's sill."
    )
    april = " It was seen again on April 9, 2025: The lawn is knee high along the walk."
    one = _letter(sightings=[first]).split("\n\n")
    for sightings, seen in (
        ([first], opening),
        ([first, second], opening + march),
        ([first, second, third], opening + march + april),
        ([first, third, second], opening + april + march),
        ([first, second, second], opening + march + march),
    ):
        paragraphs = _letter(sightings=sightings).split("\n\n")
        assert paragraphs[4] == seen
        assert paragraphs[:4] + paragraphs[5:] == one[:4] + one[5:]


def test_the_words_after_about_for_each_kind() -> None:
    """protects=a notice says what it is about in the spec's words: "the
    lawn", "trash containers" and "vehicles";
    fails_when=a kind's words are another's or are written differently,
    as with a capital or as the kind is stored, or the line holds
    anything but "Notice", the number, "about" and the words;
    no_claim=the first three kinds: the words of the three that came
    after them are test_six_kinds_lists.py's; a kind that is none of the
    six is refused before a letter is written, by the commands' payloads.
    """
    assert [
        _letter(kind=kind, number=number).split("\n\n")[3]
        for kind, number in (("lawn", 1), ("trash_containers", 2), ("vehicles", 13))
    ] == [
        "Notice 1 about the lawn",
        "Notice 2 about trash containers",
        "Notice 13 about vehicles",
    ]


def test_a_letter_states_no_fine_no_hearing_and_no_law() -> None:
    """protects=a notice states no fine, no hearing, no law and no
    consequence: what a letter of each kind holds beside the rule's own
    text and the observations is free of every word of the list written
    out above;
    fails_when=a word of the list, alone or as more than one, stands in a
    letter of any kind whose rule and observations hold none, as when a
    sentence about a fine, a hearing or the law is added to the letter;
    no_claim=the eight words and their plain plurals, as whole words; a
    consequence said in other words is not found. A rule's own text and
    an observation are quoted as they are, whatever they hold, which the
    last lines show.
    """
    for kind in ("lawn", "trash_containers", "vehicles"):
        for number, sightings in (
            (1, [Seen(day=FEBRUARY_12, observation=FIRST_OBSERVATION)]),
            (
                2,
                [
                    Seen(day=FEBRUARY_12, observation=FIRST_OBSERVATION),
                    Seen(day=MARCH_12, observation=SECOND_OBSERVATION),
                ],
            ),
        ):
            words = _words(_letter(kind=kind, number=number, sightings=sightings))
            # The letter is read: its own words are among them.
            assert {"notice", "about", "inspection", "mistake"} <= words
            for one, more in NEVER_STATED:
                assert one not in words, (kind, number, one)
                assert more not in words, (kind, number, more)
    # "the lawn" is not "law": the words are whole words.
    assert "lawn" in _words(_letter(kind="lawn"))
    # What the rule's own text or an observation holds is quoted as it is.
    brought = _letter(
        rule=Quoted(
            title=DECLARATION_TITLE,
            number=SECTION_NUMBER,
            heading=SECTION_HEADING,
            body="This section sets no fine and names no court.",
        ),
        sightings=[
            Seen(
                day=FEBRUARY_12,
                observation="A sign with the word statute stands on the lawn.",
            ),
        ],
    )
    assert {"fine", "court", "statute"} <= _words(brought)
    assert not {"hearing", "lien", "attorney", "law", "penalty"} & _words(brought)


def test_a_letter_is_handed_no_person_and_reads_no_clock() -> None:
    """protects=a letter names no person and reads no clock: it is made of
    the company, the association, the home, the number, the kind, two
    days, the sightings and the rule, and of nothing else;
    fails_when=`notice_letter` takes another value, as an owner's or a
    staff member's name, a home or a sighting or a quoted rule gains a
    field, or the letter's module names `today`, `now` or `utcnow`,
    imports the module `time`, or imports anything that is not of
    Python's own library but the kinds' words: a model, a reading, or
    anything of Django;
    no_claim=the module is read on its syntax tree; a name written into a
    company's or an association's own name is that name's.
    """
    assert list(inspect.signature(notice_letter).parameters) == [
        "company",
        "association",
        "home",
        "number",
        "kind",
        "notice_date",
        "cure_by",
        "sightings",
        "rule",
    ]
    assert [field.name for field in fields(Home)] == [
        "label",
        "street",
        "city",
        "postal_code",
    ]
    assert [field.name for field in fields(Seen)] == ["day", "observation"]
    assert [field.name for field in fields(Quoted)] == [
        "title",
        "number",
        "heading",
        "body",
    ]
    assert letter_module.__file__ is not None
    tree = ast.parse(Path(letter_module.__file__).read_text(encoding="utf-8"))
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            assert node.attr not in ("today", "now", "utcnow"), node.attr
        elif isinstance(node, ast.Name):
            assert node.id not in ("today", "now", "utcnow"), node.id
        elif isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.add(node.module or "")
    # Beside Python's own library, the letter's module imports the kinds'
    # words and nothing else: no model, nothing of Django, and no clock.
    outside = {
        name for name in imported if name.split(".")[0] not in sys.stdlib_module_names
    }
    assert outside == {"inspections.kinds"}
    assert "time" not in {name.split(".")[0] for name in imported}
    assert "hashlib" in imported


def test_the_digest_binds_the_letter_and_its_photograph() -> None:
    """protects=a draft binds the evidence as well as the words: its
    digest is the SHA-256 of the letter followed by one line with the id
    of the notice's photograph, so a person makes the notice they read
    and no other;
    fails_when=the digest of one letter and one id is not the one written
    out here, the id is left out or written in another form, or another
    letter or another photograph has the same digest;
    no_claim=one letter and two ids. The bytes are the letter, a line
    break, the id as it is written with its four hyphens in lower case,
    and a line break: the spec says "one line with the id", and this is
    the reading the builder's code and this test share.
    """
    photograph = UUID("0193b2f4-5a6b-7c8d-9e0f-a1b2c3d4e5f6")
    other = UUID("0193b2f4-5a6b-7c8d-9e0f-a1b2c3d4e5f7")
    digest = notice_sha256(FIRST_LETTER, photograph)
    assert digest == DIGEST_OF_THE_FIRST_LETTER
    assert (
        digest
        == hashlib.sha256(
            (FIRST_LETTER + "\n0193b2f4-5a6b-7c8d-9e0f-a1b2c3d4e5f6\n").encode("utf-8")
        ).hexdigest()
    )
    # Another photograph, another letter, and the letter alone are each
    # another digest.
    assert notice_sha256(FIRST_LETTER, other) != digest
    assert notice_sha256(SECOND_LETTER, photograph) != digest
    assert hashlib.sha256(FIRST_LETTER.encode("utf-8")).hexdigest() != digest
    assert len({digest, notice_sha256(FIRST_LETTER, other)}) == 2
