"""Whether a cash account can spare an amount.

Entries can be dated in any open month, so a balance on one date says
nothing about the dates after it: with 100 in the account, a payment of 80
dated the 20th and then one of 80 dated the 10th would each find 100 on its
own date and leave the account at minus 60 on the 20th. So the rule looks
forward from the date of the entry that would take the money out.
"""

from datetime import date

from django.db.models import Sum

from ledger.models import Account, JournalLine

# The cash account of each fund, by the fund's code.
CASH_ROLES = {"operating": "operating_cash", "reserve": "reserve_cash"}


def can_spare(account: Account, from_date: date, amount_cents: int) -> bool:
    """Whether `account` holds at least `amount_cents` over its lines dated
    on or before `from_date`, and as of every later date on which it has a
    line.

    Call it only while the association's row is locked, as every command
    that takes cash out of an account does first: two of them then never
    count the same cash. One statement reads every date, so the answer is
    one moment of the journal.
    """
    by_date = (
        JournalLine.objects.filter(
            association_id=account.association_id, account_id=account.id
        )
        .values_list("entry__entry_date")
        .annotate(total=Sum("amount_cents"))
        .order_by("entry__entry_date")
    )
    balance = 0
    later: list[int] = []
    for entry_date, total in by_date:
        if entry_date <= from_date:
            balance += int(total)
        else:
            later.append(int(total))
    if balance < amount_cents:
        return False
    # The balance as of each later date that has a line, oldest first.
    for total in later:
        balance += total
        if balance < amount_cents:
            return False
    return True
