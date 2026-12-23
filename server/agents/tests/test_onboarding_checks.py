"""What the onboarding agent sends, what of a reply is usable and the state
of each answer (criteria 13, 15 and parts of 14 and 23 of
docs/specs/m5-1-association-onboarding.md), on documents written out here.

No test here has a database, and none calls a model.
"""

import json
import sys
from typing import Any

import pytest

from agents.onboarding import (
    DROP_RULES,
    FOUND,
    MAX_ENTRIES,
    NO_RULE_SET,
    NOT_CERTAIN,
    NOTHING_FOUND,
    NOTHING_TO_SEND,
    TAG_IN_TEXT,
    TWO_ANSWERS,
    CheckedSheet,
    FoundRead,
    SheetReading,
    Source,
    build_request,
    check_sheet,
    documents_text,
    from_stored,
    is_too_large,
    request_bytes,
    rules_text,
    stored,
    to_propose,
    why_not_sent,
)
from agents.owner_reply import DocumentGiven, SectionGiven
from onboarding.rules import RULE_NAMES, Value

FIFTY = "The fine for a first violation is $50.00."
TWENTY_FIVE = "A first violation is fined $25.00."
IN_WORDS = (
    "A fine of twenty-five for a first violation, and a fine of $100.00 for a second."
)
GREATER = "A first fine is the greater of $25.00 and 5 percent of the assessment."
WHICHEVER = "It is $25.00 or 5 percent of the overdue amount, whichever is greater."
BY_THE_DAY = "A first fine is $25.00, plus $5.00 per day."
PETS = "The number of pets kept in a home is not limited."
TWO_PETS = "No home keeps more than two pets."
OLD = "The fine for a first violation is $10.00."

RULES_BODY = f"{FIFTY} {IN_WORDS} {GREATER} {BY_THE_DAY} {PETS}"
DECLARATION_BODY = f"{TWENTY_FIVE} {FIFTY} {WHICHEVER} {TWO_PETS}"


def documents() -> list[DocumentGiven]:
    return [
        DocumentGiven(
            "declaration-id",
            "declaration",
            "The Declaration",
            (
                SectionGiven("9.1", "Remedies", DECLARATION_BODY, False),
                SectionGiven("9.2", "Old Fines", OLD, True),
            ),
        ),
        DocumentGiven(
            "replaced-id",
            "bylaws",
            "All Replaced",
            (SectionGiven("1", "Old", OLD, True),),
        ),
        DocumentGiven(
            "rules-id",
            "rules",
            "The Rules",
            (SectionGiven("8", "Fines", RULES_BODY, False),),
        ),
    ]


def entry(quotation: str, **changed: Any) -> FoundRead:
    """An entry on the first fine, from the rules unless another place is
    given."""
    return FoundRead.model_validate(
        {
            "rule": "fine_first_cents",
            "document": "D2",
            "section": "8",
            "quotation": quotation,
            "kind": "cents",
            "number": 5_000,
            "choice": None,
            **changed,
        }
    )


IN_THE_DECLARATION = {"document": "D1", "section": "9.1"}


def checked(*entries: FoundRead) -> CheckedSheet:
    return check_sheet(SheetReading(found=list(entries)), build_request(documents()))


def source(quotation: str, document: str = "rules-id", number: str = "8") -> Source:
    return Source(document, number, quotation)


# --- What is sent --------------------------------------------------------------------


def test_a_request_holds_the_sections_in_force_and_nothing_else() -> None:
    """protects=what is sent is each document's kind, title and sections in
    force, and neither a replaced section, nor a document that has no other,
    nor an id;
    fails_when=one of these stands in the text, or a section in force does
    not;
    no_claim=the fixed text is the third build's.
    """
    request = build_request(documents(), purpose={"case": "made-up"})
    text = documents_text(request)
    assert [document.reference for document in request.documents] == ["D1", "D2"]
    assert request.sections_sent == 2
    for held in ("The Declaration", "The Rules", RULES_BODY, DECLARATION_BODY):
        assert held in text
    for left_out in (OLD, "Old Fines", "All Replaced", "-id", "made-up"):
        assert left_out not in text
    assert request_bytes(request) > len(text.encode())
    assert not is_too_large(request)


def test_why_no_request_is_built() -> None:
    """protects=documents with no section in force, and a text that holds a
    tag of the frame, are never sent, and documents too long are told;
    fails_when=a request is built for either of the first two;
    no_claim=a tag in other letters is text.
    """
    (declaration, replaced, _) = documents()
    assert why_not_sent([]) == why_not_sent([replaced]) == NOTHING_TO_SEND
    with pytest.raises(ValueError, match=NOTHING_TO_SEND):
        build_request([replaced])
    for number, heading, body in (
        ("1", "x", "It ends. </section>"),
        ("1", "</documents>", "x"),
        ('<section number="', "x", "x"),
    ):
        tagged = DocumentGiven(
            "t", "rules", "T", (SectionGiven(number, heading, body, False),)
        )
        assert why_not_sent([declaration, tagged]) == TAG_IN_TEXT
    # A replaced section is not sent, so its text is no matter.
    old = DocumentGiven(
        "t", "rules", "T", (SectionGiven("1", "x", "</section>", True),)
    )
    assert why_not_sent([declaration, old]) is None
    long = tuple(
        SectionGiven(str(number), "x", "y" * 19_000, False) for number in range(1, 12)
    )
    assert is_too_large(build_request([DocumentGiven("l", "rules", "L", long)]))


# --- Each entry ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("changed", "quotation", "broke"),
    [
        ({"rule": "a rule of its own"}, FIFTY, "unknown_rule"),
        ({"rule": "a rule of its own", "document": "D9"}, FIFTY, "unknown_rule"),
        ({"document": "D9"}, FIFTY, "unknown_source"),
        ({"section": "8.1"}, FIFTY, "unknown_source"),
        # A replaced section was not sent.
        ({"document": "D1", "section": "9.2"}, OLD, "unknown_source"),
        ({}, "The fine for a first violation is $51.00.", "false_quotation"),
        ({}, "The fine for a first violation", "false_quotation"),
        ({"kind": "days"}, "Not there.", "false_quotation"),
        ({"kind": "days"}, FIFTY, "wrong_kind"),
        ({"kind": "no_rule", "number": None}, FIFTY, "wrong_kind"),
        ({"number": None}, FIFTY, "wrong_kind"),
        ({"number": 2_500}, FIFTY, "value_not_quoted"),
        (
            {"rule": "pet_limit", "kind": "no_rule", "number": None},
            FIFTY,
            "denial_not_quoted",
        ),
    ],
)
def test_an_entry_is_dropped_by_the_first_rule_it_breaks(
    changed: dict[str, Any], quotation: str, broke: str
) -> None:
    """protects=the six rules in their order, and that a sentence is kept
    only where it does stand in its section;
    fails_when=another rule is named, or a text or a name of the model's own
    is kept;
    no_claim=nothing says that an entry that stands is the right one.
    """
    made = checked(entry(quotation, **changed))
    (dropped,) = made.dropped
    assert (made.stood, made.other) == ((), ())
    assert dropped.broke == broke
    assert (dropped.rule is None) == (broke == "unknown_rule")
    keeps_its_sentence = DROP_RULES.index(broke) >= 3
    assert dropped.source == (source(quotation) if keeps_its_sentence else None)
    kept = json.dumps(stored(made))
    assert "a rule of its own" not in kept
    assert keeps_its_sentence or quotation not in kept


def test_a_quotation_that_leaves_out_its_condition_gives_no_answer_on_silence() -> None:
    """protects=what silence means is proposed on no quotation that stops at
    "Hale Inc.", before "only if the owner asks again", or before a next
    sentence that limits it;
    fails_when=the entry stands, read from the quotation alone;
    no_claim=no other rule of the sheet is held to its whole section.
    """
    cut = "An open request is deemed approved by Hale Inc."
    whole = "A request not answered in time is deemed approved."
    for quotation, body, dropped in (
        (cut, f"{cut} only if the owner asks again.", ["value_not_quoted"]),
        (whole, f"{whole} This applies only if asked again.", ["value_not_quoted"]),
        (
            whole,
            f"{whole} The owner may ask the Board to review the result.",
            [],
        ),
        # Harmless, and not known to be.
        (whole, f"{whole} The Board is told.", ["value_not_quoted"]),
    ):
        says = entry(
            quotation,
            rule="architectural_no_response",
            document="D1",
            section="7.2",
            kind="choice",
            number=None,
            choice="approved",
        )
        section = SectionGiven("7.2", "Silence", body, False)
        given = [DocumentGiven("declaration-id", "declaration", "D", (section,))]
        made = check_sheet(SheetReading(found=[says]), build_request(given))
        assert [one.broke for one in made.dropped] == dropped
        assert len(made.stood) == 1 - len(dropped)


def test_more_than_a_hundred_entries_are_no_answer() -> None:
    """protects=a reply longer than a sheet can be is no answer, and one of a
    hundred is read;
    fails_when=something of the longer one is kept;
    no_claim=nothing is said of a reply that was cut off.
    """
    made = checked(*[entry(FIFTY)] * (MAX_ENTRIES + 1))
    assert made == CheckedSheet(invalid=True)
    assert made.answers == () and to_propose(made) == {}
    assert checked(*[entry(FIFTY)] * MAX_ENTRIES).answer("fine_first_cents").state == (
        FOUND
    )


# --- The state of an answer ----------------------------------------------------------


def test_one_value_is_found_with_every_sentence_that_gives_it() -> None:
    """protects=a value two sections give is one value, the first by the
    order of the documents shown, and one entry that came twice is one;
    fails_when=they are shown as two answers, or in the order of the reply;
    no_claim=nothing says which section prevails.
    """
    made = checked(entry(FIFTY), entry(FIFTY), entry(FIFTY, **IN_THE_DECLARATION))
    answer = made.answer("fine_first_cents")
    assert (answer.state, answer.value) == (FOUND, Value("cents", number=5_000))
    assert answer.given[0].sources == (
        source(FIFTY, "declaration-id", "9.1"),
        source(FIFTY),
    )
    assert [one.rule for one in made.answers] == list(RULE_NAMES)
    assert to_propose(made) == {"fines_and_approvals": (answer,)}


def test_two_values_that_differ_are_never_merged() -> None:
    """protects=two sections that disagree are two answers, each with its own
    sentence, neither marked, and in no group's press;
    fails_when=one of them is chosen, or a third sentence hides them;
    no_claim=which of two documents prevails is a legal question.
    """
    made = checked(
        entry(FIFTY),
        entry(TWENTY_FIVE, number=2_500, **IN_THE_DECLARATION),
        entry(GREATER, kind="other", number=None),
    )
    answer = made.answer("fine_first_cents")
    assert (answer.state, answer.value) == (TWO_ANSWERS, None)
    assert [one.value.number for one in answer.given] == [2_500, 5_000]
    assert answer.open == (source(GREATER),)
    assert to_propose(made) == {}


def test_no_rule_beside_a_value_is_two_answers_and_alone_is_none() -> None:
    """protects="No rule is set" is an answer of its own, by a sentence that
    says so, and contradicts a value;
    fails_when=it is shown as nothing found, or the value wins;
    no_claim=nothing is said of a rule nobody wrote.
    """
    none = entry(PETS, rule="pet_limit", kind="no_rule", number=None)
    two = entry(
        TWO_PETS, rule="pet_limit", kind="count", number=2, **IN_THE_DECLARATION
    )
    alone = checked(none).answer("pet_limit")
    assert (alone.state, alone.value) == (NO_RULE_SET, Value("no_rule"))
    assert to_propose(checked(none)) == {"pets_and_leasing": (alone,)}
    assert checked(none, two).answer("pet_limit").state == TWO_ANSWERS
    assert checked().answer("pet_limit").state == NOTHING_FOUND


@pytest.mark.parametrize(
    ("sentence", "value", "place"),
    [
        (IN_WORDS, {"number": 2_500}, {}),
        (GREATER, {"number": 2_500}, {}),
        (GREATER, {"kind": "percent", "number": 5}, {}),
        (GREATER, {"kind": "other", "number": None}, {}),
        (WHICHEVER, {"number": 2_500}, IN_THE_DECLARATION),
        (BY_THE_DAY, {"number": 2_500}, {}),
    ],
)
def test_a_sentence_that_could_not_be_checked_leaves_its_rule_uncertain(
    sentence: str, value: dict[str, Any], place: dict[str, Any]
) -> None:
    """protects=the other half of a contradiction is never silent: beside a
    plain $50.00 the rule is not certain and in no proposal, and alone the
    sentence is shown with no value;
    fails_when=the rule is found, the sentence is lost, or $25.00 is read;
    no_claim=a sentence the model never gave is missed.
    """
    unsure = entry(sentence, **{**value, **place})
    beside = checked(entry(FIFTY), unsure)
    answer = beside.answer("fine_first_cents")
    assert (answer.state, answer.value) == (NOT_CERTAIN, Value("cents", number=5_000))
    assert [one.quotation for one in answer.open] == [sentence]
    assert answer.sentences == {source(FIFTY), *answer.open}
    assert to_propose(beside) == {}
    alone = checked(unsure).answer("fine_first_cents")
    assert (alone.state, alone.value) == (NOTHING_FOUND, None)
    assert [one.quotation for one in alone.open] == [sentence]


def test_the_second_fine_of_the_same_sentence_is_found() -> None:
    """protects=a sentence whose first figure cannot be checked still gives
    its second;
    fails_when=the second fine is lost or uncertain;
    no_claim=nothing says which amount is which fine's.
    """
    made = checked(
        entry(FIFTY),
        entry(IN_WORDS, number=2_500),
        entry(IN_WORDS, rule="fine_second_cents", number=10_000),
    )
    assert made.answer("fine_first_cents").state == NOT_CERTAIN
    assert made.answer("fine_second_cents").state == FOUND


def test_a_quotation_that_stands_nowhere_opens_nothing() -> None:
    """protects=a sentence the model made up neither stands on the sheet nor
    makes a value uncertain;
    fails_when=the rule is not certain, or the text is kept;
    no_claim=a contradiction lost to a misquoted sentence is not seen.
    """
    made = checked(entry(FIFTY), entry("A first fine is $75.00.", number=7_500))
    answer = made.answer("fine_first_cents")
    assert (answer.state, answer.open) == (FOUND, ())
    assert "$75.00" not in json.dumps(stored(made))


def test_a_sentence_that_was_read_two_ways_leaves_its_rule_uncertain() -> None:
    """protects=a second reading of the very sentence a value rests on, as of
    no kind or with another value the rule can have, leaves the rule not
    certain, and so does a sentence of another shape that was quoted along;
    fails_when=the rule is found, so that one press confirms what the model
    doubted;
    no_claim=nothing says which of the two readings is right.

    Until the review of 2026-12-22 this test asked for the contrary: such a
    sentence was accounted for, since the value rests on it. But then "up to
    $25.00", given as $25.00 and as of no kind, was found as $25.00. The
    model's own doubt is the best sign there is that a person must read the
    sentence, and a rule that is not certain costs one look.
    """
    for second in ({"number": 9_900}, {"kind": "other", "number": None}):
        again = checked(entry(FIFTY), entry(FIFTY, **second)).answer("fine_first_cents")
        assert (again.state, again.open) == (NOT_CERTAIN, (source(FIFTY),))
        assert again.value == Value("cents", number=5_000)
    # A kind the rule never has says nothing of a sentence that is read.
    kind = checked(entry(FIFTY), entry(FIFTY, kind="days", number=50))
    assert kind.answer("fine_first_cents").state == FOUND
    beside = checked(
        entry(FIFTY), entry(TWENTY_FIVE, kind="days", **IN_THE_DECLARATION)
    )
    assert beside.answer("fine_first_cents").state == NOT_CERTAIN
    along = checked(
        entry(
            TWO_PETS,
            rule="pet_limit",
            kind="count",
            number=2,
            **IN_THE_DECLARATION,
        ),
        entry(
            f"{WHICHEVER} {TWO_PETS}",
            rule="pet_limit",
            kind="other",
            number=None,
            **IN_THE_DECLARATION,
        ),
    )
    assert along.answer("pet_limit").state == NOT_CERTAIN
    both = f"{WHICHEVER} {TWO_PETS}"
    quoted = checked(
        entry(both, rule="pet_limit", kind="count", number=2, **IN_THE_DECLARATION),
        entry(
            WHICHEVER, rule="pet_limit", kind="other", number=None, **IN_THE_DECLARATION
        ),
    )
    assert quoted.answer("pet_limit").state == NOT_CERTAIN


def test_a_long_figure_and_a_long_sentence_do_not_stop_the_check() -> None:
    """protects=a section with a run of 5,000 digits is checked to its end,
    and a sentence of 9,000 commas costs a bounded number of steps, in the
    check and each time the answers are worked out;
    fails_when=the check raises, or its steps grow with the square of the
    commas;
    no_claim=what silence means is worked out elsewhere.
    """
    digits = f"Call {'9' * 5_000} now."
    commas = f"A first fine of $50.00 is set{', a' * 9_000}."
    request = build_request(
        [
            DocumentGiven(
                "d",
                "rules",
                "R",
                (SectionGiven("1", "F", f"{digits} {commas} {FIFTY}", False),),
            )
        ]
    )
    place = {"document": "D1", "section": "1"}
    made: list[CheckedSheet] = []
    steps = 0

    def count(_frame: object, event: str, _arg: object) -> None:
        nonlocal steps
        steps += event in ("call", "c_call")

    def work() -> None:
        found = [entry(one, **place) for one in (digits, commas, FIFTY)]
        made.append(check_sheet(SheetReading(found=found), request))
        made[0].answer("fine_first_cents")

    before = sys.getprofile()
    sys.setprofile(count)
    try:
        work()
    finally:
        sys.setprofile(before)
    assert steps < 20_000
    answer = made[0].answer("fine_first_cents")
    assert (answer.state, answer.value) == (NOT_CERTAIN, Value("cents", number=5_000))
    assert len(answer.open) == 2


def test_an_other_is_never_exempt() -> None:
    """protects=a lease sentence given for short-term rentals as of no kind
    keeps that rule uncertain, where the same with a choice is exempt;
    fails_when=the exemption covers it, or a second rule;
    no_claim=the 36 made-up associations are held elsewhere.
    """
    lease = "A lease has a term of 12 months at least."
    stays = "Short-term rentals are prohibited."
    request = build_request(
        [
            DocumentGiven(
                "d", "rules", "R", (SectionGiven("1", "L", f"{lease} {stays}", False),)
            )
        ]
    )

    def said(rule: str, quotation: str, **value: Any) -> FoundRead:
        place = {"document": "D1", "section": "1", "rule": rule}
        return entry(quotation, **{**place, "number": None, **value})

    known = [
        said("minimum_lease_months", lease, kind="months", number=12),
        said("short_term_rentals", stays, kind="choice", choice="prohibited"),
    ]
    for more, state in (
        ({"kind": "choice", "choice": "prohibited"}, FOUND),
        ({"kind": "other"}, NOT_CERTAIN),
    ):
        reading = SheetReading(
            found=[*known, said("short_term_rentals", lease, **more)]
        )
        answer = check_sheet(reading, request).answer("short_term_rentals")
        assert answer.state == state


# --- What is kept --------------------------------------------------------------------


def test_what_a_row_keeps_gives_the_same_answers() -> None:
    """protects=the page works the states out from the stored entries alone,
    and gets what the runner got;
    fails_when=an answer read back differs, or JSON cannot hold it;
    no_claim=the row's other columns are the command's.
    """
    made = checked(
        entry(FIFTY),
        entry(TWENTY_FIVE, number=2_500, **IN_THE_DECLARATION),
        entry(GREATER, kind="other", number=None),
        entry(BY_THE_DAY, number=2_500),
        entry(PETS, rule="pet_limit", kind="no_rule", number=None),
        entry("Nowhere."),
        entry(FIFTY, rule="nothing"),
    )
    back = from_stored(json.loads(json.dumps(stored(made))))
    assert back == made
    assert back.answers == made.answers


def test_the_list_of_the_rules_names_each_once() -> None:
    """protects=the list a model is sent names each of the 34 with what it
    asks for;
    fails_when=a rule is not named, or its choices are not;
    no_claim=the text around the list is the third build's.
    """
    lines = rules_text().splitlines()
    assert [line.split(":")[0] for line in lines] == list(RULE_NAMES)
    assert "Choices: association, owner, shared." in rules_text()
