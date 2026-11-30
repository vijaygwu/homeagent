"""A vendor bill's due day: one rule, written here once
(docs/specs/w1-when-it-is-due.md).

A bill's due day is the day stored for it, and where none is stored its
invoice day plus the default terms. The day stored for a bill is the
`due_date` of the row of `vendor_bill_due_day` recorded last for it, which
is the row with the greatest id: an id is time-ordered, and no
`created_at` is read. A bill is overdue on a day when it waits, which is
that it is open or approved, and that day is after its due day. A bill due
on the day is not overdue, and a paid bill never is.

`due_day` and `is_overdue` say so for one bill. For a statement that names
the bill `b`, the join `BILL_DUE_JOIN` gives the stored day, and three
functions give the due day, whether it is stored, and the condition
"overdue on the day handed in". Each of the three builds its text when it
is asked, so that nothing that holds the rule is built when a module is
loaded. Whoever shows, orders by or counts a due day imports this module,
`from ledger import due`, and calls it here, on the module, at the time it
is asked; no file imports one of those names for itself, and a test holds
that.

Nothing here reads a date of today: a caller hands the day in. A due day
warns and orders and refuses nothing: no command of the ledger reads one.
"""

import datetime

from ledger import status as ledger_status

# The terms a bill has when none were given for it: the days from its
# invoice day to its due day. A setting, written here once.
DEFAULT_TERMS_DAYS = 30
# The last day a date can hold.
LAST_DAY = datetime.date.max


def due_day(invoice_date: datetime.date, stored: datetime.date | None) -> datetime.date:
    """A bill's due day: the day stored for it, and where none is stored
    its invoice day plus the default terms. Where that sum is past the
    last day a date can hold, it is that last day."""
    if stored is not None:
        return stored
    if (LAST_DAY - invoice_date).days < DEFAULT_TERMS_DAYS:
        return LAST_DAY
    return invoice_date + datetime.timedelta(days=DEFAULT_TERMS_DAYS)


def is_overdue(status: str, due: datetime.date, on: datetime.date) -> bool:
    """Whether a bill is overdue on a day: it waits, which is that its
    status is `open` or `approved`, and the day is after its due day."""
    return status in ("open", "approved") and due < on


# The day stored for the bill `b`, as `due.due_date`: that of the row
# recorded last, or null where the bill has none.
BILL_DUE_JOIN = """
LEFT JOIN LATERAL (
  SELECT dd.due_date
  FROM vendor_bill_due_day dd
  WHERE dd.bill_id = b.id
  ORDER BY dd.id DESC
  LIMIT 1
) due ON TRUE
"""


def bill_due_sql() -> str:
    """The due day of the bill `b`, for a statement that holds
    BILL_DUE_JOIN: `due_day` as an expression."""
    return (
        "COALESCE(due.due_date, "
        f"LEAST(b.invoice_date + {DEFAULT_TERMS_DAYS}, DATE '9999-12-31'))"
    )


def bill_due_stored_sql() -> str:
    """Whether a day is stored for the bill `b`, for such a statement:
    false where its due day is the default."""
    return "(due.due_date IS NOT NULL)"


def bill_overdue_sql() -> str:
    """The condition "overdue on the day handed in", for a statement that
    holds BILL_DUE_JOIN and the joins of `ledger/status.py`: `is_overdue`
    as a condition. It begins with AND, as the fragments of a bill's
    state do, and takes the day as one parameter each time it stands in
    a statement. It is made of BILL_WAITING_SQL and `bill_due_sql()`,
    both read when it is asked, and of no condition of its own."""
    return f"{ledger_status.BILL_WAITING_SQL} AND {bill_due_sql()} < %s"
