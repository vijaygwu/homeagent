"""request_sheet_reading: a person asks for an association's documents to be
read for its rule sheet (docs/specs/m5-1-association-onboarding.md, "Tables
and commands").

It is a control command: a reading starts by a person's press alone, since it
can cost money. While the stand-in is on the documents are read here, before
the call ends (onboarding/reading_at_once.py), whoever sent it and from
where; while it is off the request waits for the runner.
"""

from uuid import UUID

from django.db import models
from pydantic import BaseModel

from actions.actor import CommandContext
from actions.registry import (
    ADMIN_MANAGER,
    Command,
    CommandError,
    CommandPayload,
    register,
)
from onboarding import standing
from onboarding.commands import person
from onboarding.models import SheetRequest
from onboarding.reading_at_once import read_at_once
from tenancy.models import Association


class RequestSheetReadingPayload(CommandPayload):
    association_id: UUID


class RequestSheetReadingResult(BaseModel):
    request_id: UUID


@register
class RequestSheetReading(Command):
    name = "request_sheet_reading"
    Payload = RequestSheetReadingPayload
    Result = RequestSheetReadingResult
    permission_roles = ADMIN_MANAGER
    agent_may_execute = False

    @staticmethod
    def references(
        payload: RequestSheetReadingPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(Association, payload.association_id)]

    @staticmethod
    def association_of(payload: RequestSheetReadingPayload) -> UUID | None:
        return payload.association_id

    @staticmethod
    def handle(
        payload: RequestSheetReadingPayload, ctx: CommandContext
    ) -> RequestSheetReadingResult:
        staff_id = person(ctx)
        association_id = payload.association_id
        # 1. Two presses at once take turns: the second waits here, and then
        # finds the first one's request.
        standing.lock_association(association_id)
        # 2. There is something to read.
        documents = standing.document_ids(association_id)
        if not documents:
            raise CommandError("nothing_to_read")
        # 3. And nobody is reading it.
        if standing.waits_for_an_answer(association_id):
            raise CommandError("already_asked")
        # 4. And another reading could give something the last did not.
        if standing.is_read_already(association_id):
            raise CommandError("already_read")
        model, prompt_version = standing.asked_of()
        request = SheetRequest.objects.create(
            company_id=ctx.company_id,
            association_id=association_id,
            staff_user_id=staff_id,
            document_ids=documents,
            model=model,
            prompt_version=prompt_version,
        )
        # Whatever becomes of the reading, the request is stored.
        read_at_once(ctx.company_id, request.id)
        return RequestSheetReadingResult(request_id=request.id)
