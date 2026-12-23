"""Read endpoints of the reserve fund planner
(docs/specs/f1-reserve-fund-planner.md, "The readings"): where a plan can
start, a plan worked out and not saved, the plans saved for an association,
and one of them. Nothing here changes a row, writes an audit entry, takes a
lock or reads a clock.

The one that works a plan out is a POST that writes nothing: its body holds
up to forty things, too much for an address, and an address is logged.

A saved plan is answered as it was saved. What happened later is read
beside it, and stored nowhere.
"""

import datetime
from typing import Annotated, Any, Literal, cast
from uuid import UUID

from ninja import Query, Router, Schema, Status

from accounts.auth import StaffRequest, StaffSessionAuth
from audit import api as audit_api
from audit.api import ActorOut, iso_utc
from ledger.api import AssociationRef, DetailOut
from ledger.types import Month
from reserves.commands.save_reserve_plan import ReserveAssumptions
from reserves.models import ReservePlan
from reserves.projection import MAX_ROWS, Plan, Refused, first_row, year_rows
from reserves.start import (
    budget_of,
    closed_period,
    closed_periods,
    has_ledger,
    month_of,
    names_only_own_documents,
    since,
    sources_of,
    start_of,
    worked_out,
)
from tenancy.models import Association

router = Router()

_NOT_FOUND = {"detail": "not_found"}
# The most plans the list sends.
LIST_LIMIT = 100


# --- The start --------------------------------------------------------------------


class ReserveBillOut(Schema):
    """The homes billed alike for the latest bill."""

    homes: int
    assessment_cents: int
    reserve_cents: int


class ReserveStartOut(Schema):
    # The closed month, written YYYY-MM, and its last day.
    period: str
    as_of: datetime.date
    # How many months of the fiscal year follow it, 0 to 11.
    months_left: int
    # Cash, plus what the operating fund owes, less what is owed to vendors,
    # is the balance.
    cash_cents: int
    owed_by_operating_cents: int
    owed_to_vendors_cents: int
    balance_cents: int
    # The fiscal year `as_of` is in, through that day.
    year_first_month: str
    year_billed_cents: int
    year_interest_cents: int
    year_spent_cents: int
    homes: int
    # `2025-12`, `2025-Q4` or `2025`; null where the books hold no bill.
    latest_bill: str | None
    bills_a_year: Literal[12, 4, 1] | None
    # Null also where not every home was billed for the latest bill.
    bills: list[ReserveBillOut] | None


class ReserveBudgetOut(Schema):
    first_month: str
    contribution_cents: int


class ReserveYearOut(Schema):
    # The calendar year the fiscal year starts in.
    year: int
    first_month: str
    last_month: str
    months: int


class ReserveStartReading(Schema):
    # The closed months, the newest first.
    closed: list[str]
    # Null where no month is closed.
    start: ReserveStartOut | None
    # The budget of the fiscal year of the plan's first row. No plan stores
    # it.
    budget: ReserveBudgetOut | None
    # The thirty years a plan from this start can show.
    years: list[ReserveYearOut]


# --- The plan ---------------------------------------------------------------------


class ReserveComponentOut(Schema):
    name: str
    cost_cents: int
    cost_year: int
    due_year: int
    every_years: int | None
    document_id: UUID | None
    section_number: str | None
    source_gives_cost_year: bool | None


class ReserveRaiseDuesOut(Schema):
    from_year: int
    yearly_cents: int | None


class ReserveSpecialAssessmentOut(Schema):
    year: int
    amount_cents: int | None
    document_id: UUID | None
    section_number: str | None


class ReserveWaitOut(Schema):
    until_year: int
    added_cents: int


class ReserveInputsOut(Schema):
    """What was typed, as it was typed."""

    last_year: int
    floor_cents: int | None
    contribution_yearly_cents: int
    contribution_change_bps: int
    interest_bps: int
    cost_change_bps: int
    components: list[ReserveComponentOut]
    question: int
    raise_dues: ReserveRaiseDuesOut | None
    special_assessment: ReserveSpecialAssessmentOut | None
    wait: ReserveWaitOut | None


class ReserveWorkOut(Schema):
    # A place in the inputs' `components`, from 0.
    component: int
    cents: int


class ReserveYearCentsOut(Schema):
    year: int
    cents: int


class ReserveProjectedYearOut(ReserveYearOut):
    opening_cents: int
    interest_cents: int
    contribution_cents: int
    # What an option adds.
    added_cents: int
    work: list[ReserveWorkOut]
    work_cents: int
    closing_cents: int
    # The opening less the work: whether it could be paid on the first day.
    before_dues_cents: int
    state: Literal["ok", "below_floor", "below_zero"]
    depends_on_timing: bool


class ReserveAnswerOut(Schema):
    component: int
    year: int
    state: Literal[
        "not_covered_before",
        "not_covered",
        "covered",
        "covered_with_special",
        "covered_with_dues",
    ]
    opening_cents: int
    work_cents: int
    closing_cents: int
    # What came in during that year.
    dues_cents: int
    interest_cents: int
    special_cents: int
    below_floor_cents: int | None
    earlier_below_zero: ReserveYearCentsOut | None
    earlier_below_floor: ReserveYearCentsOut | None
    later_below_zero: ReserveYearCentsOut | None
    later_below_floor: ReserveYearCentsOut | None
    # The other things done in that year.
    also: list[int]


class ReserveProjectionOut(Schema):
    years: list[ReserveProjectedYearOut]
    lowest: ReserveYearCentsOut | None
    answer: ReserveAnswerOut | None
    # The things due after the last year.
    not_counted: list[int]


class ReservePartOut(Schema):
    homes: int
    assessment_cents: int
    # One bill of a raise's first year, or the one special assessment.
    part_cents: int
    through_last_year_cents: int


class ReserveChargeOut(ReserveProjectionOut):
    # What was typed or worked out, and what the homes' parts add up to.
    asked_cents: int | None
    counted_cents: int | None
    # Whether the least that does it was asked for.
    worked_out: bool
    # Why there is no least; the years are then empty.
    none: Literal["too_late", "out_of_reach"] | None
    parts: list[ReservePartOut] | None


class ReserveWaitingOut(ReserveProjectionOut):
    cost_before_cents: int
    cost_after_cents: int
    more_cents: int
    by_cost_change_cents: int
    by_waiting_cents: int


class ReservePlanOut(Schema):
    inputs: ReserveInputsOut
    start: ReserveStartOut
    as_it_is: ReserveProjectionOut
    raise_dues: ReserveChargeOut | None
    special_assessment: ReserveChargeOut | None
    wait: ReserveWaitingOut | None


class ReserveSourceOut(Schema):
    """A section the inputs name, as the documents hold it today."""

    document_id: UUID
    section_number: str
    kind: str
    title: str
    heading: str
    body: str
    # An amendment now stands in its place.
    replaced: bool


class WorkOutReservePlanBody(ReserveAssumptions):
    """The command's payload without the association and the name."""

    period: Month


class ReservePlanWorkedOut(Schema):
    plan: ReservePlanOut
    sources: list[ReserveSourceOut]


class ReservePlanRefusedOut(Schema):
    detail: str
    # `components.` with a place, `raise_dues`, `special_assessment`,
    # `wait`, or null.
    about: str | None


class ReservePlanItemOut(Schema):
    id: UUID
    # From 1, within the association.
    version: int
    name: str
    # The closed month it starts from, written YYYY-MM.
    period: str
    # The label is a staff member's, read when this is asked.
    made_by: ActorOut
    # ISO 8601 in UTC with six microsecond digits.
    made_at: str


class ReservePlanList(Schema):
    # The newest first, at most 100.
    items: list[ReservePlanItemOut]


class ReserveYearSinceOut(Schema):
    year: int
    came_in_cents: int
    interest_cents: int
    spent_cents: int
    closing_cents: int
    # The ledger's closing less the one of the plan as it is.
    closing_less_plan_cents: int


class ReserveSinceOut(Schema):
    # The latest closed month, and what the fund held on its last day.
    closed_through: str
    balance_cents: int
    # The years of the plan whose last month is closed.
    years: list[ReserveYearSinceOut]


class ReservePlanReading(ReservePlanItemOut):
    association: AssociationRef
    plan: ReservePlanOut
    sources: list[ReserveSourceOut]
    since: ReserveSinceOut


# --- The endpoints ------------------------------------------------------------------


@router.get(
    "/associations/{association_id}/reserve-plan-start",
    auth=StaffSessionAuth(),
    response={200: ReserveStartReading, 404: DetailOut, 422: DetailOut},
)
def reserve_plan_start(
    request: StaffRequest,
    association_id: UUID,
    period: Annotated[Month | None, Query()] = None,
) -> Status[dict[str, Any]]:
    """What the reserve fund held at the end of a closed month, the latest
    where none is asked, and the years a plan from it can show."""
    if not Association.objects.filter(pk=association_id).exists():
        return Status(404, _NOT_FOUND)
    if not has_ledger(association_id):
        return Status(422, {"detail": "not_set_up"})
    closed = closed_periods(association_id)
    if period is None:
        month = closed[0] if closed else None
    else:
        month = next(
            (each for each in closed if month_of(each.first_day) == period), None
        )
        if month is None:
            try:
                month = closed_period(association_id, period)
            except Refused as refused:
                return Status(422, {"detail": refused.code})
    months = [month_of(each.first_day) for each in closed]
    if month is None:
        return Status(
            200, {"closed": months, "start": None, "budget": None, "years": []}
        )
    start = start_of(association_id, month)
    return Status(
        200,
        {
            "closed": months,
            "start": start,
            "budget": budget_of(association_id, first_row(start)),
            "years": year_rows(start, MAX_ROWS),
        },
    )


@router.post(
    "/associations/{association_id}/reserve-plans/work-out",
    auth=StaffSessionAuth(),
    response={200: ReservePlanWorkedOut, 404: DetailOut, 422: ReservePlanRefusedOut},
)
def work_out_reserve_plan(
    request: StaffRequest, association_id: UUID, body: WorkOutReservePlanBody
) -> Status[dict[str, Any]]:
    """The plan `save_reserve_plan` would save for the same inputs, or the
    same refusal. It saves nothing and writes nothing."""
    inputs = body.inputs()
    # An association or a document that is not this company's, or does not
    # exist: the answer does not tell which.
    if not Association.objects.filter(
        pk=association_id
    ).exists() or not names_only_own_documents(inputs):
        return Status(404, _NOT_FOUND)
    try:
        worked = worked_out(association_id, body.period, inputs)
    except Refused as refused:
        return Status(422, {"detail": refused.code, "about": refused.about})
    return Status(200, {"plan": worked.plan, "sources": sources_of(inputs)})


def _items(plans: list[ReservePlan]) -> list[dict[str, Any]]:
    """The plans as the list shows them, with one statement for the labels
    of the staff members among their makers."""
    labels = audit_api.staff_labels(
        plan.made_by_id
        for plan in plans
        if plan.made_by_type == "staff" and plan.made_by_id is not None
    )
    return [
        {
            "id": plan.id,
            "version": plan.version,
            "name": plan.name,
            "period": month_of(plan.period.first_day),
            "made_by": {
                "type": plan.made_by_type,
                "id": plan.made_by_id,
                "label": (
                    labels.get(plan.made_by_id)
                    if plan.made_by_type == "staff" and plan.made_by_id is not None
                    else None
                ),
            },
            "made_at": iso_utc(plan.created_at),
        }
        for plan in plans
    ]


@router.get(
    "/associations/{association_id}/reserve-plans",
    auth=StaffSessionAuth(),
    response={200: ReservePlanList, 404: DetailOut},
)
def list_reserve_plans(
    request: StaffRequest, association_id: UUID
) -> Status[dict[str, Any]]:
    """The plans saved for an association, the newest first."""
    if not Association.objects.filter(pk=association_id).exists():
        return Status(404, _NOT_FOUND)
    plans = list(
        ReservePlan.objects.filter(association_id=association_id)
        .select_related("period")
        .defer("content")
        .order_by("-version")[:LIST_LIMIT]
    )
    return Status(200, {"items": _items(plans)})


@router.get(
    "/reserve-plans/{reserve_plan_id}",
    auth=StaffSessionAuth(),
    response={200: ReservePlanReading, 404: DetailOut},
)
def reserve_plan(
    request: StaffRequest, reserve_plan_id: UUID
) -> Status[dict[str, Any]]:
    """One plan as it was saved, the sections it names as they are today,
    and what the books have shown since."""
    saved = (
        ReservePlan.objects.select_related("association", "period")
        .filter(pk=reserve_plan_id)
        .first()
    )
    if saved is None:
        return Status(404, _NOT_FOUND)
    plan = cast(Plan, saved.content)
    return Status(
        200,
        {
            **_items([saved])[0],
            "association": {
                "id": saved.association_id,
                "name": saved.association.name,
            },
            "plan": plan,
            "sources": sources_of(plan["inputs"]),
            "since": since(saved.association_id, plan),
        },
    )
