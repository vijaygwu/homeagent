"""save_reserve_plan: work a reserve plan out from a closed month and from
what a person typed, and save it. Saving another adds a version. The
command posts nothing, bills nothing and changes nothing in the books, and
it takes no figure of the fund from its caller."""

from typing import Annotated, Self, cast
from uuid import UUID

from django.db import models
from django.db.models import Max
from pydantic import BaseModel, Field, StrictBool, field_validator, model_validator
from pydantic_core import PydanticCustomError

from actions.actor import CommandContext
from actions.registry import (
    ADMIN_MANAGER_ACCOUNTANT,
    Cents,
    Command,
    CommandError,
    CommandPayload,
    register,
)
from documents.models import MAX_NUMBER_LENGTH, Document
from ledger.types import Month, PositiveCents
from reserves.models import CONTENT_VERSION, MAX_NAME_LENGTH, ReservePlan
from reserves.projection import Inputs, Refused
from reserves.start import WorkedOut, worked_out
from tenancy.models import Association

WholeNumber = Annotated[int, Field(strict=True)]
# Hundredths of a percent a year, 0 to 20 percent.
YearlyRate = Annotated[int, Field(strict=True, ge=0, le=2_000)]
SectionNumber = Annotated[
    str, Field(min_length=1, max_length=MAX_NUMBER_LENGTH, pattern=r"^[A-Za-z0-9.]+$")
]


def _both_or_neither(document_id: UUID | None, section_number: str | None) -> None:
    if (document_id is None) != (section_number is None):
        raise PydanticCustomError(
            "half_a_source", "a source needs a document and a section, or neither"
        )


# No field of what follows has a default: what is missing is sent as null.


class ReserveComponent(CommandPayload):
    """A thing to be replaced."""

    name: Annotated[str, Field(min_length=1, max_length=80)]
    cost_cents: PositiveCents
    # The year whose dollars the cost is in.
    cost_year: WholeNumber
    due_year: WholeNumber
    # Null for a thing that is done once.
    every_years: Annotated[int, Field(strict=True, ge=1, le=50)] | None
    # Where the cost was read, both or neither.
    document_id: UUID | None
    section_number: SectionNumber | None
    # Whether that source says which year's dollars the cost is in, as the
    # person who typed it chose. Null exactly where there is no source.
    source_gives_cost_year: StrictBool | None

    @model_validator(mode="after")
    def _source_is_whole(self) -> Self:
        _both_or_neither(self.document_id, self.section_number)
        if (self.document_id is None) != (self.source_gives_cost_year is None):
            raise PydanticCustomError(
                "cost_year_basis",
                "source_gives_cost_year goes with a source, and only with one",
            )
        return self


class ReserveRaiseDues(CommandPayload):
    from_year: WholeNumber
    # A year; null for the least that does it.
    yearly_cents: Cents | None


class ReserveSpecialAssessment(CommandPayload):
    year: WholeNumber
    # Null for the least that does it.
    amount_cents: Cents | None
    # The section that speaks of one, both or neither. It changes nothing.
    document_id: UUID | None
    section_number: SectionNumber | None

    @model_validator(mode="after")
    def _source_is_whole(self) -> Self:
        _both_or_neither(self.document_id, self.section_number)
        return self


class ReserveWait(CommandPayload):
    until_year: WholeNumber
    # What waiting adds to the cost, in dollars of that year.
    added_cents: Cents


class ReserveAssumptions(CommandPayload):
    """What a person typed, in the order a plan stores it."""

    last_year: Annotated[int, Field(strict=True, ge=2000, le=2150)]
    # The least the board wants the fund to end a year with, or null.
    floor_cents: Cents | None
    contribution_yearly_cents: Cents
    contribution_change_bps: YearlyRate
    interest_bps: YearlyRate
    cost_change_bps: YearlyRate
    components: Annotated[list[ReserveComponent], Field(min_length=1, max_length=40)]
    # The place in `components`, from 0, of the thing asked about.
    question: WholeNumber
    raise_dues: ReserveRaiseDues | None
    special_assessment: ReserveSpecialAssessment | None
    wait: ReserveWait | None

    @field_validator("components")
    @classmethod
    def _names_differ(cls, value: list[ReserveComponent]) -> list[ReserveComponent]:
        if len({component.name.casefold() for component in value}) != len(value):
            raise PydanticCustomError("repeated_name", "two things have one name")
        return value

    def inputs(self) -> Inputs:
        """The assumptions alone, as a plan stores them."""
        return cast(
            Inputs,
            self.model_dump(mode="json", include=set(ReserveAssumptions.model_fields)),
        )


class SaveReservePlanPayload(ReserveAssumptions):
    association_id: UUID
    # The closed month the plan starts from.
    period: Month
    name: Annotated[str, Field(min_length=1, max_length=MAX_NAME_LENGTH)]


class SaveReservePlanResult(BaseModel):
    # The plan is not here: a command's result is stored a second time, and
    # the plan is read through its own endpoint.
    reserve_plan_id: UUID
    version: int


def insert_plan(
    payload: SaveReservePlanPayload,
    ctx: CommandContext,
    worked: WorkedOut,
    version: int,
) -> ReservePlan:
    """Insert the plan under `version`, with the caller as the one who made
    it."""
    return ReservePlan.objects.create(
        company_id=ctx.company_id,
        association_id=payload.association_id,
        period=worked.period,
        version=version,
        name=payload.name,
        content_version=CONTENT_VERSION,
        content=worked.plan,
        made_by_type=ctx.actor.type,
        made_by_id=ctx.actor.id,
    )


@register
class SaveReservePlan(Command):
    name = "save_reserve_plan"
    Payload = SaveReservePlanPayload
    Result = SaveReservePlanResult
    permission_roles = ADMIN_MANAGER_ACCOUNTANT
    # A plan is what a person puts before a board: an agent can propose one
    # and no more.
    agent_may_execute = False

    @staticmethod
    def references(
        payload: SaveReservePlanPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        named: list[ReserveComponent | ReserveSpecialAssessment] = [*payload.components]
        if payload.special_assessment is not None:
            named.append(payload.special_assessment)
        documents = dict.fromkeys(
            item.document_id for item in named if item.document_id is not None
        )
        return [
            (Association, payload.association_id),
            *((Document, document_id) for document_id in documents),
        ]

    @staticmethod
    def association_of(payload: SaveReservePlanPayload) -> UUID | None:
        return payload.association_id

    @staticmethod
    def handle(
        payload: SaveReservePlanPayload, ctx: CommandContext
    ) -> SaveReservePlanResult:
        association_id = payload.association_id
        try:
            worked = worked_out(association_id, payload.period, payload.inputs())
        except Refused as refused:
            raise CommandError(refused.code) from refused
        # Two calls for one association take turns from here: the second
        # waits, then finds the first one's plan and takes the next version.
        # The lock is the no-key kind, so it does not block inserts that
        # reference the row.
        Association.objects.select_for_update(no_key=True).get(pk=association_id)
        latest = ReservePlan.objects.filter(association_id=association_id).aggregate(
            latest=Max("version")
        )["latest"]
        plan = insert_plan(payload, ctx, worked, (latest or 0) + 1)
        return SaveReservePlanResult(reserve_plan_id=plan.id, version=plan.version)
