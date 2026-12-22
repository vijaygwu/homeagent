"""GET /api/liability-requirement: what general liability insurance the
company requires of every vendor, who set it and when, and how many of the
active vendors reach it (docs/specs/v3-insurance-required.md, "The
screens").

The four counts are of facts and not of standings: each active vendor is
counted once, by its general liability certificate that stands, whatever
else is wrong with it and whether or not the cover is in force. Nothing
here changes a row, and nothing reads today's date.
"""

from typing import Any

from django.db import connection
from ninja import Router, Schema

from accounts.auth import StaffRequest, StaffSessionAuth
from audit import api as audit_api
from audit.api import ActorOut, iso_utc
from vendors import standing
from vendors.models import LiabilityRequirement

router = Router()


class LiabilityRequirementOut(Schema):
    certificate_required: bool
    # Null where no amount of that kind is asked.
    least_each_cents: int | None
    least_total_cents: int | None


class LiabilityRequirementSetOut(LiabilityRequirementOut):
    # Who set it, by the label of the day it is read, and when.
    set_by: ActorOut
    set_at: str


class LiabilityCountsOut(Schema):
    # Every active vendor, and then each of them once: the four make it up.
    active: int
    # Each amount asked is recorded and is reached, or none is asked.
    enough: int
    # An amount is recorded and is below the one asked.
    below: int
    # No general liability certificate.
    none_on_file: int
    # An amount asked is not recorded, and none that is recorded is below.
    not_recorded: int


class LiabilityRequirementReadOut(Schema):
    # Null where none was ever set.
    requirement: LiabilityRequirementSetOut | None
    # Null where no requirement stands, and where none asks for a
    # certificate.
    counts: LiabilityCountsOut | None


# One statement, with a row for each active vendor by its general liability
# certificate that stands, held against the amounts handed in: those the
# answer states. The first of the four that applies is the vendor's.
_COUNTS_SQL = f"""
SELECT counted.as_what, COUNT(*)
FROM (
  SELECT CASE
    WHEN cover.id IS NULL THEN 'none_on_file'
    WHEN {standing.COVER_BELOW_SQL} THEN 'below'
    WHEN (required.least_each_cents IS NOT NULL
          AND cover.each_occurrence_cents IS NULL)
      OR (required.least_total_cents IS NOT NULL
          AND cover.total_cents IS NULL) THEN 'not_recorded'
    ELSE 'enough'
  END AS as_what
  FROM vendor v
  CROSS JOIN (
    SELECT %s::bigint AS least_each_cents, %s::bigint AS least_total_cents
  ) required
  LEFT JOIN LATERAL ({standing.LIABILITY_COVER_SQL}) cover ON TRUE
  WHERE v.is_active
) counted
GROUP BY counted.as_what
"""


def liability_counts(
    least_each_cents: int | None, least_total_cents: int | None
) -> dict[str, int]:
    """How many of the company's active vendors stand in each of the four
    against these amounts, and how many there are, by one statement."""
    counts = dict.fromkeys(("enough", "below", "none_on_file", "not_recorded"), 0)
    with connection.cursor() as cursor:
        cursor.execute(_COUNTS_SQL, [least_each_cents, least_total_cents])
        for as_what, count in cursor.fetchall():
            counts[as_what] = count
    return {"active": sum(counts.values()), **counts}


def _set_by(row: LiabilityRequirement) -> dict[str, Any]:
    """Who set a requirement, as an `ActorOut`: the label is a staff
    member's, by the one rule, and null for the system."""
    label = None
    if row.recorded_by_type == "staff" and row.recorded_by_id is not None:
        label = audit_api.staff_labels([row.recorded_by_id]).get(row.recorded_by_id)
    return {"type": row.recorded_by_type, "id": row.recorded_by_id, "label": label}


@router.get(
    "/liability-requirement",
    auth=StaffSessionAuth(),
    response=LiabilityRequirementReadOut,
)
def liability_requirement(request: StaffRequest) -> dict[str, Any]:
    """What the company requires of every vendor, the row recorded last, and
    how many of the active vendors have enough, are below, have none on
    file or have an amount nobody recorded. For every staff member."""
    row = LiabilityRequirement.objects.order_by("-id").first()
    if row is None:
        return {"requirement": None, "counts": None}
    return {
        "requirement": {
            "certificate_required": row.certificate_required,
            "least_each_cents": row.least_each_cents,
            "least_total_cents": row.least_total_cents,
            "set_by": _set_by(row),
            "set_at": iso_utc(row.created_at),
        },
        "counts": (
            liability_counts(row.least_each_cents, row.least_total_cents)
            if row.certificate_required
            else None
        ),
    }
