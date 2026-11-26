"""reverse_journal_entry: correct a general entry by posting its opposite."""

from uuid import UUID

from django.db import models
from pydantic import BaseModel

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
from ledger.models import JournalEntry, JournalLine
from ledger.posting import Line, post_entry
from tenancy.models import Association


class ReverseJournalEntryPayload(CommandPayload):
    entry_id: UUID
    # Need not be in the original's period: an entry in a closed month is
    # corrected in an open one.
    entry_date: IsoDate
    memo: Text


class ReverseJournalEntryResult(BaseModel):
    entry_id: UUID


def association_of_entry(entry_id: UUID) -> UUID:
    """The association an entry belongs to."""
    association_id: UUID = JournalEntry.objects.values_list(
        "association_id", flat=True
    ).get(pk=entry_id)
    return association_id


@register
class ReverseJournalEntry(Command):
    name = "reverse_journal_entry"
    Payload = ReverseJournalEntryPayload
    Result = ReverseJournalEntryResult
    permission_roles = ADMIN_ACCOUNTANT
    # Reversing a general entry that brought cash in takes that cash out,
    # with no cash check and no spend cap. A person with the role may do it;
    # an agent may only propose it.
    agent_may_execute = False

    @staticmethod
    def references(
        payload: ReverseJournalEntryPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(JournalEntry, payload.entry_id)]

    @staticmethod
    def association_of(payload: ReverseJournalEntryPayload) -> UUID | None:
        return association_of_entry(payload.entry_id)

    @staticmethod
    def handle(
        payload: ReverseJournalEntryPayload, ctx: CommandContext
    ) -> ReverseJournalEntryResult:
        entry = JournalEntry.objects.get(pk=payload.entry_id)
        # Journal rows cannot be locked: the app role has no UPDATE on them.
        # The association row is locked instead, so of two reversals of one
        # entry the second waits here and then finds the first. The no-key
        # kind does not block the foreign-key check of an insert that
        # references the association, which a plain FOR UPDATE would, and a
        # close holding the period could then deadlock with this.
        Association.objects.select_for_update(no_key=True).get(pk=entry.association_id)
        if entry.kind != "general":
            raise CommandError("not_reversible")
        if JournalEntry.objects.filter(reverses_entry_id=entry.id).exists():
            raise CommandError("already_reversed")
        original = JournalLine.objects.filter(entry_id=entry.id).select_related(
            "account"
        )
        reversal = post_entry(
            ctx,
            association_id=entry.association_id,
            entry_date=payload.entry_date,
            kind="reversal",
            memo=payload.memo,
            command_name=ReverseJournalEntry.name,
            lines=[
                Line(
                    line.account,
                    -line.amount_cents,
                    unit_id=line.unit_id,
                    vendor_id=line.vendor_id,
                )
                for line in original.order_by("line_number")
            ],
            reverses=entry,
        )
        return ReverseJournalEntryResult(entry_id=reversal.id)
