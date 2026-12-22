"""The day an architectural request is to be decided by: one rule, written
here once (docs/specs/m2-3-architectural-requests.md, "The day to decide
by").

A person records the day. Of several rows of one request the one recorded
last stands, which is the row with the greatest id: an id is time-ordered,
and no `created_at` is read. A request with no row has no day: none is ever
worked out.

`standing_row` says so for rows that were read, and `standing_day` is the
same rule for a statement about requests, with `FIRST_DUE_FIRST` the order
of those that wait. A test holds the two to each other. Whoever shows or
orders by the day imports this module and calls it here.

Nothing here reads a date of today, or says that a request is overdue: a
page works that out from its reader's own day. The day warns and orders,
and decides and refuses nothing.
"""

from collections.abc import Iterable
from uuid import UUID

from django.db.models import DateField, F, OuterRef, Subquery

from architectural.models import ArchitecturalDecideBy

# The order of the requests that wait, for a statement that names
# `standing_day()` as `decide_by`: the first due first, then those with no
# day, and among equals the oldest first.
FIRST_DUE_FIRST = (F("decide_by").asc(nulls_last=True), "id")


def standing_row(
    rows: Iterable[ArchitecturalDecideBy],
) -> ArchitecturalDecideBy | None:
    """Of the rows of one request, the one recorded last, or None."""
    return max(rows, key=lambda row: row.id, default=None)


def standing_day() -> Subquery:
    """The day that stands for a request, for a statement about requests:
    null where none is recorded."""
    return Subquery(
        ArchitecturalDecideBy.objects.filter(request_id=OuterRef("pk"))
        .order_by("-id")
        .values("day")[:1],
        output_field=DateField(),
    )


def row_of(request_id: UUID) -> ArchitecturalDecideBy | None:
    """The row that stands for one request, or None."""
    return standing_row(ArchitecturalDecideBy.objects.filter(request_id=request_id))
