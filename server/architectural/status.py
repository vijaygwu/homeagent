"""An architectural request's status: the one rule
(docs/specs/m2-3-architectural-requests.md, "The status: one rule").

A status is not stored. The record that stands is the one no other takes
the place of. A request with none is `waiting`, and so is one whose
standing record is `not_decided`. Any other has the outcome of the record
that stands. No day changes a status: nothing here reads a day or a clock.

`request_status` is the rule for a row, from the `Records` that
`records_of` reads for many requests, and `requests_with_status` the same
rule for a statement. A test holds the two to each other. Both lists, Work,
the count and the commands ask it here.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from django.db.models import Exists, OuterRef, Q

from architectural.models import NOT_DECIDED, ArchitecturalDecision

RequestStatus = Literal[
    "waiting",
    "approved",
    "approved_with_conditions",
    "denied",
    "more_information",
    "closed",
]
REQUEST_STATUSES: tuple[RequestStatus, ...] = (
    "waiting",
    "approved",
    "approved_with_conditions",
    "denied",
    "more_information",
    "closed",
)
# What an owner may send again.
MAY_BE_FOLLOWED: tuple[RequestStatus, ...] = ("denied", "more_information")


# --- The rule, for rows that were read --------------------------------------------


@dataclass(frozen=True)
class Records:
    """What was recorded of one request, the record that stands first and
    then each one it took the place of."""

    line: tuple[ArchitecturalDecision, ...] = ()

    @property
    def standing(self) -> ArchitecturalDecision | None:
        return self.line[0] if self.line else None

    @property
    def replaced(self) -> ArchitecturalDecision | None:
        """The record the standing one took the place of, or None."""
        return self.line[1] if len(self.line) > 1 else None


def in_line(rows: Iterable[ArchitecturalDecision]) -> Records:
    """The records of one request, from the one no other replaces back to
    the first. The database holds that they are one line."""
    by_id = {row.id: row for row in rows}
    replaced = {row.replaces_id for row in by_id.values()}
    row = next((row for row in by_id.values() if row.id not in replaced), None)
    line = []
    while row is not None:
        line.append(row)
        row = None if row.replaces_id is None else by_id[row.replaces_id]
    return Records(tuple(line))


def records_of(request_ids: Iterable[UUID]) -> dict[UUID, Records]:
    """What was recorded of each of these requests, with one statement for
    any number of them."""
    rows: dict[UUID, list[ArchitecturalDecision]] = {
        request_id: [] for request_id in request_ids
    }
    for row in ArchitecturalDecision.objects.filter(request_id__in=list(rows)):
        rows[row.request_id].append(row)
    return {request_id: in_line(found) for request_id, found in rows.items()}


def request_status(records: Records) -> RequestStatus:
    """A request's status, from what was recorded of it."""
    standing = records.standing
    if standing is None:
        return "waiting"
    # `not_decided` is no status, and a request put back by it waits.
    return next(
        (status for status in REQUEST_STATUSES if status == standing.outcome),
        "waiting",
    )


# --- The rule, for a statement ------------------------------------------------------


def _stands(condition: Q) -> Q:
    """Whether the record that stands of a request meets a condition."""
    later = ArchitecturalDecision.objects.filter(replaces_id=OuterRef("pk"))
    return Q(
        Exists(
            ArchitecturalDecision.objects.filter(
                condition, ~Exists(later), request_id=OuterRef("pk")
            )
        )
    )


def requests_with_status(status: str) -> Q:
    """The same rule as a condition on a request."""
    if status not in REQUEST_STATUSES:
        raise ValueError(f"{status!r} is no status of an architectural request")
    if status == "waiting":
        return ~_stands(~Q(outcome=NOT_DECIDED))
    return _stands(Q(outcome=status))


def requests_not_finished() -> Q:
    """The requests that wait for a person: those with the status
    `waiting`, and no condition of its own. The staff's list under that
    status, the shell's count and Work all ask it."""
    return requests_with_status("waiting")
