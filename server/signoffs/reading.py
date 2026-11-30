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
from typing import Any, Literal
from uuid import UUID

from ninja import Schema

from accounts.models import Company
from audit import api as audit_api
from audit.api import ActorOut, iso_utc
from ledger.models import VendorPayment
from signoffs import standing
from signoffs.models import (
    AnswerSheetDelivery,
    PacketDelivery,
    PacketRatification,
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


class PacketDeliveryOut(Schema):
    id: UUID
    given_on: datetime.date
    method: Literal["email", "meeting", "portal", "paper"]
    # As a person typed it. A page shows it as text.
    given_to: str
    recorded_by: ActorOut
    # When the row was stored, written as a packet's `made_at` is. No order
    # comes from it.
    recorded_at: str


class PacketRatificationOut(Schema):
    id: UUID
    ratified_on: datetime.date
    recorded_by: ActorOut
    recorded_at: str


class AnswerSheetDeliveryOut(Schema):
    id: UUID
    sent_on: datetime.date
    method: Literal["email", "lender_portal", "fax", "mail"]
    # As a person typed it. A page shows it as text.
    sent_to: str
    recorded_by: ActorOut
    recorded_at: str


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


def packet_records(packet_ids: Iterable[UUID]) -> dict[UUID, dict[str, Any]]:
    """For each of these packets its `deliveries` and its `ratifications`,
    each list with the row recorded last first, so that the first one
    stands; both empty for a packet with none.

    At most three statements, the same number for one packet and for
    thirty: one for the deliveries, one for the ratifications, one for the
    labels of those who recorded them."""
    ids = list(packet_ids)
    records: dict[UUID, dict[str, Any]] = {
        packet_id: {"deliveries": [], "ratifications": []} for packet_id in ids
    }
    if not ids:
        return records
    deliveries = list(PacketDelivery.objects.filter(packet_id__in=ids))
    ratifications = list(PacketRatification.objects.filter(packet_id__in=ids))
    labels = _labels(
        {row.recorded_by_id for row in deliveries}
        | {row.recorded_by_id for row in ratifications}
    )
    # The rows of all the packets, the row recorded last first: each
    # packet's own rows then stand in that order in its list.
    for delivery in standing.recorded_last_first(deliveries):
        records[delivery.packet_id]["deliveries"].append(
            {
                "id": delivery.id,
                "given_on": delivery.given_on,
                "method": delivery.method,
                "given_to": delivery.given_to,
                "recorded_by": _staff(delivery.recorded_by_id, labels),
                "recorded_at": iso_utc(delivery.created_at),
            }
        )
    for ratification in standing.recorded_last_first(ratifications):
        records[ratification.packet_id]["ratifications"].append(
            {
                "id": ratification.id,
                "ratified_on": ratification.ratified_on,
                "recorded_by": _staff(ratification.recorded_by_id, labels),
                "recorded_at": iso_utc(ratification.created_at),
            }
        )
    return records


def sheet_records(answer_sheet_id: UUID, company_id: UUID) -> dict[str, Any]:
    """What an answer sheet's reading gains: the management company's
    name, read when the sheet is opened, and the sheet's `deliveries`, the
    row recorded last first. The stored sheet is read and not changed.

    At most three statements: one for the company's name, one for the
    deliveries, one for the labels of those who recorded them."""
    company_name = Company.objects.values_list("name", flat=True).get(pk=company_id)
    deliveries = list(
        AnswerSheetDelivery.objects.filter(answer_sheet_id=answer_sheet_id).order_by(
            *standing.ORDER_BY
        )
    )
    labels = _labels({row.recorded_by_id for row in deliveries})
    return {
        "company_name": company_name,
        "deliveries": [
            {
                "id": delivery.id,
                "sent_on": delivery.sent_on,
                "method": delivery.method,
                "sent_to": delivery.sent_to,
                "recorded_by": _staff(delivery.recorded_by_id, labels),
                "recorded_at": iso_utc(delivery.created_at),
            }
            for delivery in deliveries
        ],
    }
