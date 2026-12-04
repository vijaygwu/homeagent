"""The four readings of owners' emails
(docs/specs/m4-2-1-owner-emails.md, "Reading").

Each stands behind a staff session, reads, and writes no row and no audit
entry. An owner's session opens none of them (portal rule 2), and every
query runs inside the company's fence.

Who sent an email is asked of `correspondence/sender.py`, an email's
status of `correspondence/status.py`, the home's figures of
`correspondence/sheet.py` and what stops a reply of
`correspondence/rules.py`, each when the reading is asked. A text of an
email, a subject, a sender's line, an answer and a letter are data: sent
as they are stored, for a page to show as text.

An email's reading also holds what the Owner reply agent made of it
(docs/specs/m4-2-2-owner-reply-agent.md, "Status, readings, Work and what
the log names"): its draft, with the proposal that waits, and for an
email the agent has made nothing of, what stands in the way of a draft
today, asked of `correspondence/drafting.py`. A point, an answer, an open
point and a reason of a draft are data too.
"""

import datetime
from typing import Any, Literal
from uuid import UUID

from django.db.models import Q
from ninja import Field, Query, Router, Schema, Status

from accounts.auth import StaffRequest, StaffSessionAuth
from actions.registry import CommandPayload
from agents import papers

# A staff member's label is read through this module at the time a reading
# is asked (name rule 2).
from audit import api as audit_api
from audit.api import iso_utc, page_newest_first
from correspondence import drafting, rules, sender, sheet
from correspondence.commands.finalize_owner_reply import ReplyParts
from correspondence.models import (
    OwnerEmail,
    OwnerEmailHandling,
    OwnerReply,
    OwnerReplyDraft,
)
from correspondence.status import (
    OwnerEmailStatus,
    owner_email_status,
    owner_emails_not_finished,
    owner_emails_with_status,
)
from documents.models import Document
from ledger.api import DetailOut

# The portal's date is reached on its module at the time it is asked.
from portal import ownership
from tenancy.models import Association, Unit

router = Router()

_NOT_FOUND = {"detail": "not found"}

# What the list of the emails may be asked for: a status, or `waiting`, the
# emails that are not finished. `waiting` is no status of an email: no
# answer holds it.
OwnerEmailListStatus = Literal[
    "new", "drafted", "needs_person", "replied", "set_aside", "waiting"
]


class OwnerEmailListParams(Schema):
    status: OwnerEmailListStatus | None = None
    cursor: str | None = None
    limit: int = Field(50, ge=1, le=200)


class SenderHomeOut(Schema):
    unit_id: UUID
    unit_label: str
    association_id: UUID
    association_name: str


class SenderOut(Schema):
    """Whose record the sender's address is on today, by the one rule of
    `correspondence/sender.py`. It does not say who wrote the email."""

    standing: sender.Standing
    # The record's name where exactly one person has the address.
    name: str | None
    # How many people's records hold the address.
    people: int
    # The homes those people own today, in the order of the association's
    # name and then of the label.
    homes: list[SenderHomeOut]


class OwnerEmailOut(Schema):
    id: UUID
    received_date: datetime.date
    # The sender's line as the email wrote it.
    from_address: str
    subject: str
    status: OwnerEmailStatus
    sender: SenderOut


class OwnerEmailPage(Schema):
    items: list[OwnerEmailOut]
    next_cursor: str | None


class ReplySectionSourceOut(Schema):
    kind: Literal["section"]
    document_id: UUID
    section: str
    # The document's title and the section's heading, read when the email
    # is: null for a document that cannot be read.
    title: str | None
    heading: str | None


class ReplyFigureSourceOut(Schema):
    kind: Literal["figure"]
    figure: str
    # The figure's text and value as the home's sheet gave them when the
    # reply was finalized.
    text: str
    value: str


class ReplyPartOut(Schema):
    point: str | None
    answer: str
    sources: list[ReplySectionSourceOut | ReplyFigureSourceOut]


class OwnerReplyOut(Schema):
    id: UUID
    association_id: UUID
    association_name: str
    unit_id: UUID | None
    unit_label: str | None
    # The day the reply's figures are of.
    as_of: datetime.date
    parts: list[ReplyPartOut]
    letter: str
    letter_sha256: str
    # The label of the person who finalized (name rule 2).
    finalized_by: str
    finalized_at: str


class OwnerEmailHandlingOut(Schema):
    kind: Literal["replied", "set_aside"]
    reason: str | None
    note: str | None
    # The label of the person.
    by: str
    at: str


class OwnerDraftUnusablePartOut(Schema):
    """A part of the agent's reply that code left out."""

    # Its place among the reply's parts, counted from 1.
    part: int
    # The first rule it broke, one of UNUSABLE_PART_RULES.
    rule: Literal[
        "unusable_text",
        "no_source",
        "malformed_source",
        "unknown_source",
        "unpaired_quotation",
        "false_quotation",
        "unquoted_section",
        "figure_not_stated",
        "uncited_figure",
        "stray_digit",
    ]
    # What the part was to answer, in the model's words, where that was a
    # usable text.
    point: str | None


class OwnerDraftProposalOut(Schema):
    """The proposal of `finalize_owner_reply` a draft waits as, from its
    stored payload."""

    id: UUID
    status: Literal["pending", "approved", "rejected"]
    # The home the proposal names, or none: a draft that cites sections
    # alone names none, whatever home the draft's row names.
    unit_id: UUID | None
    # Each section source with its document's title and its section's
    # heading as they read now, and each figure source with the text the
    # home's sheet gives that figure and the value the agent was sent.
    parts: list[ReplyPartOut]
    letter_sha256: str


class OwnerReplyDraftOut(Schema):
    """What the Owner reply agent made of the email."""

    outcome: Literal["proposed", "needs_person"]
    disposition: Literal[
        "drafted",
        "nothing_to_cite",
        "nothing_usable",
        "invalid_answer",
        "refused",
        "truncated",
        "unparsed",
        "too_large",
        "tag_in_text",
        "blocked",
    ]
    # Why the draft needs a person, in code's own words: it holds no
    # character of the email or of the reply.
    reason: str | None
    unusable: list[OwnerDraftUnusablePartOut]
    # The points the reply left for a person, in the model's words.
    left_open: list[str]
    model: str
    # ISO 8601 in UTC with six microsecond digits.
    drafted_at: str
    # The association whose sections were sent, or would have been.
    association_id: UUID
    association_name: str
    # The home whose sheet was sent, or none.
    unit_id: UUID | None
    unit_label: str | None
    sections_sent: int
    # Whether any document of the association was recorded after the
    # draft was logged.
    documents_recorded_since: bool
    # For how many answers code left out the agent asked once more, and
    # how many of those then passed the checks
    # (docs/specs/m4-2-3-owner-reply-repair.md). Both are 0 for a draft no
    # answer of which was asked for again. Which answer of the proposal
    # was a second attempt is not stored, and is not sent.
    repair_calls: int
    repaired: int
    proposal: OwnerDraftProposalOut | None


class OwnerEmailDetailOut(OwnerEmailOut):
    body: str
    reply: OwnerReplyOut | None
    handling: OwnerEmailHandlingOut | None
    draft: OwnerReplyDraftOut | None
    # For an email whose status is `new`: what stands in the way of a
    # draft today, by `why_no_draft`, or null where the agent's runner
    # would take the email up. Null for every other email.
    agent_drafts: Literal["no_association", "several_associations", "level_off"] | None


def _sender_out(found: sender.Sender) -> dict[str, Any]:
    return {
        "standing": found.standing,
        "name": found.name,
        "people": len(found.people),
        "homes": [
            {
                "unit_id": home.unit_id,
                "unit_label": home.label,
                "association_id": home.association_id,
                "association_name": home.association_name,
            }
            for home in found.homes
        ],
    }


def _row(email: OwnerEmail, status: str, found: sender.Sender) -> dict[str, Any]:
    return {
        "id": email.id,
        "received_date": email.received_date,
        "from_address": email.from_address,
        "subject": email.subject,
        "status": status,
        "sender": _sender_out(found),
    }


# --- 1. The list -----------------------------------------------------------------


@router.get("/owner-emails", auth=StaffSessionAuth(), response=OwnerEmailPage)
def list_owner_emails(
    request: StaffRequest, params: Query[OwnerEmailListParams]
) -> dict[str, Any]:
    """The company's owners' emails, newest first, one page at a time: all
    of them, those of one status, or with `waiting` those that are not
    finished. Five statements for a page of any size: the page, its
    handlings, its drafts with the state of each draft's proposal, and the
    two of the sender's rule. A row holds no text of an email, and the
    page's statement reads none."""
    emails = OwnerEmail.objects.defer("body")
    if params.status == "waiting":
        emails = emails.filter(owner_emails_not_finished())
    elif params.status is not None:
        emails = emails.filter(owner_emails_with_status(params.status))
    page, next_cursor = page_newest_first(
        emails, "created_at", params.cursor, params.limit
    )
    ids = [email.id for email in page]
    kinds = dict(
        OwnerEmailHandling.objects.filter(email_id__in=ids).values_list(
            "email_id", "kind"
        )
    )
    drafts = {
        email_id: (outcome, proposal_status)
        for email_id, outcome, proposal_status in OwnerReplyDraft.objects.filter(
            email_id__in=ids
        ).values_list("email_id", "outcome", "proposal__status")
    }
    senders = sender.senders_of(email.from_address for email in page)
    return {
        "items": [
            _row(
                email,
                owner_email_status(
                    kinds.get(email.id), *drafts.get(email.id, (None, None))
                ),
                senders[email.from_address],
            )
            for email in page
        ],
        "next_cursor": next_cursor,
    }


# --- 2. One email ----------------------------------------------------------------


def _staff_label(staff_id: UUID) -> str:
    """A staff member's label, by the one rule of `audit/api.py`."""
    return audit_api.staff_labels([staff_id]).get(staff_id) or "staff"


def _parts_out(parts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """A reply's stored parts, each section source with its document's
    title and its section's heading as they read now. A document is read
    once."""
    documents = {
        document_id: papers.read(UUID(document_id))
        for document_id in dict.fromkeys(
            source["document_id"]
            for part in parts
            for source in part["sources"]
            if source["kind"] == "section"
        )
    }

    def source_out(source: dict[str, Any]) -> dict[str, Any]:
        if source["kind"] != "section":
            return source
        document = documents[source["document_id"]]
        section = None if document is None else document.section(source["section"])
        return {
            **source,
            "title": None if document is None else document.title,
            "heading": None if section is None else section.heading,
        }

    return [
        {
            "point": part["point"],
            "answer": part["answer"],
            "sources": [source_out(source) for source in part["sources"]],
        }
        for part in parts
    ]


def _reply_out(reply: OwnerReply) -> dict[str, Any]:
    association = Association.objects.get(pk=reply.association_id)
    unit = None if reply.unit_id is None else Unit.objects.get(pk=reply.unit_id)
    return {
        "id": reply.id,
        "association_id": association.id,
        "association_name": association.name,
        "unit_id": None if unit is None else unit.id,
        "unit_label": None if unit is None else unit.label,
        "as_of": reply.as_of,
        "parts": _parts_out(reply.parts),
        "letter": reply.letter,
        "letter_sha256": reply.letter_sha256,
        "finalized_by": _staff_label(reply.staff_user_id),
        "finalized_at": iso_utc(reply.created_at),
    }


def _proposal_parts_out(parts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The parts of a proposal's stored payload, as a reply's parts are
    sent: a figure source of a payload holds its name and the value the
    agent was sent, and is given the text the home's sheet has for that
    name; a section source its title and its heading, as they read now."""
    return _parts_out(
        [
            {
                "point": part.get("point"),
                "answer": part["answer"],
                "sources": [
                    source
                    if source["kind"] == "section"
                    else {
                        **source,
                        "text": sheet.FIGURE_TEXTS.get(
                            source["figure"], source["figure"]
                        ),
                    }
                    for source in part["sources"]
                ],
            }
            for part in parts
        ]
    )


def _draft_out(draft: OwnerReplyDraft) -> dict[str, Any]:
    """What the Owner reply agent made of an email, with the proposal the
    draft waits as, read from that proposal's stored payload."""
    association = Association.objects.get(pk=draft.association_id)
    unit = None if draft.unit_id is None else Unit.objects.get(pk=draft.unit_id)
    proposal = draft.proposal
    return {
        "outcome": draft.outcome,
        "disposition": draft.disposition,
        "reason": draft.reason,
        "unusable": draft.unusable,
        "left_open": draft.left_open,
        "model": draft.model,
        "drafted_at": iso_utc(draft.created_at),
        "association_id": association.id,
        "association_name": association.name,
        "unit_id": None if unit is None else unit.id,
        "unit_label": None if unit is None else unit.label,
        "sections_sent": draft.sections_sent,
        # A document recorded after the draft was logged: later by the
        # time it was recorded, and of two recorded at one time, by id.
        "documents_recorded_since": Document.objects.filter(
            Q(created_at__gt=draft.created_at)
            | Q(created_at=draft.created_at, id__gt=draft.id),
            association_id=draft.association_id,
        ).exists(),
        "repair_calls": draft.repair_calls,
        "repaired": draft.repaired,
        "proposal": None
        if proposal is None
        else {
            "id": proposal.id,
            "status": proposal.status,
            "unit_id": proposal.payload.get("unit_id"),
            "parts": _proposal_parts_out(proposal.payload["parts"]),
            "letter_sha256": proposal.payload["letter_sha256"],
        },
    }


@router.get(
    "/owner-emails/{email_id}",
    auth=StaffSessionAuth(),
    response={200: OwnerEmailDetailOut, 404: DetailOut},
)
def get_owner_email(request: StaffRequest, email_id: UUID) -> Status[dict[str, Any]]:
    """One email with its text, whose record its address is on today, its
    reply, what finished it, and what the Owner reply agent made of it:
    its draft with the proposal that waits, or, for an email the agent
    has made nothing of, what stands in the way of a draft today. An
    email of another company and an id that is no email's both answer
    404."""
    email = OwnerEmail.objects.filter(pk=email_id).first()
    if email is None:
        return Status(404, _NOT_FOUND)
    handled = OwnerEmailHandling.objects.filter(email_id=email.id).first()
    reply = OwnerReply.objects.filter(email_id=email.id).first()
    draft = (
        OwnerReplyDraft.objects.filter(email_id=email.id)
        .select_related("proposal")
        .first()
    )
    status = owner_email_status(
        None if handled is None else handled.kind,
        None if draft is None else draft.outcome,
        None if draft is None or draft.proposal is None else draft.proposal.status,
    )
    found = sender.sender_of(email.from_address)
    return Status(
        200,
        {
            **_row(email, status, found),
            "body": email.body,
            "reply": None if reply is None else _reply_out(reply),
            "handling": None
            if handled is None
            else {
                "kind": handled.kind,
                "reason": handled.reason,
                "note": handled.note,
                "by": _staff_label(handled.staff_user_id),
                "at": iso_utc(handled.created_at),
            },
            "draft": None if draft is None else _draft_out(draft),
            # What stands in the way of a draft is said of an email the
            # agent has made nothing of, and of no other.
            "agent_drafts": drafting.why_no_draft(email, found)
            if status == "new"
            else None,
        },
    )


# --- 3. The home's sheet ---------------------------------------------------------


class HomeSheetParams(Schema):
    unit_id: UUID


class HomeFigureOut(Schema):
    name: str
    text: str
    value: str


class HomeSheetOut(Schema):
    unit_id: UUID
    unit_label: str
    # The database's date: the day the figures are of.
    as_of: datetime.date
    figures: list[HomeFigureOut]


class HomeSheetRefusedOut(Schema):
    error_code: Literal["not_the_senders_home", "no_books"]


@router.get(
    "/owner-emails/{email_id}/home-sheet",
    auth=StaffSessionAuth(),
    response={200: HomeSheetOut, 404: DetailOut, 409: HomeSheetRefusedOut},
)
def read_home_sheet(
    request: StaffRequest, email_id: UUID, params: Query[HomeSheetParams]
) -> Status[dict[str, Any]]:
    """The six figures of a home the email's sender owns today, as of the
    database's date. It takes no day. A home the sender does not own today
    and a home whose association has no books answer 409 with the code
    `finalize_owner_reply` would refuse a figure with."""
    email = OwnerEmail.objects.filter(pk=email_id).first()
    if email is None or not Unit.objects.filter(pk=params.unit_id).exists():
        return Status(404, _NOT_FOUND)
    home = sender.sender_of(email.from_address).home(params.unit_id)
    if home is None:
        return Status(409, {"error_code": "not_the_senders_home"})
    as_of = ownership.database_date()
    figures = sheet.home_sheet(home.unit_id, home.owned_since, as_of)
    if figures is None:
        return Status(409, {"error_code": "no_books"})
    return Status(
        200,
        {
            "unit_id": home.unit_id,
            "unit_label": home.label,
            "as_of": as_of,
            "figures": [
                {"name": figure.name, "text": figure.text, "value": figure.value}
                for figure in figures
            ],
        },
    )


# --- 4. The letter ---------------------------------------------------------------


class OwnerReplyLetterIn(CommandPayload):
    """The payload of `finalize_owner_reply` without the email and the
    digest, read by that payload's own classes for a part and a source, so
    that a text is trimmed here as the command trims it."""

    association_id: UUID
    unit_id: UUID | None = None
    parts: ReplyParts


class OwnerReplyLetterOut(Schema):
    letter: str
    # What the page hands back with the command: the SHA-256 of the letter
    # as UTF-8.
    letter_sha256: str
    # The day the letter's figures are of.
    as_of: datetime.date


class OwnerReplyRefusedOut(Schema):
    # The code `finalize_owner_reply` would refuse with, and its detail.
    error_code: str
    detail: str


@router.post(
    "/owner-emails/{email_id}/letter",
    auth=StaffSessionAuth(),
    response={200: OwnerReplyLetterOut, 404: DetailOut, 409: OwnerReplyRefusedOut},
)
def read_reply_letter(
    request: StaffRequest, email_id: UUID, body: OwnerReplyLetterIn
) -> Status[dict[str, Any]]:
    """The letter `finalize_owner_reply` would make of these parts, by the
    same function, or the code and the detail the command would refuse
    with. It is a reading that is sent as a POST because its parts do not
    fit an address: it writes nothing and stores no key."""
    email = OwnerEmail.objects.filter(pk=email_id).first()
    if (
        email is None
        or not Association.objects.filter(pk=body.association_id).exists()
        or (
            body.unit_id is not None
            and not Unit.objects.filter(pk=body.unit_id).exists()
        )
    ):
        return Status(404, _NOT_FOUND)
    drafted = rules.reply_draft(email, body.association_id, body.unit_id, body.parts)
    if isinstance(drafted, rules.Refusal):
        return Status(409, {"error_code": drafted.code, "detail": drafted.detail})
    return Status(
        200,
        {
            "letter": drafted.letter,
            "letter_sha256": drafted.letter_sha256,
            "as_of": drafted.as_of,
        },
    )
