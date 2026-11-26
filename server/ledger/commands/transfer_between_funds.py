"""transfer_between_funds: move cash from the operating account to the
reserve account, which settles what the operating fund owes the reserve
fund. This is the only direction this slice needs."""

from datetime import date
from uuid import UUID

from django.db import models
from django.db.models import Sum
from pydantic import BaseModel

from actions.actor import CommandContext
from actions.registry import (
    Command,
    CommandError,
    CommandPayload,
    IsoDate,
    register,
)
from ledger.cash import can_spare
from ledger.commands import ADMIN_ACCOUNTANT
from ledger.models import Account, JournalLine
from ledger.posting import Line, post_entry
from ledger.types import PositiveCents
from tenancy.models import Association

# The four accounts of a transfer, in the order of its lines.
TRANSFER_ROLES = (
    "due_to_reserve",
    "operating_cash",
    "reserve_cash",
    "due_from_operating",
)
TRANSFER_MEMO = "Transfer to reserve"


class TransferBetweenFundsPayload(CommandPayload):
    association_id: UUID
    transfer_date: IsoDate
    # In the payload because the spend cap is checked before the handler
    # runs.
    amount_cents: PositiveCents


class TransferBetweenFundsResult(BaseModel):
    entry_id: UUID


def owes_at_least(due_to_reserve: Account, from_date: date, amount_cents: int) -> bool:
    """Whether the operating fund owes the reserve fund at least
    `amount_cents` from `from_date` on: the credit balance of
    `due_to_reserve` over the lines dated on or before that day, and as of
    every later date on which the account has a line. A transfer backdated
    behind a later one therefore cannot settle the same debt twice.

    Call it only while the association's row is locked.
    """
    by_date = (
        JournalLine.objects.filter(
            association_id=due_to_reserve.association_id,
            account_id=due_to_reserve.id,
        )
        .values_list("entry__entry_date")
        .annotate(total=Sum("amount_cents"))
        .order_by("entry__entry_date")
    )
    # What is owed is a credit balance: the lines' sum, negated.
    owed = 0
    later: list[int] = []
    for entry_date, total in by_date:
        if entry_date <= from_date:
            owed -= int(total)
        else:
            later.append(int(total))
    if owed < amount_cents:
        return False
    for total in later:
        owed -= total
        if owed < amount_cents:
            return False
    return True


@register
class TransferBetweenFunds(Command):
    name = "transfer_between_funds"
    Payload = TransferBetweenFundsPayload
    Result = TransferBetweenFundsResult
    permission_roles = ADMIN_ACCOUNTANT
    moves_money = True

    @staticmethod
    def amount_cents(payload: TransferBetweenFundsPayload) -> int:
        return payload.amount_cents

    @staticmethod
    def references(
        payload: TransferBetweenFundsPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(Association, payload.association_id)]

    @staticmethod
    def association_of(payload: TransferBetweenFundsPayload) -> UUID | None:
        return payload.association_id

    @staticmethod
    def handle(
        payload: TransferBetweenFundsPayload, ctx: CommandContext
    ) -> TransferBetweenFundsResult:
        association_id = payload.association_id
        # 1. Lock the association, as every command that takes cash out of
        # one of its accounts does first: two of them never spend the same
        # cash, and two transfers never settle the same debt.
        Association.objects.select_for_update(no_key=True).get(pk=association_id)

        # 2. The association has a ledger.
        accounts = {
            account.role: account
            for account in Account.objects.filter(
                association_id=association_id, role__in=TRANSFER_ROLES
            )
        }
        if not accounts:
            raise CommandError("not_set_up")
        due_to, operating_cash, reserve_cash, due_from = (
            accounts[role] for role in TRANSFER_ROLES
        )

        # 3. No more than the operating fund owes, from the transfer's date
        # on.
        if not owes_at_least(due_to, payload.transfer_date, payload.amount_cents):
            raise CommandError("exceeds_owed")

        # 4. No more than the operating account can spare, from the
        # transfer's date on.
        if not can_spare(operating_cash, payload.transfer_date, payload.amount_cents):
            raise CommandError("insufficient_cash")

        # 5. The entry: the debt goes down and the cash leaves in the
        # operating fund; the cash arrives and the claim goes down in the
        # reserve fund.
        amount = payload.amount_cents
        entry = post_entry(
            ctx,
            association_id=association_id,
            entry_date=payload.transfer_date,
            kind="interfund_transfer",
            memo=TRANSFER_MEMO,
            command_name=TransferBetweenFunds.name,
            lines=[
                Line(due_to, amount),
                Line(operating_cash, -amount),
                Line(reserve_cash, amount),
                Line(due_from, -amount),
            ],
        )
        return TransferBetweenFundsResult(entry_id=entry.id)
