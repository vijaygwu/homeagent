"""record_bank_item: record something the bank did that the books do not
hold yet, a fee it took or interest it paid, and match the bank line to
the entry."""

from uuid import UUID

from django.db import models
from pydantic import BaseModel

from actions.actor import CommandContext
from actions.registry import Command, CommandError, CommandPayload, register
from ledger.bank import ALREADY_MATCHED, insert_matches
from ledger.commands import ADMIN_ACCOUNTANT
from ledger.commands.match_bank_line import association_of_bank_line
from ledger.models import Account, BankLine, BankMatch, JournalLine
from ledger.posting import Line, post_entry
from tenancy.models import Association

# For each kind of bank item: the cash account it must be on, and the
# account that takes the other side. A fee on the reserve account and
# interest on the operating account have no account in the chart.
ITEM_ACCOUNTS = {
    "fee": ("operating_cash", "expense_bank_fees"),
    "interest": ("reserve_cash", "reserve_interest_income"),
}


class RecordBankItemPayload(CommandPayload):
    bank_line_id: UUID


class RecordBankItemResult(BaseModel):
    entry_id: UUID


@register
class RecordBankItem(Command):
    name = "record_bank_item"
    Payload = RecordBankItemPayload
    Result = RecordBankItemResult
    permission_roles = ADMIN_ACCOUNTANT
    # A fee lowers cash with no cash check and no spend cap: the bank has
    # already taken the money. A person with the role may record it; an
    # agent may only propose it, so an agent cannot take cash out by
    # importing a statement with a fee on it and recording that fee.
    agent_may_execute = False

    @staticmethod
    def references(
        payload: RecordBankItemPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(BankLine, payload.bank_line_id)]

    @staticmethod
    def association_of(payload: RecordBankItemPayload) -> UUID | None:
        return association_of_bank_line(payload.bank_line_id)

    @staticmethod
    def handle(
        payload: RecordBankItemPayload, ctx: CommandContext
    ) -> RecordBankItemResult:
        line = BankLine.objects.select_related("statement__bank_account").get(
            pk=payload.bank_line_id
        )
        # The association lock of every command that matches, which is also
        # the lock of every command that lowers cash. A fee takes it and is
        # still never refused for lack of cash: books that could not say
        # what the bank did could never be reconciled.
        Association.objects.select_for_update(no_key=True).get(pk=line.association_id)
        if BankMatch.objects.filter(bank_line_id=line.id).exists():
            raise CommandError(ALREADY_MATCHED)
        if line.kind not in ITEM_ACCOUNTS:
            raise CommandError("not_a_bank_item")
        cash_role, other_role = ITEM_ACCOUNTS[line.kind]
        accounts = {
            account.role: account
            for account in Account.objects.filter(
                association_id=line.association_id, role__in=(cash_role, other_role)
            )
        }
        cash, other = accounts.get(cash_role), accounts.get(other_role)
        # The line must be on the cash account its kind belongs to, and the
        # ledger must have the account for the other side: one set up
        # before the chart had it does not.
        if (
            cash is None
            or other is None
            or line.statement.bank_account.cash_account_id != cash.id
        ):
            raise CommandError("no_account_for_item")

        # A fee: debit bank fees, credit operating cash. Interest: debit
        # reserve cash, credit interest income.
        if line.kind == "fee":
            lines = [Line(other, line.amount_cents), Line(cash, -line.amount_cents)]
        else:
            lines = [Line(cash, line.amount_cents), Line(other, -line.amount_cents)]
        entry = post_entry(
            ctx,
            association_id=line.association_id,
            entry_date=line.posted_date,
            kind="bank_item",
            memo=line.description,
            command_name=RecordBankItem.name,
            lines=lines,
        )
        cash_line_id = JournalLine.objects.values_list("id", flat=True).get(
            entry_id=entry.id, account_id=cash.id
        )
        insert_matches(line, [cash_line_id])
        return RecordBankItemResult(entry_id=entry.id)
