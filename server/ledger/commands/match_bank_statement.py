"""match_bank_statement: match each line of a statement that has no match
yet to the journal lines it accounts for, by the rule of its kind. A line
the rules cannot match is left unmatched; that is not an error."""

from uuid import UUID

from django.db import models
from pydantic import BaseModel

from actions.actor import CommandContext
from actions.registry import Command, CommandPayload, register
from ledger.bank import (
    accounts_for,
    insert_matches,
    journal_lines_for,
    unmatched_line_count,
)
from ledger.commands import ADMIN_ACCOUNTANT
from ledger.models import BankLine, BankStatement
from tenancy.models import Association


class MatchBankStatementPayload(CommandPayload):
    statement_id: UUID


class MatchBankStatementResult(BaseModel):
    # The lines of the statement this call matched, and the lines of the
    # statement that have no match after it.
    matched: int
    unmatched: int


def association_of_statement(statement_id: UUID) -> UUID:
    """The association a bank statement belongs to."""
    association_id: UUID = BankStatement.objects.values_list(
        "association_id", flat=True
    ).get(pk=statement_id)
    return association_id


@register
class MatchBankStatement(Command):
    name = "match_bank_statement"
    Payload = MatchBankStatementPayload
    Result = MatchBankStatementResult
    permission_roles = ADMIN_ACCOUNTANT

    @staticmethod
    def references(
        payload: MatchBankStatementPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(BankStatement, payload.statement_id)]

    @staticmethod
    def association_of(payload: MatchBankStatementPayload) -> UUID | None:
        return association_of_statement(payload.statement_id)

    @staticmethod
    def handle(
        payload: MatchBankStatementPayload, ctx: CommandContext
    ) -> MatchBankStatementResult:
        statement = BankStatement.objects.select_related("bank_account").get(
            pk=payload.statement_id
        )
        # Every command that matches locks the association first and reads
        # what is matched only afterwards, so two of them never both find
        # one bank line or one journal line unmatched. A match's own row
        # cannot be locked, and a match is never changed.
        Association.objects.select_for_update(no_key=True).get(
            pk=statement.association_id
        )
        account = statement.bank_account
        matched = 0
        for line in BankLine.objects.filter(
            statement_id=statement.id, bankmatch__isnull=True
        ).order_by("line_no"):
            found = journal_lines_for(line, account)
            if accounts_for(line, account, found):
                insert_matches(line, [journal_line.id for journal_line in found])
                matched += 1
        return MatchBankStatementResult(
            matched=matched, unmatched=unmatched_line_count(statement.id)
        )
