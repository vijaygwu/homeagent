"""close_violation: end a violation.

A violation is put right by a later photograph of the home, which a
person judges, or it is withdrawn, with a reason, where it was recorded by
mistake. It is closed once and never opened again: a later finding of the
same kind on the same home opens a new one."""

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
from inspections.models import (
    CURED,
    MAX_NOTE_LENGTH,
    WITHDRAWN,
    InspectionPhotograph,
    Violation,
    ViolationClosing,
)
from inspections.rules import why_not_to_close
from ledger.owner import lock_unit


class CloseViolationPayload(CommandPayload):
    violation_id: UUID
    reason: Literal["cured", "withdrawn"]
    # The photograph that shows it put right: given exactly when the
    # reason is `cured`.
    photograph_id: UUID | None = None
    # Why it is withdrawn, and whatever a person adds to a cure.
    note: Annotated[str, Field(max_length=MAX_NOTE_LENGTH)] = ""

    @model_validator(mode="after")
    def _a_cure_names_a_photograph_and_a_withdrawal_says_why(self) -> Self:
        if self.reason == CURED and self.photograph_id is None:
            raise PydanticCustomError(
                "photograph_required",
                "a violation is put right by a photograph that shows it",
            )
        if self.reason == WITHDRAWN and self.photograph_id is not None:
            raise PydanticCustomError(
                "photograph_not_allowed", "a withdrawn violation names no photograph"
            )
        if self.reason == WITHDRAWN and self.note == "":
            raise PydanticCustomError("note_required", "a withdrawn violation says why")
        return self


class CloseViolationResult(BaseModel):
    closing_id: UUID


@register
class CloseViolation(Command):
    name = "close_violation"
    Payload = CloseViolationPayload
    Result = CloseViolationResult
    permission_roles = ADMIN_MANAGER
    # A person decides that a violation is over. An agent may propose a
    # closing and nothing more, whatever level is set.
    agent_may_execute = False

    @staticmethod
    def references(
        payload: CloseViolationPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        named: list[tuple[type[models.Model], UUID]] = [
            (Violation, payload.violation_id)
        ]
        if payload.photograph_id is not None:
            named.append((InspectionPhotograph, payload.photograph_id))
        return named

    @staticmethod
    def association_of(payload: CloseViolationPayload) -> UUID | None:
        association_id: UUID = Violation.objects.values_list(
            "association_id", flat=True
        ).get(pk=payload.violation_id)
        return association_id

    @staticmethod
    def handle(
        payload: CloseViolationPayload, ctx: CommandContext
    ) -> CloseViolationResult:
        violation = Violation.objects.get(pk=payload.violation_id)
        lock_unit(violation.unit_id)
        photograph = (
            None
            if payload.photograph_id is None
            else InspectionPhotograph.objects.select_related("round").get(
                pk=payload.photograph_id
            )
        )
        refusal = why_not_to_close(violation, payload.reason, photograph)
        if refusal is not None:
            raise CommandError(refusal)
        closing = ViolationClosing.objects.create(
            company_id=ctx.company_id,
            violation_id=violation.id,
            unit_id=violation.unit_id,
            kind=violation.kind,
            reason=payload.reason,
            photograph_id=payload.photograph_id,
            note=payload.note,
            closed_by_type=ctx.actor.type,
            closed_by_id=ctx.actor.id,
        )
        return CloseViolationResult(closing_id=closing.id)
