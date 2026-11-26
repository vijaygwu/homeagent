"""reconcile_bank_account: record that a statement agrees with the books,
with the four figures of ledger rule 9 as they stand. A statement may be
reconciled again: a late entry in a month that is still open makes the
stored figures stale, and the latest reconciliation is the one that
counts."""

from uuid import UUID

from django.db import models
from pydantic import BaseModel

from actions.actor import CommandContext
from actions.registry import Command, CommandError, CommandPayload, register
from ledger.bank import figures, unmatched_line_count, unsound_lines
from ledger.commands import ADMIN_ACCOUNTANT
from ledger.commands.match_bank_statement import association_of_statement
from ledger.models import BankReconciliation, BankStatement
from tenancy.models import Association


class ReconcileBankAccountPayload(CommandPayload):
    statement_id: UUID


class ReconcileBankAccountResult(BaseModel):
    reconciliation_id: UUID
    # statement closing = ledger balance - deposits in transit
    #                     + outstanding payments
    statement_closing_cents: int
    ledger_balance_cents: int
    deposits_in_transit_cents: int
    outstanding_payments_cents: int


@register
class ReconcileBankAccount(Command):
    name = "reconcile_bank_account"
    Payload = ReconcileBankAccountPayload
    Result = ReconcileBankAccountResult
    permission_roles = ADMIN_ACCOUNTANT

    @staticmethod
    def references(
        payload: ReconcileBankAccountPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(BankStatement, payload.statement_id)]

    @staticmethod
    def association_of(payload: ReconcileBankAccountPayload) -> UUID | None:
        return association_of_statement(payload.statement_id)

    @staticmethod
    def handle(
        payload: ReconcileBankAccountPayload, ctx: CommandContext
    ) -> ReconcileBankAccountResult:
        statement = BankStatement.objects.select_related("bank_account", "period").get(
            pk=payload.statement_id
        )
        # The association is locked before anything matched is read, as in
        # every command that matches: no match is added while the figures
        # are worked out.
        Association.objects.select_for_update(no_key=True).get(
            pk=statement.association_id
        )
        account = statement.bank_account

        # 1. Statements are reconciled in order.
        if BankStatement.objects.filter(
            bank_account_id=account.id,
            period__first_day__lt=statement.period.first_day,
            bankreconciliation__isnull=True,
        ).exists():
            raise CommandError("earlier_statement_unreconciled")

        # 2. Every line of the statement is accounted for.
        unmatched = unmatched_line_count(statement.id)
        if unmatched:
            raise CommandError("unmatched_lines", detail=str(unmatched))

        # 2a. And soundly, line by line: totals hide offsetting wrong
        # matches. An earlier reconciliation of this statement plays no
        # part: replacing a stale one is what this command is for.
        unsound = unsound_lines(statement.id, account.cash_account_id)
        if unsound:
            raise CommandError("bad_match", detail=str(unsound[0][0]))

        # 3. The four figures of rule 9, which must agree.
        found = figures(
            statement.association_id, account.cash_account_id, statement.period.last_day
        )
        difference = statement.closing_balance_cents - found.bank_balance_cents
        if difference != 0:
            raise CommandError("out_of_balance", detail=str(difference))

        # 4. The reconciliation, with the figures and who found them.
        reconciliation = BankReconciliation.objects.create(
            company_id=ctx.company_id,
            association_id=statement.association_id,
            statement=statement,
            statement_closing_cents=statement.closing_balance_cents,
            ledger_balance_cents=found.ledger_balance_cents,
            deposits_in_transit_cents=found.deposits_in_transit_cents,
            outstanding_payments_cents=found.outstanding_payments_cents,
            reconciled_by_type=ctx.actor.type,
            reconciled_by_id=ctx.actor.id,
        )
        return ReconcileBankAccountResult(
            reconciliation_id=reconciliation.id,
            statement_closing_cents=reconciliation.statement_closing_cents,
            ledger_balance_cents=reconciliation.ledger_balance_cents,
            deposits_in_transit_cents=reconciliation.deposits_in_transit_cents,
            outstanding_payments_cents=reconciliation.outstanding_payments_cents,
        )
