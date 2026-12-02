"""The home's sheet: six figures of one home for its owner
(docs/specs/m4-2-1-owner-emails.md, "The home's sheet").

Every figure is worked out from `unit_figures` and `unit_activity` of
`portal/balances.py` and from nothing else, so that a reply and the portal
never state two balances of one home at one moment. Nothing here reads a
clock: a caller hands in the day, and every caller of this piece hands in
the database's own date, the day the portal shows the same owner.

A value is a text. An amount is `$` and then `amount(cents)` of
`agents/report_sheet.py`; a day is `day_in_words` of
`inspections/letter.py`; and where the home has no payment or no charge
since its owner's first day, the value is "none".
"""

import datetime
from dataclasses import dataclass
from uuid import UUID

from agents.report_sheet import amount
from inspections.letter import day_in_words

# The portal's two functions are reached on their module at the time they
# are asked.
from portal import balances

# How many charges and payments the sheet asks `unit_activity` for at a
# time. The list holds both kinds, newest first, so the newest of one kind
# can stand behind any number of the other: the sheet asks for the next
# page until it holds one item of each kind or the list ends.
ACTIVITY_PAGE = 20

NONE = "none"

# The six figures, each with the text a page and a letter show for it, in
# the sheet's order.
FIGURE_TEXTS = {
    "owed": "Amount owed",
    "paid_ahead": "Amount paid ahead",
    "latest_payment": "Latest payment received",
    "latest_payment_day": "Day of the latest payment",
    "latest_charge": "Latest charge",
    "latest_charge_day": "Day the latest charge was due",
}


@dataclass(frozen=True)
class Figure:
    """One figure of a home's sheet: its name, the text that says what it
    is, and its value as text."""

    name: str
    text: str
    value: str


def dollars(cents: int) -> str:
    """An amount as the sheet writes it."""
    return f"${amount(cents)}"


def home_sheet(
    unit_id: UUID, owned_since: datetime.date | None, as_of: datetime.date
) -> list[Figure] | None:
    """The six figures of a home as of a day, for an owner whose unbroken
    ownership began on `owned_since`; None for a home whose association
    has no books. The number of statements is not fixed: one for the
    balance, and one for each page of the home's charges and payments
    until the newest of each kind is found or the list ends."""
    figures = balances.unit_figures(unit_id, owned_since, as_of)
    if not figures.has_ledger:
        return None
    payment: balances.ActivityItem | None = None
    charge: balances.ActivityItem | None = None
    after: balances.ActivityPlace | None = None
    while True:
        items, after = balances.unit_activity(
            unit_id, owned_since, as_of, after, ACTIVITY_PAGE
        )
        for item in items:
            if item.kind == "payment" and payment is None:
                payment = item
            if item.kind == "charge" and charge is None:
                charge = item
        if after is None or (payment is not None and charge is not None):
            break
    balance = figures.balance_cents
    values = {
        "owed": dollars(max(balance, 0)),
        "paid_ahead": dollars(max(-balance, 0)),
        "latest_payment": NONE if payment is None else dollars(payment.amount_cents),
        "latest_payment_day": NONE if payment is None else day_in_words(payment.date),
        "latest_charge": NONE if charge is None else dollars(charge.amount_cents),
        "latest_charge_day": NONE if charge is None else day_in_words(charge.date),
    }
    return [
        Figure(name=name, text=text, value=values[name])
        for name, text in FIGURE_TEXTS.items()
    ]
