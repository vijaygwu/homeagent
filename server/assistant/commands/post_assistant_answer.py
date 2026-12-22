"""post_assistant_answer: show an owner an answer made of picks
(docs/specs/m4-3-homeowner-assistant.md, "The commands").

A pick is a section of the association's documents with a quotation of it,
or a group of figures of the home's account with the two values the caller
was shown. Nothing here is taken from the caller but which: the handler
reads the documents and the account itself, holds each quotation to its
section and each value to the account, and stores its own reading. So a
draft approved after a payment arrived is refused, and nobody approves one
balance and posts another. The day alone moving on is no change.

An agent proposes it and no more, whatever level is set. A staff member
approves the proposal, or posts the picks as the person they are.
"""

from typing import Annotated, Any, Literal
from uuid import UUID

from django.db import models
from pydantic import BaseModel, Field, field_validator
from pydantic_core import PydanticCustomError

from actions.actor import CommandContext
from actions.registry import (
    ADMIN_MANAGER_ACCOUNTANT,
    Command,
    CommandDenied,
    CommandError,
    CommandPayload,
    register,
)
from agents import papers
from agents.quoting import stands_in
from assistant.commands import lock_login, refuse_if_finished
from assistant.figures import FIGURE_GROUPS
from assistant.models import (
    MAX_PICKS,
    MAX_QUOTATION_LENGTH,
    AssistantAnswer,
    OwnerQuestion,
)
from correspondence import sheet
from documents.models import MAX_NUMBER_LENGTH
from portal import ownership
from tenancy.models import Association, Unit

# The nine refusals, in the order they are tried.
REFUSALS = (
    "already_finished",
    "already_answered",
    "wrong_home",
    "not_the_askers_home",
    "no_books",
    "unknown_source",
    "replaced_source",
    "false_quotation",
    "figure_changed",
)

FigureGroup = Literal["balance", "latest_payment", "latest_charge"]
ShownValue = Annotated[str, Field(min_length=1, max_length=200)]


class AnswerSectionPickPayload(CommandPayload):
    kind: Literal["section"]
    document_id: UUID
    section_number: Annotated[str, Field(min_length=1, max_length=MAX_NUMBER_LENGTH)]
    quotation: Annotated[str, Field(min_length=1, max_length=MAX_QUOTATION_LENGTH)]


class AnswerFiguresPickPayload(CommandPayload):
    kind: Literal["figures"]
    group: FigureGroup
    # The values the caller was shown, in the group's order.
    values: Annotated[list[ShownValue], Field(min_length=2, max_length=2)]


AnswerPickPayload = Annotated[
    AnswerSectionPickPayload | AnswerFiguresPickPayload, Field(discriminator="kind")
]


class PostAssistantAnswerPayload(CommandPayload):
    question_id: UUID
    unit_id: UUID
    association_id: UUID
    picks: Annotated[list[AnswerPickPayload], Field(min_length=1, max_length=MAX_PICKS)]

    @field_validator("picks")
    @classmethod
    def _each_once(cls, picks: list[Any]) -> list[Any]:
        """The same source is shown once: a group once, and a quotation of
        a section once."""
        named = [
            (pick.document_id, pick.section_number, pick.quotation)
            if pick.kind == "section"
            else (pick.group,)
            for pick in picks
        ]
        if len(named) != len(set(named)):
            raise PydanticCustomError("pick_repeated", "a pick is given twice")
        return picks


class PostAssistantAnswerResult(BaseModel):
    answer_id: UUID


def _section_part(
    pick: AnswerSectionPickPayload, documents: dict[UUID, papers.DocumentRead]
) -> dict[str, Any]:
    document = documents[pick.document_id]
    section = document.section(pick.section_number)
    assert section is not None
    return {
        "kind": "section",
        "document_id": str(document.id),
        "title": document.title,
        "section_number": section.number,
        "heading": section.heading,
        "quotation": pick.quotation,
    }


@register
class PostAssistantAnswer(Command):
    name = "post_assistant_answer"
    Payload = PostAssistantAnswerPayload
    Result = PostAssistantAnswerResult
    permission_roles = ADMIN_MANAGER_ACCOUNTANT
    # Until a measurement passed and the founder switched it: an agent
    # proposes an answer and nothing more, whatever level is set.
    agent_may_execute = False

    @staticmethod
    def references(
        payload: PostAssistantAnswerPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [
            (OwnerQuestion, payload.question_id),
            (Unit, payload.unit_id),
            (Association, payload.association_id),
        ]

    @staticmethod
    def association_of(payload: PostAssistantAnswerPayload) -> UUID | None:
        return payload.association_id

    @staticmethod
    def handle(
        payload: PostAssistantAnswerPayload, ctx: CommandContext
    ) -> PostAssistantAnswerResult:
        if ctx.actor.type not in ("staff", "agent") or ctx.actor.id is None:
            raise CommandDenied
        question = OwnerQuestion.objects.get(pk=payload.question_id)
        login = lock_login(question.portal_user_id)
        refuse_if_finished(question.id)
        if AssistantAnswer.objects.filter(question_id=question.id).exists():
            raise CommandError("already_answered")
        if (payload.unit_id, payload.association_id) != (
            question.unit_id,
            question.association_id,
        ):
            raise CommandError("wrong_home")
        owned = ownership.units_owned_today(login.person_id)
        if question.unit_id not in owned:
            raise CommandError("not_the_askers_home")
        # The day is read once: the sheet's and the answer's.
        today = ownership.database_date()
        figures: dict[str, sheet.Figure] = {}
        if any(pick.kind == "figures" for pick in payload.picks):
            read = sheet.home_sheet(question.unit_id, owned[question.unit_id], today)
            if read is None:
                raise CommandError("no_books")
            figures = {figure.name: figure for figure in read}
        sections = [pick for pick in payload.picks if pick.kind == "section"]
        documents: dict[UUID, papers.DocumentRead] = {}
        for document_id in dict.fromkeys(pick.document_id for pick in sections):
            document = papers.read(document_id)
            if document is None or document.association_id != question.association_id:
                raise CommandError("unknown_source")
            documents[document_id] = document
        found = [
            (pick, documents[pick.document_id].section(pick.section_number))
            for pick in sections
        ]
        if any(section is None for _, section in found):
            raise CommandError("unknown_source")
        if any(section is not None and section.is_replaced for _, section in found):
            raise CommandError("replaced_source")
        if not all(
            section is not None and stands_in(pick.quotation, section.body)
            for pick, section in found
        ):
            raise CommandError("false_quotation")
        parts: list[dict[str, Any]] = []
        for pick in payload.picks:
            if pick.kind == "section":
                parts.append(_section_part(pick, documents))
                continue
            group = [figures[name] for name in FIGURE_GROUPS[pick.group]]
            if [figure.value for figure in group] != pick.values:
                raise CommandError("figure_changed")
            parts.append(
                {
                    "kind": "figures",
                    "group": pick.group,
                    "figures": [
                        {
                            "name": figure.name,
                            "text": figure.text,
                            "value": figure.value,
                        }
                        for figure in group
                    ],
                }
            )
        by_staff = ctx.actor.type == "staff"
        answer = AssistantAnswer.objects.create(
            company_id=ctx.company_id,
            question_id=question.id,
            parts=parts,
            as_of=today,
            staff_user_id=ctx.actor.id if by_staff else None,
            agent_id=None if by_staff else ctx.actor.id,
        )
        return PostAssistantAnswerResult(answer_id=answer.id)
