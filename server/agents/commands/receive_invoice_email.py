"""receive_invoice_email: take in an email that may hold an invoice. It is
stored as it arrived and nothing is decided about it."""

from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, Field

from actions.actor import CommandContext
from actions.registry import (
    ADMIN_MANAGER_ACCOUNTANT,
    Command,
    CommandPayload,
    IsoDate,
    register,
)
from agents.models import (
    MAX_BODY_LENGTH,
    MAX_FROM_ADDRESS_LENGTH,
    MAX_SOURCE_KEY_LENGTH,
    MAX_SUBJECT_LENGTH,
    InboundEmail,
)

# Each length is measured after the whitespace at the two ends is removed,
# which CommandPayload does for every string. Nothing inside a field is
# changed.
SourceKey = Annotated[str, Field(min_length=1, max_length=MAX_SOURCE_KEY_LENGTH)]
FromAddress = Annotated[str, Field(min_length=1, max_length=MAX_FROM_ADDRESS_LENGTH)]
Subject = Annotated[str, Field(max_length=MAX_SUBJECT_LENGTH)]
Body = Annotated[str, Field(min_length=1, max_length=MAX_BODY_LENGTH)]


class ReceiveInvoiceEmailPayload(CommandPayload):
    source_key: SourceKey
    received_date: IsoDate
    from_address: FromAddress
    subject: Subject
    body: Body


class ReceiveInvoiceEmailResult(BaseModel):
    email_id: UUID


@register
class ReceiveInvoiceEmail(Command):
    name = "receive_invoice_email"
    Payload = ReceiveInvoiceEmailPayload
    Result = ReceiveInvoiceEmailResult
    permission_roles = ADMIN_MANAGER_ACCOUNTANT

    # `association_of` stays the base's None: nobody knows yet which
    # association the email is for.

    @staticmethod
    def handle(
        payload: ReceiveInvoiceEmailPayload, ctx: CommandContext
    ) -> ReceiveInvoiceEmailResult:
        # A source key the company has already taken in fails here on the
        # unique key, and the call ends `duplicate`.
        email = InboundEmail.objects.create(
            company_id=ctx.company_id,
            source_key=payload.source_key,
            received_date=payload.received_date,
            from_address=payload.from_address,
            subject=payload.subject,
            body=payload.body,
        )
        return ReceiveInvoiceEmailResult(email_id=email.id)
