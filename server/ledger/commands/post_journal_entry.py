"""post_journal_entry: post a general entry to accounts that have no
sub-ledger."""

from typing import Annotated
from uuid import UUID

from django.db import models
from pydantic import BaseModel, Field

from actions.actor import CommandContext
from actions.registry import (
    Command,
    CommandError,
    CommandPayload,
    IsoDate,
    Text,
    register,
)
from ledger.commands import ADMIN_ACCOUNTANT
from ledger.models import Account
from ledger.posting import Line, Side, post_entry, signed_cents
from ledger.types import PositiveCents
from tenancy.models import Association


class PostJournalEntryLinePayload(CommandPayload):
    """One line as a caller writes it: a side and a positive amount. The
    sign is never shown outside the database."""

    account_id: UUID
    side: Side
    amount_cents: PositiveCents


class PostJournalEntryPayload(CommandPayload):
    association_id: UUID
    entry_date: IsoDate
    memo: Text
    lines: Annotated[
        list[PostJournalEntryLinePayload], Field(min_length=2, max_length=100)
    ]


class PostJournalEntryResult(BaseModel):
    entry_id: UUID


@register
class PostJournalEntry(Command):
    name = "post_journal_entry"
    Payload = PostJournalEntryPayload
    Result = PostJournalEntryResult
    permission_roles = ADMIN_ACCOUNTANT
    # A general entry can take cash out, against an expense or as the four
    # lines of a transfer, with no cash check and no spend cap. A person
    # with the role may post one; an agent may only propose it.
    agent_may_execute = False

    @staticmethod
    def references(
        payload: PostJournalEntryPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [
            (Association, payload.association_id),
            *((Account, line.account_id) for line in payload.lines),
        ]

    @staticmethod
    def association_of(payload: PostJournalEntryPayload) -> UUID | None:
        return payload.association_id

    @staticmethod
    def handle(
        payload: PostJournalEntryPayload, ctx: CommandContext
    ) -> PostJournalEntryResult:
        accounts = Account.objects.in_bulk([line.account_id for line in payload.lines])
        if any(
            account.association_id != payload.association_id
            for account in accounts.values()
        ):
            raise CommandError("wrong_association")
        # Receivable, prepaid and payable accounts move only through the
        # commands that keep their documents.
        if any(account.subledger != "none" for account in accounts.values()):
            raise CommandError("subledger_account")
        entry = post_entry(
            ctx,
            association_id=payload.association_id,
            entry_date=payload.entry_date,
            kind="general",
            memo=payload.memo,
            command_name=PostJournalEntry.name,
            lines=[
                Line(
                    accounts[line.account_id],
                    signed_cents(line.side, line.amount_cents),
                )
                for line in payload.lines
            ],
        )
        return PostJournalEntryResult(entry_id=entry.id)
