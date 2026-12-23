"""Silence worded as "approval shall not be required": `approval_not_needed` of
agents/silence_words.py, a step after the looser rule
(docs/specs/m4-8-architectural-request-agent.md, "Approval that is not needed").
And `speaks_of_need`, the step that takes back an approval that is only said to
be required. Every sentence is made up. No test has a database or calls a model.
"""

import sys

import pytest

from agents import silence_held
from agents.quoting import sentences_of
from agents.silence import silence_meaning_in
from agents.silence_held import HeldMeaning, held_meaning
from agents.silence_words import (
    approval_not_needed,
    meaning_by_words,
    speaks_of_need,
)
from agents.tests import test_silence, test_silence_parts, test_silence_words
from agents.tests.test_silence_review import SAYS_A_SIDE, SAYS_NOTHING

NOTHING = HeldMeaning("other", False)
LATE = "If the Committee does not act within 30 days"
PLAIN = "A request not answered in time is deemed approved."


@pytest.mark.parametrize(
    "sentence",
    [
        (
            "If the Committee does not act on a request within 30 days, approval shall "
            "not be required."
        ),
        (
            "In the event that the Board, or its designated committee, fails to approve "
            "or disapprove the plans within forty-five (45) days after they have been "
            "submitted to it, approval will not be required and this section shall be "
            "deemed to have been met."
        ),
        (
            "Should the Architectural Review Committee fail to decide a request in time, "
            "no approval is needed."
        ),
        (
            "Where no decision is given within sixty days after receipt of the plans, no "
            "further approval shall be necessary."
        ),
        (
            "When a request is not approved or denied by the Committee within 6 weeks, "
            "then the approval of the Committee is no longer needed."
        ),
        (
            "Approval shall not be required if the Association has not answered the "
            "owner's request within 30 days."
        ),
        f"{LATE} after the Committee receives the request, no approval is needed.",
        f"{LATE} after submission of the plans, approval shall not be required.",
        f"{LATE} after the application is filed with it, approval is not required.",
        (
            "(b) If no answer is given by the Board within 30 days, written approval is "
            "not required"
        ),
    ],
)
def test_nobody_decided_and_no_approval_is_needed(sentence: str) -> None:
    """protects=the family is borne as an approval where the sentence says that
    nobody decided in time, always unconfirmed, and never as a denial;
    fails_when=one is lost, confirmed or read as a denial;
    no_claim=a true sentence in other words stays `other`. `meaning_by_words`
    bears none of these: the step is its own.
    """
    assert meaning_by_words(sentence) == "other"
    assert approval_not_needed(sentence)
    assert held_meaning("approved", sentence, sentence) == HeldMeaning("approved", True)
    assert held_meaning("denied", sentence, sentence) == NOTHING


@pytest.mark.parametrize(
    "sentence",
    [
        # Nothing on silence.
        "Approval is not required for work inside a home.",
        "Approval shall not be required.",
        "No approval is needed to replant a flower bed within 30 days.",
        "If the work is inside a home, approval is not required.",
        # Taken back, or bound.
        "Approval shall not be required unless the Committee so states.",
        f"{LATE}, approval shall not be required unless the change is seen.",
        f"{LATE}, approval shall not be required, except for a roof.",
        f"{LATE}, approval shall not be required if the owner asks again.",
        f"{LATE}, approval shall not be required for work inside a home.",
        f"{LATE}, approval shall not be required until the next meeting.",
        f"{LATE} and the owner asks again, approval shall not be required.",
        f"{LATE} after a second request, approval shall not be required.",
        f"Only {LATE.lower()}, approval shall not be required.",
        f"{LATE}, approval shall not be required and the request is denied.",
        f"{LATE}, approval shall not be required and this section is not met.",
        # The other way round.
        f"{LATE}, a denial shall not be required.",
        "If the Committee acts within 30 days, approval shall not be required.",
        # Somebody else is silent, or approves.
        "If the owner does not act within 30 days, approval shall not be required.",
        "If no neighbor answers within 30 days, approval shall not be required.",
        (
            "If no answer is received by the Committee within 30 days, approval shall "
            "not be required."
        ),
        (
            "If no decision is made by the owner within 30 days, approval shall not be "
            "required."
        ),
        f"{LATE}, City approval shall not be required.",
        # A denial is no approval either, and no time is named.
        (
            "If the Committee does not approve a request within 30 days, approval shall "
            "not be required."
        ),
        "If the Committee does not act, approval shall not be required.",
        # The time runs from the work.
        f"{LATE} after the change is made, approval shall not be required.",
        f"{LATE} after the work is begun, approval shall not be required.",
        f"{LATE} after construction is completed, approval shall not be required.",
        f"{LATE} after the installation is finished, approval is not required.",
        # It runs from something else than the request coming in.
        f"{LATE} after the owner receives it, approval shall not be required.",
        f"{LATE} after it is made, approval shall not be required.",
        f"{LATE} after the request is made, approval shall not be required.",
        f"{LATE} after it is received, approval shall not be required.",
        f"{LATE} after the request is received by the owner, no approval is needed.",
        f"{LATE} after the request is submitted by the Committee, no approval is needed.",
        f"{LATE} after receipt of it, approval shall not be required.",
        f"{LATE} after the Board receives the request, no approval is needed.",
        # Another body's approval.
        f"{LATE}, no approval of the Board is required.",
        f"{LATE}, no approval by the Design Review Committee is needed.",
        (
            "If no decision is given by the Board within 30 days, no approval of the "
            "Committee is needed."
        ),
        # Two sentences.
        "The Committee has 30 days. If it does not act, approval is not required.",
        f"{LATE}, approval shall not be required. This holds for fences alone.",
    ],
)
def test_a_neighbour_of_the_family_has_no_meaning(sentence: str) -> None:
    """protects=a sentence that frees some work of approval, one with a
    condition, and one that does not say that who decides was silent in time say
    nothing of silence;
    fails_when=one of them has a meaning;
    no_claim=a true one among them is lost, for a person to read.
    """
    assert not approval_not_needed(sentence)
    for said in ("approved", "denied"):
        assert held_meaning(said, sentence, sentence) == NOTHING


@pytest.mark.parametrize(
    "sentence",
    [
        f"{LATE}, approval shall be required.",
        f"{LATE}, approval of the City shall not be required.",
        f"{LATE}, approval by the Board shall not be required.",
        "Approval of the Committee is not required for work inside a home.",
    ],
)
def test_the_step_bears_no_more_of_what_the_words_misread(sentence: str) -> None:
    """protects=sentences the looser rule reads as an approval, though
    none says so, are not borne by the new step, and keep the answer they had;
    fails_when=the step bears one, or the looser rule answers anew;
    no_claim=that answer is a known limit of the spec, and no true reading.
    """
    assert meaning_by_words(sentence) == "approved"
    assert not approval_not_needed(sentence)


def test_what_stands_beside_the_sentence_still_counts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=a meaning of this family is held to its section as any other: one
    against what the section plainly says is `other`;
    fails_when=it stands;
    no_claim=a limit in another sentence leaves it unconfirmed, as before. The
    strict rule is stood in for.
    """
    sentence = f"{LATE}, approval shall not be required"
    monthly = f"{sentence}. The Committee meets on Mondays."
    assert held_meaning("approved", sentence, monthly) == HeldMeaning("approved", True)
    monkeypatch.setattr(silence_held, "silence_meaning", lambda _: "denied")
    assert held_meaning("approved", sentence, monthly) == NOTHING


def test_the_step_is_asked_only_where_the_words_bear_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=every sentence `meaning_by_words` bears keeps its answer, and
    the strict rule confirms none of this family;
    fails_when=the step is asked of a sentence that has a side, or a meaning it
    bears is confirmed;
    no_claim=both rules are stood in for.
    """
    asked: list[str] = []

    def bears(text: str) -> bool:
        asked.append(text)
        return True

    monkeypatch.setattr(silence_held, "approval_not_needed", bears)
    approves = "A request not answered in time is deemed approved."
    denies = "A request not answered in time is deemed denied."
    assert held_meaning("approved", approves, approves) == HeldMeaning(
        "approved", False
    )
    assert held_meaning("approved", denies, denies) == NOTHING
    assert asked == []
    monkeypatch.setattr(silence_held, "silence_meaning_in", lambda *_: "approved")
    free = f"{LATE}, approval shall not be required."
    assert held_meaning("approved", free, free) == HeldMeaning("approved", True)
    assert asked == [free]


# --- An approval that is only said to be needed --------------------------------------

NEED_WORDS = (
    *("require", "requires", "required", "requiring", "requirement"),
    *("requirements", "need", "needs", "needed", "necessary", "unnecessary"),
    *("prerequisite", "pre-requisite", "pre\u2010requisite", "pre\u2011requisite"),
    *("mandatory", "mandate", "mandates", "mandated", "mandating", "compulsory"),
    *("obtain", "obtains", "obtained", "obtaining"),
    *("seek", "seeks", "seeking", "sought"),
)


@pytest.mark.parametrize(
    "sentence",
    [
        "Approval of the Committee is not required for work inside a home.",
        f"{LATE}, approval shall be required.",
        "Approval of the Committee must first be obtained.",
        f"{LATE}, approval of the City shall not be required.",
        f"{LATE}, approval by the Board shall not be required.",
        # The words can stand in another sentence than the approval.
        "Approval is given in writing. A sample is needed.",
        "Consent is NECESSARY, whoever asks.",
        "Owners seek approval before work begins.",
        "Obtaining approval is the owner's duty.",
        # A true reading that is lost.
        "If nobody answers, approval is given and no hearing is required.",
        (
            "If the Committee fails to respond within 30 days after receipt of all "
            "required documents, the application is approved."
        ),
        *(f"Approval, as to {word}, is given by the Board." for word in NEED_WORDS),
    ],
)
def test_an_approval_that_is_said_to_be_needed_has_no_meaning(sentence: str) -> None:
    """protects=a sentence that says that approval is or is not required for
    something is not shown as an approval by silence, marked or not;
    fails_when=the step is not asked, or a word leaves its list;
    no_claim=the two true ones are lost, for a person to read. The looser rule
    still calls each an approval, which is why the step is there.
    """
    assert meaning_by_words(sentence) == "approved"
    assert speaks_of_need(sentence)
    for said in ("approved", "denied"):
        assert held_meaning(said, sentence, sentence) == NOTHING
        # Nor beside a sentence that the strict rule reads as an approval.
        for section in (f"{sentence} {PLAIN}", f"{PLAIN} {sentence}"):
            assert held_meaning(said, sentence, section) == NOTHING


@pytest.mark.parametrize(
    "sentence",
    [
        (
            "If the Committee does not respond within the required time, the request "
            "is approved."
        ),
        (
            "If the Committee does not respond within 30 days, approval is presumed to "
            "have been obtained."
        ),
    ],
)
def test_what_the_strict_rule_reads_stays_confirmed(sentence: str) -> None:
    """protects=the step is of the looser rule alone: an approval that the strict
    rule reads keeps its meaning, confirmed, beside a word such as "required";
    fails_when=the step withholds without asking the strict rule, or asks it of
    the quotation without its section;
    no_claim=what the strict rule reads is agents/tests/test_silence.py's.
    """
    assert meaning_by_words(sentence) == "approved"
    assert speaks_of_need(sentence)
    assert silence_meaning_in(sentence, sentence) == "approved"
    assert held_meaning("approved", sentence, sentence) == HeldMeaning(
        "approved", False
    )
    assert held_meaning("denied", sentence, sentence) == NOTHING
    # The section limits it, so the strict rule cannot tell.
    limited = f"{sentence} This applies only if the owner asks again."
    assert silence_meaning_in(sentence, limited) == "other"
    assert held_meaning("approved", sentence, limited) == NOTHING


def test_beside_a_word_of_need_only_two_rules_let_an_approval_stand() -> None:
    """protects=no wrong meaning comes back by what the strict rule reads: over the
    sentences of the silence tests, each in its text, an approval with a word of
    need and no word of result stands only where the strict rule confirms it, or
    unconfirmed where `approval_not_needed` bears it, and none of the texts that say
    nothing is confirmed;
    fails_when=anything else lets one stand, or the strict rule's stands marked;
    no_claim=a word of result keeps a sentence from the step, as before.
    """
    pairs = {(text, text) for text in _sentences_of_the_silence_tests()}
    pairs |= {(part, text) for text in SAYS_NOTHING for part in sentences_of(text)}
    stood = set()
    for quotation, text in pairs:
        held = held_meaning("approved", quotation, text)
        if held.means == "other" or not speaks_of_need(quotation):
            continue
        stood.add(held.unconfirmed)
        if held.unconfirmed:
            assert approval_not_needed(quotation), quotation
        else:
            assert silence_meaning_in(quotation, text) == "approved", quotation
            assert text not in SAYS_NOTHING, text
    assert stood == {True, False}


@pytest.mark.parametrize(
    "sentence",
    [
        (
            "If the committee does not act on a request within 30 days, approval by "
            "the committee shall not be required."
        ),
        (
            "If the Board does not act on the request in time, the approval of the "
            "Board will not then be needed."
        ),
    ],
)
def test_approval_that_is_not_needed_survives_the_step(sentence: str) -> None:
    """protects=a sentence that the words bear and that says that nobody decided and
    that approval is then not needed keeps its meaning, unconfirmed;
    fails_when=the step withholds before `approval_not_needed` is asked;
    no_claim=in most of the family the words bear nothing, which the first test
    of this file holds.
    """
    assert meaning_by_words(sentence) == "approved"
    assert speaks_of_need(sentence)
    assert held_meaning("approved", sentence, sentence) == HeldMeaning("approved", True)
    assert held_meaning("denied", sentence, sentence) == NOTHING


@pytest.mark.parametrize(
    ("sentence", "means"),
    [
        (
            (
                "A request not answered in 30 days is deemed approved, and work may "
                "begin as required by section 4."
            ),
            "approved",
        ),
        ("An open request is treated\nas approved. A sample is needed.", "approved"),
        # The step is of approval alone.
        ("If nobody answers, the request is denied and a new one is needed.", "denied"),
        # No whole word of the list.
        ("If nobody answers, he who besought it has the Board's consent.", "approved"),
        (
            "If nobody answers, the needy owner has the consent of the Board.",
            "approved",
        ),
    ],
)
def test_the_step_leaves_a_word_of_result_and_a_denial(
    sentence: str, means: str
) -> None:
    """protects=a meaning said after a word of result, and a denial, are kept beside
    a word such as "required";
    fails_when=the step does not look for a word of result, or is asked of a
    denial, or takes a part of a word;
    no_claim=a denial is read as loosely as before: "A denial must be in writing".
    """
    assert held_meaning(means, sentence, sentence).means == means


def _texts(value: object) -> set[str]:
    """Every text in a value, however deep it stands."""
    if isinstance(value, str):
        return {value}
    if isinstance(value, dict):
        return set().union(*map(_texts, value.values()))
    if isinstance(value, tuple | list | set | frozenset):
        return set().union(*map(_texts, value))
    return set()


def _sentences_of_the_silence_tests() -> set[str]:
    """What the silence tests are run on, those of this file among them: their
    lists, and the values their tests are given."""
    found = _texts([SAYS_NOTHING, SAYS_A_SIDE])
    own = sys.modules[__name__]
    for module in (test_silence, test_silence_parts, test_silence_words, own):
        for name, value in vars(module).items():
            if name.isupper():
                found |= _texts(value)
            for mark in getattr(value, "pytestmark", ()):
                if mark.name == "parametrize":
                    found |= _texts(mark.args[1])
    whole = {text for text in found if " " in text}
    filled = {
        text.replace("{means}", side)
        for text in whole
        for side in ("approved", "denied")
    }
    return filled | {
        part for text in filled for part in sentences_of(text) if " " in part
    }


def test_the_step_only_withholds(monkeypatch: pytest.MonkeyPatch) -> None:
    """protects=over every sentence of the silence tests, alone and as its text, no
    `other` becomes a side, no side the other and no mark another: the step
    makes a meaning `other` and does nothing else;
    fails_when=it is asked elsewhere, or answers with a side;
    no_claim=how many true ones it costs is not held.
    """
    texts = _sentences_of_the_silence_tests()
    assert len(texts) > 700
    asked = [(said, text) for text in sorted(texts) for said in ("approved", "denied")]
    after = {pair: held_meaning(pair[0], pair[1], pair[1]) for pair in asked}
    monkeypatch.setattr(silence_held, "speaks_of_need", lambda _: False)
    before = {pair: held_meaning(pair[0], pair[1], pair[1]) for pair in asked}
    changed = {pair for pair in asked if after[pair] != before[pair]}
    assert changed
    for said, text in changed:
        assert after[said, text] == NOTHING, text
        assert said == "approved" and speaks_of_need(text), text
