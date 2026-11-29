"""Read endpoints for work (docs/specs/m2-2-work-in-view.md): a board of
every association, and the queue of what waits for a person, by kind.
Nothing here changes a row, and every role may read both.

An association is mine for a staff member when a StaffAssignment links the
two. A scope is `mine`, which holds the items of my associations and the
items of no association, or `all`, which holds every item of the company.
"""

import datetime
from typing import Any, Literal
from uuid import UUID

from ninja import Query, Router, Schema, Status

from accounts.auth import StaffRequest, StaffSessionAuth
from ledger.api import DetailOut
from tenancy.models import Association, StaffAssignment
from work.items import Item, Scope, queue, tally

router = Router()

_NOT_FOUND = {"detail": "not found"}

ScopeName = Literal["mine", "all"]
WorkKind = Literal[
    "proposal",
    "invoice_email",
    "bill_to_approve",
    "bill_to_pay",
    "bank_to_reconcile",
    "month_to_close",
    "packet_to_make",
]
TargetPage = Literal[
    "invoices",
    "audit",
    "bills",
    "bank",
    "trial-balance",
    "board-packets",
    "questionnaire",
    "board-reports",
]
# The pages of an association: a target of one of these names it. A
# questionnaire's page is a page of the company, as the inbox is.
_ASSOCIATION_PAGES = (
    "bills",
    "bank",
    "trial-balance",
    "board-packets",
    "board-reports",
)


class BoardParams(Schema):
    # Absent means `mine` for a staff member with at least one association
    # and `all` for one with none.
    scope: ScopeName | None = None


class BoardItemOut(Schema):
    association_id: UUID
    name: str
    # Whether the association is assigned to the staff member who asks.
    mine: bool
    # `waiting` with at least one item; otherwise `no_books` with no month;
    # otherwise `clear`.
    state: Literal["waiting", "no_books", "clear"]
    # The number of its items.
    waiting: int
    # Each kind that has any, with how many.
    kinds: dict[WorkKind, int]
    # Its latest closed month, written YYYY-MM, or null.
    closed_through: str | None


class BoardOut(Schema):
    # The scope that was used.
    scope: ScopeName
    # Every association of the scope, by name and then id.
    items: list[BoardItemOut]
    # The number of items that belong to no association.
    unplaced: int


class QueueParams(Schema):
    scope: ScopeName | None = None
    # With it the scope is not looked at: the answer holds that
    # association's items alone.
    association_id: UUID | None = None


class WorkAssociationOut(Schema):
    id: UUID
    name: str


class TargetOut(Schema):
    """Where an item is worked: a page, and what its address needs. Null
    for what it has not."""

    page: TargetPage
    association_id: UUID | None
    # Written YYYY-MM.
    period: str | None
    bank_account_id: UUID | None
    status: Literal["open", "approved"] | None
    # The questionnaire whose page it is, for the page `questionnaire`.
    questionnaire_id: UUID | None


class WorkItemOut(Schema):
    """One thing that waits for a person: names and values, and no
    sentence."""

    # Null for an item of no association.
    association: WorkAssociationOut | None
    date: datetime.date
    title: str | None
    agent: str | None
    reason: str | None
    invoice_number: str | None
    amount_cents: int | None
    # Written YYYY-MM.
    period: str | None
    reconciliation: Literal["none", "stale"] | None
    target: TargetOut


class WorkKindOut(Schema):
    kind: WorkKind
    # Exact, however many items follow.
    count: int
    # The first 20, oldest date first and then by id.
    items: list[WorkItemOut]


class QueueOut(Schema):
    # The scope that was used; `all` when an association was asked for.
    scope: ScopeName
    # The association that was asked for, or null.
    association: WorkAssociationOut | None
    # The seven kinds, in order.
    kinds: list[WorkKindOut]


def _mine(request: StaffRequest) -> frozenset[UUID]:
    """The associations assigned to the staff member who asks."""
    return frozenset(
        StaffAssignment.objects.filter(staff_user_id=request.auth.id).values_list(
            "association_id", flat=True
        )
    )


def _scope(asked: str | None, mine: frozenset[UUID]) -> tuple[str, Scope]:
    """The scope to use, by its name and as the items read it. With none
    asked for it is `mine` for a staff member with at least one association
    and `all` for one with none."""
    name = asked or ("mine" if mine else "all")
    if name == "mine":
        return name, Scope(association_ids=mine, unplaced=True)
    return name, Scope(association_ids=None, unplaced=True)


@router.get("/work/board", auth=StaffSessionAuth(), response=BoardOut)
def board(request: StaffRequest, params: Query[BoardParams]) -> dict[str, Any]:
    """Every association of the scope, each with what waits there."""
    mine = _mine(request)
    name, scope = _scope(params.scope, mine)
    associations = Association.objects.order_by("name", "id")
    if scope.association_ids is not None:
        associations = associations.filter(pk__in=scope.association_ids)
    counted = tally(scope)
    items = []
    for association_id, association_name in associations.values_list("id", "name"):
        kinds = dict(counted.by_association.get(association_id, ()))
        waiting = sum(kinds.values())
        if waiting:
            state = "waiting"
        elif association_id not in counted.closed_through:
            state = "no_books"
        else:
            state = "clear"
        items.append(
            {
                "association_id": association_id,
                "name": association_name,
                "mine": association_id in mine,
                "state": state,
                "waiting": waiting,
                "kinds": kinds,
                "closed_through": counted.closed_through.get(association_id),
            }
        )
    return {"scope": name, "items": items, "unplaced": counted.unplaced}


def _item_out(item: Item, names: dict[UUID, str]) -> dict[str, Any]:
    association = (
        None
        if item.association_id is None
        else {"id": item.association_id, "name": names[item.association_id]}
    )
    return {
        "association": association,
        "date": item.date,
        "title": item.title,
        "agent": item.agent,
        "reason": item.reason,
        "invoice_number": item.invoice_number,
        "amount_cents": item.amount_cents,
        "period": item.period,
        "reconciliation": item.reconciliation,
        "target": {
            "page": item.page,
            # The inbox, a questionnaire's page and the audit log are pages
            # of the company.
            "association_id": item.association_id
            if item.page in _ASSOCIATION_PAGES
            else None,
            "period": item.period if item.page in ("bank", "trial-balance") else None,
            "bank_account_id": item.bank_account_id,
            "status": item.status,
            "questionnaire_id": item.questionnaire_id,
        },
    }


@router.get(
    "/work/queue",
    auth=StaffSessionAuth(),
    response={200: QueueOut, 404: DetailOut},
)
def work_queue(
    request: StaffRequest, params: Query[QueueParams]
) -> Status[dict[str, Any]]:
    """What waits for a person, by kind: each kind's count and its first
    20 items. An id that is not an association of the company answers
    404."""
    asked_for = None
    if params.association_id is not None:
        asked_for = (
            Association.objects.filter(pk=params.association_id)
            .values("id", "name")
            .first()
        )
        if asked_for is None:
            return Status(404, _NOT_FOUND)
        # That association's items alone, whatever the scope, and none of
        # no association.
        name = "all"
        scope = Scope(association_ids=frozenset({asked_for["id"]}), unplaced=False)
    else:
        name, scope = _scope(params.scope, _mine(request))
    kinds = queue(scope)
    names = dict(
        Association.objects.filter(
            pk__in={
                item.association_id
                for kind in kinds
                for item in kind.items
                if item.association_id is not None
            }
        ).values_list("id", "name")
    )
    return Status(
        200,
        {
            "scope": name,
            "association": asked_for,
            "kinds": [
                {
                    "kind": kind.kind,
                    "count": kind.count,
                    "items": [_item_out(item, names) for item in kind.items],
                }
                for kind in kinds
            ],
        },
    )
