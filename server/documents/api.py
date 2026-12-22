"""Read endpoints for an association's documents: the list, one document
with its sections, and a search over the sections. Nothing here changes a
row. A document is recorded through the `record_document` command.

Which amendment stands in a section's place is read from equal section
numbers and nothing else: an amendment gives its section the number of the
section it replaces.
"""

import datetime
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Annotated, Any, Literal
from uuid import UUID

from django.db import connection
from django.db.models import Count
from ninja import Query, Router, Schema, Status
from pydantic import AfterValidator, StringConstraints
from pydantic_core import PydanticCustomError

from accounts.auth import StaffRequest, StaffSessionAuth
from audit.api import iso_utc
from documents.models import DOCUMENT_KINDS, Document, DocumentSection
from ledger.api import AssociationRef, DetailOut
from tenancy.models import Association

router = Router()

_NOT_FOUND = {"detail": "not found"}

# The most sections a search returns.
SEARCH_LIMIT = 20
# The longest text a search takes, once stripped.
MAX_QUERY_LENGTH = 200
# The markers `ts_headline` puts around each matched word of a snippet. The
# page splits a snippet on them; nothing is ever sent as HTML.
MARK_START = "[["
MARK_STOP = "]]"

DocumentKindOut = Literal[
    "declaration",
    "bylaws",
    "rules",
    "insurance_summary",
    "reserve_study",
    "amendment",
]
_KIND_PLACE = {kind: place for place, kind in enumerate(DOCUMENT_KINDS)}


class DocumentItemOut(Schema):
    id: UUID
    kind: DocumentKindOut
    title: str
    effective_date: datetime.date
    # The document an amendment amends, or null.
    amends_document_id: UUID | None
    # The amendments of this document, by date and then title.
    amended_by: list[UUID]
    section_count: int
    # When the document was recorded, in UTC with six digits of microseconds.
    recorded_at: str


class DocumentListOut(Schema):
    association: AssociationRef
    # By the kind's place among the six, then date, then title.
    items: list[DocumentItemOut]


class ReplacedByOut(Schema):
    document_id: UUID
    title: str


class DocumentSectionOut(Schema):
    number: str
    heading: str
    body: str
    # The amendment that now stands in this section's place, or null.
    replaced_by: ReplacedByOut | None


class DocumentOut(DocumentItemOut):
    association_id: UUID
    # In the order of the document.
    sections: list[DocumentSectionOut]


class DocumentHitOut(Schema):
    document_id: UUID
    title: str
    kind: DocumentKindOut
    number: str
    heading: str
    # A part of the body, with `[[` and `]]` around each matched word.
    snippet: str
    # Whether an amendment now stands in this section's place.
    replaced: bool


class DocumentSearchOut(Schema):
    # Up to twenty sections, best match first.
    items: list[DocumentHitOut]


def _no_nul(value: str) -> str:
    """The database cannot take a NUL character in a text."""
    if "\x00" in value:
        raise PydanticCustomError("nul_character", "must not hold a NUL character")
    return value


class DocumentSearchParams(Schema):
    # Stripped of surrounding white space, and then 1 to 200 characters.
    q: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=1, max_length=MAX_QUERY_LENGTH
        ),
        AfterValidator(_no_nul),
    ]


# --- The order of documents, and which amendment replaces a section -----------


def _list_order(document: Document) -> tuple[int, datetime.date, str]:
    """A document's place in a list: by kind, then date, then title."""
    return (_KIND_PLACE[document.kind], document.effective_date, document.title)


def _amendment_order(document: Document) -> tuple[datetime.date, str]:
    """An amendment's place among the amendments of one document."""
    return (document.effective_date, document.title)


def _amendment_in_place_of(
    document: Document,
    number: str,
    amendments: list[Document],
    numbers: dict[UUID, list[str]],
) -> Document | None:
    """The amendment that now stands in the place of a document's section of
    that number, or None: the last of them that has a section of the same
    number. `amendments` are those of the base document, by date and then
    title, and `numbers` the section numbers of each. A section of the base
    document can be replaced by any amendment, a section of an amendment
    only by a later one."""
    for amendment in reversed(amendments):
        if document.amends_id is not None and _amendment_order(
            amendment
        ) <= _amendment_order(document):
            return None
        if number in numbers.get(amendment.id, []):
            return amendment
    return None


def _item(
    document: Document, amendments: list[Document], sections: int
) -> dict[str, Any]:
    return {
        "id": document.id,
        "kind": document.kind,
        "title": document.title,
        "effective_date": document.effective_date,
        "amends_document_id": document.amends_id,
        "amended_by": [amendment.id for amendment in amendments],
        "section_count": sections,
        "recorded_at": iso_utc(document.created_at),
    }


# --- The list --------------------------------------------------------------------


@router.get(
    "/associations/{association_id}/documents",
    auth=StaffSessionAuth(),
    response={200: DocumentListOut, 404: DetailOut},
)
def list_documents(
    request: StaffRequest, association_id: UUID
) -> Status[dict[str, Any]]:
    """Every document of one association, with the amendments of each. Not
    paged: an association has few."""
    association = Association.objects.filter(pk=association_id).first()
    if association is None:
        return Status(404, _NOT_FOUND)
    documents = sorted(
        Document.objects.filter(association_id=association_id), key=_list_order
    )
    section_counts: dict[UUID, int] = dict(
        DocumentSection.objects.filter(association_id=association_id)
        .values_list("document_id")
        .annotate(sections=Count("id"))
    )
    amendments: dict[UUID, list[Document]] = {}
    for document in sorted(documents, key=_amendment_order):
        if document.amends_id is not None:
            amendments.setdefault(document.amends_id, []).append(document)
    return Status(
        200,
        {
            "association": {"id": association.id, "name": association.name},
            "items": [
                _item(
                    document,
                    amendments.get(document.id, []),
                    section_counts.get(document.id, 0),
                )
                for document in documents
            ],
        },
    )


# --- One document ----------------------------------------------------------------


@router.get(
    "/documents/{document_id}",
    auth=StaffSessionAuth(),
    response={200: DocumentOut, 404: DetailOut},
)
def read_document(request: StaffRequest, document_id: UUID) -> Status[dict[str, Any]]:
    """One document with its sections in order, each with the amendment
    that now stands in its place, if one does."""
    document = Document.objects.filter(pk=document_id).first()
    if document is None:
        return Status(404, _NOT_FOUND)
    # The base document is the document itself or, for an amendment, the
    # one it amends. Its amendments are taken by date and then title.
    base_id = document.amends_id or document.id
    amendments = sorted(
        Document.objects.filter(amends_id=base_id), key=_amendment_order
    )
    numbers: dict[UUID, list[str]] = {}
    for amendment_id, number in DocumentSection.objects.filter(
        document__amends_id=base_id
    ).values_list("document_id", "number"):
        numbers.setdefault(amendment_id, []).append(number)

    def replaced_by(number: str) -> dict[str, Any] | None:
        amendment = _amendment_in_place_of(document, number, amendments, numbers)
        if amendment is None:
            return None
        return {"document_id": amendment.id, "title": amendment.title}

    sections = [
        {
            "number": section.number,
            "heading": section.heading,
            "body": section.body,
            "replaced_by": replaced_by(section.number),
        }
        for section in DocumentSection.objects.filter(document_id=document.id).order_by(
            "position"
        )
    ]
    return Status(
        200,
        {
            **_item(
                document,
                amendments if document.amends_id is None else [],
                len(sections),
            ),
            "association_id": document.association_id,
            "sections": sections,
        },
    )


# --- Sections of many documents -----------------------------------------------------


@dataclass(frozen=True)
class CitedSection:
    """One section as a page that cites it shows it."""

    title: str
    number: str
    heading: str
    body: str
    replaced: bool


def read_sections(
    cited: Iterable[tuple[UUID, str]],
) -> dict[tuple[UUID, str], CitedSection]:
    """The sections named by these pairs of a document and a number, each
    with whether an amendment now stands in its place, as `read_document`
    says it. Three statements for any number of them, and none for none. A
    pair that names no section of the company that is set has none."""
    pairs = set(cited)
    if not pairs:
        return {}
    sections = [
        section
        for section in DocumentSection.objects.filter(
            document_id__in={document_id for document_id, _ in pairs},
            number__in={number for _, number in pairs},
        ).select_related("document")
        if (section.document_id, section.number) in pairs
    ]
    amendments: dict[UUID, list[Document]] = {}
    for amendment in sorted(
        Document.objects.filter(
            amends_id__in={
                section.document.amends_id or section.document_id
                for section in sections
            }
        ),
        key=_amendment_order,
    ):
        if amendment.amends_id is not None:
            amendments.setdefault(amendment.amends_id, []).append(amendment)
    numbers: dict[UUID, list[str]] = {}
    for amendment_id, number in DocumentSection.objects.filter(
        document__amends_id__in=list(amendments),
        number__in={number for _, number in pairs},
    ).values_list("document_id", "number"):
        numbers.setdefault(amendment_id, []).append(number)
    return {
        (section.document_id, section.number): CitedSection(
            title=section.document.title,
            number=section.number,
            heading=section.heading,
            body=section.body,
            replaced=_amendment_in_place_of(
                section.document,
                section.number,
                amendments.get(section.document.amends_id or section.document_id, []),
                numbers,
            )
            is not None,
        )
        for section in sections
    }


# --- Search ----------------------------------------------------------------------

# The one statement that reads document_section. A section matches when the
# text of its heading and body matches the query. A query that asks for no
# word matches nothing: its tree is empty, as for `the`, or `T`, as for
# `-dogs`, which would otherwise match every section without the word. The
# best match comes first, then the order of the list: kind, date, title and
# the section's place. A section is replaced when an amendment of the same
# base document has a section of its number: any amendment for a section of
# the base document, a later one for a section of an amendment.
_SEARCH_SQL = f"""
WITH asked AS (SELECT websearch_to_tsquery('english', %s) AS query)
SELECT document.id, document.title, document.kind, section.number,
       section.heading,
       ts_headline('english', section.body, asked.query,
                   'StartSel={MARK_START}, StopSel={MARK_STOP}'),
       EXISTS (
         SELECT 1
         FROM document amendment
         JOIN document_section amended
           ON amended.company_id = amendment.company_id
          AND amended.document_id = amendment.id
         WHERE amendment.amends_id = COALESCE(document.amends_id, document.id)
           AND amended.number = section.number
           AND (document.amends_id IS NULL
                OR (amendment.effective_date, amendment.title COLLATE "C")
                   > (document.effective_date, document.title COLLATE "C"))
       )
FROM document_section section
JOIN document
  ON document.company_id = section.company_id
 AND document.id = section.document_id
CROSS JOIN asked
WHERE section.association_id = %s
  AND querytree(asked.query) NOT IN ('', 'T')
  AND to_tsvector('english', section.heading || ' ' || section.body) @@ asked.query
ORDER BY ts_rank(to_tsvector('english', section.heading || ' ' || section.body),
                 asked.query) DESC,
         array_position(%s::text[], document.kind),
         document.effective_date,
         document.title COLLATE "C",
         section.position
LIMIT %s
"""


@router.get(
    "/associations/{association_id}/document-search",
    auth=StaffSessionAuth(),
    response={200: DocumentSearchOut, 404: DetailOut},
)
def search_documents(
    request: StaffRequest, association_id: UUID, params: Query[DocumentSearchParams]
) -> Status[dict[str, Any]]:
    """Up to twenty sections of one association's documents that match the
    text asked for, best first, each with a part of its body."""
    if not Association.objects.filter(pk=association_id).exists():
        return Status(404, _NOT_FOUND)
    with connection.cursor() as cursor:
        cursor.execute(
            _SEARCH_SQL,
            [params.q, association_id, list(DOCUMENT_KINDS), SEARCH_LIMIT],
        )
        rows = cursor.fetchall()
    return Status(
        200,
        {
            "items": [
                {
                    "document_id": document_id,
                    "title": title,
                    "kind": kind,
                    "number": number,
                    "heading": heading,
                    "snippet": snippet,
                    "replaced": replaced,
                }
                for document_id, title, kind, number, heading, snippet, replaced in rows
            ]
        },
    )
