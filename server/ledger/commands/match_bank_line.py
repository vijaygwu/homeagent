"""match_bank_line: match one bank line to the journal lines a person says
it accounts for. For a line the rules of match_bank_statement could not
match. A match cannot be undone."""

from typing import Annotated
from uuid import UUID

from django.db import models
from pydantic import AfterValidator, BaseModel, Field

from actions.actor import CommandContext
from actions.registry import (
    Command,
    CommandError,
    CommandPayload,
    register,
    unique_ids,
)
from ledger.bank import ALREADY_MATCHED, any_matched, cash_lines, flaw, insert_matches
from ledger.commands import ADMIN_ACCOUNTANT
from ledger.models import BankLine, BankMatch, JournalLine
from tenancy.models import Association

# The most journal lines one bank line may be matched to in one call.
MAX_JOURNAL_LINES = 500


class MatchBankLinePayload(CommandPayload):
    bank_line_id: UUID
    # No id twice: a journal line counted twice could make a sum come out.
    journal_line_ids: Annotated[
        list[UUID],
        Field(min_length=1, max_length=MAX_JOURNAL_LINES),
        AfterValidator(unique_ids),
    ]


class MatchBankLineResult(BaseModel):
    # The number of journal lines matched.
    matched: int


def association_of_bank_line(bank_line_id: UUID) -> UUID:
    """The association a bank line belongs to."""
    association_id: UUID = BankLine.objects.values_list(
        "association_id", flat=True
    ).get(pk=bank_line_id)
    return association_id


@register
class MatchBankLine(Command):
    name = "match_bank_line"
    Payload = MatchBankLinePayload
    Result = MatchBankLineResult
    permission_roles = ADMIN_ACCOUNTANT

    @staticmethod
    def references(
        payload: MatchBankLinePayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [
            (BankLine, payload.bank_line_id),
            *((JournalLine, line_id) for line_id in payload.journal_line_ids),
        ]

    @staticmethod
    def association_of(payload: MatchBankLinePayload) -> UUID | None:
        return association_of_bank_line(payload.bank_line_id)

    @staticmethod
    def handle(
        payload: MatchBankLinePayload, ctx: CommandContext
    ) -> MatchBankLineResult:
        line = BankLine.objects.select_related("statement__bank_account").get(
            pk=payload.bank_line_id
        )
        # The association is locked before anything matched is read, as in
        # every command that matches.
        Association.objects.select_for_update(no_key=True).get(pk=line.association_id)
        if BankMatch.objects.filter(bank_line_id=line.id).exists() or any_matched(
            payload.journal_line_ids
        ):
            raise CommandError(ALREADY_MATCHED)
        wrong = flaw(
            line.direction,
            line.amount_cents,
            line.posted_date,
            line.statement.bank_account.cash_account_id,
            cash_lines(payload.journal_line_ids),
        )
        if wrong is not None:
            raise CommandError(wrong)
        return MatchBankLineResult(
            matched=insert_matches(line, payload.journal_line_ids)
        )
