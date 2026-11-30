"""Which row stands: one rule, written here once
(docs/specs/r1-who-checked-and-what-was-sent.md, part 3). Every reading
that shows the deliveries of a packet, the ratifications of a packet or the
deliveries of an answer sheet asks it here.

Of the rows of one packet, or of one sheet, the row recorded last stands.
The row recorded last is the one with the greatest id: an id is
time-ordered, and no time a row holds is read for it. So a wrong row is put
right by recording the right one after it, which then stands, whatever the
two days are. The earlier rows are still shown, each as an earlier record.

A review of a reconciliation needs no such rule: a reconciliation has one
review or none.
"""

from collections.abc import Iterable
from typing import Protocol
from uuid import UUID

# The order of a statement that reads the rows of one parent: the row
# recorded last first, so that the first row stands. As the ORM takes it,
# and as a statement written out takes it.
ORDER_BY = ("-id",)
ORDER_BY_SQL = "ORDER BY id DESC"


class Recorded(Protocol):
    """A row of a record: all the rule needs of it is its id."""

    @property
    def id(self) -> UUID: ...


def recorded_last_first[R: Recorded](rows: Iterable[R]) -> list[R]:
    """These rows of one parent with the row recorded last first: the same
    order as `ORDER_BY` gives a statement. The first of them stands, and
    the others are earlier records."""
    return sorted(rows, key=lambda row: row.id, reverse=True)
