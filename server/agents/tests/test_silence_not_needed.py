"""Silence worded as "approval shall not be required": `approval_not_needed` of
agents/silence_words.py, a step after the looser rule
(docs/specs/m4-8-architectural-request-agent.md, "Approval that is not needed").
Every sentence is made up. No test has a database or calls a model.
"""

import pytest

from agents import silence_held
from agents.silence_held import HeldMeaning, held_meaning
from agents.silence_words import approval_not_needed, meaning_by_words

NOTHING = HeldMeaning("other", False)
LATE = "If the Committee does not act within 30 days"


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
