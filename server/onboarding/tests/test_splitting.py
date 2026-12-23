"""The splitter of pasted text (criteria 2 and 4 of
docs/specs/m5-1-association-onboarding.md), on texts written out here. The
made-up world's own documents are split in `test_made_up_world.py`.

No test here has a database, and none calls a model.
"""

import sys
from collections.abc import Callable

import pytest

from agents.quoting import stands_in
from onboarding import splitting
from onboarding.splitting import (
    MAX_ARTICLE_TITLE,
    MAX_HEADING,
    Answers,
    Contents,
    LineNumber,
    Named,
    Split,
    Twice,
    Wrapped,
    named_sections,
    split_sections,
)


def text_of(*lines: str) -> str:
    return "\n".join(lines)


def numbers(split: Split) -> list[str]:
    return [section.number for section in split.sections]


def test_a_heading_and_its_text_on_one_line() -> None:
    """protects=a line that goes on after its heading gives the words up to
    the first full stop as the heading and the rest as text;
    fails_when=the text is lost, or stands in the heading;
    no_claim=a heading that holds a full stop of its own is cut there.
    """
    split = split_sections("4.2 Late Fees. The Association adds $25.00.\nIt is owed.")
    (section,) = split.sections
    assert (section.number, section.heading) == ("4.2", "Late Fees")
    assert section.body == "The Association adds $25.00.\nIt is owed."
    assert (split.outside, split.question, split.begins_again) == ((), None, False)


@pytest.mark.parametrize(
    "line",
    ["4.2 Late Fees", "4.2. Late Fees", "Section 4.2. Late Fees", " 4.2\tLate Fees"],
)
def test_the_forms_of_a_number(line: str) -> None:
    """protects=a number starts a section with "Section" before it or not and
    with a dot after it or not;
    fails_when=one of the four forms is text;
    no_claim=a number in letters or in Roman figures is not read.
    """
    (section,) = split_sections(f"{line}\nText.").sections
    assert (section.number, section.heading, section.body) == (
        "4.2",
        "Late Fees",
        "Text.",
    )


def test_what_starts_no_section() -> None:
    """protects=a wrapped line, a year and a section's name in a sentence
    stay text, and a title and an article's line are shown as text in no
    section;
    fails_when=one of them starts a section or is dropped unseen;
    no_claim=a title that begins with a number of one or two digits is
    taken for a section.
    """
    split = split_sections(
        text_of(
            "2025 Rules",
            "ARTICLE IV",
            "4.1 Dues",
            "Dues are paid within",
            "30 days after they fall due, as",
            "Section 2.3 of the Bylaws says.",
        )
    )
    (section,) = split.sections
    assert section.body == (
        "Dues are paid within\n30 days after they fall due, as\n"
        "Section 2.3 of the Bylaws says."
    )
    assert section.numbers_in_text == ()
    assert [(one.text, one.reason, one.line) for one in split.outside] == [
        ("2025 Rules", "before", 1),
        ("ARTICLE IV", "article", 2),
    ]


def test_numbering_that_begins_again_under_each_article() -> None:
    """protects=sections 1 and 2 under each of two articles are saved under
    their article's number, and the page can say which was which;
    fails_when=a number stands twice, or the article's number is another;
    no_claim=two articles of one number would give one number twice, which
    the page then says.
    """
    split = split_sections(
        text_of(
            "ARTICLE IV. ASSESSMENTS",
            "Section 1. Dues",
            "Paid monthly. Each payment covers:",
            "1. Water",
            "2. Trash",
            "Section 2. Fees",
            "Paid late.",
            "ARTICLE V. UPKEEP",
            "The duties are these.",
            "Section 1. Roofs",
            "Kept.",
            "Section 2. Walls",
            "Kept.",
        )
    )
    assert numbers(split) == ["4.1", "4.2", "5.1", "5.2"]
    assert split.begins_again
    assert split.sections[0].numbers_in_text == (
        LineNumber("1", 4),
        LineNumber("2", 5),
    )
    renumbered = split.sections[2].renumbered
    assert renumbered is not None
    assert (renumbered.article, renumbered.number) == ("V", "1")
    assert split.outside[1].text == "ARTICLE V. UPKEEP\nThe duties are these."
    assert split.outside[1].before_section == 2


def test_a_list_of_one_item_does_not_hide_the_next_section() -> None:
    """protects=after a list with the one item 1, the line "Section 2." is the
    next section, since it is worded as one;
    fails_when=it is refused as the item after 1, and the sections after it
    with it;
    no_claim=where neither is worded with "Section", the 2 stays text and is
    named.
    """
    text = text_of(
        *("ARTICLE I", "Section 1. Dues", "1. Water", "Section 2. Fees", "x"),
        *("ARTICLE II", "Section 1. Roofs", "x"),
    )
    assert numbers(split_sections(text)) == ["1.1", "1.2", "2.1"]


def test_numbering_that_goes_on_through_the_articles() -> None:
    """protects=sections 1 and 2 under one article and 3 under the next keep
    their numbers;
    fails_when=they are given their articles' numbers;
    no_claim=nothing is said of a document with one article.
    """
    split = split_sections(
        text_of("ARTICLE I", "1 A", "x", "2 B", "x", "ARTICLE II", "3 C", "x")
    )
    assert numbers(split) == ["1", "2", "3"]
    assert not split.begins_again
    assert all(section.renumbered is None for section in split.sections)


def test_a_list_under_two_articles_is_no_numbering_that_begins_again() -> None:
    """protects=the items 1 and 2 of a list inside sections 4.1 and 5.1 do
    not make the document one that numbers its sections again;
    fails_when=they are taken for sections of their articles;
    no_claim=nothing is said of a list that stands before an article's first
    section.
    """
    one = ("x", "1. Water", "2. Trash")
    split = split_sections(
        text_of("ARTICLE IV", "4.1 Dues", *one, "ARTICLE V", "5.1 Roofs", *one)
    )
    assert numbers(split) == ["4.1", "5.1"]
    assert not split.begins_again


def test_a_number_that_is_skipped_is_named() -> None:
    """protects=1, 2, 4, 5 give four sections, and the fourth's says that 3
    is missing;
    fails_when=4 is text, or nothing is said;
    no_claim=a number four or more further on is text and is named.
    """
    split = split_sections(text_of("1 A", "x", "2 B", "x", "4 C", "x", "5 D", "x"))
    assert numbers(split) == ["1", "2", "4", "5"]
    assert [section.missing for section in split.sections] == [(), (), ("3",), ()]
    far = split_sections(text_of("1 A", "x", "6 B", "x"))
    assert numbers(far) == ["1"]
    assert far.sections[0].numbers_in_text == (LineNumber("6", 3),)


@pytest.mark.parametrize(
    ("first", "then", "follows"),
    [
        ("4", "4.1", True),
        ("4", "4.2", False),
        ("1.4", "1.5", True),
        ("1.4", "2", True),
        ("1.4", "2.1", True),
        ("1.4", "2.2", False),
        ("1.4", "1.8", False),
        ("1.2.3", "2.1.1", True),
        ("1.2.3", "1.3.1", True),
        ("1.2.3", "2.1", True),
        ("1.4", "1.4", False),
        ("1.4", "1.3", False),
    ],
)
def test_which_number_may_follow(first: str, then: str, follows: bool) -> None:
    """protects=rule 3 of the spec: one level deeper from 1, or one to three
    more at any level;
    fails_when=a number is taken that may not follow, or one that may is
    text;
    no_claim=an amendment's numbers are held by a test of their own.
    """
    split = split_sections(text_of(f"{first} A", "x", f"{then} B", "x"))
    assert numbers(split) == ([first, then] if follows else [first])


def test_a_list_inside_a_section_of_more_than_one_part() -> None:
    """protects=the items 1, 2 and 3 inside section 2.1 stay its text and are
    named, and 2.2 follows;
    fails_when=3 is taken for the section after 2;
    no_claim=nothing is asked here, since nothing can be meant otherwise.
    """
    split = split_sections(
        text_of("2.1 Pets", "x", "1 Dogs", "2 Cats", "3 Birds", "2.2 Trash", "x")
    )
    assert numbers(split) == ["2.1", "2.2"]
    assert [one.number for one in split.sections[0].numbers_in_text] == ["1", "2", "3"]
    assert split.question is None


LISTED = text_of(
    "2 Parking",
    "Not allowed are:",
    "1 No boats",
    "2 No trailers",
    "3 No trucks",
    "3 Trash",
    "Kept in bins.",
)


def test_a_list_that_ran_into_the_next_section_asks_which_it_is() -> None:
    """protects=the page asks which 3 is the section, and each answer is
    carried out;
    fails_when=nothing is asked, the list's item stays a section where the
    later line was chosen, or a line is lost;
    no_claim=without a second 3 nothing is asked.
    """
    split = split_sections(LISTED)
    assert split.question == Twice("3", 5, "No trucks", 6, "Trash")
    later = split_sections(LISTED, answers=Answers(twice={5: 6}))
    assert later.question is None
    assert [(one.number, one.heading) for one in later.sections] == [
        ("2", "Parking"),
        ("3", "Trash"),
    ]
    assert later.sections[0].body.endswith("1 No boats\n2 No trailers\n3 No trucks")
    assert later.sections[1].missing == ()
    earlier = split_sections(LISTED, answers=Answers(twice={5: 5}))
    assert earlier.question is None
    assert [one.heading for one in earlier.sections] == ["Parking", "No trucks"]
    assert earlier.sections[1].numbers_in_text == (LineNumber("3", 6),)
    # A line that is neither is no answer.
    assert split_sections(LISTED, answers=Answers(twice={5: 2})) == split


def test_five_items_ask_once() -> None:
    """protects=a list of five under section 2, then 3, 4 and 5, asks one
    question, and with the later line chosen all five are text of 2;
    fails_when=it asks again, or an item is left a section;
    no_claim=nothing is said of a list longer than the document.
    """
    items = [f"{number} Item {letter}" for number, letter in enumerate("ABCDE", 1)]
    text = text_of(
        "2 Parking", "x", *items, "3 Trash", "x", "4 Pool", "x", "5 Fines", "x"
    )
    question = split_sections(text).question
    assert question == Twice("3", 5, "Item C", 8, "Trash")
    split = split_sections(text, answers=Answers(twice={5: 8}))
    assert split.question is None
    assert numbers(split) == ["2", "3", "4", "5"]
    assert split.sections[0].body == text_of("x", *items)


def test_lists_under_several_sections_ask_about_what_was_taken_alone() -> None:
    """protects=of the items of several lists, only the one that was taken
    for a section is asked about, one question at a time;
    fails_when=an item that stayed text is asked about, or the split after
    the answers is not the document's;
    no_claim=an answer can lead to the next question.
    """
    text = text_of(
        *("1 Pets", "x", "1 Dogs", "2 Cats"),
        *("2 Parking", "x", "1 Boats", "2 Vans", "3 Trucks"),
        *("3 Trash", "x", "1 Bins", "2 Bags"),
        *("4 Pool", "x"),
    )
    answers: dict[int, int] = {}
    asked = []
    while question := split_sections(text, answers=Answers(twice=answers)).question:
        assert isinstance(question, Twice)
        asked.append((question.first_heading, question.later_heading))
        answers[question.first_line] = question.later_line
    assert asked == [("Cats", "Parking"), ("Trucks", "Trash")]
    split = split_sections(text, answers=Answers(twice=answers))
    assert [one.heading for one in split.sections] == [
        *("Pets", "Parking", "Trash", "Pool"),
    ]


def test_a_table_of_contents_asks_its_one_question() -> None:
    """protects=a document whose table of contents was pasted too asks one
    question, and with yes splits as if the contents were not there, with
    them shown as text in no section;
    fails_when=the contents are taken unseen, or dropped unseen;
    no_claim=contents of fewer than three numbered lines ask nothing.
    """
    contents = text_of(
        "Made-Up Rules",
        "1 Pets ........ 2",
        "2 Parking\t3",
        "3 Trash . . . 4",
        "",
    )
    rules = text_of("1 Pets", "Two.", "2 Parking. In marked spaces.", "3 Trash", "x")
    text = contents + "\n" + rules
    split = split_sections(text)
    assert split.question == Contents(until_line=6)
    kept = split_sections(text, answers=Answers(contents=True))
    alone = split_sections(rules)
    assert [(one.number, one.heading, one.body) for one in kept.sections] == [
        (one.number, one.heading, one.body) for one in alone.sections
    ]
    assert kept.question is None
    assert [(one.text, one.reason) for one in kept.outside] == [
        (contents.strip(), "contents")
    ]
    assert split_sections(text, answers=Answers(contents=False)).question is None


def test_contents_with_articles_do_not_make_the_numbers_begin_again() -> None:
    """protects=an article that stands in the contents and once more is one
    article, and the article above the first section is still known;
    fails_when=sections 1 to 3 are given their articles' numbers for it, or
    sections that do begin again lose their article's;
    no_claim=nothing is said of contents with no numbers.
    """
    through = text_of(
        *("ARTICLE I", "Section 1. A", "Section 2. B", "ARTICLE II", "Section 3. C"),
        *("ARTICLE I", "Section 1. A", "x", "Section 2. B", "x"),
        *("ARTICLE II", "Section 3. C", "x"),
    )
    split = split_sections(through, answers=Answers(contents=True))
    assert (numbers(split), split.begins_again) == (["1", "2", "3"], False)
    again = text_of(
        *("ARTICLE I", "Section 1. A", "Section 2. B", "ARTICLE II", "Section 1. C"),
        *("ARTICLE I", "Section 1. A", "x", "Section 2. B", "x"),
        *("ARTICLE II", "Section 1. C", "x"),
    )
    split = split_sections(again, answers=Answers(contents=True))
    assert (numbers(split), split.begins_again) == (["1.1", "1.2", "2.1"], True)


def test_articles_alone_give_no_section() -> None:
    """protects=a document with no numbered section is shown whole as text in
    no section, article by article, for a person to make sections of;
    fails_when=a section is made up or a line is lost;
    no_claim=nothing splits it.
    """
    split = split_sections(text_of("ARTICLE I PETS", "Two.", "", "ARTICLE 2", "None."))
    assert split.sections == ()
    assert [one.text for one in split.outside] == [
        "ARTICLE I PETS\nTwo.",
        "ARTICLE 2\nNone.",
    ]
    assert split_sections("") == Split((), (), None, False)


def test_a_sentence_about_an_article_is_no_articles_line() -> None:
    """protects=a line of text that begins with an article's name ends no
    section;
    fails_when=the text after it is left out of its section;
    no_claim=a sentence with no full stop on its line can be taken for one.
    """
    text = text_of("1 Pets", "As said in", "Article IV of the Declaration.", "ARTICLE")
    (section,) = split_sections(text).sections
    assert section.body.endswith("Declaration.\nARTICLE")


@pytest.mark.parametrize("mark", ['"', "\u201c", "(", "[", "'"])
def test_a_heading_can_open_with_a_mark(mark: str) -> None:
    """protects=a definition, as "Section 2. "Late Fee" means", starts a
    section, and so does an article's first one;
    fails_when=it is text of the section above, or its article falls into no
    section;
    no_claim=a wrapped line that opens with a mark after a number that may
    follow is taken for one too.
    """
    split = split_sections(
        text_of(
            "ARTICLE I. NAME",
            "Section 1. Name. X.",
            "ARTICLE II. TERMS",
            f"Section 1. {mark}Late Fee means $25.00.",
            "Section 2. Home. A house.",
        )
    )
    assert numbers(split) == ["1.1", "2.1", "2.2"]
    # Until the second review the heading was the whole sentence without its
    # full stop, so that the section had no text and nothing in it could be
    # quoted. A sentence is text, and its heading is for the person to give.
    sentence = split.sections[1]
    assert (sentence.heading, sentence.body) == ("", f"{mark}Late Fee means $25.00.")
    # A real heading that opens with a mark still stands, with its text below.
    for heading in (f"{mark}Late Fee", f"{mark}Late Fee."):
        named = split_sections(f"1 A\nx\n2 {heading}\nIt is $25.00.").sections[1]
        assert (named.heading, named.body) == (f"{mark}Late Fee", "It is $25.00.")
    assert numbers(split_sections(f'1 A\nx\n2 {mark}b" is small\nx')) == ["1"]


NAMED_ON_THE_WAY = text_of(
    *("4.1 Fees", "An owner who does not pay is subject to"),
    *("Section 5.1. The Board may act.", "4.2 Late Fees", "$25.00."),
    *("4.3 Interest", "12.", "5.1 Remedies", "y"),
)


def test_a_line_that_names_a_section_further_on_asks_which_it_is() -> None:
    """protects=a wrapped line "Section 5.1. The Board may act." asks which
    5.1 is the section, and with the later one 4.2 and 4.3 are sections;
    fails_when=nothing is asked, or the sections between are lost to it;
    no_claim=a section that is named and stands nowhere else asks nothing.
    """
    split = split_sections(NAMED_ON_THE_WAY)
    assert split.question == Twice("5.1", 3, "The Board may act", 8, "Remedies")
    later = split_sections(NAMED_ON_THE_WAY, answers=Answers(twice={3: 8}))
    assert later.question is None
    assert numbers(later) == ["4.1", "4.2", "4.3", "5.1"]
    assert later.sections[0].body.endswith("\nSection 5.1. The Board may act.")
    assert later.sections[0].numbers_in_text == (LineNumber("5.1", 3),)
    earlier = split_sections(NAMED_ON_THE_WAY, answers=Answers(twice={3: 3}))
    assert earlier.question is None and numbers(earlier) == ["4.1", "5.1"]


@pytest.mark.parametrize(
    ("first", "again"),
    [
        ("Section 4.2. The Board may waive it.", "4.2 Late Fees"),
        ("4.2 Homes in all may be fined", "4.2 Late Fees"),
    ],
)
def test_a_wrapped_line_with_the_next_number_asks(first: str, again: str) -> None:
    """protects=a wrapped line that has the very next number, with the real
    section after it, asks which is the section;
    fails_when=its words become the heading and nothing is said;
    no_claim=the page asks also where the first is the right one.
    """
    text = text_of("4.1 Fees", "It is subject to", first, again, "$25.00.")
    question = split_sections(text).question
    assert isinstance(question, Twice)
    assert (question.first_line, question.later_line) == (3, 4)
    split = split_sections(text, answers=Answers(twice={3: 4}))
    assert [one.heading for one in split.sections] == ["Fees", "Late Fees"]


def test_an_article_that_stands_twice_asks_about_its_section() -> None:
    """protects=where Section 1 of Article I stands twice, the page asks, and
    with the first chosen the second is no section and its text is shown;
    fails_when=both are sections with one number, or a line is lost;
    no_claim=nothing says which of the two is in force.
    """
    text = text_of(
        *("ARTICLE I", "Section 1. A", "x", "ARTICLE II", "Section 1. B", "y"),
        *("ARTICLE I", "Section 1. C", "z"),
    )
    assert split_sections(text).question == Twice("1.1", 2, "A", 8, "C")
    split = split_sections(text, answers=Answers(twice={2: 2}))
    assert (numbers(split), split.question) == (["1.1", "2.1"], None)
    assert split.outside[-1].text == "ARTICLE I\nSection 1. C\nz"


def test_a_wrapped_number_of_one_part_asks_and_a_lists_items_do_not() -> None:
    """protects="8 Pets in all" wrapped above "8 Trash" asks, and the items 1
    and 2 of a list below sections 1 and 2 ask nothing;
    fails_when=the first is silent, or every list asks about its section;
    no_claim=a list that starts with another number than 1 can ask.
    """
    text = text_of("7 Pets", "Not more than", "8 Pets in all", "8 Trash", "Bins.")
    assert split_sections(text).question == Twice("8", 3, "Pets in all", 4, "Trash")
    listed = text_of("1 A", "x", "2 B", "x", "3 C", "x", "1 One", "2 Two", "3 Three")
    assert split_sections(listed).question is None


@pytest.mark.parametrize(
    ("title", "first", "second"),
    [
        ("12 Oaks Homeowners Association", "1 Pets", "2 Trash"),
        ("45 Elm Street, Dallas", "1.1 Pets", "1.2 Trash"),
        ("45 Elm Street, Dallas", "Section 1. Pets", "Section 2. Trash"),
    ],
)
def test_a_title_that_begins_with_a_number_is_text_in_no_section(
    title: str, first: str, second: str
) -> None:
    """protects=a document whose title or address begins with a number still
    splits, with that line shown as text in no section;
    fails_when=the whole document is one section 12 or 45, or the line is
    lost;
    no_claim=a title that begins with 2, 3 or 4 is taken for a section.
    """
    split = split_sections(text_of(title, "Rules", first, "x", second, "y"))
    assert [one.heading for one in split.sections] == ["Pets", "Trash"]
    assert [(one.text, one.reason) for one in split.outside] == [
        (f"{title}\nRules", "before")
    ]


def test_a_title_with_a_small_number_is_text_in_no_section() -> None:
    """protects="3 Oaks Homeowners Association" above rules 1 to 4 is a title,
    since from the 1 on every numbered line is a section;
    fails_when=rules 1, 2 and 3 are its text;
    no_claim=with a list in the rules it is still taken for section 3.
    """
    title = "3 Oaks Homeowners Association"
    rules = ("1 Pets", "x", "2 Cars", "x", "3 Trash", "x", "4 Pool", "x")
    split = split_sections(text_of(title, *rules))
    assert numbers(split) == ["1", "2", "3", "4"]
    assert [one.text for one in split.outside] == [title]


def test_a_wrapped_line_with_a_number_that_stands_nowhere_is_text() -> None:
    """protects="Section 7. The Board may waive it." between 4.1 and 4.2 stays
    text of 4.1, is named there, and 4.2 and 4.3 are sections;
    fails_when=they are text of a section 7, or the line is not named;
    no_claim=where 7 follows 4.1 and no 4.2 stands after it, it is a section.
    """
    wrapped = "Section 7. The Board may waive it."
    text = text_of(
        *("4.1 Fees", "It is subject to", wrapped),
        *("4.2 Late Fees", "x", "4.3 Interest", "y"),
    )
    split = split_sections(text)
    assert (numbers(split), split.question) == (["4.1", "4.2", "4.3"], None)
    assert split.sections[0].body.endswith(wrapped)
    assert split.sections[0].numbers_in_text == (LineNumber("7", 3),)
    assert split.sections[1].missing == ()
    assert numbers(split_sections(text_of("4.1 A", "x", "7 B", "x"))) == ["4.1", "7"]


def test_a_list_does_not_make_the_first_section_a_title() -> None:
    """protects=a pasted part of a document that begins at section 7, with a
    list under it, keeps its sections;
    fails_when=7 is taken for a title because its list begins with 1;
    no_claim=where the list has more items than there are sections it is.
    """
    text = text_of("7 Pets", "x", "1 Dogs", "2 Cats", "8 Trash", "x", "9 Pool", "x")
    assert numbers(split_sections(text)) == ["7", "8", "9"]


def test_a_wrapped_line_about_an_article_ends_no_section() -> None:
    """protects="Article V Assessments are due monthly", wrapped with no full
    stop, stays text of its section, and "ARTICLE V. ASSESSMENTS" is an
    article;
    fails_when=the text after it falls into no section;
    no_claim=a sentence with none of the known verbs can be taken for one.
    """
    text = text_of(
        "5.1 Dues", "The", "Article V Assessments are due monthly", "by all."
    )
    (section,) = split_sections(text).sections
    assert section.body == "The\nArticle V Assessments are due monthly\nby all."
    ended = split_sections(text_of("5.1 Dues", "x", "Article VI Assessments", "y"))
    assert [one.reason for one in ended.outside] == ["article"]


def test_an_articles_line_can_be_long_and_not_longer() -> None:
    """protects=a title of 110 characters is an article's and one of 111 is
    text;
    fails_when=the limit is another;
    no_claim=nothing is said of a title on two lines.
    """
    title = "Assessments " + "A" * (MAX_ARTICLE_TITLE - 12)
    assert MAX_ARTICLE_TITLE == len(title) == 110
    assert len(split_sections(f"1 A\nx\nARTICLE V {title}\ny").outside) == 1
    assert split_sections(f"1 A\nx\nARTICLE V {title}A\ny").outside == ()


def test_a_heading_can_be_long_and_not_longer() -> None:
    """protects=a line of 120 characters is a heading whole, and of a longer
    one with no full stop early enough all is text, so that the page says the
    section has no heading;
    fails_when=the limit is another, or a word of the line is lost;
    no_claim=a person gives the heading that is missing.
    """
    line = "Late " + "f" * (MAX_HEADING - 5)
    assert MAX_HEADING == len(line) == 120
    (short,) = split_sections(f"1 {line}\nx").sections
    assert (short.heading, short.body) == (line, "x")
    for longer in (f"{line}f", f"{line}f. More"):
        (long,) = split_sections(f"1 {longer}\nx").sections
        assert (long.heading, long.body) == ("", f"{longer}\nx")


@pytest.mark.parametrize(
    ("line", "heading", "body"),
    [
        ("U.S. Mail and Notices.", "U.S. Mail and Notices", ""),
        ("U.S. Mail. It is used.", "U.S. Mail", "It is used."),
        ("U.S. Mail", "U.S. Mail", ""),
    ],
)
def test_the_stops_of_an_abbreviation_end_no_heading(
    line: str, heading: str, body: str
) -> None:
    """protects="U.S. Mail and Notices." has its whole heading;
    fails_when=the heading is "U.S";
    no_claim=an abbreviation of other letters can still cut one.
    """
    (section,) = split_sections(f"1 {line}").sections
    assert (section.heading, section.body) == (heading, body)


def test_a_list_in_an_amendment_is_no_section() -> None:
    """protects=the items "5 Dollars" and "9 Dollars" under section 4.3 of an
    amendment stay its text and are named, and 4.4 is its next section;
    fails_when=they are sections, and 4.4 is lost in one;
    no_claim=an amendment that goes on from 4.3 to a section 5 with neither a
    dot nor "Section" is split by hand.
    """
    text = text_of(
        *("4.3 Keys", "A lost key costs:", "5 Dollars for one", "9 Dollars for two"),
        *("4.4 Pool", "x", "Section 5. Trash", "x"),
    )
    split = split_sections(text, is_amendment=True)
    assert numbers(split) == ["4.3", "4.4", "5"]
    assert [one.number for one in split.sections[0].numbers_in_text] == ["5", "9"]


def test_the_most_numbers_that_can_be_skipped() -> None:
    """protects=after 1 the number 4 is taken, with 2 and 3 said to be
    missing, and 5 is text;
    fails_when=the limit is another;
    no_claim=an amendment's numbers have no such limit.
    """
    (_, fourth) = split_sections(text_of("1 A", "x", "4 B", "x")).sections
    assert (fourth.number, fourth.missing) == ("4", ("2", "3"))
    assert numbers(split_sections(text_of("1 A", "x", "5 B", "x"))) == ["1"]


def test_two_numbers_that_stand_again_are_no_table_of_contents() -> None:
    """protects=three numbers that stand again with their headings ask
    whether they are contents, and two do not;
    fails_when=the least number is another;
    no_claim=nothing is said of contents with other headings.
    """
    lines = ("1 A", "2 B", "3 C")
    assert split_sections(text_of(*lines, *lines)).question == Contents(until_line=4)
    two = split_sections(text_of(*lines[:2], *lines[:2]))
    assert not isinstance(two.question, Contents)


def test_the_line_ends_of_other_systems() -> None:
    """protects=a text pasted from Windows, or with a mark of its encoding
    before it, splits as the plain one, with the lines counted alike;
    fails_when=a heading keeps a character no one sees, or the first section
    is text;
    no_claim=nothing is said of other marks.
    """
    plain = text_of("1 Pets", "Two.", "", "2 Trash", "Bins.")
    expected = split_sections(plain)
    assert numbers(expected) == ["1", "2"]
    assert split_sections("\ufeff" + plain) == expected
    assert split_sections(plain.replace("\n", "\r\n")) == expected
    assert split_sections(plain.replace("\n", "\r")) == expected


def calls_of(work: Callable[[], object]) -> int:
    """How many calls of functions some work makes, which no clock moves."""
    made = 0

    def one(_frame: object, event: str, _arg: object) -> None:
        nonlocal made
        made += event in ("call", "c_call")

    before = sys.getprofile()
    sys.setprofile(one)
    try:
        work()
    finally:
        sys.setprofile(before)
    return made


@pytest.mark.parametrize(
    ("part", "times"),
    [
        # A document of lines with one number, each of which looked for the
        # next.
        ("\n1.1 A b\n1.1 C", 1_000),
        ("\n1 A\n2 B\n3 C\n3 D", 500),
    ],
)
def test_the_work_of_a_split_grows_with_its_text_alone(part: str, times: int) -> None:
    """protects=a text twice as long takes about twice as many steps;
    fails_when=each dot of a line, or each line, is tried with each other one;
    no_claim=what a pattern does inside itself is not counted.
    """

    def work(many: int) -> int:
        text = f"1 A{part * many}x"
        return calls_of(lambda: split_sections(text))

    assert work(2 * times) <= 2.2 * work(times) + 100
    assert work(times) <= 400 * times


def test_a_line_of_dots_is_no_work() -> None:
    """protects=one line of 20,000 dots costs no step for a dot;
    fails_when=each dot is tried as the end of the heading;
    no_claim=nothing is said of 20,000 lines.
    """
    for dots in (100, 20_000):
        assert calls_of(lambda many=dots: split_sections(f"1 A{'.' * many}x")) < 200  # type: ignore[misc]
    assert splitting._bare(f"Pets {'.' * 20_000} 12") == "pets"


def test_no_line_is_ever_lost() -> None:
    """protects=every line of a text stands in a section or is shown as text
    in none, whatever the answers;
    fails_when=a word of the text is in neither;
    no_claim=white space at the ends of a part is left out.
    """
    text = text_of("Title", "ARTICLE I", "Intro", LISTED, "ARTICLE II", "9 Far", "End")
    for answers in (Answers(), Answers(twice={8: 9}), Answers(twice={8: 8})):
        split = split_sections(text, answers=answers)
        words = " ".join(
            [one.text for one in split.outside]
            + [f"{one.number} {one.heading} {one.body}" for one in split.sections]
        ).split()
        assert sorted(words) == sorted(text.split())


def test_an_amendments_numbers_may_be_any_greater_one() -> None:
    """protects=an amendment of sections 2.3 and 9.1 splits with nothing said
    to be missing, and a line that names the section it replaces is text;
    fails_when=9.1 is text, or a number is said to be missing;
    no_claim=an amendment whose numbers go down is split by hand.
    """
    text = text_of(
        *("2.3 Quorum", "Section 2.3 of the Bylaws is replaced in full."),
        *("9.1 Fines", "x", "1 No item"),
    )
    split = split_sections(text, is_amendment=True)
    assert numbers(split) == ["2.3", "9.1"]
    assert [one.missing for one in split.sections] == [(), ()]
    assert numbers(split_sections(text)) == ["2.3"]


@pytest.mark.parametrize(
    ("body", "named"),
    [
        ("Section 4.3 of the Declaration is replaced in full.", ("4.3",)),
        ("The owners have voted to replace Section 4.3 of the Declaration.", ("4.3",)),
        ("Section 4.3 is hereby amended to read as follows.", ("4.3",)),
        ("This amends and restates Section 4.3.", ("4.3",)),
        ("Sections 4.3 and 4.4 are deleted.", ("4.3", "4.4")),
        ("We replace Sections 4.3, 4.4 and 4.5.", ("4.3", "4.4", "4.5")),
        ("We replace Section 4.3. Section 5 is deleted.", ("4.3", "5")),
        ("The fee under Section 4.3 is $50.00.", ()),
        ("The Declaration is amended under Section 10.1 as follows.", ()),
        ("Section 4.2 is not amended.", ()),
        ("It does not replace Section 4.2.", ()),
        ("The late fee is $50.00.", ()),
        # Section 4.3 is named and not changed, or not for certain.
        ("Section 4.3 is not changed, and the schedule of fines is replaced.", ()),
        ("Section 4.3 remains in force and the schedule of fines is replaced.", ()),
        (
            (
                "Fees owed under Section 4.3 are due at once, and the Rules are amended "
                "to say so."
            ),
            (),
        ),
        ("Fees under Section 4.3 are amended.", ()),
        ("Nothing here amends Section 4.3.", ()),
        ("Neither this nor any rule amends Section 4.3.", ()),
        ("The owners voted against a proposal to replace Section 4.3.", ()),
        ("The Board may amend the fee of Section 4.3 each year.", ()),
        ("This amends the fee of Section 4.3.", ()),
        ("Section 4.3 is in no way amended.", ()),
        ("Section 4.3 may be amended by the owners.", ()),
        ("If the owners agree, Section 4.3 is replaced.", ()),
        ("Section 4.3 is replaced only if the owners agree.", ()),
        # The safe side: nothing is suggested.
        ("Section 4.3 shall be amended to read as follows.", ()),
        ("Section 4.3 is replaced, and Section 5 is deleted.", ("4.3", "5")),
        ("Section 4.3 is replaced and Section 5 is deleted.", ("4.3", "5")),
        ("From January 1, Section 4.3 is hereby replaced in full.", ("4.3",)),
        (
            "Section 4.3 is hereby deleted in its entirety and replaced as follows: A fee.",
            ("4.3",),
        ),
        ("Section 4.3 is amended and restated as follows: A fee.", ("4.3",)),
        ("The owners amend Section 4.3 of the Bylaws to read: A fee.", ("4.3",)),
        ("This amendment replaces the whole of Section 4.3.", ("4.3",)),
        # A change of a part suggests its section too: the person says what
        # becomes of it.
        ("Section 4.3 is amended by adding a sentence at the end: A fee.", ("4.3",)),
        ("Section 4.3(b) is replaced as follows: A fee.", ("4.3",)),
        ("Section 4.3 is deleted, for the year 2027.", ("4.3",)),
        ("The table in Section 4.3 is replaced.", ()),
    ],
)
def test_what_an_amendments_text_says_it_replaces(
    body: str, named: tuple[str, ...]
) -> None:
    """protects=the number the page suggests for a section of an amendment is
    one its text says it changes;
    fails_when=a section that is named for another reason is suggested, or one
    that is replaced is not;
    no_claim=a text worded otherwise suggests nothing. What the section
    replaces is the person's to say, whatever is suggested.
    """
    assert tuple(one.number for one in named_sections(body)) == named


def test_a_suggested_number_comes_with_its_sentence_as_it_stands() -> None:
    """protects=the page can show the very words that name a section, with
    the line breaks they were pasted with, and the first that do;
    fails_when=the sentence is no slice of the text, is another one, or a
    number stands twice;
    no_claim=a sentence can name a section and change only a part of it.
    """
    first = "Section 4.3 of the\n  Declaration\tis replaced."
    body = f"\n A fee is owed.  {first}\n\nWe replace Sections 4.3\nand 5.  End"
    assert named_sections(body) == (
        Named("4.3", first),
        Named("5", "We replace Sections 4.3\nand 5."),
    )
    assert all(one.sentence in body for one in named_sections(body))
    assert named_sections("") == named_sections(" \n") == ()


@pytest.mark.parametrize(
    ("line", "below", "heading"),
    [
        ('"Late Fee" means $25.00.', "", "Late Fee"),
        ("\u201cLate Fee\u201d means $25.00.", "", "Late Fee"),
        ('"Late Fee" means $25.00.', "It is owed once.", "Late Fee"),
        ('"Late Fee" means $25.00. It is owed once.', "", "Late Fee"),
        ("Late Fees: A late fee of $25.00 is added.", "", "Late Fees"),
        ("A late fee of $25.00 is added.", "", ""),
        ("Owners pay on time.", "", ""),
    ],
)
def test_a_sentence_on_a_sections_first_line_can_be_quoted(
    line: str, below: str, heading: str
) -> None:
    """protects=a section that begins with its sentence keeps it whole in its
    text, full stop included, so that a reading can quote it;
    fails_when=the sentence is in the heading, or lacks its stop, and every
    entry on it is a false quotation;
    no_claim=a section with no heading is for the person to name.
    """
    text = f"1 {line}\n{below}\n2 Trash\nBins."
    section = split_sections(text).sections[0]
    assert (section.heading, section.body) == (heading, f"{line}\n{below}".strip())
    sentence = line.split(". ")[0].rstrip(".") + "."
    assert stands_in(sentence, section.body)


def test_words_that_are_no_sentence_stay_the_heading() -> None:
    """protects="Late Fees." and "Late fees. A fee is owed." have their
    heading, with nothing of it in the text;
    fails_when=a heading is taken for a sentence because of its full stop;
    no_claim="Late fees." with no text at all is taken for one.
    """
    for line in ("Late Fees.\nA fee is owed.", "Late fees. A fee is owed."):
        (section,) = split_sections(f"1 {line}").sections
        assert section.heading.lower() == "late fees"
        assert section.body == "A fee is owed."


def test_an_amendments_sentence_too_long_to_read_names_nothing() -> None:
    """protects=a sentence of more than 2,000 characters is not searched, and
    then nothing is named, not even what another sentence says;
    fails_when=it is searched, or a number is suggested beside it;
    no_claim=the person says what it replaces.
    """
    plain = "Section 4.3 is replaced."
    many = "sections " + "1, " * 700
    assert len(many) > splitting.MAX_SENTENCE == 2_000
    assert named_sections(f"{plain} See {many}.") == ()
    assert calls_of(lambda: named_sections(many)) < 5 * len(many)


# --- A line that goes on from the one above it ---------------------------------------

LONG_LINE = "The Board of the pond has to answer each owner who asks it in writing"


@pytest.mark.parametrize(
    ("above", "line"),
    [
        ("The Board must answer within", "5 Business Days of the notice."),
        (LONG_LINE, "5 Business Days after that."),
        ("as is said in", "5. The Board may waive it."),
        ("as is said in", "4.10 The Board may waive it."),
        ("It is due under", "Section 5. The Board may waive it."),
        ("A boat, a duck,", "5 Lilies and a hat are kept."),
    ],
)
def test_a_line_under_an_unfinished_one_is_asked_about(above: str, line: str) -> None:
    """protects=a line that a number begins, and that can be a section by its
    number, is asked about where the line above ended no sentence; until then
    it is the section it was, and by the answer it is one or is text, which
    names it;
    fails_when="5 Business Days" becomes section 5 with no word, or an answer
    does not hold;
    no_claim=a line that wraps after a full stop is not told from a section.
    """
    text = text_of("4.9 Answers. It is sent.", above, line, "It is so.")
    asked = split_sections(text)
    number = asked.sections[1].number
    assert isinstance(asked.question, Wrapped)
    assert (asked.question.number, asked.question.line) == (number, 3)
    assert asked.question.above == above
    assert asked.question.heading in line
    as_one = split_sections(text, answers=Answers(wrapped={3: True}))
    assert (as_one.sections, as_one.question) == (asked.sections, None)
    as_text = split_sections(text, answers=Answers(wrapped={3: False}))
    assert as_text.question is None
    (only,) = as_text.sections
    assert line in only.body
    assert [one.line for one in only.numbers_in_text] == [3]


@pytest.mark.parametrize(
    "between",
    ["", "\n", "7", "- 7 -\n", "\nPage 7 of 40\n"],
    ids=["empty", "two", "number", "dashes", "of"],
)
def test_a_line_is_asked_about_past_a_pages_end(between: str) -> None:
    """protects="must answer within" at the end of a page and "5 Business
    Days" on the next, with empty lines or the page's number between: it is
    asked about, and is the section it was until then;
    fails_when=it is section 5 with no word;
    no_claim=a header with words that stands between is not looked past.
    """
    above = "The Board must answer within"
    text = text_of("4 Answers.", above, between, "5 Business Days of the notice.")
    split = split_sections(text)
    assert isinstance(split.question, Wrapped)
    assert (split.question.above, numbers(split)) == (above, ["4", "5"])


def test_a_rule_under_an_empty_line_asks_nothing_for_its_full_stop() -> None:
    """protects=rules with no full stop and an empty line between them bring no
    question each, however long they are;
    fails_when=each does;
    no_claim=a sentence that an empty line breaks behind an ordinary word is not
    asked about.
    """
    split = split_sections(text_of("4 Answers.", LONG_LINE, "", "5 Lilies", "So."))
    assert (numbers(split), split.question) == (["4", "5"], None)


def test_every_line_that_waits_is_given_with_the_first() -> None:
    """protects=a person can say of all the lines at once that each begins a
    section, and sees each before: they are given together, and those answers
    leave no question and the same sections;
    fails_when=one is missing, so that it is asked about after the press, or
    one that was answered is among them;
    no_claim=nothing beyond this.
    """
    lines = [f"{one} Rule for each boat on the" for one in range(1, 30)]
    asked = split_sections(text_of(*lines))
    assert [one.line for one in asked.wrapped] == list(range(2, 30))
    assert asked.question == asked.wrapped[0]
    answers = dict.fromkeys(range(2, 30), True)
    whole = split_sections(text_of(*lines), answers=Answers(wrapped=answers))
    assert (whole.question, whole.wrapped) == (None, ())
    assert whole.sections == asked.sections
    left = split_sections(text_of(*lines), answers=Answers(wrapped={2: False}))
    assert 2 not in [one.line for one in left.wrapped]


@pytest.mark.parametrize(
    "above",
    [
        "It is sent.",
        'It is "sent."',
        "ARTICLE V",
        "Boats and Ducks of the Owners of the Made-up Pond",
        "",
        # No full stop, on a line that no page's width broke.
        "No boat may be left on the grass",
    ],
)
def test_a_line_under_a_finished_one_asks_nothing(above: str) -> None:
    """protects=a text that is pasted as before is split as before, with no
    new question: under the end of a sentence, a title, an article, an empty
    line, and a short line with no full stop;
    fails_when=one of these asks;
    no_claim=nothing beyond these.
    """
    text = text_of("4 Answers. It is sent.", above, "5 Lilies", "They are kept.")
    split = split_sections(text)
    assert (numbers(split), split.question) == (["4", "5"], None)


@pytest.mark.parametrize("line", ["5. Boats may be kept.", "Section 5. Boats"])
def test_a_written_out_number_asks_only_under_a_line_that_cannot_end(line: str) -> None:
    """protects=rules that are written with no full stop at their end, one
    after another, bring no question for each;
    fails_when=each does;
    no_claim=a wrapped line of this kind under a long line that ends in another
    word is a section with no question, as it was.
    """
    split = split_sections(text_of("4. Ducks are fed.", LONG_LINE, line, "So it is."))
    assert (numbers(split), split.question) == (["4", "5"], None)
