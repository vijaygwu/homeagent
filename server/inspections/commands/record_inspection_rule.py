"""record_inspection_rule: say that one section of one of an association's
documents is the rule for one kind.

A rule line is recorded once and never changed: a newer line of the same
kind is another row, and the row recorded last stands. A line that is not
in force withdraws the kind's rule. A line equal to the one that stands is
not refused."""

from typing import Annotated, Literal, Self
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
from documents.models import Document, DocumentSection
from inspections.kinds import TRASH_CONTAINERS
from inspections.models import (
    FIRST_WEEKDAY,
    LAST_WEEKDAY,
    MAX_SECTION_NUMBER_LENGTH,
    InspectionRule,
)
from tenancy.models import Association


class RecordInspectionRulePayload(CommandPayload):
    association_id: UUID
    kind: Literal["lawn", "trash_containers", "vehicles", "weeds", "mildew", "mailbox"]
    document_id: UUID
    section_number: Annotated[
        str, Field(min_length=1, max_length=MAX_SECTION_NUMBER_LENGTH)
    ]
    # The day the containers are collected, 0 for Monday to 6 for Sunday:
    # given exactly when the kind is trash containers.
    pickup_weekday: (
        Annotated[int, Field(strict=True, ge=FIRST_WEEKDAY, le=LAST_WEEKDAY)] | None
    ) = None
    # False withdraws the kind's rule line.
    in_force: Annotated[bool, Field(strict=True)]

    @model_validator(mode="after")
    def _a_pickup_day_goes_with_trash_containers(self) -> Self:
        if self.kind == TRASH_CONTAINERS and self.pickup_weekday is None:
            raise PydanticCustomError(
                "pickup_weekday_required",
                "a rule for trash containers names the day they are collected",
            )
        if self.kind != TRASH_CONTAINERS and self.pickup_weekday is not None:
            raise PydanticCustomError(
                "pickup_weekday_not_allowed",
                "only a rule for trash containers names a pickup day",
            )
        return self


class RecordInspectionRuleResult(BaseModel):
    rule_id: UUID


@register
class RecordInspectionRule(Command):
    name = "record_inspection_rule"
    Payload = RecordInspectionRulePayload
    Result = RecordInspectionRuleResult
    permission_roles = ADMIN_MANAGER
    # Which section is the rule is a person's to say. An agent may propose
    # a rule line and nothing more, whatever level is set.
    agent_may_execute = False

    @staticmethod
    def references(
        payload: RecordInspectionRulePayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(Association, payload.association_id), (Document, payload.document_id)]

    @staticmethod
    def association_of(payload: RecordInspectionRulePayload) -> UUID | None:
        return payload.association_id

    @staticmethod
    def handle(
        payload: RecordInspectionRulePayload, ctx: CommandContext
    ) -> RecordInspectionRuleResult:
        document = Document.objects.get(pk=payload.document_id)
        if document.association_id != payload.association_id:
            raise CommandError("wrong_association")
        if not DocumentSection.objects.filter(
            document_id=document.id, number=payload.section_number
        ).exists():
            raise CommandError("no_such_section")
        # One row, with the caller as the one who recorded it. Nothing is
        # locked: a newer line is a new row.
        rule = InspectionRule.objects.create(
            company_id=ctx.company_id,
            association_id=payload.association_id,
            kind=payload.kind,
            document_id=document.id,
            section_number=payload.section_number,
            pickup_weekday=payload.pickup_weekday,
            in_force=payload.in_force,
            recorded_by_type=ctx.actor.type,
            recorded_by_id=ctx.actor.id,
        )
        return RecordInspectionRuleResult(rule_id=rule.id)
