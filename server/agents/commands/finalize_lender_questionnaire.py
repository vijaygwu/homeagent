"""finalize_lender_questionnaire: save the answers a person gives to a
lender's questions about one home, as given, for good.

What a lender is told is signed by a person. An agent may propose a sheet
of answers and nothing more, whatever level is set: a staff member approves
the proposal, or finalizes other answers directly. A person may give an
answer with no source, under any of the three labels: the person's word is
the source. The agent may not, and its runner sets such an answer aside
before it reaches this command.

A sheet is refused when a source it cites is no longer what the answer was
drafted from: a section an amendment has replaced since, or a figure the
data sheet now gives another value for. Which sections are replaced is
asked of the documents piece's own function, through `agents/papers.py`,
and is never worked out a second time here.
"""

import datetime
from typing import Annotated, Any, Literal, Self
from uuid import UUID

from django.db import models
from pydantic import BaseModel, Field, model_validator
from pydantic_core import PydanticCustomError

from actions.actor import CommandContext
from actions.registry import (
    ADMIN_MANAGER,
    Command,
    CommandError,
    CommandPayload,
    register,
)
from agents import papers
from agents.datasheet import Figure, data_sheet, sheet_values
from agents.models import (
    MAX_ANSWER_LENGTH,
    MAX_QUESTIONS,
    MAX_VALUE_LENGTH,
    PLACEHOLDER_ANSWER,
    LenderQuestionnaire,
    QuestionnaireAnswerSheet,
)
from documents.models import MAX_NUMBER_LENGTH
from ledger.models import Period
from ledger.types import Month
from tenancy.models import Association

AnswerLabel = Literal["supported", "needs_confirmation", "not_found"]
NOT_FOUND = "not_found"
# The most sources one answer may cite: more than an association has
# sections and figures to cite.
MAX_SOURCES = 200
MAX_FIGURE_NAME_LENGTH = 100


class SectionSourcePayload(CommandPayload):
    """A section of a document of the association, by the document's id
    and the section's number."""

    kind: Literal["section"]
    document_id: UUID
    section: Annotated[str, Field(min_length=1, max_length=MAX_NUMBER_LENGTH)]


class FigureSourcePayload(CommandPayload):
    """A figure of the data sheet, by its name, with the value the answer
    was drafted from."""

    kind: Literal["figure"]
    figure: Annotated[str, Field(min_length=1, max_length=MAX_FIGURE_NAME_LENGTH)]
    value: Annotated[str, Field(min_length=1, max_length=MAX_VALUE_LENGTH)]


SourcePayload = Annotated[
    SectionSourcePayload | FigureSourcePayload, Field(discriminator="kind")
]


class FinalizeAnswerPayload(CommandPayload):
    """The answer to one question."""

    # The question's number, from 1.
    question: Annotated[int, Field(strict=True, ge=1, le=MAX_QUESTIONS)]
    label: AnswerLabel
    # One or two sentences for a person.
    answer: Annotated[str, Field(min_length=1, max_length=MAX_ANSWER_LENGTH)]
    # The bare answer, or null when nothing answers the question.
    value: Annotated[str, Field(min_length=1, max_length=MAX_VALUE_LENGTH)] | None
    sources: Annotated[list[SourcePayload], Field(max_length=MAX_SOURCES)]

    @model_validator(mode="after")
    def _label_goes_with_the_value(self) -> Self:
        """A `not_found` answer has no value and no source, and an answer
        under another label has a value."""
        if self.label == NOT_FOUND:
            if self.value is not None or self.sources:
                raise PydanticCustomError(
                    "not_found_with_an_answer",
                    "a not_found answer has no value and no source",
                )
        elif self.value is None:
            raise PydanticCustomError(
                "label_without_a_value", "an answer that is found has a value"
            )
        return self


class FinalizeLenderQuestionnairePayload(CommandPayload):
    questionnaire_id: UUID
    # The closed month the figures are of.
    as_of: Month
    # One answer for each question, numbered from 1, in order.
    answers: Annotated[
        list[FinalizeAnswerPayload], Field(min_length=1, max_length=MAX_QUESTIONS)
    ]


class FinalizeLenderQuestionnaireResult(BaseModel):
    answer_sheet_id: UUID


def first_day_of(month: str) -> datetime.date:
    """The first day of a Month, which is written YYYY-MM."""
    return datetime.date(int(month[:4]), int(month[5:]), 1)


@register
class FinalizeLenderQuestionnaire(Command):
    name = "finalize_lender_questionnaire"
    Payload = FinalizeLenderQuestionnairePayload
    Result = FinalizeLenderQuestionnaireResult
    permission_roles = ADMIN_MANAGER
    # A person signs what a lender is told. An agent may propose a sheet of
    # answers and nothing more, whatever level is set.
    agent_may_execute = False

    @staticmethod
    def references(
        payload: FinalizeLenderQuestionnairePayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(LenderQuestionnaire, payload.questionnaire_id)]

    @staticmethod
    def association_of(payload: FinalizeLenderQuestionnairePayload) -> UUID | None:
        association_id: UUID = LenderQuestionnaire.objects.values_list(
            "association_id", flat=True
        ).get(pk=payload.questionnaire_id)
        return association_id

    @staticmethod
    def handle(
        payload: FinalizeLenderQuestionnairePayload, ctx: CommandContext
    ) -> FinalizeLenderQuestionnaireResult:
        questionnaire = LenderQuestionnaire.objects.get(pk=payload.questionnaire_id)
        association_id = questionnaire.association_id
        # 1. Two finalizes for one association take turns: the second waits
        # here, then finds the first one's sheet. The lock is the no-key
        # kind, so it does not block inserts that reference the row.
        Association.objects.select_for_update(no_key=True).get(pk=association_id)
        # 2. A questionnaire is finalized once.
        if QuestionnaireAnswerSheet.objects.filter(
            questionnaire_id=questionnaire.id
        ).exists():
            raise CommandError("already_finalized")
        # 3. The month is one the ledger has, and closed: its figures can
        # then never change in the books.
        period = Period.objects.filter(
            association_id=association_id, first_day=first_day_of(payload.as_of)
        ).first()
        if period is None:
            raise CommandError("no_period")
        if period.status != "closed":
            raise CommandError("period_open")
        # 4. Exactly one answer for each question, numbered from 1 in order.
        numbers = [answer.question for answer in payload.answers]
        if numbers != list(range(1, len(questionnaire.questions) + 1)):
            raise CommandError("answers_do_not_fit")
        # 5. Every source is one that exists, is in force and is what the
        # answer was drafted from.
        sections = [
            source
            for answer in payload.answers
            for source in answer.sources
            if isinstance(source, SectionSourcePayload)
        ]
        figures = [
            source
            for answer in payload.answers
            for source in answer.sources
            if isinstance(source, FigureSourcePayload)
        ]
        # A document is read once, through the documents piece's own
        # function: None for an id that is no document of this company.
        documents = {
            document_id: papers.read(document_id)
            for document_id in {source.document_id for source in sections}
        }
        # The data sheet for that home and month, as it is now. It is read
        # only for a sheet that cites a figure.
        sheet: dict[str, Figure] = (
            sheet_values(data_sheet(association_id, questionnaire.unit_id, period))
            if figures
            else {}
        )
        cited = []
        for source in sections:
            document = documents[source.document_id]
            # A section, by its number, of a document of that association.
            found = (
                None
                if document is None or document.association_id != association_id
                else document.section(source.section)
            )
            if found is None:
                raise CommandError("unknown_source")
            cited.append(found)
        # A name on the data sheet for that home and month: a figure that
        # is left out of that sheet is not one.
        if any(source.figure not in sheet for source in figures):
            raise CommandError("unknown_source")
        # A section an amendment has replaced by now, also one recorded
        # after the draft was made.
        if any(section.is_replaced for section in cited):
            raise CommandError("replaced_source")
        # An answer must not stand beside a figure it was not drafted from:
        # the value is, to the letter, what the data sheet gives now.
        if any(source.value != sheet[source.figure].value for source in figures):
            raise CommandError("figure_changed")
        # 6. A person has answered every question the draft could not.
        if any(answer.answer == PLACEHOLDER_ANSWER for answer in payload.answers):
            raise CommandError("placeholder_left")
        # 7. The sheet, with the caller as the one who finalized it.
        answer_sheet = insert_answer_sheet(payload, ctx, period, sheet)
        return FinalizeLenderQuestionnaireResult(answer_sheet_id=answer_sheet.id)


def insert_answer_sheet(
    payload: FinalizeLenderQuestionnairePayload,
    ctx: CommandContext,
    period: Period,
    sheet: dict[str, Figure],
) -> QuestionnaireAnswerSheet:
    """Insert the answer sheet, with the caller as the one who finalized
    it. Each figure source is stored with the figure's text and with its
    value, which the command has found to be the data sheet's, so that the
    sheet reads the same whatever is recorded later."""
    answers: list[dict[str, Any]] = []
    for answer in payload.answers:
        sources: list[dict[str, Any]] = []
        for given in answer.sources:
            if isinstance(given, SectionSourcePayload):
                sources.append(
                    {
                        "kind": "section",
                        "document_id": str(given.document_id),
                        "section": given.section,
                    }
                )
            else:
                figure = sheet[given.figure]
                sources.append(
                    {
                        "kind": "figure",
                        "figure": figure.name,
                        "text": figure.text,
                        "value": figure.value,
                    }
                )
        answers.append(
            {
                "question": answer.question,
                "label": answer.label,
                "answer": answer.answer,
                "value": answer.value,
                "sources": sources,
            }
        )
    return QuestionnaireAnswerSheet.objects.create(
        company_id=ctx.company_id,
        questionnaire_id=payload.questionnaire_id,
        as_of_period_id=period.id,
        answers=answers,
        finalized_by_type=ctx.actor.type,
        finalized_by_id=ctx.actor.id,
    )
