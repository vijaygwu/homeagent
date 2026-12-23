"""What code marks in the text of a PDF for a person to decide: lines that
repeat, words that are broken, signs that show nothing
(docs/specs/m5-2-a-pdf-that-holds-text.md, "Making the text"; tests 9 and 10).

Plain functions: no test here starts a process or has a database.
"""

from collections.abc import Sequence

import pytest

from pdfreading import child
from pdfreading.report import (
    RAISED,
    Hyphen,
    PageSaid,
    Reading,
    ReadSaid,
    Refused,
    reading_of,
)

FILLER = "The boat of the pond is in good order"


def said(*pages: Sequence[str]) -> ReadSaid:
    return ReadSaid(
        pages=[
            PageSaid(
                text="\n".join(lines),
                failed=False,
                hidden=False,
                pictures=0,
                dots=0,
                columns=False,
                parts=False,
                faults=False,
                late=False,
            )
            for lines in pages
        ],
        repaired=False,
        attachments=False,
    )


def read(*pages: Sequence[str]) -> Reading:
    found = reading_of(said(*pages))
    assert isinstance(found, Reading), found
    return found


def body(page: int, lines: int = 8) -> list[str]:
    """Lines that stand on no other page."""
    name = chr(97 + page // 26) + chr(97 + page % 26)
    return [f"{FILLER}, says {name} the {'n' * (one + 1)}th" for one in range(lines)]


def repeated(reading: Reading) -> list[list[str]]:
    return [
        [line.text for line in page.lines if line.repeated] for page in reading.pages
    ]


# --- Lines that repeat ---------------------------------------------------------------


def test_headers_footers_and_page_numbers_are_proposed() -> None:
    """protects=test 9 of the spec: a header, a footer that counts, and a page
    number alone are marked on each page that has them, and nothing else is;
    fails_when=one is missed, a line of the text is marked, or a line is
    taken out;
    no_claim=a header that changes its words from page to page is not seen.
    """
    pages = [
        ["Rules of the Pond", *body(page), f"Page {page + 1} of 9", f"- {page + 5} -"]
        for page in range(9)
    ]
    found = read(*pages)
    assert repeated(found) == [
        ["Rules of the Pond", f"Page {page + 1} of 9", f"- {page + 5} -"]
        for page in range(9)
    ]
    assert [[line.text for line in page.lines] for page in found.pages] == pages


@pytest.mark.parametrize("count", [8, 9])
def test_the_headers_of_odd_and_of_even_pages_are_both_proposed(count: int) -> None:
    """protects=test 9: two headers that take turns, on an even and on an odd
    number of pages;
    fails_when=that of the even pages is missed, which stand on less than half
    of an odd number;
    no_claim=nothing beyond two that take turns, and where one of its pages
    but the first has no header, neither is seen.
    """
    heads = ("Rules of the Pond", "Made up for the Pond")
    found = read(*([heads[page % 2], *body(page)] for page in range(count)))
    assert repeated(found) == [[heads[page % 2]] for page in range(count)]


def test_what_only_looks_repeated_is_left() -> None:
    """protects=test 9: a line that begins as a section does is never marked,
    whatever it repeats; nor one on two pages, on less than half, or in the
    middle of its page; nor a number that does not go up with the pages;
    fails_when=one of these is marked;
    no_claim=nothing beyond these.
    """
    assert repeated(read(*(["4.2 Late Fees", *body(page)] for page in range(6)))) == [
        [] for _ in range(6)
    ]
    assert repeated(read(["A Head", *body(0)], ["A Head", *body(1)])) == [[], []]
    few = read(*([*(["A Head"] if page < 3 else []), *body(page)] for page in range(9)))
    assert repeated(few) == [[] for _ in range(9)]
    middle = read(*([*body(page, 4), "A Head", *body(page, 4)] for page in range(6)))
    assert repeated(middle) == [[] for _ in range(6)]
    numbers = (25, 3, 100, 7, 7, 12)
    odd = read(*([*body(page), str(n)] for page, n in enumerate(numbers)))
    assert repeated(odd) == [[] for _ in range(6)]


@pytest.mark.parametrize("end", ["top", "bottom"])
@pytest.mark.parametrize(
    "lines",
    [
        [f"ARTICLE {one}" for one in range(1, 7)],
        ["ARTICLE I", "ARTICLE II", "ARTICLE III", "ARTICLE IV", "ARTICLE V", "ARTICLE VI"],
        [f"Section {one}." for one in range(1, 7)],
        [f"Rule {one}" for one in range(1, 7)],
        [f"{one}." for one in range(4, 10)],
        [f"({one})" for one in range(4, 10)],
        [f"4.{one}" for one in range(1, 7)],
        [f"\u00a7 {one}" for one in range(1, 7)],
        ["The fine is $50 a day.", "The fine is $100 a day.", "The fine is $250 a day."] * 2,
        [f"The fine is ${one} a day." for one in range(1, 7)],
        [f"It is due in {one} days." for one in range(1, 7)],
        [f"It is due on May {one}." for one in range(1, 7)],
        [f"Lot {one}" for one in range(1, 7)],
        [f"It is due by 5/{one}/2020." for one in range(1, 7)],
        [f"It holds {one},000 boats." for one in range(1, 7)],
        [f"It holds {one * 5} boats." for one in range(1, 7)],
        ["The fine is $50 a day."] * 6,
        ["It is due in ten days."] * 6,
        ["ARTICLE IV BOATS"] * 6,
        ["Recorded on May 1, 2019"] * 6,
        ["7"] * 6,
    ],
    ids=lambda lines: f"{lines[0]} {lines[1]}",
)  # fmt: skip
def test_no_line_a_rule_can_turn_on_is_proposed(lines: list[str], end: str) -> None:
    """protects=a heading, a rule's number, money, days and a date are never
    proposed to be left out, at either end of the page, whether they are the
    same on each page or go up with them;
    fails_when=one of these is marked;
    no_claim=a body line that says none of these and stands on half of the
    pages is proposed, and is shown to the person.
    """
    pages = [
        [line, *body(page)] if end == "top" else [*body(page), line]
        for page, line in enumerate(lines)
    ]
    assert repeated(read(*pages)) == [[]] * 6


def test_half_of_the_pages_is_not_rounded_down() -> None:
    """protects="at least half": of seven pages a line stands on four, or on
    each of the odd or the even ones;
    fails_when=a line on three of seven that takes no turns is marked, or one
    on four is not;
    no_claim=nothing beyond these.
    """

    def on(*places: int) -> list[list[str]]:
        return repeated(
            read(*([*(["A Head"] if n in places else []), *body(n)] for n in range(7)))
        )

    marked = ["A Head"]
    assert on(0, 1, 2) == [[]] * 7
    assert on(0, 1, 2, 3) == [marked] * 4 + [[]] * 3
    assert on(1, 3, 5) == [[], marked] * 3 + [[]]
    assert on(2, 4, 6) == [[], [], marked, [], marked, [], marked]
    assert on(1, 3, 4) == [[]] * 7


def test_of_two_numbers_on_one_page_the_one_at_the_edge_is_the_pages() -> None:
    """protects=a number of the text that is by chance the page's own, in the
    line above it, stays;
    fails_when=both are marked, or the upper one is;
    no_claim=nothing beyond this.
    """
    found = read(*([*body(page), str(page + 1), str(page + 1)] for page in range(4)))
    assert [[line.repeated for line in page.lines[-2:]] for page in found.pages] == [
        [False, True]
    ] * 4


def test_a_page_is_judged_without_its_repeated_lines() -> None:
    """protects=a page's letters are counted without the header, so that a
    page with a header alone is said to hold none;
    fails_when=it is called read or little, or a file whose pages repeat
    whole is said to hold no text;
    no_claim=nothing beyond these.
    """
    head = f"{FILLER} " * 6
    pages = [[head, *(body(page) if page != 2 else [])] for page in range(5)]
    assert [page.state for page in read(*pages).pages] == [
        *("read", "read", "none", "read", "read")
    ]
    same = read(*[["Rules of the Pond"]] * 4)
    assert [page.state for page in same.pages] == ["none"] * 4
    assert reading_of(said([""], [" "])) == Refused("pdf_has_no_text")


# --- Broken words --------------------------------------------------------------------


@pytest.mark.parametrize(
    ("elsewhere", "broken", "expected"),
    [
        (
            "The assessment is due.",
            ("each assess-", "ment is"),
            ("assessment", "assess-ment", "joined"),
        ),
        (
            "The assess-ment is due.",
            ("each assess-", "ment is"),
            ("assessment", "assess-ment", "kept"),
        ),
        (
            "A thirty-day notice.",
            ("each thirty-", "day notice"),
            ("thirtyday", "thirty-day", "kept"),
        ),
        (
            "A Thirty\u2010Day notice.",
            ("each thirty-", "day notice"),
            ("thirtyday", "thirty-day", "kept"),
        ),
        # Both ways, and neither.
        (
            "A co-owner, or coowner.",
            ("each co-", "owner is"),
            ("coowner", "co-owner", None),
        ),
        ("Nothing of it.", ("each marl-", "berry is"), ("marlberry", "marl-berry", None)),
        ("Nothing of it.", ("each 30-", "day notice"), ("30day", "30-day", None)),
        (
            "A mother-in-law.",
            ("each mother-in-", "law is"),
            ("mother-inlaw", "mother-in-law", "kept"),
        ),
        # The document has it so with a number, and a number is asked about.
        ("A 30day notice.", ("each 30-", "day notice"), ("30day", "30-day", None)),
    ],
)  # fmt: skip
def test_the_document_says_how_a_broken_word_is_written(
    elsewhere: str,
    broken: tuple[str, str],
    expected: tuple[str, str, str | None],
) -> None:
    """protects=test 10 of the spec: a word broken at a line's end is written
    as it stands elsewhere in the document, and where it stands both ways or
    neither it is the person's;
    fails_when=one is suggested otherwise, is not listed, or its line is
    changed;
    no_claim=a word that stands elsewhere wrongly is followed.
    """
    lines = [elsewhere, *body(0), *broken]
    found = read(lines)
    joined, kept, suggested = expected
    assert found.hyphens == (Hyphen(1, len(lines) - 1, joined, kept, suggested),)  # type: ignore[arg-type]
    assert found.pages[0].lines[-2].text == broken[0]


def test_a_word_that_breaks_with_its_page_is_listed() -> None:
    """protects=a word that a page's end breaks, with a footer and a header
    between its two parts;
    fails_when=it is not listed, or is put together with the header;
    no_claim=nothing beyond this.
    """
    pages = [
        [
            "Rules of the Pond",
            f"ment {body(page)[0]}",
            *body(page),
            f"{body(page)[1]} assess-",
            str(page + 1),
        ]
        for page in range(4)
    ]
    found = read(*pages)
    assert [(one.page, one.line, one.joined) for one in found.hyphens] == [
        (page, 11, "assessment") for page in (1, 2, 3)
    ]


@pytest.mark.parametrize(
    ("line", "below"),
    [
        ("the fee -", "that is"),
        ("pages 12-", "14 of it"),
        ("the fee-", ""),
        ("the fee-", "(a) it"),
        ("a" * 100 + "-", "ment"),
    ],
)
def test_a_dash_is_no_broken_word(line: str, below: str) -> None:
    """protects=only a word that a hyphen breaks is listed;
    fails_when=a dash between words, a run of pages or a line that nothing
    follows is;
    no_claim=nothing beyond these.
    """
    assert read([*body(0), line, below]).hyphens == ()


SOFT = "\u00ad"


@pytest.mark.parametrize(
    ("elsewhere", "broken", "expected"),
    [
        # A soft hyphen says that the word is one,
        ("Nothing of it.", ("each marl", "berry is"), ("marlberry", "marl-berry", "joined")),
        # unless the document says otherwise,
        ("A marl-berry.", ("each marl", "berry is"), ("marlberry", "marl-berry", "kept")),
        ("A marl-berry or marlberry.", ("each marl", "berry is"), ("marlberry", "marl-berry", None)),
        # or writes each of its hyphens so.
        (f"A co{SOFT}owner.", ("each marl", "berry is"), ("marlberry", "marl-berry", None)),
        # A number is never put together unasked.
        ("Nothing of it.", ("within 10", "15 days"), ("1015", "10-15", None)),
        ("A 1015.", ("within 10", "15 days"), ("1015", "10-15", None)),
        ("Nothing of it.", ("each 30", "day notice"), ("30day", "30-day", None)),
        ("Nothing of it.", ("each covid", "19 rule"), ("covid19", "covid-19", None)),
    ],
)  # fmt: skip
def test_a_soft_hyphen_at_a_lines_end_is_asked_about(
    elsewhere: str, broken: tuple[str, str], expected: tuple[str, str, str | None]
) -> None:
    """protects=a word or a range that a soft hyphen breaks is listed, is
    joined unasked only between letters, and shows its hyphen until then;
    fails_when="10" and "15 days" are not listed or come joined, or the line
    loses the hyphen;
    no_claim=nothing beyond these.
    """
    lines = [elsewhere, *body(0), f"{broken[0]}{SOFT}", broken[1]]
    found = read(lines)
    joined, kept, suggested = expected
    assert found.hyphens == (Hyphen(1, len(lines) - 1, joined, kept, suggested),)  # type: ignore[arg-type]
    assert found.pages[0].lines[-2].text == f"{broken[0]}-"


@pytest.mark.parametrize(
    ("line", "shown"),
    [
        (f"within 10{SOFT}15 days", "within 10-15 days"),
        (f"a 30{SOFT}day notice", "a 30-day notice"),
        (f"a co{SOFT}owner", "a co-owner"),
        (f"a fee {SOFT} of $5", "a fee - of $5"),
    ],
)
def test_a_soft_hyphen_inside_a_line_is_a_hyphen(line: str, shown: str) -> None:
    """protects=a soft hyphen inside a line stays, as the hyphen that a reader
    of the PDF sees: between two numbers, beside one, and between letters. This
    stands in place of a test that held the opposite, by which "10-15 days"
    became "1015 days": no program needs the sign inside a line, and many write
    every hyphen with it;
    fails_when=it goes, or stays a sign that shows nothing;
    no_claim=a word that a program marked and did not break has a hyphen too
    many now, which is seen, where a number put together is not.
    """
    assert read([line, *body(0)]).pages[0].lines[0].text == shown


def test_words_drawn_later_are_told_of_once() -> None:
    """protects=a page with words that were drawn after the rest of their line
    is named for it, and one that holds columns is named for those alone, whose
    words say the same;
    fails_when=it is not named, or is named twice for one thing;
    no_claim=nothing beyond these.
    """
    of_one = said(body(0)).pages[0]
    for given, doubts in (
        ({"late": True}, ("drawn_later",)),
        ({"late": True, "columns": True}, ("columns_or_table",)),
    ):
        found = reading_of(
            ReadSaid(
                pages=[of_one.model_copy(update=given)],
                repaired=False,
                attachments=False,
            )
        )
        assert isinstance(found, Reading)
        assert [one for one in found.pages[0].doubts if one in doubts] == list(doubts)
        assert ("drawn_later" in found.pages[0].doubts) == ("columns" not in given)


def test_letters_drawn_as_one_are_written_as_they_are_read() -> None:
    """protects=the one sign for "fi" becomes two letters, and no sign that is
    a letter, a mark or a space is changed;
    fails_when=another sign is changed, or one of these stays;
    no_claim=nothing beyond this line.
    """
    line = "The \ufb01rst o\ufb03ce \u201cof\u201d\tthe pond \u2014 \u00a7\u00a04\u00b9 \u00bd caf\u00e9"
    found = read([line, *body(0)])
    assert found.pages[0].lines[0].text == (
        "The first office \u201cof\u201d\tthe pond \u2014 \u00a7\u00a04\u00b9 \u00bd caf\u00e9"
    )
    assert found.pages[0].doubts == ()


@pytest.mark.parametrize(
    "sign",
    ["\ufffd", "\x00", "\x15", "\x7f", "\x9f", "\ue001", "\uf0b7", "\U000f0001"]
    + ["\u200b", "\u200d", "\u202e", "\u2066", "\ufeff", "\u2028", "\U000e0041", "\uffff"],
)  # fmt: skip
def test_one_sign_that_was_not_read_is_shown_and_told_of(sign: str) -> None:
    """protects=a single sign on a page that is no letter, that shows nothing
    or that turns a line round is drawn as one that a person sees, and its page
    is named, however many letters the page has;
    fails_when="A fine is ??? dollars" passes for a page that was read;
    no_claim=a letter that the PDF gives as another letter is not seen.
    """
    clean = read(body(0, 40), body(1, 40)).pages
    assert [page.doubts for page in clean] == [(), ()]
    page = read(body(0, 40), [f"A fine is {sign} dollars.", *body(1, 40)]).pages[1]
    assert page.lines[0].text == "A fine is \ufffd dollars."
    assert (page.state, page.doubts) == ("read", ("signs_not_read",))


def test_the_place_of_a_raised_number_is_named() -> None:
    """protects=where the child put its sign before a small raised number a
    space stands, and the line is named;
    fails_when=the sign is shown, or the line is another;
    no_claim=when the child puts it is `test_cases.py`'s.
    """
    assert child.RAISED == RAISED
    page = read([*body(0), f"within 10{RAISED}1 days"]).pages[0]
    assert page.lines[-1].text == "within 10 1 days"
    assert (page.doubts, page.raised) == (("raised_number",), (9,))


@pytest.mark.parametrize(
    ("bad", "letters", "state"),
    [
        (4, 200, "unreadable"),
        (3, 200, "read"),
        (1, 50, "unreadable"),
        (1, 51, "little"),
    ],
)
def test_one_sign_in_fifty_that_is_no_letter_makes_a_page_doubtful(
    bad: int, letters: int, state: str
) -> None:
    """protects=the row "an unusual encoding", at its edge, for each kind of
    sign;
    fails_when=the edge moves;
    no_claim=nothing beyond the count.
    """
    for sign in ("\ufffd", "\ue001", "\x01"):
        text = "the " + "a" * (letters - 3 - bad) + sign * bad
        assert read([text]).pages[0].state == state, sign
