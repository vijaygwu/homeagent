"""The month's sheet of the close desk: what the desk shows of an
association's earliest open month and what the close agent's runner goes
by (docs/specs/m4-5-1-close-desk.md, "The month's sheet" and "The steps").

`close_sheet(association_id, today)` reads and writes nothing, and takes no
lock. It works out, ahead of the ledger's commands and by their own rules:

- the month, with what its close checks, asked of the close itself
  (`ledger.commands.close_period.close_conditions`);
- for each bank account opened by the month's last day, its statement of
  the month and the place of each line: `matched`, `to_record`, `by_rule`
  or `unplaced`, the first that fits, read in line order with the two
  functions `match_bank_statement` asks of each line;
- the four figures `reconcile_bank_account` will store once the steps are
  carried out, from `ledger.bank.figures`;
- `entries`, the number of journal entries dated by the month's last day
  that are no bank's item;
- `readiness`, the first reason the month waits or needs a person, or
  `ready`;
- and `figures_sha256`, the hash of what a carried-out step leaves as it
  was. A step moves lines from one place to another and changes none of the
  hashed values, so the hash changes only when the books or the bank's side
  change by something other than the steps.

`close_steps(sheet)` gives the commands that close a `ready` month, in
their order, each with its payload as the action layer stores it.

What the sheet works out ahead of the commands is held to the commands' own
results by a test: the lines `match_bank_statement` matches are the ones
that were `by_rule`, and the four figures `reconcile_bank_account` stores
are the sheet's.
"""

import datetime
import hashlib
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from ledger.bank import accounts_for, figures, journal_lines_for
from ledger.commands import close_period
from ledger.commands.close_period import CloseCondition
from ledger.commands.record_bank_item import ITEM_ACCOUNTS
from ledger.models import (
    Account,
    BankAccount,
    BankLine,
    BankReconciliation,
    BankStatement,
    JournalEntry,
    Period,
)
from world.generator import dump_line

# The four places of a statement's line, in the order they are tried.
MATCHED = "matched"
TO_RECORD = "to_record"
BY_RULE = "by_rule"
UNPLACED = "unplaced"
PLACES = (MATCHED, TO_RECORD, BY_RULE, UNPLACED)

# What a month is ready for, in the order the reasons are looked at. The
# first three make the month wait: nothing is to be done about them here.
# The next four need a person. `ready` can be prepared.
NO_OPEN_MONTH = "no_open_month"
NOT_ENDED = "not_ended"
NO_STATEMENT = "no_statement"
PRIOR_YEAR_OPEN = "prior_year_open"
NOT_TIED = "not_tied"
UNPLACED_LINE = "unplaced_line"
OUT_OF_BALANCE = "out_of_balance"
READY = "ready"
WAITS = (NO_OPEN_MONTH, NOT_ENDED, NO_STATEMENT)
NEEDS_PERSON = (PRIOR_YEAR_OPEN, NOT_TIED, UNPLACED_LINE, OUT_OF_BALANCE)

# The four commands a close is made of, as a step names them.
MATCH_COMMAND = "match_bank_statement"
RECORD_COMMAND = "record_bank_item"
RECONCILE_COMMAND = "reconcile_bank_account"
CLOSE_COMMAND = "close_period"
STEP_COMMANDS = (MATCH_COMMAND, RECORD_COMMAND, RECONCILE_COMMAND, CLOSE_COMMAND)


@dataclass(frozen=True)
class SheetLine:
    """One line of a statement, with its place."""

    id: UUID
    line_no: int
    posted_date: datetime.date
    kind: str
    direction: str
    amount_cents: int
    reference: str
    description: str
    place: str


@dataclass(frozen=True)
class After:
    """The four figures of ledger rule 9 as they will stand once the steps
    are carried out, and what they then differ by."""

    statement_closing_cents: int
    ledger_balance_cents: int
    deposits_in_transit_cents: int
    outstanding_payments_cents: int

    @property
    def difference_cents(self) -> int:
        """The statement's closing balance, less the books' balance, plus
        the deposits in transit, less the outstanding payments."""
        return (
            self.statement_closing_cents
            - self.ledger_balance_cents
            + self.deposits_in_transit_cents
            - self.outstanding_payments_cents
        )


@dataclass(frozen=True)
class SheetAccount:
    """One bank account, with its statement of the month, or none."""

    bank_account_id: UUID
    name: str
    statement_id: UUID | None = None
    opening_balance_cents: int | None = None
    closing_balance_cents: int | None = None
    line_count: int | None = None
    # The statement's lines, in line order; none with no statement.
    lines: tuple[SheetLine, ...] = ()
    # None with no statement.
    after: After | None = None
    # Whether the statement has a reconciliation. The desk is told nothing
    # of it but the close's own condition; it says which steps are needed.
    reconciled: bool = False

    def placed(self, place: str) -> tuple[SheetLine, ...]:
        """The lines in one place, in line order."""
        return tuple(line for line in self.lines if line.place == place)


@dataclass(frozen=True)
class Sheet:
    """The sheet of an association's earliest open month."""

    association_id: UUID
    # None when the association has no open month.
    period: Period | None
    conditions: tuple[CloseCondition, ...]
    accounts: tuple[SheetAccount, ...]
    entries: int
    readiness: str

    @property
    def month(self) -> str | None:
        """The month written YYYY-MM, or None with no open month."""
        return None if self.period is None else month_label(self.period)

    @property
    def hashed(self) -> dict[str, Any] | None:
        """What `figures_sha256` is the hash of, as named values: the
        month, `entries`, and for each account its id, its statement's id,
        closing balance and number of lines, each fee and interest line of
        the statement, whatever its place, and the first three figures
        after the steps. It holds no count of places. None unless there is
        a month and every account has its statement."""
        if self.period is None:
            return None
        accounts = []
        for account in self.accounts:
            if account.statement_id is None or account.after is None:
                return None
            accounts.append(
                {
                    "bank_account_id": str(account.bank_account_id),
                    "statement_id": str(account.statement_id),
                    "closing_balance_cents": account.closing_balance_cents,
                    "line_count": account.line_count,
                    "items": [
                        {
                            "line_no": line.line_no,
                            "kind": line.kind,
                            "amount_cents": line.amount_cents,
                        }
                        for line in account.lines
                        if line.kind in ITEM_ACCOUNTS
                    ],
                    "ledger_balance_cents": account.after.ledger_balance_cents,
                    "deposits_in_transit_cents": (
                        account.after.deposits_in_transit_cents
                    ),
                    "outstanding_payments_cents": (
                        account.after.outstanding_payments_cents
                    ),
                }
            )
        return {"month": self.month, "entries": self.entries, "accounts": accounts}

    @property
    def figures_sha256(self) -> str | None:
        """The SHA-256 of `hashed`, or None when there is nothing to hash."""
        hashed = self.hashed
        return None if hashed is None else sha256_of(hashed)


@dataclass(frozen=True)
class Step:
    """One command of a close, with its payload as the action layer stores
    it: ids as text."""

    command: str
    payload: dict[str, str]


def month_label(period: Period) -> str:
    """A month of the ledger written YYYY-MM."""
    return period.first_day.isoformat()[:7]


def sha256_of(hashed: dict[str, Any]) -> str:
    """The SHA-256 of a sheet's hashed values as one line of the world's
    canonical form of JSON: sorted keys, no spaces, ASCII only."""
    return hashlib.sha256(dump_line(hashed).encode("ascii")).hexdigest()


def earliest_open_month(association_id: UUID) -> Period | None:
    """The association's earliest open month, or None when it has none."""
    return (
        Period.objects.filter(association_id=association_id, status="open")
        .order_by("first_day")
        .first()
    )


def readiness_of(
    last_day: datetime.date,
    today: datetime.date,
    conditions: Sequence[CloseCondition],
    accounts: Sequence[SheetAccount],
) -> str:
    """What a month that is open is ready for, the first that applies: it
    has not ended while its last day is not before `today`; a statement is
    missing; the year before is open; the books do not tie; a line matches
    no rule; the bank and the books would not agree; or it is ready."""
    if last_day >= today:
        return NOT_ENDED
    if any(account.statement_id is None for account in accounts):
        return NO_STATEMENT
    failed = {condition.code for condition in conditions if not condition.holds}
    if PRIOR_YEAR_OPEN in failed:
        return PRIOR_YEAR_OPEN
    if NOT_TIED in failed:
        return NOT_TIED
    if any(account.placed(UNPLACED) for account in accounts):
        return UNPLACED_LINE
    if any(
        account.after is not None and account.after.difference_cents != 0
        for account in accounts
    ):
        return OUT_OF_BALANCE
    return READY


def _account(
    association_id: UUID,
    account: BankAccount,
    period: Period,
    roles: dict[str, UUID],
) -> SheetAccount:
    """One bank account of the sheet: its statement of the month, each line
    with its place, and the figures after the steps."""
    statement = BankStatement.objects.filter(
        bank_account_id=account.id, period_id=period.id
    ).first()
    if statement is None:
        return SheetAccount(bank_account_id=account.id, name=account.name)

    has_match = set(
        BankLine.objects.filter(
            statement_id=statement.id, bankmatch__isnull=False
        ).values_list("id", flat=True)
    )
    lines: list[SheetLine] = []
    # The journal lines a `by_rule` line of this reading takes: the next
    # line cannot have them, as it could not once the first was matched.
    taken: set[UUID] = set()
    for line in BankLine.objects.filter(statement_id=statement.id).order_by("line_no"):
        if line.id in has_match:
            place = MATCHED
        elif line.kind in ITEM_ACCOUNTS:
            # A fee or an interest line: to record, on the cash account its
            # kind belongs on, in a ledger that has the other account.
            # Otherwise `record_bank_item` would refuse it, and no rule
            # matches it.
            cash_role, other_role = ITEM_ACCOUNTS[line.kind]
            on_its_account = roles.get(cash_role) == account.cash_account_id
            place = TO_RECORD if on_its_account and other_role in roles else UNPLACED
        else:
            found = journal_lines_for(line, account)
            ids = {journal_line.id for journal_line in found}
            if accounts_for(line, account, found) and not ids & taken:
                place = BY_RULE
                taken |= ids
            else:
                place = UNPLACED
        lines.append(
            SheetLine(
                id=line.id,
                line_no=line.line_no,
                posted_date=line.posted_date,
                kind=line.kind,
                direction=line.direction,
                amount_cents=line.amount_cents,
                reference=line.reference,
                description=line.description,
                place=place,
            )
        )

    # The books as they are, and then as the steps leave them: an interest
    # line to record raises the books' balance and a fee lowers it, and a
    # journal line a rule's match takes has reached the bank.
    books = figures(association_id, account.cash_account_id, period.last_day)
    ledger_balance = books.ledger_balance_cents
    for item in lines:
        if item.place == TO_RECORD:
            ledger_balance += (
                item.amount_cents if item.kind == "interest" else -item.amount_cents
            )
    after = After(
        statement_closing_cents=statement.closing_balance_cents,
        ledger_balance_cents=ledger_balance,
        deposits_in_transit_cents=books.deposits_in_transit_cents
        - sum(
            item.amount_cents
            for item in books.in_transit
            if item.journal_line_id in taken
        ),
        outstanding_payments_cents=books.outstanding_payments_cents
        - sum(
            item.amount_cents
            for item in books.outstanding
            if item.journal_line_id in taken
        ),
    )
    return SheetAccount(
        bank_account_id=account.id,
        name=account.name,
        statement_id=statement.id,
        opening_balance_cents=statement.opening_balance_cents,
        closing_balance_cents=statement.closing_balance_cents,
        line_count=statement.line_count,
        lines=tuple(lines),
        after=after,
        reconciled=BankReconciliation.objects.filter(
            statement_id=statement.id
        ).exists(),
    )


def close_sheet(association_id: UUID, today: datetime.date) -> Sheet:
    """The sheet of an association's earliest open month, as of `today`.
    The company must be set. Nothing is written and no lock is taken."""
    period = earliest_open_month(association_id)
    if period is None:
        return Sheet(association_id, None, (), (), 0, NO_OPEN_MONTH)
    # Asked of the close itself, through its module, so that the handler
    # and the desk read one function.
    conditions = tuple(close_period.close_conditions(period))
    roles = dict(
        Account.objects.filter(association_id=association_id).values_list("role", "id")
    )
    accounts = tuple(
        _account(association_id, account, period, roles)
        for account in BankAccount.objects.filter(
            association_id=association_id, opened_on__lte=period.last_day
        ).order_by("cash_account__code", "id")
    )
    # Every entry dated by the month's last day but the bank's items, which
    # the steps themselves post. No posted entry is deleted and the months
    # before are closed, so the number changes exactly when an entry other
    # than a bank's item is posted into the month.
    entries = (
        JournalEntry.objects.filter(
            association_id=association_id, entry_date__lte=period.last_day
        )
        .exclude(kind="bank_item")
        .count()
    )
    return Sheet(
        association_id=association_id,
        period=period,
        conditions=conditions,
        accounts=accounts,
        entries=entries,
        readiness=readiness_of(period.last_day, today, conditions, accounts),
    )


def close_steps(sheet: Sheet) -> tuple[Step, ...]:
    """The steps that close a month that is `ready`, in their order; none
    for any other month. For each bank account, in the sheet's order: the
    statement is matched by rule when a line is `by_rule`; each `to_record`
    line is recorded, in line order; and the account is reconciled when its
    statement has no reconciliation. Then the month is closed. A step that
    is not needed is not there."""
    if sheet.readiness != READY or sheet.period is None:
        return ()
    steps: list[Step] = []
    for account in sheet.accounts:
        statement = {"statement_id": str(account.statement_id)}
        if account.placed(BY_RULE):
            steps.append(Step(MATCH_COMMAND, statement))
        steps.extend(
            Step(RECORD_COMMAND, {"bank_line_id": str(line.id)})
            for line in account.placed(TO_RECORD)
        )
        if not account.reconciled:
            steps.append(Step(RECONCILE_COMMAND, statement))
    steps.append(
        Step(
            CLOSE_COMMAND,
            {
                "association_id": str(sheet.association_id),
                "period": month_label(sheet.period),
            },
        )
    )
    return tuple(steps)
