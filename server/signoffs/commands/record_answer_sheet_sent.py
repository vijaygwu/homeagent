"""record_answer_sheet_sent: record that a finalized answer sheet was sent
to the lender: the day, the way and to whom, as a person states them.

The product sends nothing to anyone: the record is that person's word. A
row is never changed: a wrong one is put right by recording the right one
after it, which then stands. The sheet is read and not changed."""

from typing import Literal
from uuid import UUID

from django.db import models
from pydantic import BaseModel

from actions.actor import CommandContext
from actions.registry import (
    ADMIN_MANAGER,
    Command,
    CommandError,
    CommandPayload,
    IsoDate,
    Text,
    register,
)
from agents.models import QuestionnaireAnswerSheet
from signoffs.commands import recording_staff_id, utc_day
from signoffs.models import AnswerSheetDelivery

# The four ways of `signoffs.models.SENT_METHODS`, which a test holds this
# to.
SentMethod = Literal["email", "lender_portal", "fax", "mail"]


class RecordAnswerSheetSentPayload(CommandPayload):
    answer_sheet_id: UUID
    # The day it was sent. Any day from the day the sheet was finalized on:
    # a day in the future is accepted, as the ledger's commands accept one.
    sent_on: IsoDate
    method: SentMethod
    # To whom, as a person types it: 1 to 200 characters.
    sent_to: Text


class RecordAnswerSheetSentResult(BaseModel):
    delivery_id: UUID


@register
class RecordAnswerSheetSent(Command):
    name = "record_answer_sheet_sent"
    Payload = RecordAnswerSheetSentPayload
    Result = RecordAnswerSheetSentResult
    # As `finalize_lender_questionnaire`: who may sign what a lender is
    # told may say that it went out.
    permission_roles = ADMIN_MANAGER
    # What a lender was sent is what a person says they sent. An agent may
    # propose a record and nothing more, whatever level is set.
    agent_may_execute = False

    @staticmethod
    def references(
        payload: RecordAnswerSheetSentPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(QuestionnaireAnswerSheet, payload.answer_sheet_id)]

    @staticmethod
    def association_of(payload: RecordAnswerSheetSentPayload) -> UUID | None:
        # The association of the sheet's questionnaire.
        association_id: UUID = QuestionnaireAnswerSheet.objects.values_list(
            "questionnaire__association_id", flat=True
        ).get(pk=payload.answer_sheet_id)
        return association_id

    @staticmethod
    def handle(
        payload: RecordAnswerSheetSentPayload, ctx: CommandContext
    ) -> RecordAnswerSheetSentResult:
        # Only a person records: the system actor is refused as not
        # allowed, before anything is read.
        recorder_id = recording_staff_id(ctx)
        # A day before the sheet was finalized is refused: the day it was
        # finalized is the UTC day of the time its row holds, and no clock
        # is read.
        finalized_at = QuestionnaireAnswerSheet.objects.values_list(
            "created_at", flat=True
        ).get(pk=payload.answer_sheet_id)
        if payload.sent_on < utc_day(finalized_at):
            raise CommandError("sent_before_finalized")
        # One row, with the caller as the one who recorded it. Nothing is
        # locked: a later row is a new row.
        row = AnswerSheetDelivery.objects.create(
            company_id=ctx.company_id,
            answer_sheet_id=payload.answer_sheet_id,
            sent_on=payload.sent_on,
            method=payload.method,
            sent_to=payload.sent_to,
            recorded_by_id=recorder_id,
        )
        return RecordAnswerSheetSentResult(delivery_id=row.id)
