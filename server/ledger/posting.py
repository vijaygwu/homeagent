"""The one function that writes journal entries.

Every ledger command calls `post_entry`, and nothing else inserts into
journal_entry or journal_line. The steps are those of "Posting" in
docs/specs/m1-2-ledger-core.md.
"""

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import Literal
from uuid import UUID

from django.db import connection

from actions.actor import CommandContext
from actions.registry import CommandError
from ledger.chart import INTERFUND_ROLES
from ledger.models import Account, JournalEntry, JournalLine

Side = Literal["debit", "credit"]

# The two deferred constraint triggers of the journal, by name.
_JOURNAL_CONSTRAINTS = "journal_line_balanced, journal_entry_has_lines"


@dataclass(frozen=True)
class Line:
    """One line of an entry about to be posted."""

    account: Account
    # Signed: positive is a debit, negative a credit.
    amount_cents: int
    unit_id: UUID | None = None
    vendor_id: UUID | None = None


def signed_cents(side: Side, amount_cents: int) -> int:
    """A payload's side and positive amount as the stored signed amount."""
    return amount_cents if side == "debit" else -amount_cents


def check_lines(lines: Sequence[Line]) -> None:
    """Steps 2 and 3: an entry has at least two lines, balances inside every
    fund it touches, and moves the two interfund accounts together, so that
    what one fund owes always equals what the other is owed."""
    if len(lines) < 2:
        raise CommandError("unbalanced")
    by_fund: defaultdict[UUID, int] = defaultdict(int)
    interfund = 0
    for line in lines:
        by_fund[line.account.fund_id] += line.amount_cents
        if line.account.role in INTERFUND_ROLES:
            interfund += line.amount_cents
    if any(by_fund.values()) or interfund != 0:
        raise CommandError("unbalanced")


def _open_period_id(association_id: UUID, entry_date: date) -> UUID:
    """Step 1: the open period of the association that contains the date.

    The row is read FOR SHARE, so a close of the same month waits for this
    transaction, and this read waits for a close that has not committed yet
    and then sees the closed period.
    """
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT id, status FROM ledger_period "
            "WHERE association_id = %s AND first_day <= %s AND last_day >= %s "
            "FOR SHARE",
            [association_id, entry_date, entry_date],
        )
        row = cursor.fetchone()
    if row is None:
        raise CommandError("no_period")
    period_id: UUID = row[0]
    if row[1] != "open":
        raise CommandError("period_closed")
    return period_id


def post_entry(
    ctx: CommandContext,
    *,
    association_id: UUID,
    entry_date: date,
    kind: str,
    memo: str,
    command_name: str,
    lines: Sequence[Line],
    reverses: JournalEntry | None = None,
) -> JournalEntry:
    """Post one entry with its lines and return it.

    Raises CommandError `no_period`, `period_closed` or `unbalanced`. Any
    database error is left to propagate, which ends the call as `failed`.
    """
    period_id = _open_period_id(association_id, entry_date)
    check_lines(lines)

    # 4. The entry, then its lines in the order given.
    entry = JournalEntry.objects.create(
        company_id=ctx.company_id,
        association_id=association_id,
        period_id=period_id,
        entry_date=entry_date,
        kind=kind,
        memo=memo,
        line_count=len(lines),
        actor_type=ctx.actor.type,
        actor_id=ctx.actor.id,
        command_name=command_name,
        request_id=ctx.request_id,
        reverses_entry=reverses,
    )
    JournalLine.objects.bulk_create(
        JournalLine(
            company_id=ctx.company_id,
            association_id=association_id,
            entry=entry,
            line_number=number,
            account=line.account,
            fund_id=line.account.fund_id,
            subledger=line.account.subledger,
            unit_id=line.unit_id,
            vendor_id=line.vendor_id,
            amount_cents=line.amount_cents,
        )
        for number, line in enumerate(lines, start=1)
    )

    # 5. Run the two deferred triggers now. An error here is raised inside
    # the handler's own block, so the call ends `failed` with its audit entry
    # kept; left to COMMIT, it would take the audit entry with it. Then set
    # them back, or the next entry in this transaction would be checked on
    # its first insert, before it has its lines.
    with connection.cursor() as cursor:
        cursor.execute(f"SET CONSTRAINTS {_JOURNAL_CONSTRAINTS} IMMEDIATE")
        cursor.execute(f"SET CONSTRAINTS {_JOURNAL_CONSTRAINTS} DEFERRED")
    return entry
