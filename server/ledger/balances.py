"""Balances read from the journal.

Each function counts the lines of entries dated on or before `as_of`.
Amounts are signed cents: positive is a debit balance.
"""

from datetime import date
from uuid import UUID

from django.db.models import QuerySet, Sum

from ledger.models import Account, Fund, JournalLine


def _lines(association_id: UUID, as_of: date) -> QuerySet[JournalLine]:
    return JournalLine.objects.filter(
        association_id=association_id, entry__entry_date__lte=as_of
    )


def account_balances(association_id: UUID, as_of: date) -> dict[UUID, int]:
    """The signed sum of every account of the association. An account with
    no line by `as_of` is there with zero."""
    balances: dict[UUID, int] = dict.fromkeys(
        Account.objects.filter(association_id=association_id).values_list(
            "id", flat=True
        ),
        0,
    )
    sums = (
        _lines(association_id, as_of)
        .values_list("account_id")
        .annotate(total=Sum("amount_cents"))
    )
    for account_id, total in sums:
        balances[account_id] = int(total)
    return balances


def fund_totals(association_id: UUID, as_of: date) -> dict[UUID, int]:
    """The signed sum of every fund of the association. Zero for every fund
    if the ledger rules hold."""
    totals: dict[UUID, int] = dict.fromkeys(
        Fund.objects.filter(association_id=association_id).values_list("id", flat=True),
        0,
    )
    sums = (
        _lines(association_id, as_of)
        .values_list("fund_id")
        .annotate(total=Sum("amount_cents"))
    )
    for fund_id, total in sums:
        totals[fund_id] = int(total)
    return totals
