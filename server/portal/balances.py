"""What a unit owes or has in credit as of a date, read from the books, the
one figure that stands for everything before its owner's first day, and
the charges and payments from that day on.

The date is an argument of both functions, so that a test can ask for a day
of the past. The endpoints pass the database's `CURRENT_DATE`.
"""

import datetime
from dataclasses import dataclass
from typing import Any, Literal
from uuid import UUID

from django.db import connection

# The two accounts whose lines carry a unit: what the unit owes is a debit on
# the first, what it has paid ahead a credit on the second.
OWNER_ACCOUNT_ROLES = ("assessments_receivable", "prepaid_assessments")


@dataclass(frozen=True)
class UnitFigures:
    """One unit as of a date. Both figures are signed cents: above zero is
    owed, below zero is a credit."""

    # Whether the unit's association has a ledger, which is when it has an
    # account. Without one both figures are zero.
    has_ledger: bool
    # The unit's lines on the receivable account as a debit, less its lines
    # on the prepaid account as a credit, over entries dated by the date.
    balance_cents: int
    # The unit's charges due before its owner's first day, less its payments
    # received before it. Zero when no first day is given.
    brought_forward_cents: int


# One statement, so that a unit's figures are one moment of the database.
# A stored line is signed, a debit above zero and a credit below, so the sum
# of a unit's lines on the two accounts is what it owes less what it has in
# credit. The figure brought forward counts nothing dated after the date
# asked for either, so that with the charges and payments dated from the
# owner's first day to that date it adds up to the balance, whichever of the
# two days is the later. With no first day nothing is before it: a
# comparison with a null is not true, and both sums are empty.
_FIGURES_SQL = """
SELECT EXISTS (SELECT 1 FROM ledger_account chart
               WHERE chart.association_id = u.association_id),
       COALESCE((SELECT sum(l.amount_cents)
                 FROM journal_line l
                 JOIN journal_entry e ON e.id = l.entry_id
                 JOIN ledger_account a ON a.id = l.account_id
                 WHERE l.unit_id = u.id AND a.role = ANY(%s)
                   AND e.entry_date <= %s), 0),
       COALESCE((SELECT sum(c.amount_cents) FROM owner_charge c
                 WHERE c.unit_id = u.id AND c.due_date < %s::date
                   AND c.due_date <= %s), 0)
       - COALESCE((SELECT sum(p.amount_cents) FROM owner_payment p
                   WHERE p.unit_id = u.id AND p.received_date < %s::date
                     AND p.received_date <= %s), 0)
FROM unit u
WHERE u.id = %s
"""


def unit_figures(
    unit_id: UUID, owned_since: datetime.date | None, as_of: datetime.date
) -> UnitFigures:
    """The figures of one unit as of `as_of`, for an owner whose ownership
    began on `owned_since`. With no `owned_since` nothing is brought
    forward. A unit the set company cannot see has no books it can see
    either: no ledger, and both figures zero."""
    with connection.cursor() as cursor:
        cursor.execute(
            _FIGURES_SQL,
            [
                list(OWNER_ACCOUNT_ROLES),
                as_of,
                owned_since,
                as_of,
                owned_since,
                as_of,
                unit_id,
            ],
        )
        row = cursor.fetchone()
    if row is None:
        return UnitFigures(has_ledger=False, balance_cents=0, brought_forward_cents=0)
    has_ledger, balance_cents, brought_forward_cents = row
    return UnitFigures(
        has_ledger=bool(has_ledger),
        balance_cents=int(balance_cents),
        brought_forward_cents=int(brought_forward_cents),
    )


# --- The activity ----------------------------------------------------------------

ActivityKind = Literal["charge", "payment"]

# In the list's order a payment comes before a charge of the same day.
_CHARGE, _PAYMENT = 0, 1
_PAYMENT_TEXT = {
    "check": "Payment by check",
    "ach": "Payment by bank transfer",
    "card": "Payment by card",
}

# The place of an item in the list's order: its date, whether it is a
# payment, and its id. The item after which a page starts is named by it.
ActivityPlace = tuple[datetime.date, int, UUID]


@dataclass(frozen=True)
class ActivityItem:
    """One charge or one payment of a unit."""

    # A charge's due date, a payment's received date.
    date: datetime.date
    kind: ActivityKind
    description: str
    # Above zero. The kind says which way it counts.
    amount_cents: int
    # Where the item stands in the list.
    place: ActivityPlace


# One statement lists a unit's charges and payments dated from one day to
# another, both days included, newest first: by date, then payments before
# charges, then id. With no first day the list starts at the unit's first
# item: a comparison with a null is not true, so the bound is asked for only
# when there is one.
_ACTIVITY_SQL = """
SELECT x.day, x.kind, x.id, x.detail, x.amount_cents
FROM (SELECT c.due_date AS day, %s AS kind, c.id, c.period_label AS detail,
             c.amount_cents
      FROM owner_charge c
      WHERE c.unit_id = %s AND c.due_date <= %s
        AND (%s::date IS NULL OR c.due_date >= %s::date)
      UNION ALL
      SELECT p.received_date, %s, p.id, p.method, p.amount_cents
      FROM owner_payment p
      WHERE p.unit_id = %s AND p.received_date <= %s
        AND (%s::date IS NULL OR p.received_date >= %s::date)) x
{after}
ORDER BY x.day DESC, x.kind DESC, x.id DESC
LIMIT %s
"""
_AFTER_SQL = "WHERE (x.day, x.kind, x.id) < (%s, %s, %s)"


def unit_activity(
    unit_id: UUID,
    owned_since: datetime.date | None,
    as_of: datetime.date,
    after: ActivityPlace | None,
    limit: int,
) -> tuple[list[ActivityItem], ActivityPlace | None]:
    """One page of a unit's charges and payments dated from `owned_since` to
    `as_of`, both days included, newest first: the items that follow the
    place `after`, or the first ones, and at most `limit` of them. The
    second value is the place of the page's last item when more follow it,
    and None on the last page. What is dated before `owned_since` is not
    listed: it is the one figure `unit_figures` gives as brought forward."""
    span = [unit_id, as_of, owned_since, owned_since]
    params: list[Any] = [_CHARGE, *span, _PAYMENT, *span]
    if after is not None:
        params += list(after)
    # One row more than asked for: its presence means another page exists.
    params.append(limit + 1)
    with connection.cursor() as cursor:
        cursor.execute(
            _ACTIVITY_SQL.format(after="" if after is None else _AFTER_SQL), params
        )
        rows = cursor.fetchall()
    items = [
        ActivityItem(
            date=day,
            kind="charge" if kind == _CHARGE else "payment",
            description=(
                f"Assessment {detail}" if kind == _CHARGE else _PAYMENT_TEXT[detail]
            ),
            amount_cents=int(amount_cents),
            place=(day, int(kind), row_id),
        )
        for day, kind, row_id, detail, amount_cents in rows[:limit]
    ]
    more = len(rows) > limit
    return items, (items[-1].place if more else None)
