"""pay_vendor_bill: record the payment of one approved bill, in full, by
check or bank transfer, and post it. No processor is called: this records
that the money left the account."""

from typing import Annotated, Literal, Self
from uuid import UUID

from django.db import models
from pydantic import BaseModel, Field, model_validator
from pydantic_core import PydanticCustomError

from actions.actor import CommandContext
from actions.registry import (
    Command,
    CommandError,
    CommandPayload,
    IsoDate,
    register,
)
from ledger.cash import CASH_ROLES, can_spare
from ledger.commands import ADMIN_ACCOUNTANT
from ledger.commands.approve_vendor_bill import association_of_bill
from ledger.commands.record_vendor_invoice import PAYABLE_ROLES
from ledger.models import (
    MAX_CHECK_NUMBER,
    MAX_PAYMENT_REFERENCE_LENGTH,
    Account,
    VendorBill,
    VendorBillApproval,
    VendorPayment,
)
from ledger.posting import Line, post_entry
from ledger.types import PositiveCents
from tenancy.models import Association

VendorPaymentMethod = Literal["check", "ach"]
# Strict, like money: no strings, no floats, no booleans.
CheckNumber = Annotated[int, Field(strict=True, ge=1, le=MAX_CHECK_NUMBER)]
PaymentReference = Annotated[
    str, Field(min_length=1, max_length=MAX_PAYMENT_REFERENCE_LENGTH)
]


class PayVendorBillPayload(CommandPayload):
    bill_id: UUID
    paid_date: IsoDate
    # The bill's own amount: one payment covers one bill in full. It is in
    # the payload because the spend cap is checked before the handler runs.
    amount_cents: PositiveCents
    method: VendorPaymentMethod
    # A check has a number and no reference; a bank transfer has a reference
    # and no number. The one that does not apply is null or left out.
    check_number: CheckNumber | None = None
    reference: PaymentReference | None = None

    @model_validator(mode="after")
    def _the_methods_own_field(self) -> Self:
        if self.method == "check":
            if self.check_number is None:
                raise PydanticCustomError(
                    "check_number_required", "a check needs a check_number"
                )
            if self.reference is not None:
                raise PydanticCustomError(
                    "reference_not_allowed", "a check has no reference"
                )
        else:
            if self.reference is None:
                raise PydanticCustomError(
                    "reference_required", "a bank transfer needs a reference"
                )
            if self.check_number is not None:
                raise PydanticCustomError(
                    "check_number_not_allowed", "a bank transfer has no check_number"
                )
        return self


class PayVendorBillResult(BaseModel):
    payment_id: UUID
    entry_id: UUID


@register
class PayVendorBill(Command):
    name = "pay_vendor_bill"
    Payload = PayVendorBillPayload
    Result = PayVendorBillResult
    permission_roles = ADMIN_ACCOUNTANT
    moves_money = True

    @staticmethod
    def amount_cents(payload: PayVendorBillPayload) -> int:
        return payload.amount_cents

    @staticmethod
    def references(
        payload: PayVendorBillPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(VendorBill, payload.bill_id)]

    @staticmethod
    def association_of(payload: PayVendorBillPayload) -> UUID | None:
        return association_of_bill(payload.bill_id)

    @staticmethod
    def handle(
        payload: PayVendorBillPayload, ctx: CommandContext
    ) -> PayVendorBillResult:
        bill = VendorBill.objects.select_related("expense_account__fund").get(
            pk=payload.bill_id
        )
        # 1. Lock the association. Every command that takes cash out of an
        # association's account takes this lock first, so two of them never
        # spend the same cash, and two payments of one bill take turns. A
        # bill's own row cannot be locked: the app role has no UPDATE on it.
        # The no-key kind does not block an insert that references the
        # association.
        Association.objects.select_for_update(no_key=True).get(pk=bill.association_id)

        # 2. The bill is approved and not yet paid.
        approval = VendorBillApproval.objects.filter(bill_id=bill.id).first()
        if approval is None:
            raise CommandError("not_approved")
        if VendorPayment.objects.filter(bill_id=bill.id).exists():
            raise CommandError("already_paid")

        # 3. The payer is not the approver. Two calls by the system actor
        # both have no id, and count as the same.
        if (approval.approved_by_type, approval.approved_by_id) == (
            ctx.actor.type,
            ctx.actor.id,
        ):
            raise CommandError("same_person")

        # 4. One payment covers the bill in full.
        if payload.amount_cents != bill.amount_cents:
            raise CommandError("amount_mismatch")

        # 5. Not before the approval, and so never before the invoice.
        if payload.paid_date < approval.approved_on:
            raise CommandError("paid_before_approval")

        # 6. The cash account of the fund that bears the expense must be able
        # to spare the money from the payment's date on.
        fund_code = bill.expense_account.fund.code
        accounts = {
            account.role: account
            for account in Account.objects.filter(
                association_id=bill.association_id,
                role__in=(CASH_ROLES[fund_code], PAYABLE_ROLES[fund_code]),
            )
        }
        cash = accounts[CASH_ROLES[fund_code]]
        payable = accounts[PAYABLE_ROLES[fund_code]]
        if not can_spare(cash, payload.paid_date, payload.amount_cents):
            raise CommandError("insufficient_cash")

        # 7. The entry: what the vendor is owed goes down, and so does cash.
        entry = post_entry(
            ctx,
            association_id=bill.association_id,
            entry_date=payload.paid_date,
            kind="vendor_payment",
            memo=f"Payment of invoice {bill.invoice_number}",
            command_name=PayVendorBill.name,
            lines=[
                Line(payable, payload.amount_cents, vendor_id=bill.vendor_id),
                Line(cash, -payload.amount_cents),
            ],
        )

        # 8. The payment. A check number or a reference already used on this
        # cash account fails here on its unique key: the call ends
        # `duplicate` and the entry is rolled back with it.
        payment = VendorPayment.objects.create(
            company_id=ctx.company_id,
            association_id=bill.association_id,
            bill=bill,
            vendor_id=bill.vendor_id,
            paid_date=payload.paid_date,
            amount_cents=payload.amount_cents,
            method=payload.method,
            check_number=payload.check_number,
            reference=payload.reference,
            cash_account=cash,
            entry=entry,
            paid_by_type=ctx.actor.type,
            paid_by_id=ctx.actor.id,
        )
        return PayVendorBillResult(payment_id=payment.id, entry_id=entry.id)
