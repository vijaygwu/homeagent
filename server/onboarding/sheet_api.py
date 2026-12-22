"""The rule sheet of an association, as its page shows it
(docs/specs/m5-1-association-onboarding.md, "The rule sheet").

Nothing here changes a row. What stands is asked of `onboarding/standing.py`
and the state of each rule of `onboarding/sheet.py`; this module words
neither and stores neither. It sends the same number of statements for a
sheet of 32 recorded rules as for one of none.
"""

from collections.abc import Iterable, Mapping, Sequence
from typing import Any, Literal
from uuid import UUID

from django.db.models.functions import Now
from ninja import Router, Schema, Status

from accounts.auth import StaffRequest, StaffSessionAuth
from accounts.models import StaffUser
from actions.models import Proposal
from agents import papers
from agents.model import STAND_IN_MODEL
from agents.onboarding import Answer, Given, Source, from_stored
from audit import api as audit_api
from audit.api import iso_utc
from documents.api import CitedSection, DocumentKindOut, list_documents
from documents.models import AMENDMENT, DOCUMENT_KINDS
from ledger.api import AssociationRef, DetailOut
from onboarding import standing
from onboarding.models import (
    READ,
    AssociationRule,
    SheetReading,
    SheetRequest,
    ValueKind,
)
from onboarding.rules import (
    GROUPS,
    NO_RULE,
    Rule,
    Value,
    rules_of,
)
from onboarding.sheet import RuleSeen, follow
from tenancy.models import Association, Unit

router = Router()

_NOT_FOUND = {"detail": "not found"}

SheetState = Literal[
    "no_documents",
    "not_asked",
    "asked",
    "overdue",
    "read",
    "not_read",
    "too_large",
    "by_hand",
    "documents_changed",
    "level_changed",
]
# What the page says of a request whose documents were not read. `superseded`
# is never the last request's.
_STATE_OF: Mapping[str, SheetState] = {
    "usable": "read",
    "level_off": "by_hand",
    "tag_in_text": "by_hand",
    "too_large": "too_large",
    "call_failed": "not_read",
    "refused": "not_read",
    "truncated": "not_read",
    "invalid_answer": "not_read",
    "documents_changed": "documents_changed",
    "level_changed": "level_changed",
    "superseded": "not_read",
}

# Who read the documents: code that stands in for a model, or a model.
ReaderKind = Literal["stand_in", "model"]
# Who would read them now: nothing does while the stand-in is off, until the
# third build puts a model there.
NextReader = Literal["stand_in", "model", "none"]
# The dispositions of a request the reader was asked for, and whose end is that
# reader's. The others were never sent, or were given up for what changed
# meanwhile, and the row does not say whether anything was called.
_THE_READERS: frozenset[str] = frozenset(
    {"usable", "call_failed", "refused", "truncated", "invalid_answer"}
)

RuleState = Literal[
    "found",
    "no_rule",
    "two_answers",
    "recorded_otherwise",
    "not_certain",
    "nothing_found",
]

# The 32 rules and the five groups of `onboarding/rules.py`, by name, so that the
# exported schema holds the page to them. A test holds the two lists together.
RuleName = Literal[
    "assessment_frequency",
    "late_fee",
    "late_fee_grace_days",
    "overdue_interest_percent",
    "special_assessment_board_limit_percent",
    "annual_meeting_month",
    "fiscal_year_start_month",
    "meeting_notice_days",
    "quorum_percent",
    "amendment_vote_percent",
    "board_size",
    "board_term_years",
    "pet_limit",
    "pet_weight_limit_lbs",
    "rental_cap_percent",
    "minimum_lease_months",
    "short_term_rentals",
    "fine_first_cents",
    "fine_second_cents",
    "fine_later_cents",
    "hearing_notice_days",
    "architectural_response_days",
    "architectural_no_response",
    "maintenance_roofs",
    "maintenance_exterior_walls",
    "maintenance_windows_and_doors",
    "maintenance_balconies_and_patios",
    "maintenance_plumbing_within_a_home",
    "maintenance_plumbing_serving_several_homes",
    "maintenance_heating_and_cooling",
    "maintenance_lot_landscaping",
    "maintenance_common_areas",
]
GroupName = Literal[
    "money",
    "meetings",
    "pets_and_leasing",
    "fines_and_approvals",
    "upkeep",
]


class SheetDocumentOut(Schema):
    id: UUID
    kind: DocumentKindOut
    title: str
    effective_date: str


class SheetRequestOut(Schema):
    id: UUID
    asked_at: str
    asked_by: str


class RuleValueOut(Schema):
    """A value: a number, a choice or a person's own text, by its kind, and
    none of the three where no rule is set."""

    kind: ValueKind
    number: int | None
    choice: str | None
    text: str | None


class RuleSourceOut(Schema):
    document_id: UUID
    document_kind: DocumentKindOut
    title: str
    section_number: str
    heading: str
    quotation: str
    # Whether an amendment stands in the section's place now.
    replaced: bool
    # Whether the section is an amendment's own.
    amendment: bool


class RuleAnswerOut(Schema):
    value: RuleValueOut
    # The first is shown, "and in {n} more".
    sources: list[RuleSourceOut]


class RecordedRuleOut(Schema):
    id: UUID
    value: RuleValueOut
    source: RuleSourceOut | None
    by: str
    at: str
    # False where a person typed or changed the value.
    from_reading: bool


class SettledOut(Schema):
    by: str
    at: str


class SheetRowOut(Schema):
    rule: RuleName
    # The kinds a person may give a value of, `no_rule` among them where the
    # rule can have none. A person's own text is always allowed.
    kinds: list[ValueKind]
    choices: list[str]
    place: Literal["group", "person"]
    # What the last reading made of it, or null where nothing was read.
    state: RuleState | None
    answers: list[RuleAnswerOut]
    # Sentences that may speak of the rule and could not be checked.
    open: list[RuleSourceOut]
    standing: RecordedRuleOut | None
    # The earlier rows, newest first.
    history: list[RecordedRuleOut]
    settled: SettledOut | None


class RuleSourceIn(Schema):
    document_id: UUID
    section_number: str
    quotation: str


class ProposedRuleOut(Schema):
    """One rule of a proposal, exactly as `record_association_rules` takes
    it."""

    rule: RuleName
    value: RuleValueOut
    source: RuleSourceIn | None
    sheet_request_id: UUID | None
    stands_id: UUID | None


class GroupProposalOut(Schema):
    id: UUID
    status: Literal["pending", "approved", "rejected"]
    may_confirm: bool
    # Why one that waits can no longer be confirmed.
    why_not: Literal["documents_changed", "rule_recorded"] | None
    rules: list[ProposedRuleOut]
    decided_by: str | None
    decided_at: str | None


class SheetGroupOut(Schema):
    key: GroupName
    rules: list[SheetRowOut]
    proposal: GroupProposalOut | None


class FactValueOut(Schema):
    number: int | None
    choice: str | None


class ProductLineOut(Schema):
    """What the documents say beside what the product has."""

    fact: Literal["unit_count", "state", "fiscal_year_start_month"]
    read: FactValueOut
    source: RuleSourceOut
    recorded: FactValueOut


class EarlierProposalOut(Schema):
    """A proposal of an earlier reading that still waits. It can be
    dismissed, and nothing else."""

    id: UUID
    group: GroupName
    read_at: str


class RuleSheetOut(Schema):
    association: AssociationRef
    documents: list[SheetDocumentOut]
    # Of the five kinds that are no amendment.
    missing_kinds: list[DocumentKindOut]
    state: SheetState
    # Whether a document was added since the documents were read, or while
    # they were.
    documents_changed: bool
    # The last request, or null.
    request: SheetRequestOut | None
    # Who would read if the documents were asked for now, by the setting.
    reader: NextReader
    # Who made the reading of the last request, by its stored row. Null where
    # it has none, or one that is no reader's.
    read_by: ReaderKind | None
    # When it was answered, whatever the answer.
    read_at: str | None
    product: list[ProductLineOut]
    # Always the five, with all 32 rules.
    groups: list[SheetGroupOut]
    earlier_proposals: list[EarlierProposalOut]


# --- The pieces ---------------------------------------------------------------------


class _Sources:
    """The sections that are cited, read once for the whole sheet."""

    def __init__(
        self, cited: Iterable[tuple[UUID, str]], documents: Mapping[UUID, Any]
    ) -> None:
        self._documents = documents
        self._sections = papers.sections(cited)

    def out(self, document_id: UUID, number: str, quotation: str) -> dict[str, Any]:
        document = self._documents[document_id]
        section: CitedSection = self._sections[document_id, number]
        return {
            "document_id": document_id,
            "document_kind": document["kind"],
            "title": document["title"],
            "section_number": number,
            "heading": section.heading,
            "quotation": quotation,
            "replaced": section.replaced,
            "amendment": document["kind"] == AMENDMENT,
        }

    def of(self, source: Source) -> dict[str, Any]:
        return self.out(
            UUID(source.document_id), source.section_number, source.quotation
        )


def _who(person: StaffUser) -> str:
    """What a person is called: their name, or their address where none is
    set."""
    return audit_api.staff_label(person.name, person.email)


def _value_out(value: Value) -> dict[str, Any]:
    return {
        "kind": value.kind,
        "number": value.number,
        "choice": value.choice,
        "text": value.text,
    }


def _recorded_out(row: AssociationRule, sources: _Sources) -> dict[str, Any]:
    source = None
    if (
        row.document_id is not None
        and row.section_number is not None
        and row.quotation is not None
    ):
        source = sources.out(row.document_id, row.section_number, row.quotation)
    return {
        "id": row.id,
        "value": _value_out(standing.value_of(row)),
        "source": source,
        "by": _who(row.staff_user),
        "at": iso_utc(row.created_at),
        "from_reading": not standing.was_typed(row),
    }


def _row_out(
    rule: Rule, seen: RuleSeen, rows: Sequence[AssociationRule], sources: _Sources
) -> dict[str, Any]:
    """One rule. `rows` are its own, newest first."""
    recorded = [_recorded_out(row, sources) for row in rows]
    answer = seen.answer
    settled = seen.settled_by
    return {
        "rule": rule.name,
        "kinds": [*rule.kinds, *([NO_RULE] if rule.may_be_none else [])],
        "choices": list(rule.choices),
        "place": "person" if seen.needs_person else "group",
        "state": seen.state,
        "answers": []
        if answer is None
        else [
            {
                "value": _value_out(one.value),
                "sources": [sources.of(source) for source in one.sources],
            }
            for one in answer.given
        ],
        "open": []
        if answer is None
        else [sources.of(source) for source in answer.open],
        "standing": recorded[0] if recorded else None,
        "history": recorded[1:],
        "settled": None
        if settled is None
        else {"by": _who(settled.staff_user), "at": iso_utc(settled.created_at)},
    }


def _proposal_out(
    proposal: Proposal,
    stands: Mapping[str, AssociationRule],
    documents_changed: bool,
) -> dict[str, Any]:
    why_not = None
    if proposal.status == "pending":
        if documents_changed:
            why_not = "documents_changed"
        elif not standing.still_stands(proposal, stands):
            why_not = "rule_recorded"
    decided_by = proposal.decided_by_staff
    return {
        "id": proposal.id,
        "status": proposal.status,
        "may_confirm": proposal.status == "pending" and why_not is None,
        "why_not": why_not,
        "rules": proposal.payload["rules"],
        "decided_by": None if decided_by is None else _who(decided_by),
        "decided_at": None
        if proposal.decided_at is None
        else iso_utc(proposal.decided_at),
    }


def _product_lines(
    answers: Mapping[str, Answer],
    association: Association,
    homes: int,
    sources: _Sources,
) -> list[dict[str, Any]]:
    """What was read beside what the product has: the homes wherever a count
    was read, the state and the fiscal year's first month where they differ.
    Where two sections differ each has its line."""
    facts: tuple[tuple[str, int | None, str | None], ...] = (
        ("unit_count", homes, None),
        ("state", None, association.state),
        ("fiscal_year_start_month", association.fiscal_year_start_month, None),
    )
    lines = []
    for fact, number, choice in facts:
        given: tuple[Given, ...] = answers[fact].given if fact in answers else ()
        for one in given:
            if fact != "unit_count" and (one.value.number, one.value.choice) == (
                number,
                choice,
            ):
                continue
            lines.append(
                {
                    "fact": fact,
                    "read": {"number": one.value.number, "choice": one.value.choice},
                    "source": sources.of(one.sources[0]),
                    "recorded": {"number": number, "choice": choice},
                }
            )
    return lines


# --- The sheet ----------------------------------------------------------------------


def _reader_kind(model: str) -> ReaderKind:
    return "stand_in" if model == STAND_IN_MODEL else "model"


def _next_reader() -> NextReader:
    model, _ = standing.asked_of()
    return "none" if model == standing.NO_READER else _reader_kind(model)


def _read_by(reading: SheetReading | None) -> ReaderKind | None:
    if reading is None or reading.disposition not in _THE_READERS:
        return None
    return _reader_kind(reading.model)


def _answers_of(reading: SheetReading) -> dict[str, Answer]:
    checked = from_stored(
        {"stood": reading.stood, "dropped": reading.dropped, "other": reading.other}
    )
    return {answer.rule: answer for answer in checked.answers}


def _state(
    has_documents: bool,
    request: SheetRequest | None,
    is_overdue: bool,
    reading: SheetReading | None,
) -> SheetState:
    if not has_documents:
        return "no_documents"
    if request is None:
        return "not_asked"
    if reading is None:
        return "overdue" if is_overdue else "asked"
    return _STATE_OF[reading.disposition]


@router.get(
    "/associations/{association_id}/rule-sheet",
    auth=StaffSessionAuth(),
    response={200: RuleSheetOut, 404: DetailOut},
)
def rule_sheet(request: StaffRequest, association_id: UUID) -> Status[dict[str, Any]]:
    """The whole sheet: every rule with what was read, what stands and its
    earlier values, and each group's proposal. A reading counts here only
    while it is the last request's: a reading that a later request follows
    can record nothing."""
    association = Association.objects.filter(pk=association_id).first()
    if association is None:
        return Status(404, _NOT_FOUND)
    listed = list_documents(request, association_id).value["items"]
    documents = {document["id"]: document for document in listed}
    homes = Unit.objects.filter(association_id=association_id).count()

    last = (
        SheetRequest.objects.select_related("staff_user")
        .annotate(asked_now=Now())
        .filter(association_id=association_id)
        .order_by("-id")
        .first()
    )
    readings = list(
        SheetReading.objects.filter(association_id=association_id).order_by("id")
    )
    rows: dict[str, list[AssociationRule]] = {}
    for row in (
        AssociationRule.objects.select_related("staff_user")
        .filter(association_id=association_id)
        .order_by("-id")
    ):
        rows.setdefault(row.rule, []).append(row)
    stands = {rule: own[0] for rule, own in rows.items()}
    proposals = standing.proposals_of(readings)

    answered = next(
        (one for one in readings if last is not None and one.request_id == last.id),
        None,
    )
    counts = answered if answered is not None and answered.outcome == READ else None
    is_overdue = last is not None and (
        last.created_at <= last.asked_now - standing.ASKED_FOR
    )
    changed = answered is not None and (
        answered.disposition == "documents_changed"
        or (last is not None and last.document_ids != sorted(map(str, documents)))
    )

    # Every reading that was usable, up to the one that counts, tells whether
    # a rule is settled. Where none counts nothing of a reading is shown.
    read = [
        (one.id, _answers_of(one))
        for one in readings
        if counts is not None and one.outcome == READ
    ]
    now = read[-1][1] if read else {}
    seen = {
        rule.name: follow(
            [(reading_id, answers[rule.name]) for reading_id, answers in read],
            rows.get(rule.name, ()),
        )
        for group in GROUPS
        for rule in rules_of(group.name)
    }
    sources = _Sources(
        [
            *(
                (UUID(source.document_id), source.section_number)
                for answer in now.values()
                for source in answer.sentences
            ),
            *(
                (row.document_id, row.section_number)
                for own in rows.values()
                for row in own
                if row.document_id is not None and row.section_number is not None
            ),
        ],
        documents,
    )

    def proposal_of(group: str) -> dict[str, Any] | None:
        if counts is None or group not in counts.proposals:
            return None
        return _proposal_out(proposals[UUID(counts.proposals[group])], stands, changed)

    kinds = {document["kind"] for document in listed}
    return Status(
        200,
        {
            "association": {"id": association.id, "name": association.name},
            "documents": [
                {
                    "id": document["id"],
                    "kind": document["kind"],
                    "title": document["title"],
                    "effective_date": document["effective_date"].isoformat(),
                }
                for document in listed
            ],
            "missing_kinds": [
                kind
                for kind in DOCUMENT_KINDS
                if kind != AMENDMENT and kind not in kinds
            ],
            "state": _state(bool(listed), last, is_overdue, answered),
            "documents_changed": changed,
            "request": None
            if last is None
            else {
                "id": last.id,
                "asked_at": iso_utc(last.created_at),
                "asked_by": _who(last.staff_user),
            },
            "reader": _next_reader(),
            "read_by": _read_by(answered),
            "read_at": None if answered is None else iso_utc(answered.created_at),
            "product": _product_lines(now, association, homes, sources),
            "groups": [
                {
                    "key": group.name,
                    "rules": [
                        _row_out(
                            rule,
                            seen[rule.name],
                            rows.get(rule.name, ()),
                            sources,
                        )
                        for rule in rules_of(group.name)
                    ],
                    "proposal": proposal_of(group.name),
                }
                for group in GROUPS
            ],
            "earlier_proposals": [
                {
                    "id": reading.proposals[group.name],
                    "group": group.name,
                    "read_at": iso_utc(reading.created_at),
                }
                for reading in readings
                if reading is not counts
                # The database keeps the names in an order of its own.
                for group in GROUPS
                if group.name in reading.proposals
                and proposals[UUID(reading.proposals[group.name])].status == "pending"
            ],
        },
    )
