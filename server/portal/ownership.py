"""Who owns which unit today, and since when.

A person owns a unit today when they have an ownership of it that has
started and has not ended: `start_date` on or before the database's current
date, and no `end_date` or one after it. An ownership that ends today is
over, and one that starts tomorrow has not begun. Living in a unit or
sitting on a board is not owning one.

"Today" is always the database's date, in the connection's time zone, which
is UTC. No clock of the server is read.
"""

import datetime
from collections import defaultdict
from uuid import UUID

from django.db import connection

from tenancy.models import Ownership

# Whether the ownership row `o` is one of today. Written once, here, and
# used by every statement that asks the question.
OWNS_TODAY_SQL = (
    "(o.start_date <= CURRENT_DATE "
    "AND (o.end_date IS NULL OR o.end_date > CURRENT_DATE))"
)


def database_date() -> datetime.date:
    """The database's current date."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT CURRENT_DATE")
        today: datetime.date = cursor.fetchone()[0]
    return today


def owns_a_unit_today(person_id: UUID) -> bool:
    """Whether the person owns any unit today."""
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT EXISTS (SELECT 1 FROM ownership o "
            f"WHERE o.person_id = %s AND {OWNS_TODAY_SQL})",
            [person_id],
        )
        owns: bool = cursor.fetchone()[0]
    return owns


def units_owned_today(person_id: UUID) -> dict[UUID, datetime.date]:
    """Every unit the person owns today, each with the day their unbroken
    ownership of it began.

    That day is the `start_date` of the earliest ownership in the chain that
    reaches today, in which each next ownership starts on the day the one
    before ends. `set_ownership` ends every open row and opens new ones, also
    for an owner who stays, so an owner who stays when a co-owner is added
    keeps their first day. A gap breaks the chain: after one, the person is a
    new owner of that unit.
    """
    # The start of the ownership of today, unit by unit.
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT o.unit_id, min(o.start_date) FROM ownership o "
            f"WHERE o.person_id = %s AND {OWNS_TODAY_SQL} GROUP BY o.unit_id",
            [person_id],
        )
        started: dict[UUID, datetime.date] = dict(cursor.fetchall())
    if not started:
        return {}
    # Every ownership the person had of those units that has an end, by the
    # day it ended.
    ended_on: defaultdict[UUID, dict[datetime.date, datetime.date]] = defaultdict(dict)
    for unit_id, start_date, end_date in Ownership.objects.filter(
        person_id=person_id, unit_id__in=list(started)
    ).values_list("unit_id", "start_date", "end_date"):
        if end_date is None:
            continue
        earliest = ended_on[unit_id].get(end_date)
        if earliest is None or start_date < earliest:
            ended_on[unit_id][end_date] = start_date
    return {
        unit_id: _first_day(start, ended_on[unit_id])
        for unit_id, start in started.items()
    }


def _first_day(
    start: datetime.date, ended_on: dict[datetime.date, datetime.date]
) -> datetime.date:
    """Walk back from `start`: an ownership that ended on the day the next
    one began is the same ownership, carried on. `ended_on` gives, for a day
    an ownership ended, the day it had started. A start is always before its
    end, so every step goes back in time and the walk ends."""
    while start in ended_on:
        start = ended_on[start]
    return start
