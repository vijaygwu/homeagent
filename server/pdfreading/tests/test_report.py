"""What code marks in the text of a PDF for a person to decide: lines that
repeat, words that are broken, letters drawn as one
(docs/specs/m5-2-a-pdf-that-holds-text.md, "Making the text"; tests 9 and 10).

Plain functions: no test here starts a process or has a database.
"""

from collections.abc import Sequence

import pytest

from pdfreading.report import Hyphen, PageSaid, Reading, ReadSaid, Refused, reading_of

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
    no_claim=nothing beyond two that take turns.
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
        # A soft hyphen says that the word is one.
        ("Nothing of it.", ("each marl\u00ad", "berry is"), ("marlberry", "marl-berry", "joined")),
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


def test_letters_drawn_as_one_are_written_as_they_are_read() -> None:
    """protects="No other character is changed": the one sign for "fi" becomes
    two letters, a NUL the sign of a letter that was not read, and a soft
    hyphen inside a line goes;
    fails_when=another sign is changed, or one of these stays;
    no_claim=nothing beyond this line.
    """
    line = "The \ufb01rst o\ufb03ce \u201cof\u201d the assess\u00adment \u2014 \u00a7\u00a04\x00 caf\u00e9"
    found = read([line, *body(0)])
    assert found.pages[0].lines[0].text == (
        "The first office \u201cof\u201d the assessment \u2014 \u00a7\u00a04\ufffd caf\u00e9"
    )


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
