"""record_document: record a document of an association, whole, as numbered
sections of plain text. A document is recorded once and never changed: a
change to the rules is another document, an amendment, that names the one
it amends.

A copy where HA_DOCUMENT_ENTRY is off, as a hosted one always is, takes in no
document from a person: a visitor could paste a real association's, and this
project holds made-up data alone. The refusal stands in the command, so that
a call that goes round the page meets it, and so does the approval of a
document an agent proposed. The system's own load goes on."""

from typing import Annotated, Literal, Self
from uuid import UUID

from django.conf import settings
from django.db import models
from pydantic import AfterValidator, BaseModel, Field, model_validator
from pydantic_core import PydanticCustomError

from actions.actor import CommandContext
from actions.registry import (
    ADMIN_MANAGER,
    Command,
    CommandError,
    CommandPayload,
    IsoDate,
    Text,
    register,
)
from documents.models import (
    AMENDMENT,
    MAX_BODY_LENGTH,
    MAX_NUMBER_LENGTH,
    Document,
    DocumentSection,
)
from tenancy.models import Association

DocumentKind = Literal[
    "declaration",
    "bylaws",
    "rules",
    "insurance_summary",
    "reserve_study",
    "amendment",
]
# The most sections one document may hold.
MAX_SECTIONS = 200
# The most the bodies of one document may hold together, in bytes as UTF-8.
MAX_BODY_BYTES = 500_000
# What a section's number may be written with: ASCII letters, digits and
# dots, such as `4.3` or `7`.
NUMBER_PATTERN = r"^[A-Za-z0-9.]+$"

SectionNumber = Annotated[
    str, Field(min_length=1, max_length=MAX_NUMBER_LENGTH, pattern=NUMBER_PATTERN)
]
SectionBody = Annotated[str, Field(min_length=1, max_length=MAX_BODY_LENGTH)]


class RecordDocumentSectionPayload(CommandPayload):
    """One section. Each text is stripped of surrounding white space, as
    every payload string is, and what is inside it is kept as given."""

    number: SectionNumber
    heading: Text
    body: SectionBody


def _sections_of_one_document(
    sections: list[RecordDocumentSectionPayload],
) -> list[RecordDocumentSectionPayload]:
    """Field validator: a document names a section's number once, and its
    bodies together stay within what one document may hold."""
    numbers = [section.number for section in sections]
    if len(dict.fromkeys(numbers)) != len(numbers):
        raise PydanticCustomError("repeated_number", "must not name a number twice")
    if sum(len(section.body.encode()) for section in sections) > MAX_BODY_BYTES:
        raise PydanticCustomError(
            "bodies_too_large", "the bodies together are more than 500,000 bytes"
        )
    return sections


class RecordDocumentPayload(CommandPayload):
    association_id: UUID
    kind: DocumentKind
    title: Text
    # The date the document carries.
    effective_date: IsoDate
    # The document an amendment amends. Null or left out for every other
    # kind.
    amends_document_id: UUID | None = None
    # In the order of the document.
    sections: Annotated[
        list[RecordDocumentSectionPayload],
        Field(min_length=1, max_length=MAX_SECTIONS),
        AfterValidator(_sections_of_one_document),
    ]

    @model_validator(mode="after")
    def _an_amendment_names_what_it_amends(self) -> Self:
        if self.kind == AMENDMENT and self.amends_document_id is None:
            raise PydanticCustomError(
                "amends_required", "an amendment names the document it amends"
            )
        if self.kind != AMENDMENT and self.amends_document_id is not None:
            raise PydanticCustomError(
                "amends_not_allowed", "only an amendment amends a document"
            )
        return self


class RecordDocumentResult(BaseModel):
    document_id: UUID
    section_count: int


@register
class RecordDocument(Command):
    name = "record_document"
    Payload = RecordDocumentPayload
    Result = RecordDocumentResult
    permission_roles = ADMIN_MANAGER
    # These papers are what every later answer is checked against, so a
    # person puts them in. An agent may propose a document and nothing
    # more, whatever level is set.
    agent_may_execute = False

    @staticmethod
    def references(
        payload: RecordDocumentPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        references: list[tuple[type[models.Model], UUID]] = [
            (Association, payload.association_id)
        ]
        if payload.amends_document_id is not None:
            references.append((Document, payload.amends_document_id))
        return references

    @staticmethod
    def association_of(payload: RecordDocumentPayload) -> UUID | None:
        return payload.association_id

    @staticmethod
    def handle(
        payload: RecordDocumentPayload, ctx: CommandContext
    ) -> RecordDocumentResult:
        # 0. A person's document, on a copy that takes in none: before
        # anything is read or locked. An approved proposal is the approving
        # person's call.
        if ctx.actor.type != "system" and not settings.DOCUMENT_ENTRY:
            raise CommandError("document_entry_off")
        association_id = payload.association_id
        # 1. Two recordings for one association take turns: the second waits
        # here, then finds the first one's title. The lock is the no-key
        # kind, so it does not block inserts that reference the row.
        Association.objects.select_for_update(no_key=True).get(pk=association_id)
        if payload.amends_document_id is not None:
            amended = Document.objects.get(pk=payload.amends_document_id)
            # 2. An amendment amends a document of its own association.
            if amended.association_id != association_id:
                raise CommandError("wrong_association")
            # 3. And never another amendment: every amendment of a document
            # names that document.
            if amended.kind == AMENDMENT:
                raise CommandError("amends_amendment")
        # 4. A title names one document of an association.
        if Document.objects.filter(
            association_id=association_id, title=payload.title
        ).exists():
            raise CommandError("title_taken")
        # 5. The document, with the caller as the one who recorded it, and
        # its sections in the order given.
        document = insert_document(payload, ctx)
        return RecordDocumentResult(
            document_id=document.id, section_count=len(payload.sections)
        )


def insert_document(payload: RecordDocumentPayload, ctx: CommandContext) -> Document:
    """Insert the document and its sections, with `position` from 1."""
    document = Document.objects.create(
        company_id=ctx.company_id,
        association_id=payload.association_id,
        kind=payload.kind,
        title=payload.title,
        effective_date=payload.effective_date,
        amends_id=payload.amends_document_id,
        recorded_by_type=ctx.actor.type,
        recorded_by_id=ctx.actor.id,
    )
    DocumentSection.objects.bulk_create(
        DocumentSection(
            company_id=ctx.company_id,
            association_id=payload.association_id,
            document=document,
            position=position,
            number=section.number,
            heading=section.heading,
            body=section.body,
        )
        for position, section in enumerate(payload.sections, start=1)
    )
    return document
