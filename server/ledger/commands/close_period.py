"""close_period: check that a month's books tie, store every account's
figures for it, and lock the month. A closed month does not reopen.

What stops a close is one rule, `close_conditions`: the handler refuses
with the first condition that does not hold, and the close desk
(docs/specs/m4-5-1-close-desk.md) asks for all of them, to show them."""

import datetime
from collections.abc import Iterator
from dataclasses import dataclass
from uuid import UUID

from django.db import models
from django.db.models import Q, Sum
from django.db.models.functions import Now
from pydantic import BaseModel

from actions.actor import CommandContext
from actions.registry import Command, CommandError, CommandPayload, register
from ledger.balances import fund_totals
from ledger.checks import (
    bank_problems,
    document_link_problems,
    interfund_problems,
    owner_ledger_problems,
    vendor_ledger_problems,
)
from ledger.commands import ADMIN_ACCOUNTANT
from ledger.models import (
    Account,
    BankAccount,
    BankReconciliation,
    FiscalYearClose,
    Fund,
    JournalLine,
    Period,
    PeriodBalance,
)
from ledger.types import Month
from tenancy.models import Association

# The longest `detail` a refused close carries: the first problem, cut here.
DETAIL_LENGTH = 200

# The five checks of ledger/checks.py, in the order the close runs them.
CHECKS = (
    owner_ledger_problems,
    vendor_ledger_problems,
    interfund_problems,
    document_link_problems,
    bank_problems,
)


class ClosePeriodPayload(CommandPayload):
    association_id: UUID
    period: Month


class ClosePeriodResult(BaseModel):
    period_id: UUID
    # The number of balances stored: one per account of the chart.
    accounts: int
    # The closing balances on each side. The two are equal.
    closing_debit_cents: int
    closing_credit_cents: int


def first_day_of(period: str) -> datetime.date:
    """The first day of a Month, which is written YYYY-MM."""
    return datetime.date(int(period[:4]), int(period[5:]), 1)


def first_problem(association_id: UUID, as_of: datetime.date) -> str | None:
    """The first reason the books do not tie as of a date, or None if they
    do: a fund whose lines do not sum to zero, then whatever the five checks
    report, in their order."""
    totals = fund_totals(association_id, as_of)
    codes = dict(
        Fund.objects.filter(association_id=association_id).values_list("id", "code")
    )
    for fund_id in sorted(totals, key=lambda fund_id: codes[fund_id]):
        if totals[fund_id] != 0:
            return (
                f"the {codes[fund_id]} fund is off by {totals[fund_id]} cents "
                f"as of {as_of}"
            )
    for check in CHECKS:
        problems = check(association_id, as_of)
        if problems:
            return problems[0]
    return None


@dataclass(frozen=True)
class CloseCondition:
    """One thing a month's close checks, and whether it holds now."""

    # The code the close refuses with when the condition does not hold.
    code: str
    holds: bool
    # What the refusal carries besides its code: the first problem of the
    # books, cut to DETAIL_LENGTH, for `not_tied` that does not hold; the
    # bank account's name, cut the same way, for `not_reconciled`; None
    # otherwise, and the refusal's detail is then its code.
    detail: str | None = None
    # For `not_reconciled`: the bank account the condition is about.
    bank_account_id: UUID | None = None
    bank_account_name: str | None = None


def close_conditions(period: Period) -> Iterator[CloseCondition]:
    """What the close of a month checks, one condition for each check, in
    the order the close refuses: `earlier_period_open`, `prior_year_open`,
    `not_tied`, and one `not_reconciled` for each bank account opened by the
    month's last day, in the order of its cash account's code.

    A condition is worked out only when it is asked for: nothing is read
    for one until the one before it has been taken. The handler stops at
    the first that does not hold, and so reads no more than it did when the
    four checks were written in it. It asks after it has locked the month;
    the close desk asks for all of them, with no lock.
    """
    association_id = period.association_id

    # Months close in order.
    yield CloseCondition(
        "earlier_period_open",
        not Period.objects.filter(
            association_id=association_id,
            first_day__lt=period.first_day,
            status="open",
        ).exists(),
    )

    # The first month of a fiscal year does not close until the year before
    # it is closed: the entry that closes that year is dated this month's
    # first day, so this month must still be open when it is posted. The
    # ledger's own first month has no year before it in the books and is
    # not held up.
    yield CloseCondition(
        "prior_year_open",
        not (
            period.first_day.month
            == Association.objects.values_list(
                "fiscal_year_start_month", flat=True
            ).get(pk=association_id)
            and Period.objects.filter(
                association_id=association_id, first_day__lt=period.first_day
            ).exists()
            and not FiscalYearClose.objects.filter(
                association_id=association_id,
                last_day=period.first_day - datetime.timedelta(days=1),
            ).exists()
        ),
    )

    # The books tie as of the month's last day. The bank check is the last
    # of the five, so a reconciliation the books have moved away from ends
    # here.
    problem = first_problem(association_id, period.last_day)
    yield CloseCondition(
        "not_tied",
        problem is None,
        None if problem is None else problem[:DETAIL_LENGTH],
    )

    # Ledger rule 9: every bank account opened by the month's last day has
    # a statement for the month, and the statement has a reconciliation.
    # The bank check above has found the latest one sound. An association
    # with no bank account closes without one.
    for account in BankAccount.objects.filter(
        association_id=association_id, opened_on__lte=period.last_day
    ).order_by("cash_account__code", "id"):
        yield CloseCondition(
            "not_reconciled",
            BankReconciliation.objects.filter(
                statement__bank_account_id=account.id, statement__period_id=period.id
            ).exists(),
            account.name[:DETAIL_LENGTH],
            bank_account_id=account.id,
            bank_account_name=account.name,
        )


def period_figures(period: Period) -> dict[UUID, tuple[int, int, int]]:
    """(opening, debits, credits) for every account of the period's
    association, from the journal lines: the signed sum of the lines dated
    before the period, and the debits and the credits dated in it, each zero
    or more. An account with no line is there with zeros."""
    figures: dict[UUID, tuple[int, int, int]] = dict.fromkeys(
        Account.objects.filter(association_id=period.association_id).values_list(
            "id", flat=True
        ),
        (0, 0, 0),
    )
    in_period = Q(entry__entry_date__gte=period.first_day)
    sums = (
        JournalLine.objects.filter(
            association_id=period.association_id,
            entry__entry_date__lte=period.last_day,
        )
        .values_list("account_id")
        .annotate(
            opening=Sum(
                "amount_cents", filter=Q(entry__entry_date__lt=period.first_day)
            ),
            debits=Sum("amount_cents", filter=in_period & Q(amount_cents__gt=0)),
            credits=Sum("amount_cents", filter=in_period & Q(amount_cents__lt=0)),
        )
    )
    for account_id, opening, debits, credits in sums:
        figures[account_id] = (int(opening or 0), int(debits or 0), -int(credits or 0))
    return figures


@register
class ClosePeriod(Command):
    name = "close_period"
    Payload = ClosePeriodPayload
    Result = ClosePeriodResult
    permission_roles = ADMIN_ACCOUNTANT

    @staticmethod
    def references(
        payload: ClosePeriodPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(Association, payload.association_id)]

    @staticmethod
    def association_of(payload: ClosePeriodPayload) -> UUID | None:
        return payload.association_id

    @staticmethod
    def handle(payload: ClosePeriodPayload, ctx: CommandContext) -> ClosePeriodResult:
        association_id = payload.association_id
        # 1. Lock the period. Every post reads its period FOR SHARE, so a
        # post that has not committed makes this wait, and a post that
        # starts later waits for this. The lock is the no-key kind: it does
        # not block the foreign-key check of an insert that references the
        # period. Everything below is read after the lock is held, so a
        # post that committed while this waited is in the checks and in the
        # stored balances.
        try:
            period = Period.objects.select_for_update(no_key=True).get(
                association_id=association_id, first_day=first_day_of(payload.period)
            )
        except Period.DoesNotExist:
            raise CommandError("no_period") from None
        if period.status != "open":
            raise CommandError("period_closed")

        # 2 to 3a. What a close checks, in its order: months close in
        # order; the first month of a fiscal year waits for the year before
        # it; the books tie as of the month's last day; and every bank
        # account opened by then is reconciled for the month. The first
        # condition that does not hold refuses the close, and none after it
        # is worked out. Each is read after the period's lock is held.
        for condition in close_conditions(period):
            if not condition.holds:
                raise CommandError(condition.code, detail=condition.detail)

        # 4. One balance per account, with zeros for an account with no line.
        balances = PeriodBalance.objects.bulk_create(
            PeriodBalance(
                company_id=ctx.company_id,
                association_id=association_id,
                period=period,
                account_id=account_id,
                opening_cents=opening,
                debit_cents=debits,
                credit_cents=credits,
                closing_cents=opening + debits - credits,
            )
            for account_id, (opening, debits, credits) in period_figures(period).items()
        )

        # 5. Lock the month, with who closed it and when.
        Period.objects.filter(pk=period.id).update(
            status="closed",
            closed_at=Now(),
            closed_by_type=ctx.actor.type,
            closed_by_id=ctx.actor.id,
        )
        closing = [balance.closing_cents for balance in balances]
        return ClosePeriodResult(
            period_id=period.id,
            accounts=len(balances),
            closing_debit_cents=sum(cents for cents in closing if cents > 0),
            closing_credit_cents=-sum(cents for cents in closing if cents < 0),
        )
