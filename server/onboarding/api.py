"""What the two forms ask before anything is saved
(docs/specs/m5-1-association-onboarding.md, "The two forms"): whether this
copy takes a document from a person, how a pasted text splits into sections,
and what each section of an amendment replaces.

Nothing here writes a row or an audit entry, and no text that was pasted is
logged. An association is added by `create_association` and a document by
`record_document`, each as it is. The rule sheet is `onboarding/sheet_api.py`.
"""

from typing import Annotated, Any, Literal
from uuid import UUID

from django.conf import settings
from django.db import transaction
from django.http import HttpRequest
from ninja import Field, Router, Schema, Status
from pydantic import AfterValidator, ConfigDict
from pydantic_core import PydanticCustomError

from accounts.auth import StaffRequest, StaffSessionAuth
from actions.registry import ADMIN_MANAGER
from agents import papers
from agents.papers import DocumentRead
from documents.commands.record_document import MAX_BODY_BYTES, MAX_SECTIONS
from documents.models import AMENDMENT
from ledger.api import DetailOut
from onboarding.splitting import (
    Answers,
    Contents,
    Split,
    Wrapped,
    named_sections,
    split_sections,
)
from pdfreading.report import Doubt, Hyphen, Page, Reading, Refused, State, Suggested
from pdfreading.run import MOST_FILE_BYTES, read_pdf
from tenancy.context import set_company
from tenancy.models import Association

router = Router()

_NOT_FOUND = {"detail": "not found"}
_FORBIDDEN = {"detail": "forbidden"}
_ENTRY_OFF = {"detail": "document_entry_off"}
_PDF = "application/pdf"

# A number as a person may still be typing it. What it may be written with is
# `record_document`'s to say when the document is saved.
MAX_TYPED_NUMBER_LENGTH = 200


class DocumentEntryOut(Schema):
    # Whether this copy records a document from a person: HA_DOCUMENT_ENTRY.
    open: bool


def _text(value: str) -> str:
    """A pasted text holds at most what a document may: 500,000 bytes as
    UTF-8. The database is not asked, but a NUL could not be saved."""
    if "\x00" in value:
        raise PydanticCustomError("nul_character", "must not hold a NUL character")
    if len(value.encode("utf-8", "surrogatepass")) > MAX_BODY_BYTES:
        raise PydanticCustomError("text_too_large", "is more than 500,000 bytes")
    return value


class TwiceAnswerIn(Schema):
    """The answer to one question of a number that stands twice: the first
    of its two lines, and the line that is the section."""

    model_config = ConfigDict(extra="forbid")

    first_line: int
    line: int


class WrappedAnswerIn(Schema):
    """The answer to one question of a line that may go on from the one above
    it: whether it begins a section."""

    model_config = ConfigDict(extra="forbid")

    line: int
    begins: bool


class SplitIn(Schema):
    model_config = ConfigDict(extra="forbid")

    text: Annotated[str, Field(min_length=1), AfterValidator(_text)]
    # The document an amendment amends, and null for every other kind.
    amends_document_id: UUID | None
    # The answers given so far: whether a table of contents stands above,
    # which line is the section of each number that stands twice, and which
    # lines go on from the one above them.
    contents: bool | None = None
    twice: list[TwiceAnswerIn] = Field(default_factory=list, max_length=MAX_SECTIONS)
    wrapped: list[WrappedAnswerIn] = Field(
        default_factory=list, max_length=MAX_SECTIONS
    )


class ReplacedSectionOut(Schema):
    """The section of the amended document that one of an amendment would
    replace, whole, as that document has it."""

    number: str
    heading: str
    body: str
    # The title of the amendment that stands in its place already, or null.
    replaced_by: str | None


class NamedSectionOut(Schema):
    """A section a text says it changes, and the first sentence that says so,
    as it stands in the text."""

    number: str
    sentence: str


class AmendsOut(Schema):
    """What a section of an amendment does to the document it amends."""

    # The section of the same number, or null: then it replaces nothing.
    replaces: ReplacedSectionOut | None
    # The sections its text says it replaces, amends, deletes or restates,
    # whole or in part. They suggest a number: a person says what it replaces.
    names: list[NamedSectionOut]


class LineNumberOut(Schema):
    number: str
    line: int


class ArticleOut(Schema):
    """The article a section stands under, and its number there, where the
    numbering begins again under each article."""

    name: str
    number: str


class SplitSectionOut(Schema):
    number: str
    heading: str
    body: str
    # The line of the pasted text it begins on, from 1.
    line: int
    # The numbers that were skipped before it.
    missing: list[str]
    article: ArticleOut | None
    # Lines of its text that begin with a number.
    numbers_in_text: list[LineNumberOut]
    # Lines of its text that look like a title, each by its line of the
    # pasted text. What each is, a person says.
    titles_in_text: list[int]
    # Null where the document is no amendment.
    amends: AmendsOut | None


class OutsideOut(Schema):
    """Text that stands in no section and will not be saved."""

    line: int
    text: str
    # `splitting`'s BEFORE, ARTICLE or CONTENTS.
    reason: Literal["before", "article", "contents"]
    # The place, in `sections`, of the section that follows it.
    before_section: int


class ContentsQuestionOut(Schema):
    kind: Literal["contents"]
    until_line: int


class TwiceQuestionOut(Schema):
    kind: Literal["twice"]
    number: str
    first_line: int
    first_heading: str
    later_line: int
    later_heading: str


class WrappedLineOut(Schema):
    number: str
    line: int
    heading: str
    # The line above it, which ends no sentence.
    above: str


class WrappedQuestionOut(WrappedLineOut):
    kind: Literal["wrapped"]
    # The later lines that wait for the same answer, if each before them begins
    # a section, and how many they are: no more are given than a document has
    # sections. A person can say that of all of them at once.
    rest: list[WrappedLineOut]
    rest_count: int


class SplitOut(Schema):
    sections: list[SplitSectionOut]
    outside: list[OutsideOut]
    # The one question that waits. Saving waits for it.
    question: ContentsQuestionOut | TwiceQuestionOut | WrappedQuestionOut | None


class PdfLineOut(Schema):
    text: str
    # Whether it is a header, a footer or a page's number, by what repeats.
    repeated: bool


class PdfPageOut(Schema):
    # The page's place in the file, from 1, whatever number is printed on it.
    page: int
    lines: list[PdfLineOut]
    state: State
    doubts: list[Doubt]
    has_picture: bool
    # The lines, from 1, where a small raised number stands behind another.
    raised: list[int]


class PdfHyphenOut(Schema):
    """A word that a line's end breaks, the two ways to write it, and the one
    that stands elsewhere in the document, or null where a person says."""

    page: int
    # The line it is broken at, from 1, on that page.
    line: int
    joined: str
    kept: str
    suggested: Suggested | None


class PdfOut(Schema):
    pages: list[PdfPageOut]
    hyphens: list[PdfHyphenOut]
    repaired: bool
    attachments: bool


class PdfRefusedOut(Schema):
    # The code of the refusal, which the page has the words for.
    detail: str
    # How many pages, or bytes of text, where there are too many.
    number: int | None = None


class AmendingSectionIn(Schema):
    model_config = ConfigDict(extra="forbid")

    number: Annotated[str, Field(max_length=MAX_TYPED_NUMBER_LENGTH)]
    body: Annotated[str, Field(max_length=MAX_BODY_BYTES)]


def _within_one_document(
    sections: list[AmendingSectionIn],
) -> list[AmendingSectionIn]:
    _text("".join(section.body for section in sections))
    return sections


class AmendingIn(Schema):
    model_config = ConfigDict(extra="forbid")

    amends_document_id: UUID
    sections: Annotated[
        list[AmendingSectionIn],
        Field(max_length=MAX_SECTIONS),
        AfterValidator(_within_one_document),
    ]


class AmendedDocumentOut(Schema):
    id: UUID
    title: str


class AmendingOut(Schema):
    document: AmendedDocumentOut
    # In the order of the sections that were sent.
    items: list[AmendsOut]


def _refused(request: StaffRequest, association_id: UUID) -> Status[Any] | None:
    """Why this person gets no answer here, or None: another company's
    association is not found, a reader and an accountant add no document, and
    a copy that records none from a person is handed no text to split."""
    if not Association.objects.filter(pk=association_id).exists():
        return Status(404, _NOT_FOUND)
    if request.auth.role not in ADMIN_MANAGER:
        return Status(403, _FORBIDDEN)
    if not settings.DOCUMENT_ENTRY:
        return Status(403, _ENTRY_OFF)
    return None


def _amended(document_id: UUID, association_id: UUID) -> DocumentRead | None:
    """The document an amendment amends, or None for one that is not of the
    association or is an amendment itself."""
    document = papers.read(document_id)
    if (
        document is None
        or document.association_id != association_id
        or document.kind == AMENDMENT
    ):
        return None
    return document


def _amends_out(number: str, body: str, document: DocumentRead) -> dict[str, Any]:
    replaced = document.section(number)
    return {
        "replaces": None
        if replaced is None
        else {
            "number": replaced.number,
            "heading": replaced.heading,
            "body": replaced.body,
            "replaced_by": replaced.replaced_by_title,
        },
        "names": [
            {"number": one.number, "sentence": one.sentence}
            for one in named_sections(body)
        ],
    }


def _wrapped_out(line: Wrapped) -> dict[str, Any]:
    return {
        "number": line.number,
        "line": line.line,
        "heading": line.heading,
        "above": line.above,
    }


def _question_out(split: Split) -> dict[str, Any] | None:
    question = split.question
    if question is None:
        return None
    if isinstance(question, Contents):
        return {"kind": "contents", "until_line": question.until_line}
    if isinstance(question, Wrapped):
        rest = [one for one in split.wrapped if one != question]
        return {
            "kind": "wrapped",
            **_wrapped_out(question),
            "rest": [_wrapped_out(one) for one in rest[:MAX_SECTIONS]],
            "rest_count": len(rest),
        }
    return {
        "kind": "twice",
        "number": question.number,
        "first_line": question.first_line,
        "first_heading": question.first_heading,
        "later_line": question.later_line,
        "later_heading": question.later_heading,
    }


def _split_out(split: Split, amended: DocumentRead | None) -> dict[str, Any]:
    return {
        "sections": [
            {
                "number": section.number,
                "heading": section.heading,
                "body": section.body,
                "line": section.line,
                "missing": list(section.missing),
                "article": None
                if section.renumbered is None
                else {
                    "name": section.renumbered.article,
                    "number": section.renumbered.number,
                },
                "numbers_in_text": [
                    {"number": one.number, "line": one.line}
                    for one in section.numbers_in_text
                ],
                "titles_in_text": list(section.titles_in_text),
                "amends": None
                if amended is None
                else _amends_out(section.number, section.body, amended),
            }
            for section in split.sections
        ],
        "outside": [
            {
                "line": one.line,
                "text": one.text,
                "reason": one.reason,
                "before_section": one.before_section,
            }
            for one in split.outside
        ],
        "question": _question_out(split),
    }


@router.get(
    "/associations/{association_id}/document-entry",
    auth=StaffSessionAuth(),
    response={200: DocumentEntryOut, 404: DetailOut},
)
def document_entry(
    request: StaffRequest, association_id: UUID
) -> Status[dict[str, Any]]:
    """Whether the form **Add a document** is on in this copy."""
    if not Association.objects.filter(pk=association_id).exists():
        return Status(404, _NOT_FOUND)
    return Status(200, {"open": settings.DOCUMENT_ENTRY})


@router.post(
    "/associations/{association_id}/document-sections",
    auth=StaffSessionAuth(),
    response={200: SplitOut, 403: DetailOut, 404: DetailOut},
)
def document_sections(
    request: StaffRequest, association_id: UUID, body: SplitIn
) -> Status[dict[str, Any]]:
    """The numbered sections of a pasted text, by code, with what stands in
    none and the one question a person has to answer. Stores nothing."""
    refused = _refused(request, association_id)
    if refused is not None:
        return refused
    amended = None
    if body.amends_document_id is not None:
        amended = _amended(body.amends_document_id, association_id)
        if amended is None:
            return Status(404, _NOT_FOUND)
    split = split_sections(
        body.text,
        is_amendment=amended is not None,
        answers=Answers(
            contents=body.contents,
            twice={answer.first_line: answer.line for answer in body.twice},
            wrapped={answer.line: answer.begins for answer in body.wrapped},
        ),
    )
    return Status(200, _split_out(split, amended))


@router.post(
    "/associations/{association_id}/amendment-sections",
    auth=StaffSessionAuth(),
    response={200: AmendingOut, 403: DetailOut, 404: DetailOut},
)
def amendment_sections(
    request: StaffRequest, association_id: UUID, body: AmendingIn
) -> Status[dict[str, Any]]:
    """What each section of an amendment replaces, asked again after a person
    changed a number or a text by hand. Stores nothing."""
    refused = _refused(request, association_id)
    if refused is not None:
        return refused
    amended = _amended(body.amends_document_id, association_id)
    if amended is None:
        return Status(404, _NOT_FOUND)
    return Status(
        200,
        {
            "document": {"id": amended.id, "title": amended.title},
            "items": [
                _amends_out(section.number, section.body, amended)
                for section in body.sections
            ],
        },
    )


def _pdf_out(reading: Reading) -> dict[str, Any]:
    return {
        "pages": [_page_out(page) for page in reading.pages],
        "hyphens": [_hyphen_out(one) for one in reading.hyphens],
        "repaired": reading.repaired,
        "attachments": reading.attachments,
    }


def _page_out(page: Page) -> dict[str, Any]:
    return {
        "page": page.page,
        "lines": [
            {"text": line.text, "repeated": line.repeated} for line in page.lines
        ],
        "state": page.state,
        "doubts": list(page.doubts),
        "has_picture": page.has_picture,
        "raised": list(page.raised),
    }


def _hyphen_out(one: Hyphen) -> dict[str, Any]:
    return {
        "page": one.page,
        "line": one.line,
        "joined": one.joined,
        "kept": one.kept,
        "suggested": one.suggested,
    }


class StaffSessionAuthBefore(StaffSessionAuth):
    """Who sends a PDF, asked in a transaction of its own: none is held while
    the file arrives and is read, which can take 25 seconds."""

    def __call__(self, request: HttpRequest) -> Any:
        with transaction.atomic():
            return super().__call__(request)


# The schema names a kind of session by its class, and this is the staff's.
StaffSessionAuthBefore.__name__ = StaffSessionAuth.__name__


def _size_of(request: StaffRequest) -> int | None:
    """How many bytes the request says it holds, or None where it does not
    say."""
    given = request.META.get("CONTENT_LENGTH") or ""
    if not (given.isascii() and given.isdigit()):
        return None
    # A number of more digits is over every limit, and is not worked out.
    return int(given) if len(given) <= 15 else MOST_FILE_BYTES + 1


# Of the server and not of the file: the same PDF can be read later.
_NOT_NOW = ("pdf_reader_unavailable", "pdf_reader_busy")


@router.post(
    "/associations/{association_id}/document-pdf",
    auth=StaffSessionAuthBefore(),
    response={
        200: PdfOut,
        403: DetailOut,
        404: DetailOut,
        411: PdfRefusedOut,
        413: PdfRefusedOut,
        415: PdfRefusedOut,
        422: PdfRefusedOut,
        503: PdfRefusedOut,
    },
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {_PDF: {"schema": {"type": "string", "format": "binary"}}},
        }
    },
)
def document_pdf(request: StaffRequest, association_id: UUID) -> Status[dict[str, Any]]:
    """The text of a PDF that holds text, page by page, with each page to
    doubt. The body is the file and nothing else, so that no file name comes
    with it. Stores nothing: the file is in memory while it is read.

    Every refusal but the reader's own comes before the body is touched. The
    forgery check, before this, would look for its token among a form's
    fields: `homeagent/middleware.py` leaves it none to look through, and has
    Django hold no transaction around this view."""
    with transaction.atomic():
        set_company(request.auth.company_id)
        refused = _refused(request, association_id)
    if refused is not None:
        return refused
    if request.META.get("CONTENT_TYPE") != _PDF:
        return Status(415, {"detail": "not_sent_as_a_pdf"})
    size = _size_of(request)
    if size is None:
        return Status(411, {"detail": "length_required"})
    if size > MOST_FILE_BYTES:
        return Status(413, {"detail": "pdf_too_large"})
    found = read_pdf(request, size, request.META.get("gunicorn.socket"))
    if isinstance(found, Refused):
        return Status(
            503 if found.code in _NOT_NOW else 422,
            {"detail": found.code, "number": found.number},
        )
    return Status(200, _pdf_out(found))
