"""Balances read from the journal, and the cash a close stored.

Each function but the last counts the lines of entries dated on or before
`as_of`. The last reads what the close of a month stored and sums nothing.
Amounts are signed cents: positive is a debit balance.
"""

from collections.abc import Iterable
from datetime import date
from uuid import UUID

from django.db.models import QuerySet, Sum

from ledger.cash import CASH_ROLES
from ledger.models import Account, Fund, JournalLine, PeriodBalance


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


def closing_cash(period_ids: Iterable[UUID]) -> dict[UUID, dict[str, int]]:
    """What each fund's cash account closed each of these months with, by
    month and then by the fund's code: the closing balance the close of the
    month stored for the account whose role `CASH_ROLES` names.

    It is read where the close wrote it and is not summed again from the
    journal: nothing posts into a closed month, so it is the figure the
    trial balance of that month closes with, and it does not move while a
    later month is worked. A month that is not closed has no stored balance
    and is not in the answer. One statement reads every month given,
    whichever associations they are of.
    """
    funds = {role: fund for fund, role in CASH_ROLES.items()}
    cash: dict[UUID, dict[str, int]] = {}
    for period_id, role, closing_cents in PeriodBalance.objects.filter(
        period_id__in=list(period_ids), account__role__in=list(funds)
    ).values_list("period_id", "account__role", "closing_cents"):
        cash.setdefault(period_id, {})[funds[role]] = int(closing_cents)
    return cash
