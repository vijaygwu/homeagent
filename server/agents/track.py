"""`GET /api/agent-track-record`: how often the invoice agent was right in
the bills picked for a blind check, what people found wrong, and what
became of the proposals of each of the 14 kinds
(docs/specs/a1-agent-track-record.md).

It writes nothing, runs inside the company's fence and sends a fixed number
of statements, the same for an empty company and a full one: a statement
that asks for rows by id is sent where there is no id too, by `asked` of
`agents/checks.py`.

An answer that is hidden until a person has checked it is named here by its
email alone. Every list below that holds an association, a vendor or an
amount is of bills that were rejected, ruled on or recorded.
"""

import datetime
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal
from uuid import UUID

from django.conf import settings
from django.db import connection
from django.db.models import Count, Exists, OuterRef, Q, QuerySet
from ninja import Router, Schema

from accounts.auth import StaffRequest, StaffSessionAuth
from actions.draw import ONE_IN
from actions.models import Proposal
from actions.registry import get_command
from agents import checks
from agents.api import RECORD_AGENT_NAMES, answers_changed
from agents.architectural_request_model import CURRENT_ARCHITECTURAL_PROMPT
from agents.bound import most_in_100
from agents.checks import CheckField, CheckState, asked
from agents.homeowner_assistant_model import CURRENT_HOMEOWNER_PROMPT
from agents.inspection_model import CURRENT_INSPECTION_PROMPT
from agents.measured import MEASUREMENTS, measured
from agents.model import CURRENT_PROMPT, STAND_IN_MODEL
from agents.models import (
    BoardReportDraft,
    InvoiceCheck,
    InvoiceCheckRuling,
    InvoiceCoding,
    InvoiceMistake,
    QuestionnaireDraft,
)
from agents.owner_reply_model import CURRENT_OWNER_REPLY_PROMPT
from agents.questionnaire_model import CURRENT_LENDER_PROMPT
from agents.report_model import CURRENT_REPORT_PROMPT
from architectural.models import ArchitecturalReading
from assistant.models import AssistantReading

# A staff member's label is read through this module at the time a reading
# is asked, and never by a name bound when this file is loaded.
from audit import api as audit_api
from audit.models import AuditEntry
from correspondence.models import OwnerReplyDraft
from inspections.models import PhotographReadingProposal, ViolationClosingProposal
from inspections.status import NOTICE_COMMAND
from ledger.models import VendorBill
from tenancy.models import Association, Vendor

router = Router()

# The most rows each list holds. The count beside a list is of all.
LIST_LIMIT = 50

# A model's id and the name of its instructions.
Version = tuple[str, str]
# The same, or the two nulls of a kind whose rows name no model.
AnyVersion = tuple[str | None, str | None]
NO_MODEL: AnyVersion = (None, None)
_STAND_IN: Version = (STAND_IN_MODEL, STAND_IN_MODEL)

_NO_SECOND = (None, None)


class NamedOut(Schema):
    id: UUID
    name: str


class CheckEmailOut(Schema):
    """An email of a list to work through, and nothing the agent made of
    it."""

    email_id: UUID
    subject: str
    received_date: datetime.date


class CheckVersionOut(Schema):
    """All checks of one version, the oldest and the worst too."""

    model: str
    prompt_version: str
    by: Literal["model", "stand_in"]
    running: bool
    # `right` and `wrong` together.
    checked: int
    right: int
    wrong: int
    # Part of `wrong`: decided without the check.
    skipped: int
    # Part of `right`: the two differed, and the ruling that stands says
    # that the agent was right.
    ruled_right: int
    # The second rulings that took a wrong away from the agent, and those
    # that gave it one.
    turned_right: int
    turned_wrong: int
    # In no count above.
    to_check: int
    to_settle: int
    # The bound of `agents/bound.py`; null with nothing checked.
    most_in_100: int | None
    # The UTC days of the first and the last that count.
    first_on: datetime.date | None
    last_on: datetime.date | None


class BookDiffersOut(Schema):
    """A bill in the books that is not the answer of the ruling that
    stands, as the books hold it."""

    email_id: UUID
    bill_id: UUID
    subject: str
    association: NamedOut
    vendor: NamedOut
    invoice_number: str
    amount_cents: int
    differs: list[CheckField]


class ChecksOut(Schema):
    one_in: int
    to_check: list[CheckEmailOut]
    to_check_total: int
    to_settle: list[CheckEmailOut]
    to_settle_total: int
    versions: list[CheckVersionOut]
    books_differ: list[BookDiffersOut]
    books_differ_total: int


Why = Literal["turned_down", "found_wrong", "reported", "turned_down_then_right"]
# Who read a bill: a real model, or the stand-in, which is no agent to be
# judged. No number of this reading adds the two together.
MadeBy = Literal["model", "stand_in"]
_MADE_BY: tuple[MadeBy, ...] = ("model", "stand_in")


class OnAutoBillOut(Schema):
    """A bill the agent proposed that a person found wrong or turned down,
    with what the agent proposed."""

    email_id: UUID
    subject: str
    vendor: NamedOut
    association: NamedOut
    amount_cents: int
    why: Why
    fields: list[CheckField]
    # What was written when it was rejected, or the note of a mistake.
    reason: str | None
    by: str
    on: datetime.date
    made_by: MadeBy
    model: str
    prompt_version: str


class OnAutoSumOut(Schema):
    """All such bills that a real model read, or that the stand-in did, and
    not only those of the list."""

    made_by: MadeBy
    # Turned down, found wrong or reported.
    total: int
    total_cents: int
    # Part of the two above: the bills that were recorded, and in which a
    # mistake was reported later.
    reported: int
    reported_cents: int
    # In no number above: turned down after a ruling that a second one took
    # back, so that they count as right.
    then_right: int
    then_right_cents: int
    # In no number above and not in the list: the rejected bills the books
    # would have refused either way.
    refused_anyway: int


class OnAutoOut(Schema):
    bills: list[OnAutoBillOut]
    # Two, a real model's and then the stand-in's, with zeros where there
    # is nothing.
    sums: list[OnAutoSumOut]


class KindVersionOut(Schema):
    # Null exactly where `by` is `code`.
    model: str | None
    prompt_version: str | None
    by: Literal["model", "stand_in", "code"]
    running: bool
    waiting: int
    as_proposed: int
    # Null where the rows cannot tell a change from a rejection.
    changed: int | None
    rejected: int


class MissedOut(Schema):
    on: datetime.date
    prompt_version: str


class MeasuredOut(Schema):
    on: datetime.date
    model: str
    prompt_version: str
    right: int
    of: int
    missed_since: MissedOut | None


Auto = Literal["not_yet", "only_proposes", "runner_refuses"]


class ProposalKindOut(Schema):
    agent: str
    command: str
    auto: Auto
    versions: list[KindVersionOut]
    measured: MeasuredOut | None


class AgentTrackRecordOut(Schema):
    checks: ChecksOut
    on_auto: OnAutoOut
    kinds: list[ProposalKindOut]


def _made_by(model: str) -> MadeBy:
    return "stand_in" if model == STAND_IN_MODEL else "model"


def _by(version: AnyVersion) -> Literal["model", "stand_in", "code"]:
    return "code" if version[0] is None else _made_by(version[0])


def _running(model: str, prompt_version: str) -> Version:
    """The version in use: the setting's model with its instructions, or
    the stand-in, which has none."""
    return _STAND_IN if model == STAND_IN_MODEL else (model, prompt_version)


def running_invoice_version() -> Version:
    return _running(settings.INVOICE_AGENT_MODEL, CURRENT_PROMPT.version)


def _in_order[V: (Version, AnyVersion)](
    versions: Iterable[V], running: V | None
) -> list[V]:
    """The running version first, then the others by name, and the
    stand-in last."""
    return sorted(
        versions,
        key=lambda version: (
            version != running,
            version[0] == STAND_IN_MODEL,
            version[0] or "",
            version[1] or "",
        ),
    )


# --- The rows ---------------------------------------------------------------------


@dataclass(frozen=True)
class _Bill:
    """One bill the invoice agent proposed, with what people did about it."""

    coding: InvoiceCoding
    proposal: Proposal
    check: InvoiceCheck | None
    rulings: tuple[InvoiceCheckRuling, ...]
    mistake: InvoiceMistake | None

    @property
    def stands(self) -> InvoiceCheckRuling | None:
        """The ruling that stands: the last."""
        return self.rulings[-1] if self.rulings else None

    @property
    def state(self) -> CheckState | None:
        """What the check came to; None for one that was not picked."""
        if not self.coding.drawn:
            return None
        return checks.state_of(
            decided=self.proposal.status != "pending",
            checked=self.check is not None,
            differs=self.check is not None and bool(self.check.differs),
            verdict=None if self.stands is None else self.stands.verdict,
            mistaken=self.mistake is not None,
        )

    @property
    def counted_on(self) -> datetime.date | None:
        """The UTC day a bill that counts was checked, or for one decided
        without the check the day of the decision; None for one that does
        not count yet."""
        if self.state not in ("right", "wrong", "skipped"):
            return None
        at = self.proposal.decided_at if self.check is None else self.check.created_at
        return None if at is None else _day(at)

    @property
    def version(self) -> Version:
        return self.coding.model, self.coding.prompt_version


def _day(moment: datetime.datetime) -> datetime.date:
    return moment.astimezone(datetime.UTC).date()


def _bills() -> list[_Bill]:
    """The bills the agent proposed that a check, a rejection or a mistake
    says something of, oldest received first: four statements."""
    codings = list(
        InvoiceCoding.objects.filter(
            Q(drawn=True)
            | Q(proposal__status="rejected")
            | Exists(InvoiceMistake.objects.filter(email_id=OuterRef("email_id"))),
            proposal_id__isnull=False,
        )
        .select_related("email", "proposal")
        .order_by("email__received_date", "email__created_at", "email_id")
    )
    checked = {check.email_id: check for check in InvoiceCheck.objects.all()}
    rulings: defaultdict[UUID, list[InvoiceCheckRuling]] = defaultdict(list)
    for ruling in InvoiceCheckRuling.objects.order_by("number"):
        rulings[ruling.invoice_check_id].append(ruling)
    mistakes = {mistake.email_id: mistake for mistake in InvoiceMistake.objects.all()}
    bills = []
    for coding in codings:
        # The statement above asks for codings with a proposal alone.
        assert coding.proposal is not None
        check = checked.get(coding.email_id)
        bills.append(
            _Bill(
                coding=coding,
                proposal=coding.proposal,
                check=check,
                rulings=() if check is None else tuple(rulings[check.id]),
                mistake=mistakes.get(coding.email_id),
            )
        )
    return bills


# --- The checks -------------------------------------------------------------------


def _version_out(version: Version, bills: Sequence[_Bill]) -> dict[str, Any]:
    """The counts of one version, over every bill of it that was picked."""
    states = Counter(bill.state for bill in bills)
    right = states["right"]
    wrong = states["wrong"] + states["skipped"]
    turns = Counter(
        (bill.rulings[0].verdict, bill.rulings[1].verdict)
        if len(bill.rulings) > 1
        else _NO_SECOND
        for bill in bills
    )
    days = [bill.counted_on for bill in bills if bill.counted_on is not None]
    return {
        "model": version[0],
        "prompt_version": version[1],
        "by": _by(version),
        "running": version == running_invoice_version(),
        "checked": right + wrong,
        "right": right,
        "wrong": wrong,
        "skipped": states["skipped"],
        "ruled_right": sum(
            1
            for bill in bills
            if bill.state == "right" and bill.check is not None and bill.check.differs
        ),
        "turned_right": turns[("agent_wrong", "agent_right")],
        "turned_wrong": turns[("agent_right", "agent_wrong")],
        "to_check": states["to_check"],
        "to_settle": states["to_settle"],
        "most_in_100": most_in_100(right + wrong, wrong),
        "first_on": min(days, default=None),
        "last_on": max(days, default=None),
    }


def _email_out(bill: _Bill) -> dict[str, Any]:
    email = bill.coding.email
    return {
        "email_id": email.id,
        "subject": email.subject,
        "received_date": email.received_date,
    }


def _named(row: Association | Vendor) -> dict[str, Any]:
    return {"id": row.id, "name": row.name}


def _books_differ(
    bills: Sequence[_Bill], booked: dict[UUID, VendorBill]
) -> list[dict[str, Any]]:
    """The bills in the books that are not the answer of the ruling that
    stands, the newest ruling first."""
    found: list[tuple[datetime.datetime, UUID, dict[str, Any]]] = []
    for bill in bills:
        held = booked.get(bill.coding.email_id)
        if bill.stands is None or bill.check is None or held is None:
            continue
        differs = checks.books_differ(
            bill.stands.verdict,
            checks.proposed_values(bill.proposal.payload),
            checks.entered_values(bill.check),
            held,
        )
        if differs:
            row = {
                "email_id": bill.coding.email_id,
                "bill_id": held.id,
                "subject": bill.coding.email.subject,
                "association": _named(held.association),
                "vendor": _named(held.vendor),
                "invoice_number": held.invoice_number,
                "amount_cents": held.amount_cents,
                "differs": differs,
            }
            found.append((bill.stands.created_at, bill.stands.id, row))
    found.sort(key=lambda one: one[:2], reverse=True)
    return [row for _, _, row in found]


def _checks_out(
    bills: Sequence[_Bill], booked: dict[UUID, VendorBill]
) -> dict[str, Any]:
    drawn = [bill for bill in bills if bill.coding.drawn]
    of_version: dict[Version, list[_Bill]] = {running_invoice_version(): []}
    for bill in drawn:
        of_version.setdefault(bill.version, []).append(bill)
    to_check = [bill for bill in drawn if bill.state == "to_check"]
    to_settle = [bill for bill in drawn if bill.state == "to_settle"]
    differ = _books_differ(drawn, booked)
    return {
        "one_in": ONE_IN,
        "to_check": [_email_out(bill) for bill in to_check[:LIST_LIMIT]],
        "to_check_total": len(to_check),
        "to_settle": [_email_out(bill) for bill in to_settle[:LIST_LIMIT]],
        "to_settle_total": len(to_settle),
        "versions": [
            _version_out(version, of_version[version])
            for version in _in_order(of_version, running_invoice_version())
        ],
        "books_differ": differ[:LIST_LIMIT],
        "books_differ_total": len(differ),
    }


# --- What would have gone wrong with nobody looking -------------------------------------


@dataclass(frozen=True)
class _Found:
    """One bill a person found wrong or turned down: when, by whom, why."""

    bill: _Bill
    why: Why
    fields: list[str]
    at: datetime.datetime
    staff_id: UUID | None

    @property
    def amount_cents(self) -> int:
        """What the agent proposed."""
        amount: int = self.bill.proposal.payload["amount_cents"]
        return amount


def _found(bill: _Bill) -> _Found | None:
    """Why a bill is in the list, or None: the ruling that stands comes
    first, then a mistake reported later, then the rejection, so that each
    email is there once. A bill that was ruled wrong and turned down, and
    that the second ruling then found right, has a cause of its own: it
    counts as right, and would not have gone wrong."""
    if (
        bill.stands is not None
        and bill.check is not None
        and bill.stands.verdict == "agent_wrong"
    ):
        ruling = bill.stands
        return _Found(
            bill,
            "found_wrong",
            bill.check.differs,
            ruling.created_at,
            ruling.staff_user_id,
        )
    if bill.mistake is not None:
        mistake = bill.mistake
        return _Found(
            bill, "reported", mistake.fields, mistake.created_at, mistake.staff_user_id
        )
    proposal = bill.proposal
    decided_at = proposal.decided_at
    if proposal.status == "rejected" and decided_at is not None:
        why: Why = (
            "turned_down_then_right"
            if [ruling.verdict for ruling in bill.rulings]
            == ["agent_wrong", "agent_right"]
            else "turned_down"
        )
        return _Found(bill, why, [], decided_at, proposal.decided_by_staff_id)
    return None


def _refused_anyway(
    bills: Sequence[_Bill], booked: dict[UUID, VendorBill]
) -> frozenset[UUID]:
    """The emails whose bill was rejected and would have been refused by
    the books: its vendor's number stood on another bill when the agent
    proposed it. The email's own bill, which a person recorded after the
    rejection, is no such bill. One statement."""
    rejected = [bill for bill in bills if bill.proposal.status == "rejected"]
    named = {
        bill.coding.email_id: (
            UUID(bill.proposal.payload["vendor_id"]),
            bill.proposal.payload["invoice_number"],
        )
        for bill in rejected
    }
    standing = {
        (vendor_id, number): (bill_id, created_at)
        for bill_id, vendor_id, number, created_at in VendorBill.objects.filter(
            vendor_id__in=asked({vendor_id for vendor_id, _ in named.values()}),
            invoice_number__in={number for _, number in named.values()} or {""},
        ).values_list("id", "vendor_id", "invoice_number", "created_at")
    }
    refused = set()
    for bill in rejected:
        email_id = bill.coding.email_id
        other = standing.get(named[email_id])
        own = booked.get(email_id)
        if (
            other is not None
            and (own is None or own.id != other[0])
            and other[1] <= bill.proposal.created_at
        ):
            refused.add(email_id)
    return frozenset(refused)


def _sum_out(
    made_by: MadeBy, found: Sequence[_Found], refused: Sequence[_Bill]
) -> dict[str, Any]:
    """The numbers of the bills a real model read, or of the stand-in's."""
    of = [one for one in found if _made_by(one.bill.coding.model) == made_by]
    then_right = [one for one in of if one.why == "turned_down_then_right"]
    wrong = [one for one in of if one.why != "turned_down_then_right"]
    reported = [one for one in wrong if one.why == "reported"]
    return {
        "made_by": made_by,
        "total": len(wrong),
        "total_cents": sum(one.amount_cents for one in wrong),
        "reported": len(reported),
        "reported_cents": sum(one.amount_cents for one in reported),
        "then_right": len(then_right),
        "then_right_cents": sum(one.amount_cents for one in then_right),
        "refused_anyway": sum(
            1 for bill in refused if _made_by(bill.coding.model) == made_by
        ),
    }


def _on_auto_out(
    bills: Sequence[_Bill], booked: dict[UUID, VendorBill]
) -> dict[str, Any]:
    """The bills people found wrong or turned down, picked for a check or
    not: a list and no rate. Five statements."""
    refused = _refused_anyway(bills, booked)
    found = [
        one
        for one in map(_found, bills)
        if one is not None and one.bill.coding.email_id not in refused
    ]
    found.sort(key=lambda one: (one.at, one.bill.coding.id), reverse=True)
    shown = found[:LIST_LIMIT]
    # What a person wrote when rejecting is kept in the audit entry alone.
    reasons: dict[UUID | None, str | None] = {
        proposal_id: payload.get("reason")
        for proposal_id, payload in AuditEntry.objects.filter(
            command_name="reject_proposal",
            outcome="executed",
            proposal_id__in=asked(one.bill.proposal.id for one in shown),
        ).values_list("proposal_id", "payload")
    }
    payloads = [one.bill.proposal.payload for one in shown]
    associations = dict(
        Association.objects.filter(
            pk__in=asked({UUID(payload["association_id"]) for payload in payloads})
        ).values_list("id", "name")
    )
    vendors = dict(
        Vendor.objects.filter(
            pk__in=asked({UUID(payload["vendor_id"]) for payload in payloads})
        ).values_list("id", "name")
    )
    labels = audit_api.staff_labels(
        asked({one.staff_id for one in shown if one.staff_id is not None})
    )

    def row(one: _Found) -> dict[str, Any]:
        payload = one.bill.proposal.payload
        vendor_id = UUID(payload["vendor_id"])
        association_id = UUID(payload["association_id"])
        if one.why in ("turned_down", "turned_down_then_right"):
            reason = reasons.get(one.bill.proposal.id)
        elif one.why == "reported" and one.bill.mistake is not None:
            reason = one.bill.mistake.note
        else:
            reason = None
        return {
            "email_id": one.bill.coding.email_id,
            "subject": one.bill.coding.email.subject,
            "vendor": {"id": vendor_id, "name": vendors[vendor_id]},
            "association": {
                "id": association_id,
                "name": associations[association_id],
            },
            "amount_cents": one.amount_cents,
            "why": one.why,
            "fields": one.fields,
            "reason": reason or None,
            "by": "staff"
            if one.staff_id is None
            else labels.get(one.staff_id, "staff"),
            "on": _day(one.at),
            "made_by": _made_by(one.bill.coding.model),
            "model": one.bill.coding.model,
            "prompt_version": one.bill.coding.prompt_version,
        }

    return {
        "bills": [row(one) for one in shown],
        "sums": [
            _sum_out(
                made_by,
                found,
                [bill for bill in bills if bill.coding.email_id in refused],
            )
            for made_by in _MADE_BY
        ],
    }


# --- What became of each kind of proposal -----------------------------------------------


@dataclass
class _Counts:
    """What became of the proposals of one kind and one version."""

    statuses: Counter[str] = field(default_factory=Counter)
    # Rejected ones that were carried out after a change, and with no
    # change: neither is counted as rejected.
    changed: int = 0
    as_drafted: int = 0


_Kind = dict[AnyVersion, _Counts]


def _by_version(rows: QuerySet[Any], model: str, prompt_version: str) -> _Kind:
    """The proposals some rows name, by version and by status: one
    statement."""
    kind: _Kind = {}
    for name, wording, status, count in (
        rows.filter(proposal__isnull=False)
        .order_by()
        .values_list(model, prompt_version, "proposal__status")
        .annotate(count=Count("id"))
    ):
        kind.setdefault((name, wording), _Counts()).statuses[status] += count
    return kind


def _invoices() -> _Kind:
    """A rejected bill whose email a person then recorded the bill of by
    hand was carried out after a change, as on the agent's card."""
    kind: _Kind = {}
    for model, wording, status, handled, count in (
        InvoiceCoding.objects.filter(proposal__isnull=False)
        .order_by()
        .values_list(
            "model",
            "prompt_version",
            "proposal__status",
            "email__emailhandling__kind",
        )
        .annotate(count=Count("id"))
    ):
        counts = kind.setdefault((model, wording), _Counts())
        counts.statuses[status] += count
        if status == "rejected" and handled == "recorded_by_hand":
            counts.changed += count
    return kind


def _questionnaires() -> _Kind:
    """Two statements, the second for the rejected drafts whose
    questionnaire was finalized: changed, or with the draft's own answers."""
    kind = _by_version(QuestionnaireDraft.objects.all(), "model", "prompt_version")
    for model, wording, drafted, finalized in QuestionnaireDraft.objects.filter(
        proposal__status="rejected",
        questionnaire__questionnaireanswersheet__isnull=False,
    ).values_list(
        "model",
        "prompt_version",
        "proposal__payload__answers",
        "questionnaire__questionnaireanswersheet__answers",
    ):
        counts = kind[(model, wording)]
        if answers_changed(drafted, finalized):
            counts.changed += 1
        else:
            counts.as_drafted += 1
    return kind


def _owner_replies() -> _Kind:
    """A rejected draft whose email a person replied to is counted as
    changed, as on the agent's card."""
    kind: _Kind = {}
    for model, wording, status, handled, count in (
        OwnerReplyDraft.objects.filter(proposal__isnull=False)
        .order_by()
        .values_list(
            "model",
            "prompt_version",
            "proposal__status",
            "email__owneremailhandling__kind",
        )
        .annotate(count=Count("id"))
    ):
        counts = kind.setdefault((model, wording), _Counts())
        counts.statuses[status] += count
        if status == "rejected" and handled == "replied":
            counts.changed += count
    return kind


# The proposals the steps of the close agent's preparations name, by their
# command and status, as the agent's card reads them. It runs inside the
# company's fence and filters by nothing of its own.
_CLOSE_STEPS_SQL = """
SELECT proposal.command_name, proposal.status, count(*)
  FROM close_preparation AS preparation
 CROSS JOIN LATERAL jsonb_array_elements(preparation.steps) AS step (named)
  JOIN proposal ON proposal.id = (step.named ->> 'proposal_id')::uuid
 GROUP BY proposal.command_name, proposal.status
"""


def _close_steps() -> dict[str, _Kind]:
    kinds: dict[str, _Kind] = defaultdict(lambda: {NO_MODEL: _Counts()})
    with connection.cursor() as cursor:
        cursor.execute(_CLOSE_STEPS_SQL)
        for command, status, count in cursor.fetchall():
            kinds[str(command)][NO_MODEL].statuses[str(status)] += int(count)
    return kinds


# The proposals the Onboarding agent's readings name, one for each group of
# rules, by the reading's version and by status, as the agent's card reads
# them. It runs inside the company's fence and filters by nothing of its own.
_SHEET_GROUPS_SQL = """
SELECT reading.model, reading.prompt_version, proposal.status, count(*)
  FROM sheet_reading AS reading
 CROSS JOIN LATERAL jsonb_each_text(reading.proposals) AS named (grouping, id)
  JOIN proposal ON proposal.id = named.id::uuid
 GROUP BY reading.model, reading.prompt_version, proposal.status
"""


def _sheet_groups() -> _Kind:
    kind: _Kind = {}
    with connection.cursor() as cursor:
        cursor.execute(_SHEET_GROUPS_SQL)
        for model, wording, status, count in cursor.fetchall():
            counts = kind.setdefault((str(model), str(wording)), _Counts())
            counts.statuses[str(status)] += int(count)
    return kind


def _with_no_model(rows: QuerySet[Any], status: str) -> _Kind:
    """The proposals of a kind whose rows name no model: always one row."""
    counts = _Counts()
    for value, count in rows.order_by().values_list(status).annotate(count=Count("id")):
        counts.statuses[value] += count
    return {NO_MODEL: counts}


@dataclass(frozen=True)
class _KindOf:
    """One of the 14 kinds: whose it is, its command, its version in use,
    and whether its rows tell a change from a rejection."""

    record: str
    command: str
    running: Callable[[], AnyVersion | None]
    tells_changes: bool = False


def _code() -> AnyVersion:
    return NO_MODEL


# In the order of the agents' cards. The Onboarding agent has no setting
# that names a model, so none of its versions is in use.
_KINDS = (
    _KindOf("invoice_coding", "record_vendor_invoice", running_invoice_version, True),
    _KindOf(
        "questionnaire_draft",
        "finalize_lender_questionnaire",
        lambda: _running(settings.LENDER_AGENT_MODEL, CURRENT_LENDER_PROMPT.version),
        True,
    ),
    _KindOf(
        "board_report_draft",
        "make_board_packet",
        lambda: _running(settings.REPORT_AGENT_MODEL, CURRENT_REPORT_PROMPT.version),
    ),
    _KindOf("close_preparation", "match_bank_statement", _code),
    _KindOf("close_preparation", "record_bank_item", _code),
    _KindOf("close_preparation", "reconcile_bank_account", _code),
    _KindOf("close_preparation", "close_period", _code),
    _KindOf(
        "photograph_reading",
        "record_inspection_finding",
        lambda: _running(
            settings.INSPECTION_AGENT_MODEL, CURRENT_INSPECTION_PROMPT.version
        ),
    ),
    _KindOf("photograph_reading", "close_violation", _code),
    _KindOf("photograph_reading", "make_violation_notice", _code),
    _KindOf(
        "owner_reply_draft",
        "finalize_owner_reply",
        lambda: _running(
            settings.OWNER_REPLY_AGENT_MODEL, CURRENT_OWNER_REPLY_PROMPT.version
        ),
        True,
    ),
    _KindOf(
        "assistant_reading",
        "post_assistant_answer",
        lambda: _running(
            settings.HOMEOWNER_ASSISTANT_MODEL, CURRENT_HOMEOWNER_PROMPT.version
        ),
    ),
    _KindOf(
        "architectural_reading",
        "record_architectural_decide_by_day",
        lambda: _running(
            settings.ARCHITECTURAL_AGENT_MODEL, CURRENT_ARCHITECTURAL_PROMPT.version
        ),
    ),
    _KindOf("sheet_reading", "record_association_rules", lambda: None),
)


def _auto(command: str) -> Auto:
    """Whether the agent could act alone: read from the command, which says
    that an agent never carries it out, and otherwise what its runner does."""
    if not get_command(command).agent_may_execute:
        return "only_proposes"
    return "not_yet" if command == "record_vendor_invoice" else "runner_refuses"


def _measured_out(command: str, running: AnyVersion | None) -> dict[str, Any] | None:
    if running is None or running[0] is None or running[1] is None:
        return None
    found = measured(MEASUREMENTS.get(command, ()), running[0], running[1])
    if found is None:
        return None
    missed = found.missed_since
    return {
        "on": found.passed.on,
        "model": found.passed.model,
        "prompt_version": found.passed.prompt_version,
        "right": found.passed.right,
        "of": found.passed.of,
        "missed_since": None
        if missed is None
        else {"on": missed.on, "prompt_version": missed.prompt_version},
    }


def _kinds_out() -> list[dict[str, Any]]:
    """What became of the proposals of each kind, by version: twelve
    statements. The counts of an agent's kinds add up to its card's, but
    for the notices of a violation, which no card counts."""
    counted: dict[str, _Kind] = {
        "record_vendor_invoice": _invoices(),
        "finalize_lender_questionnaire": _questionnaires(),
        "make_board_packet": _by_version(
            BoardReportDraft.objects.all(), "model", "prompt_version"
        ),
        "record_inspection_finding": _by_version(
            PhotographReadingProposal.objects.all(),
            "reading__model",
            "reading__prompt_version",
        ),
        "close_violation": _with_no_model(
            ViolationClosingProposal.objects.all(), "proposal__status"
        ),
        "make_violation_notice": _with_no_model(
            Proposal.objects.filter(command_name=NOTICE_COMMAND), "status"
        ),
        "finalize_owner_reply": _owner_replies(),
        "post_assistant_answer": _by_version(
            AssistantReading.objects.all(), "model", "prompt_version"
        ),
        "record_architectural_decide_by_day": _by_version(
            ArchitecturalReading.objects.all(), "model", "prompt_version"
        ),
        "record_association_rules": _sheet_groups(),
    }
    steps = _close_steps()
    kinds = []
    for kind in _KINDS:
        running = kind.running()
        of_kind = (
            steps[kind.command]
            if kind.record == "close_preparation"
            else counted[kind.command]
        )
        kinds.append(
            {
                "agent": RECORD_AGENT_NAMES[kind.record],
                "command": kind.command,
                "auto": _auto(kind.command),
                "versions": [
                    {
                        "model": version[0],
                        "prompt_version": version[1],
                        "by": _by(version),
                        "running": version == running,
                        "waiting": counts.statuses["pending"],
                        "as_proposed": counts.statuses["approved"] + counts.as_drafted,
                        "changed": counts.changed if kind.tells_changes else None,
                        "rejected": counts.statuses["rejected"]
                        - counts.changed
                        - counts.as_drafted,
                    }
                    for version in _in_order(of_kind, running)
                    for counts in [of_kind[version]]
                ],
                "measured": _measured_out(kind.command, running),
            }
        )
    return kinds


@router.get(
    "/agent-track-record", auth=StaffSessionAuth(), response=AgentTrackRecordOut
)
def agent_track_record(request: StaffRequest) -> dict[str, Any]:
    """The checks of what the invoice agent read, by version; the bills
    people found wrong or turned down; and what became of each kind of
    proposal. It needs a staff session and no role, and writes nothing."""
    bills = _bills()
    booked = checks.booked_bills(
        bill.coding.email_id
        for bill in bills
        if bill.rulings or bill.proposal.status == "rejected"
    )
    return {
        "checks": _checks_out(bills, booked),
        "on_auto": _on_auto_out(bills, booked),
        "kinds": _kinds_out(),
    }
