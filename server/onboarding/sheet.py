"""In which state each rule of an association's sheet is, and where it
stands: in its group, or under what needs a person
(docs/specs/m5-1-association-onboarding.md, "What code checks").

It is worked out when the page is read, from the readings and the rows, and
is stored nowhere. The readings and the rows of one rule are followed in the
order they were made. Their ids are made as they are written, and every
writing takes the association's lock first, so the order of the ids is that
order.

This module reads no database: whoever asks hands in what was read.
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from uuid import UUID

from agents.onboarding import (
    FOUND,
    NO_RULE_SET,
    NOT_CERTAIN,
    NOTHING_FOUND,
    TWO_ANSWERS,
    Answer,
    Source,
)
from onboarding.models import AssociationRule
from onboarding.rules import same_value
from onboarding.standing import value_of, was_typed

# One value that differs from the one a person typed or changed. The other
# five states are the reading's own.
RECORDED_OTHERWISE = "recorded_otherwise"
STATES = (
    FOUND,
    NO_RULE_SET,
    TWO_ANSWERS,
    RECORDED_OTHERWISE,
    NOT_CERTAIN,
    NOTHING_FOUND,
)
# What only a person settles. None of these is in a group's proposal.
NEEDS_PERSON = frozenset({TWO_ANSWERS, RECORDED_OTHERWISE, NOT_CERTAIN, NOTHING_FOUND})


@dataclass(frozen=True)
class RuleSeen:
    """One rule as the sheet shows it. `state` and `answer` are of the last
    reading, and None where nothing was read. `settled_by` is the row by
    which a person settled what needed one."""

    state: str | None = None
    answer: Answer | None = None
    needs_person: bool = False
    settled_by: AssociationRule | None = None


def state_beside(answer: Answer, standing: AssociationRule | None) -> str:
    """The state of an answer beside the row that stood when it was read."""
    if (
        answer.value is not None
        and answer.state in (FOUND, NO_RULE_SET)
        and standing is not None
        and was_typed(standing)
        and not same_value(answer.value, value_of(standing))
    ):
        return RECORDED_OTHERWISE
    return answer.state


def follow(
    readings: Sequence[tuple[UUID, Answer]], rows: Iterable[AssociationRule]
) -> RuleSeen:
    """One rule through its readings, each with its id, and its rows.

    A rule that needs a person is settled by the first row recorded after,
    and by each row after that one. It stays settled through a later reading
    that brings no sentence that was not seen before; one that is gone
    changes nothing, since a reading may leave out a second sentence that
    says the same. A reading with a new sentence is looked at afresh."""
    events: list[tuple[UUID, Answer | AssociationRule]] = [
        *readings,
        *((row.id, row) for row in rows),
    ]
    seen: set[Source] = set()
    standing: AssociationRule | None = None
    now = RuleSeen()
    for _, event in sorted(events, key=lambda one: one[0]):
        if isinstance(event, AssociationRule):
            standing = event
            if now.needs_person or now.settled_by is not None:
                now = RuleSeen(now.state, now.answer, settled_by=event)
            continue
        state = state_beside(event, standing)
        brings_new = not event.sentences <= seen
        seen |= event.sentences
        settled_by = None if brings_new else now.settled_by
        now = RuleSeen(
            state,
            event,
            needs_person=state in NEEDS_PERSON and settled_by is None,
            settled_by=settled_by,
        )
    return now
