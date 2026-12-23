"""What a sentence says of silence by its words alone: `meaning_by_words` of
agents/silence_words.py, on the sentences the one rule was tested on before
`agents/silence.py` became strict, each with the answer it had then (criterion 5
of docs/specs/m4-8-architectural-request-agent.md).

No test here has a database, and none calls a model.
"""

import ast
import time
from pathlib import Path

import pytest

from agents import silence_words
from agents.quoting import one_spaced, sentence_bounds
from agents.silence_words import meaning_by_words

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
    assert meaning_by_words(both) == means
    assert meaning_by_words(both.split(". ")[0] + ".") == means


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
        ("Silence for 45 days counts as consent.", "approved"),
        ("A request that gets no answer in 30 days is deemed rejected.", "denied"),
        ("After 60 days with no decision, it is treated\nas granted.", "approved"),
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
        # Only the sentence of the word of result is looked at.
        ("Silence is deemed denial. The Board may later approve it.", "denied"),
    ],
)
def test_what_a_sentence_says(sentence: str, means: str) -> None:
    """protects=a sentence that says what silence does is read as that,
    whatever word of result it holds, or none;
    fails_when=one of them is read as the other side or as `other`;
    no_claim=that a sentence is about silence at all is not looked at.
    """
    assert meaning_by_words(sentence) == means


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
    assert meaning_by_words(sentence) == "other"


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
    no_claim=the list is not every way to say it. These rules only ever
    lower a meaning, and go further than the spec's own words.
    """
    assert meaning_by_words(sentence) == "other"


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
    no_claim=a condition in other words, such as "once" or "when", is not
    seen.
    """
    assert meaning_by_words(sentence) == "other"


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
    no_claim=the words are the ones written in the module, and no others.
    """
    assert meaning_by_words(sentence) == "other"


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
    assert meaning_by_words(sentence) == "other"


@pytest.mark.parametrize(
    "sentence",
    [
        (
            "If the committee does not answer in 30 days, the request is deemed "
            "approved."
        ),
        "If no answer is given for 45 days, the request is approved.",
        "Until the Board answers, nothing is owed. Silence is deemed approval.",
        "Provided that it is complete, a request left open is deemed approved.",
        "Where approval is required, silence for 30 days is deemed approval.",
        "It is deemed approved as provided in this article.",
        "It is deemed approved with its conditions, if any.",
        "It is deemed approved. If work is not begun, the owner asks again.",
        "It is approved. If work is not begun, the owner asks again.",
        "It is deemed approved for all purposes.",
        "After that, a request that is still pending has the consent of the Board.",
    ],
)
def test_a_condition_that_comes_first_keeps_the_meaning(sentence: str) -> None:
    """protects=a true sentence keeps its meaning where its condition comes
    first, or in another sentence, or is none;
    fails_when=one of them is lowered to `other`;
    no_claim=nothing more.
    """
    assert meaning_by_words(sentence) == "approved"


@pytest.mark.parametrize(
    "sentence",
    [
        "A request the committee does not decide is deemed approved.",
        "A request left with no answer is deemed approved.",
    ],
)
def test_the_two_kinds_of_true_sentence_the_rule_loses(sentence: str) -> None:
    """protects=what the rule costs is written down: two true sentences say
    nothing, by the three words before the word of result;
    fails_when=one of them gives a meaning, and the note at the function no
    longer says what is so;
    no_claim=a person who reads the sentence sees what it says.
    """
    assert meaning_by_words(sentence) == "other"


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
    no_claim=an abbreviation written small, with a vowel in it, is not seen
    where a capital follows, as in "under art. IV only if".
    """
    text = one_spaced(sentence)
    every_end = sorted(sentence_bounds(text)[1])
    assert (
        silence_words._meaning(silence_words._Quotation(text, every_end))
        == first_part_says
    )
    assert meaning_by_words(sentence) == "other"


@pytest.mark.parametrize(
    ("sentence", "means"),
    [
        # A dot in doubt with nothing past it that takes the meaning back.
        ("A late request is deemed approved by Hale Inc. within 45 days.", "approved"),
        ("At 5 p.m. on the last day, an open request is deemed denied.", "denied"),
        ("If Dr. Hale does not answer, the request is deemed approved.", "approved"),
        ("A request sent to J. R. Hale and left open is deemed denied.", "denied"),
        # A dot that ends its sentence, with a condition in the next.
        ("It is deemed approved by the Board. If work stops, ask again.", "approved"),
        ("It is deemed approved in 45 days. Only the Board may add one.", "approved"),
        ("It is deemed denied under Rule 7.2. If work began, it stops.", "denied"),
        ("It is deemed approved for a fee of $25.00. If unpaid, ask.", "approved"),
        ("It is deemed approved in time. “Work” is building, if begun.", "approved"),
        # The next item of a list.
        ("It is deemed approved. (b) If work stops, ask again.", "approved"),
        ("It is deemed approved. 2. If work stops, ask again.", "approved"),
    ],
)
def test_a_plain_sentence_keeps_its_meaning_beside_a_dot(
    sentence: str, means: str
) -> None:
    """protects=a true sentence is not lost for a dot in it, nor for a
    condition in the sentence after it;
    fails_when=one of them is lowered to `other`;
    no_claim=a sentence that ends in what may be an abbreviation is lost
    where the next holds a condition.
    """
    assert meaning_by_words(sentence) == means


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
    assert meaning_by_words(sentence) == "other"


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
    fails_when=each word of result walks over all the words after it once
    more, which took more than ten seconds here;
    no_claim=the limit is hundreds of times what it takes, and is of the
    processor's time and not the clock's, so that a busy computer passes.
    """
    quotation = (words * 1_000)[:12_000]
    began = time.process_time()
    assert meaning_by_words(quotation) == means
    assert time.process_time() - began < 4


def test_a_sentence_ends_where_it_did_for_this_rule() -> None:
    """protects=what the rule answers is what it answered while it was the one
    rule: a dot it took for an abbreviation's is still one, though
    `agents/silence.py` has learned better since;
    fails_when=the ends of sentences are taken from that module;
    no_claim=the first two are true sentences that are lost.
    """
    for sentence in (
        "It is deemed approved by the ARC. If work stops, ask again.",
        "It is deemed approved by the HOA. If work stops, ask again.",
    ):
        assert meaning_by_words(sentence) == "other"
    unseen = "It is deemed approved under art. IV only if the owner asks."
    assert meaning_by_words(unseen) == "approved"


def test_the_rule_can_be_asked_by_any_module() -> None:
    """protects=a command can ask the rule: the module takes the sentence functions
    and the type of an answer, and nothing else;
    fails_when=it imports another module of this project or a package that
    is not Python's own;
    no_claim=it reads this file's imports and follows none.
    """
    tree = ast.parse(Path(silence_words.__file__).read_text())
    taken = {
        node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)
    } | {
        name.name
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for name in node.names
    }
    assert taken == {"re", "agents.quoting", "agents.silence"}
