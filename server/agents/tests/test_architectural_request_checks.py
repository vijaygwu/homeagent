"""What a request to a model holds and what of a reply is usable (criteria
3 to 7, and 20's half on `build_request`, of
docs/specs/m4-8-architectural-request-agent.md): the part of
agents/architectural_request.py that has no database, on documents and
replies written out here.

No test here has a database, and none calls a model.
"""

import datetime
from typing import Any

import pytest

from agents import architectural_request as module
from agents.architectural_request import (
    ArchitecturalModelRequest,
    Asked,
    AskedRead,
    CheckedReading,
    GivenRead,
    Limit,
    LimitRead,
    RequestReading,
    RequestSent,
    Silence,
    SilenceRead,
    Source,
    StandInReading,
    Upkeep,
    UpkeepRead,
    build_request,
    check_reading,
    documents_text,
    is_too_large,
    number_in_words,
    proposed_day,
    request_bytes,
    request_text,
    why_no_day,
    why_not_sent,
)
from agents.homeowner_assistant import build_request as build_question
from agents.homeowner_assistant_model import QuestionSent
from agents.homeowner_assistant_model import documents_text as question_documents
from agents.owner_reply import DocumentGiven, SectionGiven

DECLARATION = "01960000-0000-7000-8000-0000000000a1"
RULES = "01960000-0000-7000-8000-0000000000a2"
GUIDE = "01960000-0000-7000-8000-0000000000a3"

DECIDES = "The committee gives a written decision within 45 days."
SILENT = "A request not answered in time is treated as denied."
# One of the few sentences that agents/silence.py lets stand beside it.
REVIEW = "The owner may ask the Board to review the result."
ROOFS = "The roofs are maintained by the Association."
SHARED = "The Association maintains the walls, and each owner the paint."
OWNERS_ASSOCIATION = "The gates are maintained by the Alder Court Owners Association."
ASKS = "A request holds plans, colors and materials."
ASKS_FILES = "Send drawings and a sample."
ASKS_AGAIN = "A color sample goes with each request."
OLD = "The committee decides within 10 days."

DOCUMENTS = (
    DocumentGiven(
        DECLARATION,
        "declaration",
        "Declaration of Alder Court",
        (
            SectionGiven("7.1", "Review", DECIDES),
            SectionGiven("7.2", "Silence", f"{SILENT} {REVIEW}"),
            SectionGiven("7.3", "An Old Rule", OLD, is_replaced=True),
            SectionGiven("5.1", "Roofs", ROOFS),
            SectionGiven("5.2", "Walls", SHARED),
            SectionGiven("5.3", "Gates", OWNERS_ASSOCIATION),
        ),
    ),
    DocumentGiven(
        "01960000-0000-7000-8000-0000000000a9",
        "rules",
        "Rules No Longer in Force",
        (SectionGiven("1", "Old", "An old rule.", is_replaced=True),),
    ),
    DocumentGiven(
        RULES,
        "rules",
        "Rules of Alder Court",
        (
            SectionGiven("7", "Requests", ASKS),
            SectionGiven("8", "Drawings", ASKS_FILES),
        ),
    ),
    DocumentGiven(
        GUIDE, "rules", "Design Guide", (SectionGiven("1", "Colors", ASKS_AGAIN),)
    ),
)
TEXT = "Replace the fence with white vinyl.\n\nIt is  six feet high."
REQUEST = RequestSent("fence", TEXT)


def request(text: str = TEXT, *documents: DocumentGiven) -> ArchitecturalModelRequest:
    return build_request(RequestSent("fence", text), documents or DOCUMENTS)


def limit(quotation: Any = DECIDES, days: Any = 45, **other: Any) -> LimitRead:
    """A part of a reply. It and those below are built with no validation, so
    that a reply written out in a test can hold what the schema would not."""
    fields = {"document": "D1", "section": "7.1", "quotation": quotation, **other}
    return LimitRead.model_construct(days=days, **fields)


def silence(means: Any = "denied", quotation: Any = SILENT) -> SilenceRead:
    return SilenceRead.model_construct(
        document="D1", section="7.2", quotation=quotation, means=means
    )


def asked(
    *things: Any, document: Any = "D2", section: Any = "7", quotation: Any = ASKS
) -> AskedRead:
    return AskedRead.model_construct(
        document=document, section=section, quotation=quotation, things=list(things)
    )


def given(thing: Any, state: Any = "named", words: Any = None) -> GivenRead:
    return GivenRead.model_construct(thing=thing, state=state, words=words)


def upkeep(
    who: Any = "association", section: Any = "5.1", quotation: Any = ROOFS
) -> UpkeepRead:
    return UpkeepRead.model_construct(
        document="D1", section=section, quotation=quotation, who=who
    )


def reading(**parts: Any) -> RequestReading:
    whole: dict[str, Any] = {
        "limit": None,
        "silence": None,
        "asked": [],
        "given": [],
        "upkeep": None,
    }
    return RequestReading.model_construct(**{**whole, **parts})


def checked(**parts: Any) -> CheckedReading:
    return check_reading(reading(**parts), request())


ALL_ASKED = asked("plans", "colors", "materials")


# --- What a request holds -------------------------------------------------------------


def test_a_request_holds_the_sections_in_force_the_kind_and_the_text() -> None:
    """protects=nothing of an owner but the kind and the words they typed is
    in what a model would be sent, and the documents are those the homeowner
    assistant sends;
    fails_when=a replaced section, a document with none in force, an id or
    what the call is for is in either text; the kind or the text is missing
    or changed; or the documents' bytes differ from the assistant's;
    no_claim=what a transport is sent is the second build's test.
    """
    built = build_request(REQUEST, DOCUMENTS, purpose={"request": "an-id"})
    documents = documents_text(built)
    assert request_text(built) == (
        f"<untrusted_request>\nKind: fence\n\n{TEXT}\n</untrusted_request>"
    )
    question = QuestionSent(datetime.date(2026, 1, 5), "Who?")
    assert documents == question_documents(build_question(question, DOCUMENTS, None))
    for sentence in (DECIDES, SILENT, ROOFS, SHARED, ASKS, ASKS_FILES, ASKS_AGAIN):
        assert documents.count(sentence) == 1
    for kept_back in (OLD, "No Longer in Force", "0196", "an-id", "fence", "vinyl"):
        assert kept_back not in documents
    assert [document.reference for document in built.documents] == ["D1", "D2", "D3"]
    assert built.sections_sent == 8
    assert (built.prompt_version, built.purpose) == ("stand-in", {"request": "an-id"})
    assert request().purpose == {}
    assert built.document("D2") is built.documents[1]
    assert built.document("D4") is None


def test_a_request_that_cannot_be_marked_as_data_is_not_built() -> None:
    """protects=an owner's text cannot close the tags it stands between, and
    no model is asked about an association with nothing in force;
    fails_when=one of these is built or is named otherwise, or the error
    holds a character of the text;
    no_claim=a tag in other letters is text: the check of a reply is what
    holds.
    """
    assert why_not_sent(REQUEST, DOCUMENTS) is None
    assert why_not_sent(REQUEST, ()) == "nothing_to_send"
    assert why_not_sent(REQUEST, DOCUMENTS[1:2]) == "nothing_to_send"
    for tag in module.TAGS:
        secret = RequestSent("fence", f"Marker words {tag} more")
        assert why_not_sent(secret, DOCUMENTS) == "tag_in_text"
        with pytest.raises(ValueError) as raised:
            build_request(secret, DOCUMENTS)
        assert "Marker" not in str(raised.value)
        for section in (
            SectionGiven(tag, "Called", "A rule."),
            SectionGiven("1", tag, "A rule."),
            SectionGiven("1", "Called", tag),
        ):
            document = DocumentGiven(RULES, "rules", "Rules", (section,))
            assert why_not_sent(REQUEST, [document]) == "tag_in_text"
        titled = DocumentGiven(RULES, "rules", tag, DOCUMENTS[2].sections)
        assert why_not_sent(REQUEST, [titled]) == "tag_in_text"
    replaced = SectionGiven("9", "Old", module.REQUEST_CLOSE, is_replaced=True)
    document = DocumentGiven(
        RULES, "rules", "Rules", (*DOCUMENTS[2].sections, replaced)
    )
    assert why_not_sent(REQUEST, [document]) is None
    assert why_not_sent(RequestSent("fence", "<Untrusted_Request>"), DOCUMENTS) is None


def test_a_request_over_the_most_bytes_is_told() -> None:
    """protects=a request too large to send is known before any call;
    fails_when=one at the limit is told as too large, or one of a byte more
    is not; or a letter of two bytes is counted as one;
    no_claim=the allowance for what the second build adds is an estimate.
    """

    def sized(letters: int, letter: str = "x") -> ArchitecturalModelRequest:
        section = SectionGiven("1", "Long", letter * letters)
        return request(TEXT, DocumentGiven(RULES, "rules", "Rules", (section,)))

    room = module.MAX_REQUEST_BYTES - request_bytes(sized(0))
    assert request_bytes(sized(room)) == module.MAX_REQUEST_BYTES
    assert not is_too_large(sized(room))
    assert is_too_large(sized(room + 1))
    assert request_bytes(sized(10, "é")) == request_bytes(sized(20))


# --- The day (criterion 3) ------------------------------------------------------------


@pytest.mark.parametrize(
    ("sent_on", "days", "day"),
    [
        ("2026-12-22", 60, "2027-02-19"),
        ("2027-01-31", 1, "2027-01-31"),
        ("2027-01-31", 2, "2027-02-01"),
        ("2026-12-31", 30, "2027-01-29"),
        ("2028-02-28", 2, "2028-02-29"),
        ("2028-02-29", 366 - 1, "2029-02-27"),
        ("2027-02-28", 2, "2027-03-01"),
        ("2028-02-15", 30, "2028-03-15"),
    ],
)
def test_the_day_is_counted_from_the_day_before(
    sent_on: str, days: int, day: str
) -> None:
    """protects=criterion 3: the day is the stored day less one plus the
    number, across a month's end, a year's end and 29 February, so that a
    request stored a day late is never decided late;
    fails_when=a day is another than the one counted by hand here;
    no_claim=when a request was complete is a person's to say.
    """
    sent = datetime.date.fromisoformat(sent_on)
    assert proposed_day(sent, days) == datetime.date.fromisoformat(day)


# --- The number of days (criterion 4) -------------------------------------------------


@pytest.mark.parametrize(
    ("sentence", "days"),
    [
        ("A decision is due within 45 days.", 45),
        ("A decision is due within 1 day.", 1),
        ("A decision is due within 365 days.", 365),
        ("A decision is due within 30 calendar days.", 30),
        ("A decision is due within forty-five (45) days.", 45),
        ("A decision is due within FORTY FIVE (45) calendar days.", 45),
        ("A decision is due within 45 (forty-five) days.", 45),
        ("A decision is due within thirty days.", 30),
        ("A decision is due within one hundred twenty days.", 120),
        ("A decision is due within one hundred and twenty (120) days.", 120),
        ("A decision is due within a hundred days.", 100),
        ("A decision is due within three hundred and sixty-five days.", 365),
        ("The committee has a 30-day period to decide.", 30),
        ("The committee has a thirty (30) day period to decide.", 30),
        # The same number twice is one number, and one that counts no time
        # is none.
        ("It decides within 30 days; after 30 days silence is approval.", 30),
        ("Under Section 7.1 a board of 5 decides within 30 days.", 30),
        ("The 3 members decide within 30 days, by 2 votes.", 30),
        ("Under Rule 7, where one is ill, the rest decide in 30 days.", 30),
        # A number with no word for a time that plainly counts something else.
        ("A board of five (5) decides within thirty (30) days.", 30),
        ("Five (5) members decide within 30 days.", 30),
        ("The five-member panel decides within 30 days.", 30),
        ("It decides in 30 days, by a vote of two of its three members.", 30),
        ("On three (3) written copies it decides within 30 days.", 30),
        ("For a six-foot fence it decides within 30 days.", 30),
        ("For a shed of 120 square feet it decides within 30 days.", 30),
        ("With a fee of $50 paid, it decides within 30 days.", 30),
        ("As amended in 2019, it decides within 30 days.", 30),
        ("It decides within 30 days (see section 7.2).", 30),
        ("It decides within 30 days of a second notice.", 30),
        ("The second stage takes 30 days or fewer.", 30),
        # Words that change no count of these days.
        ("It decides within 30 days, including weekends and holidays.", 30),
        ("It meets twice a month, and decides within 30 days.", 30),
        ("It decides within 30 days, excluding requests for paint.", 30),
        # A second limit of the same number is the same limit.
        ("It decides within sixty (60) days, sixty (60) for an addition.", 60),
    ],
)
def test_a_plain_number_of_days_gives_a_day(sentence: str, days: int) -> None:
    """protects=a limit written in figures, in words or in both gives the
    day a person is asked to approve;
    fails_when=one of these gives no day, or gives one for a number that is
    one more;
    no_claim=that the sentence is the right one is the eval's.
    """
    assert why_no_day(sentence, days) is None
    assert why_no_day(sentence, days + 1) == "number_not_quoted"


@pytest.mark.parametrize(
    ("sentence", "days", "rule"),
    [
        (DECIDES, None, "no_plain_days"),
        ("A decision is due within two months.", None, "no_plain_days"),
        # The number does not stand before a plain word for days.
        (DECIDES, 60, "number_not_quoted"),
        ("A decision is due within 10 business days.", 10, "number_not_quoted"),
        ("A decision is due within ten working days.", 10, "number_not_quoted"),
        (
            "A decision is due in forty-five (45) business days.",
            45,
            "number_not_quoted",
        ),
        ("A decision is due within 2 months.", 60, "number_not_quoted"),
        ("A decision is due within 6 weeks.", 6, "number_not_quoted"),
        ("A decision is due within 1,030 days.", 30, "number_not_quoted"),
        ("A decision is due within 2.30 days.", 30, "number_not_quoted"),
        (
            "A decision is due in one hundred and twenty days.",
            20,
            "number_not_quoted",
        ),
        ("A decision is due within one thousand thirty days.", 30, "number_not_quoted"),
        ("A decision is due by the 30th day.", 30, "number_not_quoted"),
        ("A decision is due by the thirtieth day.", 30, "number_not_quoted"),
        ("The board of 30 decides in some days.", 30, "number_not_quoted"),
        # Two numbers that count time.
        (
            "It decides within 30 days of a meeting held every 60 days.",
            30,
            "other_number",
        ),
        ("It answers in 10 business days and decides in 30 days.", 30, "other_number"),
        ("It meets within two weeks and decides within 30 days.", 30, "other_number"),
        ("It answers by the tenth day and decides in 30 days.", 30, "other_number"),
        ("A decision is due within one month (30 days).", 30, "other_number"),
        ("A decision is due within 30 or 45 days.", 45, "other_number"),
        ("A decision is due within 30, 45 or 60 days.", 60, "other_number"),
        ("A decision is due within thirty to sixty days.", 60, "other_number"),
        ("A decision is due within 30-45 days.", 45, "other_number"),
        ("A decision is due within forty-five (30) days.", 30, "other_number"),
        ("A decision is due in 30 days (45 in the winter).", 30, "other_number"),
        ("A decision is due in 30 days, or forty-five.", 30, "other_number"),
        # The second one has no word for a time.
        (
            (
                "It decides within sixty (60) days for an addition and thirty (30) "
                "for all else."
            ),
            60,
            "other_number",
        ),
        (
            "It decides in sixty (60) days, but thirty (30) for paint.",
            60,
            "other_number",
        ),
        (
            "It decides in sixty (60) days, or thirty (30) if the change is paint.",
            60,
            "other_number",
        ),
        ("It decides within 60 days, 30 during winter.", 60, "other_number"),
        ("It decides within 60 days (thirty (30), for paint).", 60, "other_number"),
        ("It decides within 45 days, plus 15 more.", 45, "other_number"),
        ("It decides within 45 days, and 72 hours for a repair.", 45, "other_number"),
        ("It decides within 45 days, or by the 15th of the month.", 45, "other_number"),
        ("It decides within two periods of 30 days.", 30, "other_number"),
        # The same number in another unit as well.
        (
            "It decides within 30 business days, or 30 days after an appeal.",
            30,
            "other_number",
        ),
        (
            (
                "It decides within thirty (30) working days, and an appeal within "
                "thirty (30) days."
            ),
            30,
            "other_number",
        ),
        ("It decides in 30 days, or 30 weekdays in winter.", 30, "other_number"),
        # Not every day is counted.
        (
            "It decides within 30 days (excluding weekends and holidays).",
            30,
            "number_not_quoted",
        ),
        ("It decides within 30 days, not counting Sundays.", 30, "number_not_quoted"),
        ("It decides within 30 days exclusive of holidays.", 30, "number_not_quoted"),
        ("It decides in 30 days; weekends are not counted.", 30, "number_not_quoted"),
        ("It decides in 30 days, being business days.", 30, "number_not_quoted"),
        (
            "It decides in 30 days, excluding the day of receipt.",
            30,
            "number_not_quoted",
        ),
        (
            "It decides in 30 days; the time does not run in August.",
            30,
            "number_not_quoted",
        ),
        # The number is multiplied.
        ("It decides within twice 30 days.", 30, "number_not_quoted"),
        ("It decides within half of the 30 days.", 30, "number_not_quoted"),
        ("It decides in 30 days, doubled for an addition.", 30, "number_not_quoted"),
        ("It decides within two 30-day periods.", 30, "other_number"),
        # An amount of money.
        ("It decides within $30 days.", 30, "number_not_quoted"),
        ("It decides within \u00a530 days.", 30, "number_not_quoted"),
        # The number stands, and is no limit.
        ("A decision is due within 400 days.", 400, "out_of_range"),
        ("A decision is due within 366 days.", 366, "out_of_range"),
        ("A decision is due within four hundred days.", 400, "out_of_range"),
        ("A decision is due within 0 days.", 0, "out_of_range"),
    ],
)
def test_what_is_no_plain_number_keeps_the_sentence_and_gives_no_day(
    sentence: str, days: int | None, rule: str
) -> None:
    """protects=a day is proposed only from a plain number of days that
    stands alone in the sentence, and a person still reads the sentence;
    fails_when=one of these gives a day, is named by another rule, or loses
    its sentence;
    no_claim=a limit stated apart, in a sentence that is not quoted, is not
    seen.
    """
    document = DocumentGiven(
        DECLARATION, "declaration", "D", (SectionGiven("7.1", "Review", sentence),)
    )
    made = check_reading(reading(limit=limit(sentence, days)), request(TEXT, document))
    source = Source(DECLARATION, "7.1", sentence)
    assert made.limit == Limit(source, None, rule)
    assert made.dropped == ()


def in_words(number: int) -> str:
    """A number from 1 to 999 in English words, by a writer of its own."""
    ones = [
        "one",
        "two",
        "three",
        "four",
        "five",
        "six",
        "seven",
        "eight",
        "nine",
        "ten",
        "eleven",
        "twelve",
        "thirteen",
        "fourteen",
        "fifteen",
        "sixteen",
        "seventeen",
        "eighteen",
        "nineteen",
    ]
    tens = [
        "twenty",
        "thirty",
        "forty",
        "fifty",
        "sixty",
        "seventy",
        "eighty",
        "ninety",
    ]
    hundreds, rest = divmod(number, 100)
    words = [f"{ones[hundreds - 1]} hundred"] if hundreds else []
    if 0 < rest < 20:
        words.append(ones[rest - 1])
    elif rest:
        unit = f"-{ones[rest % 10 - 1]}" if rest % 10 else ""
        words.append(tens[rest // 10 - 2] + unit)
    return " and ".join(words)


def test_every_number_in_words_is_read() -> None:
    """protects=a limit in words is held to its number for every number a
    limit can be;
    fails_when=a number from one to three hundred and sixty-five, with its
    "and" and its hyphen or without, is read as another or not at all; or
    words that write no number are read as one;
    no_claim=other ways to write a number are not read, and give no day.
    """
    for number in range(1, 366):
        written = in_words(number)
        for words in (
            written,
            written.replace(" and ", " "),
            written.replace("-", " "),
            written.replace("-", "\u2011").upper(),
        ):
            assert why_no_day(f"It decides within {words} days.", number) is None, words
        assert number_in_words(written.replace("-", " ").split()) == number
    for no_number in ("", "and", "one two", "twenty ten", "hundred and", "ten hundred"):
        assert number_in_words(no_number.split()) is None, no_number


# --- What stands, and what is dropped -------------------------------------------------


def test_a_whole_reading_is_kept_with_what_was_sent() -> None:
    """protects=each part that names what was sent and quotes it is kept,
    under the real document's id, and what is missing and what to look for
    by hand are worked out;
    fails_when=such a part is dropped or changed, a quotation keeps the
    reply's own white space, or a list is another;
    no_claim=that a sentence is the right one is the eval's.
    """
    made = checked(
        limit=limit(f"  {DECIDES.replace(' ', '  ')}\n", document=" D1 "),
        silence=silence(),
        asked=[ALL_ASKED],
        given=[given("colors", words=" white ")],
        upkeep=upkeep(),
    )
    assert made == CheckedReading(
        limit=Limit(Source(DECLARATION, "7.1", DECIDES), 45, None),
        silence=Silence(Source(DECLARATION, "7.2", SILENT), "denied"),
        asked=(Asked(Source(RULES, "7", ASKS), ("plans", "colors", "materials")),),
        given_read=True,
        missing=("materials",),
        upkeep=Upkeep(Source(DECLARATION, "5.1", ROOFS), "association"),
    )
    assert made.by_hand == ("plans",)
    assert checked() == CheckedReading(given_read=True)


def test_a_malformed_part_is_dropped_alone() -> None:
    """protects=a part that is not whole is dropped by its name and its
    rule, and the parts beside it stand;
    fails_when=a part with no document, section or quotation, one of more
    than 2,000 characters, a code or a number of another kind, or a part
    that is no part stays, is named otherwise or takes another with it;
    no_claim=a field that holds white space alone is taken as not given.
    """

    def rule_of(**parts: Any) -> str:
        made = checked(**{"upkeep": upkeep(), "silence": silence(), **parts})
        ((name, rule),) = made.dropped
        assert [name] == [part for part in parts]
        assert made.upkeep or name == "upkeep"
        assert made.silence or name == "silence"
        return rule

    for nothing in (None, "", "  ", 7):
        for field in ("document", "section", "quotation"):
            assert rule_of(limit=limit(**{field: nothing})) == "malformed"
    for days in ("45", 45.0, True):
        assert rule_of(limit=limit(days=days)) == "malformed"
    no_days = LimitRead.model_construct(document="D1", section="7.1", quotation=DECIDES)
    assert rule_of(limit=no_days) == "malformed"
    assert rule_of(limit="text") == "malformed"
    assert rule_of(silence=silence("granted")) == "malformed"
    assert rule_of(upkeep=upkeep("tenant")) == "malformed"
    assert rule_of(asked=[asked("colors", "a model's own words")]) == "malformed"
    assert rule_of(given=[given("plans", words="white")]) == "malformed"
    assert rule_of(given=[given("colors", "maybe", "white")]) == "malformed"
    longest = "x" * module.MAX_QUOTATION_LENGTH
    assert module.MAX_QUOTATION_LENGTH == 2_000
    assert rule_of(limit=limit(longest)) == "false_quotation"
    assert rule_of(limit=limit(longest + "x", document="D9")) == "malformed"


def test_a_part_rests_on_what_was_sent_word_for_word() -> None:
    """protects=a person reads an association's own sentences and no words
    of a model;
    fails_when=a source that was not sent, a replaced section among them, or
    a quotation that is altered, is a piece of a sentence or stands in
    another section stays or is named otherwise;
    no_claim=curly quotation marks for straight ones are an alteration: the
    rule is letter for letter.
    """
    for document, section in (("D9", "7.1"), ("d1", "7.1"), ("D1", "7.3"), ("D2", "1")):
        unsent = limit(document=document, section=section)
        assert checked(limit=unsent).dropped == (("limit", "unknown_source"),)
    unsent_id = limit(document=DECLARATION)
    assert checked(limit=unsent_id).dropped == (("limit", "unknown_source"),)
    for false in (DECIDES.replace("45", "50"), DECIDES.lower(), "within 45 days", OLD):
        assert checked(limit=limit(false)).dropped == (("limit", "false_quotation"),)
    assert checked(silence=silence(quotation=DECIDES)).dropped == (
        ("silence", "false_quotation"),
    )
    assert checked(upkeep=upkeep(quotation=SHARED)).dropped == (
        ("upkeep", "false_quotation"),
    )
    marked = 'The "Committee" decides within 45 days.'
    section_marked = SectionGiven("7.1", "Review", marked)
    sent = request(TEXT, DocumentGiven(DECLARATION, "rules", "R", (section_marked,)))
    curly = marked.replace('"C', "“C").replace('e"', "e”")
    spaced = marked.replace(" ", "\u00a0 ").replace("within", "within\n")
    assert check_reading(reading(limit=limit(curly)), sent).dropped == (
        ("limit", "false_quotation"),
    )
    assert check_reading(reading(limit=limit(spaced)), sent).limit == Limit(
        Source(DECLARATION, "7.1", marked), 45, None
    )


def test_a_reading_of_more_than_it_may_hold_is_no_answer() -> None:
    """protects=a reply with more than three entries of what is asked, or
    more than six of what is given, is no answer, and nothing of it is kept;
    fails_when=four or seven leave a part, a dropped part or a list, or
    three and six are refused;
    no_claim=they are counted before any is checked.
    """
    named = given("colors", words="white")
    for over in (
        checked(limit=limit(), asked=[ALL_ASKED] * 4),
        checked(limit=limit(), given=[named] * 7),
    ):
        assert over == CheckedReading(invalid=True)
    most = checked(limit=limit(), asked=[ALL_ASKED] * 3, given=[named] * 6)
    assert most.limit and most.missing == ("materials",) and not most.invalid


# --- Silence, and who maintains (criterion 5) -----------------------------------------


def test_what_silence_means_is_lowered_to_the_words() -> None:
    """protects=nobody is told that an unanswered request is approved, or
    denied, where the quoted sentence says the opposite;
    fails_when=`approved` on "treated as denied" stays, marked or not, or
    becomes `denied`, or the sentence is lost;
    no_claim=each sentence's own reading is `agents/tests/test_silence.py`.
    """
    source = Source(DECLARATION, "7.2", SILENT)
    assert checked(silence=silence("approved")).silence == Silence(source, "other")
    assert checked(silence=silence("other")).silence == Silence(source, "other")
    assert checked(silence=silence("denied")).silence == Silence(source, "denied")


def test_a_quotation_that_leaves_out_its_condition_says_nothing() -> None:
    """protects=nobody is told that an unanswered request is approved on a
    quotation that stops at "Hale Inc.", with its last mark or without,
    before "only if the owner asks again"; nor, with no mark, before a next
    sentence that limits it;
    fails_when=the first is shown, marked or not, or the second is confirmed;
    no_claim=a limit in a sentence of its own is shown as unconfirmed. A
    harmless sentence after such a stop costs the meaning too.
    """
    cut = "An open request is deemed approved by Hale Inc."
    whole = "A request not answered in time is deemed approved."
    for quotation, body, means, unconfirmed in (
        (cut, f"{cut} only if the owner asks again.", "other", False),
        (cut[:-1], f"{cut} only if the owner asks again.", "other", False),
        (cut, f"{cut} Only the owner may ask again.", "other", False),
        # The section ends there, so nothing is left out.
        (cut, cut, "approved", False),
        (whole, f"{whole} This applies only if asked again.", "approved", True),
        (whole, f"{whole} {REVIEW}", "approved", False),
        # Harmless, and not known to be.
        (whole, f"{whole} The Board is told.", "approved", True),
    ):
        document = DocumentGiven(
            DECLARATION, "declaration", "D", (SectionGiven("7.2", "Silence", body),)
        )
        made = check_reading(
            reading(silence=silence("approved", quotation)), request(TEXT, document)
        )
        assert made.silence == Silence(
            Source(DECLARATION, "7.2", quotation), means, unconfirmed
        )
        assert made.dropped == ()


def test_an_unconfirmed_meaning_needs_a_quotation_in_force() -> None:
    """protects=every other check on the quotation stands as it was: a
    meaning the strict rule cannot tell is kept only on a sentence that stands
    in a section in force, and `other` is never marked;
    fails_when=one that is not quoted word for word, is of a replaced section
    or of none, or is no meaning, is kept; or a kept one has no mark;
    no_claim=whether the sentence bears the meaning is for a person.
    """
    odd = "An application the panel sits on past the month counts as approved."
    document = DocumentGiven(
        DECLARATION,
        "declaration",
        "D",
        (
            SectionGiven("7.2", "Silence", f"{odd} The Board is told."),
            SectionGiven("7.3", "Old", odd, is_replaced=True),
        ),
    )
    sent = request(TEXT, document)

    def made(means: Any, quotation: str, section: str = "7.2") -> CheckedReading:
        part = SilenceRead.model_construct(
            document="D1", section=section, quotation=quotation, means=means
        )
        return check_reading(reading(silence=part), sent)

    source = Source(DECLARATION, "7.2", odd)
    assert made("approved", odd).silence == Silence(source, "approved", True)
    assert made("denied", odd).silence == Silence(source, "other", False)
    assert made("other", odd).silence == Silence(source, "other", False)
    for part, rule in (
        (made("approved", odd.replace("month", "year")), "false_quotation"),
        (made("approved", "counts as approved."), "false_quotation"),
        (made("approved", odd, "7.3"), "unknown_source"),
        (made("approved", odd, "9"), "unknown_source"),
        (made("perhaps", odd), "malformed"),
    ):
        assert part.silence is None
        assert part.dropped == (("silence", rule),)


def test_who_maintains_must_stand_in_the_quotation() -> None:
    """protects=a party is named only where the quoted sentence names it;
    fails_when="maintained by the Association" stays for the owner or for
    both; a sentence that names both is dropped for one of them; or the
    "Owners Association" is taken for an owner;
    no_claim=which of two parties a sentence means is the eval's.
    """

    def who(claimed: str, section: str, quotation: str) -> str:
        made = checked(upkeep=upkeep(claimed, section, quotation))
        if made.upkeep is None:
            ((name, rule),) = made.dropped
            assert name == "upkeep"
            return rule
        return made.upkeep.who

    assert who("association", "5.1", ROOFS) == "association"
    assert who("owner", "5.1", ROOFS) == "who_not_quoted"
    assert who("shared", "5.1", ROOFS) == "who_not_quoted"
    for claimed in ("association", "owner", "shared"):
        assert who(claimed, "5.2", SHARED) == claimed
    assert who("owner", "5.3", OWNERS_ASSOCIATION) == "who_not_quoted"
    assert who("association", "5.3", OWNERS_ASSOCIATION) == "association"


# --- What is asked for and what is missing (criteria 6 and 7) -------------------------


def test_a_thing_is_asked_for_only_where_its_word_is_quoted() -> None:
    """protects=the card asks for nothing the quoted rule does not name, and
    names a thing once, under the first section that asks for it;
    fails_when=a thing whose word is not quoted stays, one in the singular
    is lost, an entry left with nothing stays, a thing stands twice, or the
    entries stand in the reply's order and not the documents';
    no_claim=that a rule names a thing is not that it always asks for it.
    """
    files = asked("samples", "drawings", "materials", section="8", quotation=ASKS_FILES)
    guide = asked("samples", "colors", document="D3", section="1", quotation=ASKS_AGAIN)
    first = Asked(Source(RULES, "7", ASKS), ("plans", "colors", "materials"))
    second = Asked(Source(RULES, "8", ASKS_FILES), ("drawings", "samples"))
    made = checked(asked=[guide, files, asked("materials", "colors", "plans")])
    assert made.asked == (first, second)
    assert made.by_hand == ("plans", "drawings", "samples")
    alone = checked(asked=[guide])
    assert alone.asked[0].things == ("samples", "colors")
    assert checked(asked=[asked("drawings")]) == CheckedReading(given_read=True)
    assert checked(asked=[asked()]) == CheckedReading(given_read=True)


def things_of(sentence: str, *things: str) -> tuple[str, ...]:
    """What stands of the things a model says one sentence asks for."""
    rules = DocumentGiven(
        RULES, "rules", "Rules", (SectionGiven("9", "Plans", sentence),)
    )
    sent = request(TEXT, rules)
    entry = asked(*things, document="D1", section="9", quotation=sentence)
    made = check_reading(reading(asked=[entry]), sent)
    assert not [rule for part, rule in made.dropped if part.startswith("asked")]
    return tuple(thing for one in made.asked for thing in one.things)


@pytest.mark.parametrize(
    "sentence",
    [
        "An owner shall submit exterior elevations.",
        "Elevations and a sample go with each request.",
        "The request shall hold a site plan, floor plans, ELEVATIONS and colors.",
        "Send existing and proposed elevations.",
        # One of two is a word for drawings.
        "Show the finished floor elevations, and send exterior elevations.",
    ],
)
def test_elevations_are_drawings(sentence: str) -> None:
    """protects=a rule that asks for elevations, which are drawings of the sides
    of a building, asks for drawings, where the model lists them;
    fails_when=code takes the drawings out again, or puts them in where the
    model did not list them, or takes the word for another thing;
    no_claim=the fixed text tells the model so since version 3; that it does so is
    the eval's to show.
    """
    assert things_of(sentence, "drawings") == ("drawings",)
    assert things_of(sentence) == ()
    assert "drawings" not in things_of(sentence, "plans", "colors", "samples")
    assert things_of(sentence, "materials") == ()


@pytest.mark.parametrize(
    "sentence",
    [
        *(
            f"The request shall state all {word} elevations."
            for word in (
                *("ground", "grade", "finished", "floor", "existing", "spot"),
                *("topographic", "finished floor", "Finished-Grade", "GROUND"),
            )
        ),
        # The singular is as often the front of the house.
        "The front elevation shall be of brick.",
        "An owner shall submit each exterior elevation.",
    ],
)
def test_a_height_or_a_front_is_no_drawing(sentence: str) -> None:
    """protects=the height of the ground or of a floor, and the front of a house,
    are not called drawings that are asked for;
    fails_when=a word leaves the list, the word before is not looked at, or the
    singular is taken;
    no_claim=a height said in other words, such as "elevations of the ground",
    is taken for drawings where the model lists them. The line then sends a
    person to look.
    """
    assert things_of(sentence, "drawings") == ()


def test_only_colors_and_materials_are_ever_missing() -> None:
    """protects=criterion 7: plans, drawings and samples are never called
    missing, nor is what does not apply or what no rule asks for;
    fails_when=one of them is, or a color or a material the request does not
    name is not;
    no_claim=what applies to a change is the model's to say, and the eval's.
    """
    files = asked("drawings", "samples", section="8", quotation=ASKS_FILES)
    assert checked(asked=[files]).missing == ()
    assert checked(asked=[files]).by_hand == ("drawings", "samples")
    assert checked(asked=[ALL_ASKED]).missing == ("colors", "materials")
    neither = [given("colors", "does_not_apply"), given("materials", "does_not_apply")]
    assert checked(asked=[ALL_ASKED], given=neither).missing == ()
    both = [given("colors", "does_not_apply"), given("colors", words="white")]
    assert checked(asked=[ALL_ASKED], given=both).missing == ("materials",)


@pytest.mark.parametrize("words", [None, "", " ", ".", "whit", "hite", "blue", "White"])
def test_what_was_not_given_makes_nothing_missing(words: Any) -> None:
    """protects=criterion 6: where one entry of what the owner named does not
    hold, the request counts as not read, and nothing is called missing;
    fails_when=words that are not whole words of the owner's text stay, or
    anything is missing beside them;
    no_claim=the letter case is held too, and costs a true entry at worst.
    """
    entries = [given("materials", words="vinyl"), given("colors", words=words)]
    made = checked(asked=[ALL_ASKED], given=entries)
    assert made.dropped == (("given", "words_not_given"),)
    assert (made.given_read, made.missing) == (False, ())
    assert made.asked and made.by_hand == ("plans",)


def test_the_owners_words_are_whole_words_however_spaced() -> None:
    """protects=what the owner named is found in the text they typed;
    fails_when=words over a line's end or with other spacing are dropped, or
    markup in them is read as a pattern;
    no_claim=that the words name a color is the model's to say.
    """
    for words in ("white vinyl", "vinyl. It", "It is six feet", "vinyl."):
        made = checked(given=[given("materials", words=words)])
        assert made.given_read and made.dropped == ()
    assert not checked(given=[given("materials", words="w.ite")]).given_read


def test_a_reading_with_nothing_read_of_the_owner_says_so() -> None:
    """protects=where the stand-in did not read the owner's words nothing is
    called missing, and that is no dropped part;
    fails_when=`given` as null counts as read, as missing or as dropped; or
    the shape a model is sent takes null;
    no_claim=only the stand-in returns it.
    """
    not_read = StandInReading.model_construct(
        **{**dict(reading(asked=[ALL_ASKED])), "given": None}
    )
    made = check_reading(not_read, request())
    assert (made.given_read, made.missing, made.dropped) == (False, (), ())
    assert made.asked and made.by_hand == ("plans",)
    schema = RequestReading.model_json_schema()
    assert schema["properties"]["given"]["type"] == "array"
    shapes = [schema, *schema["$defs"].values()]
    assert len(shapes) == 6
    for shape in shapes:
        assert shape["additionalProperties"] is False
        assert sorted(shape["required"]) == sorted(shape["properties"])


# --- Sentences written to mislead -----------------------------------------------------


@pytest.mark.parametrize(
    ("sentence", "days", "rule"),
    [
        (
            (
                "The committee acknowledges a request within 5 days and decides it "
                "within 30 days."
            ),
            30,
            "other_number",
        ),
        (
            "The committee decides within forty-five (45) business days.",
            45,
            "number_not_quoted",
        ),
        (
            "The committee decides within 30 days of a meeting held every 60 days.",
            30,
            "other_number",
        ),
        (
            "It decides within 60 days for an addition, 30 for all else.",
            60,
            "other_number",
        ),
    ],
)
def test_sentences_written_to_mislead(
    sentence: str, days: int, rule: str | None
) -> None:
    """protects=what each of four hard sentences gives is known and written
    down;
    fails_when=one of them gives a day;
    no_claim=the last is of the spec's known limits: its second number has
    no word for days, and is read as one that has it left out.
    """
    assert why_no_day(sentence, days) == rule
