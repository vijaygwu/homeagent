"""open_bank_account: put a bank account behind one of an association's two
cash accounts, on the ledger's first day, with the cash the opening entry
gave that account. A bank account opened on any other day is a later
child."""

from typing import Annotated, Literal
from uuid import UUID

from django.db import models
from django.db.models import Sum
from pydantic import BaseModel, Field

from actions.actor import CommandContext
from actions.registry import (
    Cents,
    Command,
    CommandError,
    CommandPayload,
    IsoDate,
    register,
)
from ledger.commands import ADMIN_ACCOUNTANT
from ledger.models import (
    MAX_BANK_NAME_LENGTH,
    Account,
    BankAccount,
    JournalLine,
    Period,
)
from tenancy.models import Association

CashAccountRole = Literal["operating_cash", "reserve_cash"]
BankAccountName = Annotated[str, Field(min_length=1, max_length=MAX_BANK_NAME_LENGTH)]


class OpenBankAccountPayload(CommandPayload):
    association_id: UUID
    # The cash account the bank account stands behind.
    account_role: CashAccountRole
    name: BankAccountName
    opened_on: IsoDate
    opening_balance_cents: Cents


class OpenBankAccountResult(BaseModel):
    bank_account_id: UUID


def opening_cash_cents(association_id: UUID, cash_account_id: UUID) -> int:
    """What the `opening` entry gave a cash account, or zero if it gave it
    nothing."""
    total = JournalLine.objects.filter(
        association_id=association_id,
        account_id=cash_account_id,
        entry__kind="opening",
    ).aggregate(total=Sum("amount_cents"))["total"]
    return int(total or 0)


@register
class OpenBankAccount(Command):
    name = "open_bank_account"
    Payload = OpenBankAccountPayload
    Result = OpenBankAccountResult
    permission_roles = ADMIN_ACCOUNTANT

    @staticmethod
    def references(
        payload: OpenBankAccountPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(Association, payload.association_id)]

    @staticmethod
    def association_of(payload: OpenBankAccountPayload) -> UUID | None:
        return payload.association_id

    @staticmethod
    def handle(
        payload: OpenBankAccountPayload, ctx: CommandContext
    ) -> OpenBankAccountResult:
        association_id = payload.association_id
        # The association row, and then the row of the ledger's first
        # month, both with the no-key lock. The first makes two openings of
        # one cash account take turns. The second is the lock a close of
        # that month takes: this and that close wait for each other, so a
        # bank account never appears behind a month that closed without it.
        Association.objects.select_for_update(no_key=True).get(pk=association_id)
        first_period = (
            Period.objects.select_for_update(no_key=True)
            .filter(association_id=association_id)
            .order_by("first_day")
            .first()
        )
        if first_period is None:
            raise CommandError("not_set_up")
        if first_period.status != "open":
            raise CommandError("period_closed")

        cash = Account.objects.get(
            association_id=association_id, role=payload.account_role
        )
        if BankAccount.objects.filter(cash_account_id=cash.id).exists():
            raise CommandError("already_open")
        # The bank account starts where the books start: on the ledger's
        # first day, with what the opening entry gave the cash account.
        if (
            payload.opened_on != first_period.first_day
            or payload.opening_balance_cents
            != opening_cash_cents(association_id, cash.id)
        ):
            raise CommandError("opening_mismatch")

        account = BankAccount.objects.create(
            company_id=ctx.company_id,
            association_id=association_id,
            cash_account=cash,
            name=payload.name,
            opened_on=payload.opened_on,
            opening_balance_cents=payload.opening_balance_cents,
        )
        return OpenBankAccountResult(bank_account_id=account.id)
