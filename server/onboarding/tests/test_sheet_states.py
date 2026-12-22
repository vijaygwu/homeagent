"""In which state a rule is and whether a person settled it (criteria 13 and
14 of docs/specs/m5-1-association-onboarding.md): `onboarding/sheet.py`, which
reads no database. The rows here are never saved.
"""

import itertools
from uuid import UUID

from agents.onboarding import (
    FOUND,
    NOT_CERTAIN,
    NOTHING_FOUND,
    TWO_ANSWERS,
    Answer,
    Given,
    Source,
)
from onboarding.models import AssociationRule
from onboarding.rules import Value
from onboarding.sheet import NEEDS_PERSON, RECORDED_OTHERWISE, STATES, follow
from onboarding.standing import left_to_propose

FIFTY, HUNDRED = Value("cents", number=5_000), Value("cents", number=10_000)
READING = UUID(int=9)
HERE = Source("d1", "8", "A first fine is $50.00.")
THERE = Source("d2", "9.1", "A first fine is $100.00.")
ELSEWHERE = Source("d3", "2", "A first fine may be more.")


def ids() -> "itertools.count[int]":
    return itertools.count(1)


def found(value: Value = FIFTY, *sources: Source) -> Answer:
    return Answer("fine_first_cents", FOUND, (Given(value, sources or (HERE,)),), ())


def two(*more: Source) -> Answer:
    given = (Given(FIFTY, (HERE,)), Given(HUNDRED, (THERE,)))
    return Answer("fine_first_cents", TWO_ANSWERS, given, more)


def not_certain() -> Answer:
    return Answer(
        "fine_first_cents", NOT_CERTAIN, (Given(FIFTY, (HERE,)),), (ELSEWHERE,)
    )


def nothing() -> Answer:
    return Answer("fine_first_cents", NOTHING_FOUND, (), ())


def row(number: int, value: Value = FIFTY, *, typed: bool = True) -> AssociationRule:
    return AssociationRule(
        id=UUID(int=number),
        kind=value.kind,
        number=value.number,
        reading_id=None if typed else READING,
    )


def test_each_state_stands_in_its_group_or_needs_a_person() -> None:
    """protects="What code checks": a found rule stands in its group, and
    two answers, an uncertain one and nothing found need a person;
    fails_when=a rule that needs a person is shown as one a press confirms,
    or a rule nothing was read of has a state;
    no_claim=how an answer gets its state is agents/tests/'s.
    """
    seen = follow([(UUID(int=1), found())], [])
    assert (seen.state, seen.needs_person) == (FOUND, False)
    for answer in (two(), not_certain(), nothing()):
        seen = follow([(UUID(int=1), answer)], [])
        assert seen.needs_person and seen.settled_by is None, answer.state
    seen = follow([], [row(1)])
    assert (seen.state, seen.needs_person, seen.settled_by) == (None, False, None)
    assert NEEDS_PERSON < set(STATES)


def test_a_value_beside_a_persons_other_one_is_recorded_otherwise() -> None:
    """protects=criterion 18: a found value that differs from the one a
    person typed is shown to a person, and is not proposed;
    fails_when=it stands as found; it is proposed; the same is said where
    the person's value is the one that was read, or where the standing one
    was read and never typed;
    no_claim=nothing is stored here.
    """
    typed, read = row(1, HUNDRED), row(1, HUNDRED, typed=False)
    seen = follow([(UUID(int=2), found())], [typed])
    assert (seen.state, seen.needs_person) == (RECORDED_OTHERWISE, True)
    assert not left_to_propose(FIFTY, typed)
    seen = follow([(UUID(int=2), found(HUNDRED))], [typed])
    assert (seen.state, seen.needs_person) == (FOUND, False)
    assert not left_to_propose(HUNDRED, typed)
    seen = follow([(UUID(int=2), found())], [read])
    assert (seen.state, seen.needs_person) == (FOUND, False)
    assert left_to_propose(FIFTY, read)
    assert not left_to_propose(HUNDRED, read)
    assert left_to_propose(FIFTY, None)


def test_a_settled_rule_stays_settled_until_a_new_sentence_comes() -> None:
    """protects=criterion 14: after a person's press a contradiction is
    settled, also through a later reading with the same sentences or fewer,
    and is looked at afresh after one with a new sentence;
    fails_when=a press settles nothing; a reading that brings nothing new
    puts the rule back; one with a new sentence does not; or the row that
    settled is not the last one;
    no_claim=the sentences are compared as they stand, to the character.
    """
    number = ids()
    first = (UUID(int=next(number)), two())
    pressed = row(next(number), HUNDRED)
    seen = follow([first], [pressed])
    assert (seen.state, seen.needs_person) == (TWO_ANSWERS, False)
    assert seen.settled_by is pressed
    assert seen.answer is not None and len(seen.answer.given) == 2

    same = (UUID(int=next(number)), two())
    seen = follow([first, same], [pressed])
    assert (seen.needs_person, seen.settled_by) == (False, pressed)
    fewer = (UUID(int=next(number)), found())
    seen = follow([first, same, fewer], [pressed])
    # What is left differs from what the person chose, and was seen then.
    assert (seen.needs_person, seen.settled_by) == (False, pressed)

    again = row(next(number), FIFTY)
    seen = follow([first, same, fewer], [again, pressed])
    assert seen.settled_by is again

    new = (UUID(int=next(number)), two(ELSEWHERE))
    seen = follow([first, same, fewer, new], [again, pressed])
    assert (seen.state, seen.needs_person) == (TWO_ANSWERS, True)
    assert seen.settled_by is None


def test_a_confirmed_rule_is_not_called_settled() -> None:
    """protects="Settled": the word is for a rule that needed a person;
    fails_when=a found rule that was confirmed is called settled, or the
    order in which rows are handed in changes what is seen;
    no_claim=nothing of the page.
    """
    readings = [(UUID(int=1), found())]
    rows = [row(2, typed=False), row(3, typed=False)]
    for handed in (rows, rows[::-1]):
        seen = follow(readings, handed)
        assert (seen.state, seen.needs_person) == (FOUND, False)
        assert seen.settled_by is None
