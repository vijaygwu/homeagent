"""finalize_owner_reply: store the reply a person makes to an owner's
email, as its parts and the letter code writes from them, for good
(docs/specs/m4-2-1-owner-emails.md).

A reply is parts, each an answer with what it rests on: a section of the
association's documents, or a figure of the home's account. A figure is
cited only for a home the sender owns today, by the address on that
owner's record, and is of the database's own day: the payload holds no
day. What stops a reply is one function, `reply_draft` of
`correspondence/rules.py`, which the letter's reading asks too; the
handler alone holds the digest it was handed to that letter's, so that a
person finalizes the letter they read.

Only a person carries it out: an agent may propose it and no more,
whatever level is set, and the system actor is refused. The product sends
nothing: a finalized reply is a letter a person sends by their own means.
"""

from typing import Annotated, Literal
from uuid import UUID

from django.db import models
from pydantic import BaseModel, Field

from actions.actor import CommandContext
from actions.registry import (
    ADMIN_MANAGER_ACCOUNTANT,
    Command,
    CommandError,
    CommandPayload,
    register,
)
from correspondence.commands import person
from correspondence.models import (
    MAX_ANSWER_LENGTH,
    MAX_PARTS,
    MAX_POINT_LENGTH,
    MAX_SOURCES,
    OwnerEmail,
    OwnerEmailHandling,
    OwnerReply,
)
from correspondence.rules import Refusal, reply_draft
from documents.models import MAX_NUMBER_LENGTH
from tenancy.models import Association, Unit

# The limits of a figure source of `finalize_lender_questionnaire`, which a
# test holds these to.
MAX_FIGURE_NAME_LENGTH = 100
MAX_VALUE_LENGTH = 200


class ReplySectionSourcePayload(CommandPayload):
    """A section of a document of the reply's association, by the
    document's id and the section's number."""

    kind: Literal["section"]
    document_id: UUID
    section: Annotated[str, Field(min_length=1, max_length=MAX_NUMBER_LENGTH)]


class ReplyFigureSourcePayload(CommandPayload):
    """A figure of the home's sheet, by its name, with the value the
    person read when they added it. Its text is not in a payload: the
    handler stores it from the sheet."""

    kind: Literal["figure"]
    figure: Annotated[str, Field(min_length=1, max_length=MAX_FIGURE_NAME_LENGTH)]
    value: Annotated[str, Field(min_length=1, max_length=MAX_VALUE_LENGTH)]


ReplySourcePayload = Annotated[
    ReplySectionSourcePayload | ReplyFigureSourcePayload, Field(discriminator="kind")
]


class ReplyPartPayload(CommandPayload):
    """One part of a reply: an answer with what it rests on."""

    # What the part answers, in the writer's words. It is for the staff
    # and is not in the letter.
    point: Annotated[str, Field(min_length=1, max_length=MAX_POINT_LENGTH)] | None = (
        None
    )
    answer: Annotated[str, Field(min_length=1, max_length=MAX_ANSWER_LENGTH)]
    sources: Annotated[list[ReplySourcePayload], Field(max_length=MAX_SOURCES)]


# The parts of a reply, as the command and the letter's reading both take
# them.
ReplyParts = Annotated[
    list[ReplyPartPayload], Field(min_length=1, max_length=MAX_PARTS)
]
# The digest the letter's reading gave: the SHA-256 of the letter as UTF-8.
LetterSha256 = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class FinalizeOwnerReplyPayload(CommandPayload):
    email_id: UUID
    # The association whose documents the reply may cite.
    association_id: UUID
    # The home whose account the reply may cite, or none.
    unit_id: UUID | None = None
    parts: ReplyParts
    letter_sha256: LetterSha256


class FinalizeOwnerReplyResult(BaseModel):
    reply_id: UUID
    letter_sha256: str


@register
class FinalizeOwnerReply(Command):
    name = "finalize_owner_reply"
    Payload = FinalizeOwnerReplyPayload
    Result = FinalizeOwnerReplyResult
    permission_roles = ADMIN_MANAGER_ACCOUNTANT
    # A person signs what an owner is told. An agent may propose a reply
    # and nothing more, whatever level is set.
    agent_may_execute = False

    @staticmethod
    def references(
        payload: FinalizeOwnerReplyPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        named: list[tuple[type[models.Model], UUID]] = [
            (OwnerEmail, payload.email_id),
            (Association, payload.association_id),
        ]
        if payload.unit_id is not None:
            named.append((Unit, payload.unit_id))
        return named

    @staticmethod
    def association_of(payload: FinalizeOwnerReplyPayload) -> UUID | None:
        return payload.association_id

    @staticmethod
    def handle(
        payload: FinalizeOwnerReplyPayload, ctx: CommandContext
    ) -> FinalizeOwnerReplyResult:
        staff_id = person(ctx)
        email = OwnerEmail.objects.get(pk=payload.email_id)
        # The first nine refusals, by the one function the letter's reading
        # asks too.
        drafted = reply_draft(
            email, payload.association_id, payload.unit_id, payload.parts
        )
        if isinstance(drafted, Refusal):
            raise CommandError(drafted.code, drafted.detail)
        # The tenth: a person finalizes the letter they read.
        if payload.letter_sha256 != drafted.letter_sha256:
            raise CommandError("another_letter")
        # The reply and what finishes the email, together. Two calls for
        # one email that overlap are stopped by the handling's unique key,
        # and the second ends `duplicate`: nothing here locks a row.
        reply = OwnerReply.objects.create(
            company_id=ctx.company_id,
            email_id=email.id,
            association_id=payload.association_id,
            unit_id=payload.unit_id,
            as_of=drafted.as_of,
            parts=drafted.parts,
            letter=drafted.letter,
            letter_sha256=drafted.letter_sha256,
            staff_user_id=staff_id,
        )
        OwnerEmailHandling.objects.create(
            company_id=ctx.company_id,
            email_id=email.id,
            kind="replied",
            reply_id=reply.id,
            staff_user_id=staff_id,
        )
        return FinalizeOwnerReplyResult(
            reply_id=reply.id, letter_sha256=drafted.letter_sha256
        )
