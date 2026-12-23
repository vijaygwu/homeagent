"""A line that looks like a title, inside a section's text
(docs/specs/m5-2-a-pdf-that-holds-text.md, "A line that looks like a title").

No test here has a database. Every text is made up.
"""

import pytest

from onboarding.splitting import split_sections


def titles(*lines: str) -> list[int]:
    """The lines named in a section whose text these are, from 1."""
    (section,) = split_sections("\n".join(["1. Boats", *lines])).sections
    return [line - 1 for line in section.titles_in_text]


ENDED = "A boat is green."
GOES_ON = "Owners paint it on Mondays."


@pytest.mark.parametrize(
    "line",
    [
        "Late Fees",
        "GENERAL PROVISIONS",
        "Rights of the Owners",
        "Non-profit Status",
        "Exhibit 4",
        "Owner's Duties and Remedies",
        '"Common Area"',
        "A" + "b" * 119,
    ],
)
def test_a_title_is_named_wherever_it_can_stand(line: str) -> None:
    """protects=test 12 of the spec: a line worded as a title is asked about
    where the text begins with it, after a sentence, after an empty line, at
    the text's end and after another such line;
    fails_when=one is passed over, or its line is counted wrong;
    no_claim=a title that is written like a sentence is missed.
    """
    assert titles(line, ENDED) == [1]
    assert titles(ENDED, line, GOES_ON) == [2]
    assert titles("and so on", "", line, "", "(a) a boat") == [3]
    assert titles(ENDED, line) == [2]
    assert titles(ENDED, "Part Two", line, "4.9 pounds a boat") == [2, 3]


@pytest.mark.parametrize(
    "line",
    [
        # 1. Too long, or the end of a sentence.
        "A" + "b" * 120,
        "Late Fees.",
        "Is It Green?",
        'The Rules of "Boats."',
        # 2. A word that a title writes with a capital.
        "Late fees",
        "late fees",
        "$25.00",
        # 5. A verb, or the mark of a list.
        "Boats that are Green",
        "Owners shall Pay",
        "(a) Boats",
        "a. Boats",
        "\u2022 Boats",
        "- Boats",
        "12 Boats",
    ],
)
def test_prose_is_not_named(line: str) -> None:
    """protects=rules 1, 2 and 5 of the spec's five, one by one;
    fails_when=a line that breaks one of them is asked about;
    no_claim=a line of prose with a capital in each word is asked about.
    """
    assert titles(ENDED, line, GOES_ON) == []


def test_a_line_that_goes_on_is_not_named() -> None:
    """protects=rules 3 and 4: a wrapped line of a sentence is no title, whose
    words before it have not ended, or whose next line goes on in small
    letters;
    fails_when=either is asked about;
    no_claim=nothing beyond these two.
    """
    assert titles("It is painted by the", "Board of Directors", GOES_ON) == []
    assert titles(ENDED, "Members of the Association", "pay for the paint.") == []


def test_a_title_is_counted_from_the_pasted_text() -> None:
    """protects=the line that is named is the line of the text as it was sent,
    with empty lines, text on the heading's own line and lines before it;
    fails_when=it is another line;
    no_claim=nothing beyond these texts.
    """
    text = (
        "Rules of the Pond\n\n"
        "1. Boats. A boat is green.\n\nLate Fees\nAll pay.\n\n"
        "2. Ducks\n\n\nGeneral Provisions\n\nDucks are fed.\nThe End\n\n"
    )
    first, second = split_sections(text).sections
    lines = text.split("\n")
    assert [lines[one - 1] for one in first.titles_in_text] == ["Late Fees"]
    assert [lines[one - 1] for one in second.titles_in_text] == [
        "General Provisions",
        "The End",
    ]


def test_a_text_of_many_short_lines_is_read_at_once() -> None:
    """protects=the work grows with the text alone, at the most a text may
    hold;
    fails_when=each line looks through all that follow it, which would take
    minutes, and the test's own time with them;
    no_claim=no time is measured.
    """
    (section,) = split_sections("1. Boats\n" + "A\n" * 245_000).sections
    assert len(section.titles_in_text) == 245_000
