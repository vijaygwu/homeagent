"""What a model says silence means, held to its sentence and its section
(docs/specs/m4-8-architectural-request-agent.md, "What code checks"), and that
the onboarding agent does not ask it. No test here asks for a database or
calls a model.
"""

import ast
from pathlib import Path

import pytest

from agents import silence_held
from agents.quoting import sentences_of
from agents.silence import silence_meaning, silence_meaning_in
from agents.silence_held import HeldMeaning, held_meaning
from agents.silence_words import meaning_by_words
from agents.tests.test_silence_review import SAYS_A_SIDE, SAYS_NOTHING

SERVER = Path(__file__).resolve().parents[2]

APPROVES = "A request not answered in time is deemed approved."
DENIES = "A request not answered in time is deemed denied."
# The strict rule knows no such wording, and says so of it. Its words bear the
# first as an approval and the second as a denial.
ODD = "An application the panel sits on past the month counts as approved."
ODD_DENIES = "An application the panel sits on past the month counts as denied."
NEUTRAL = "The panel meets on Mondays."


def test_the_sentences_are_what_the_tests_take_them_for() -> None:
    """protects=the tests below: the strict rule reads two of the sentences
    and cannot tell of the other two, whose words bear a side;
    fails_when=a change of the rule makes one of them another case;
    no_claim=what the rule reads is agents/tests/test_silence.py's.
    """
    assert silence_meaning_in(APPROVES, APPROVES) == "approved"
    assert silence_meaning_in(DENIES, DENIES) == "denied"
    for odd, side in ((ODD, "approved"), (ODD_DENIES, "denied")):
        assert silence_meaning(odd) == silence_meaning_in(odd, odd) == "other"
        assert meaning_by_words(odd) == side


@pytest.mark.parametrize("said", ["approved", "denied"])
def test_a_meaning_the_rule_agrees_with_is_confirmed(said: str) -> None:
    """protects=where the strict rule agrees with the model the meaning
    stands as before, with no mark;
    fails_when=it is marked, or lowered;
    no_claim=which sentences may stand beside it is the rule's own tests'.
    """
    sentence = {"approved": APPROVES, "denied": DENIES}[said]
    assert held_meaning(said, sentence, sentence) == HeldMeaning(said, False)  # type: ignore[arg-type]


@pytest.mark.parametrize(("said", "odd"), [("approved", ODD), ("denied", ODD_DENIES)])
def test_a_meaning_the_rule_cannot_tell_stands_unconfirmed(said: str, odd: str) -> None:
    """protects=the founder's approval of 2026-12-22: where the strict rule
    cannot tell and the words bear the model's reading, it stands and is
    marked;
    fails_when=it is lost, or stands with no mark;
    no_claim=that the model is right. A person reads the sentence.
    """
    assert held_meaning(said, odd, f"{odd} {NEUTRAL}") == HeldMeaning(said, True)  # type: ignore[arg-type]


@pytest.mark.parametrize("said", ["approved", "denied"])
@pytest.mark.parametrize(
    "sentence",
    [
        "A request that is late is not deemed approved.",
        "Failure to act shall not be deemed an approval.",
        "Approval shall not be implied by silence.",
        "No request shall be deemed approved by silence.",
        "Silence is deemed approval only when the committee so states.",
        "An application the panel sits on past the month carries by default.",
        NEUTRAL,
    ],
)
def test_a_meaning_the_words_do_not_bear_is_never_shown(
    sentence: str, said: str
) -> None:
    """protects="not deemed approved" read by a model as an approval, or as
    anything else, says nothing of what silence does, marked or not;
    fails_when=a meaning stands on one of them;
    no_claim=a true reading of a sentence with no known word is lost with
    them.
    """
    assert held_meaning(said, sentence, sentence) == HeldMeaning("other", False)


@pytest.mark.parametrize("said", ["approved", "denied"])
def test_no_text_of_the_reviews_is_confirmed_or_shown_against_its_words(
    said: str,
) -> None:
    """protects=of the texts independent reviewers found read backwards, and
    more of their kinds, none is ever confirmed, and one whose words do not
    bear the meaning is `other`; and nothing at all is shown that the words
    alone would not have shown;
    fails_when=one is confirmed, or stands where the looser rule gives `other`
    or the other side, whichever of its sentences is quoted;
    no_claim=a text whose words and whose reader are both wrong is shown,
    marked. How many are is not held.
    """
    for text in SAYS_NOTHING:
        for quotation in {text, *sentences_of(text)}:
            held = held_meaning(said, quotation, text)
            assert held in (HeldMeaning("other", False), HeldMeaning(said, True))  # type: ignore[arg-type]
            if meaning_by_words(quotation) != said:
                assert held.means == "other", quotation
    for text, _ in SAYS_A_SIDE:
        if meaning_by_words(text) != said:
            assert held_meaning(said, text, text).means == "other", text


def test_opposite_sides_are_for_a_person_and_never_unconfirmed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=(1): where the rule and the model name opposite sides nothing
    is said of what silence does;
    fails_when=either side stands, marked or not: of the quotation, or of an
    odd sentence in a section that plainly says the opposite;
    no_claim=a section that says both is no side of the rule's. For the last
    of the three the rule is stood in for.
    """
    nothing = HeldMeaning("other", False)
    assert held_meaning("approved", DENIES, DENIES) == nothing
    assert held_meaning("denied", APPROVES, APPROVES) == nothing
    # The rule reads the quotation, and cannot tell of its section.
    limited = f"{DENIES} This applies only if the owner asks again."
    assert silence_meaning_in(DENIES, limited) == "other"
    assert held_meaning("approved", DENIES, limited) == nothing
    # The rule cannot read the quotation, and reads its section.
    section = f"{ODD} {DENIES}"
    sides = {ODD: "other", section: "denied"}
    monkeypatch.setattr(silence_held, "silence_meaning", sides.__getitem__)
    monkeypatch.setattr(silence_held, "silence_meaning_in", lambda *_: "other")
    assert held_meaning("approved", ODD, section) == nothing
    monkeypatch.setattr(silence_held, "silence_meaning", lambda _: "other")
    assert held_meaning("approved", ODD, section) == HeldMeaning("approved", True)


def test_a_model_that_cannot_tell_is_left_so() -> None:
    """protects=(2): `other` stays `other`, whatever the rule reads;
    fails_when=the rule's side is put in its place, or it is marked;
    no_claim=a word that is no meaning is dropped before this is asked.
    """
    for sentence in (APPROVES, DENIES, ODD):
        assert held_meaning("other", sentence, sentence) == HeldMeaning("other", False)


def test_onboarding_rests_on_the_strict_rule_alone() -> None:
    """protects=(6): no unconfirmed meaning becomes a rule of an association;
    fails_when=a module of the onboarding agent or of its app takes anything
    from this one, or no longer asks the strict rule;
    no_claim=what the strict rule does for it is its own tests'.
    """
    files = [
        *(SERVER / "agents").glob("onboarding*.py"),
        *(
            path
            for path in (SERVER / "onboarding").rglob("*.py")
            if "tests" not in path.parts
        ),
    ]
    assert SERVER / "onboarding" / "rules.py" in files
    taken: set[str] = set()
    for path in files:
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.ImportFrom) and node.module is not None:
                taken |= {node.module, *(f"{node.module}.{n.name}" for n in node.names)}
            elif isinstance(node, ast.Import):
                taken |= {name.name for name in node.names}
    assert not {"agents.silence_held", "agents.silence_words"} & taken
    assert "agents.silence" in taken
