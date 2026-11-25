"""record_vendor_invoice: record an invoice from a vendor as an expense and
a payable. It pays nobody."""

from typing import Annotated
from uuid import UUID

from django.db import models
from pydantic import BaseModel, Field

from actions.actor import CommandContext
from actions.registry import (
    ADMIN_MANAGER_ACCOUNTANT,
    Command,
    CommandError,
    CommandPayload,
    IsoDate,
    Text,
    register,
)
from ledger.models import Account, VendorBill
from ledger.posting import Line, post_entry
from ledger.types import PositiveCents
from tenancy.models import Association, Vendor

# The memo "Invoice <invoice_number>" then stays inside the journal's limit.
InvoiceNumber = Annotated[str, Field(min_length=1, max_length=100)]

# The payable control account of each fund, by the fund's code.
PAYABLE_ROLES = {"operating": "operating_payable", "reserve": "reserve_payable"}


class RecordVendorInvoicePayload(CommandPayload):
    association_id: UUID
    vendor_id: UUID
    invoice_number: InvoiceNumber
    invoice_date: IsoDate
    amount_cents: PositiveCents
    expense_account_id: UUID
    description: Text


class RecordVendorInvoiceResult(BaseModel):
    bill_id: UUID
    entry_id: UUID


@register
class RecordVendorInvoice(Command):
    name = "record_vendor_invoice"
    Payload = RecordVendorInvoicePayload
    Result = RecordVendorInvoiceResult
    permission_roles = ADMIN_MANAGER_ACCOUNTANT

    @staticmethod
    def references(
        payload: RecordVendorInvoicePayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [
            (Association, payload.association_id),
            (Vendor, payload.vendor_id),
            (Account, payload.expense_account_id),
        ]

    @staticmethod
    def association_of(payload: RecordVendorInvoicePayload) -> UUID | None:
        return payload.association_id

    @staticmethod
    def handle(
        payload: RecordVendorInvoicePayload, ctx: CommandContext
    ) -> RecordVendorInvoiceResult:
        expense = Account.objects.select_related("fund").get(
            pk=payload.expense_account_id
        )
        # An association with no ledger has no accounts, so this covers it.
        if expense.association_id != payload.association_id:
            raise CommandError("wrong_association")
        if expense.type != "expense":
            raise CommandError("not_expense_account")
        if not Vendor.objects.get(pk=payload.vendor_id).is_active:
            raise CommandError("vendor_inactive")

        # The payable is owed by the fund that bears the expense.
        payable = Account.objects.get(
            association_id=payload.association_id,
            role=PAYABLE_ROLES[expense.fund.code],
        )
        entry = post_entry(
            ctx,
            association_id=payload.association_id,
            entry_date=payload.invoice_date,
            kind="vendor_invoice",
            memo=f"Invoice {payload.invoice_number}",
            command_name=RecordVendorInvoice.name,
            lines=[
                Line(expense, payload.amount_cents),
                Line(payable, -payload.amount_cents, vendor_id=payload.vendor_id),
            ],
        )
        # A repeated invoice number of this vendor fails here on the unique
        # key: the call ends `duplicate` and the entry is rolled back with it.
        bill = VendorBill.objects.create(
            company_id=ctx.company_id,
            association_id=payload.association_id,
            vendor_id=payload.vendor_id,
            invoice_number=payload.invoice_number,
            invoice_date=payload.invoice_date,
            amount_cents=payload.amount_cents,
            expense_account=expense,
            description=payload.description,
            entry=entry,
        )
        return RecordVendorInvoiceResult(bill_id=bill.id, entry_id=entry.id)
