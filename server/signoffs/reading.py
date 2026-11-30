"""What three readings say of who checked and what was sent
(docs/specs/r1-who-checked-and-what-was-sent.md, part 4): the Bank
reading's `review`, the two lists of an item of the packets' list, and the
company's name and the deliveries of an answer sheet. The three API
modules call this one, and each sets what it gets outside what a packet
stores.

Everything here reads, inside the company's fence, and filters by nothing
of its own to keep companies apart. It writes no row and no audit entry,
and reads no clock: every day and every time is a stored one.

A person is sent by the one rule of a person's label, `staff_label` of
`audit/api.py`, reached through that module at the time a reading is
asked. Nothing built here holds an email address.

Which row of a packet's or of a sheet's records stands is asked of
`signoffs/standing.py`.
"""

import datetime
from collections.abc import Iterable
from typing import Any
from uuid import UUID

from ninja import Schema

from audit import api as audit_api
from audit.api import ActorOut, iso_utc
from ledger.models import VendorPayment
from signoffs.models import (
    ReconciliationReview,
)


class ReconciliationReviewOut(Schema):
    """Who reconciled a statement, and who reviewed that."""

    # The statement's latest reconciliation: what a review names.
    reconciliation_id: UUID
    # Who made it, read from its row: a staff member with a label, an
    # agent or the system with none.
    reconciled_by: ActorOut
    # When the review was recorded, ISO 8601 in UTC with six microsecond
    # digits; null where that reconciliation has no review.
    reviewed_at: str | None
    # Always a staff member; null where there is no review.
    reviewed_by: ActorOut | None
    # How many payments of the account's association, dated in the month,
    # the reviewer made. Worked out when the reading is asked and stored
    # nowhere; null where there is no review.
    reviewer_payments: int | None


def _staff(staff_id: UUID, labels: dict[UUID, str]) -> dict[str, Any]:
    """A staff member as an `ActorOut`, with the label the one rule gave;
    null for a staff member whose row is gone."""
    return {"type": "staff", "id": staff_id, "label": labels.get(staff_id)}


def _labels(staff_ids: Iterable[UUID]) -> dict[UUID, str]:
    """The labels of these staff members, by the one rule, reached through
    its module when the reading is asked: one statement for any number of
    them, and none for no one."""
    return audit_api.staff_labels(staff_ids)


def reconciliation_review(
    reconciliation_id: UUID,
    reconciled_by_type: str,
    reconciled_by_id: UUID | None,
    association_id: UUID,
    first_day: datetime.date,
    last_day: datetime.date,
) -> dict[str, Any]:
    """The Bank reading's `review`, for the statement's latest
    reconciliation: who made it, and where it is reviewed when, by whom and
    how many payments of the association dated in the month, from its first
    day to its last, the reviewer made.

    At most three statements: one for the review, one for the labels, one
    for the count. None reads the journal."""
    review = (
        ReconciliationReview.objects.filter(reconciliation_id=reconciliation_id)
        .values_list("created_at", "reviewed_by_id")
        .first()
    )
    # An id is looked up as a staff member's only where the
    # reconciliation's row says a staff member made it.
    reconciler_is_staff = reconciled_by_type == "staff" and reconciled_by_id is not None
    people: set[UUID] = set()
    if reconciler_is_staff and reconciled_by_id is not None:
        people.add(reconciled_by_id)
    if review is not None:
        people.add(review[1])
    labels = _labels(people)
    reconciled_by = {
        "type": reconciled_by_type,
        "id": reconciled_by_id,
        "label": (
            labels.get(reconciled_by_id)
            if reconciler_is_staff and reconciled_by_id is not None
            else None
        ),
    }
    if review is None:
        return {
            "reconciliation_id": reconciliation_id,
            "reconciled_by": reconciled_by,
            "reviewed_at": None,
            "reviewed_by": None,
            "reviewer_payments": None,
        }
    reviewed_at, reviewer_id = review
    # Every payment of the association dated in the month that the
    # reviewer made, from either cash account. A payment the system or an
    # agent recorded counts for nobody.
    payments = VendorPayment.objects.filter(
        association_id=association_id,
        paid_date__gte=first_day,
        paid_date__lte=last_day,
        paid_by_type="staff",
        paid_by_id=reviewer_id,
    ).count()
    return {
        "reconciliation_id": reconciliation_id,
        "reconciled_by": reconciled_by,
        "reviewed_at": iso_utc(reviewed_at),
        "reviewed_by": _staff(reviewer_id, labels),
        "reviewer_payments": payments,
    }
