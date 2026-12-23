"""An association's governing documents, as the lender questionnaire agent
and the command that finalizes its answers read them.

Nothing about the documents is worked out here. Which documents an
association has and in which order, and which amendment stands in a
section's place, are asked of the documents piece's own two read functions,
`list_documents` and `read_document` of `documents/api.py`, called as they
are: the functions behind its endpoints. So an amendment recorded a moment
ago is seen here exactly as the documents page shows it, and the rule that
reads replacement from equal section numbers is written once, there.

Both functions take the request of their endpoint and do not read it; they
read the documents of the company that is set. The request handed in here
is an empty one.
"""

import datetime
from collections.abc import Iterable
from dataclasses import dataclass
from uuid import UUID

from accounts.auth import StaffRequest
from agents.list_edges import Part, stands_at_an_edge
from documents.api import (
    CitedSection,
    list_documents,
    read_document,
    read_sections,
)


@dataclass(frozen=True)
class SectionRead:
    """One section of a document, with the amendment that now stands in
    its place, if one does."""

    number: str
    heading: str
    body: str
    replaced_by_id: UUID | None
    replaced_by_title: str | None

    @property
    def is_replaced(self) -> bool:
        return self.replaced_by_id is not None

    def holds_beside_an_edge(self, quotation: str, part: Part) -> bool:
        """Whether a quotation of one of two parts of an architectural reading
        stands here by the looser rule for titles and lists. Everything else
        is held to `stands_in` of `agents/quoting.py`."""
        return stands_at_an_edge(quotation, self.body, part)


@dataclass(frozen=True)
class DocumentRead:
    """One document with its sections in order."""

    id: UUID
    association_id: UUID
    kind: str
    title: str
    effective_date: datetime.date
    sections: tuple[SectionRead, ...]

    def section(self, number: str) -> SectionRead | None:
        """The section of that number, or None when the document has
        none."""
        return next(
            (section for section in self.sections if section.number == number), None
        )


def read(document_id: UUID) -> DocumentRead | None:
    """A document of the company that is set, as `read_document` returns
    it, or None for an id that is no document of that company."""
    answer = read_document(StaffRequest(), document_id)
    if answer.status_code != 200:
        return None
    body = answer.value
    return DocumentRead(
        id=body["id"],
        association_id=body["association_id"],
        kind=body["kind"],
        title=body["title"],
        effective_date=body["effective_date"],
        sections=tuple(
            SectionRead(
                number=section["number"],
                heading=section["heading"],
                body=section["body"],
                replaced_by_id=(
                    None
                    if section["replaced_by"] is None
                    else section["replaced_by"]["document_id"]
                ),
                replaced_by_title=(
                    None
                    if section["replaced_by"] is None
                    else section["replaced_by"]["title"]
                ),
            )
            for section in body["sections"]
        ),
    )


def documents_of(association_id: UUID) -> list[DocumentRead]:
    """Every document of an association, in the order of the documents
    piece: by kind, then date, then title. An association the company that
    is set does not have has none."""
    answer = list_documents(StaffRequest(), association_id)
    if answer.status_code != 200:
        return []
    documents = []
    for item in answer.value["items"]:
        document = read(item["id"])
        if document is not None:
            documents.append(document)
    return documents


def sections(
    cited: Iterable[tuple[UUID, str]],
) -> dict[tuple[UUID, str], CitedSection]:
    """The sections named by these pairs of a document and a number, of any
    number of documents, with the same few statements: `read_sections` of
    the documents piece, called as it is."""
    return read_sections(cited)
