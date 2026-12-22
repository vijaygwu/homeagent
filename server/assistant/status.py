"""An owner's question's status: the one rule
(docs/specs/m4-3-homeowner-assistant.md, "The status: one rule").

A status is not stored. A question is `replied` or `closed` by the kind of
its row of `owner_question_handling`, and `new` with none. What its owner
is told is worked out from that here too: a new question is with the
staff, since nothing but a person reads one.

`owner_question_status` is the rule for a row, and
`owner_questions_with_status` and `owner_questions_not_finished` are the
same rule for a statement. Whoever shows or counts a status calls it here.
"""

from typing import Literal

from django.db.models import Exists, OuterRef, Q

from assistant.models import HANDLING_KINDS, OwnerQuestionHandling

OwnerQuestionStatus = Literal["new", "replied", "closed"]
OWNER_QUESTION_STATUSES: tuple[str, ...] = ("new", "replied", "closed")

# What the owner's page says of a question.
OwnerState = Literal["with_staff", "answered", "closed"]
OWNER_STATES: dict[str, str] = {
    "new": "with_staff",
    "replied": "answered",
    "closed": "closed",
}


def owner_question_status(handling_kind: str | None) -> str:
    """A question's status, from the kind of its handling, or None when no
    person has finished it."""
    return "new" if handling_kind is None else handling_kind


def owner_state(status: str) -> str:
    """What the owner is told of a question of this status."""
    return OWNER_STATES[status]


def owner_questions_with_status(status: str) -> Q:
    """The same rule as a condition on a question."""
    handlings = OwnerQuestionHandling.objects.filter(question_id=OuterRef("pk"))
    if status in HANDLING_KINDS:
        return Q(Exists(handlings.filter(kind=status)))
    if status == "new":
        return ~Q(Exists(handlings))
    raise ValueError(f"{status!r} is no status of an owner's question")


def owner_questions_not_finished() -> Q:
    """The questions that are not finished, as a condition: those with the
    status `new`, and no condition of its own. The staff's list under
    `status=waiting`, the shell's count and Work all ask it."""
    return owner_questions_with_status("new")
