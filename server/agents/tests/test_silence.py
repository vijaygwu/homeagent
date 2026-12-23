"""What a sentence says of silence (criterion 5 of
docs/specs/m4-8-architectural-request-agent.md): `silence_meaning` of
agents/silence.py, on sentences written out here.

No test here has a database, and none calls a model.
"""

import ast
import time
from pathlib import Path

import pytest

from agents import silence
from agents.quoting import one_spaced, sentence_bounds
from agents.silence import silence_meaning, silence_meaning_in

# The three wordings of section 7.2 of the made-up declarations, each with
# the sentence that follows it.
WORLD = (
    (
        "So that no request is left open, a request the committee fails to "
        "answer in time is treated as {means}. Work begun without approval may "
        "be ordered removed at the owner's cost."
    ),
    (
        "The parties agree that a request the committee fails to answer in time "
        "is treated as {means}. A request is complete when the committee has "
        "every plan and sample it asked for."
    ),
    (
        "Silence has a fixed meaning under this article: a request the "
        "committee fails to answer in time is treated as {means}. The owner may "
        "ask the Board to review the result."
    ),
)


@pytest.mark.parametrize("means", ["approved", "denied"])
@pytest.mark.parametrize("wording", WORLD)
def test_the_worlds_own_sentences_keep_their_meaning(wording: str, means: str) -> None:
    """protects=each wording of the made-up declarations is read as what it
    says, alone and with the sentence after it, though that one speaks of
    approval;
    fails_when=one of the six is read as the other side or as `other`;
    no_claim=these are made-up sentences, and no real association's.
    """
    both = wording.format(means=means)
    assert silence_meaning(both) == means
    assert silence_meaning(both.split(". ")[0] + ".") == means


@pytest.mark.parametrize(
    ("sentence", "means"),
    [
        (
            (
                "A request the committee fails to approve or deny within 30 days is "
                "deemed approved."
            ),
            "approved",
        ),
        (
            (
                "A request is deemed complete when received, and deemed approved "
                "after 30 days."
            ),
            "approved",
        ),
        ("A request not answered in time shall be considered denied.", "denied"),
        ("A request that gets no answer in 30 days is deemed rejected.", "denied"),
        # A "not" further away is not the word of result's.
        (
            "A request the committee does not answer in time shall be deemed approved.",
            "approved",
        ),
        (
            (
                "The committee shall not take longer than 30 days, and a later "
                "request shall be deemed approved."
            ),
            "approved",
        ),
        # No word of result: the whole quotation is looked at.
        ("If the committee does not respond, the request is approved.", "approved"),
        ("An unanswered request is denied.", "denied"),
    ],
)
def test_what_a_sentence_says(sentence: str, means: str) -> None:
    """protects=a sentence that says what silence does is read as that,
    whatever word of result it holds, or none;
    fails_when=one of them is read as the other side or as `other`;
    no_claim=that a sentence is about silence at all is not looked at.
    """
    assert silence_meaning(sentence) == means


@pytest.mark.parametrize(
    "sentence",
    [
        # The three of criterion 5.
        "A request that is late is not deemed approved.",
        "Failure to act shall not be deemed an approval.",
        "Approval shall not be implied by silence.",
        # Both sides, and neither.
        "A request not answered in time is deemed approved unless denied.",
        "A fence is deemed denied; a repainting is deemed approved.",
        "A request not answered in time is deemed withdrawn.",
        "Requests are considered each month.",
        "The committee answers within 30 days.",
        "",
        # "Not" beside the side's own word, and after it.
        "A late request is deemed complete but not approved.",
        "Approval is never given by silence.",
        # Words that only look like a side's.
        "A dense hedge is deemed of high density.",
        "Silence is deemed a non-approval.",
        "A late request is deemed unapproved.",
    ],
)
def test_a_doubt_says_nothing(sentence: str) -> None:
    """protects=nothing is said of what silence does where the words take it
    back, hold both sides or neither, or only begin as a side's do;
    fails_when=one of them is read as approved or as denied;
    no_claim=the sentence is still shown to a person.
    """
    assert silence_meaning(sentence) == "other"


@pytest.mark.parametrize(
    "sentence",
    [
        "Silence cannot be deemed an approval.",
        "Silence isn’t deemed approval.",
        "In no event shall failure to respond be deemed an approval.",
        "Silence shall not, by itself, be deemed approval.",
        "No request shall be deemed approved by silence.",
        "No request shall be approved by silence.",
        "The committee is deemed to have withheld consent.",
        "A change is considered made without approval.",
        "A request the committee fails to approve in time is void.",
    ],
)
def test_other_ways_to_say_not_say_nothing(sentence: str) -> None:
    """protects=a sentence that takes the meaning back in words the spec's
    three do not cover is not shown as an approval;
    fails_when=one of them is read as approved or as denied;
    no_claim=nothing more.
    """
    assert silence_meaning(sentence) == "other"


@pytest.mark.parametrize(
    "sentence",
    [
        "Silence is deemed approval only when the committee so states in writing.",
        "A request not answered in time is deemed approved in no case.",
        "A late request is deemed approved in no event.",
        "Silence is treated as approval under no circumstances.",
        "An unanswered request is deemed denied unless the Board extends the time.",
        "An unanswered request is deemed approved, except for an addition.",
        "An unanswered request is approved only if the manager confirms it.",
    ],
)
def test_a_side_that_is_bound_or_taken_back_later_says_nothing(sentence: str) -> None:
    """protects=a meaning that holds only at times, or never, is not shown
    as what silence does;
    fails_when=one of them is read as approved or as denied;
    no_claim=nothing more.
    """
    assert silence_meaning(sentence) == "other"


@pytest.mark.parametrize(
    "sentence",
    [
        "A late request is deemed incomplete and shall be resubmitted for approval.",
        "A late request is considered pending until the Board grants approval.",
        "A late request is deemed to require approval at a meeting.",
        "A late request is deemed to await the approval of the Board.",
        "A late request is deemed subject to the Board's approval.",
        "A late request is deemed pending approval.",
        # With no word of result.
        "A late request is sent on for approval.",
        "A late request is held pending the approval of the Board.",
    ],
)
def test_a_side_that_is_still_to_come_says_nothing(sentence: str) -> None:
    """protects=an approval that somebody has yet to give is not shown as
    what silence gives;
    fails_when=one of them is read as approved or as denied;
    no_claim=nothing more.
    """
    assert silence_meaning(sentence) == "other"


@pytest.mark.parametrize(
    "sentence",
    [
        (
            "If no answer comes, it shall be deemed approved, provided the owner "
            "has given a second written notice."
        ),
        "It is deemed approved if the owner gives a second notice.",
        "It is deemed approved, subject to the consent of the Board.",
        "It is deemed denied, unless the Board extends the time.",
        "It is approved, provided that the owner gives a second notice.",
        # The price of the rule: these are true, and say nothing.
        "A request is deemed approved if the committee does not answer.",
        "A request is deemed denied if the committee does not answer.",
    ],
)
def test_a_condition_that_comes_last_says_nothing(sentence: str) -> None:
    """protects=a meaning that hangs on something more than silence is not
    shown as what silence does;
    fails_when=one of them is read as approved or as denied;
    no_claim=a condition that is silence itself is lost with the others.
    """
    assert silence_meaning(sentence) == "other"


@pytest.mark.parametrize(
    "sentence",
    [
        (
            "If the committee does not answer in 30 days, the request is deemed "
            "approved."
        ),
        "It is deemed approved as provided in this article.",
        "It is deemed approved with its conditions, if any.",
        "It is deemed approved for all purposes.",
    ],
)
def test_a_condition_that_comes_first_keeps_the_meaning(sentence: str) -> None:
    """protects=a true sentence keeps its meaning where its condition comes
    first, or in another sentence, or is none;
    fails_when=one of them is lowered to `other`;
    no_claim=nothing more.
    """
    assert silence_meaning(sentence) == "approved"


@pytest.mark.parametrize(
    "sentence",
    [
        "A request the committee does not decide is deemed approved.",
        "A request left with no answer is deemed approved.",
    ],
)
def test_the_two_kinds_of_true_sentence_the_rule_loses(sentence: str) -> None:
    """protects=what the rule costs is written down: two true sentences say
    nothing, since each states its "no answer" with no time beside it;
    fails_when=one of them gives a meaning, and the note at the function no
    longer says what is so;
    no_claim=a person who reads the sentence sees what it says.
    """
    assert silence_meaning(sentence) == "other"


@pytest.mark.parametrize(
    ("sentence", "first_part_says"),
    [
        # Abbreviations.
        ("It is deemed approved by Hale Inc. only if the owner asks.", "approved"),
        ("It is deemed approved by Dr. Hale only if the owner asks.", "approved"),
        ("It is deemed approved for lots, etc. if the owner asks.", "approved"),
        ("It is deemed approved (see Sec. 4) only if the owner asks.", "approved"),
        ("It is deemed approved under sec. (b) only if the owner asks.", "approved"),
        ("It is approved by Hale Inc. if the owner asks.", "approved"),
        # Numbers.
        ("It is deemed denied under sec. 7.2 unless the Board meets.", "denied"),
        ("It is deemed approved under Rule No. 4 only if asked.", "approved"),
        ("It is deemed approved in approx. 30 days, if asked.", "approved"),
        ("It is deemed approved under Rule 7.2. only if asked.", "approved"),
        # Initials.
        ("It is deemed approved by J. Hale, provided he is asked.", "approved"),
        ("It is deemed denied by J. R. Hale unless he is asked.", "denied"),
        # Times of day.
        ("It is deemed approved at 5 p.m. if the owner asks.", "approved"),
        ("It is deemed approved at 9 a.m. Monday, unless the Board meets.", "approved"),
        # The other side past the dot, and a "no" before it.
        ("It is deemed approved by Hale Inc. or denied by the Board.", "approved"),
        (
            "In no event shall a request sent to Hale Inc. be deemed approved.",
            "approved",
        ),
    ],
)
def test_a_dot_that_may_not_end_the_sentence_hides_nothing(
    sentence: str, first_part_says: str
) -> None:
    """protects=a condition, the other side or a "no" is seen across the dot
    of an abbreviation, a number, an initial or a time of day;
    fails_when=one of them is read as if the sentence ended at that dot;
    no_claim=nothing more.
    """
    text = one_spaced(sentence)
    every_end = sorted(sentence_bounds(text)[1])
    assert silence._meaning(silence._Quotation(text, every_end)) == first_part_says
    assert silence_meaning(sentence) == "other"


@pytest.mark.parametrize(
    ("sentence", "means"),
    [
        # A dot in doubt with nothing past it that takes the meaning back.
        ("A late request is deemed approved by Hale Inc. within 45 days.", "approved"),
        ("At 5 p.m. on the last day, an open request is deemed denied.", "denied"),
        ("A request sent to J. R. Hale and left open is deemed denied.", "denied"),
        # A dot that ends its sentence, before one that is known.
        (
            (
                "It is deemed approved by the Board. Work begun without approval may "
                "be removed."
            ),
            "approved",
        ),
        (
            (
                "It is deemed denied under Rule 7.2. Work begun without approval may "
                "be removed."
            ),
            "denied",
        ),
    ],
)
def test_a_plain_sentence_keeps_its_meaning_beside_a_dot(
    sentence: str, means: str
) -> None:
    """protects=a true sentence is not lost for a dot in it, nor for one
    that ends it;
    fails_when=one of them is lowered to `other`;
    no_claim=a sentence that ends in what may be an abbreviation is lost
    whatever the next one says.
    """
    assert silence_meaning(sentence) == means


@pytest.mark.parametrize(
    "sentence",
    [
        "It is deemed approved by Hale Inc. If work stops, ask again.",
        "It is deemed approved at 5 p.m. If work stops, ask again.",
    ],
)
def test_what_a_dot_in_doubt_costs(sentence: str) -> None:
    """protects=what the rule costs is written down: a true sentence that
    ends in what may be an abbreviation, before one with a condition;
    fails_when=one of them gives a meaning, and the note at the function no
    longer says what is so;
    no_claim=a person who reads the sentence sees what it says.
    """
    assert silence_meaning(sentence) == "other"


@pytest.mark.parametrize(
    ("sentence", "means"),
    [
        (
            "If the Committee does not respond in 30 days, the request is deemed {}.",
            "approved",
        ),
        (
            (
                "If the Board fails to act within forty-five (45) days after receipt "
                "of the application, the application shall be deemed {}."
            ),
            "denied",
        ),
        (
            "If the Board has not acted on it in 30 days, it will be considered {}.",
            "approved",
        ),
        ("If the request is not answered within 30 days, it is {}.", "denied"),
        ("Should the Board fail to decide in time, the plan will be {}.", "approved"),
        ("If the Committee never answers, the request is deemed {}.", "denied"),
        (
            (
                "If the Committee neither approves nor denies a request in 45 days, "
                "the request is deemed {}."
            ),
            "approved",
        ),
        (
            "In the event that neither the ARC nor the Board acts, it is deemed {}.",
            "denied",
        ),
        ("An application left unanswered for 30 days is deemed {}.", "approved"),
        ("Under this Article, a request still pending after 45 days is {}.", "denied"),
        (
            (
                "The Board must answer within 30 days, and a request not answered in "
                "time is deemed {}."
            ),
            "approved",
        ),
        ("Each owner agrees that an undecided request is deemed {}.", "denied"),
        # In a noun, and with the result said of the body.
        ("Silence of the Committee is deemed {noun}.", "approved"),
        ("The Committee's silence shall constitute {noun}.", "denied"),
        (
            "Failure of the Committee to respond in 30 days shall be deemed {noun}.",
            "approved",
        ),
        (
            "The Board's failure to act on a request in time counts as a {noun}.",
            "denied",
        ),
        (
            "If the Board does not respond, it shall be deemed to have {} the request.",
            "approved",
        ),
        (
            "If the Board does not respond, it shall be deemed to have {} the request.",
            "denied",
        ),
        (
            (
                "If the Committee fails to respond within 30 days, approval shall be "
                "deemed to have been given."
            ),
            "approved",
        ),
    ],
)
def test_a_plain_sentence_is_read(sentence: str, means: str) -> None:
    """protects=the common plain wordings, nobody answers in time and one
    side comes of it, are read, alone and as a quotation of their section;
    fails_when=one of them is lowered to `other`, or read as the other side;
    no_claim=a plain wording that is not made of the module's parts is lost.
    """
    noun = {"approved": "approval", "denied": "denial"}[means]
    said = sentence.format(means, noun=noun)
    assert silence_meaning(said) == means
    known = (
        "The owner may ask the Board to review the result. "
        f"{said} Work begun without approval may be removed."
    )
    assert silence_meaning_in(said, known) == means
    # A sentence that is not known says nothing of silence, and is not let stand.
    for section in (f"Plans go to the Board. {said}", f"{said} The owner is told."):
        assert silence_meaning_in(said, section) == "other"


@pytest.mark.parametrize(
    "sentence",
    [
        # The first finding of the review of the lists of words.
        "Failure of the Committee to respond shall not be construed as {noun}.",
        "Silence shall not, under any circumstances, constitute {noun}.",
        # The third: this "neither" is the sentence's own.
        (
            "Each owner agrees that neither the silence of the Committee nor its "
            "delay shall be deemed {noun}."
        ),
        # The fourth.
        "No fence or wall shall be deemed {} because the Committee is silent.",
        "Nothing herein shall be deemed {noun}.",
        "Nothing in this Article deems silence {noun}.",
        # In words that no list held.
        "Silence is hardly deemed {noun}.",
        "Silence is far from being deemed {noun}.",
        "Silence of the Committee is seldom deemed {noun}.",
        "It is false that silence is deemed {noun}.",
        "It would be wrong to say that a late request is deemed {}.",
        "An owner may think that a late request is deemed {}.",
        "The Board refuses to have silence deemed {noun}.",
        "Silence may be deemed {noun}.",
        "A request not answered in time used to be deemed {}.",
        "Is a request not answered in time deemed {}?",
        # The silence of an owner.
        "If the owner does not respond, the request is deemed {}.",
        "Failure of an owner to respond is deemed {noun}.",
        # Never, in the words that were listed one by one.
        "Neither the silence of the Committee nor its delay shall be deemed {noun}.",
        "Neither silence nor a late answer is deemed {noun}.",
        "Neither a late answer nor the lack of one is treated as {noun}.",
        "The Board decides that. Neither the lapse of time is deemed {noun}.",
        "The Board decides, nor should a late request be long deemed {}.",
        "Nor would a late request then be long deemed {}.",
        "Nor could a late request be so late deemed {}.",
        "Nor has a request that is late been deemed {}.",
        "Never had a request that is late been deemed {}.",
        "In no instance is a late request deemed {}.",
        "In no manner is a late request deemed {}.",
        "In no case shall it be deemed {}.",
        "In no case is it a permit; a thing deemed {}.",
        "No request shall be deemed {}.",
        "It is deemed {} in no case.",
        "It is deemed {} in no instance.",
        "It is deemed {} in no way.",
    ],
)
@pytest.mark.parametrize(
    ("side", "noun"), [("approved", "an approval"), ("denied", "a denial")]
)
def test_a_negation_says_nothing_wherever_it_stands(
    sentence: str, side: str, noun: str
) -> None:
    """protects=nobody is told that silence approves, or denies, by a
    sentence that says it does not, whatever the word is and wherever it
    stands;
    fails_when=one of them is read as approved or as denied;
    no_claim=nothing more.
    """
    assert silence_meaning(sentence.format(side, noun=noun)) == "other"


@pytest.mark.parametrize(
    "limit",
    [
        "so long as the plan is complete",
        "as long as the plan is complete",
        "to the extent the plan is complete",
        "when the owner asks again",
        "once the owner asks again",
        "until the Board meets",
        "but not for a structure over six feet",
        "but only for a fence",
        "if the owner asks again",
        "only if the owner asks again",
        "unless the Board meets",
        "provided the plan is complete",
        "providing the plan is complete",
        "subject to Rule 7",
        "except for a fence",
        "excluding a fence",
        "save for a fence",
        "other than a fence",
        "on condition that the owner asks again",
        "assuming that the plan is complete",
        "in case the owner asks again",
        "after a second notice",
        "upon a second notice",
        "while the Board is away",
        "for a fence under six feet",
        "in part",
        "for 30 days",
        "pending the next meeting",
        "at the Board's choice",
        "or withdrawn",
        "and the owner must then ask the Board",
    ],
)
@pytest.mark.parametrize("means", ["approved", "denied"])
def test_whatever_follows_the_side_and_is_not_known_says_nothing(
    limit: str, means: str
) -> None:
    """protects=a meaning with a condition, an exception or a limit after it
    is not shown as what silence does, whatever word it begins with, with a
    comma before it or none, after a dot in doubt too, and as a sentence;
    fails_when=one of them is read as approved or as denied;
    no_claim=nothing more.
    """
    said = f"A request not answered in time is deemed {means}"
    assert silence_meaning(f"{said}.") == means
    assert silence_meaning(f"{said} {limit}.") == "other"
    assert silence_meaning(f"{said}, {limit}.") == "other"
    assert silence_meaning(f"{said} by Hale Inc. {limit}.") == "other"
    assert silence_meaning(f"{said} ({limit}).") == "other"


@pytest.mark.parametrize(
    "sentence",
    [
        # The sixth finding: this gives the opposite of a denial.
        (
            "If the Committee does not respond, it shall be deemed to have waived its "
            "right to disapprove."
        ),
        "If the Committee does not respond, its right to deny the request is waived.",
        "Silence is deemed a waiver of approval.",
        "Silence is deemed a waiver of the right to refuse.",
        "If the Committee does not respond, no approval is needed.",
        "If the Committee does not respond, the need for approval is deemed met.",
        "If the Committee does not respond, a refusal is deemed withdrawn.",
    ],
)
def test_what_becomes_of_a_right_is_no_side(sentence: str) -> None:
    """protects=a sentence that names a side only to say what becomes of it
    is not read as that side;
    fails_when=one of them is read as approved or as denied;
    no_claim=the first says that the request may go on, and is lost.
    """
    assert silence_meaning(sentence) == "other"


@pytest.mark.parametrize(
    "sentence",
    [
        "If the Board does not respond in 30 days, the request is deemed approved.",
        "Failure of the Committee to respond in time shall be deemed a denial.",
        "Under this Article, a request still pending after 45 days is denied.",
    ],
)
def test_one_word_that_is_not_known_is_enough_at_any_place(sentence: str) -> None:
    """protects=the rule needs no list of the words that take a side back:
    one of them at any place of a plain sentence makes it say nothing;
    fails_when=a place of the sentence is not looked at;
    no_claim=nothing more.
    """
    assert silence_meaning(sentence) != "other"
    words = sentence.removesuffix(".").split()
    for word in ("not", "never", "hardly", "if", "once", "until", "but", "waived"):
        for place in range(len(words) + 1):
            said = " ".join([*words[:place], word, *words[place:]])
            assert silence_meaning(f"{said}.") == "other", said


PLAIN = "A request not answered in time is deemed approved."


@pytest.mark.parametrize(
    "beside",
    [
        # The fifth finding.
        "In no event shall a request for a fence be deemed approved.",
        "This applies only if the owner asks again.",
        # What speaks of approval, denial or silence and does not say the same.
        "A request not answered in time is deemed denied.",
        "A fence always needs the approval of the Board.",
        "Silence is no answer.",
        "The rule does not apply to a fence.",
        "The Board may still refuse a fence.",
        "A fence is excepted.",
        # What begins as a limit on the sentence before it.
        "Provided, however, that the owner has given a second notice.",
        "Providing that the Board has met.",
        "However, the Board may ask for more.",
        "Unless the Board meets, it stands.",
        "Except for fences.",
        "Subject to Rule 7, work may begin.",
        "Notwithstanding this, a fence is put to the Board.",
        "But a fence is put to the Board.",
        "Otherwise the owner asks again.",
        "Such a request must be complete.",
        "It must be complete.",
        "Nothing here is said of a fence.",
        "Only if the owner asks again.",
        "Only when the Board has met.",
        "Only where the Board has met.",
        "Only after a second notice.",
        "Only upon a second notice.",
        "Only once the Board has met.",
        "Only with a second notice.",
        "(b) Unless the Board meets.",
    ],
)
def test_the_rest_of_the_section_can_take_a_side_back(beside: str) -> None:
    """protects=a plain sentence is not shown as what silence does where a
    sentence beside it limits it or says something else of approval, though
    only the plain one is quoted;
    fails_when=the section is read no further than the sentence;
    no_claim=a limit that speaks of none of these and begins as any other
    sentence does, such as "the owner must first ask again", is not seen.
    """
    section = f"Plans go to the Board. {PLAIN} {beside} The Board meets monthly."
    assert silence_meaning(PLAIN) == "approved"
    assert silence_meaning(f"{PLAIN} {beside}") == "other"
    assert silence_meaning_in(PLAIN, section) == "other"


@pytest.mark.parametrize(
    "beside",
    [
        "Work begun without approval may be ordered removed at the owner's cost.",
        "The owner may ask the Board to review the result.",
        "An approval lapses if work has not begun within 120 days.",
    ],
)
def test_a_harmless_sentence_beside_it_changes_nothing(beside: str) -> None:
    """protects=a true meaning is not lost to a sentence of the section that
    is on the module's short list;
    fails_when=one of them lowers it to `other`;
    no_claim=any other harmless sentence does lower it.
    """
    assert silence_meaning_in(PLAIN, f"{PLAIN} {beside}") == "approved"
    assert silence_meaning_in(PLAIN, f"{beside} {PLAIN}") == "approved"


def test_a_duty_to_answer_may_stand_before_the_result_alone() -> None:
    """protects=nobody is told that silence approves where the body still has to
    decide after it;
    fails_when=its duty is let stand after the result, or is lost before it;
    no_claim=the duty is often only said late, and the sentence is then lost.
    """
    duty = "The Board shall respond within 45 days."
    assert silence_meaning_in(PLAIN, f"{duty} {PLAIN}") == "approved"
    assert silence_meaning_in(PLAIN, f"{PLAIN} {duty}") == "other"


@pytest.mark.parametrize(
    ("quotation", "body", "alone"),
    [
        (
            "An open request is deemed approved by Hale Inc.",
            "An open request is deemed approved by Hale Inc. only if the owner asks.",
            "approved",
        ),
        # Without its last mark, and with another sentence on each side.
        (
            "An open request is deemed denied by J. R. Hale at 5 p.m",
            (
                "Plans go to the Board. An open request is deemed denied by J. R. Hale "
                "at 5 p.m. unless the Board meets. It meets each month."
            ),
            "denied",
        ),
        # The beginning is left out.
        (
            "Hale and left open be deemed approved.",
            (
                "In no event shall a request sent to J. Hale and left open be deemed "
                "approved."
            ),
            "other",
        ),
        # It stands twice, once with a condition.
        (
            "An open request is deemed approved by Hale Inc.",
            (
                "An open request is deemed approved by Hale Inc. The Board is told. "
                "An open request is deemed approved by Hale Inc. only if asked."
            ),
            "approved",
        ),
        # It does not say itself that nobody answered.
        ("It is deemed approved.", "It is deemed approved.", "approved"),
        ("After 45 days it is approved.", "After 45 days it is approved.", "approved"),
        ("A late request is denied.", "A late request is denied.", "denied"),
        # It does not stand in the section, or not as a whole sentence.
        (PLAIN, "A request not answered in time is deemed denied.", "approved"),
        (PLAIN, "Plans go to the Board.", "approved"),
        (PLAIN, "", "approved"),
        ("", PLAIN, "other"),
        # What it does not say alone, the section does not add.
        ("The Board meets.", f"The Board meets. {PLAIN}", "other"),
    ],
)
def test_a_quotation_is_held_to_its_section(
    quotation: str, body: str, alone: str
) -> None:
    """protects=nobody is told that silence approves, or denies, on a
    quotation that is cut at an abbreviation, that says nothing of silence,
    or that is from nowhere;
    fails_when=one of them is read by its own words alone;
    no_claim=nothing more.
    """
    assert silence_meaning(quotation) == alone
    assert silence_meaning_in(quotation, body) == "other"


@pytest.mark.parametrize(
    "sentence",
    [
        # Their first part is no part that is known.
        (
            "In no case may the Committee delay its answer; a request left open for "
            "30 days is deemed approved."
        ),
        "Nor is the owner to wait; if 30 days pass, it is deemed approved.",
        (
            "In no event may the review exceed 45 days; otherwise the request is "
            "deemed approved."
        ),
        (
            "In no event may the review exceed 45 days; thereafter the request is "
            "deemed approved."
        ),
        (
            "In no event shall the review take more than 45 days, and a request not "
            "answered by then is deemed approved."
        ),
        (
            "Neither the Committee nor the Board may extend the time, and a request "
            "not answered is deemed approved."
        ),
        # Their last part is none.
        (
            "It is deemed approved, but this in no way relieves the owner of a city "
            "permit."
        ),
        "It is deemed approved in the app. If work stops, ask again.",
        "It is deemed approved under the Plan. If work stops, ask again.",
        # Their end is in doubt, before a word with a capital.
        "Is it exempt? No. After 45 days it is deemed approved.",
        "A late request is deemed approved by Hale Inc. The Board is told.",
        # The same thing in other words.
        "A request is deemed approved when the committee does not answer.",
    ],
)
def test_the_true_sentences_that_the_rule_loses(sentence: str) -> None:
    """protects=what the rule costs is written down: true sentences that
    are not made of the module's parts say nothing;
    fails_when=one of them gives a meaning, and this list no longer says
    what is so;
    no_claim=these are no aim, and not all. A person reads the sentence.
    """
    assert silence_meaning(sentence) == "other"


@pytest.mark.parametrize("word", ["ARC", "ACC", "DRC", "ARB", "HOA"])
def test_a_body_in_capitals_ends_its_sentence(word: str) -> None:
    """protects=a clear rule keeps its meaning where its sentence ends in
    the short name of a body, and a condition is still seen where the
    sentence plainly goes on after it;
    fails_when=one of the names is taken for an abbreviation before a
    capital, or for an end before a small letter;
    no_claim=another short word with a capital is taken for one.
    """
    ended = (
        f"It is deemed approved by the {word}. "
        "Work begun without approval may be removed."
    )
    assert silence_meaning(ended) == "approved"
    goes_on = f"It is deemed approved by the {word}. only if asked."
    assert silence_meaning(goes_on) == "other"


@pytest.mark.parametrize("word", ["Art", "Sec", "Rule No", "approx", "Inc", "J", "St"])
def test_a_condition_after_an_abbreviation_and_a_capital_is_seen(word: str) -> None:
    """protects=a condition is seen past an abbreviation though a capital
    follows it;
    fails_when=the abbreviation is taken for the end of the sentence;
    no_claim=nothing more.
    """
    sentence = f"It is deemed approved under {word}. IV as the Board may allow."
    assert silence_meaning(sentence) == "other"


@pytest.mark.parametrize(
    "text",
    [
        "a request the committee fails to answer " * 300,
        "if the committee does not respond " * 350,
        "It is deemed approved" + " by Hale Inc." * 900,
        "It is deemed approved" + " within 30 days" * 25 + " if asked.",
        "after 30 days " * 25 + "it is deemed approved if asked.",
        "If no response" + " by the board or the board" * 14 + " it is approved.",
        ("It is deemed approved" + " within 30 days" * 24 + " if asked. ") * 32,
        ("no decision by the board within the review period " * 7 + "ends. ") * 34,
        "deemed " * 1_700,
        "A. " * 4_000,
        " " * 12_000,
    ],
)
def test_no_text_is_slow_to_read(text: str) -> None:
    """protects=a section of 12,000 characters that is nearly plain again
    and again holds up nobody, alone or with a quotation held to it;
    fails_when=a part of the pattern is tried in ways that multiply;
    no_claim=these are the shapes that were thought of. The limit is far
    more than any takes, and is of the processor's time.
    """
    began = time.process_time()
    assert silence_meaning(text) == "other"
    assert silence_meaning_in(PLAIN, f"{PLAIN} {text}") in {"approved", "other"}
    assert time.process_time() - began < 4


@pytest.mark.parametrize(
    ("words", "means"),
    [
        ("deemed approved ", "approved"),
        ("treated as granted ", "approved"),
        ("deemed, approved, ", "approved"),
        ("deemed approved or denied ", "other"),
        ("deemed approved by Hale Inc. ", "approved"),
    ],
)
def test_a_long_quotation_is_read_in_little_time(words: str, means: str) -> None:
    """protects=a section of 12,000 characters that says a word of result and
    a side again and again is read in a small part of a second, so that one
    document holds up nobody;
    fails_when=the text is walked over once more for each of its words,
    which took more than ten seconds here;
    no_claim=the limit is hundreds of times what it takes, and is of the
    processor's time and not the clock's, so that a busy computer passes.
    """
    quotation = (words * 1_000)[:12_000]
    began = time.process_time()
    assert silence_meaning(quotation) == means
    assert time.process_time() - began < 4


def test_the_rule_can_be_asked_by_any_module() -> None:
    """protects=the onboarding agent can ask the same rule, and so can a
    command: the module takes the sentence functions and nothing else;
    fails_when=it imports another module of this project or a package that
    is not Python's own;
    no_claim=it reads this file's imports and follows none.
    """
    tree = ast.parse(Path(silence.__file__).read_text())
    taken = {
        node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)
    } | {
        name.name
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for name in node.names
    }
    assert taken == {"re", "typing", "agents.quoting"}
