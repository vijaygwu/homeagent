"""An owner's question's status: the one rule
(docs/specs/m4-3-homeowner-assistant.md, "The status: one rule").

A status is not stored. It is worked out from what stands beside the
question, by the first of these that holds: a person handled it; the
assistant's proposal waits and no answer is posted; something is left for a
person; an answer is posted; nothing has read it. What its owner is told is
worked out from the status here too.

`owner_question_status` is the rule for a row, from the `Standing` that
`standings_of` reads for many questions, and `owner_questions_with_status`
and `owner_questions_not_finished` are the same rule for a statement. A test
holds the two to each other. Whoever shows or counts a status calls it here.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from django.conf import settings
from django.db.models import Exists, OuterRef, Q

from assistant.models import (
    HANDLING_KINDS,
    AssistantAnswer,
    AssistantReading,
    OwnerQuestionHandling,
    PersonAsked,
)

OwnerQuestionStatus = Literal[
    "new", "to_approve", "needs_person", "answered", "replied", "closed"
]
OWNER_QUESTION_STATUSES: tuple[str, ...] = (
    "new",
    "to_approve",
    "needs_person",
    "answered",
    "replied",
    "closed",
)
# What the staff's list opens on.
NOT_FINISHED: tuple[str, ...] = ("new", "to_approve", "needs_person")

# What the owner's page says of a question. A new one is `looking` only
# where a runner is to read it: see `owner_state`.
OwnerState = Literal["looking", "with_staff", "answered", "closed"]
OWNER_STATES: dict[str, str] = {
    "to_approve": "with_staff",
    "needs_person": "with_staff",
    "answered": "answered",
    "replied": "answered",
    "closed": "closed",
}


@dataclass(frozen=True)
class Standing:
    """What stands beside a question, one row of each table or none."""

    handling: OwnerQuestionHandling | None = None
    reading: AssistantReading | None = None
    answer: AssistantAnswer | None = None
    person_asked: bool = False

    @property
    def proposal_status(self) -> str | None:
        """The status of the assistant's proposal, or None with none."""
        if self.reading is None or self.reading.proposal is None:
            return None
        return self.reading.proposal.status


def standings_of(question_ids: Iterable[UUID]) -> dict[UUID, Standing]:
    """What stands beside each of these questions, with four statements for
    any number of them."""
    ids = list(question_ids)
    handlings = {
        row.question_id: row
        for row in OwnerQuestionHandling.objects.filter(question_id__in=ids)
    }
    readings = {
        row.question_id: row
        for row in AssistantReading.objects.filter(question_id__in=ids).select_related(
            "proposal"
        )
    }
    answers = {
        row.question_id: row
        for row in AssistantAnswer.objects.filter(question_id__in=ids)
    }
    asked = set(
        PersonAsked.objects.filter(question_id__in=ids).values_list(
            "question_id", flat=True
        )
    )
    return {
        question_id: Standing(
            handling=handlings.get(question_id),
            reading=readings.get(question_id),
            answer=answers.get(question_id),
            person_asked=question_id in asked,
        )
        for question_id in ids
    }


def owner_question_status(standing: Standing) -> str:
    """A question's status, from what stands beside it."""
    if standing.handling is not None:
        return standing.handling.kind
    reading = standing.reading
    if standing.answer is None and standing.proposal_status == "pending":
        return "to_approve"
    if (
        standing.person_asked
        or (
            reading is not None
            and (
                reading.outcome == "needs_person"
                or bool(reading.codes)
                or bool(reading.left_out)
            )
        )
        or (standing.answer is None and standing.proposal_status == "rejected")
    ):
        return "needs_person"
    if standing.answer is not None:
        return "answered"
    return "new"


def owner_state(status: str) -> str:
    """What the owner is told of a question of this status. A new question
    is being looked at only where a runner answers; with the stand-in, which
    answers inside the request, no runner comes for it, so the staff have
    it."""
    if status == "new":
        return "with_staff" if settings.ASSISTANT_STAND_IN else "looking"
    return OWNER_STATES[status]


def _handled(kind: str | None = None) -> Q:
    rows = OwnerQuestionHandling.objects.filter(question_id=OuterRef("pk"))
    return Q(Exists(rows if kind is None else rows.filter(kind=kind)))


def _read(condition: Q | None = None) -> Q:
    rows = AssistantReading.objects.filter(question_id=OuterRef("pk"))
    return Q(Exists(rows if condition is None else rows.filter(condition)))


def owner_questions_with_status(status: str) -> Q:
    """The same rule as a condition on a question."""
    if status in HANDLING_KINDS:
        return _handled(status)
    posted = Q(Exists(AssistantAnswer.objects.filter(question_id=OuterRef("pk"))))
    to_approve = ~posted & _read(Q(proposal__status="pending"))
    left_open = (
        Q(Exists(PersonAsked.objects.filter(question_id=OuterRef("pk"))))
        | _read(Q(outcome="needs_person") | ~Q(codes=[]) | ~Q(left_out=[]))
        | (~posted & _read(Q(proposal__status="rejected")))
    )
    conditions = {
        "to_approve": to_approve,
        "needs_person": ~to_approve & left_open,
        "answered": ~left_open & posted,
        "new": ~to_approve & ~left_open & ~posted,
    }
    if status not in conditions:
        raise ValueError(f"{status!r} is no status of an owner's question")
    return ~_handled() & conditions[status]


def owner_questions_not_finished() -> Q:
    """The questions that are not finished, as a condition: neither handled
    by a person nor answered with nothing left open. The staff's list under
    `status=waiting`, the shell's count and Work all ask it."""
    return ~_handled() & ~owner_questions_with_status("answered")


def owner_questions_to_answer() -> Q:
    """The questions a person has to write something for, as a condition:
    those that need a person and those nothing has read. It is what Work
    counts under its own kind: a question whose proposal waits stands on
    Work as that proposal, and is not counted twice."""
    return owner_questions_with_status("new") | owner_questions_with_status(
        "needs_person"
    )
