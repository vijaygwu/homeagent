"""What stops a reply: the one function
(docs/specs/m4-2-1-owner-emails.md, "Commands").

`reply_draft` gives either the refusal, its code and its detail, or the
draft: the letter, its digest, the day its figures are of and the parts as
they are stored. `finalize_owner_reply` and the letter's reading both ask
it, so that a person is shown the letter the command would make, or the
code the command would refuse with. The handler alone asks one thing more:
that the digest it was handed is that letter's.

A figure of a home's account is cited only for a home the sender owns
today, by the address on that owner's record, and is of the database's own
day: the third and the eighth refusal hold that, here and not in a page.

The date is read once and handed to the sheet and to the letter. Which
section an amendment has replaced is asked of the documents piece, through
`agents/papers.py`, and never worked out a second time.
"""

import datetime
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any
from uuid import UUID

from actions.registry import error_text
from agents import papers
from correspondence import sender, sheet
from correspondence.letter import Cited, letter_sha256, reply_letter, section_key
from correspondence.models import MAX_LETTER_LENGTH, OwnerEmail, OwnerEmailHandling

# The portal's date is reached on its module at the time it is asked.
from portal import ownership
from tenancy.models import Unit

if TYPE_CHECKING:
    from collections.abc import Sequence

    from correspondence.commands.finalize_owner_reply import ReplyPartPayload

# The first nine refusals of `finalize_owner_reply`, in the order they are
# tried: the first that does not hold is the one given. The tenth,
# `another_letter`, is the handler's own.
REFUSALS = (
    "already_finished",
    "wrong_association",
    "not_the_senders_home",
    "figure_without_home",
    "no_books",
    "unknown_source",
    "replaced_source",
    "figure_changed",
    "letter_too_long",
)


@dataclass(frozen=True)
class Refusal:
    """What stops a reply: the code, and the detail the command's call
    ends with. A bare code's detail is the code's own text."""

    code: str
    detail: str


@dataclass(frozen=True)
class ReplyDraft:
    """The reply `finalize_owner_reply` would store."""

    letter: str
    # The SHA-256 of the letter as UTF-8.
    letter_sha256: str
    # The database's date when the draft was made: the day its figures are
    # of.
    as_of: datetime.date
    # The parts as they are stored: each figure source with the text the
    # sheet gave it.
    parts: list[dict[str, Any]]


def _refusal(code: str, detail: str | None = None) -> Refusal:
    return Refusal(code=code, detail=error_text(code) if detail is None else detail)


def _at(part: int, source: int) -> str:
    """The first part and source at fault, counted from 1, and nothing of
    the payload."""
    return f"part {part}, source {source}"


def reply_draft(
    email: OwnerEmail,
    association_id: UUID,
    unit_id: UUID | None,
    parts: "Sequence[ReplyPartPayload]",
) -> ReplyDraft | Refusal:
    """The reply that would be made of these parts for this email, or the
    first of the nine refusals that does not hold."""
    # 1. An email is finished once.
    if OwnerEmailHandling.objects.filter(email_id=email.id).exists():
        return _refusal("already_finished")
    home: sender.SenderHome | None = None
    if unit_id is not None:
        # 2. The home is a home of the association whose documents the
        # reply cites. The database holds it too, by a key of the reply's
        # row; this refusal comes first, with a code a page can word.
        if not Unit.objects.filter(pk=unit_id, association_id=association_id).exists():
            return _refusal("wrong_association")
        # 3. The home is one the sender owns today, by the address on that
        # owner's record.
        home = sender.sender_of(email.from_address).home(unit_id)
        if home is None:
            return _refusal("not_the_senders_home")
    cites_a_figure = any(
        source.kind == "figure" for part in parts for source in part.sources
    )
    # The day the figures are of, read once: the sheet's and the letter's.
    as_of = ownership.database_date()
    figures: dict[str, sheet.Figure] = {}
    if cites_a_figure:
        # 4. A figure is of a home's account.
        if home is None:
            return _refusal("figure_without_home")
        # 5. The home's association has books.
        home_figures = sheet.home_sheet(home.unit_id, home.owned_since, as_of)
        if home_figures is None:
            return _refusal("no_books")
        figures = {figure.name: figure for figure in home_figures}
    # A document is read once, through the documents piece's own function:
    # None for an id that is no document of this company.
    documents = {
        document_id: papers.read(document_id)
        for document_id in dict.fromkeys(
            source.document_id
            for part in parts
            for source in part.sources
            if source.kind == "section"
        )
    }

    def section_of(document_id: UUID, number: str) -> papers.SectionRead | None:
        """A section, by its number, of a document of the association."""
        document = documents[document_id]
        if document is None or document.association_id != association_id:
            return None
        return document.section(number)

    # 6. Every source exists: a section of a document of the association,
    # or a figure of the home's sheet.
    for part_number, part in enumerate(parts, start=1):
        for source_number, source in enumerate(part.sources, start=1):
            known = (
                section_of(source.document_id, source.section) is not None
                if source.kind == "section"
                else source.figure in figures
            )
            if not known:
                return _refusal("unknown_source", _at(part_number, source_number))
    # 7. Every cited section is in force: none an amendment has replaced.
    cited: dict[tuple[str, str], Cited] = {}
    for part_number, part in enumerate(parts, start=1):
        for source_number, source in enumerate(part.sources, start=1):
            if source.kind != "section":
                continue
            document = documents[source.document_id]
            section = section_of(source.document_id, source.section)
            assert document is not None and section is not None
            if section.is_replaced:
                return _refusal("replaced_source", _at(part_number, source_number))
            cited[section_key(source.document_id, source.section)] = Cited(
                title=document.title, heading=section.heading
            )
    # 8. Every cited figure's value is, to the letter, what the home's
    # sheet gives now.
    if any(
        source.value != figures[source.figure].value
        for part in parts
        for source in part.sources
        if source.kind == "figure"
    ):
        return _refusal("figure_changed")
    stored = [
        {
            "point": part.point,
            "answer": part.answer,
            "sources": [
                {
                    "kind": "section",
                    "document_id": str(source.document_id),
                    "section": source.section,
                }
                if source.kind == "section"
                else {
                    "kind": "figure",
                    "figure": source.figure,
                    "text": figures[source.figure].text,
                    "value": figures[source.figure].value,
                }
                for source in part.sources
            ],
        }
        for part in parts
    ]
    letter = reply_letter(stored, cited, None if home is None else home.label, as_of)
    # 9. The letter fits its column.
    if len(letter) > MAX_LETTER_LENGTH:
        return _refusal("letter_too_long")
    return ReplyDraft(
        letter=letter, letter_sha256=letter_sha256(letter), as_of=as_of, parts=stored
    )
