"""record_architectural_decide_by_day: give an architectural request the day
it is to be decided by (docs/specs/m2-3-architectural-requests.md).

A person read the limit in the association's documents and counted, or read
the sentence under which the agent proposed the day it worked out: nothing
here works a day out or checks one against a document. The day is a row of
its own, and of several rows of one request the one recorded last stands
(`architectural/due.py`). It marks the request and orders the list, and it
decides nothing.

Only a person records one: an agent may propose it and no more, whatever
level is set, and the system actor is refused. What it proposes says that no
day was recorded, so that approving it takes the place of no day a person
recorded in the meantime (docs/specs/m4-8-architectural-request-agent.md).
"""

import datetime
from typing import Any
from uuid import UUID

from django.db import models
from pydantic import BaseModel, SerializerFunctionWrapHandler, model_serializer

from actions.actor import CommandContext
from actions.registry import (
    ADMIN_MANAGER,
    Command,
    CommandError,
    CommandPayload,
    IsoDate,
    register,
)
from architectural import due
from architectural.commands import association_of_request, lock_login, person
from architectural.models import ArchitecturalDecideBy, ArchitecturalRequest
from architectural.status import records_of, request_status

# The fields the payload gained after calls were stored. Whoever adds a field
# here adds its name to this list.
LATER_FIELDS = ("none_recorded",)


class RecordArchitecturalDecideByDayPayload(CommandPayload):
    request_id: UUID
    day: IsoDate
    # Whether the day is for a request with none. The agent alone sets it,
    # and the page never does: a person may record a day after another.
    none_recorded: bool | None = None

    @model_serializer(mode="wrap")
    def _as_stored(self, handler: SerializerFunctionWrapHandler) -> dict[str, Any]:
        """What is stored and hashed: a later field is left out where it is
        not given, so that an earlier call keeps its hash (due day rule
        3)."""
        dumped: dict[str, Any] = handler(self)
        for name in LATER_FIELDS:
            if dumped.get(name) is None:
                dumped.pop(name, None)
        return dumped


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
        if payload.none_recorded and due.row_of(request.id) is not None:
            raise CommandError("day_recorded_meanwhile")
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
