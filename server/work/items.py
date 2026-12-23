"""The work items: the things that wait for a person, each worked out from
rows that exist (docs/specs/m2-2-work-in-view.md).

There are fourteen kinds:

    proposal           a proposal whose status is `pending`, but for one of the
                       invoice agent's whose answer is hidden until a person
                       has checked it
    invoice_email      an invoice email whose status is `new` or
                       `needs_person`
    bill_to_approve    a vendor bill whose status is `open`
    bill_to_pay        a vendor bill whose status is `approved`
    bank_to_reconcile  a bank statement of an open month with no
                       reconciliation, or whose latest one is not current
    month_to_close     an association's earliest open month, when the
                       association has at least one bank account and each
                       of them has a statement for that month whose latest
                       reconciliation is current
    packet_to_make     an association's latest closed month, when no packet
                       exists for it
    violation_to_notice  a violation that is not closed and has no notice
    photograph_to_look_at  a photograph whose state is `needs_person`
    owner_email        an owner's email a person writes the reply to: one
                       whose status is `new` or `needs_person`
                       (docs/specs/m4-2-1-owner-emails.md). An email whose
                       status is `drafted` waits as its proposal
                       (docs/specs/m4-2-2-owner-reply-agent.md)
    owner_question     a question an owner asked in the portal that a person
                       has to answer (docs/specs/m4-3-homeowner-assistant.md)
    vendor_submission  an invoice a vendor sent from its portal that no
                       person has finished
                       (docs/specs/m3-6-a-vendor-sends-an-invoice.md)
    architectural_request  an owner's request to change the outside of a
                       home whose status is `waiting`
                       (docs/specs/m2-3-architectural-requests.md)
    bill_to_check      a bill the invoice agent read that was picked for a
                       blind check and waits for it
                       (docs/specs/a1-agent-track-record.md)

An item is one thing, but for the bills: the bills of one state of one
association are one line, which says how many they are
(docs/specs/u4-what-waits-first.md) and what they come to, `total_cents`
(docs/specs/u5-rows-that-name-the-thing.md), and the day the first of them
is due, `due`, by the one rule of `ledger/due.py`
(docs/specs/w1-when-it-is-due.md). The violations of one association that
wait for a notice are one line too, which holds their count and nothing
else (docs/specs/m4-7-1-inspections.md). The photographs of one round that
need a person are one line as well, which holds their count and the day
the round was walked (docs/specs/m4-7-2-photograph-reading.md). The
bills to check are one line for the whole company, which holds how many
they are and nothing else: an association beside one would give a part of
the hidden answer away. The proposal of a questionnaire's draft
holds a `due` too: the questionnaire's return-by day, while the
questionnaire is not finished. An architectural request holds one as well,
the day it is to be decided by, where a person recorded one. An item's
target holds what the address of its page needs: ids, a month and a status,
and nothing else. A proposal's item carries its thing, what its stored command and payload
name, by the one rule of `audit/things.py`.

An item is not stored and has no state of its own: it is there while its
rows say so. Nothing here writes a row.

The statuses an item rests on are each worked out by the app that
owns them, and by nothing here: a bill's by `ledger/status.py`, whether a
reconciliation is current by the same module, an email's by
`agents/api.py`, a violation's and a photograph's state by
`inspections/status.py`, and an owner's email's by
`correspondence/status.py`. An owner's question asked in the portal is new
or needs a person by the one rule of `assistant/status.py`, and an invoice a vendor sent
waits by the one rule of `vendorportal/submissions.py`. An architectural
request waits by the one rule of `architectural/status.py`, and the day it
is to be decided by is that of `architectural/due.py`.
`month_to_close` says a month looks ready; `close_period` still decides.

Every query runs inside the company's fence and filters by nothing of its
own to keep companies apart. The number of queries does not grow with the
number of associations: what grows it is the number of statements of open
months that have a reconciliation, since whether one is current is worked
out for each of those, and for no other statement.
"""

import datetime
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from django.db import connection, models
from django.db.models import Count, F, OuterRef, Q, QuerySet, Subquery
from django.db.models.functions import TruncDate

from actions.models import Agent, Proposal
from agents import checks
from agents.api import emails_with_status, questionnaires_not_finished
from agents.models import (
    BoardReportDraft,
    ClosePreparation,
    InboundEmail,
    InvoiceCoding,
    LenderQuestionnaire,
    QuestionnaireDraft,
)
from architectural import due as decide_by_day
from architectural.models import ArchitecturalRequest
from architectural.status import requests_not_finished
from assistant.models import OwnerQuestion
from assistant.status import owner_questions_to_answer
from audit.things import Call, Thing, things_of
from correspondence.models import OwnerEmail, OwnerReplyDraft
from correspondence.status import owner_emails_to_answer
from inspections.models import NEEDS_PERSON
from inspections.status import (
    CLOSING_COMMAND,
    FINDING_COMMAND,
    NOTICE_COMMAND,
    PHOTOGRAPH_WAITING_SQL,
    TO_NOTICE,
    VIOLATION_STATUS_JOINS,
    VIOLATION_WAITING_SQL,
    not_withdrawn_sql,
)
from ledger import bank, due
from ledger.models import BankAccount, BankReconciliation, BankStatement, Period
from ledger.status import (
    BILL_STATUS_JOINS,
    BILL_STATUS_SQL,
    reconciliation_is_current,
)
from packets.models import BoardPacket
from vendorportal.models import VendorSubmission
from vendorportal.submissions import submissions_not_finished

# The violations that wait for a notice.
VIOLATION_TO_NOTICE = "violation_to_notice"
# The photographs of a round that need a person
# (docs/specs/m4-7-2-photograph-reading.md).
PHOTOGRAPH_TO_LOOK_AT = "photograph_to_look_at"
# The owners' emails a person writes the reply to
# (docs/specs/m4-2-1-owner-emails.md, docs/specs/m4-2-2-owner-reply-agent.md).
OWNER_EMAIL = "owner_email"
# The questions owners asked in the portal that no person has finished
# (docs/specs/m4-3-homeowner-assistant.md).
OWNER_QUESTION = "owner_question"

# The invoices vendors sent from their portal that no person has finished
# (docs/specs/m3-6-a-vendor-sends-an-invoice.md).
VENDOR_SUBMISSION = "vendor_submission"

# The owners' requests to change the outside of a home that wait for a
# decision (docs/specs/m2-3-architectural-requests.md).
ARCHITECTURAL_REQUEST = "architectural_request"

# The bills picked for a blind check that nobody has checked
# (docs/specs/a1-agent-track-record.md).
BILL_TO_CHECK = "bill_to_check"

# The fourteen kinds, in the order the queue gives them.
KINDS = (
    "proposal",
    "invoice_email",
    "bill_to_approve",
    "bill_to_pay",
    "bank_to_reconcile",
    "month_to_close",
    "packet_to_make",
    VIOLATION_TO_NOTICE,
    PHOTOGRAPH_TO_LOOK_AT,
    OWNER_EMAIL,
    OWNER_QUESTION,
    VENDOR_SUBMISSION,
    ARCHITECTURAL_REQUEST,
    BILL_TO_CHECK,
)

# How many items of a kind the queue holds. The count beside them is exact.
QUEUE_LIMIT = 20

# The status of a bill that each of the two kinds of bill is.
_BILL_KINDS = {"bill_to_approve": "open", "bill_to_pay": "approved"}
# The kinds whose items are lines: one for each association that has a bill
# of the kind's state, or a violation that waits for a notice, with how
# many, and one for each round that has a photograph that needs a person.
# The queue's endpoint puts the lines of the bills by the day their first
# bill is due and then by their associations' names; a line of violations
# has no day, and stands by its association's name; and a line of
# photographs stands by its association's name and then by the day its
# round was walked. The bills to check are one line, of no association.
LINE_KINDS = (
    *_BILL_KINDS,
    VIOLATION_TO_NOTICE,
    PHOTOGRAPH_TO_LOOK_AT,
    BILL_TO_CHECK,
)
# The three commands whose proposals are decided on the Inspections page,
# whoever made them: a proposed finding on its photograph, and a proposed
# closing and a proposed notice on their violation
# (docs/specs/s3-a-violation-followed.md).
_INSPECTION_COMMANDS = (FINDING_COMMAND, CLOSING_COMMAND, NOTICE_COMMAND)
# The email statuses that wait for a person. An email whose coding has a
# pending proposal is `proposed`: it is the item of that proposal and not
# an item of its own.
_EMAIL_STATUSES = ("new", "needs_person")


@dataclass(frozen=True)
class Scope:
    """Whose work is asked for."""

    # The associations whose items are held; None for every association of
    # the company.
    association_ids: frozenset[UUID] | None
    # Whether the items of no association are held.
    unplaced: bool


@dataclass(frozen=True)
class Item:
    """One thing that waits for a person: names and values, and no
    sentence. The page words it."""

    kind: str
    # The item's place in its kind: oldest date first, then by this id,
    # which is the id of the row the item is. A line of bills has no date,
    # and its id is its association's: the lines stand by the day their
    # first bill is due and then by name. The one line of the bills to
    # check has the company's id, which orders nothing. The proposals and the
    # architectural requests that have a `due` stand before those that have
    # none.
    date: datetime.date | None
    row_id: UUID
    # None for an item of no association.
    association_id: UUID | None
    title: str | None
    # The page of the target, and what its address needs beside the
    # association.
    page: str
    agent: str | None = None
    reason: str | None = None
    # Written YYYY-MM.
    period: str | None = None
    reconciliation: str | None = None
    # How many things the item stands for: 1, but for a line of bills.
    count: int = 1
    # The month the target's address needs, written YYYY-MM. It is the
    # item's own month, but for a drafted report's proposal, whose own
    # month stays unsaid.
    target_period: str | None = None
    bank_account_id: UUID | None = None
    status: str | None = None
    # The questionnaire a proposal's draft is of, for the page `questionnaire`.
    questionnaire_id: UUID | None = None
    # The email an item is, or the email a proposal's coding is of, for the
    # page `invoices`; and the owner's email an item is, for the page
    # `owner_email`.
    email_id: UUID | None = None
    # What a proposal's stored command and payload name; None for every
    # other kind of work, and for a proposal that names nothing.
    thing: Thing | None = None
    # What the bills of a line come to, in cents, or the amount a vendor
    # typed for an invoice it sent; None for every other item.
    total_cents: int | None = None
    # The day the item is due by: for a line of bills the earliest due day
    # among its bills, by the one rule of `ledger/due.py`; for the proposal
    # of a questionnaire's draft that questionnaire's return-by day, while
    # the questionnaire is not finished and has one; for an architectural
    # request the day it is to be decided by, by the one rule of
    # `architectural/due.py`, where one is recorded; None for every other
    # item. No day of today is read for it, and nothing here says whether
    # it is past.
    due: datetime.date | None = None
    # For the page `inspections`: the round a line of photographs leads to,
    # the photograph in its round a proposed finding is decided on, or the
    # violation a proposed closing or a proposed notice is decided on. None
    # for every other item.
    round_id: UUID | None = None
    photograph_id: UUID | None = None
    violation_id: UUID | None = None
    # The question an owner asked in the portal, for the page
    # `owner_question`. None for every other item.
    question_id: UUID | None = None
    # The invoice a vendor sent, for the page `vendor_submission`. None for
    # every other item.
    submission_id: UUID | None = None
    # The request to change a home, for the page `architectural_request`.
    # None for every other item.
    architectural_request_id: UUID | None = None


@dataclass(frozen=True)
class KindItems:
    """One kind of the queue: how many items it has, and its first few."""

    kind: str
    count: int
    items: tuple[Item, ...]


@dataclass(frozen=True)
class Tally:
    """The items of a scope, counted."""

    # For each association that has any item: how many of each kind.
    by_association: dict[UUID, Counter[str]]
    # How many items belong to no association.
    unplaced: int
    # The same items, by kind: the proposals of no association, the invoice
    # emails that wait, the owners' emails that are not finished, the
    # invoices vendors sent for an association they typed, and the bills to
    # check, whose association is hidden with them. Its
    # figures add up to `unplaced`.
    unplaced_by_kind: Counter[str]
    # For each association that has a month: its latest closed month,
    # written YYYY-MM, or None when none is closed. An association that is
    # not here has no books.
    closed_through: dict[UUID, str | None]


def month_label(first_day: datetime.date) -> str:
    """A month as it is written everywhere: YYYY-MM."""
    return first_day.isoformat()[:7]


def _of_scope[M: models.Model](rows: QuerySet[M], scope: Scope) -> QuerySet[M]:
    """The rows of a table that has an association, kept to the scope's."""
    if scope.association_ids is None:
        return rows
    return rows.filter(association_id__in=scope.association_ids)


# --- Proposals -----------------------------------------------------------------


def _pending_proposals(scope: Scope) -> QuerySet[Proposal]:
    """The proposals that wait for a decision: those of the scope's
    associations, and those of no association when the scope holds them.
    One whose answer is hidden until a person has checked it is none of
    them, whatever the scope: its association is a part of the answer. The
    rule is `agents/checks.py`'s."""
    rows = Proposal.objects.filter(~checks.covered_proposals(), status="pending")
    if scope.association_ids is None:
        return rows if scope.unplaced else rows.filter(association_id__isnull=False)
    wanted = Q(association_id__in=scope.association_ids)
    if scope.unplaced:
        wanted |= Q(association_id__isnull=True)
    return rows.filter(wanted)


def _proposal_counts(scope: Scope) -> Counter[UUID | None]:
    """How many proposals wait, by association; None is no association."""
    return Counter(
        {
            row["association_id"]: row["waiting"]
            for row in _pending_proposals(scope)
            .values("association_id")
            .annotate(waiting=Count("id"))
        }
    )


def _first_proposals(scope: Scope) -> list[Item]:
    """The first proposals that wait: those with a `due` first, the
    earliest first, and then, as before, by the day proposed and by id. So
    proposals none of which has a `due` stand as they stood. It is one
    statement."""
    # The return-by day of the questionnaire a proposal's draft is of, read
    # through the draft. A questionnaire is kept only while it is not
    # finished, by the one rule of `agents/api.py`: a proposal left behind
    # by a questionnaire a person finalized by hand has no `due`, so that
    # nothing finished is marked. A draft is of one questionnaire and names
    # one proposal, so the subquery holds one row at most.
    return_by = Subquery(
        LenderQuestionnaire.objects.filter(
            questionnaires_not_finished(),
            questionnairedraft__proposal_id=OuterRef("pk"),
        ).values("return_by")[:1]
    )
    proposals = list(
        _pending_proposals(scope)
        .annotate(day=TruncDate("created_at"), due=return_by)
        .order_by(F("due").asc(nulls_last=True), "day", "id")[:QUEUE_LIMIT]
    )
    agents = dict(
        Agent.objects.filter(
            pk__in={proposal.proposed_by_agent_id for proposal in proposals}
        ).values_list("id", "name")
    )
    # Where each is decided, by the row of an agent that names it, looked
    # for in this order. A proposal that came of an invoice email is decided
    # in the inbox, on that email; the proposal of a questionnaire's draft
    # on that questionnaire's page; the proposal of a drafted report on the
    # drafted reports of its association, at the draft's month; and a step
    # of a prepared close at the close desk of its association. The
    # proposal of a drafted reply to an owner's email is decided on that
    # email, on the page of the owners' emails. A proposed
    # finding and a proposed closing are decided on the Inspections page,
    # whoever made them: they are known by their command, and their target
    # is their thing's, the photograph in its round or the violation. One
    # that none of these names is decided on no page, and its target is the
    # audit log.
    ids = [proposal.id for proposal in proposals]
    emails = dict(
        InvoiceCoding.objects.filter(proposal_id__in=ids).values_list(
            "proposal_id", "email_id"
        )
    )
    questionnaires = dict(
        QuestionnaireDraft.objects.filter(proposal_id__in=ids).values_list(
            "proposal_id", "questionnaire_id"
        )
    )
    report_months = dict(
        BoardReportDraft.objects.filter(proposal_id__in=ids).values_list(
            "proposal_id", "period__first_day"
        )
    )
    # The owner's email each drafted reply's proposal is of, by the row of
    # the Owner reply agent's draft that names the proposal.
    owner_emails = dict(
        OwnerReplyDraft.objects.filter(proposal_id__in=ids).values_list(
            "proposal_id", "email_id"
        )
    )
    # The steps of the preparations of these proposals' associations, read
    # with one statement, however many preparations there are. A step keeps
    # its proposal's id as text.
    steps_of_closes = {
        step["proposal_id"]
        for steps in ClosePreparation.objects.filter(
            association_id__in={
                proposal.association_id
                for proposal in proposals
                if proposal.association_id is not None
            }
        ).values_list("steps", flat=True)
        for step in steps
    }
    # What each proposal is about: the thing of its stored command and
    # payload, by the one rule, whose tables are each read once for the
    # proposals shown.
    things = things_of(
        [Call(proposal.command_name, proposal.payload) for proposal in proposals]
    )

    def page_of(proposal: Proposal) -> str:
        if proposal.id in emails:
            return "invoices"
        if proposal.id in questionnaires:
            return "questionnaire"
        if proposal.id in report_months:
            return "board-reports"
        if str(proposal.id) in steps_of_closes:
            return "close"
        if proposal.id in owner_emails:
            return "owner_email"
        # An answer the assistant proposed is decided on its question's page,
        # and is known by its command too.
        if proposal.command_name == "post_assistant_answer":
            return "owner_question"
        # A day the agent proposed for a request to change a home is recorded
        # or dismissed on the request's page. It stands beside the request's
        # own item: a day to record and a decision to record are two things.
        if proposal.command_name == "record_architectural_decide_by_day":
            return "architectural_request"
        # A group of rules the agent proposed is confirmed or dismissed on
        # the association's rule sheet.
        if proposal.command_name == "record_association_rules":
            return "rule_sheet"
        # A proposed finding, a proposed closing and a proposed notice are
        # known by their command, whoever made them: no agent's row is asked.
        if proposal.command_name in _INSPECTION_COMMANDS:
            return "inspections"
        return "audit"

    def of_thing(page: str, thing: Thing | None, name: str) -> UUID | None:
        """An id of the thing's own target, for a proposal that is decided
        on the Inspections page, on an owner's question's or on a request's
        to change a home: the item's work target is its thing's, the
        photograph in its round, the violation, the question or the
        request."""
        if (
            page not in ("inspections", "owner_question", "architectural_request")
            or thing is None
            or thing.target is None
        ):
            return None
        value: UUID | None = getattr(thing.target, name)
        return value

    return [
        Item(
            kind="proposal",
            date=proposal.created_at.astimezone(datetime.UTC).date(),
            row_id=proposal.id,
            association_id=proposal.association_id,
            title=proposal.command_name,
            page=page,
            agent=agents[proposal.proposed_by_agent_id],
            target_period=month_label(report_months[proposal.id])
            if page == "board-reports"
            else None,
            questionnaire_id=questionnaires[proposal.id]
            if page == "questionnaire"
            else None,
            email_id=emails[proposal.id]
            if page == "invoices"
            else owner_emails[proposal.id]
            if page == "owner_email"
            else None,
            thing=thing,
            due=proposal.due,
            round_id=of_thing(page, thing, "round_id"),
            photograph_id=of_thing(page, thing, "photograph_id"),
            violation_id=of_thing(page, thing, "violation_id"),
            question_id=of_thing(page, thing, "question_id"),
            architectural_request_id=of_thing(page, thing, "architectural_request_id"),
        )
        for proposal, thing in zip(proposals, things, strict=True)
        for page in [page_of(proposal)]
    ]


# --- The bills to check ---------------------------------------------------------


def _check_lines(waiting: dict[UUID, int]) -> list[Item]:
    """The one line of the bills picked for a blind check that nobody has
    checked, or none. It names no association and no email: the Track
    record page lists them. Its id is the company's, which every item needs
    and no page is sent."""
    return [
        Item(
            kind=BILL_TO_CHECK,
            date=None,
            row_id=company_id,
            association_id=None,
            title=None,
            page="track_record",
            count=count,
        )
        for company_id, count in waiting.items()
    ]


# --- Invoice emails ------------------------------------------------------------


def _waiting_emails() -> QuerySet[InboundEmail]:
    """The emails that wait for a person. An email has no association."""
    waiting = Q()
    for status in _EMAIL_STATUSES:
        waiting |= emails_with_status(status)
    return InboundEmail.objects.filter(waiting)


def _first_emails() -> list[Item]:
    emails = list(_waiting_emails().order_by("received_date", "id")[:QUEUE_LIMIT])
    # The reason of each one's coding; an email not coded yet has none.
    reasons = dict(
        InvoiceCoding.objects.filter(
            email_id__in=[email.id for email in emails]
        ).values_list("email_id", "reason")
    )
    return [
        Item(
            kind="invoice_email",
            date=email.received_date,
            row_id=email.id,
            association_id=None,
            title=email.subject or None,
            page="invoices",
            reason=reasons.get(email.id),
            email_id=email.id,
        )
        for email in emails
    ]


# --- Owners' emails --------------------------------------------------------------


def _waiting_owner_emails() -> QuerySet[OwnerEmail]:
    """The owners' emails a person writes the reply to, by the one rule of
    `correspondence/status.py`: those the Owner reply agent has made
    nothing of, and those whose draft needs a person. A drafted email is
    not among them: it waits as its proposal. An owner's email has no
    association."""
    return OwnerEmail.objects.filter(owner_emails_to_answer())


def _first_owner_emails() -> list[Item]:
    """The first of them, oldest received day first and then by id: one
    statement. An item's title is the email's subject, and none where it
    is empty; nothing of its text or of its sender's line is read."""
    return [
        Item(
            kind=OWNER_EMAIL,
            date=received_date,
            row_id=email_id,
            association_id=None,
            title=subject or None,
            page="owner_email",
            email_id=email_id,
        )
        for email_id, received_date, subject in _waiting_owner_emails()
        .order_by("received_date", "id")
        .values_list("id", "received_date", "subject")[:QUEUE_LIMIT]
    ]


# --- Owners' questions -----------------------------------------------------------


def _waiting_owner_questions(scope: Scope) -> QuerySet[OwnerQuestion]:
    """The questions of the scope's associations that a person has
    to answer, by the one rule of `assistant/status.py`. A question belongs
    to the association of the home it is about."""
    return _of_scope(OwnerQuestion.objects.filter(owner_questions_to_answer()), scope)


def _owner_question_counts(scope: Scope) -> Counter[UUID]:
    """How many of them wait, by association: one statement."""
    return Counter(
        {
            row["association_id"]: row["waiting"]
            for row in _waiting_owner_questions(scope)
            .values("association_id")
            .annotate(waiting=Count("id"))
        }
    )


def _first_owner_questions(scope: Scope) -> list[Item]:
    """The first of them, oldest day first and then by id: one statement.
    An item's title is the label of the home. Nothing of the question's
    text or of who asked is read."""
    return [
        Item(
            kind=OWNER_QUESTION,
            date=asked_on,
            row_id=question_id,
            association_id=association_id,
            title=label,
            page="owner_question",
            question_id=question_id,
        )
        for question_id, asked_on, association_id, label in _waiting_owner_questions(
            scope
        )
        .order_by("asked_on", "id")
        .values_list("id", "asked_on", "association_id", "unit__label")[:QUEUE_LIMIT]
    ]


# --- The invoices vendors sent -------------------------------------------------


def _waiting_submissions(scope: Scope) -> QuerySet[VendorSubmission]:
    """The invoices vendors sent that wait for a person, by the one rule of
    `vendorportal/submissions.py`: those of the scope's associations, and
    those whose association the vendor typed where the scope holds the
    items of none."""
    rows = VendorSubmission.objects.filter(submissions_not_finished())
    if scope.association_ids is None:
        return rows if scope.unplaced else rows.filter(association_id__isnull=False)
    wanted = Q(association_id__in=scope.association_ids)
    if scope.unplaced:
        wanted |= Q(association_id__isnull=True)
    return rows.filter(wanted)


def _submission_counts(scope: Scope) -> Counter[UUID | None]:
    """How many of them wait, by association; None is no association: one
    statement."""
    return Counter(
        {
            row["association_id"]: row["waiting"]
            for row in _waiting_submissions(scope)
            .values("association_id")
            .annotate(waiting=Count("id"))
        }
    )


def _first_submissions(scope: Scope) -> list[Item]:
    """The first of them, oldest day first and then by id: one statement.
    An item's title is the vendor's name, and it carries the amount the
    vendor typed. Nothing else the vendor typed is read."""
    return [
        Item(
            kind=VENDOR_SUBMISSION,
            date=sent_on,
            row_id=submission_id,
            association_id=association_id,
            title=vendor_name,
            page="vendor_submission",
            total_cents=amount_cents,
            submission_id=submission_id,
        )
        for (
            submission_id,
            sent_on,
            association_id,
            vendor_name,
            amount_cents,
        ) in _waiting_submissions(scope)
        .order_by("sent_on", "id")
        .values_list("id", "sent_on", "association_id", "vendor__name", "amount_cents")[
            :QUEUE_LIMIT
        ]
    ]


# --- Architectural requests ----------------------------------------------------


def _waiting_requests(scope: Scope) -> QuerySet[ArchitecturalRequest]:
    """The requests of the scope's associations that wait for a decision, by
    the one rule of `architectural/status.py`. A request belongs to the
    association of its home."""
    return _of_scope(
        ArchitecturalRequest.objects.filter(requests_not_finished()), scope
    )


def _request_counts(scope: Scope) -> Counter[UUID]:
    """How many of them wait, by association: one statement."""
    return Counter(
        {
            row["association_id"]: row["waiting"]
            for row in _waiting_requests(scope)
            .values("association_id")
            .annotate(waiting=Count("id"))
        }
    )


def _first_requests(scope: Scope) -> list[Item]:
    """The first of them, the first due first and then those with no day,
    oldest first, by the one order of `architectural/due.py`: one
    statement, which reads the day to decide by too. An item's title is the
    label of the home. Nothing of the request's text, of its kind or of who
    sent it is read."""
    return [
        Item(
            kind=ARCHITECTURAL_REQUEST,
            date=sent_on,
            row_id=request_id,
            association_id=association_id,
            title=label,
            page="architectural_request",
            due=decide_by,
            architectural_request_id=request_id,
        )
        for request_id, sent_on, association_id, label, decide_by in _waiting_requests(
            scope
        )
        .annotate(decide_by=decide_by_day.standing_day())
        .order_by(*decide_by_day.FIRST_DUE_FIRST)
        .values_list("id", "sent_on", "association_id", "unit__label", "decide_by")[
            :QUEUE_LIMIT
        ]
    ]


# --- Vendor bills --------------------------------------------------------------

# The bills of one status, counted and summed by association, with the day
# the first of them is due. `{joins}` and `{status}` are the joins and the
# condition of `ledger/status.py`, which name the bill `b`, and `{due_join}`
# and `{due}` the join and the due day of `ledger/due.py`: the count, the
# sum and the first due day are of the same bills, and the statement has no
# condition and no rule of its own.
_BILL_COUNTS_SQL = """
SELECT b.association_id, count(*), sum(b.amount_cents), min({due})
FROM vendor_bill b
{joins}
{due_join}
WHERE TRUE{status}{scope}
GROUP BY b.association_id
"""

_BILL_SCOPE_SQL = " AND b.association_id = ANY(%s::uuid[])"

# One row of the statement above: an association, how many of its bills
# wait in the kind's state, what they come to in cents, and the day the
# first of them is due.
BillRow = tuple[UUID, int, int, datetime.date]


def bill_rows(kind: str, scope: Scope) -> list[BillRow]:
    """The bills of a kind that wait, by association: how many they are,
    what they come to in cents, and the earliest of their due days. It is
    the one statement above, for the bills of the kind's status, and the
    one place its rows are read. The rule of the due day is read on its
    module when this is asked."""
    params: list[Any] = []
    kept = ""
    if scope.association_ids is not None:
        kept = _BILL_SCOPE_SQL
        params.append(sorted(scope.association_ids))
    statement = _BILL_COUNTS_SQL.format(
        joins=BILL_STATUS_JOINS,
        due_join=due.BILL_DUE_JOIN,
        due=due.bill_due_sql(),
        status=BILL_STATUS_SQL[_BILL_KINDS[kind]],
        scope=kept,
    )
    with connection.cursor() as cursor:
        cursor.execute(statement, params)
        return [
            (association_id, int(waiting), int(total_cents), first_due)
            for association_id, waiting, total_cents, first_due in cursor.fetchall()
        ]


def _bill_counts(kind: str, scope: Scope) -> Counter[UUID]:
    """How many bills of a kind wait, by association."""
    return Counter(
        {
            association_id: waiting
            for association_id, waiting, _, _ in bill_rows(kind, scope)
        }
    )


def _bill_lines(kind: str, rows: Sequence[BillRow]) -> list[Item]:
    """The bills of a kind as lines: one for each association that has any,
    with how many, what they come to and the day the first of them is due,
    as the one statement counted, summed and found them. A line names no
    bill: it has no title and no date, and its target is the association's
    bills of that status. The lines come in no order of their own; the
    endpoint puts them by their first due days and then by their
    associations' names, which it reads."""
    return [
        Item(
            kind=kind,
            date=None,
            row_id=association_id,
            association_id=association_id,
            title=None,
            page="bills",
            count=waiting,
            status=_BILL_KINDS[kind],
            total_cents=total_cents,
            due=first_due,
        )
        for association_id, waiting, total_cents, first_due in rows
    ]


# --- The violations that wait for a notice -------------------------------------

# How many violations of each association wait for a notice: one statement,
# which counts by the one rule of `inspections/status.py` and by no
# condition of its own.
_VIOLATION_COUNTS_SQL = """
SELECT v.association_id, count(*)
FROM violation v
{joins}
WHERE TRUE{waiting}{scope}
GROUP BY v.association_id
"""

_VIOLATION_SCOPE_SQL = " AND v.association_id = ANY(%s::uuid[])"

# One row of the statement above: an association, and how many of its
# violations wait for a notice.
ViolationRow = tuple[UUID, int]


def violation_rows(scope: Scope) -> list[ViolationRow]:
    """The violations that wait for a notice, by association: how many
    they are. It is the one statement above, and the one place its rows
    are read."""
    params: list[Any] = []
    kept = ""
    if scope.association_ids is not None:
        kept = _VIOLATION_SCOPE_SQL
        params.append(sorted(scope.association_ids))
    statement = _VIOLATION_COUNTS_SQL.format(
        joins=VIOLATION_STATUS_JOINS, waiting=VIOLATION_WAITING_SQL, scope=kept
    )
    with connection.cursor() as cursor:
        cursor.execute(statement, params)
        return [
            (association_id, int(waiting))
            for association_id, waiting in cursor.fetchall()
        ]


def _violation_lines(rows: Sequence[ViolationRow]) -> list[Item]:
    """The violations that wait for a notice as lines: one for each
    association that has any, with how many, as the one statement counted
    them. A line names no violation and holds its count and nothing else:
    it has no title, no date, no day it is due by and no total. Its target
    is the association's violations of that status."""
    return [
        Item(
            kind=VIOLATION_TO_NOTICE,
            date=None,
            row_id=association_id,
            association_id=association_id,
            title=None,
            page="inspections",
            count=waiting,
            status=TO_NOTICE,
        )
        for association_id, waiting in rows
    ]


# --- The photographs that need a person ----------------------------------------

# How many photographs of each round need a person: one statement, which
# counts by the one rule of `inspections/status.py` and by no condition of
# its own. A withdrawn photograph is in no count.
_PHOTOGRAPH_COUNTS_SQL = """
SELECT r.association_id, r.id, r.walked_on, count(*)
FROM inspection_photograph p
JOIN inspection_round r ON r.id = p.round_id
WHERE {shown}{waiting}{scope}
GROUP BY r.association_id, r.id, r.walked_on
"""

_PHOTOGRAPH_SCOPE_SQL = " AND r.association_id = ANY(%s::uuid[])"

# One row of the statement above: an association, one of its rounds, the
# day the round was walked, and how many of its photographs need a person.
PhotographRow = tuple[UUID, UUID, datetime.date, int]


def photograph_rows(scope: Scope) -> list[PhotographRow]:
    """The photographs that need a person, by round: how many they are.
    It is the one statement above, and the one place its rows are read."""
    params: list[Any] = []
    kept = ""
    if scope.association_ids is not None:
        kept = _PHOTOGRAPH_SCOPE_SQL
        params.append(sorted(scope.association_ids))
    statement = _PHOTOGRAPH_COUNTS_SQL.format(
        shown=not_withdrawn_sql("p"), waiting=PHOTOGRAPH_WAITING_SQL, scope=kept
    )
    with connection.cursor() as cursor:
        cursor.execute(statement, params)
        return [
            (association_id, round_id, walked_on, int(waiting))
            for association_id, round_id, walked_on, waiting in cursor.fetchall()
        ]


def _photograph_lines(rows: Sequence[PhotographRow]) -> list[Item]:
    """The photographs that need a person as lines: one for each round
    that has any, with how many, as the one statement counted them. A line
    names no photograph. It carries the day its round was walked as its
    date, the one kind of line that holds one, so that two rounds of one
    association read apart, and no title, no day it is due by and no
    total. Its target is the round, under the filter of that state. The
    lines come in no order of their own; the endpoint puts them by their
    associations' names and then by that day."""
    return [
        Item(
            kind=PHOTOGRAPH_TO_LOOK_AT,
            date=walked_on,
            row_id=round_id,
            association_id=association_id,
            title=None,
            page="inspections",
            count=waiting,
            status=NEEDS_PERSON,
            round_id=round_id,
        )
        for association_id, round_id, walked_on, waiting in rows
    ]


# --- The bank, the months and the packets --------------------------------------


@dataclass(frozen=True)
class Month:
    """One month of an association's books."""

    id: UUID
    association_id: UUID
    first_day: datetime.date


@dataclass(frozen=True)
class BookMonths:
    """Where the books of each association stand: its earliest open month
    and its latest closed month, by association. An association in neither
    has no month at all: it has no books."""

    earliest_open: dict[UUID, Month]
    latest_closed: dict[UUID, Month]


@dataclass(frozen=True)
class _Books:
    """What the three kinds that rest on the books are worked out from."""

    # Each association's earliest open month and its latest closed month,
    # as `book_months` gives them.
    earliest_open: dict[UUID, Month]
    latest_closed: dict[UUID, Month]
    # The statements of open months, each with how it stands: `none` with
    # no reconciliation, and `current` or `stale` by its latest one.
    statements: tuple[tuple[BankStatement, str], ...]
    # The bank accounts of each association that has any.
    bank_accounts: dict[UUID, frozenset[UUID]]
    # The months, of those in `latest_closed`, that have a packet.
    with_packet: frozenset[UUID]


def _one_month_each(periods: QuerySet[Period], order: str) -> dict[UUID, Month]:
    """The first month of each association in `order`, by association."""
    return {
        association_id: Month(period_id, association_id, first_day)
        for association_id, period_id, first_day in periods.order_by(
            "association_id", order
        )
        .distinct("association_id")
        .values_list("association_id", "id", "first_day")
    }


def book_months(scope: Scope) -> BookMonths:
    """Each association's earliest open month and its latest closed month,
    for the associations of the scope. It is the one rule for where an
    association's books stand: the board, the queue, the header of an
    association and the list of the associations all read it
    (docs/specs/u1-the-association-in-view.md). Two statements, however
    many associations there are."""
    periods = _of_scope(Period.objects.all(), scope)
    return BookMonths(
        earliest_open=_one_month_each(periods.filter(status="open"), "first_day"),
        latest_closed=_one_month_each(periods.filter(status="closed"), "-first_day"),
    )


def _statement_states(
    statements: Sequence[BankStatement],
) -> list[tuple[BankStatement, str]]:
    """How each of these statements stands. The latest reconciliation of a
    statement is the one that counts, and whether it is current is worked
    out by the ledger's own rule, from the books as they are now."""
    latest: dict[UUID, BankReconciliation] = {}
    for reconciliation in BankReconciliation.objects.filter(
        statement_id__in=[statement.id for statement in statements]
    ).order_by("id"):
        latest[reconciliation.statement_id] = reconciliation
    states = []
    for statement in statements:
        stored = latest.get(statement.id)
        if stored is None:
            states.append((statement, "none"))
            continue
        books = bank.figures(
            statement.association_id,
            statement.bank_account.cash_account_id,
            statement.period.last_day,
        )
        current = reconciliation_is_current(
            (
                stored.statement_closing_cents,
                stored.ledger_balance_cents,
                stored.deposits_in_transit_cents,
                stored.outstanding_payments_cents,
            ),
            statement.closing_balance_cents,
            books,
        )
        states.append((statement, "current" if current else "stale"))
    return states


def _books(scope: Scope, months: BookMonths | None = None) -> _Books:
    """What the three kinds that rest on the books are worked out from.
    The two months of each association are `book_months`': those handed
    in, where a caller has read them already, and otherwise read here."""
    if months is None:
        months = book_months(scope)
    earliest_open = months.earliest_open
    latest_closed = months.latest_closed
    statements = list(
        _of_scope(BankStatement.objects.filter(period__status="open"), scope)
        .select_related("period", "bank_account")
        .order_by("period__first_day", "id")
    )
    bank_accounts: dict[UUID, set[UUID]] = {}
    for association_id, account_id in _of_scope(
        BankAccount.objects.all(), scope
    ).values_list("association_id", "id"):
        bank_accounts.setdefault(association_id, set()).add(account_id)
    with_packet = frozenset(
        BoardPacket.objects.filter(
            period_id__in=[month.id for month in latest_closed.values()]
        )
        .values_list("period_id", flat=True)
        .distinct()
    )
    return _Books(
        earliest_open=earliest_open,
        latest_closed=latest_closed,
        statements=tuple(_statement_states(statements)),
        bank_accounts={
            association_id: frozenset(accounts)
            for association_id, accounts in bank_accounts.items()
        },
        with_packet=with_packet,
    )


def _bank_items(books: _Books) -> list[Item]:
    """A statement of an open month that is not reconciled, or whose
    reconciliation no longer stands."""
    return [
        Item(
            kind="bank_to_reconcile",
            date=statement.period.first_day,
            row_id=statement.id,
            association_id=statement.association_id,
            title=statement.bank_account.name,
            page="bank",
            period=month_label(statement.period.first_day),
            reconciliation=state,
            target_period=month_label(statement.period.first_day),
            bank_account_id=statement.bank_account_id,
        )
        for statement, state in books.statements
        if state != "current"
    ]


def _month_items(books: _Books) -> list[Item]:
    """An association's earliest open month, when every bank account of the
    association has a statement for it that is reconciled and current. An
    association with no bank account has none."""
    reconciled: dict[UUID, set[UUID]] = {}
    for statement, state in books.statements:
        if state == "current":
            reconciled.setdefault(statement.period_id, set()).add(
                statement.bank_account_id
            )
    return [
        Item(
            kind="month_to_close",
            date=month.first_day,
            row_id=month.id,
            association_id=month.association_id,
            title=None,
            page="trial-balance",
            period=month_label(month.first_day),
            target_period=month_label(month.first_day),
        )
        for month in books.earliest_open.values()
        if (accounts := books.bank_accounts.get(month.association_id))
        and accounts <= reconciled.get(month.id, set())
    ]


def _packet_items(books: _Books) -> list[Item]:
    """An association's latest closed month, when it has no packet."""
    return [
        Item(
            kind="packet_to_make",
            date=month.first_day,
            row_id=month.id,
            association_id=month.association_id,
            title=None,
            page="board-packets",
            period=month_label(month.first_day),
            # The month the form that makes a packet opens on.
            target_period=month_label(month.first_day),
        )
        for month in books.latest_closed.values()
        if month.id not in books.with_packet
    ]


def _in_order(items: Iterable[Item]) -> list[Item]:
    """Oldest date first, then by id. Each of these items has a date: they
    are the items that rest on the books, and none is a line of bills."""
    return sorted(items, key=lambda item: (item.date or datetime.date.min, item.row_id))


# --- What the two endpoints ask ------------------------------------------------


def queue(scope: Scope) -> list[KindItems]:
    """The fourteen kinds in order, each with its exact count and its first
    QUEUE_LIMIT items, oldest date first and then by id; of the proposals
    those with a `due` come first, the earliest first. The two kinds of
    bill hold lines and not bills: one for each association that has a bill
    of that state, every one of them, in the order the one statement
    counted them, which is no order to show them in. The violations that
    wait for a notice are lines the same way, and so are the photographs
    that need a person, a line for each round that has any. The bills to
    check are one line, and are held where the scope holds what is of no
    association."""
    books = _books(scope)
    of_books = {
        "bank_to_reconcile": _in_order(_bank_items(books)),
        "month_to_close": _in_order(_month_items(books)),
        "packet_to_make": _in_order(_packet_items(books)),
    }
    kinds = []
    for kind in KINDS:
        if kind == "proposal":
            count = _pending_proposals(scope).count()
            items = _first_proposals(scope)
        elif kind == "invoice_email":
            count = _waiting_emails().count() if scope.unplaced else 0
            items = _first_emails() if scope.unplaced else []
        elif kind in _BILL_KINDS:
            # The kind's count is the number of bills, and its items are the
            # lines, which are not cut at QUEUE_LIMIT.
            rows = bill_rows(kind, scope)
            count = sum(waiting for _, waiting, _, _ in rows)
            items = _bill_lines(kind, rows)
        elif kind == VIOLATION_TO_NOTICE:
            # The kind's count is the number of violations, and its items
            # are the lines, as the bills' are.
            waiting_rows = violation_rows(scope)
            count = sum(waiting for _, waiting in waiting_rows)
            items = _violation_lines(waiting_rows)
        elif kind == PHOTOGRAPH_TO_LOOK_AT:
            # The kind's count is the number of photographs and not of
            # lines, and its items are the lines, every one of them.
            round_rows = photograph_rows(scope)
            count = sum(waiting for _, _, _, waiting in round_rows)
            items = _photograph_lines(round_rows)
        elif kind == OWNER_EMAIL:
            # An owner's email has no association, as an invoice email has
            # none: two statements, a count and the first few.
            count = _waiting_owner_emails().count() if scope.unplaced else 0
            items = _first_owner_emails() if scope.unplaced else []
        elif kind == OWNER_QUESTION:
            # Two statements, a count and the first few.
            count = _waiting_owner_questions(scope).count()
            items = _first_owner_questions(scope)
        elif kind == VENDOR_SUBMISSION:
            # Two statements, a count and the first few.
            count = _waiting_submissions(scope).count()
            items = _first_submissions(scope)
        elif kind == ARCHITECTURAL_REQUEST:
            # Two statements, a count and the first few.
            count = _waiting_requests(scope).count()
            items = _first_requests(scope)
        elif kind == BILL_TO_CHECK:
            # The kind's count is the number of bills, and its items are the
            # one line: one statement for both.
            to_check = checks.covered_count() if scope.unplaced else {}
            count = sum(to_check.values())
            items = _check_lines(to_check)
        else:
            count = len(of_books[kind])
            items = of_books[kind][:QUEUE_LIMIT]
        kinds.append(KindItems(kind, count, tuple(items)))
    return kinds


def tally(scope: Scope, months: BookMonths | None = None) -> Tally:
    """The items of a scope, counted by association and by kind. A caller
    that has read `book_months(scope)` hands it in as `months`, so that the
    months are read once; with none handed in they are read here."""
    by_association: dict[UUID, Counter[str]] = {}

    def add(kind: str, association_id: UUID, waiting: int = 1) -> None:
        by_association.setdefault(association_id, Counter())[kind] += waiting

    # The items of no association, by kind: a proposal that names none, an
    # invoice email and an owner's email, which have none, an invoice a
    # vendor sent for an association whose name it typed, and a bill to
    # check, whose association is hidden.
    unplaced: Counter[str] = Counter()
    for association_id, waiting in _proposal_counts(scope).items():
        if association_id is None:
            unplaced["proposal"] += waiting
        else:
            add("proposal", association_id, waiting)
    if scope.unplaced:
        unplaced["invoice_email"] += _waiting_emails().count()
        unplaced[OWNER_EMAIL] += _waiting_owner_emails().count()
        unplaced[BILL_TO_CHECK] += sum(checks.covered_count().values())
    for kind in _BILL_KINDS:
        for association_id, waiting in _bill_counts(kind, scope).items():
            add(kind, association_id, waiting)
    for association_id, waiting in violation_rows(scope):
        add(VIOLATION_TO_NOTICE, association_id, waiting)
    for association_id, _, _, waiting in photograph_rows(scope):
        add(PHOTOGRAPH_TO_LOOK_AT, association_id, waiting)
    for association_id, waiting in _owner_question_counts(scope).items():
        add(OWNER_QUESTION, association_id, waiting)
    for submitted_for, waiting in _submission_counts(scope).items():
        if submitted_for is None:
            unplaced[VENDOR_SUBMISSION] += waiting
        else:
            add(VENDOR_SUBMISSION, submitted_for, waiting)
    for association_id, waiting in _request_counts(scope).items():
        add(ARCHITECTURAL_REQUEST, association_id, waiting)
    books = _books(scope, months)
    for item in (*_bank_items(books), *_month_items(books), *_packet_items(books)):
        if item.association_id is not None:
            add(item.kind, item.association_id)
    closed_through: dict[UUID, str | None] = {
        association_id: None for association_id in books.earliest_open
    }
    for association_id, month in books.latest_closed.items():
        closed_through[association_id] = month_label(month.first_day)
    return Tally(by_association, sum(unplaced.values()), unplaced, closed_through)
