"""Read endpoints for work (docs/specs/m2-2-work-in-view.md): a board of
every association, and the queue of what waits for a person, by kind.
Nothing here changes a row, and every role may read both.

The board also says what waits by kind, over the associations of the scope
and the items of no association together, and the queue gives the bills of
a state as one line for each association, with how many
(docs/specs/u4-what-waits-first.md) and what they come to, and a proposal's
item says what the proposal is about
(docs/specs/u5-rows-that-name-the-thing.md).

An association is mine for a staff member when a StaffAssignment links the
two. A scope is `mine`, which holds the items of my associations and the
items of no association, or `all`, which holds every item of the company.

Two readings more say which association a person is in and how each one
stands (docs/specs/u1-the-association-in-view.md): one association for the
header above its tabs, and every association of the company for their
list. Each reads, every role may read both, and no figure or order of
either comes from a time a row was written or from the day's date.

And one reading for the shell: how many things wait beside six of its
links, one of them the sum of two figures, each the number its own page counts
(docs/specs/u5-rows-that-name-the-thing.md).
"""

import datetime
from collections import Counter
from collections.abc import Sequence
from typing import Any, Literal
from uuid import UUID

from django.db.models import Count
from ninja import Query, Router, Schema, Status

from accounts.auth import StaffRequest, StaffSessionAuth
from agents.api import emails_not_finished, questionnaires_not_finished
from agents.models import InboundEmail, LenderQuestionnaire
from architectural.models import ArchitecturalRequest
from architectural.status import requests_not_finished
from assistant.models import OwnerQuestion
from assistant.status import owner_questions_not_finished
from audit.things import ThingOut
from correspondence.models import OwnerEmail
from correspondence.status import owner_emails_not_finished
from ledger.api import MAX_SAFE_CENTS, DetailOut
from ledger.balances import closing_cash
from tenancy.models import Association, StaffAssignment
from vendorportal.models import VendorSubmission
from vendorportal.submissions import submissions_not_finished
from work.items import (
    KINDS,
    LINE_KINDS,
    PHOTOGRAPH_TO_LOOK_AT,
    BookMonths,
    Item,
    Scope,
    book_months,
    month_label,
    queue,
    tally,
)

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
    "violation_to_notice",
    "photograph_to_look_at",
    "owner_email",
    "owner_question",
    "vendor_submission",
    "architectural_request",
    "bill_to_check",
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
    "close",
    "inspections",
    "owner_email",
    "owner_question",
    "vendor_submission",
    "architectural_request",
    "rule_sheet",
    "track_record",
]
# The pages of an association: a target of one of these names it. A
# questionnaire's page is a page of the company, as the inbox and the agents'
# track record are, and so is
# an owner's email's, an owner's question's, a vendor's submission's and an
# architectural request's.
_ASSOCIATION_PAGES = (
    "bills",
    "bank",
    "trial-balance",
    "board-packets",
    "board-reports",
    "close",
    "inspections",
    "rule_sheet",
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
    # What waits by kind: the items of the scope's associations and the
    # items of no association together. A kind with none is no key.
    totals: dict[WorkKind, int]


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
    # The status the page opens on: of the bills, for the page `bills`; of
    # the violations, for the page `inspections` with no round; and of a
    # round's photographs, for the page `inspections` with a round alone.
    status: Literal["open", "approved", "to_notice", "needs_person"] | None
    # The questionnaire whose page it is, for the page `questionnaire`.
    questionnaire_id: UUID | None
    # The email it opens, for the page `invoices`, and the owner's email it
    # opens, for the page `owner_email`.
    email_id: UUID | None
    # For the page `inspections`, as a thing's target has them: a round, a
    # photograph in its round, or a violation. With a photograph the page
    # opens the round with that photograph open; with a violation, that
    # violation beside the list; with a round alone, the round under the
    # filter the status names; and with none of the three, the violations
    # under their filter.
    round_id: UUID | None
    photograph_id: UUID | None
    violation_id: UUID | None
    # The owner's question it opens, for the page `owner_question`.
    question_id: UUID | None
    # The invoice a vendor sent that it opens, for the page
    # `vendor_submission`.
    submission_id: UUID | None
    # The request to change a home that it opens, for the page
    # `architectural_request`.
    architectural_request_id: UUID | None


class WorkItemOut(Schema):
    """One thing that waits for a person, or the bills of one state of one
    association as one line: names and values, and no sentence."""

    # Null for an item of no association.
    association: WorkAssociationOut | None
    # Null for a line, but for one of photographs, and for no other item.
    date: datetime.date | None
    title: str | None
    agent: str | None
    reason: str | None
    # Written YYYY-MM.
    period: str | None
    reconciliation: Literal["none", "stale"] | None
    # How many things the item stands for: 1, but for a line of bills,
    # where it is the number of the association's bills of that state, and
    # for the line of the bills to check, where it is how many they are.
    count: int
    target: TargetOut
    # What a proposal is about: the thing its stored command and payload
    # name. Null for every other kind of work, and for a proposal that
    # names nothing. Its own target is where the thing is shown; `target`
    # above is where the proposal is decided.
    thing: ThingOut | None
    # What the bills of a line come to, in cents: the sum of the amounts of
    # the association's bills of that state; and for an invoice a vendor
    # sent the amount the vendor typed. Null for every other item.
    total_cents: int | None
    # The day the item is due by (docs/specs/w1-when-it-is-due.md): for a
    # line of bills the earliest due day among its bills, by the one rule
    # of `ledger/due.py`; for the proposal of a questionnaire's draft that
    # questionnaire's return-by day, while it is not finished and has one;
    # for an architectural request the day it is to be decided by, where a
    # person recorded one (docs/specs/m2-3-architectural-requests.md).
    # Null for every other item. The queue takes no day and says nothing
    # of what is overdue: the page marks that from its own day.
    due: datetime.date | None


class WorkKindOut(Schema):
    kind: WorkKind
    # Exact, however many items follow. For the two kinds of bill it is the
    # number of bills, which the counts of the lines add up to, and for the
    # violations that wait for a notice the number of violations.
    count: int
    # The first 20, oldest date first and then by id; of the proposals,
    # those with a `due` first, the earliest first, and of the
    # architectural requests the same. For the two kinds of
    # bill, a line for each association that has such bills, every one of
    # them, by the day its first bill is due and then by the association's
    # name. For the violations that wait for a notice, a line for each
    # association that has any, by the association's name. For the
    # photographs that need a person, a line for each round that has any,
    # every one of them, by the association's name and then by the day the
    # round was walked, which the line carries as its `date`; the kind's
    # count is of photographs and not of lines.
    # For the bills to check, one line, with how many, and no association.
    items: list[WorkItemOut]


class QueueOut(Schema):
    # The scope that was used; `all` when an association was asked for.
    scope: ScopeName
    # The association that was asked for, or null.
    association: WorkAssociationOut | None
    # The fourteen kinds, in order.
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
    # What waits by kind: the items of no association, and to them the
    # items of each association of the answer.
    waits = Counter(counted.unplaced_by_kind)
    items = []
    for association_id, association_name in associations.values_list("id", "name"):
        kinds = dict(counted.by_association.get(association_id, ()))
        waits.update(kinds)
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
    return {
        "scope": name,
        "items": items,
        "unplaced": counted.unplaced,
        # In the order of the kinds, and no kind with nothing.
        "totals": {kind: waits[kind] for kind in KINDS if waits[kind]},
    }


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
        "period": item.period,
        "reconciliation": item.reconciliation,
        "count": item.count,
        # What the address of the item's page needs, and nothing else.
        "target": {
            "page": item.page,
            # The inbox, a questionnaire's page and the audit log are pages
            # of the company.
            "association_id": item.association_id
            if item.page in _ASSOCIATION_PAGES
            else None,
            "period": item.target_period,
            "bank_account_id": item.bank_account_id,
            "status": item.status,
            "questionnaire_id": item.questionnaire_id,
            "email_id": item.email_id,
            "round_id": item.round_id,
            "photograph_id": item.photograph_id,
            "violation_id": item.violation_id,
            "question_id": item.question_id,
            "submission_id": item.submission_id,
            "architectural_request_id": item.architectural_request_id,
        },
        "thing": None if item.thing is None else item.thing.out(),
        "total_cents": item.total_cents,
        "due": item.due,
    }


def _in_shown_order(
    kind: str, items: Sequence[Item], places: dict[UUID, int]
) -> list[Item]:
    """The items of a kind in the order the queue shows them. The lines of
    bills stand by the day each line holds, the day its first bill is due,
    the earliest first, and two of one day by their association's name, as
    the board's squares stand: `places` is each association's place among
    the names as the database orders them. A company holds no two
    associations of one name, so the day and the name decide. A line with
    no day, which the one statement does not give, would stand last. The
    lines of photographs that need a person stand by their association's
    name and then by the day their round was walked, the earliest first.
    Every other kind comes in its order already."""
    if kind not in LINE_KINDS:
        return list(items)
    if kind == PHOTOGRAPH_TO_LOOK_AT:
        return sorted(
            items,
            key=lambda item: (
                -1 if item.association_id is None else places[item.association_id],
                item.date or datetime.date.max,
                item.row_id,
            ),
        )
    return sorted(
        items,
        key=lambda item: (
            item.due is None,
            item.due or datetime.date.max,
            -1 if item.association_id is None else places[item.association_id],
        ),
    )


@router.get(
    "/work/queue",
    auth=StaffSessionAuth(),
    response={200: QueueOut, 404: DetailOut, 500: DetailOut},
)
def work_queue(
    request: StaffRequest, params: Query[QueueParams]
) -> Status[dict[str, Any]]:
    """What waits for a person, by kind: each kind's count and its first
    20 items, and for the two kinds of bill a line for each association
    that has such bills, with what they come to. An id that is not an
    association of the company answers 404, and a line's total a browser
    would not read exactly 500."""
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
    # A figure a browser would not read exactly is not sent.
    if any(
        item.total_cents is not None and abs(item.total_cents) > MAX_SAFE_CENTS
        for kind in kinds
        for item in kind.items
    ):
        return Status(500, {"detail": "figure too large"})
    # The names of the items' associations, read once and in the order the
    # board gives its squares, by name and then id: the lines of bills
    # stand in that order, and no statement is added for it.
    names = dict(
        Association.objects.filter(
            pk__in={
                item.association_id
                for kind in kinds
                for item in kind.items
                if item.association_id is not None
            }
        )
        .order_by("name", "id")
        .values_list("id", "name")
    )
    places = {association_id: place for place, association_id in enumerate(names)}
    return Status(
        200,
        {
            "scope": name,
            "association": asked_for,
            "kinds": [
                {
                    "kind": kind.kind,
                    "count": kind.count,
                    "items": [
                        _item_out(item, names)
                        for item in _in_shown_order(kind.kind, kind.items, places)
                    ],
                }
                for kind in kinds
            ],
        },
    )


# --- What waits, counted for the shell -----------------------------------------


class WaitingOut(Schema):
    """How many things wait beside six links of the side navigation.
    Each is the number its own page counts, and has no rule of its own."""

    # The items of the scope the Work page opens with for the person who
    # asks: `mine` with an association assigned, `all` with none.
    work: int
    # The emails the inbox opens on: those that are not finished.
    invoice_emails: int
    # The questionnaires that page opens on: those that are not finished.
    questionnaires: int
    # The owners' emails that page opens on: those that are not finished
    # (docs/specs/m4-2-1-owner-emails.md).
    owner_emails: int
    # The questions of owners that page opens on: those that are not finished
    # (docs/specs/m4-3-homeowner-assistant.md).
    owner_questions: int
    # The invoices vendors sent that the inbox's second tab opens on: those
    # that wait (docs/specs/m3-6-a-vendor-sends-an-invoice.md). The inbox's
    # link shows this figure and `invoice_emails` added up.
    vendor_submissions: int
    # The architectural requests that page opens on: those that wait for a
    # decision (docs/specs/m2-3-architectural-requests.md).
    architectural_requests: int


@router.get("/work/waiting", auth=StaffSessionAuth(), response=WaitingOut)
def waiting(request: StaffRequest) -> dict[str, Any]:
    """The seven counts of the shell. `work` is a whole count of the
    board, by `tally`: the sum of the queue's counts under no scope, and
    the sum of the board's `totals`. The six lists are counted by the
    condition each gives `status=waiting`. The seven rules are read by
    their names when this is asked. It reads, and it reads no name."""
    _, scope = _scope(None, _mine(request))
    counted = tally(scope)
    return {
        "work": counted.unplaced
        + sum(sum(kinds.values()) for kinds in counted.by_association.values()),
        "invoice_emails": InboundEmail.objects.filter(emails_not_finished()).count(),
        "questionnaires": LenderQuestionnaire.objects.filter(
            questionnaires_not_finished()
        ).count(),
        "owner_emails": OwnerEmail.objects.filter(owner_emails_not_finished()).count(),
        "owner_questions": OwnerQuestion.objects.filter(
            owner_questions_not_finished()
        ).count(),
        "vendor_submissions": VendorSubmission.objects.filter(
            submissions_not_finished()
        ).count(),
        "architectural_requests": ArchitecturalRequest.objects.filter(
            requests_not_finished()
        ).count(),
    }


# --- The association in view ---------------------------------------------------


AssociationKind = Literal["hoa", "condo", "townhome"]


class AssociationInViewOut(Schema):
    """One association as the header above its tabs shows it."""

    id: UUID
    name: str
    kind: AssociationKind
    unit_count: int
    # Its latest closed month and its earliest open month, each written
    # YYYY-MM and null where there is none. With neither, the association
    # has no books.
    closed_through: str | None
    open_from: str | None


class AssociationListItemOut(AssociationInViewOut):
    """One association as the list of the associations shows it: what the
    header shows, and four things more."""

    state: str
    # The number of its work items. It is the `waiting` of the board.
    waiting: int
    # What the fund's cash account closed the month `closed_through` with,
    # signed, positive for a debit. Null with no closed month.
    operating_cash_cents: int | None
    reserve_cash_cents: int | None


class AssociationListOut(Schema):
    # Every association of the company, by name and then id.
    items: list[AssociationListItemOut]


def _months_out(association_id: UUID, months: BookMonths) -> dict[str, str | None]:
    """Where an association's books stand, as both readings write it."""
    closed = months.latest_closed.get(association_id)
    opened = months.earliest_open.get(association_id)
    return {
        "closed_through": None if closed is None else month_label(closed.first_day),
        "open_from": None if opened is None else month_label(opened.first_day),
    }


@router.get(
    "/work/associations",
    auth=StaffSessionAuth(),
    response={200: AssociationListOut, 500: DetailOut},
)
def associations_in_view(request: StaffRequest) -> Status[dict[str, Any]]:
    """Every association of the company, by name and then id, in one
    answer: what it is, what waits there, where its books stand and what
    its two cash accounts closed its latest closed month with."""
    # Every association, and no item of none: an invoice email belongs to
    # no association.
    scope = Scope(association_ids=None, unplaced=False)
    months = book_months(scope)
    counted = tally(scope, months)
    cash = closing_cash(month.id for month in months.latest_closed.values())
    items = []
    for association in (
        Association.objects.annotate(unit_count=Count("unit"))
        .order_by("name", "id")
        .values("id", "name", "kind", "state", "unit_count")
    ):
        association_id = association["id"]
        closed = months.latest_closed.get(association_id)
        # What the close of that month stored, by the fund's code. With no
        # closed month there is none.
        stored = {} if closed is None else cash.get(closed.id, {})
        figures = {
            "operating_cash_cents": stored.get("operating"),
            "reserve_cash_cents": stored.get("reserve"),
        }
        # A figure a browser would not read exactly is not sent.
        if any(
            cents is not None and abs(cents) > MAX_SAFE_CENTS
            for cents in figures.values()
        ):
            return Status(500, {"detail": "figure too large"})
        waiting = dict(counted.by_association.get(association_id, ()))
        items.append(
            {
                **association,
                **_months_out(association_id, months),
                "waiting": sum(waiting.values()),
                **figures,
            }
        )
    return Status(200, {"items": items})


@router.get(
    "/work/associations/{association_id}",
    auth=StaffSessionAuth(),
    response={200: AssociationInViewOut, 404: DetailOut},
)
def association_in_view(
    request: StaffRequest, association_id: UUID
) -> Status[dict[str, Any]]:
    """One association, for the header above its tabs: its name, its kind,
    the number of its units and where its books stand. An id that is not
    an association of the company answers 404."""
    association = (
        Association.objects.filter(pk=association_id)
        .annotate(unit_count=Count("unit"))
        .values("id", "name", "kind", "unit_count")
        .first()
    )
    if association is None:
        return Status(404, _NOT_FOUND)
    months = book_months(
        Scope(association_ids=frozenset({association_id}), unplaced=False)
    )
    return Status(200, {**association, **_months_out(association_id, months)})
