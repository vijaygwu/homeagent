"""record_inspection_finding: record what is seen on one photograph, of
one kind.

A finding needs a rule in force for its kind. Where the home has a
violation of that kind that is not closed, the finding is added to it.
Otherwise it opens one, which names the closing of the home's violation of
that kind before it. A finding is never changed: a wrong one is taken back
by closing its violation as withdrawn, and then the finding is taken
again, on the same photograph too."""

from typing import Annotated, Literal
from uuid import UUID

from django.db import models
from pydantic import BaseModel, Field

from actions.actor import CommandContext
from actions.registry import (
    ADMIN_MANAGER,
    Command,
    CommandError,
    CommandPayload,
    register,
)
from inspections import standing
from inspections.models import (
    MAX_OBSERVATION_LENGTH,
    InspectionFinding,
    InspectionPhotograph,
    Violation,
    ViolationClosing,
)
from inspections.rules import open_violation, why_no_finding
from ledger.owner import lock_unit


class RecordInspectionFindingPayload(CommandPayload):
    photograph_id: UUID
    kind: Literal["lawn", "trash_containers", "vehicles", "weeds", "mildew", "mailbox"]
    # What is seen and where, in one sentence.
    observation: Annotated[str, Field(min_length=1, max_length=MAX_OBSERVATION_LENGTH)]


class RecordInspectionFindingResult(BaseModel):
    finding_id: UUID
    violation_id: UUID
    # Whether the finding opened the violation, or was added to one.
    opened: bool


@register
class RecordInspectionFinding(Command):
    name = "record_inspection_finding"
    Payload = RecordInspectionFindingPayload
    Result = RecordInspectionFindingResult
    permission_roles = ADMIN_MANAGER
    # A person decides what a photograph shows. An agent may propose a
    # finding and nothing more, whatever level is set.
    agent_may_execute = False

    @staticmethod
    def references(
        payload: RecordInspectionFindingPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(InspectionPhotograph, payload.photograph_id)]

    @staticmethod
    def association_of(payload: RecordInspectionFindingPayload) -> UUID | None:
        association_id: UUID = InspectionPhotograph.objects.values_list(
            "round__association_id", flat=True
        ).get(pk=payload.photograph_id)
        return association_id

    @staticmethod
    def handle(
        payload: RecordInspectionFindingPayload, ctx: CommandContext
    ) -> RecordInspectionFindingResult:
        photograph = InspectionPhotograph.objects.select_related("round").get(
            pk=payload.photograph_id
        )
        lock_unit(photograph.unit_id)
        refusal = why_no_finding(photograph, payload.kind)
        if refusal is not None:
            raise CommandError(refusal)
        association_id = photograph.round.association_id
        rule = standing.rules_in_force(association_id)[payload.kind]
        violation = open_violation(photograph.unit_id, payload.kind)
        opened = violation is None
        if violation is None:
            # The closing of the home's latest violation of the kind, or
            # none for its first.
            previous = (
                ViolationClosing.objects.filter(
                    unit_id=photograph.unit_id, kind=payload.kind
                )
                .order_by("-violation_id")
                .first()
            )
            violation = Violation.objects.create(
                company_id=ctx.company_id,
                association_id=association_id,
                unit_id=photograph.unit_id,
                kind=payload.kind,
                previous_closing_id=None if previous is None else previous.id,
            )
        finding = InspectionFinding.objects.create(
            company_id=ctx.company_id,
            photograph_id=photograph.id,
            kind=payload.kind,
            rule_id=rule.id,
            observation=payload.observation,
            violation_id=violation.id,
            recorded_by_type=ctx.actor.type,
            recorded_by_id=ctx.actor.id,
        )
        return RecordInspectionFindingResult(
            finding_id=finding.id, violation_id=violation.id, opened=opened
        )
