"""set_up_ledger: give an association its funds, chart, periods and opening
balances."""

import calendar
import datetime
from typing import Annotated
from uuid import UUID

from django.db import models
from pydantic import AfterValidator, BaseModel
from pydantic_core import PydanticCustomError

from actions.actor import CommandContext
from actions.registry import Cents, Command, CommandError, CommandPayload, register
from ledger.chart import ACCOUNTS, FUNDS
from ledger.commands import ADMIN_ACCOUNTANT
from ledger.models import Account, Fund, Period
from ledger.posting import Line, post_entry
from ledger.types import Month
from tenancy.models import Association

PERIODS_CREATED = 12
# The last month a ledger can start in and still have all twelve of its
# periods inside the years a Month can name.
LAST_FIRST_PERIOD = "2099-01"


def _leaves_room_for_twelve_periods(value: str) -> str:
    if value > LAST_FIRST_PERIOD:
        raise PydanticCustomError("first_period_too_late", "must be 2099-01 or earlier")
    return value


class SetUpLedgerPayload(CommandPayload):
    association_id: UUID
    first_period: Annotated[Month, AfterValidator(_leaves_room_for_twelve_periods)]
    opening_operating_cash_cents: Cents
    opening_reserve_cash_cents: Cents


class SetUpLedgerResult(BaseModel):
    operating_fund_id: UUID
    reserve_fund_id: UUID
    first_period_id: UUID
    # None when both opening amounts are zero.
    opening_entry_id: UUID | None


def month_spans(
    first_period: str, count: int
) -> list[tuple[datetime.date, datetime.date]]:
    """The first and last day of `count` consecutive months from `first_period`."""
    year, month = (int(part) for part in first_period.split("-"))
    spans = []
    for _ in range(count):
        last = calendar.monthrange(year, month)[1]
        spans.append((datetime.date(year, month, 1), datetime.date(year, month, last)))
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return spans


@register
class SetUpLedger(Command):
    name = "set_up_ledger"
    Payload = SetUpLedgerPayload
    Result = SetUpLedgerResult
    permission_roles = ADMIN_ACCOUNTANT

    @staticmethod
    def references(
        payload: SetUpLedgerPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(Association, payload.association_id)]

    @staticmethod
    def association_of(payload: SetUpLedgerPayload) -> UUID | None:
        return payload.association_id

    @staticmethod
    def handle(payload: SetUpLedgerPayload, ctx: CommandContext) -> SetUpLedgerResult:
        association_id = payload.association_id
        # Two calls for one association run one after the other: the second
        # waits here, then finds the first one's funds. The lock is the
        # no-key kind, so it does not block inserts that reference the row.
        Association.objects.select_for_update(no_key=True).get(pk=association_id)
        if Fund.objects.filter(association_id=association_id).exists():
            raise CommandError("already_set_up")

        funds = {
            fund.code: Fund.objects.create(
                company_id=ctx.company_id,
                association_id=association_id,
                code=fund.code,
                name=fund.name,
            )
            for fund in FUNDS
        }
        accounts = {
            account.role: account
            for account in Account.objects.bulk_create(
                Account(
                    company_id=ctx.company_id,
                    association_id=association_id,
                    fund=funds[row.fund],
                    code=row.code,
                    role=row.role,
                    name=row.name,
                    type=row.type,
                    subledger=row.subledger,
                )
                for row in ACCOUNTS
            )
        }
        periods = Period.objects.bulk_create(
            Period(
                company_id=ctx.company_id,
                association_id=association_id,
                first_day=first_day,
                last_day=last_day,
            )
            for first_day, last_day in month_spans(
                payload.first_period, PERIODS_CREATED
            )
        )

        # Opening balances: per fund with an amount, debit that fund's cash
        # and credit that fund's balance account.
        lines: list[Line] = []
        for amount_cents, cash_role, balance_role in (
            (
                payload.opening_operating_cash_cents,
                "operating_cash",
                "operating_fund_balance",
            ),
            (
                payload.opening_reserve_cash_cents,
                "reserve_cash",
                "reserve_fund_balance",
            ),
        ):
            if amount_cents > 0:
                lines.append(Line(accounts[cash_role], amount_cents))
                lines.append(Line(accounts[balance_role], -amount_cents))
        opening_entry_id = None
        if lines:
            opening_entry_id = post_entry(
                ctx,
                association_id=association_id,
                entry_date=periods[0].first_day,
                kind="opening",
                memo="Opening balances",
                command_name=SetUpLedger.name,
                lines=lines,
            ).id
        return SetUpLedgerResult(
            operating_fund_id=funds["operating"].id,
            reserve_fund_id=funds["reserve"].id,
            first_period_id=periods[0].id,
            opening_entry_id=opening_entry_id,
        )
