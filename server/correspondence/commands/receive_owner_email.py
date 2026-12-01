"""receive_owner_email: take in an owner's email. It is stored as it came
and nothing is decided about it (docs/specs/m4-2-1-owner-emails.md).

It is `receive_invoice_email` for the other table: the same lengths and
the same two keys, the caller's idempotency key and `source_key`, whose
repeat ends `rejected_invalid` with `duplicate`. It names no reference and
no association, and reads nothing of the text.
"""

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
from correspondence.models import (
    MAX_BODY_LENGTH,
    MAX_FROM_ADDRESS_LENGTH,
    MAX_SOURCE_KEY_LENGTH,
    MAX_SUBJECT_LENGTH,
    OwnerEmail,
)

# Each length is measured after the white space at the two ends is removed,
# which CommandPayload does for every string. Nothing inside a field is
# changed.
SourceKey = Annotated[str, Field(min_length=1, max_length=MAX_SOURCE_KEY_LENGTH)]
FromAddress = Annotated[str, Field(min_length=1, max_length=MAX_FROM_ADDRESS_LENGTH)]
Subject = Annotated[str, Field(max_length=MAX_SUBJECT_LENGTH)]
Body = Annotated[str, Field(min_length=1, max_length=MAX_BODY_LENGTH)]


class ReceiveOwnerEmailPayload(CommandPayload):
    source_key: SourceKey
    received_date: IsoDate
    from_address: FromAddress
    subject: Subject
    body: Body


class ReceiveOwnerEmailResult(BaseModel):
    email_id: UUID


@register
class ReceiveOwnerEmail(Command):
    name = "receive_owner_email"
    Payload = ReceiveOwnerEmailPayload
    Result = ReceiveOwnerEmailResult
    permission_roles = ADMIN_MANAGER_ACCOUNTANT

    # `association_of` stays the base's None: an email names no
    # association, and code says whose record its address is on when it is
    # read.

    @staticmethod
    def handle(
        payload: ReceiveOwnerEmailPayload, ctx: CommandContext
    ) -> ReceiveOwnerEmailResult:
        # A source key the company has already taken in fails here on the
        # unique key, and the call ends `duplicate`.
        email = OwnerEmail.objects.create(
            company_id=ctx.company_id,
            source_key=payload.source_key,
            received_date=payload.received_date,
            from_address=payload.from_address,
            subject=payload.subject,
            body=payload.body,
            received_by_type=ctx.actor.type,
            received_by_id=ctx.actor.id,
        )
        return ReceiveOwnerEmailResult(email_id=email.id)
