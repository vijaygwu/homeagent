"""check_invoice_coding: what a person entered for an email that was picked
for a blind check, before seeing what the agent wrote
(docs/specs/a1-agent-track-record.md).

It stores the person's answer and in what the two differ. It leaves the
proposal pending and posts nothing: approving and rejecting stay the two
commands they are.

Only a person carries it out. An agent can never call it, not even to
propose its own check, and the system actor is refused.
"""

from typing import Annotated, Self
from uuid import UUID

from django.db import models
from pydantic import BaseModel, Field, model_validator
from pydantic_core import PydanticCustomError

from actions.actor import CommandContext
from actions.models import Proposal
from actions.registry import (
    ADMIN_MANAGER_ACCOUNTANT,
    Command,
    CommandError,
    CommandPayload,
    IsoDate,
    register,
)
from agents import checks, handling
from agents.checks import BillValues, CheckField
from agents.models import InboundEmail, InvoiceCheck, InvoiceCoding
from ledger.commands.record_vendor_invoice import InvoiceNumber
from ledger.models import Account
from ledger.types import PositiveCents
from tenancy.models import Association, Vendor

Answer = Annotated[bool, Field(strict=True)]


class CheckedBill(CommandPayload):
    """The bill as the person read it: the parts `record_vendor_invoice`
    takes, but for the description, which is not compared."""

    association_id: UUID
    vendor_id: UUID
    invoice_number: InvoiceNumber
    invoice_date: IsoDate
    amount_cents: PositiveCents
    expense_account_id: UUID


class CheckInvoiceCodingPayload(CommandPayload):
    email_id: UUID
    not_a_bill: Answer
    bill: CheckedBill | None

    @model_validator(mode="after")
    def _one_of_the_two(self) -> Self:
        """The person gives a bill, or says that there is none."""
        if self.not_a_bill == (self.bill is not None):
            raise PydanticCustomError(
                "bill_not_of_answer",
                "a bill is given exactly when the email holds one",
            )
        return self


class CheckInvoiceCodingResult(BaseModel):
    check_id: UUID
    differs: list[CheckField]


@register
class CheckInvoiceCoding(Command):
    name = "check_invoice_coding"
    Payload = CheckInvoiceCodingPayload
    Result = CheckInvoiceCodingResult
    permission_roles = ADMIN_MANAGER_ACCOUNTANT
    # A check is what a person says of the agent's work.
    agent_may_execute = False

    @staticmethod
    def references(
        payload: CheckInvoiceCodingPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        named: list[tuple[type[models.Model], UUID]] = [
            (InboundEmail, payload.email_id)
        ]
        if payload.bill is not None:
            named += [
                (Association, payload.bill.association_id),
                (Vendor, payload.bill.vendor_id),
                (Account, payload.bill.expense_account_id),
            ]
        return named

    @staticmethod
    def association_of(payload: CheckInvoiceCodingPayload) -> UUID | None:
        """The association the person entered, and never the agent's: the
        entry of a refused call would give a hidden one away."""
        return None if payload.bill is None else payload.bill.association_id

    @staticmethod
    def handle(
        payload: CheckInvoiceCodingPayload, ctx: CommandContext
    ) -> CheckInvoiceCodingResult:
        staff_id = handling.person(ctx)
        checks.lock_record()
        coding = InvoiceCoding.objects.filter(email_id=payload.email_id).first()
        if coding is None or not coding.drawn or coding.proposal_id is None:
            raise CommandError("not_drawn")
        if InvoiceCheck.objects.filter(email_id=payload.email_id).exists():
            raise CommandError("already_checked")
        # The proposal is locked as a decision locks it, and stays pending:
        # a check and an approval of one bill take turns.
        proposal = Proposal.objects.select_for_update().get(pk=coding.proposal_id)
        if proposal.status != "pending":
            raise CommandError("proposal_not_pending")
        entered: BillValues | None = None
        if payload.bill is not None:
            if not Account.objects.filter(
                pk=payload.bill.expense_account_id,
                association_id=payload.bill.association_id,
                type="expense",
            ).exists():
                raise CommandError("account_not_of_association")
            entered = BillValues(**payload.bill.model_dump())
        differs = checks.differences(entered, checks.proposed_values(proposal.payload))
        row = InvoiceCheck.objects.create(
            company_id=ctx.company_id,
            email_id=payload.email_id,
            coding_id=coding.id,
            not_a_bill=payload.not_a_bill,
            association_id=None if entered is None else entered.association_id,
            vendor_id=None if entered is None else entered.vendor_id,
            expense_account_id=None if entered is None else entered.expense_account_id,
            invoice_number=None if entered is None else entered.invoice_number,
            invoice_date=None if entered is None else entered.invoice_date,
            amount_cents=None if entered is None else entered.amount_cents,
            differs=list(differs),
            staff_user_id=staff_id,
        )
        return CheckInvoiceCodingResult(check_id=row.id, differs=differs)
