"""The endpoints of owners' questions
(docs/specs/m4-3-homeowner-assistant.md, "Endpoints").

Four are the owner's, behind an owner's session: their questions, one of
them, asking one, and asking for a person after an answer. An owner reads only what their own login asked, and
only of homes they own today, by the database's date. A question of another
login, a co-owner's among them, of a home no longer owned, of another
company and one that does not exist each answer the same 404. Whose
question it is comes from the session, and which home it is about from the
owner's own choice: the question's text says neither. An owner's answer
holds no staff member's name, no model's name and nothing of what the
assistant left out or why. Every answer is marked not to be stored.

Two are the staff's, behind a staff session: the list and one question.
They read, and write no row and no audit entry. A person finishes a
question by its two commands.

A question's and a reply's text are data: sent as they are stored, for a
page to show as text.
"""

import dataclasses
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
from assistant import shown
from assistant.answering import answer_at_once
from assistant.asking import ask, ask_for_a_person
from assistant.commands.post_assistant_answer import AnswerPickPayload
from assistant.models import MAX_QUESTION_LENGTH, AssistantAnswer, OwnerQuestion
from assistant.status import (
    OwnerQuestionStatus,
    OwnerState,
    Standing,
    owner_question_status,
    owner_questions_not_finished,
    owner_questions_with_status,
    owner_state,
    standings_of,
)
from assistant.suggested import SUGGESTED_TEXTS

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


class AnswerFigureOut(Schema):
    name: str
    text: str
    value: str


class AnswerSectionPartOut(Schema):
    """A section quoted. Everything but the last two is as it was posted."""

    kind: Literal["section"]
    title: str
    section_number: str
    heading: str
    quotation: str
    # The section's whole text, and whether an amendment has replaced it.
    section_text: str
    replaced: bool


class AnswerFiguresPartOut(Schema):
    kind: Literal["figures"]
    figures: list[AnswerFigureOut]


AnswerPartOut = AnswerSectionPartOut | AnswerFiguresPartOut


class PortalAnswerOut(Schema):
    parts: list[AnswerPartOut]
    # The day the figures are of.
    as_of: datetime.date


class PortalQuestionOut(Schema):
    """One of the owner's own questions, as their page shows it."""

    id: UUID
    unit: PortalQuestionUnitOut
    asked_on: datetime.date
    text: str
    state: OwnerState
    # The assistant's answer, shown whatever the state.
    answer: PortalAnswerOut | None
    # Whether the owner has asked for a person after that answer, and
    # whether they may.
    person_asked: bool
    may_ask_for_a_person: bool
    # The staff's reply, where a person wrote one.
    reply: PortalQuestionReplyOut | None


class PortalQuestionPage(Schema):
    items: list[PortalQuestionOut]
    next_cursor: str | None
    # The questions the page offers as buttons.
    suggested: list[str]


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


def _portal_out(questions: list[OwnerQuestion]) -> list[dict[str, Any]]:
    standings = standings_of(question.id for question in questions)
    read = shown.Papers()
    items = []
    for question in questions:
        standing = standings[question.id]
        answer, handling = standing.answer, standing.handling
        items.append(
            {
                "id": question.id,
                "unit": {"id": question.unit_id, "label": question.unit.label},
                "asked_on": question.asked_on,
                "text": question.text,
                "state": owner_state(owner_question_status(standing)),
                "answer": None
                if answer is None
                else {
                    "parts": shown.posted_parts(answer.parts, read),
                    "as_of": answer.as_of,
                },
                "person_asked": standing.person_asked,
                "may_ask_for_a_person": answer is not None
                and handling is None
                and not standing.person_asked,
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
    return {
        "items": _portal_out(page),
        "next_cursor": next_cursor,
        "suggested": list(SUGGESTED_TEXTS),
    }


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
    """Ask a question about a home the owner owns today. A home that is not
    theirs answers 404, whether or not it exists. With the stand-in the
    question is read before this answers, and is stored also where that
    fails."""
    outcome = ask(request.auth, body.unit_id, body.text, body.press_id)
    if outcome.error_code in ("not_found", "not_the_askers_home"):
        return Status(404, _NOT_FOUND)
    if outcome.outcome == "rejected_invalid":
        return Status(409, {"error": str(outcome.error_code)})
    if outcome.outcome != "executed" or outcome.result is None:
        return Status(500, {"detail": "internal error"})
    answer_at_once(request.auth.company_id, UUID(outcome.result["question_id"]))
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


@router.post(
    "/portal/questions/{question_id}/person",
    auth=PortalSessionAuth(),
    response={
        200: PortalQuestionOut,
        404: DetailOut,
        409: PortalQuestionRefusedOut,
        500: DetailOut,
    },
)
@decorate_view(csrf_protect, never_cache)
def ask_for_a_person_after_an_answer(
    request: PortalRequest, question_id: UUID
) -> Status[dict[str, Any]]:
    """Send one of the owner's own answered questions to the staff. The
    answer stays on the page. Pressed twice, it is sent once."""
    own = _own_questions(request.auth).filter(pk=question_id)
    if not own.exists():
        return Status(404, _NOT_FOUND)
    outcome = ask_for_a_person(request.auth, question_id)
    if outcome.outcome == "rejected_invalid":
        return Status(409, {"error": str(outcome.error_code)})
    if outcome.outcome != "executed":
        return Status(500, {"detail": "internal error"})
    return Status(200, _portal_out(list(own))[0])


# --- For staff ----------------------------------------------------------------------


class OwnerQuestionListParams(Schema):
    # `waiting` is the questions that are not finished, and no status.
    status: (
        Literal[
            "new",
            "to_approve",
            "needs_person",
            "answered",
            "replied",
            "closed",
            "waiting",
        ]
        | None
    ) = None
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


class OwnerQuestionAnswerOut(Schema):
    # What a reply or a closing names as `answer_seen`.
    id: UUID
    parts: list[AnswerPartOut]
    as_of: datetime.date
    # The label of the person who posted it, or the agent's name.
    by: str
    at: str


class OwnerQuestionDraftOut(Schema):
    """An answer the assistant proposed, which waits for a person."""

    proposal_id: UUID
    parts: list[AnswerPartOut]
    # The same with the figures of now, for a page to show and to post.
    parts_now: list[AnswerPartOut]
    picks_now: list[AnswerPickPayload]
    figures_changed: bool
    as_of: datetime.date
    # Why it can no longer be approved, or null.
    stopped_by: (
        Literal[
            "answered",
            "replied",
            "closed",
            "not_the_askers_home",
            "replaced_source",
        ]
        | None
    )


class OwnerQuestionDetailOut(OwnerQuestionOut):
    # ISO 8601 in UTC with six microsecond digits.
    asked_at: str
    # Whether the asker owns the home today. An owner who no longer does
    # reads neither the question nor its reply.
    asker_owns_home: bool
    # Why a person is needed, as names the page puts in words.
    why: list[str]
    draft: OwnerQuestionDraftOut | None
    answer: OwnerQuestionAnswerOut | None
    handling: OwnerQuestionHandlingOut | None


def _with_names() -> QuerySet[OwnerQuestion]:
    """The company's questions, each with its association, its home and
    its asker, read by a join."""
    return OwnerQuestion.objects.select_related(
        "association", "unit", "portal_user__person"
    )


def _row(question: OwnerQuestion, standing: Standing) -> dict[str, Any]:
    return {
        "id": question.id,
        "asked_on": question.asked_on,
        "status": owner_question_status(standing),
        "association_id": question.association_id,
        "association_name": question.association.name,
        "unit_id": question.unit_id,
        "unit_label": question.unit.label,
        "asked_by": question.portal_user.person.full_name,
        "text": question.text,
    }


def _posted_by(answer: AssistantAnswer, labels: dict[UUID, str]) -> str:
    """The person who approved or posted an answer, or the agent where it
    posted alone: the database holds exactly one of the two."""
    if answer.staff_user_id is not None:
        return labels[answer.staff_user_id]
    assert answer.agent is not None
    return answer.agent.name


@router.get("/owner-questions", auth=StaffSessionAuth(), response=OwnerQuestionPage)
def list_owner_questions(
    request: StaffRequest, params: Query[OwnerQuestionListParams]
) -> dict[str, Any]:
    """The company's owners' questions, newest first, one page at a time:
    all of them, those of one status, or with `waiting` those that are not
    finished, and of one association where one is given. Five statements
    for a page of any size: the page, and what stands beside its questions."""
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
    standings = standings_of(question.id for question in page)
    return {
        "items": [_row(question, standings[question.id]) for question in page],
        "next_cursor": next_cursor,
    }


@router.get(
    "/owner-questions/{question_id}",
    auth=StaffSessionAuth(),
    response={200: OwnerQuestionDetailOut, 404: DetailOut},
)
def owner_question(request: StaffRequest, question_id: UUID) -> Status[dict[str, Any]]:
    """One question: its text, who asked it, of which home, what the
    assistant made of it, its answer, and what a person did with it."""
    question = _with_names().filter(pk=question_id).first()
    if question is None:
        return Status(404, _NOT_FOUND)
    standing = standings_of([question.id])[question.id]
    handling, answer = standing.handling, standing.answer
    labels = audit_api.staff_labels(
        row.staff_user_id
        for row in (handling, answer)
        if row is not None and row.staff_user_id is not None
    )
    read = shown.Papers()
    draft = shown.draft_of(question, standing, read)
    owned = ownership.units_owned_today(question.portal_user.person_id)
    return Status(
        200,
        {
            **_row(question, standing),
            "asked_at": iso_utc(question.created_at),
            "asker_owns_home": question.unit_id in owned,
            "why": shown.why_a_person(standing),
            "draft": None if draft is None else dataclasses.asdict(draft),
            "answer": None
            if answer is None
            else {
                "id": answer.id,
                "parts": shown.posted_parts(answer.parts, read),
                "as_of": answer.as_of,
                "by": _posted_by(answer, labels),
                "at": iso_utc(answer.created_at),
            },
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
