"""What a sentence says of silence (criterion 5 of
docs/specs/m4-8-architectural-request-agent.md): `silence_meaning` of
agents/silence.py, on sentences written out here.

No test here has a database, and none calls a model.
"""

import ast
from pathlib import Path

import pytest

from agents import silence
from agents.silence import silence_meaning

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
    no_claim=the list is not every way to say it. These rules only ever
    lower a meaning, and go further than the spec's own words.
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
    no_claim=a condition in other words, such as "once" or "when", is not
    seen.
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
    no_claim=the words are the ones written in the module, and no others.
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
    nothing, by the three words before the word of result;
    fails_when=one of them gives a meaning, and the note at the function no
    longer says what is so;
    no_claim=a person who reads the sentence sees what it says.
    """
    assert silence_meaning(sentence) == "other"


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
