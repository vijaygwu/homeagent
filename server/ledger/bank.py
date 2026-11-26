"""The bank's side of the books: which journal lines a bank line accounts
for, whether a match is sound, and the four figures of ledger rule 9.

The commands that match and reconcile, the bank check of the close and the
reconciliation endpoint all read these from here, so that a statement is
reconciled, checked and shown by one rule.

Rule 9, for one bank account and one month whose last day is E, with C its
cash account:

    ledger balance       = the lines of C dated on or before E
    deposits in transit  = the debit lines of C dated on or before E that no
                           bank line posted on or before E accounts for
    outstanding payments = the credit lines of C dated on or before E that
                           no bank line posted on or before E accounts for,
                           as a positive amount
    statement closing    = ledger balance - deposits in transit
                           + outstanding payments

The cash line of the `opening` entry is accounted for by the bank account's
opening balance and is never in transit. A line matched to a bank line of a
later month is still in transit or outstanding for this month.
"""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from uuid import UUID

from django.db import connection

from ledger.cash import CASH_ROLES
from ledger.models import (
    BankAccount,
    BankLine,
    BankMatch,
    JournalEntry,
    JournalLine,
    OwnerPayment,
    VendorPayment,
)

# What is wrong with a match, in the order the rules are applied. The first
# is asked of the command that matches by hand only; the other four are what
# makes a match that exists sound.
ALREADY_MATCHED = "already_matched"
WRONG_ACCOUNT = "wrong_account"
WRONG_SIDE = "wrong_side"
DATED_AFTER_BANK = "dated_after_bank"
DOES_NOT_ADD_UP = "does_not_add_up"

# The reference the made-up bank gives a deposit: the method and the day the
# owners' payments were received. A check's reference is its number.
_DEPOSIT_REFERENCE = re.compile(r"DEP-(ach|check|card)-([0-9]{4}-[0-9]{2}-[0-9]{2})")
_CHECK_REFERENCE = re.compile(r"[0-9]{1,9}")


@dataclass(frozen=True)
class CashLine:
    """One journal line as the matching rules see it."""

    id: UUID
    account_id: UUID
    # Signed: positive is a debit.
    amount_cents: int
    entry_date: date


def flaw(
    direction: str,
    amount_cents: int,
    posted_date: date,
    cash_account_id: UUID,
    lines: Iterable[CashLine],
) -> str | None:
    """What is wrong with accounting for a bank line by these journal lines,
    or None if they account for it: every one of them is on the bank
    account's cash account, a debit for an `in` line or a credit for an
    `out` line, and dated on or before the bank line; and together they sum
    to its amount. Lines of the other side are never netted in: a debit of
    150 and a credit of 50 do not account for a deposit of 100."""
    lines = list(lines)
    if any(line.account_id != cash_account_id for line in lines):
        return WRONG_ACCOUNT
    sign = 1 if direction == "in" else -1
    if any(line.amount_cents * sign < 0 for line in lines):
        return WRONG_SIDE
    if any(line.entry_date > posted_date for line in lines):
        return DATED_AFTER_BANK
    if sum(line.amount_cents for line in lines) * sign != amount_cents:
        return DOES_NOT_ADD_UP
    return None


def cash_lines(line_ids: Iterable[UUID]) -> list[CashLine]:
    """The journal lines with these ids, as the matching rules see them, in
    the order of their ids.

    Two reads by id and no join. Every table is fenced, and until a table
    has been analyzed the planner takes the fence's condition to leave about
    one row of it, so a join of the lines with their entries can be planned
    from the wrong end and take a time that grows with the whole journal.
    """
    rows = list(
        JournalLine.objects.filter(pk__in=list(line_ids))
        .order_by("id")
        .values_list("id", "account_id", "amount_cents", "entry_id")
    )
    dates = dict(
        JournalEntry.objects.filter(
            pk__in={entry_id for _, _, _, entry_id in rows}
        ).values_list("id", "entry_date")
    )
    return [
        CashLine(line_id, account_id, amount_cents, dates[entry_id])
        for line_id, account_id, amount_cents, entry_id in rows
    ]


def _cash_lines_of_entries(entry_ids: Iterable[UUID]) -> list[CashLine]:
    """The lines of these entries that are on a cash account."""
    return [
        CashLine(*row)
        for row in JournalLine.objects.filter(
            entry_id__in=list(entry_ids), account__role__in=tuple(CASH_ROLES.values())
        )
        .order_by("id")
        .values_list("id", "account_id", "amount_cents", "entry__entry_date")
    ]


def any_matched(line_ids: Iterable[UUID]) -> bool:
    """Whether one of these journal lines already has a match."""
    return BankMatch.objects.filter(journal_line_id__in=list(line_ids)).exists()


def journal_lines_for(line: BankLine, account: BankAccount) -> list[CashLine]:
    """The journal lines a bank line accounts for, by the rule of its kind.
    An empty list when the rule finds none. The reference forms are those of
    the made-up bank of the synthetic world.

    - `deposit`, reference `DEP-<method>-<YYYY-MM-DD>`: the cash lines of
      the entries of every owner payment of the association received that
      day by that method.
    - `check`: the cash line of the entry of the vendor payment on this
      cash account with that check number.
    - `ach`: the same, for the vendor payment with that reference.
    - `transfer`: the unmatched lines of this cash account in
      `interfund_transfer` entries dated the line's day, of its amount and
      on its side, when there is exactly one. With several, none.
    - `fee`, `interest`: none. The books do not know of it yet.
    """
    if line.kind == "deposit":
        named = _DEPOSIT_REFERENCE.fullmatch(line.reference)
        if named is None:
            return []
        try:
            received = date.fromisoformat(named[2])
        except ValueError:
            return []
        entries = OwnerPayment.objects.filter(
            association_id=account.association_id,
            received_date=received,
            method=named[1],
        ).values_list("entry_id", flat=True)
        return _cash_lines_of_entries(entries)
    if line.kind in ("check", "ach"):
        payments = VendorPayment.objects.filter(cash_account_id=account.cash_account_id)
        if line.kind == "check":
            if _CHECK_REFERENCE.fullmatch(line.reference) is None:
                return []
            payments = payments.filter(method="check", check_number=int(line.reference))
        else:
            payments = payments.filter(method="ach", reference=line.reference)
        return _cash_lines_of_entries(payments.values_list("entry_id", flat=True))
    if line.kind == "transfer":
        sign = 1 if line.direction == "in" else -1
        candidates = [
            CashLine(*row)
            for row in JournalLine.objects.filter(
                association_id=account.association_id,
                account_id=account.cash_account_id,
                entry__kind="interfund_transfer",
                entry__entry_date=line.posted_date,
                amount_cents=sign * line.amount_cents,
                bankmatch__isnull=True,
            )
            .order_by("id")
            .values_list("id", "account_id", "amount_cents", "entry__entry_date")
        ]
        return candidates if len(candidates) == 1 else []
    return []


def accounts_for(
    line: BankLine, account: BankAccount, lines: Sequence[CashLine]
) -> bool:
    """Whether these journal lines, found by a rule, may be matched to the
    bank line: there is at least one, none has a match yet, and they are
    sound."""
    return (
        bool(lines)
        and not any_matched(found.id for found in lines)
        and flaw(
            line.direction,
            line.amount_cents,
            line.posted_date,
            account.cash_account_id,
            lines,
        )
        is None
    )


def insert_matches(line: BankLine, journal_line_ids: Iterable[UUID]) -> int:
    """Match a bank line to journal lines. Returns how many."""
    matches = BankMatch.objects.bulk_create(
        BankMatch(
            company_id=line.company_id,
            association_id=line.association_id,
            bank_line=line,
            journal_line_id=journal_line_id,
        )
        for journal_line_id in journal_line_ids
    )
    return len(matches)


def unmatched_line_count(statement_id: UUID) -> int:
    """How many lines of a statement have no match."""
    return BankLine.objects.filter(
        statement_id=statement_id, bankmatch__isnull=True
    ).count()


def unsound_lines(statement_id: UUID, cash_account_id: UUID) -> list[tuple[int, str]]:
    """(line number, what is wrong) for every line of a statement that has
    at least one match and whose matches are not sound, in line order. A
    line with no match at all is not here.

    The statement's lines, their matches and the journal lines matched are
    read one table at a time, by id, for the reason `cash_lines` gives: the
    close and every bank check ask this of every statement.
    """
    bank_lines = {
        line_id: (line_no, direction, amount_cents, posted_date)
        for line_id, line_no, direction, amount_cents, posted_date in (
            BankLine.objects.filter(statement_id=statement_id).values_list(
                "id", "line_no", "direction", "amount_cents", "posted_date"
            )
        )
    }
    pairs = list(
        BankMatch.objects.filter(bank_line_id__in=list(bank_lines)).values_list(
            "bank_line_id", "journal_line_id"
        )
    )
    journal_lines = {
        line.id: line
        for line in cash_lines(journal_line_id for _, journal_line_id in pairs)
    }
    matched: dict[UUID, list[CashLine]] = {}
    for bank_line_id, journal_line_id in pairs:
        matched.setdefault(bank_line_id, []).append(journal_lines[journal_line_id])
    unsound = []
    for bank_line_id, lines in matched.items():
        line_no, direction, amount_cents, posted_date = bank_lines[bank_line_id]
        wrong = flaw(direction, amount_cents, posted_date, cash_account_id, lines)
        if wrong is not None:
            unsound.append((line_no, wrong))
    return sorted(unsound)


# --- Rule 9 ----------------------------------------------------------------------


@dataclass(frozen=True)
class Unaccounted:
    """A line of a cash account that no bank line posted by the day accounts
    for: a deposit in transit if it is a debit, an outstanding payment if it
    is a credit."""

    journal_line_id: UUID
    entry_id: UUID
    entry_kind: str
    entry_date: date
    memo: str
    # Positive, whichever side the line is on.
    amount_cents: int


@dataclass(frozen=True)
class Figures:
    """Three of the four figures of rule 9 for a cash account as of a day,
    with the lines behind the last two. The fourth is the statement's own
    closing balance."""

    ledger_balance_cents: int
    in_transit: tuple[Unaccounted, ...]
    outstanding: tuple[Unaccounted, ...]

    @property
    def deposits_in_transit_cents(self) -> int:
        return sum(item.amount_cents for item in self.in_transit)

    @property
    def outstanding_payments_cents(self) -> int:
        return sum(item.amount_cents for item in self.outstanding)

    @property
    def bank_balance_cents(self) -> int:
        """What rule 9 says the bank shows: the books' balance, less what
        has not reached the bank, plus what has not left it."""
        return (
            self.ledger_balance_cents
            - self.deposits_in_transit_cents
            + self.outstanding_payments_cents
        )


# One statement gives the balance and every line the bank has not seen, so
# the three figures are one moment of the journal: a line posted while they
# are read is in all of them or in none. A line is accounted for when its
# entry is the opening entry, or a bank line posted by the day is matched
# to it. The outer join keeps the balance when no line is unaccounted for.
_FIGURES_SQL = """
WITH cash AS (
  SELECT l.id, l.line_number, l.entry_id, l.amount_cents,
         e.kind, e.entry_date, e.memo,
         (e.kind = 'opening' OR EXISTS (
            SELECT 1 FROM bank_match m JOIN bank_line b ON b.id = m.bank_line_id
            WHERE m.journal_line_id = l.id AND b.posted_date <= %s)) AS at_bank
  FROM journal_line l JOIN journal_entry e ON e.id = l.entry_id
  WHERE l.association_id = %s AND l.account_id = %s AND e.entry_date <= %s
)
SELECT t.balance, c.id, c.entry_id, c.kind, c.entry_date, c.memo, c.amount_cents
FROM (SELECT COALESCE(SUM(amount_cents), 0)::bigint AS balance FROM cash) t
LEFT JOIN cash c ON NOT c.at_bank
ORDER BY c.entry_date, c.entry_id, c.line_number
"""


def figures(association_id: UUID, cash_account_id: UUID, last_day: date) -> Figures:
    """The books' balance of a cash account as of a day, with its deposits
    in transit and its outstanding payments, each oldest first."""
    with connection.cursor() as cursor:
        cursor.execute(
            _FIGURES_SQL, [last_day, association_id, cash_account_id, last_day]
        )
        rows = cursor.fetchall()
    in_transit: list[Unaccounted] = []
    outstanding: list[Unaccounted] = []
    for _, line_id, entry_id, kind, entry_date, memo, cents in rows:
        if line_id is None:
            continue
        item = Unaccounted(line_id, entry_id, kind, entry_date, memo, abs(int(cents)))
        (in_transit if cents > 0 else outstanding).append(item)
    return Figures(int(rows[0][0]), tuple(in_transit), tuple(outstanding))
