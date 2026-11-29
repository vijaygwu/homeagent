"""Whether a cash account can spare an amount, and how much it can spare.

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


def balance_and_spare(account: Account, on: date) -> tuple[int, int]:
    """What `account` holds in the books on `on`, and the most a payment
    dated `on` may take from it, both signed.

    The first is the sum of its lines dated on or before `on`. The second
    is the least of that balance and the balance as of every later date on
    which it has a line: what `can_spare` holds an amount to. So
    `can_spare(account, on, n)` is true exactly when `n` is at most the
    second figure, and a test holds the two functions to that.

    It takes no lock, so both are figures of a moment: the command decides.
    One statement reads every date, as `can_spare` reads them.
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
        if entry_date <= on:
            balance += int(total)
        else:
            later.append(int(total))
    # The balance as of each later date that has a line, oldest first.
    spare = running = balance
    for total in later:
        running += total
        spare = min(spare, running)
    return balance, spare
