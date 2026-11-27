"""close_fiscal_year: carry a fiscal year's revenue less its expenses into
each fund's balance, and record that the year is closed. A closed year does
not reopen.

The entry is dated the first day of the next fiscal year and is of the kind
`year_end`. Every month of the year being closed is locked by then, and
nothing posts into a closed month (ledger rule 5), so the entry cannot be
dated in the year it closes. It is the first entry of the new year, and a
statement counts its lines as before that year.
"""

import datetime
from uuid import UUID

from django.db import models
from django.db.models import Sum
from pydantic import BaseModel

from actions.actor import CommandContext
from actions.registry import Command, CommandError, CommandPayload, register
from ledger.commands import ADMIN_ACCOUNTANT
from ledger.commands.close_period import first_day_of
from ledger.models import Account, FiscalYearClose, Fund, JournalLine, Period
from ledger.posting import Line, post_entry
from ledger.types import Month
from tenancy.models import Association

# The types of account a year end brings to zero, and the type of the
# account that takes the difference in each fund.
RESULT_TYPES = ("revenue", "expense")
FUND_BALANCE_TYPE = "equity"


class CloseFiscalYearPayload(CommandPayload):
    association_id: UUID
    # The fiscal year, named by its first month, as a budget's is.
    fiscal_year: Month


class CloseFiscalYearFund(BaseModel):
    """What one fund's balance took in: the year's revenue less its
    expenses, a signed whole number of cents. Negative for a loss, and zero
    for a fund with nothing to close."""

    code: str
    net_cents: int


class CloseFiscalYearResult(BaseModel):
    fiscal_year_close_id: UUID
    # None when the year had nothing to close and no entry was posted.
    closing_entry_id: UUID | None
    # Every fund of the association, in code order.
    funds: list[CloseFiscalYearFund]


def year_span(fiscal_year: str) -> tuple[datetime.date, datetime.date, datetime.date]:
    """Of a fiscal year named by its first month, written YYYY-MM: its
    first day, its last day, and the day after that, which is the first day
    of the next fiscal year."""
    first_day = first_day_of(fiscal_year)
    next_first_day = datetime.date(first_day.year + 1, first_day.month, 1)
    return first_day, next_first_day - datetime.timedelta(days=1), next_first_day


@register
class CloseFiscalYear(Command):
    name = "close_fiscal_year"
    Payload = CloseFiscalYearPayload
    Result = CloseFiscalYearResult
    permission_roles = ADMIN_ACCOUNTANT
    # Closing a year cannot be undone, and it is the accountant's sign-off
    # on the year. An agent may propose it and nothing more, whatever level
    # is set.
    agent_may_execute = False

    @staticmethod
    def references(
        payload: CloseFiscalYearPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(Association, payload.association_id)]

    @staticmethod
    def association_of(payload: CloseFiscalYearPayload) -> UUID | None:
        return payload.association_id

    @staticmethod
    def handle(
        payload: CloseFiscalYearPayload, ctx: CommandContext
    ) -> CloseFiscalYearResult:
        association_id = payload.association_id
        # S, E and N of the spec: the year's first day, its last day, and
        # the first day of the next fiscal year.
        first_day, last_day, next_first_day = year_span(payload.fiscal_year)
        # 1. Two closes for one association take turns: the second waits
        # here, then finds the first one's row. The lock is the no-key
        # kind, so it does not block inserts that reference the row.
        association = Association.objects.select_for_update(no_key=True).get(
            pk=association_id
        )
        # 2. No fund: the association has no ledger.
        if not Fund.objects.filter(association_id=association_id).exists():
            raise CommandError("not_set_up")
        # 3. A fiscal year starts in the association's own first month.
        if first_day.month != association.fiscal_year_start_month:
            raise CommandError("not_fiscal_year_start")
        # 4. A year is closed once.
        if FiscalYearClose.objects.filter(
            association_id=association_id, first_month=first_day
        ).exists():
            raise CommandError("year_already_closed")
        # 5. The books reach the end of that year, and do not begin after
        # it.
        periods = Period.objects.filter(association_id=association_id)
        if not periods.filter(last_day=last_day).exists():
            raise CommandError("no_period")
        # 6. Every month of the year is locked. Months close in order, so
        # every month before the year is locked as well, and nothing dated
        # by the year's last day can be posted from here on.
        if periods.filter(
            first_day__gte=first_day, last_day__lte=last_day, status="open"
        ).exists():
            raise CommandError("year_open")
        # 7. The entry is dated the first day of the next year, which needs
        # its month.
        if not periods.filter(first_day=next_first_day).exists():
            raise CommandError("next_year_not_open")
        # 8. The lines that bring every revenue and expense account to zero
        # as of the year's last day, and what each fund's balance takes.
        lines, funds = closing_lines(association_id, last_day)
        # 9. One entry, dated the first day of the next fiscal year; none
        # when no account has anything to close. `post_entry` finds that
        # day's month and refuses a closed one: the first month of a year
        # does not close until the year before it is closed, so it is open.
        entry = None
        if lines:
            entry = post_entry(
                ctx,
                association_id=association_id,
                entry_date=next_first_day,
                kind="year_end",
                memo=f"Close of fiscal year {payload.fiscal_year}",
                command_name=CloseFiscalYear.name,
                lines=lines,
            )
        # 10. The year is closed, by the caller.
        row = FiscalYearClose.objects.create(
            company_id=ctx.company_id,
            association_id=association_id,
            first_month=first_day,
            last_day=last_day,
            closing_entry=entry,
            closed_by_type=ctx.actor.type,
            closed_by_id=ctx.actor.id,
        )
        return CloseFiscalYearResult(
            fiscal_year_close_id=row.id,
            closing_entry_id=None if entry is None else entry.id,
            funds=funds,
        )


def closing_lines(
    association_id: UUID, last_day: datetime.date
) -> tuple[list[Line], list[CloseFiscalYearFund]]:
    """The lines of the entry that closes the fiscal year ending on
    `last_day`, in account code order, and what each fund's balance takes,
    in fund code order.

    For every revenue and expense account, the signed amounts of its lines
    dated on or before `last_day` are added up. The lines of earlier
    `year_end` entries are among them, which is what leaves only this
    year's result. Each account whose sum is not zero gets one line of the
    opposite amount, and each fund whose lines so far do not add up to zero
    gets one more, on its fund balance account, for the difference. No
    line at all means the year had nothing to close.
    """
    accounts = {
        account.id: account
        for account in Account.objects.filter(association_id=association_id)
    }
    sums = (
        JournalLine.objects.filter(
            association_id=association_id,
            entry__entry_date__lte=last_day,
            account__type__in=RESULT_TYPES,
        )
        .values_list("account_id")
        .annotate(total=Sum("amount_cents"))
    )
    lines: list[Line] = []
    # By fund: what the fund's lines so far add up to. Revenue is a credit
    # balance and is closed by a debit, so this is revenue less expenses.
    carried: dict[UUID, int] = {}
    for account_id, total in sums:
        if not total:
            continue
        account = accounts[account_id]
        lines.append(Line(account, -int(total)))
        carried[account.fund_id] = carried.get(account.fund_id, 0) - int(total)
    funds = []
    for fund in Fund.objects.filter(association_id=association_id).order_by("code"):
        net_cents = carried.get(fund.id, 0)
        funds.append(CloseFiscalYearFund(code=fund.code, net_cents=net_cents))
        if net_cents:
            # The fund's own balance account: the one account of the type
            # `equity` the chart gives each fund.
            balance_account = min(
                (
                    account
                    for account in accounts.values()
                    if account.fund_id == fund.id and account.type == FUND_BALANCE_TYPE
                ),
                key=lambda account: account.code,
            )
            lines.append(Line(balance_account, -net_cents))
    lines.sort(key=lambda line: line.account.code)
    return lines, funds
