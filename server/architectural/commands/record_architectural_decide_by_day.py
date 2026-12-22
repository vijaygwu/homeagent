"""record_architectural_decide_by_day: give an architectural request the day
it is to be decided by (docs/specs/m2-3-architectural-requests.md).

A person read the limit in the association's documents and counted: nothing
here works a day out or checks one against a document. The day is a row of
its own, and of several rows of one request the one recorded last stands
(`architectural/due.py`). It marks the request and orders the list, and it
decides nothing.

Only a person records one: an agent may propose it and no more, whatever
level is set, and the system actor is refused.
"""

import datetime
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
    register,
)
from architectural.commands import association_of_request, lock_login, person
from architectural.models import ArchitecturalDecideBy, ArchitecturalRequest
from architectural.status import records_of, request_status


class RecordArchitecturalDecideByDayPayload(CommandPayload):
    request_id: UUID
    day: IsoDate


class RecordArchitecturalDecideByDayResult(BaseModel):
    decide_by_id: UUID


@register
class RecordArchitecturalDecideByDay(Command):
    name = "record_architectural_decide_by_day"
    Payload = RecordArchitecturalDecideByDayPayload
    Result = RecordArchitecturalDecideByDayResult
    permission_roles = ADMIN_MANAGER
    agent_may_execute = False

    @staticmethod
    def references(
        payload: RecordArchitecturalDecideByDayPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(ArchitecturalRequest, payload.request_id)]

    @staticmethod
    def association_of(payload: RecordArchitecturalDecideByDayPayload) -> UUID | None:
        return association_of_request(payload.request_id)

    @staticmethod
    def handle(
        payload: RecordArchitecturalDecideByDayPayload, ctx: CommandContext
    ) -> RecordArchitecturalDecideByDayResult:
        staff_id = person(ctx)
        request = ArchitecturalRequest.objects.get(pk=payload.request_id)
        lock_login(request.portal_user_id)
        if request_status(records_of([request.id])[request.id]) != "waiting":
            raise CommandError("already_decided")
        # The day before is the reader's own date, where it is behind UTC's.
        if payload.day < request.sent_on - datetime.timedelta(days=1):
            raise CommandError("decide_by_before_sent")
        row = ArchitecturalDecideBy.objects.create(
            company_id=ctx.company_id,
            request_id=request.id,
            association_id=request.association_id,
            day=payload.day,
            staff_user_id=staff_id,
        )
        return RecordArchitecturalDecideByDayResult(decide_by_id=row.id)
