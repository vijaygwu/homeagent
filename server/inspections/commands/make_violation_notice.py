"""make_violation_notice: make a letter to the owner of a home, from the
violation's findings and the rule's own section.

The notice is the letter as it was made: it is stored whole and never
changed. `notice_letter` writes it, from the rule line that stands now. A
person makes the letter they read: a staff member's call hands back the
digest the draft's reading gave, and a notice that would be another, since
a finding, a rule line or an amendment was recorded meanwhile, is refused.
The product sends nothing."""

import datetime
from typing import Annotated, Self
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
    IsoDate,
    register,
)
from inspections.models import Violation, ViolationNotice, ViolationNoticeSighting
from inspections.rules import notice_draft, why_no_notice
from ledger.owner import lock_unit


class MakeViolationNoticePayload(CommandPayload):
    violation_id: UUID
    # The day the letter carries, and the day to put it right by.
    notice_date: IsoDate
    cure_by: IsoDate
    # The digest the draft's reading gave: of the letter and of its
    # photograph's id. A staff member's call holds it. The system actor's
    # holds none: the world's loader has read no draft.
    letter_sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")] | None = None

    @model_validator(mode="after")
    def _the_day_to_put_it_right_is_not_before_the_letter(self) -> Self:
        notice_date: datetime.date = self.notice_date
        if self.cure_by < notice_date:
            raise PydanticCustomError(
                "cure_by_before_notice_date",
                "the day to put it right by is not before the notice's day",
            )
        return self


class MakeViolationNoticeResult(BaseModel):
    notice_id: UUID
    number: int


@register
class MakeViolationNotice(Command):
    name = "make_violation_notice"
    Payload = MakeViolationNoticePayload
    Result = MakeViolationNoticeResult
    permission_roles = ADMIN_MANAGER
    # A person makes a notice. An agent may propose one and nothing more,
    # whatever level is set.
    agent_may_execute = False

    @staticmethod
    def references(
        payload: MakeViolationNoticePayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(Violation, payload.violation_id)]

    @staticmethod
    def association_of(payload: MakeViolationNoticePayload) -> UUID | None:
        association_id: UUID = Violation.objects.values_list(
            "association_id", flat=True
        ).get(pk=payload.violation_id)
        return association_id

    @staticmethod
    def handle(
        payload: MakeViolationNoticePayload, ctx: CommandContext
    ) -> MakeViolationNoticeResult:
        violation = Violation.objects.get(pk=payload.violation_id)
        lock_unit(violation.unit_id)
        refusal = why_no_notice(violation, payload.notice_date, payload.cure_by)
        if refusal is not None:
            raise CommandError(refusal)
        draft = notice_draft(violation, payload.notice_date, payload.cure_by)
        # A digest that is given is held, whoever gives it, and only the
        # system actor may give none.
        if payload.letter_sha256 is None:
            if ctx.actor.type != "system":
                raise CommandError("draft_changed")
        elif payload.letter_sha256 != draft.letter_sha256:
            raise CommandError("draft_changed")
        notice = ViolationNotice.objects.create(
            company_id=ctx.company_id,
            violation_id=violation.id,
            number=draft.number,
            notice_date=payload.notice_date,
            cure_by=payload.cure_by,
            rule_id=draft.rule_id,
            letter=draft.letter,
            photograph_id=draft.photograph_id,
            made_by_type=ctx.actor.type,
            made_by_id=ctx.actor.id,
        )
        # Which sightings the notice reports is stored, one row each, and
        # read from no order of ids across two tables.
        ViolationNoticeSighting.objects.bulk_create(
            ViolationNoticeSighting(
                company_id=ctx.company_id, notice_id=notice.id, finding_id=finding_id
            )
            for finding_id in draft.finding_ids
        )
        return MakeViolationNoticeResult(notice_id=notice.id, number=notice.number)
