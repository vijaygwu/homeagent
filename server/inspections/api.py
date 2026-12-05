"""The inspections' endpoints (docs/specs/m4-7-1-inspections.md): nine
readings, and the one endpoint that takes a file.

A staff session is needed and every role may read. No reading writes a
row or an audit entry, and none reads a clock. A row of another company
and an unknown id answer 404, and so does a withdrawn photograph: it is in
no reading.

The readings ask the one rule of each thing where it is written: which
rule line stands and what its words are in `standing.py`, a violation's
status and a photograph's state in `status.py`, and what stops a notice
in `rules.py`. A person's label is `audit.api`'s.

The image endpoint is the one place that reads a photograph's bytes for a
page. No list reads `inspection_photograph_image`.

The endpoint that takes a file has no `payload` object in its body, on
purpose: what the action layer keeps of a refused body is its `payload`
object, and with none it keeps `{}`. So no audit entry of a call made
through it holds a character of a file.
"""

import base64
import binascii
import datetime
import hashlib
import json
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Annotated, Any, Literal
from uuid import UUID

from django.conf import settings
from django.db import connection
from django.http import HttpResponse, HttpResponseNotModified
from ninja import Field, Query, Router, Schema, Status
from ninja.errors import ValidationError
from pydantic import ConfigDict, create_model

from accounts.auth import StaffRequest, StaffSessionAuth
from actions.actor import Actor
from actions.api import (
    CommandErrorOut,
    CommandSuccessOut,
    http_status,
    response_body,
)
from actions.execute import execute, record_rejected
from audit import api as audit_api
from documents import api as documents_api
from documents.models import DocumentSection
from inspections import rules, standing
from inspections.bytes_beside import beside
from inspections.commands.add_inspection_photograph import (
    AddInspectionPhotographResult,
)
from inspections.kinds import RULE_KINDS, TRASH_CONTAINERS
from inspections.models import (
    CURED,
    MAX_BYTES,
    READ_FINDINGS,
    READ_NOTHING,
    WITHDRAWN,
    InspectionPhotograph,
    InspectionPhotographImage,
    InspectionRound,
    InspectionRule,
    PhotographLook,
    PhotographReading,
    PhotographReadingRule,
    Violation,
    ViolationClosing,
    ViolationNotice,
)
from inspections.status import (
    CLOSING_COMMAND,
    FINDING_COMMAND,
    NOTICE_COMMAND,
    NOTICED,
    PHOTOGRAPH_HOLDS_A_FINDING_SQL,
    PHOTOGRAPH_STATE_SQL,
    PHOTOGRAPH_STATES,
    PHOTOGRAPH_UNFINISHED_SQL,
    TO_NOTICE,
    VIOLATION_STATUS_JOINS,
    VIOLATION_STATUS_SQL,
    HeldAgainst,
    LineInForce,
    WaitingProposal,
    findings_proposed,
    not_withdrawn_sql,
    photograph_state,
    reading_stands,
    taken_back,
    violation_status,
    waiting_count_sql,
    waiting_on,
    waiting_proposals,
)
from ledger.api import DetailOut
from tenancy.models import Association, Unit

router = Router()

_NOT_FOUND = {"detail": "not found"}

# The command the endpoint that takes a file stands for.
ADD = "add_inspection_photograph"
# A file's bytes in base64 are at most this many characters: 1,500,000
# bytes are 2,000,000 of them, and the whole body is then under what the
# server takes.
MAX_BASE64_LENGTH = MAX_BYTES // 3 * 4

RuleKindOut = Literal[
    "lawn", "trash_containers", "vehicles", "weeds", "mildew", "mailbox"
]
ViolationStatusOut = Literal["to_notice", "noticed", "cured", "withdrawn"]
PhotographStateOut = Literal[
    "finding_proposed", "finding_recorded", "needs_person", "nothing_found", "not_read"
]
CloseReasonOut = Literal["cured", "withdrawn"]
ReadingOutcomeOut = Literal["nothing_found", "proposed", "needs_person"]
ReadingDispositionOut = Literal[
    "read_nothing",
    "read_findings",
    "declined",
    "no_number",
    "wrong_number",
    "invalid_answer",
    "refused",
    "truncated",
    "unparsed",
    "too_large",
    "rejected_picture",
    "blocked",
]
# What a round's list is filtered by: the three states of a photograph
# that is not finished together, one of the five states, or every
# photograph.
UNFINISHED = "unfinished"
ALL = "all"
PhotographFilterOut = Literal[
    "unfinished",
    "needs_person",
    "finding_proposed",
    "not_read",
    "nothing_found",
    "finding_recorded",
    "all",
]


# --- What several readings send ------------------------------------------------


class InspectionHomeOut(Schema):
    id: UUID
    label: str
    street: str


class InspectionDocumentRefOut(Schema):
    id: UUID
    title: str


class InspectionReplacedByOut(Schema):
    document_id: UUID
    title: str


class InspectionSectionOut(Schema):
    number: str
    # The words that stand: the amendment's where one has replaced the
    # cited section.
    heading: str
    body: str
    replaced_by: InspectionReplacedByOut | None


class InspectionRuleOut(Schema):
    """A rule line that stands, with its words as `rule_text` gives them."""

    kind: RuleKindOut
    rule_id: UUID
    in_force: bool
    # 0 for Monday to 6 for Sunday; null but for trash containers.
    pickup_weekday: int | None
    # The document the line cites.
    document: InspectionDocumentRefOut
    section: InspectionSectionOut
    # The label of who recorded the line, and when, in UTC.
    recorded_by: str
    recorded_at: str


class InspectionPictureOut(Schema):
    """What a page needs to show a photograph: its id, its round and the
    day it was walked, and the stored width and height."""

    id: UUID
    round_id: UUID
    walked_on: datetime.date
    width: int
    height: int


@dataclass(frozen=True)
class _Recorded:
    """A row and the actor that recorded it, as `audit.api` names one."""

    id: UUID
    actor_type: str
    actor_id: UUID | None


def _labels(rows: Iterable[_Recorded]) -> dict[UUID, str]:
    """What each row calls the actor that recorded it, by the row's id."""
    return audit_api.actor_labels(rows)


def _words_of(
    rules_by_kind: dict[str, InspectionRule],
) -> dict[str, standing.RuleText]:
    """The words of each of some rule lines as they stand, by kind. The
    documents piece is asked once for each line."""
    return {kind: standing.rule_text(rule) for kind, rule in rules_by_kind.items()}


def _lines_in_force(
    in_force: dict[str, InspectionRule], words: dict[str, standing.RuleText]
) -> dict[str, LineInForce]:
    """The rule lines in force with the digest of their words as they
    stand, by kind, in the order of the kinds, from words that were read
    already: what `reading_stands` holds a reading to. Six at most, one
    for each kind, whatever the photographs."""
    return {
        kind: LineInForce(
            rule=in_force[kind],
            text_sha256=standing.words_sha256(
                words[kind].number, words[kind].heading, words[kind].body
            ),
        )
        for kind in RULE_KINDS
        if kind in in_force
    }


def _rule_out(
    rule: InspectionRule, words: standing.RuleText, label: str
) -> dict[str, Any]:
    return {
        "kind": rule.kind,
        "rule_id": rule.id,
        "in_force": rule.in_force,
        "pickup_weekday": rule.pickup_weekday,
        "document": {"id": words.document_id, "title": words.document_title},
        "section": {
            "number": words.number,
            "heading": words.heading,
            "body": words.body,
            "replaced_by": (
                None
                if words.replaced_by_id is None
                else {
                    "document_id": words.replaced_by_id,
                    "title": words.replaced_by_title,
                }
            ),
        },
        "recorded_by": label,
        "recorded_at": audit_api.iso_utc(rule.created_at),
    }


def _rules_out(
    rules_by_kind: dict[str, InspectionRule],
    words: dict[str, standing.RuleText] | None = None,
) -> list[dict[str, Any]]:
    """Rule lines in the order of the kinds, each with its words and with
    the label of who recorded it. `words` are the lines' words where they
    were read already; left out, they are read here."""
    lines = [rules_by_kind[kind] for kind in RULE_KINDS if kind in rules_by_kind]
    labels = _labels(
        _Recorded(rule.id, rule.recorded_by_type, rule.recorded_by_id) for rule in lines
    )
    if words is None:
        words = _words_of(rules_by_kind)
    return [_rule_out(rule, words[rule.kind], labels[rule.id]) for rule in lines]


def _picture(photograph: InspectionPhotograph) -> dict[str, Any]:
    """A photograph for a page to show. It comes with its round."""
    return {
        "id": photograph.id,
        "round_id": photograph.round_id,
        "walked_on": photograph.round.walked_on,
        "width": photograph.width,
        "height": photograph.height,
    }


def _rows(sql: str, params: Sequence[Any]) -> list[tuple[Any, ...]]:
    with connection.cursor() as cursor:
        cursor.execute(sql, list(params))
        return list(cursor.fetchall())


def _bad_cursor(reason: str) -> ValidationError:
    return ValidationError(
        [{"type": "value_error", "loc": ["query", "cursor"], "msg": reason}]
    )


def _encode(values: list[Any]) -> str:
    """The unpadded base64url of a compact JSON array."""
    raw = json.dumps(values, separators=(",", ":"))
    return base64.urlsafe_b64encode(raw.encode()).rstrip(b"=").decode()


def _decode(cursor: str, length: int) -> list[Any]:
    """Reverse `_encode`. Raises ValueError for anything it did not make."""
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        value = json.loads(base64.b64decode(padded, altchars=b"-_", validate=True))
    except (binascii.Error, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("cursor does not decode") from exc
    if not isinstance(value, list) or len(value) != length:
        raise ValueError(f"cursor is not an array of {length}")
    return value


# --- 1. What the page opens on ---------------------------------------------------


class InspectionRoundOut(Schema):
    id: UUID
    walked_on: datetime.date
    # The photographs of the round, and those of them that hold a finding
    # that was not taken back. Neither counts a withdrawn photograph.
    photographs: int
    with_finding: int


class ViolationCountsOut(Schema):
    to_notice: int
    noticed: int
    closed: int


class InspectionsOut(Schema):
    # Whether this copy takes in a photograph from a person.
    uploads: bool
    # One for each kind that has a line, in the order of the kinds.
    rules: list[InspectionRuleOut]
    # The latest day first.
    rounds: list[InspectionRoundOut]
    violations: ViolationCountsOut


_ROUNDS_SQL = f"""
SELECT r.id, r.walked_on,
       count(p.id) FILTER (WHERE {not_withdrawn_sql("p")}) AS photographs,
       count(p.id) FILTER (
           WHERE {not_withdrawn_sql("p")}{PHOTOGRAPH_HOLDS_A_FINDING_SQL}
       ) AS with_finding
FROM inspection_round r
LEFT JOIN inspection_photograph p ON p.round_id = r.id
WHERE r.association_id = %s
GROUP BY r.id, r.walked_on
ORDER BY r.walked_on DESC
"""

_VIOLATION_COUNTS_SQL = f"""
SELECT count(*) FILTER (WHERE TRUE{VIOLATION_STATUS_SQL[TO_NOTICE]}),
       count(*) FILTER (WHERE TRUE{VIOLATION_STATUS_SQL[NOTICED]}),
       count(*) FILTER (
           WHERE (TRUE{VIOLATION_STATUS_SQL[CURED]})
              OR (TRUE{VIOLATION_STATUS_SQL[WITHDRAWN]})
       )
FROM violation v
{VIOLATION_STATUS_JOINS}
WHERE v.association_id = %s
"""


@router.get(
    "/associations/{association_id}/inspections",
    auth=StaffSessionAuth(),
    response={200: InspectionsOut, 404: DetailOut},
)
def read_inspections(
    request: StaffRequest, association_id: UUID
) -> Status[dict[str, Any]]:
    """What the Inspections page of an association opens on: whether a
    person may add a photograph here, the rule lines that stand, the
    rounds, and how many violations there are of each state."""
    if not Association.objects.filter(pk=association_id).exists():
        return Status(404, _NOT_FOUND)
    to_notice, noticed, closed = _rows(_VIOLATION_COUNTS_SQL, [association_id])[0]
    return Status(
        200,
        {
            "uploads": settings.PHOTOGRAPH_UPLOADS,
            "rules": _rules_out(standing.standing_rules(association_id)),
            "rounds": [
                {
                    "id": round_id,
                    "walked_on": walked_on,
                    "photographs": photographs,
                    "with_finding": with_finding,
                }
                for round_id, walked_on, photographs, with_finding in _rows(
                    _ROUNDS_SQL, [association_id]
                )
            ],
            "violations": {
                "to_notice": to_notice,
                "noticed": noticed,
                "closed": closed,
            },
        },
    )


# --- 2. A round's photographs ----------------------------------------------------


class RoundPhotographsParams(Schema):
    # `unfinished` is the three states of a photograph that is not
    # finished together, which is what the page opens on; one of the five
    # states; or `all`, as with none given.
    state: PhotographFilterOut | None = None
    cursor: str | None = None
    limit: int = Field(50, ge=1, le=200)


class InspectionRoundRefOut(Schema):
    id: UUID
    association_id: UUID
    walked_on: datetime.date


class PhotographCountsOut(Schema):
    all: int
    # One for each of the five states, which add up to `all`.
    finding_proposed: int
    finding_recorded: int
    needs_person: int
    nothing_found: int
    not_read: int


class RoundFindingOut(Schema):
    id: UUID
    kind: RuleKindOut
    observation: str
    violation_id: UUID
    # Whether the finding's violation was closed as withdrawn.
    taken_back: bool


class RoundReadingOut(Schema):
    """What the agent made of a photograph, as a list shows it: how the
    reading ended and, where it handed the photograph to a person, the
    stored reason and the digits it read."""

    disposition: ReadingDispositionOut
    reason: str | None
    number_seen: str | None


class RoundPhotographOut(Schema):
    id: UUID
    unit: InspectionHomeOut
    state: PhotographStateOut
    findings: list[RoundFindingOut]
    # The agent's reading, or null for a photograph it has not read.
    reading: RoundReadingOut | None
    # Whether a person has marked the photograph as looked at.
    looked_at: bool


class NotReadAgainstOut(Schema):
    """A kind in force and how many of a round's photographs have a
    reading that read them, nothing found or proposed, and was not held
    against that kind's rule line and words as they stand."""

    kind: RuleKindOut
    photographs: int


class RoundPhotographsOut(Schema):
    round: InspectionRoundRefOut
    counts: PhotographCountsOut
    # One for each kind in force, in the order of the kinds: the round says
    # so above its list where one is more than none.
    not_read_against: list[NotReadAgainstOut]
    # By the home's label and then the id.
    items: list[RoundPhotographOut]
    next_cursor: str | None


_PHOTOGRAPH_COUNTS_SQL = (
    "SELECT count(*)"
    + "".join(
        f",\n       count(*) FILTER (WHERE TRUE{PHOTOGRAPH_STATE_SQL[state]})"
        for state in PHOTOGRAPH_STATES
    )
    + f"""
FROM inspection_photograph p
WHERE p.round_id = %s AND {not_withdrawn_sql("p")}
"""
)

_FINDINGS_OF_SQL = """
SELECT f.photograph_id, f.id, f.kind, f.observation, f.violation_id,
       closing.reason, f.recorded_by_type, f.recorded_by_id, f.created_at
FROM inspection_finding f
LEFT JOIN violation_closing closing ON closing.violation_id = f.violation_id
WHERE f.photograph_id = ANY(%s)
ORDER BY f.id
"""


@dataclass(frozen=True)
class _Finding:
    """A finding of a photograph, with the reason its violation was closed
    with, or None while it is not closed."""

    photograph_id: UUID
    id: UUID
    kind: str
    observation: str
    violation_id: UUID
    closed_as: str | None
    recorded_by_type: str
    recorded_by_id: UUID | None
    created_at: datetime.datetime

    @property
    def taken_back(self) -> bool:
        return taken_back(self.closed_as)


def _findings_of(photograph_ids: list[UUID]) -> dict[UUID, list[_Finding]]:
    """The findings of some photographs, by photograph, in the order they
    were recorded. One statement for any number of photographs, and none
    for none."""
    found: dict[UUID, list[_Finding]] = {}
    if not photograph_ids:
        return found
    for row in _rows(_FINDINGS_OF_SQL, [photograph_ids]):
        finding = _Finding(*row)
        found.setdefault(finding.photograph_id, []).append(finding)
    return found


def _state(
    findings: list[_Finding],
    proposals_waiting: int,
    reading_outcome: str | None,
    looked_at: bool,
) -> str:
    """A photograph's state, by the one rule: from its findings, how many
    proposals of a finding on it wait, the outcome of its reading, or None
    where it has none, and whether a person has marked it as looked at."""
    return photograph_state(
        proposals_waiting=proposals_waiting,
        findings_that_stand=sum(1 for finding in findings if not finding.taken_back),
        findings_taken_back=sum(1 for finding in findings if finding.taken_back),
        reading_outcome=reading_outcome,
        looked_at=looked_at,
    )


# What a photograph's state is worked out from beside its findings, for a
# statement that reads `inspection_photograph p`: three columns, and the
# two joins they read; and after them what a list shows of a reading.
_STATE_COLUMNS = (
    f"{waiting_count_sql(FINDING_COMMAND, photograph_id='p.id::text')}, "
    "reading.outcome, look.id IS NOT NULL, "
    "reading.disposition, reading.reason, reading.number_seen"
)
_STATE_JOINS = """
LEFT JOIN photograph_reading reading ON reading.photograph_id = p.id
LEFT JOIN photograph_look look ON look.photograph_id = p.id
"""

# The condition of each choice of a round's filter, made of the one rule's
# fragments and of nothing of its own.
_PHOTOGRAPH_FILTER = {
    UNFINISHED: PHOTOGRAPH_UNFINISHED_SQL,
    ALL: "",
    **PHOTOGRAPH_STATE_SQL,
}

# The rule lines the readings of a round were held against: for each
# photograph of the round that is not withdrawn and has a reading that
# read it, nothing found or proposed, the reading's id and its rows of
# `photograph_reading_rule`; a reading with no row is one line of nulls.
# One statement, whatever the photographs.
_HELD_AGAINST_SQL = f"""
SELECT reading.id, held.kind, held.rule_id, held.text_sha256
FROM inspection_photograph p
JOIN photograph_reading reading ON reading.photograph_id = p.id
LEFT JOIN photograph_reading_rule held ON held.reading_id = reading.id
WHERE p.round_id = %s AND {not_withdrawn_sql("p")}
  AND reading.disposition IN ('{READ_NOTHING}', '{READ_FINDINGS}')
"""


def _not_read_against(round_id: UUID, association_id: UUID) -> list[dict[str, Any]]:
    """For each kind in force for a round's association, how many of the
    round's photographs have a reading that read them and was not held
    against that kind's line and words as they stand, by `reading_stands`.
    The lines in force and their digests are worked out once, six at
    most, and the readings' rows are one statement, whatever the
    photographs."""
    lines = standing.rules_in_force(association_id)
    kinds = [kind for kind in RULE_KINDS if kind in lines]
    rows_read = _rows(_HELD_AGAINST_SQL, [round_id])
    if not rows_read:
        # No photograph of the round was read: no line's words are asked.
        return [{"kind": kind, "photographs": 0} for kind in kinds]
    in_force = _lines_in_force(lines, _words_of(lines))
    held: dict[UUID, dict[str, HeldAgainst]] = {}
    for reading_id, kind, rule_id, text_sha256 in rows_read:
        rows = held.setdefault(reading_id, {})
        if kind is not None:
            rows[kind] = HeldAgainst(
                kind=kind, rule_id=rule_id, text_sha256=text_sha256
            )
    return [
        {
            "kind": kind,
            "photographs": sum(
                1 for rows in held.values() if not reading_stands(rows, in_force, kind)
            ),
        }
        for kind in in_force
    ]


@router.get(
    "/inspection-rounds/{round_id}/photographs",
    auth=StaffSessionAuth(),
    response={200: RoundPhotographsOut, 404: DetailOut},
)
def list_round_photographs(
    request: StaffRequest, round_id: UUID, params: Query[RoundPhotographsParams]
) -> Status[dict[str, Any]]:
    """The photographs of one round, a page at a time, with what was found
    on each. No byte of a photograph is read."""
    walked = InspectionRound.objects.filter(pk=round_id).first()
    if walked is None:
        return Status(404, _NOT_FOUND)
    sql_params: list[Any] = [round_id]
    after = ""
    if params.cursor:
        try:
            label, photograph_id = _decode(params.cursor, 2)
            sql_params += [str(label), UUID(str(photograph_id))]
        except ValueError as exc:
            raise _bad_cursor(str(exc)) from exc
        after = " AND (u.label, p.id) > (%s, %s)"
    state = "" if params.state is None else _PHOTOGRAPH_FILTER[params.state]
    rows = _rows(
        f"""
        SELECT p.id, u.id, u.label, u.street, {_STATE_COLUMNS}
        FROM inspection_photograph p
        JOIN unit u ON u.id = p.unit_id
        {_STATE_JOINS}
        WHERE p.round_id = %s AND {not_withdrawn_sql("p")}{state}{after}
        ORDER BY u.label, p.id
        LIMIT %s
        """,
        [*sql_params, params.limit + 1],
    )
    page = rows[: params.limit]
    findings = _findings_of([row[0] for row in page])
    everything, *by_state = _rows(_PHOTOGRAPH_COUNTS_SQL, [round_id])[0]
    return Status(
        200,
        {
            "round": {
                "id": walked.id,
                "association_id": walked.association_id,
                "walked_on": walked.walked_on,
            },
            "counts": {
                "all": everything,
                **dict(zip(PHOTOGRAPH_STATES, by_state, strict=True)),
            },
            "not_read_against": _not_read_against(walked.id, walked.association_id),
            "items": [
                {
                    "id": photograph_id,
                    "unit": {"id": unit_id, "label": label, "street": street},
                    "state": _state(
                        findings.get(photograph_id, []), waiting, outcome, looked_at
                    ),
                    "reading": (
                        None
                        if disposition is None
                        else {
                            "disposition": disposition,
                            "reason": reason,
                            "number_seen": number_seen,
                        }
                    ),
                    "looked_at": looked_at,
                    "findings": [
                        {
                            "id": finding.id,
                            "kind": finding.kind,
                            "observation": finding.observation,
                            "violation_id": finding.violation_id,
                            "taken_back": finding.taken_back,
                        }
                        for finding in findings.get(photograph_id, [])
                    ],
                }
                for (
                    photograph_id,
                    unit_id,
                    label,
                    street,
                    waiting,
                    outcome,
                    looked_at,
                    disposition,
                    reason,
                    number_seen,
                ) in page
            ],
            "next_cursor": (
                _encode([page[-1][2], str(page[-1][0])])
                if len(rows) > params.limit
                else None
            ),
        },
    )


# --- 3. One photograph -----------------------------------------------------------


class PhotographFindingOut(Schema):
    id: UUID
    kind: RuleKindOut
    observation: str
    violation_id: UUID
    taken_back: bool
    recorded_by: str
    recorded_at: str


class PhotographOpenViolationOut(Schema):
    id: UUID
    kind: RuleKindOut
    status: ViolationStatusOut
    first_seen: datetime.date


class ReadingRuleOut(Schema):
    """One kind a reading was held against: the number of the section the
    line it was held against cites, and whether that line and its words
    are the ones that stand and are in force when the reading is read."""

    kind: RuleKindOut
    section_number: str
    stands: bool


class PhotographReadingOut(Schema):
    """What the agent made of a photograph: the agent's record that it
    looked, kept apart from any person's word."""

    disposition: ReadingDispositionOut
    outcome: ReadingOutcomeOut
    # Set exactly where the photograph was handed to a person. Text the
    # system wrote, or the model's own checked reason: shown as text.
    reason: str | None
    # The digits the model read on the home, where it read any.
    number_seen: str | None
    model: str
    # When the reading was recorded, in UTC.
    read_at: str
    # The kinds it was held against, in the order of the kinds.
    rules: list[ReadingRuleOut]
    # The kinds in force now that the reading has no row for: their rule
    # was recorded after this was read.
    recorded_after: list[RuleKindOut]


class ProposedFindingOut(Schema):
    """A proposal of a finding on the photograph that waits, whoever made
    it: what a person approves or rejects beside the picture."""

    proposal_id: UUID
    kind: RuleKindOut
    # The proposer's sentence, stored in the proposal: shown as text.
    observation: str
    proposed_by: str
    proposed_at: str


class RejectedFindingOut(Schema):
    """A proposal of a finding on the photograph that a person rejected."""

    kind: RuleKindOut
    rejected_by: str
    rejected_at: str


class PhotographLookOut(Schema):
    """A person's word that they looked at the photograph."""

    by: str
    at: str
    note: str


class InspectionPhotographOut(Schema):
    id: UUID
    round: InspectionRoundRefOut
    unit: InspectionHomeOut
    width: int
    height: int
    byte_count: int
    # The label of who added it, and when, in UTC.
    added_by: str
    added_at: str
    state: PhotographStateOut
    # The agent's reading, or null for a photograph it has not read.
    reading: PhotographReadingOut | None
    # The proposals of a finding on it that wait, the earliest first.
    proposals: list[ProposedFindingOut]
    # The proposals of a finding on it that were rejected.
    rejected: list[RejectedFindingOut]
    # A person's look, or null.
    look: PhotographLookOut | None
    findings: list[PhotographFindingOut]
    # The kinds whose rule is in force for the association, each with its
    # rule's words, in the order of the kinds.
    rules: list[InspectionRuleOut]
    # The home's violations that are not closed.
    open_violations: list[PhotographOpenViolationOut]
    # Whether nothing keeps the photograph from being withdrawn: it holds
    # no finding, taken back or not, no notice or closing names it, and no
    # proposal that names it waits.
    may_withdraw: bool


def _photograph(photograph_id: UUID) -> InspectionPhotograph | None:
    """A photograph of the company with its round, or None for an unknown
    id and for one that was withdrawn."""
    photograph = (
        InspectionPhotograph.objects.select_related("round")
        .filter(pk=photograph_id)
        .first()
    )
    if photograph is None or rules.is_withdrawn(photograph.id):
        return None
    return photograph


def _open_violations(unit_id: UUID) -> list[dict[str, Any]]:
    """The home's violations that are not closed, in the order of the
    kinds, each with its status and the day it was first seen."""
    place = {kind: number for number, kind in enumerate(RULE_KINDS)}
    rows = _rows(
        f"""
        SELECT v.id, v.kind, latest.id IS NOT NULL,
               (SELECT min(r.walked_on)
                FROM inspection_finding f
                JOIN inspection_photograph p ON p.id = f.photograph_id
                JOIN inspection_round r ON r.id = p.round_id
                WHERE f.violation_id = v.id)
        FROM violation v
        {VIOLATION_STATUS_JOINS}
        WHERE v.unit_id = %s AND closing.id IS NULL
        """,
        [unit_id],
    )
    return [
        {
            "id": violation_id,
            "kind": kind,
            "status": violation_status(None, 1 if noticed else 0),
            "first_seen": first_seen,
        }
        for violation_id, kind, noticed, first_seen in sorted(
            rows, key=lambda row: place[row[1]]
        )
    ]


@router.get(
    "/inspection-photographs/{photograph_id}",
    auth=StaffSessionAuth(),
    response={200: InspectionPhotographOut, 404: DetailOut},
)
def read_photograph(
    request: StaffRequest, photograph_id: UUID
) -> Status[dict[str, Any]]:
    """One photograph: its round, its home, its state, the agent's reading
    with the rule lines it was held against, the proposals of a finding on
    it that wait and those that were rejected, a person's look, its
    findings, the rules in force it can be held to, the home's open
    violations, and whether it may be withdrawn. Its bytes are the image
    endpoint's."""
    photograph = _photograph(photograph_id)
    if photograph is None:
        return Status(404, _NOT_FOUND)
    unit = Unit.objects.get(pk=photograph.unit_id)
    findings = _findings_of([photograph.id]).get(photograph.id, [])
    reading = PhotographReading.objects.filter(photograph_id=photograph.id).first()
    look = PhotographLook.objects.filter(photograph_id=photograph.id).first()
    # Every proposal of a finding the photograph has had, with one
    # statement: those that wait are shown to be decided, and those that
    # were rejected say who rejected them.
    proposed = findings_proposed(photograph.id)
    waiting = [proposal for proposal in proposed if proposal.status == "pending"]
    rejected = [
        proposal
        for proposal in proposed
        if proposal.status == "rejected" and proposal.decided_by_staff_id is not None
    ]
    # The rules in force, each with its words, read once: for the list of
    # rules and for what the reading is held to.
    in_force = standing.rules_in_force(photograph.round.association_id)
    words = _words_of(in_force)
    recorded = [
        _Recorded(photograph.id, photograph.added_by_type, photograph.added_by_id),
        *(
            _Recorded(finding.id, finding.recorded_by_type, finding.recorded_by_id)
            for finding in findings
        ),
        *(_Recorded(proposal.id, "agent", proposal.agent_id) for proposal in waiting),
        *(
            _Recorded(proposal.id, "staff", proposal.decided_by_staff_id)
            for proposal in rejected
        ),
    ]
    if look is not None:
        recorded.append(_Recorded(look.id, "staff", look.staff_user_id))
    labels = _labels(recorded)
    # The one function the command asks too.
    in_use = rules.photograph_in_use(photograph.id)
    return Status(
        200,
        {
            "id": photograph.id,
            "round": {
                "id": photograph.round.id,
                "association_id": photograph.round.association_id,
                "walked_on": photograph.round.walked_on,
            },
            "unit": {"id": unit.id, "label": unit.label, "street": unit.street},
            "width": photograph.width,
            "height": photograph.height,
            "byte_count": photograph.byte_count,
            "added_by": labels[photograph.id],
            "added_at": audit_api.iso_utc(photograph.created_at),
            "state": _state(
                findings,
                len(waiting),
                None if reading is None else reading.outcome,
                look is not None,
            ),
            "reading": (
                None
                if reading is None
                else _reading_out(reading, _lines_in_force(in_force, words))
            ),
            "proposals": [
                {
                    "proposal_id": proposal.id,
                    "kind": proposal.payload.get("kind"),
                    "observation": proposal.payload.get("observation"),
                    "proposed_by": labels[proposal.id],
                    "proposed_at": audit_api.iso_utc(proposal.created_at),
                }
                for proposal in waiting
            ],
            "rejected": [
                {
                    "kind": proposal.payload.get("kind"),
                    "rejected_by": labels[proposal.id],
                    "rejected_at": audit_api.iso_utc(
                        proposal.decided_at or proposal.created_at
                    ),
                }
                for proposal in rejected
            ],
            "look": (
                None
                if look is None
                else {
                    "by": labels[look.id],
                    "at": audit_api.iso_utc(look.created_at),
                    "note": look.note,
                }
            ),
            "findings": [
                {
                    "id": finding.id,
                    "kind": finding.kind,
                    "observation": finding.observation,
                    "violation_id": finding.violation_id,
                    "taken_back": finding.taken_back,
                    "recorded_by": labels[finding.id],
                    "recorded_at": audit_api.iso_utc(finding.created_at),
                }
                for finding in findings
            ],
            "rules": _rules_out(in_force, words),
            "open_violations": _open_violations(photograph.unit_id),
            "may_withdraw": not in_use,
        },
    )


def _reading_out(
    reading: PhotographReading, in_force: dict[str, LineInForce]
) -> dict[str, Any]:
    """A photograph's reading for its pane, with the rule lines it was
    held against and whether each still stands, by `reading_stands`."""
    place = {kind: number for number, kind in enumerate(RULE_KINDS)}
    rows = sorted(
        PhotographReadingRule.objects.filter(reading_id=reading.id).values_list(
            "kind", "rule_id", "text_sha256", "rule__section_number"
        ),
        key=lambda row: place[row[0]],
    )
    held = {
        kind: HeldAgainst(kind=kind, rule_id=rule_id, text_sha256=text_sha256)
        for kind, rule_id, text_sha256, _ in rows
    }
    return {
        "disposition": reading.disposition,
        "outcome": reading.outcome,
        "reason": reading.reason,
        "number_seen": reading.number_seen,
        "model": reading.model,
        "read_at": audit_api.iso_utc(reading.created_at),
        "rules": [
            {
                "kind": kind,
                "section_number": section_number,
                "stands": reading_stands(held, in_force, kind),
            }
            for kind, _, _, section_number in rows
        ],
        "recorded_after": [kind for kind in in_force if kind not in held],
    }


# --- 4. A photograph's bytes -----------------------------------------------------

# What every answer of the image endpoint says of itself. A browser asks
# the server at every showing, so that a withdrawn photograph is gone at
# once; the bytes are shown in place and run nothing; and no other origin
# may use them.
_IMAGE_HEADERS = {
    "Cache-Control": "private, no-cache",
    "Content-Disposition": "inline",
    "Content-Security-Policy": "default-src 'none'; sandbox",
    "Cross-Origin-Resource-Policy": "same-origin",
}


@router.get(
    "/inspection-photographs/{photograph_id}/image",
    auth=StaffSessionAuth(),
    response={404: DetailOut},
)
def read_photograph_image(
    request: StaffRequest, photograph_id: UUID
) -> HttpResponse | Status[dict[str, Any]]:
    """A photograph's bytes, as the type its own bytes gave: the one answer
    of this piece that is not JSON. A request that names the bytes' tag is
    answered 304, with no byte read and no type stated: a browser keeps the
    type the bytes were first answered with."""
    photograph = _photograph(photograph_id)
    if photograph is None:
        return Status(404, _NOT_FOUND)
    tag = f'"{photograph.sha256}"'
    asked = [
        value.strip() for value in request.headers.get("If-None-Match", "").split(",")
    ]
    answer: HttpResponse
    if tag in asked:
        # Django's own answer of this kind takes the type off, where a
        # plain answer with the status 304 would say `text/html`.
        answer = HttpResponseNotModified()
    else:
        content = InspectionPhotographImage.objects.values_list(
            "content", flat=True
        ).get(photograph_id=photograph.id)
        answer = HttpResponse(bytes(content), content_type=photograph.content_type)
        answer["Content-Length"] = str(photograph.byte_count)
    answer["ETag"] = tag
    for name, value in _IMAGE_HEADERS.items():
        answer[name] = value
    return answer


# --- 5 and 6. What the two forms choose from -------------------------------------


class InspectionHomesOut(Schema):
    # By label.
    items: list[InspectionHomeOut]


@router.get(
    "/associations/{association_id}/inspection-homes",
    auth=StaffSessionAuth(),
    response={200: InspectionHomesOut, 404: DetailOut},
)
def list_inspection_homes(
    request: StaffRequest, association_id: UUID
) -> Status[dict[str, Any]]:
    """Every home of an association, by label, for the form that adds a
    photograph."""
    if not Association.objects.filter(pk=association_id).exists():
        return Status(404, _NOT_FOUND)
    return Status(
        200,
        {
            "items": [
                {"id": unit_id, "label": label, "street": street}
                for unit_id, label, street in Unit.objects.filter(
                    association_id=association_id
                )
                .order_by("label", "id")
                .values_list("id", "label", "street")
            ]
        },
    )


class InspectionSectionRefOut(Schema):
    number: str
    heading: str


class InspectionDocumentOut(Schema):
    id: UUID
    title: str
    sections: list[InspectionSectionRefOut]


class InspectionDocumentsOut(Schema):
    items: list[InspectionDocumentOut]


@router.get(
    "/associations/{association_id}/inspection-documents",
    auth=StaffSessionAuth(),
    response={200: InspectionDocumentsOut, 404: DetailOut},
)
def list_inspection_documents(
    request: StaffRequest, association_id: UUID
) -> Status[dict[str, Any]]:
    """Every document of an association with the numbers and the headings
    of its sections, for the form that records a rule line. Which
    documents there are and their order are asked of the documents piece,
    as its own list has them."""
    listed = documents_api.list_documents(request, association_id)
    if listed.status_code != 200:
        return Status(404, _NOT_FOUND)
    sections: dict[UUID, list[dict[str, str]]] = {}
    for document_id, number, heading in (
        DocumentSection.objects.filter(association_id=association_id)
        .order_by("document_id", "position")
        .values_list("document_id", "number", "heading")
    ):
        sections.setdefault(document_id, []).append(
            {"number": number, "heading": heading}
        )
    return Status(
        200,
        {
            "items": [
                {
                    "id": document["id"],
                    "title": document["title"],
                    "sections": sections.get(document["id"], []),
                }
                for document in listed.value["items"]
            ]
        },
    )


# --- 7. An association's violations ----------------------------------------------


class ViolationsParams(Schema):
    status: Literal["open", "to_notice", "noticed", "closed", "all"] = "open"
    cursor: str | None = None
    limit: int = Field(50, ge=1, le=200)


class ViolationNoticeRefOut(Schema):
    number: int
    notice_date: datetime.date
    cure_by: datetime.date


class ViolationClosedOut(Schema):
    reason: CloseReasonOut
    # When the closing was recorded, in UTC.
    at: str


class ViolationItemOut(Schema):
    id: UUID
    unit: InspectionHomeOut
    kind: RuleKindOut
    status: ViolationStatusOut
    # The days of the first and of the last sighting, and how many there
    # are.
    first_seen: datetime.date
    last_seen: datetime.date
    sightings: int
    # The violation's latest notice.
    notice: ViolationNoticeRefOut | None
    closed: ViolationClosedOut | None


class ViolationsOut(Schema):
    items: list[ViolationItemOut]
    next_cursor: str | None


def _any_of(*statuses: str) -> str:
    """The condition that a violation has one of these statuses, made of
    the one rule's fragments and of nothing of its own."""
    return (
        " AND ("
        + " OR ".join(f"(TRUE{VIOLATION_STATUS_SQL[status]})" for status in statuses)
        + ")"
    )


_STATUS_FILTER = {
    "open": _any_of(TO_NOTICE, NOTICED),
    "to_notice": _any_of(TO_NOTICE),
    "noticed": _any_of(NOTICED),
    "closed": _any_of(CURED, WITHDRAWN),
    "all": "",
}

# The violations of an association in the order a page lists them. Those
# that are not closed come first: those with no notice by the day first
# seen, then those with one by the day to put it right by, the earliest
# first, and of two with one day the home's label and then the id decide.
# The closed come after them, the closing recorded last first. `place` is
# 0, 1 or 2 for the three, and `day` the day the first two are ordered by.
_VIOLATIONS_SQL = f"""
SELECT * FROM (
    SELECT v.id, v.kind, u.id AS unit_id, u.label, u.street,
           seen.first_seen, seen.last_seen, seen.sightings,
           latest.number, latest.notice_date, latest.cure_by,
           closing.id AS closing_id, closing.reason, closing.created_at,
           CASE WHEN closing.id IS NOT NULL THEN 2
                WHEN latest.id IS NOT NULL THEN 1
                ELSE 0 END AS place,
           CASE WHEN closing.id IS NOT NULL THEN NULL
                WHEN latest.id IS NOT NULL THEN latest.cure_by
                ELSE seen.first_seen END AS day
    FROM violation v
    JOIN unit u ON u.id = v.unit_id
    {VIOLATION_STATUS_JOINS}
    JOIN LATERAL (
        SELECT min(r.walked_on) AS first_seen, max(r.walked_on) AS last_seen,
               count(*) AS sightings
        FROM inspection_finding f
        JOIN inspection_photograph p ON p.id = f.photograph_id
        JOIN inspection_round r ON r.id = p.round_id
        WHERE f.violation_id = v.id
    ) seen ON TRUE
    WHERE v.association_id = %s{{status}}
) listed
WHERE TRUE{{after}}
ORDER BY place, day, closing_id DESC, label, id
LIMIT %s
"""
_AFTER_SQL = """
 AND (
    place > %s
    OR (place = %s AND place < 2 AND (day, label, id) > (%s::date, %s, %s::uuid))
    OR (place = 2 AND %s = 2 AND closing_id < %s::uuid)
 )"""


@router.get(
    "/associations/{association_id}/violations",
    auth=StaffSessionAuth(),
    response={200: ViolationsOut, 404: DetailOut},
)
def list_violations(
    request: StaffRequest, association_id: UUID, params: Query[ViolationsParams]
) -> Status[dict[str, Any]]:
    """The violations of one association, a page at a time: those that are
    not closed first, then the closed. One statement, whatever the page's
    size."""
    if not Association.objects.filter(pk=association_id).exists():
        return Status(404, _NOT_FOUND)
    sql_params: list[Any] = [association_id]
    after = ""
    if params.cursor:
        try:
            place, day, closing_id, label, violation_id = _decode(params.cursor, 5)
            if place not in (0, 1, 2):
                raise ValueError("cursor names no place")
            sql_params += [
                place,
                place,
                None if day is None else datetime.date.fromisoformat(str(day)),
                str(label),
                str(UUID(str(violation_id))),
                place,
                None if closing_id is None else str(UUID(str(closing_id))),
            ]
        except ValueError as exc:
            raise _bad_cursor(str(exc)) from exc
        after = _AFTER_SQL
    rows = _rows(
        _VIOLATIONS_SQL.format(status=_STATUS_FILTER[params.status], after=after),
        [*sql_params, params.limit + 1],
    )
    page = rows[: params.limit]
    items = []
    for (
        violation_id,
        kind,
        unit_id,
        label,
        street,
        first_seen,
        last_seen,
        sightings,
        number,
        notice_date,
        cure_by,
        _closing_id,
        reason,
        closed_at,
        _place,
        _day,
    ) in page:
        items.append(
            {
                "id": violation_id,
                "unit": {"id": unit_id, "label": label, "street": street},
                "kind": kind,
                "status": violation_status(reason, 0 if number is None else 1),
                "first_seen": first_seen,
                "last_seen": last_seen,
                "sightings": sightings,
                "notice": (
                    None
                    if number is None
                    else {
                        "number": number,
                        "notice_date": notice_date,
                        "cure_by": cure_by,
                    }
                ),
                "closed": (
                    None
                    if reason is None
                    else {"reason": reason, "at": audit_api.iso_utc(closed_at)}
                ),
            }
        )
    next_cursor = None
    if len(rows) > params.limit:
        last = page[-1]
        next_cursor = _encode(
            [
                last[14],
                None if last[15] is None else last[15].isoformat(),
                None if last[11] is None else str(last[11]),
                last[3],
                str(last[0]),
            ]
        )
    return Status(200, {"items": items, "next_cursor": next_cursor})


# --- 8. One violation ------------------------------------------------------------


class ViolationSightingOut(Schema):
    finding_id: UUID
    photograph: InspectionPictureOut
    observation: str
    recorded_by: str
    recorded_at: str


class ViolationNoticeOut(Schema):
    id: UUID
    number: int
    notice_date: datetime.date
    cure_by: datetime.date
    # The letter as it was made.
    letter: str
    photograph: InspectionPictureOut
    made_by: str
    made_at: str


class ViolationClosingOut(Schema):
    reason: CloseReasonOut
    # The photograph that shows it put right, for a cure.
    photograph: InspectionPictureOut | None
    note: str
    closed_by: str
    at: str


class LaterPhotographOut(Schema):
    id: UUID
    round_id: UUID
    walked_on: datetime.date
    width: int
    height: int
    # For trash containers: whether the round was walked on the pickup
    # weekday or on the day before it. False for the other kinds.
    pickup_day: bool


class ProposedClosingOut(Schema):
    """A proposal to close the violation that waits. One that holds
    `from_readings` is the runner's: it rests on the readings of the
    home's later photographs, and an approval is held to what it rested
    on."""

    proposal_id: UUID
    from_readings: bool
    reason: CloseReasonOut
    # The proposer's note, stored in the proposal: shown as text.
    note: str
    # The photograph the proposal names, for a cure; null where it names
    # none, or one that is not there to show.
    photograph: InspectionPictureOut | None
    proposed_by: str
    proposed_at: str


class ProposedNoticeOut(Schema):
    """A proposal of the violation's next notice that waits
    (docs/specs/s3-a-violation-followed.md, "What a person sees"): the two
    days it was proposed for, and the notice `make_violation_notice` would
    make for them as things stand, so that a person approves the letter
    they read. Where the command would refuse the approval, `refusal`
    holds its code, and the proposal can only be rejected."""

    proposal_id: UUID
    # The two days the proposal's stored payload holds.
    notice_date: datetime.date
    cure_by: datetime.date
    proposed_by: str
    proposed_at: str
    # The notice as it would be made for the two days as things stand: its
    # number, its letter and the photograph of the latest sighting. Null,
    # all three, where `notice_or_refusal` gives a code for the two days.
    number: int | None
    letter: str | None
    photograph: InspectionPictureOut | None
    # The code the command would refuse the approval with, or null: a code
    # of `notice_or_refusal`, or `draft_changed` where the letter above is not
    # the one that was proposed, by the digest the proposal stored, a
    # proposal that stored none among them.
    refusal: str | None


class ViolationOut(Schema):
    id: UUID
    association_id: UUID
    unit: InspectionHomeOut
    kind: RuleKindOut
    status: ViolationStatusOut
    # The rule line that stands for the kind, as a letter would read it
    # now, in force or not.
    rule: InspectionRuleOut | None
    # In the order of their rounds' days and then of their ids.
    sightings: list[ViolationSightingOut]
    # In the order of their numbers.
    notices: list[ViolationNoticeOut]
    closing: ViolationClosingOut | None
    # The photographs of the home in rounds walked after the last
    # sighting's, the latest first; none once the violation is closed. One
    # on which a proposed finding of the violation's kind waits is left
    # out: it cannot show the violation put right until that is decided.
    later_photographs: list[LaterPhotographOut]
    # The proposals to close the violation that wait, whoever made them,
    # the earliest first.
    closing_proposals: list[ProposedClosingOut]
    # The latest later photograph of the home on which a proposed finding
    # of the violation's kind waits, to be decided first, or null. While
    # there is one, a cure is refused as `finding_waits`.
    finding_waits_on: InspectionPictureOut | None
    # The proposals of the violation's next notice that wait, whoever made
    # them, the earliest first, whether the violation is closed or not: a
    # proposal that waits must be decided somewhere.
    notice_proposals: list[ProposedNoticeOut]


def _violation(violation_id: UUID) -> Violation | None:
    return Violation.objects.filter(pk=violation_id).first()


@router.get(
    "/violations/{violation_id}",
    auth=StaffSessionAuth(),
    response={200: ViolationOut, 404: DetailOut},
)
def read_violation(request: StaffRequest, violation_id: UUID) -> Status[dict[str, Any]]:
    """One violation: its home, its rule as a letter would read it now, its
    sightings, its notices, its closing, and the later photographs of the
    home that could show it put right."""
    violation = _violation(violation_id)
    if violation is None:
        return Status(404, _NOT_FOUND)
    unit = Unit.objects.get(pk=violation.unit_id)
    sightings = rules.sightings_of(violation.id)
    notices = list(
        ViolationNotice.objects.filter(violation_id=violation.id)
        .select_related("photograph__round")
        .order_by("number")
    )
    closing = (
        ViolationClosing.objects.filter(violation_id=violation.id)
        .select_related("photograph__round")
        .first()
    )
    rule = rules.standing_rule(violation)
    # What a closing by hand and a proposed one need, read while the
    # violation is not closed: the later photographs of the home, those of
    # them on which a proposed finding of the kind waits, and the
    # proposals to close it that wait, whoever made them.
    later: list[InspectionPhotograph] = []
    waits_on: list[UUID] = []
    closings: list[WaitingProposal] = []
    proposed_from: dict[UUID, InspectionPhotograph] = {}
    if closing is None:
        later = rules.later_photographs(
            violation, sightings[-1].photograph.round.walked_on
        )
        waits_on = waiting_on([photograph.id for photograph in later], violation.kind)
        closings = waiting_proposals(CLOSING_COMMAND, violation_id=violation.id)
        named = _ids_named(closings, "photograph_id")
        proposed_from = {
            photograph.id: photograph for photograph in later if photograph.id in named
        }
        # A proposal may name a photograph that is no later one of the
        # home: it is read by its id, inside the fence, and shown where it
        # is there and was not withdrawn.
        others = [one for one in named if one not in proposed_from]
        if others:
            for photograph in (
                InspectionPhotograph.objects.select_related("round")
                .filter(pk__in=others)
                .order_by("id")
            ):
                if not rules.is_withdrawn(photograph.id):
                    proposed_from[photograph.id] = photograph
    # The proposals of the violation's next notice that wait, whoever made
    # them, read for a closed violation too: one that waits is decided
    # here, and where the violation is closed it can only be rejected.
    proposed_notices = waiting_proposals(NOTICE_COMMAND, violation_id=violation.id)
    recorded = [
        *(
            _Recorded(finding.id, finding.recorded_by_type, finding.recorded_by_id)
            for finding in sightings
        ),
        *(
            _Recorded(notice.id, notice.made_by_type, notice.made_by_id)
            for notice in notices
        ),
        *(_Recorded(proposal.id, "agent", proposal.agent_id) for proposal in closings),
        *(
            _Recorded(proposal.id, "agent", proposal.agent_id)
            for proposal in proposed_notices
        ),
    ]
    if closing is not None:
        recorded.append(
            _Recorded(closing.id, closing.closed_by_type, closing.closed_by_id)
        )
    labels = _labels(recorded)
    return Status(
        200,
        {
            "id": violation.id,
            "association_id": violation.association_id,
            "unit": {"id": unit.id, "label": unit.label, "street": unit.street},
            "kind": violation.kind,
            "status": violation_status(
                None if closing is None else closing.reason, len(notices)
            ),
            "rule": None if rule is None else _rules_out({rule.kind: rule})[0],
            "sightings": [
                {
                    "finding_id": finding.id,
                    "photograph": _picture(finding.photograph),
                    "observation": finding.observation,
                    "recorded_by": labels[finding.id],
                    "recorded_at": audit_api.iso_utc(finding.created_at),
                }
                for finding in sightings
            ],
            "notices": [
                {
                    "id": notice.id,
                    "number": notice.number,
                    "notice_date": notice.notice_date,
                    "cure_by": notice.cure_by,
                    "letter": notice.letter,
                    "photograph": _picture(notice.photograph),
                    "made_by": labels[notice.id],
                    "made_at": audit_api.iso_utc(notice.created_at),
                }
                for notice in notices
            ],
            "closing": (
                None
                if closing is None
                else {
                    "reason": closing.reason,
                    "photograph": (
                        None
                        if closing.photograph is None
                        else _picture(closing.photograph)
                    ),
                    "note": closing.note,
                    "closed_by": labels[closing.id],
                    "at": audit_api.iso_utc(closing.created_at),
                }
            ),
            "later_photographs": [
                {
                    **_picture(photograph),
                    "pickup_day": (
                        violation.kind == TRASH_CONTAINERS
                        and rule is not None
                        and rule.pickup_weekday is not None
                        and rules.collected_then(
                            photograph.round.walked_on, rule.pickup_weekday
                        )
                    ),
                }
                for photograph in later
                if photograph.id not in waits_on
            ],
            "closing_proposals": [
                {
                    "proposal_id": proposal.id,
                    "from_readings": proposal.payload.get("from_readings") is True,
                    "reason": proposal.payload.get("reason"),
                    "note": proposal.payload.get("note") or "",
                    "photograph": (
                        _picture(proposed_from[photograph_id])
                        if (photograph_id := _id_named(proposal, "photograph_id"))
                        in proposed_from
                        else None
                    ),
                    "proposed_by": labels[proposal.id],
                    "proposed_at": audit_api.iso_utc(proposal.created_at),
                }
                for proposal in closings
            ],
            # The latest of them: the later photographs come latest first.
            "finding_waits_on": next(
                (
                    _picture(photograph)
                    for photograph in later
                    if photograph.id in waits_on
                ),
                None,
            ),
            # In the order they were proposed in, as they were read.
            "notice_proposals": [
                shown
                for proposal in proposed_notices
                if (shown := _proposed_notice(violation, proposal, labels[proposal.id]))
                is not None
            ],
        },
    )


def _proposed_notice(
    violation: Violation, proposal: WaitingProposal, proposed_by: str
) -> dict[str, Any] | None:
    """A proposal of a notice that waits, as the violation's reading sends
    it: the two days its stored payload holds, and for them what
    `make_violation_notice` would say as things stand, by the command's
    own one function, asked once. Where `notice_or_refusal` gives a code,
    that code and no notice. Otherwise the draft's number and letter, with
    the picture of its photograph; and `draft_changed`, as the command
    says it, where the digest the proposal stored is not the draft's, a
    proposal that stored none among them.

    None for a proposal whose stored payload holds no two days. The action
    layer stores a payload only once the command's own schema has taken
    it, so every proposal of a notice holds both; one that held none
    could be drafted for no day, and is left out so that the reading still
    answers."""
    notice_date = _day_named(proposal, "notice_date")
    cure_by = _day_named(proposal, "cure_by")
    if notice_date is None or cure_by is None:
        return None
    proposed = {
        "proposal_id": proposal.id,
        "notice_date": notice_date,
        "cure_by": cure_by,
        "proposed_by": proposed_by,
        "proposed_at": audit_api.iso_utc(proposal.created_at),
    }
    # One asking: the draft, or the code of what stops the notice.
    draft = rules.notice_or_refusal(violation, notice_date, cure_by)
    if isinstance(draft, str):
        return {
            **proposed,
            "number": None,
            "letter": None,
            "photograph": None,
            "refusal": draft,
        }
    # The draft's photograph is read by its id, and not looked for among
    # the sightings read above: a finding recorded between the two
    # readings would be the draft's and not theirs.
    photograph = InspectionPhotograph.objects.select_related("round").get(
        pk=draft.photograph_id
    )
    return {
        **proposed,
        "number": draft.number,
        "letter": draft.letter,
        "photograph": _picture(photograph),
        "refusal": (
            None
            if proposal.payload.get("letter_sha256") == draft.letter_sha256
            else "draft_changed"
        ),
    }


def _day_named(proposal: WaitingProposal, name: str) -> datetime.date | None:
    """The day a proposal's stored payload holds under a name, or None
    where it holds none that is a day."""
    held = proposal.payload.get(name)
    try:
        return datetime.date.fromisoformat(held) if isinstance(held, str) else None
    except ValueError:
        return None


def _id_named(proposal: WaitingProposal, name: str) -> UUID | None:
    """The id a proposal's stored payload holds under a name, or None
    where it holds none that is an id."""
    held = proposal.payload.get(name)
    try:
        return UUID(held) if isinstance(held, str) else None
    except ValueError:
        return None


def _ids_named(proposals: Sequence[WaitingProposal], name: str) -> list[UUID]:
    """The ids some proposals' stored payloads hold under a name."""
    return [
        named
        for proposal in proposals
        if (named := _id_named(proposal, name)) is not None
    ]


# --- 9. The draft of a notice ----------------------------------------------------


class NoticeDraftParams(Schema):
    notice_date: datetime.date
    cure_by: datetime.date


class NoticeDraftOut(Schema):
    number: int
    letter: str
    # What the page hands back with the command: the digest of the letter
    # and of its photograph's id.
    letter_sha256: str
    photograph_id: UUID


class NoticeRefusedOut(Schema):
    # The code `make_violation_notice` would refuse with.
    error_code: str


@router.get(
    "/violations/{violation_id}/notice-draft",
    auth=StaffSessionAuth(),
    response={200: NoticeDraftOut, 404: DetailOut, 409: NoticeRefusedOut},
)
def read_notice_draft(
    request: StaffRequest, violation_id: UUID, params: Query[NoticeDraftParams]
) -> Status[dict[str, Any]]:
    """The notice `make_violation_notice` would make for two days, by the
    same functions, or the code the command would refuse with. A day to
    put it right by that is before the notice's day is not valid, as it is
    not in the command's payload."""
    if params.cure_by < params.notice_date:
        raise ValidationError(
            [
                {
                    "type": "value_error",
                    "loc": ["query", "cure_by"],
                    "msg": "the day to put it right by is not before the notice's day",
                }
            ]
        )
    violation = _violation(violation_id)
    if violation is None:
        return Status(404, _NOT_FOUND)
    # One asking: the draft, or the code of what stops the notice.
    draft = rules.notice_or_refusal(violation, params.notice_date, params.cure_by)
    if isinstance(draft, str):
        return Status(409, {"error_code": draft})
    return Status(
        200,
        {
            "number": draft.number,
            "letter": draft.letter,
            "letter_sha256": draft.letter_sha256,
            "photograph_id": draft.photograph_id,
        },
    )


# --- The endpoint that takes a file ----------------------------------------------


class InspectionPhotographUploadIn(Schema):
    """What the page sends with a file. It has no `payload` object, and
    takes no other name: a body with one more is not valid."""

    model_config = ConfigDict(extra="forbid")

    idempotency_key: Annotated[str, Field(min_length=1, max_length=200)]
    round_id: UUID
    unit_id: UUID
    # The file's bytes in standard base64.
    image_base64: Annotated[str, Field(min_length=1, max_length=MAX_BASE64_LENGTH)]


InspectionPhotographUploadOut = create_model(
    "InspectionPhotographUploadOut",
    __base__=CommandSuccessOut,
    result=(AddInspectionPhotographResult, ...),
)


@router.post(
    "/inspection-photographs",
    auth=StaffSessionAuth(),
    response={
        200: InspectionPhotographUploadOut,
        403: CommandErrorOut,
        404: CommandErrorOut,
        409: CommandErrorOut,
        422: CommandErrorOut,
        500: CommandErrorOut,
    },
)
def inspection_photograph_upload(
    request: StaffRequest, body: InspectionPhotographUploadIn
) -> Status[dict[str, Any]]:
    """Run `add_inspection_photograph` as the signed-in staff user, with
    the file's bytes beside the call. The digest and the count are worked
    out here, from the bytes: the page sends neither. The answer is the
    command's own, as `/api/commands/<name>` gives it."""
    actor = Actor.for_staff(request.auth)
    try:
        content = base64.b64decode(body.image_base64, validate=True)
    except ValueError:
        # A character outside the alphabet, one outside ASCII among them,
        # or a text that is not whole. No character of the text is kept:
        # the entry holds `{}`.
        outcome = record_rejected(
            ADD,
            {},
            body.idempotency_key,
            actor,
            [{"loc": ["body", "image_base64"], "type": "not_base64"}],
        )
        return Status(422, response_body(outcome))
    payload = {
        "round_id": str(body.round_id),
        "unit_id": str(body.unit_id),
        "sha256": hashlib.sha256(content).hexdigest(),
        "byte_count": len(content),
    }
    with beside(content):
        outcome = execute(ADD, payload, body.idempotency_key, actor)
    return Status(http_status(outcome), response_body(outcome))
