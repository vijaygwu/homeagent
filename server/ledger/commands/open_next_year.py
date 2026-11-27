"""open_next_year: give an association's ledger the twelve calendar months
after its last. It may be called while months of the current year are still
open, since January's charges are billed before December is closed, and
never leaves more than 24 months open at once."""

import datetime
from typing import Annotated
from uuid import UUID

from django.db import models
from pydantic import AfterValidator, BaseModel
from pydantic_core import PydanticCustomError

from actions.actor import CommandContext
from actions.registry import Command, CommandError, CommandPayload, register
from ledger.commands import ADMIN_ACCOUNTANT
from ledger.commands.set_up_ledger import (
    LAST_FIRST_PERIOD,
    PERIODS_CREATED,
    month_spans,
)
from ledger.models import Fund, Period
from ledger.types import Month
from tenancy.models import Association

# The most months that may be open when twelve more are added: with more
# than this, more than 24 would be open at once.
MAX_OPEN_BEFORE = 12


def _leaves_room_for_twelve_periods(value: str) -> str:
    """The rule `set_up_ledger` has: all twelve months must be inside the
    years a Month can name."""
    if value > LAST_FIRST_PERIOD:
        raise PydanticCustomError("first_period_too_late", "must be 2099-01 or earlier")
    return value


class OpenNextYearPayload(CommandPayload):
    association_id: UUID
    # The month the caller expects to be the first new one, so that two
    # callers who each mean "the next year" cannot open two.
    first_period: Annotated[Month, AfterValidator(_leaves_room_for_twelve_periods)]


class OpenNextYearResult(BaseModel):
    first_period_id: UUID
    # The number of months added, which is twelve.
    periods_created: int


@register
class OpenNextYear(Command):
    name = "open_next_year"
    Payload = OpenNextYearPayload
    Result = OpenNextYearResult
    permission_roles = ADMIN_ACCOUNTANT

    @staticmethod
    def references(
        payload: OpenNextYearPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(Association, payload.association_id)]

    @staticmethod
    def association_of(payload: OpenNextYearPayload) -> UUID | None:
        return payload.association_id

    @staticmethod
    def handle(payload: OpenNextYearPayload, ctx: CommandContext) -> OpenNextYearResult:
        association_id = payload.association_id
        # 1. Two calls for one association take turns: the second waits
        # here, then finds the first one's months. The lock is the no-key
        # kind, so it does not block inserts that reference the row.
        Association.objects.select_for_update(no_key=True).get(pk=association_id)
        # 2. No fund: the association has no ledger.
        if not Fund.objects.filter(association_id=association_id).exists():
            raise CommandError("not_set_up")
        # 3. The month named is the month after the ledger's last.
        spans = month_spans(payload.first_period, PERIODS_CREATED)
        latest = (
            Period.objects.filter(association_id=association_id)
            .order_by("-first_day")
            .values_list("last_day", flat=True)
            .first()
        )
        if latest is None:
            raise CommandError("not_set_up")
        if spans[0][0] != latest + datetime.timedelta(days=1):
            raise CommandError("not_next")
        # 4. No more than 24 months are ever open at once.
        open_periods = Period.objects.filter(
            association_id=association_id, status="open"
        ).count()
        if open_periods > MAX_OPEN_BEFORE:
            raise CommandError("too_many_open")
        # 5. The twelve months, open.
        periods = insert_periods(association_id, ctx, spans)
        return OpenNextYearResult(
            first_period_id=periods[0].id, periods_created=len(periods)
        )


def insert_periods(
    association_id: UUID,
    ctx: CommandContext,
    spans: list[tuple[datetime.date, datetime.date]],
) -> list[Period]:
    """Insert one open period for each first and last day of `spans`, in
    order, and return them."""
    return Period.objects.bulk_create(
        Period(
            company_id=ctx.company_id,
            association_id=association_id,
            first_day=first_day,
            last_day=last_day,
        )
        for first_day, last_day in spans
    )
