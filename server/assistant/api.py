"""The endpoints of owners' questions
(docs/specs/m4-3-homeowner-assistant.md, "Endpoints").

Three are the owner's, behind an owner's session: their questions, one of
them, and asking one. An owner reads only what their own login asked, and
only of homes they own today, by the database's date. A question of another
login, a co-owner's among them, of a home no longer owned, of another
company and one that does not exist each answer the same 404. Whose
question it is comes from the session, and which home it is about from the
owner's own choice: the question's text says neither. An owner's answer
holds no staff member's name. Every answer is marked not to be stored.

Two are the staff's, behind a staff session: the list and one question.
They read, and write no row and no audit entry. A person finishes a
question by its two commands.

A question's and a reply's text are data: sent as they are stored, for a
page to show as text.
"""

import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from django.db.models import QuerySet
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from ninja import Field, Query, Router, Schema, Status
from ninja.decorators import decorate_view
from pydantic import AfterValidator, ConfigDict, StringConstraints
from pydantic_core import PydanticCustomError

from accounts.auth import StaffRequest, StaffSessionAuth
from assistant.asking import ask
from assistant.models import MAX_QUESTION_LENGTH, OwnerQuestion, OwnerQuestionHandling
from assistant.status import (
    OwnerQuestionStatus,
    OwnerState,
    owner_question_status,
    owner_questions_not_finished,
    owner_questions_with_status,
    owner_state,
)

# A staff member's label is read through this module at the time a reading
# is asked (name rule 2).
from audit import api as audit_api
from audit.api import iso_utc, page_newest_first
from ledger.api import DetailOut

# What an owner owns today is reached on its module when it is asked.
from portal import ownership
from portal.auth import PortalRequest, PortalSessionAuth
from portal.models import PortalUser
from tenancy.api import PageParams

router = Router()

_NOT_FOUND = {"detail": "not found"}


def _no_nul(value: str) -> str:
    """The database cannot take a NUL character in a text."""
    if "\x00" in value:
        raise PydanticCustomError("nul_character", "must not hold a NUL character")
    return value


# --- For the owner -------------------------------------------------------------------


class AskIn(Schema):
    model_config = ConfigDict(extra="forbid")

    # Made by the page for one press. The same press sent twice asks once.
    press_id: UUID
    unit_id: UUID
    text: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=1, max_length=MAX_QUESTION_LENGTH
        ),
        AfterValidator(_no_nul),
    ]


class PortalQuestionUnitOut(Schema):
    id: UUID
    label: str


class PortalQuestionReplyOut(Schema):
    text: str
    # The day of the reply, by UTC.
    day: datetime.date


class PortalQuestionOut(Schema):
    """One of the owner's own questions, as their page shows it."""

    id: UUID
    unit: PortalQuestionUnitOut
    asked_on: datetime.date
    text: str
    state: OwnerState
    # The staff's reply, for the state `answered`.
    reply: PortalQuestionReplyOut | None


class PortalQuestionPage(Schema):
    items: list[PortalQuestionOut]
    next_cursor: str | None


class PortalQuestionRefusedOut(Schema):
    # `too_many_today`, `login_disabled`, or `key_reuse_mismatch` where the
    # page sent another question under a press it had used.
    error: str


def _own_questions(login: PortalUser) -> QuerySet[OwnerQuestion]:
    """The one rule of what an owner reads: what this login asked, of the
    homes its person owns today."""
    return OwnerQuestion.objects.filter(
        portal_user_id=login.id,
        unit_id__in=list(ownership.units_owned_today(login.person_id)),
    ).select_related("unit")


def _handlings(
    questions: list[OwnerQuestion],
) -> dict[UUID, OwnerQuestionHandling]:
    """What a person did with each of these questions, with one statement."""
    return {
        handling.question_id: handling
        for handling in OwnerQuestionHandling.objects.filter(
            question_id__in=[question.id for question in questions]
        )
    }


def _portal_out(questions: list[OwnerQuestion]) -> list[dict[str, Any]]:
    handlings = _handlings(questions)
    items = []
    for question in questions:
        handling = handlings.get(question.id)
        status = owner_question_status(None if handling is None else handling.kind)
        items.append(
            {
                "id": question.id,
                "unit": {"id": question.unit_id, "label": question.unit.label},
                "asked_on": question.asked_on,
                "text": question.text,
                "state": owner_state(status),
                "reply": None
                if handling is None or handling.reply is None
                else {
                    "text": handling.reply,
                    "day": handling.created_at.astimezone(datetime.UTC).date(),
                },
            }
        )
    return items


@router.get("/portal/questions", auth=PortalSessionAuth(), response=PortalQuestionPage)
@decorate_view(never_cache)
def list_own_questions(
    request: PortalRequest, params: Query[PageParams]
) -> dict[str, Any]:
    """The signed-in owner's own questions, newest first, a page at a
    time."""
    page, next_cursor = page_newest_first(
        _own_questions(request.auth), "created_at", params.cursor, params.limit
    )
    return {"items": _portal_out(page), "next_cursor": next_cursor}


@router.post(
    "/portal/questions",
    auth=PortalSessionAuth(),
    response={
        200: PortalQuestionOut,
        404: DetailOut,
        409: PortalQuestionRefusedOut,
        500: DetailOut,
    },
)
@decorate_view(csrf_protect, never_cache)
def ask_a_question(request: PortalRequest, body: AskIn) -> Status[dict[str, Any]]:
    """Ask the staff a question about a home the owner owns today. A home
    that is not theirs answers 404, whether or not it exists."""
    outcome = ask(request.auth, body.unit_id, body.text, body.press_id)
    if outcome.error_code in ("not_found", "not_the_askers_home"):
        return Status(404, _NOT_FOUND)
    if outcome.outcome == "rejected_invalid":
        return Status(409, {"error": str(outcome.error_code)})
    if outcome.outcome != "executed" or outcome.result is None:
        return Status(500, {"detail": "internal error"})
    # Read as the list reads it. A press sent again after the home was sold
    # is answered from what was stored, and its question is not the
    # owner's to read any more.
    asked = list(_own_questions(request.auth).filter(pk=outcome.result["question_id"]))
    if not asked:
        return Status(404, _NOT_FOUND)
    return Status(200, _portal_out(asked)[0])


@router.get(
    "/portal/questions/{question_id}",
    auth=PortalSessionAuth(),
    response={200: PortalQuestionOut, 404: DetailOut},
)
@decorate_view(never_cache)
def own_question(request: PortalRequest, question_id: UUID) -> Status[dict[str, Any]]:
    """One of the signed-in owner's own questions."""
    found = list(_own_questions(request.auth).filter(pk=question_id))
    if not found:
        return Status(404, _NOT_FOUND)
    return Status(200, _portal_out(found)[0])


# --- For staff ----------------------------------------------------------------------


class OwnerQuestionListParams(Schema):
    # `waiting` is the questions that are not finished, and no status.
    status: Literal["new", "replied", "closed", "waiting"] | None = None
    association_id: UUID | None = None
    cursor: str | None = None
    limit: int = Field(50, ge=1, le=200)


class OwnerQuestionOut(Schema):
    id: UUID
    asked_on: datetime.date
    status: OwnerQuestionStatus
    association_id: UUID
    association_name: str
    unit_id: UUID
    unit_label: str
    # The name of the person whose login asked.
    asked_by: str
    text: str


class OwnerQuestionPage(Schema):
    items: list[OwnerQuestionOut]
    next_cursor: str | None


class OwnerQuestionHandlingOut(Schema):
    kind: Literal["replied", "closed"]
    # The reply's text, for `replied`.
    reply: str | None
    # The label of the person.
    by: str
    # ISO 8601 in UTC with six microsecond digits.
    at: str


class OwnerQuestionDetailOut(OwnerQuestionOut):
    # ISO 8601 in UTC with six microsecond digits.
    asked_at: str
    # Whether the asker owns the home today. An owner who no longer does
    # reads neither the question nor its reply.
    asker_owns_home: bool
    handling: OwnerQuestionHandlingOut | None


def _with_names() -> QuerySet[OwnerQuestion]:
    """The company's questions, each with its association, its home and
    its asker, read by a join."""
    return OwnerQuestion.objects.select_related(
        "association", "unit", "portal_user__person"
    )


def _row(
    question: OwnerQuestion, handling: OwnerQuestionHandling | None
) -> dict[str, Any]:
    return {
        "id": question.id,
        "asked_on": question.asked_on,
        "status": owner_question_status(None if handling is None else handling.kind),
        "association_id": question.association_id,
        "association_name": question.association.name,
        "unit_id": question.unit_id,
        "unit_label": question.unit.label,
        "asked_by": question.portal_user.person.full_name,
        "text": question.text,
    }


@router.get("/owner-questions", auth=StaffSessionAuth(), response=OwnerQuestionPage)
def list_owner_questions(
    request: StaffRequest, params: Query[OwnerQuestionListParams]
) -> dict[str, Any]:
    """The company's owners' questions, newest first, one page at a time:
    all of them, those of one status, or with `waiting` those that are not
    finished, and of one association where one is given. Two statements for
    a page of any size: the page, and what a person did with each."""
    questions = _with_names()
    if params.status == "waiting":
        questions = questions.filter(owner_questions_not_finished())
    elif params.status is not None:
        questions = questions.filter(owner_questions_with_status(params.status))
    if params.association_id is not None:
        questions = questions.filter(association_id=params.association_id)
    page, next_cursor = page_newest_first(
        questions, "created_at", params.cursor, params.limit
    )
    handlings = _handlings(page)
    return {
        "items": [_row(question, handlings.get(question.id)) for question in page],
        "next_cursor": next_cursor,
    }


@router.get(
    "/owner-questions/{question_id}",
    auth=StaffSessionAuth(),
    response={200: OwnerQuestionDetailOut, 404: DetailOut},
)
def owner_question(request: StaffRequest, question_id: UUID) -> Status[dict[str, Any]]:
    """One question: its text, who asked it, of which home, and what a
    person did with it."""
    question = _with_names().filter(pk=question_id).first()
    if question is None:
        return Status(404, _NOT_FOUND)
    handling = _handlings([question]).get(question.id)
    labels = audit_api.staff_labels(
        [] if handling is None else [handling.staff_user_id]
    )
    owned = ownership.units_owned_today(question.portal_user.person_id)
    return Status(
        200,
        {
            **_row(question, handling),
            "asked_at": iso_utc(question.created_at),
            "asker_owns_home": question.unit_id in owned,
            "handling": None
            if handling is None
            else {
                "kind": handling.kind,
                "reply": handling.reply,
                "by": labels[handling.staff_user_id],
                "at": iso_utc(handling.created_at),
            },
        },
    )
