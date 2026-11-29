"""Two states of the ledger that are worked out when they are read, and
stored nowhere: a vendor bill's status, and whether a reconciliation of a
bank statement is current. Each is one rule, written here once. The bills
endpoint, the reconciliation endpoint and the work items of
docs/specs/m2-2-work-in-view.md all read it from here, and so do the
vendors' endpoints of docs/specs/m3-3-vendor-page.md, for a bill's status.

`ledger/checks.py` works both out a second time, on purpose: it is the
independent check and does not read this module.
"""

from ledger.bank import Figures

# The four figures stored with a reconciliation, in the order they are
# compared: the statement's closing balance, the books' balance, the
# deposits in transit and the outstanding payments.
StoredFigures = tuple[int, int, int, int]


def bill_status(approved: bool, paid: bool) -> str:
    """A vendor bill's status, from whether it has an approval and whether
    it has a payment: `paid` with a payment, whatever else it has;
    `approved` with an approval and no payment; `open` with neither."""
    if paid:
        return "paid"
    if approved:
        return "approved"
    return "open"


# The same rule as a condition of a statement, for where many bills are
# counted or a page of them is filtered. It is added to a statement that
# reads `vendor_bill b` with the two joins below, so `a` is the bill's
# approval and `p` its payment, each null when there is none.
# `work/tests/test_one_rule.py` holds it to `bill_status` for bills in
# every state.
BILL_STATUS_JOINS = """
LEFT JOIN vendor_bill_approval a ON a.bill_id = b.id
LEFT JOIN vendor_payment p ON p.bill_id = b.id
"""
BILL_STATUS_SQL = {
    "open": " AND a.id IS NULL AND p.id IS NULL",
    "approved": " AND a.id IS NOT NULL AND p.id IS NULL",
    "paid": " AND p.id IS NOT NULL",
}
# A bill that waits for a person: one that is open or approved
# (docs/specs/u2-bills-and-trial-balance.md). It is made of the two
# fragments above and has no condition of its own, so that whoever changes
# what open or approved means changes what waits with it.
BILL_WAITING_SQL = (
    f" AND ((TRUE{BILL_STATUS_SQL['open']}) OR (TRUE{BILL_STATUS_SQL['approved']}))"
)


def reconciliation_is_current(
    stored: StoredFigures, statement_closing_cents: int, books: Figures
) -> bool:
    """Whether a reconciliation still stands: the four figures stored with
    it are the four figures now. `books` is what `ledger.bank.figures`
    gives for the statement's cash account as of the month's last day.

    A late entry can leave the difference at zero and still make this
    false: it raises the books' balance and what is in transit by the same
    amount.
    """
    return stored == (
        statement_closing_cents,
        books.ledger_balance_cents,
        books.deposits_in_transit_cents,
        books.outstanding_payments_cents,
    )
