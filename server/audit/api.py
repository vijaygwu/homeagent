"""GET /api/audit, and the newest-first paging it shares with the proposals list.

An entry names the thing its command touched
(docs/specs/u5-rows-that-name-the-thing.md): `thing`, by the one rule of
`audit/things.py`, from the entry's payload and from the result whose
`audit_id` is the entry's. And GET /api/audit/commands gives the commands
the company's log holds, for the filter of the log's page.

The log is also read by actor and by day
(docs/specs/n1-names-and-records.md): four parameters more of the list,
each one more condition of the statement that reads the entries, and
GET /api/audit/actors, the actors the company's log holds, for the filter
of the log's page. An entry of a staff member holds the person's email
address beside the label, `actor_email`, so that the log never rests on a
name.

Every entry is listed. While the answer of the invoice agent that an entry
belongs to waits for a person's blind check, by the one rule of
`agents/checks.py`, the entry is sent without its payload, its association
and its thing, and says so: `withheld`
(docs/specs/a1-agent-track-record.md). What is stored is whole.
"""

import base64
import binascii
import datetime
import json
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Any, Literal, Protocol
from uuid import UUID

from django.db import models
from django.db.models import Q, QuerySet
from ninja import Field, Query, Router, Schema
from ninja.errors import ValidationError

from accounts.auth import StaffRequest, StaffSessionAuth
from accounts.models import StaffUser
from actions.models import Agent, CommandResult
from actions.registry import IsoDate
from agents import checks
from audit.models import AuditEntry
from audit.things import Call, ThingOut, things_of
from tenancy.models import Association

router = Router()

_TIMESTAMP = "%Y-%m-%dT%H:%M:%S.%fZ"


def iso_utc(moment: datetime.datetime) -> str:
    """ISO 8601 in UTC with all six microsecond digits, always.

    A serializer that drops zero microseconds, or rounds to milliseconds,
    would make a cursor point just beside its row and skip or repeat rows.
    """
    return moment.astimezone(datetime.UTC).strftime(_TIMESTAMP)


def encode_time_cursor(moment: datetime.datetime, row_id: UUID) -> str:
    """The unpadded base64url of the compact JSON array [timestamp, id]."""
    raw = json.dumps([iso_utc(moment), str(row_id)], separators=(",", ":"))
    return base64.urlsafe_b64encode(raw.encode()).rstrip(b"=").decode()


def decode_time_cursor(cursor: str) -> tuple[datetime.datetime, UUID]:
    """Reverse encode_time_cursor. Raises ValueError for anything it did not make."""
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        value = json.loads(base64.b64decode(padded, altchars=b"-_", validate=True))
    except (binascii.Error, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("cursor does not decode") from exc
    if (
        not isinstance(value, list)
        or len(value) != 2
        or not isinstance(value[0], str)
        or not isinstance(value[1], str)
    ):
        raise ValueError("cursor is not a [timestamp, id] pair")
    moment = datetime.datetime.strptime(value[0], _TIMESTAMP)
    return moment.replace(tzinfo=datetime.UTC), UUID(value[1])


def page_newest_first[M: models.Model](
    rows: QuerySet[M], time_field: str, cursor: str | None, limit: int
) -> tuple[list[M], str | None]:
    """One page of `rows`, newest first by `time_field` then id, and the
    cursor for the next page, or None when this is the last."""
    rows = rows.order_by(f"-{time_field}", "-id")
    if cursor:
        try:
            moment, row_id = decode_time_cursor(cursor)
        except ValueError as exc:
            raise ValidationError(
                [{"type": "value_error", "loc": ["query", "cursor"], "msg": str(exc)}]
            ) from exc
        rows = rows.filter(
            Q(**{f"{time_field}__lt": moment})
            | Q(**{time_field: moment, "id__lt": row_id})
        )
    # One row more than asked for: its presence means another page exists.
    fetched = list(rows[: limit + 1])
    page = fetched[:limit]
    next_cursor = (
        encode_time_cursor(getattr(page[-1], time_field), page[-1].pk)
        if len(fetched) > limit
        else None
    )
    return page, next_cursor


Outcome = Literal[
    "executed",
    "proposed",
    "held_over_cap",
    "blocked_off",
    "denied_permission",
    "rejected_invalid",
    "failed",
]


ActorType = Literal["staff", "agent", "system"]


class AuditListParams(Schema):
    # The entries of that association, but for those that are withheld: one
    # that is shown under it would tell whose it is.
    association_id: UUID | None = None
    command_name: str | None = None
    outcome: Outcome | None = None
    # The entries of actors of that type.
    actor_type: ActorType | None = None
    # With `actor_type` `staff` or `agent`: the entries of that one actor.
    actor_id: UUID | None = None
    # A day of UTC, whatever the reader's zone: the entries at or after
    # its first moment.
    from_day: IsoDate | None = None
    # A day of UTC: the entries at or before its last moment.
    to_day: IsoDate | None = None
    cursor: str | None = None
    limit: int = Field(50, ge=1, le=200)


class AuditEntryOut(Schema):
    id: UUID
    occurred_at: str
    association_id: UUID | None
    association_name: str | None
    actor_type: ActorType
    actor_id: UUID | None
    actor_label: str
    # The email address of the entry's actor where that is a staff member
    # whose row is found, also where the label is that address; null for
    # an agent, for the system and for a staff member whose row is gone.
    # The reading always sends it.
    actor_email: str | None = None
    command_name: str
    payload: Any
    outcome: Outcome
    proposal_id: UUID | None
    error_code: str | None
    error_detail: str | None
    # What the entry's command touched, or null for an entry that names
    # nothing.
    thing: ThingOut | None
    # Whether the entry belongs to a bill the invoice agent read that waits
    # for a person's blind check. Its `payload`, `association_id`,
    # `association_name` and `thing` are then null, whatever is stored, and
    # are sent again once the bill is checked or decided.
    withheld: bool


class AuditPage(Schema):
    items: list[AuditEntryOut]
    next_cursor: str | None


class AuditCommandsOut(Schema):
    # The names of the commands the company's log holds an entry of, each
    # once, in the order of the names.
    items: list[str]


class AuditActorOut(Schema):
    """An actor the company's log holds an entry of, for the filter of the
    log's page. It holds no address: the filter lists a person by the
    label, and each row the choice then shows holds the address."""

    type: ActorType
    # Null for the system.
    id: UUID | None
    # What `actor_labels` gives the actor, as in the log's column: a staff
    # member's label, an agent's name, `system`, and the type for an actor
    # whose row is gone.
    label: str


class AuditActorsOut(Schema):
    # Each actor once: the staff by label in lower case and then by id,
    # then the agents by name in lower case and then by id, then the
    # system where the log holds an entry of it.
    items: list[AuditActorOut]


class HasActor(Protocol):
    """Anything that holds an id of its own and an actor: an audit entry,
    and a line of a journal entry with the actor that posted the entry."""

    @property
    def id(self) -> UUID: ...

    @property
    def actor_type(self) -> str: ...

    @property
    def actor_id(self) -> UUID | None: ...


class ActorOut(Schema):
    """Who did a thing, as a reading sends a person
    (docs/specs/n1-names-and-records.md): the actor's type, its id, and for
    a staff member the label."""

    type: Literal["staff", "agent", "system"]
    # Null for the system.
    id: UUID | None
    # A staff member's label, by `staff_label`. Null for an agent, for the
    # system and for a staff member whose row is gone.
    label: str | None


def staff_label(name: str | None, email: str) -> str:
    """What a staff member is called: the name where one is set, and the
    email where none is. It is the rule: every reading that sends a staff
    member to a page sends this, reached through this module at the time
    the reading is asked, and no page works a label out."""
    return email if name is None else name


def staff_labels(staff_ids: Iterable[UUID]) -> dict[UUID, str]:
    """The label of each of these staff members, by id, with one statement
    for any number of them and none for no id. An id that names no staff
    member of the company has no label."""
    ids = set(staff_ids)
    if not ids:
        return {}
    return {
        staff_id: staff_label(name, email)
        for staff_id, email, name in StaffUser.objects.filter(pk__in=ids).values_list(
            "id", "email", "name"
        )
    }


def actor_emails(entries: Iterable[HasActor]) -> dict[UUID, str]:
    """The email address of each entry's actor, by the entry's id, for the
    entries whose actor is a staff member whose row is found, and for no
    other: an agent's entry, the system's and one of a staff member whose
    row is gone have none. An id is looked up as a staff member's only
    where the entry's type says it is one. One statement for any number of
    entries, and none for entries of no staff member. The Audit log's list
    reads it, so that the log never rests on a name."""
    entries = list(entries)
    staff_ids = {e.actor_id for e in entries if e.actor_type == "staff" and e.actor_id}
    if not staff_ids:
        return {}
    emails: dict[UUID, str] = dict(
        StaffUser.objects.filter(pk__in=staff_ids).values_list("id", "email")
    )
    return {
        entry.id: emails[entry.actor_id]
        for entry in entries
        if entry.actor_type == "staff"
        and entry.actor_id is not None
        and entry.actor_id in emails
    }


def actor_labels(entries: Iterable[HasActor]) -> dict[UUID, str]:
    """What each of these entries calls its actor, by the entry's id: a
    staff member's label, an agent's name, and `system` for the system
    actor. The audit log and the trail of an agent's run both name an actor
    by this, and by nothing else.

    The system has no row to name it; neither has an actor whose row is
    gone, which M0 has no command to cause, and that one is called by its
    type.
    """
    entries = list(entries)
    staff_ids = {e.actor_id for e in entries if e.actor_type == "staff" and e.actor_id}
    agent_ids = {e.actor_id for e in entries if e.actor_type == "agent" and e.actor_id}
    # The staff are read through `staff_labels`: one statement, and none
    # for no staff member.
    names: dict[UUID, str] = dict(staff_labels(staff_ids))
    if agent_ids:
        names.update(Agent.objects.filter(pk__in=agent_ids).values_list("id", "name"))
    return {
        entry.id: names.get(entry.actor_id, entry.actor_type)
        if entry.actor_id
        else "system"
        for entry in entries
    }


@router.get("/audit", auth=StaffSessionAuth(), response=AuditPage)
def list_audit(request: StaffRequest, params: Query[AuditListParams]) -> dict[str, Any]:
    """The company's audit entries, newest first, one page at a time. The
    filters join by "and", and each is one more condition of the one
    statement that reads the entries: an association, a command, an
    outcome, an actor and two days of UTC. The reading reads no clock.
    An entry of a bill that waits for its blind check is listed with its
    details withheld, and by no association."""
    # An id names one actor of a type, so it is asked with the type of a
    # staff member or of an agent: the system has no id.
    if params.actor_id is not None and params.actor_type not in ("staff", "agent"):
        raise ValidationError(
            [
                {
                    "type": "value_error",
                    "loc": ["query", "actor_id"],
                    "msg": "actor_id is asked with actor_type staff or agent",
                }
            ]
        )
    entries = AuditEntry.objects.all()
    if params.association_id is not None:
        entries = entries.filter(
            ~checks.entry_is_covered(), association_id=params.association_id
        )
    if params.command_name is not None:
        entries = entries.filter(command_name=params.command_name)
    if params.outcome is not None:
        entries = entries.filter(outcome=params.outcome)
    if params.actor_type is not None:
        entries = entries.filter(actor_type=params.actor_type)
    if params.actor_id is not None:
        entries = entries.filter(actor_id=params.actor_id)
    # A day is a day of UTC, from its first moment to its last. No day is
    # added to: the last moment is the day itself with a time of day, to
    # the microsecond a stored time has, so the last day of all answers.
    if params.from_day is not None:
        entries = entries.filter(occurred_at__gte=_first_moment(params.from_day))
    if params.to_day is not None:
        entries = entries.filter(occurred_at__lte=_last_moment(params.to_day))
    page, next_cursor = page_newest_first(
        entries, "occurred_at", params.cursor, params.limit
    )

    labels = actor_labels(page)
    # The addresses are read beside the labels and not through them: one
    # statement more for a page, whatever its length.
    emails = actor_emails(page)
    # One statement more for a page, whatever it holds. Nothing is looked up
    # for an entry that is withheld.
    withheld = checks.covered_entries(page)
    shown = [entry for entry in page if entry.id not in withheld]
    association_names = dict(
        Association.objects.filter(
            pk__in={e.association_id for e in shown if e.association_id}
        ).values_list("id", "name")
    )
    things = {
        entry.id: thing.out()
        for entry, thing in zip(shown, things_of(_calls(shown)), strict=True)
        if thing is not None
    }
    items = [
        {
            "id": entry.id,
            "occurred_at": iso_utc(entry.occurred_at),
            "association_id": None if entry.id in withheld else entry.association_id,
            "association_name": association_names.get(entry.association_id)
            if entry.association_id and entry.id not in withheld
            else None,
            "actor_type": entry.actor_type,
            "actor_id": entry.actor_id,
            "actor_label": labels[entry.id],
            "actor_email": emails.get(entry.id),
            "command_name": entry.command_name,
            "payload": None if entry.id in withheld else entry.payload,
            "outcome": entry.outcome,
            "proposal_id": entry.proposal_id,
            "error_code": entry.error_code,
            "error_detail": entry.error_detail,
            "thing": things.get(entry.id),
            "withheld": entry.id in withheld,
        }
        for entry in page
    ]
    return {"items": items, "next_cursor": next_cursor}


def _first_moment(day: datetime.date) -> datetime.datetime:
    """The first moment of a day of UTC."""
    return datetime.datetime.combine(day, datetime.time.min, tzinfo=datetime.UTC)


def _last_moment(day: datetime.date) -> datetime.datetime:
    """The last moment of a day of UTC, 23:59:59.999999. A stored time has
    six digits of microseconds, so nothing lies between this and the next
    day."""
    return datetime.datetime.combine(day, datetime.time.max, tzinfo=datetime.UTC)


def _calls(entries: Sequence[AuditEntry]) -> list[Call]:
    """These entries as calls, each with the result stored for it where
    one is. The results are read with one statement, by the entries' keys.
    A result is an entry's own when its `audit_id` is the entry's id, and
    by no other test: a key has one row, which names the one entry that
    took effect under it, so a call that was refused and sent again under
    the same key reads nothing of the call that was carried out. An entry
    with no key has none: the entry an approval writes for the stored
    command is named from its payload alone."""
    keys = {entry.idempotency_key for entry in entries if entry.idempotency_key}
    results: dict[UUID | None, Any] = (
        dict(
            CommandResult.objects.filter(idempotency_key__in=keys).values_list(
                "audit_id", "result"
            )
        )
        if keys
        else {}
    )
    return [
        Call(
            entry.command_name,
            entry.payload,
            result=results.get(entry.id),
            # An entry that was refused as not valid names nothing: its
            # payload was never accepted, or, for an approval, the stored
            # one no longer was.
            not_valid=entry.outcome == "rejected_invalid"
            and entry.error_code == "validation_error",
        )
        for entry in entries
    ]


@router.get("/audit/commands", auth=StaffSessionAuth(), response=AuditCommandsOut)
def list_audit_commands(request: StaffRequest) -> dict[str, Any]:
    """The commands the company's log holds an entry of, each once, in
    the order of the names, for the filter of the log's page. One
    statement, and one pass over the company's entries: the log has no
    index on the command's name."""
    names = AuditEntry.objects.order_by().values_list("command_name", flat=True)
    return {"items": sorted(names.distinct())}


@dataclass(frozen=True)
class _LoggedActor:
    """An actor the log holds an entry of, as `actor_labels` reads an
    entry. Its own id is its place among the actors read and names no row:
    two actors of different types may hold one `actor_id`."""

    id: UUID
    actor_type: str
    actor_id: UUID | None


# The order of the three types in the log's actors.
_ACTOR_TYPE_ORDER = {"staff": 0, "agent": 1, "system": 2}


def logged_actors() -> list[dict[str, Any]]:
    """Each actor that has an entry in the company's log, once, as the
    log's filter lists them: the staff by label in lower case and then by
    id, then the agents by name in lower case and then by id, then the
    system. A label is what `actor_labels` gives the actor.

    Three statements, whatever the log's length: the distinct pairs of
    `actor_type` and `actor_id` of the company's entries, the staff and
    the agents. The first is one pass over the company's entries: the log
    has no index on the actor. The order is worked out here, after the
    labels are, and no statement sorts by a name."""
    pairs = AuditEntry.objects.order_by().values_list("actor_type", "actor_id")
    actors = [
        _LoggedActor(UUID(int=place), actor_type, actor_id)
        for place, (actor_type, actor_id) in enumerate(pairs.distinct())
    ]
    labels = actor_labels(actors)
    actors.sort(
        key=lambda actor: (
            _ACTOR_TYPE_ORDER[actor.actor_type],
            labels[actor.id].lower(),
            str(actor.actor_id or ""),
        )
    )
    return [
        {"type": actor.actor_type, "id": actor.actor_id, "label": labels[actor.id]}
        for actor in actors
    ]


@router.get("/audit/actors", auth=StaffSessionAuth(), response=AuditActorsOut)
def list_audit_actors(request: StaffRequest) -> dict[str, Any]:
    """The actors the company's log holds an entry of, each once, for the
    filter of the log's page. It reads, and writes no row and no audit
    entry."""
    return {"items": logged_actors()}
