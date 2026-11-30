"""review_bank_reconciliation: record that a person reviewed a
reconciliation of a bank statement. The reviewer is not the person who
reconciled. A reconciliation has one review, and a review names the
statement's latest reconciliation while its figures are still the books'.

The command reads the books and writes one row of its own table. It posts
nothing, no table of the ledger changes, and nothing waits for it: a month
closes with no review."""

from uuid import UUID

from django.db import models
from pydantic import BaseModel

from actions.actor import CommandContext
from actions.registry import (
    ADMIN_MANAGER_ACCOUNTANT,
    Command,
    CommandError,
    CommandPayload,
    register,
)
from ledger.bank import figures
from ledger.models import BankReconciliation
from ledger.status import reconciliation_is_current
from signoffs.commands import recording_staff_id
from signoffs.models import ReconciliationReview
from tenancy.models import Association


class ReviewBankReconciliationPayload(CommandPayload):
    reconciliation_id: UUID


class ReviewBankReconciliationResult(BaseModel):
    review_id: UUID


def why_not_to_review(reconciliation: BankReconciliation) -> str | None:
    """Why a reconciliation is not one a review may name, whoever asks:
    `superseded` where it is not the latest of its statement, by id;
    `not_current` where its four stored figures are not the books' now; and
    None where it is the latest and current. The handler asks it, and so
    does the demo's seed, which sends nothing where the command would
    refuse.

    Whether the figures are the books' is the one rule of
    `ledger/status.py`, asked with what `figures` gives for the
    statement's cash account as of the month's last day, as the Bank
    reading asks it. Nothing is worked out a second time. The
    reconciliation is one read with its statement, that statement's bank
    account and its month."""
    statement = reconciliation.statement
    latest_id = (
        BankReconciliation.objects.filter(statement_id=statement.id)
        .order_by("-id")
        .values_list("id", flat=True)[0]
    )
    if latest_id != reconciliation.id:
        return "superseded"
    books = figures(
        statement.association_id,
        statement.bank_account.cash_account_id,
        statement.period.last_day,
    )
    stored = (
        reconciliation.statement_closing_cents,
        reconciliation.ledger_balance_cents,
        reconciliation.deposits_in_transit_cents,
        reconciliation.outstanding_payments_cents,
    )
    if not reconciliation_is_current(stored, statement.closing_balance_cents, books):
        return "not_current"
    return None


@register
class ReviewBankReconciliation(Command):
    name = "review_bank_reconciliation"
    Payload = ReviewBankReconciliationPayload
    Result = ReviewBankReconciliationResult
    permission_roles = ADMIN_MANAGER_ACCOUNTANT
    # A review is a person's word that they looked. An agent may propose
    # one and nothing more, whatever level is set.
    agent_may_execute = False

    @staticmethod
    def references(
        payload: ReviewBankReconciliationPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(BankReconciliation, payload.reconciliation_id)]

    @staticmethod
    def association_of(payload: ReviewBankReconciliationPayload) -> UUID | None:
        association_id: UUID = BankReconciliation.objects.values_list(
            "association_id", flat=True
        ).get(pk=payload.reconciliation_id)
        return association_id

    @staticmethod
    def handle(
        payload: ReviewBankReconciliationPayload, ctx: CommandContext
    ) -> ReviewBankReconciliationResult:
        # 1. Only a person reviews: the system actor is refused as not
        # allowed, before anything is read.
        reviewer_id = recording_staff_id(ctx)
        reconciliation = BankReconciliation.objects.select_related(
            "statement__bank_account", "statement__period"
        ).get(pk=payload.reconciliation_id)
        # 2. The association is locked, with the no-key lock every command
        # that matches takes, so that no reconciliation is added while this
        # one is read.
        Association.objects.select_for_update(no_key=True).get(
            pk=reconciliation.association_id
        )

        # 3 and 4. A review names the statement's latest reconciliation,
        # and only while its four figures are the books'.
        refused = why_not_to_review(reconciliation)
        if refused is not None:
            raise CommandError(refused)

        # 5. The reviewer is not the person who reconciled. The type is
        # compared with the id: an agent's id is no person's, whatever it
        # equals.
        if (
            reconciliation.reconciled_by_type == "staff"
            and reconciliation.reconciled_by_id == reviewer_id
        ):
            raise CommandError("same_person")

        # 6. A reconciliation has one review.
        if ReconciliationReview.objects.filter(
            reconciliation_id=reconciliation.id
        ).exists():
            raise CommandError("already_reviewed")

        # 7. The review, with the caller as the one who reviewed.
        review = ReconciliationReview.objects.create(
            company_id=ctx.company_id,
            reconciliation_id=reconciliation.id,
            reviewed_by_id=reviewer_id,
        )
        return ReviewBankReconciliationResult(review_id=review.id)
