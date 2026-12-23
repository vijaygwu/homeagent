"""The whole of what is promised of a PDF that holds text
(docs/specs/m5-2-a-pdf-that-holds-text.md, "No text is lost silently"): every
number of a declaration is in the text that a person gets, as it was written,
or is named to the person.

A made-up declaration is written, printed to a PDF by code, read by the locked
child, and put together as the page does it before a person changed anything:
the lines that are proposed go, and a broken word is written as proposed. No
test here has a database.
"""

import re
from collections import Counter
from collections.abc import Sequence

import pytest

from onboarding.splitting import Answers, Wrapped, split_sections
from pdfreading.report import Hyphen, Reading
from pdfreading.tests import pdfs
from pdfreading.tests.support import was_read

HEAD = "Declaration of the Made-up Pond"
NUMBER = re.compile(r"[$\u00a7]?[0-9](?:[0-9.,/:%\u00bd\u00b9-]*[0-9%\u00bd\u00b9])?")

# Each is a page's lines. A number of every shape stands somewhere, and at the
# ends of the pages stand those that look like a header or a page's number.
DAYS_AND_MONEY = (
    [
        "ARTICLE 1",
        "1.1 Assessments. Each owner owes $1,500.00 by the 1st of January.",
        "A payment that is 10-15 days late brings a fee of $25.00, and one that",
        "is over 30 days late brings 1.5% a month, at most $250.",
        "The fine is $50 a day.",
    ],
    [
        "ARTICLE 2",
        "2.1 Notice. The Board gives 14 days' notice, or 7 1/2 days in a flood.",
        "It meets at 6:30 on 5/1/2020 and on May 15, 2021, in Room 12.",
        "A quorum is 25% of 120 homes, which is 30.",
        "The fine is $100 a day.",
    ],
    [
        "ARTICLE 3",
        "3.1 Boats. A boat is at most 18 feet long and 6\u00bd feet wide.",
        "At most 2 boats, 3 ducks and 1,000 lilies are kept on lot 7.",
        "3.2 Fines. See 3.1, 2.1(a) and Section 4.10 for the rest.",
        "The fine is $250 a day.",
    ],
    [
        "ARTICLE 4",
        "4.1 Answers. A request is sent in writing. The Board must answer within",
        "5 Business Days of the notice, or 45 days where a plan of 3 pages or",
        "more is with it.",
        "4.2 Votes. Each home has 1 vote, and 2/3 of 120 votes change this.",
    ],
)
RULES = tuple(
    [
        f"{page}.",
        f"Rule of {page * 7} boats, which stand {page * 3}-{page * 3 + 2} feet apart.",
        f"An owner who has more owes ${page},{page}50.75 in {page * 11} days.",
        f"A boat that is {chr(96 + page) * 4} is taken out of the water in season.",
        f"It is due within {page} days.",
    ]
    for page in range(4, 10)
)
SECTIONS = tuple(
    [
        f"Section {page}.",
        f"The Board keeps {page * 13}% of the reserve for {page * 5} years.",
        f"On 2019-0{page}-1{page} it was ${page}00, and it is {page}/8 of it now.",
        f"Lot {page}",
    ]
    for page in range(1, 8)
)
# One number a page and nothing else to tell them by.
SHARES = tuple(
    [
        f"Schedule of the shares of {chr(96 + page) * 4}",
        f"Home {page} has {page * page + 0.25} votes and pays ${page * 111}.10.",
        f"{page * 17}",
        f"{100 - page}",
    ]
    for page in range(1, 6)
)
DOCUMENTS: dict[str, tuple[list[str], ...]] = {
    "days and money": DAYS_AND_MONEY,
    "rules": RULES,
    "sections": SECTIONS,
    "shares": SHARES,
}


def _as_a_page_has_it(reading: Reading) -> str:
    """The text as it is before a person changed anything, with each word that
    is proposed put together."""
    rows = [
        [page.page, place, line.text]
        for page in reading.pages
        for place, line in enumerate(page.lines, 1)
        if not line.repeated and line.text.strip()
    ]
    at = {(page, place): row for row, (page, place, _) in enumerate(rows)}
    for hyphen in reversed(reading.hyphens):
        if hyphen.suggested is None:
            continue
        row = at[hyphen.page, hyphen.line]
        upper, lower = str(rows[row][2]), str(rows[row + 1][2]).lstrip()
        whole = hyphen.joined if hyphen.suggested == "joined" else hyphen.kept
        for cut in range(1, len(hyphen.kept)):
            before, after = hyphen.kept[:cut], hyphen.kept[cut + 1 :]
            if upper.endswith(f"{before}-") and lower.startswith(after):
                rows[row][2] = upper[: -len(before) - 1] + whole
                rows[row + 1][2] = lower[len(after) :]
    return "\n".join(str(text) for _, _, text in rows)


def _numbers(text: str) -> Counter[str]:
    return Counter(NUMBER.findall(text))


def _left_out(reading: Reading) -> list[str]:
    return [line.text for page in reading.pages for line in page.lines if line.repeated]


@pytest.mark.parametrize("hyphen", ["-", "\u00ad"], ids=["plain", "soft"])
@pytest.mark.parametrize("name", DOCUMENTS)
def test_every_number_is_in_the_text_or_is_named(name: str, hyphen: str) -> None:
    """protects=the feature's promise: days, money, dates, ranges, parts,
    shares, times and the numbers of articles, sections and rules, with a
    header and a page's number on each page, and each hyphen written as many
    programs write it, are all in the text as they were written; what is left
    out is the header and the pages' own numbers, each shown line by line;
    fails_when=a number is gone, or joined to another, and no line says so;
    no_claim=these are made-up texts, printed by code. What a real maker of
    PDFs does to a number is not known until one is tried.
    """
    texts = DOCUMENTS[name]
    pages = [
        [HEAD, *(line.replace("-", hyphen) for line in lines), str(number)]
        for number, lines in enumerate(texts, 1)
    ]
    found = was_read(pdfs.of_texts(*pages))
    text = _as_a_page_has_it(found)
    printed = [line for number in range(len(texts)) for line in (HEAD, str(number + 1))]
    assert _left_out(found) == printed
    written = "\n".join(line for lines in texts for line in lines)
    assert text == written
    assert _numbers(text) == _numbers(written)
    assert not any(page.doubts for page in found.pages)


def _named(reading: Reading) -> str:
    """All that the page says of single places: the words that are asked about
    and the lines with a small raised number."""
    of_words = [f"{one.joined} {one.kept}" for one in reading.hyphens]
    of_lines = [page.lines[at - 1].text for page in reading.pages for at in page.raised]
    return "\n".join([*of_words, *of_lines])


@pytest.mark.parametrize(
    ("above", "below"),
    [("within 10", "15 days"), ("for 2/3", "4/5 of it"), ("a 30", "day notice")],
)
def test_a_number_that_a_line_breaks_is_asked_about(above: str, below: str) -> None:
    """protects=the same where the hyphen of a range stands at a line's end:
    both numbers are in the text apart, and the person is asked;
    fails_when="10-" and "15 days" come as 1015 days;
    no_claim=nothing beyond these.
    """
    found = was_read(
        pdfs.of_texts([*pdfs.prose(), f"It is due {above}\u00ad", f"{below}."])
    )
    text = _as_a_page_has_it(found)
    assert text.endswith(f"It is due {above}-\n{below}.")
    (asked,) = found.hyphens
    assert isinstance(asked, Hyphen)
    assert asked.suggested is None
    assert above.split()[-1].split("/")[-1] in _named(found)


@pytest.mark.parametrize(
    ("runs", "numbers"),
    [
        ([("is due within 10", 11, 0), ("1", 7, 4), (" days", 11, 0)], ["10", "1"]),
        ([("is $1,250.", 11, 0), ("2", 7, 4), (" It", 11, 0)], ["$1,250", "2"]),
        (
            [("is 7", 11, 0), ("1", 7, 4), ("/", 11, 0), ("2", 7, 0), (" h", 11, 0)],
            ["7", "1/2"],
        ),
    ],
)
def test_a_notes_number_is_apart_and_named(
    runs: Sequence[tuple[str, float, float]], numbers: list[str]
) -> None:
    """protects=the same for a small raised number: it is no part of the
    number before it, and its line is named;
    fails_when="within 10" with a note is within 101 days;
    no_claim=nothing beyond these.
    """
    found = was_read(pdfs.pdf([pdfs.beside(*runs)]))
    line = _as_a_page_has_it(found).split("\n")[-1]
    assert NUMBER.findall(line) == numbers
    assert line in _named(found)


def test_days_at_a_lines_beginning_are_no_section_unasked() -> None:
    """protects=the way on from there: "5 Business Days", which a line begins
    with, is asked about before the text can be saved;
    fails_when=it becomes section 5 and nothing is said;
    no_claim=nothing beyond this.
    """
    text = "\n".join(line for lines in DAYS_AND_MONEY for line in lines)
    question = split_sections(text).question
    assert isinstance(question, Wrapped)
    assert question.number == "5"
    assert question.above.endswith("The Board must answer within")
    split = split_sections(text, answers=Answers(wrapped={question.line: False}))
    assert split.question is None
    assert "5" not in [one.number for one in split.sections]
    assert any("5 Business Days" in one.body for one in split.sections)
