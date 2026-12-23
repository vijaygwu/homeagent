"""The endpoints of architectural requests
(docs/specs/m2-3-architectural-requests.md, "Endpoints").

Two are the owner's, behind an owner's session: their requests, and sending
one. An owner reads only what their own login sent, and only of homes they
own today, by the database's date. Whose request it is comes from the
session and never from the body. An owner's answer holds no staff member's
name, no day to decide by, nothing of what the agent read for it, and
nothing of a record that no longer stands but the day it was shown on.
Every answer is marked not to be stored.

Two are the staff's, behind a staff session: the list and one request. They
read, and write no row and no audit entry. A person records what was
decided by the commands. One request comes with what the Architectural
request agent found for it in the documents
(docs/specs/m4-8-architectural-request-agent.md): quotations and codes, and
nothing of what to decide.

The text of a request, of a decision and of a quotation is data: sent as it
is stored, for a page to show as text.
"""

import base64
import binascii
import datetime
import json
from collections.abc import Iterable
from typing import Annotated, Any, Literal
from uuid import UUID

from django.db.models import (
    JSONField,
    OuterRef,
    Q,
    QuerySet,
    Subquery,
    UUIDField,
)
from django.db.models.fields.json import KeyTextTransform
from django.db.models.functions import Cast, JSONObject
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from ninja import Field, Query, Router, Schema, Status
from ninja.decorators import decorate_view
from ninja.errors import ValidationError
from pydantic import AfterValidator, ConfigDict, StringConstraints

from accounts.auth import StaffRequest, StaffSessionAuth
from agents import papers
from agents.silence_held import held_meaning
from architectural import due
from architectural.commands import no_nul
from architectural.models import (
    BY_HAND,
    MAX_REQUEST_LENGTH,
    NOT_DECIDED,
    ArchitecturalDecideBy,
    ArchitecturalDecision,
    ArchitecturalReading,
    ArchitecturalRequest,
    AskedThing,
    ByHandThing,
    DecidedBy,
    Kind,
    NamedThing,
    Outcome,
    ReadingOutcome,
    SilenceMeans,
    UpkeepWho,
)
from architectural.reading_at_once import read_at_once
from architectural.status import (
    MAY_BE_FOLLOWED,
    Records,
    RequestStatus,
    records_of,
    request_status,
    requests_with_status,
)
from architectural.submitting import submit

# A staff member's label is read through this module at the time a reading
# is asked (name rule 2).
from audit import api as audit_api
from audit.api import iso_utc
from documents.api import CitedSection
from documents.models import DocumentSection
from ledger.api import AssociationRef, DetailOut

# What an owner owns today is reached on its module when it is asked.
from portal import ownership
from portal.auth import PortalRequest, PortalSessionAuth
from portal.models import PortalUser
from tenancy.api import PageParams

router = Router()

_NOT_FOUND = {"detail": "not found"}
# How much of a request's text a row of the staff's list holds.
TEXT_START_LENGTH = 200
# How many other requests of its home an open request shows.
MAX_OTHERS = 20

Sections = dict[tuple[UUID, str], CitedSection]


# --- What both sides show ------------------------------------------------------------


class ArchitecturalUnitOut(Schema):
    id: UUID
    label: str
    street: str


class ArchitecturalSectionOut(Schema):
    """The section a decision rests on, as the documents hold it now."""

    title: str
    section_number: str
    heading: str
    section_text: str
    # Whether an amendment now stands in its place.
    replaced: bool


def _unit_out(request: ArchitecturalRequest) -> dict[str, Any]:
    return {
        "id": request.unit_id,
        "label": request.unit.label,
        "street": request.unit.street,
    }


def _association_out(request: ArchitecturalRequest) -> dict[str, Any]:
    return {"id": request.association_id, "name": request.association.name}


def _sections_of(
    decisions: Iterable[ArchitecturalDecision],
    quoted: Iterable[tuple[UUID, str]] = (),
) -> Sections:
    """The sections these decisions rest on, and those a reading quotes."""
    return papers.sections(
        [
            *(
                (row.document_id, row.section_number)
                for row in decisions
                if row.document_id is not None and row.section_number is not None
            ),
            *quoted,
        ]
    )


def _section_out(
    decision: ArchitecturalDecision, sections: Sections
) -> dict[str, Any] | None:
    if decision.document_id is None or decision.section_number is None:
        return None
    # The command found it, and no document is changed or deleted.
    section = sections[(decision.document_id, decision.section_number)]
    return {
        "title": section.title,
        "section_number": section.number,
        "heading": section.heading,
        "section_text": section.body,
        "replaced": section.replaced,
    }


def _day_of(row: ArchitecturalDecision) -> datetime.date:
    """The day a record was made, by UTC."""
    return row.created_at.astimezone(datetime.UTC).date()


def _followed_by(requests: Iterable[UUID]) -> dict[UUID, ArchitecturalRequest]:
    """The later request that follows each of these, by the earlier one's
    id, with one statement."""
    return {
        row.follows_id: row
        for row in ArchitecturalRequest.objects.filter(follows_id__in=list(requests))
        if row.follows_id is not None
    }


# --- A page at a time ----------------------------------------------------------------


def _encode(*values: str | None) -> str:
    """The unpadded base64url of the compact JSON array of these."""
    raw = json.dumps(values, separators=(",", ":"))
    return base64.urlsafe_b64encode(raw.encode()).rstrip(b"=").decode()


def _decode(cursor: str, length: int) -> list[str | None]:
    """Reverse `_encode`. Raises ValueError for anything it did not make of
    that many values."""
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        values = json.loads(base64.b64decode(padded, altchars=b"-_", validate=True))
    except (binascii.Error, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("cursor does not decode") from exc
    if (
        not isinstance(values, list)
        or len(values) != length
        or not all(value is None or isinstance(value, str) for value in values)
        or values[-1] is None
    ):
        raise ValueError("cursor is not one of this list")
    return values


def _bad_cursor(exc: ValueError) -> ValidationError:
    return ValidationError(
        [{"type": "value_error", "loc": ["query", "cursor"], "msg": str(exc)}]
    )


def _page_by_id(
    rows: QuerySet[ArchitecturalRequest], cursor: str | None, limit: int
) -> tuple[list[ArchitecturalRequest], str | None]:
    """One page of these requests, newest first, and the cursor for the
    next, or None when this is the last."""
    if cursor:
        try:
            (last,) = _decode(cursor, 1)
            rows = rows.filter(id__lt=UUID(str(last)))
        except ValueError as exc:
            raise _bad_cursor(exc) from exc
    # One row more than asked for: its presence means another page exists.
    fetched = list(rows.order_by("-id")[: limit + 1])
    page = fetched[:limit]
    return page, _encode(str(page[-1].id)) if len(fetched) > limit else None


def _page_by_day(
    rows: QuerySet[Any], cursor: str | None, limit: int
) -> tuple[list[ArchitecturalRequest], str | None]:
    """The same for the requests that wait: the first due first, then those
    with no day, oldest first. The cursor holds the last row's day and its
    id, so that a page that ends among several of one day goes on there."""
    if cursor:
        try:
            day_text, last = _decode(cursor, 2)
            row_id = UUID(str(last))
            day = None if day_text is None else datetime.date.fromisoformat(day_text)
        except ValueError as exc:
            raise _bad_cursor(exc) from exc
        if day is None:
            rows = rows.filter(decide_by__isnull=True, id__gt=row_id)
        else:
            rows = rows.filter(
                Q(decide_by__gt=day)
                | Q(decide_by=day, id__gt=row_id)
                | Q(decide_by__isnull=True)
            )
    fetched = list(rows.order_by(*due.FIRST_DUE_FIRST)[: limit + 1])
    page = fetched[:limit]
    if len(fetched) <= limit:
        return page, None
    day = _decide_by(page[-1])
    return page, _encode(None if day is None else day.isoformat(), str(page[-1].id))


# --- For the owner -------------------------------------------------------------------


class SubmitArchitecturalIn(Schema):
    model_config = ConfigDict(extra="forbid")

    # Made by the page for one press. The same press sent twice sends one.
    press_id: UUID
    unit_id: UUID
    kind: Kind
    text: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=1, max_length=MAX_REQUEST_LENGTH
        ),
        AfterValidator(no_nul),
    ]
    # The owner's earlier request that this one sends again, or null.
    follows_id: UUID | None


class PortalArchitecturalDecisionOut(Schema):
    """The record that stands, as the owner reads it."""

    # Who decided and on which day, for an approval and a denial.
    decided_by: DecidedBy | None
    decided_on: datetime.date | None
    # The day it was recorded, by UTC.
    recorded_on: datetime.date
    # The conditions, the reason or what is needed. Null for an approval.
    text: str | None
    section: ArchitecturalSectionOut | None


class PortalArchitecturalOut(Schema):
    """One of the owner's own requests, as their page shows it."""

    id: UUID
    unit: ArchitecturalUnitOut
    association: AssociationRef
    kind: Kind
    text: str
    sent_on: datetime.date
    state: RequestStatus
    # The day of the request it follows, and of the one that follows it.
    follows_sent_on: datetime.date | None
    sent_again_on: datetime.date | None
    may_send_again: bool
    # The day the owner was shown what this record corrects, or null where
    # it corrects nothing the owner was shown as decided.
    corrects_shown_on: datetime.date | None
    # Null while the request waits.
    decision: PortalArchitecturalDecisionOut | None


class PortalArchitecturalPage(Schema):
    items: list[PortalArchitecturalOut]
    next_cursor: str | None


class PortalArchitecturalRefusedOut(Schema):
    # `login_disabled`, `cannot_be_followed`, `already_followed`,
    # `too_many_today`, or `key_reuse_mismatch` where the page sent another
    # request under a press it had used.
    error: str


def _own_requests(login: PortalUser) -> QuerySet[ArchitecturalRequest]:
    """The one rule of what an owner reads: what this login sent, of the
    homes its person owns today."""
    return ArchitecturalRequest.objects.filter(
        portal_user_id=login.id,
        unit_id__in=list(ownership.units_owned_today(login.person_id)),
    ).select_related("unit", "association", "follows")


def _corrects_shown_on(records: Records) -> datetime.date | None:
    """The day the owner was first shown the decision the standing record
    took the place of. A record that followed `not_decided` corrects
    nothing: the request was waiting."""
    replaced = records.replaced
    if replaced is None or replaced.outcome == NOT_DECIDED:
        return None
    return _day_of(replaced)


def _portal_out(requests: list[ArchitecturalRequest]) -> list[dict[str, Any]]:
    records = records_of(request.id for request in requests)
    later = _followed_by(request.id for request in requests)
    sections = _sections_of(
        found.standing for found in records.values() if found.standing is not None
    )
    items = []
    for request in requests:
        found = records[request.id]
        state = request_status(found)
        again = later.get(request.id)
        standing = found.standing
        items.append(
            {
                "id": request.id,
                "unit": _unit_out(request),
                "association": _association_out(request),
                "kind": request.kind,
                "text": request.text,
                "sent_on": request.sent_on,
                "state": state,
                "follows_sent_on": None
                if request.follows is None
                else request.follows.sent_on,
                "sent_again_on": None if again is None else again.sent_on,
                "may_send_again": state in MAY_BE_FOLLOWED and again is None,
                "corrects_shown_on": _corrects_shown_on(found),
                "decision": None
                if standing is None or state == "waiting"
                else {
                    "decided_by": standing.decided_by,
                    "decided_on": standing.decided_on,
                    "recorded_on": _day_of(standing),
                    "text": standing.text,
                    "section": _section_out(standing, sections),
                },
            }
        )
    return items


@router.get(
    "/portal/architectural-requests",
    auth=PortalSessionAuth(),
    response=PortalArchitecturalPage,
)
@decorate_view(never_cache)
def list_own_architectural_requests(
    request: PortalRequest, params: Query[PageParams]
) -> dict[str, Any]:
    """The signed-in owner's own requests, newest first, a page at a
    time."""
    page, next_cursor = _page_by_id(
        _own_requests(request.auth), params.cursor, params.limit
    )
    return {"items": _portal_out(page), "next_cursor": next_cursor}


@router.post(
    "/portal/architectural-requests",
    auth=PortalSessionAuth(),
    response={
        200: PortalArchitecturalOut,
        404: DetailOut,
        409: PortalArchitecturalRefusedOut,
        500: DetailOut,
    },
)
@decorate_view(csrf_protect, never_cache)
def send_architectural_request(
    request: PortalRequest, body: SubmitArchitecturalIn
) -> Status[dict[str, Any]]:
    """Send a request about a home the owner owns today. A home that is not
    theirs answers 404, whether or not it exists, and an earlier request
    that is not theirs cannot be followed, whether or not it exists."""
    login = request.auth
    outcome = submit(
        login, body.model_dump(mode="json", exclude={"press_id"}), body.press_id
    )
    if outcome.error_code == "not_found" and body.unit_id in (
        ownership.units_owned_today(login.person_id)
    ):
        # The home is theirs, so what was not found is the earlier request.
        return Status(409, {"error": "cannot_be_followed"})
    if outcome.error_code in ("not_found", "not_the_askers_home"):
        return Status(404, _NOT_FOUND)
    if outcome.outcome == "rejected_invalid":
        return Status(409, {"error": str(outcome.error_code)})
    if outcome.outcome != "executed" or outcome.result is None:
        return Status(500, {"detail": "internal error"})
    # The stand-in reads it at once, where the setting says so. Whatever
    # becomes of that, the request is stored, and the owner is told nothing
    # of it.
    read_at_once(login.company_id, UUID(outcome.result["request_id"]))
    # Read as the list reads it. A press sent again after the home was sold
    # is answered from what was stored, and its request is not the owner's
    # to read any more.
    sent = list(_own_requests(login).filter(pk=outcome.result["request_id"]))
    if not sent:
        return Status(404, _NOT_FOUND)
    return Status(200, _portal_out(sent)[0])


# --- For staff ----------------------------------------------------------------------


class ArchitecturalListParams(Schema):
    # `waiting` is the requests that are not finished. None is every one.
    status: RequestStatus | None = None
    association_id: UUID | None = None
    cursor: str | None = None
    limit: int = Field(50, ge=1, le=200)


class ArchitecturalPersonOut(Schema):
    id: UUID
    full_name: str


class ArchitecturalOut(Schema):
    id: UUID
    # The owner whose login sent it.
    person: ArchitecturalPersonOut
    unit: ArchitecturalUnitOut
    association: AssociationRef
    kind: Kind
    # The first 200 characters of the owner's text.
    text_start: str
    sent_on: datetime.date
    # ISO 8601 in UTC with six microsecond digits.
    sent_at: str
    status: RequestStatus
    # The day a person recorded last for it, or null.
    decide_by: datetime.date | None
    # Whether the request waits and its documents say that one nobody answers
    # in time counts as approved, after the checks of what was read. True of a
    # confirmed meaning alone.
    silence_approves: bool
    # The same where the meaning is unconfirmed: a person reads the sentence.
    silence_may_approve: bool


class ArchitecturalPage(Schema):
    items: list[ArchitecturalOut]
    next_cursor: str | None


class ArchitecturalLinkOut(Schema):
    """An earlier or a later request, as a line that links to it says it."""

    id: UUID
    sent_on: datetime.date
    status: RequestStatus


class ArchitecturalOtherOut(ArchitecturalLinkOut):
    kind: Kind


class ArchitecturalDecideByOut(Schema):
    day: datetime.date
    # The label of the person who recorded it.
    by: str
    at: str


class ArchitecturalRecordOut(Schema):
    """One record of a request: the one that stands, or an earlier one."""

    id: UUID
    replaces_id: UUID | None
    outcome: Outcome
    decided_by: DecidedBy | None
    decided_on: datetime.date | None
    text: str | None
    section: ArchitecturalSectionOut | None
    # The label of the person who recorded it.
    by: str
    at: str


class ArchitecturalSourceOut(Schema):
    """Where a part of a reading is from, and what it quotes."""

    document_id: UUID
    title: str
    section_number: str
    heading: str
    quotation: str
    # Whether an amendment now stands in the section's place.
    replaced: bool


class ArchitecturalLimitOut(Schema):
    source: ArchitecturalSourceOut
    # Null where the sentence stands and no day was worked out from it.
    days: int | None


class ArchitecturalSilenceOut(Schema):
    source: ArchitecturalSourceOut
    means: SilenceMeans
    # Whether the strict rule cannot tell what the sentence says, though its
    # words bear the meaning. A person then reads it.
    unconfirmed: bool


class ArchitecturalAskedOut(Schema):
    source: ArchitecturalSourceOut
    # What the rules ask for, each thing under the first section alone.
    things: list[AskedThing]


class ArchitecturalUpkeepOut(Schema):
    source: ArchitecturalSourceOut
    who: UpkeepWho


class ArchitecturalProposedDayOut(Schema):
    """The day the agent proposed, whatever became of it."""

    # The proposal's id, which approve_proposal and reject_proposal take.
    id: UUID
    status: Literal["pending", "approved", "rejected"]
    day: datetime.date
    # The day before the stored day the request was sent: the earliest day it
    # can have been sent, and the one the days are counted from.
    counted_from: datetime.date


class ArchitecturalReadingOut(Schema):
    """What the agent found for a request in its association's documents. For
    one that needs a person every part is null, empty or false, and why is
    said on the run's own page."""

    outcome: ReadingOutcome
    limit: ArchitecturalLimitOut | None
    silence: ArchitecturalSilenceOut | None
    asked: list[ArchitecturalAskedOut]
    # Whether the request itself was read for what it names. Where it was
    # not, nothing is called missing.
    given_read: bool
    missing: list[NamedThing]
    # What the rules ask for that a person looks for by hand.
    by_hand: list[ByHandThing]
    upkeep: ArchitecturalUpkeepOut | None
    # Null where no day was worked out, or a person had recorded one.
    proposal: ArchitecturalProposedDayOut | None


class ArchitecturalDetailOut(ArchitecturalOut):
    text: str
    # Whether the owner owns the home today. One who no longer does reads
    # neither the request nor a decision.
    owner_still_owns: bool
    follows: ArchitecturalLinkOut | None
    followed_by: ArchitecturalLinkOut | None
    # Up to twenty other requests of the same home, newest first, whichever
    # owner sent them.
    others: list[ArchitecturalOtherOut]
    decide_by_record: ArchitecturalDecideByOut | None
    # What a decision names as `replaces_id`: the record that stands, also
    # where it says that nothing was decided, or null.
    standing_id: UUID | None
    # The record that stands first, then each one it took the place of.
    records: list[ArchitecturalRecordOut]
    # Whether something stands and the owner has not sent it again.
    may_correct: bool
    # The company, as the owner's page names it.
    company_name: str
    # Null where nothing was read for it.
    reading: ArchitecturalReadingOut | None


def _with_names() -> QuerySet[ArchitecturalRequest]:
    """The company's requests, each with its association, its home, its
    owner, the day that stands for it and what its documents say of a
    request nobody answers, with the sentence and the section that say it, in
    one statement."""
    source = OuterRef("silence_source")
    body = DocumentSection.objects.filter(
        document_id=Cast(KeyTextTransform("document_id", source), UUIDField()),
        number=KeyTextTransform("section_number", source),
    ).values("body")[:1]
    return ArchitecturalRequest.objects.select_related(
        "association", "unit", "portal_user__person"
    ).annotate(
        decide_by=due.standing_day(),
        silence_read=Subquery(
            ArchitecturalReading.objects.filter(
                request_id=OuterRef("pk"), silence_means__isnull=False
            ).values(
                read=JSONObject(
                    means="silence_means",
                    quotation=KeyTextTransform("quotation", "silence_source"),
                    body=Subquery(body),
                )
            )[:1],
            output_field=JSONField(),
        ),
    )


def _decide_by(request: ArchitecturalRequest) -> datetime.date | None:
    """The day `_with_names` read beside a request."""
    day: datetime.date | None = request.decide_by  # type: ignore[attr-defined]
    return day


def _silence_approves(request: ArchitecturalRequest) -> tuple[bool, bool]:
    """Whether silence counts as an approval by what `_with_names` read
    beside a request, and whether it may, where that is unconfirmed. One of
    the two at most."""
    read: dict[str, str] | None = request.silence_read  # type: ignore[attr-defined]
    if read is None or read["means"] != "approved":
        return False, False
    held = held_meaning("approved", read["quotation"], read["body"])
    return held == ("approved", False), held == ("approved", True)


def _row(request: ArchitecturalRequest, records: Records) -> dict[str, Any]:
    person = request.portal_user.person
    status = request_status(records)
    approves, may_approve = _silence_approves(request)
    return {
        "id": request.id,
        "person": {"id": person.id, "full_name": person.full_name},
        "unit": _unit_out(request),
        "association": _association_out(request),
        "kind": request.kind,
        "text_start": request.text[:TEXT_START_LENGTH],
        "sent_on": request.sent_on,
        "sent_at": iso_utc(request.created_at),
        "status": status,
        "decide_by": _decide_by(request),
        "silence_approves": status == "waiting" and approves,
        "silence_may_approve": status == "waiting" and may_approve,
    }


@router.get(
    "/architectural-requests", auth=StaffSessionAuth(), response=ArchitecturalPage
)
def list_architectural_requests(
    request: StaffRequest, params: Query[ArchitecturalListParams]
) -> dict[str, Any]:
    """The company's architectural requests, one page at a time: those that
    wait by the day to decide by, those of another status or all of them
    newest first, and of one association where one is given. Two statements
    for a page of any size: the page, and what was recorded of its
    requests."""
    requests = _with_names()
    if params.status is not None:
        requests = requests.filter(requests_with_status(params.status))
    if params.association_id is not None:
        requests = requests.filter(association_id=params.association_id)
    paged = _page_by_day if params.status == "waiting" else _page_by_id
    page, next_cursor = paged(requests, params.cursor, params.limit)
    records = records_of(row.id for row in page)
    return {
        "items": [_row(row, records[row.id]) for row in page],
        "next_cursor": next_cursor,
    }


def _link_out(
    request: ArchitecturalRequest | None, records: dict[UUID, Records]
) -> dict[str, Any] | None:
    if request is None:
        return None
    return {
        "id": request.id,
        "sent_on": request.sent_on,
        "status": request_status(records[request.id]),
    }


def _decide_by_out(
    row: ArchitecturalDecideBy | None, labels: dict[UUID, str]
) -> dict[str, Any] | None:
    if row is None:
        return None
    return {
        "day": row.day,
        "by": labels[row.staff_user_id],
        "at": iso_utc(row.created_at),
    }


def _record_out(
    row: ArchitecturalDecision, sections: Sections, labels: dict[UUID, str]
) -> dict[str, Any]:
    return {
        "id": row.id,
        "replaces_id": row.replaces_id,
        "outcome": row.outcome,
        "decided_by": row.decided_by,
        "decided_on": row.decided_on,
        "text": row.text,
        "section": _section_out(row, sections),
        "by": labels[row.staff_user_id],
        "at": iso_utc(row.created_at),
    }


def _place(source: dict[str, Any]) -> tuple[UUID, str]:
    """The document and the section a stored source names."""
    return UUID(source["document_id"]), source["section_number"]


def _quoted(reading: ArchitecturalReading | None) -> list[tuple[UUID, str]]:
    """Every section a reading quotes."""
    if reading is None:
        return []
    sources = [
        reading.limit_source,
        reading.silence_source,
        *(entry["source"] for entry in reading.asked),
        reading.upkeep_source,
    ]
    return [_place(source) for source in sources if source is not None]


def _source_out(source: dict[str, Any], sections: Sections) -> dict[str, Any]:
    document_id, number = _place(source)
    # The log held it to the document, and no document is changed or deleted.
    section = sections[(document_id, number)]
    return {
        "document_id": document_id,
        "title": section.title,
        "section_number": section.number,
        "heading": section.heading,
        "quotation": source["quotation"],
        "replaced": section.replaced,
    }


def _silence_out(
    source: dict[str, Any], means: str | None, sections: Sections
) -> dict[str, Any]:
    """What silence means, held again to its sentence and its section, and
    whether the strict rule could tell."""
    body = sections[_place(source)].body
    held = held_meaning(means or "other", source["quotation"], body)
    return {
        "source": _source_out(source, sections),
        "means": held.means,
        "unconfirmed": held.unconfirmed,
    }


def _reading_out(
    reading: ArchitecturalReading | None, sent_on: datetime.date, sections: Sections
) -> dict[str, Any] | None:
    if reading is None:
        return None
    limit, silence, upkeep = (
        reading.limit_source,
        reading.silence_source,
        reading.upkeep_source,
    )
    asked = {thing for entry in reading.asked for thing in entry["things"]}
    proposal = reading.proposal
    return {
        "outcome": reading.outcome,
        "limit": None
        if limit is None
        else {"source": _source_out(limit, sections), "days": reading.limit_days},
        "silence": None
        if silence is None
        else _silence_out(silence, reading.silence_means, sections),
        "asked": [
            {
                "source": _source_out(entry["source"], sections),
                "things": entry["things"],
            }
            for entry in reading.asked
        ],
        "given_read": reading.given_read,
        "missing": reading.missing,
        "by_hand": [thing for thing in BY_HAND if thing in asked],
        "upkeep": None
        if upkeep is None
        else {"source": _source_out(upkeep, sections), "who": reading.upkeep_who},
        "proposal": None
        if proposal is None
        else {
            "id": proposal.id,
            "status": proposal.status,
            "day": reading.day,
            "counted_from": sent_on - datetime.timedelta(days=1),
        },
    }


@router.get(
    "/architectural-requests/{request_id}",
    auth=StaffSessionAuth(),
    response={200: ArchitecturalDetailOut, 404: DetailOut},
)
def architectural_request(
    request: StaffRequest, request_id: UUID
) -> Status[dict[str, Any]]:
    """One request: what the owner wrote, the requests linked to it, the
    others of its home, the day to decide by, everything recorded of it, and
    what the agent found for it in the documents. The reading and its
    proposal are one statement more, and its sections are read in the
    statements the decisions' are."""
    found = (
        _with_names().select_related("company", "follows").filter(pk=request_id).first()
    )
    if found is None:
        return Status(404, _NOT_FOUND)
    later = _followed_by([found.id]).get(found.id)
    others = list(
        ArchitecturalRequest.objects.filter(unit_id=found.unit_id)
        .exclude(pk=found.id)
        .order_by("-id")[:MAX_OTHERS]
    )
    linked = [row for row in (found, found.follows, later, *others) if row is not None]
    records = records_of(row.id for row in linked)
    own = records[found.id]
    day = due.row_of(found.id)
    labels = audit_api.staff_labels(
        row.staff_user_id for row in (*own.line, day) if row is not None
    )
    reading = (
        ArchitecturalReading.objects.select_related("proposal")
        .filter(request_id=found.id)
        .first()
    )
    sections = _sections_of(own.line, _quoted(reading))
    owned = ownership.units_owned_today(found.portal_user.person_id)
    return Status(
        200,
        {
            **_row(found, own),
            "text": found.text,
            "owner_still_owns": found.unit_id in owned,
            "follows": _link_out(found.follows, records),
            "followed_by": _link_out(later, records),
            "others": [
                {**(_link_out(row, records) or {}), "kind": row.kind} for row in others
            ],
            "decide_by_record": _decide_by_out(day, labels),
            "standing_id": None if own.standing is None else own.standing.id,
            "records": [_record_out(row, sections, labels) for row in own.line],
            "may_correct": own.standing is not None and later is None,
            "company_name": found.company.name,
            "reading": _reading_out(reading, found.sent_on, sections),
        },
    )
