"""Read endpoints for the invoice inbox: the emails that were taken in, and
one email with what the agent made of it; and for the runs of an agent: the
list of them, and one run with its steps and its trail. Nothing here
changes a row.

An email's status is worked out, not stored: what a person did with the
email, `recorded_by_hand` or `set_aside`, where a person finished it; and
otherwise `new` with no coding, `needs_person`, or the status of its
proposal, `proposed` while that is pending, then `approved` or `rejected`.

And one read endpoint for the form that records an email's bill by hand:
the associations that have a ledger, with their funds and expense
accounts, and the active vendors, each with its standing on the day the
request hands in (docs/specs/i2-a-next-step-in-the-inbox.md).

And read endpoints for the lender questionnaires: the questionnaires that
were taken in, one questionnaire with its draft and its answer sheet, and
what the form that takes one in offers for an association. A
questionnaire's status is worked out too: `finalized` with an answer
sheet; otherwise `new` with no draft, `drafted` while its draft's proposal
is pending, and `needs_person` in every other case.

And one read endpoint for the board report agent: what it made of an
association's closed months, each draft with its statements and what they
rest on, the status of its proposal, whether the month has a packet by
now, and whether the month's figures have changed since the draft.

And one read endpoint for each agent's record: what became of the
proposals of each of the nine agents in the company, counted from the
rows its own table holds and from nothing else
(docs/specs/n1-names-and-records.md). The fifth is the Inspection agent,
whose table and whose state's rule stand in `inspections/`
(docs/specs/m4-7-2-photograph-reading.md): its record counts what it
read, and its runs are the readings that proposed or need a person. The
sixth is the Owner reply agent, whose table and whose email's status
stand in `correspondence/` (docs/specs/m4-2-2-owner-reply-agent.md, "The
Agents page"): a run of it is one row of `owner_reply_draft`, whose
outcome is its email's status by the one rule of
`correspondence/status.py`, and its record counts what became of its
drafts. The seventh is the Homeowner assistant, whose tables and whose
question's status stand in `assistant/`
(docs/specs/m4-3-homeowner-assistant.md, "The Agents page"): a run of it
is one row of `assistant_reading`, whose outcome is its question's status
by the one rule of `assistant/status.py`, and its record counts what
became of its answers. Nothing of a question's text is read into either.
The eighth is the Architectural request agent, whose table stands in
`architectural/` (docs/specs/m4-8-architectural-request-agent.md): a run
of it is one row of `architectural_reading`, and its record counts the
requests it read and what became of the days it proposed. Nothing of a
request's text and no quotation is read into either.
The ninth is the Onboarding agent, whose tables stand in `onboarding/`
(docs/specs/m5-1-association-onboarding.md): a run of it is one row of
`sheet_reading`, which names a proposal for each group of rules, and its
record counts the requests it read and what became of those groups. No value
and no sentence it read is read into either.
"""

import base64
import binascii
import datetime
import json
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Annotated, Any, Literal
from uuid import UUID

from django.db import connection
from django.db.models import Count, Exists, F, OuterRef, Q, QuerySet
from ninja import Field, Query, Router, Schema, Status
from ninja.errors import ValidationError

from accounts.auth import StaffRequest, StaffSessionAuth
from actions.api import ProposedByOut
from actions.models import Agent, Proposal
from actions.registry import IsoDate
from agents import checks, duplicates, handling, papers
from agents.architectural_request import AGENT_NAME as ARCHITECTURAL_AGENT_NAME
from agents.checks import CheckField, CheckState, Verdict
from agents.close import AGENT_NAME as CLOSE_AGENT_NAME
from agents.datasheet import FIGURE_TEXTS, data_sheet, sheet_values
from agents.homeowner_assistant import AGENT_NAME as HOMEOWNER_AGENT_NAME
from agents.inspection import AGENT_NAME as INSPECTION_AGENT_NAME
from agents.invoice import AGENT_NAME as INVOICE_AGENT_NAME
from agents.models import (
    HANDLING_KINDS,
    BoardReportDraft,
    ClosePreparation,
    EmailHandling,
    InboundEmail,
    InvoiceCheck,
    InvoiceCheckRuling,
    InvoiceCoding,
    InvoiceMistake,
    LenderQuestionnaire,
    QuestionnaireAnswerSheet,
    QuestionnaireDraft,
)
from agents.onboarding import AGENT_NAME as ONBOARDING_AGENT_NAME
from agents.onboarding import FOUND, NO_RULE_SET, from_stored, group_key
from agents.owner_reply import AGENT_NAME as OWNER_REPLY_AGENT_NAME
from agents.questionnaire import AGENT_NAME as LENDER_AGENT_NAME
from agents.report import AGENT_NAME as REPORT_AGENT_NAME
from agents.report import month_label
from agents.report_sheet import report_sheet
from architectural.models import ArchitecturalReading
from assistant.models import AssistantReading

# An owner's question's status is asked of its one rule at the time a run
# is read, and worked out nowhere here.
from assistant.status import Standing, owner_question_status, standings_of

# A staff member's label is read through this module at the time a reading
# is asked, `audit_api.staff_labels`, and never by a name bound when this
# file is loaded (docs/specs/n1-names-and-records.md, part 3).
from audit import api as audit_api
from audit.api import (
    ActorOut,
    Outcome,
    actor_labels,
    encode_time_cursor,
    iso_utc,
    page_newest_first,
)
from audit.models import AuditEntry
from correspondence.models import OwnerEmail, OwnerEmailHandling, OwnerReplyDraft

# An owner's email's status is asked of its one rule at the time a run is
# read, and worked out nowhere here.
from correspondence.status import owner_email_status
from documents.models import Document
from inspections.kinds import RULE_KINDS
from inspections.models import (
    NEEDS_PERSON,
    NOTHING_FOUND,
    PROPOSED,
    InspectionPhotographWithdrawal,
    PhotographReading,
    PhotographReadingProposal,
    ViolationClosingProposal,
)
from inspections.status import (
    FINDING_COMMAND,
    finding_stands_sql,
    photograph_state,
    waiting_count_sql,
)
from ledger import due
from ledger.api import AssociationRef, DetailOut, VendorStandingOut, standing_out
from ledger.models import Account, Fund, Period, VendorBill
from onboarding.models import SheetReading
from onboarding.rules import GROUPS, SHEET_RULE_NAMES
from packets.content import PacketContentError
from packets.models import BoardPacket
from signoffs import reading as signoffs_reading
from signoffs.reading import AnswerSheetDeliveryOut
from tenancy.models import Association, Unit, Vendor
from vendors import standing

router = Router()

_NOT_FOUND = {"detail": "not found"}

# The last two are what a person did with an email, the kinds of a row of
# `email_handling` (docs/specs/i2-a-next-step-in-the-inbox.md).
EmailStatus = Literal[
    "new",
    "proposed",
    "needs_person",
    "approved",
    "rejected",
    "recorded_by_hand",
    "set_aside",
]
# What the list of the emails may be asked for: a status, or `waiting`, the
# emails that are not finished. `waiting` is no status of an email: no
# answer holds it (docs/specs/u4-what-waits-first.md).
EmailListStatus = Literal[
    "new",
    "proposed",
    "needs_person",
    "approved",
    "rejected",
    "recorded_by_hand",
    "set_aside",
    "waiting",
]
# The statuses of an email that is not finished. An approved or a rejected
# one is finished. Nothing codes a new email by itself where no worker
# runs, and the server cannot tell, so a new one waits for someone too.
EMAILS_NOT_FINISHED = ("new", "proposed", "needs_person")

# A proposal's status as an email's: a pending proposal reads `proposed`.
_PROPOSAL_STATUS = {
    "pending": "proposed",
    "approved": "approved",
    "rejected": "rejected",
}


class InvoiceEmailListParams(Schema):
    status: EmailListStatus | None = None
    cursor: str | None = None
    limit: int = Field(50, ge=1, le=200)


class InvoiceNamedOut(Schema):
    """An association or a vendor, by id and name."""

    id: UUID
    name: str


class PossibleDuplicateOut(Schema):
    """Another email of the company that the one rule of
    `agents/duplicates.py` gives as a pair of this one: the same sender's
    address and the same invoice number. The rule finds that two things
    are equal, and does not say that the two are one invoice."""

    id: UUID
    received_date: datetime.date
    subject: str
    status: EmailStatus


class InvoiceEmailOut(Schema):
    id: UUID
    received_date: datetime.date
    from_address: str
    subject: str
    status: EmailStatus
    # What the agent found, read from the proposal the email's coding
    # names, whatever became of that proposal: the association it placed
    # the email in, the vendor it matched and the amount it read. For an
    # email a person recorded by hand, those of the bill its handling
    # names. Null for an email whose coding names no proposal and for one
    # with no coding, where no handling names a bill.
    association: InvoiceNamedOut | None
    vendor: InvoiceNamedOut | None
    amount_cents: int | None
    # Why the email needs a person: the coding's own reason, or null. Null
    # for an email a person finished: its row says what a person did.
    reason: str | None
    # The other emails the rule of a possible duplicate gives, oldest
    # first by the time each was taken in, and then by id.
    possible_duplicates: list[PossibleDuplicateOut]
    # Whether the email was picked for a blind check and waits for it. What
    # the agent found is then hidden: the three above are null, but for the
    # bill a handling names (docs/specs/a1-agent-track-record.md).
    to_check: bool


class InvoiceEmailPage(Schema):
    items: list[InvoiceEmailOut]
    next_cursor: str | None


class InvoiceCodedOut(Schema):
    """An account or a fund, by code and name."""

    code: str
    name: str


class InvoiceProposalOut(Schema):
    id: UUID
    status: Literal["pending", "approved", "rejected"]
    proposed_by: ProposedByOut
    association: InvoiceNamedOut
    vendor: InvoiceNamedOut
    account: InvoiceCodedOut
    fund: InvoiceCodedOut
    invoice_number: str
    invoice_date: datetime.date
    amount_cents: int
    description: str


class InvoiceCodingOut(Schema):
    outcome: Literal["proposed", "needs_person"]
    reason: str | None
    model: str
    # ISO 8601 in UTC with six microsecond digits.
    coded_at: str
    proposal: InvoiceProposalOut | None


class InvoiceBillOut(Schema):
    """A bill an email led to, as the ledger holds it, with its rows
    turned into names. It carries no state and no standing: a bill's state
    has one rule in the ledger, and the inbox shows none."""

    id: UUID
    association: InvoiceNamedOut
    vendor: InvoiceNamedOut
    account: InvoiceCodedOut
    fund: InvoiceCodedOut
    invoice_number: str
    invoice_date: datetime.date
    amount_cents: int
    description: str


class InvoiceHandlingOut(Schema):
    """What a person did with an email: its row of `email_handling`."""

    kind: Literal["recorded_by_hand", "set_aside"]
    # Set exactly when the kind is `set_aside`.
    reason: Literal["not_invoice", "duplicate", "wrong_company", "other"] | None
    # Set exactly when the reason is `other`.
    note: str | None
    # The label of the staff member who did it: the name where one is set,
    # and the email where none is.
    by: str
    # ISO 8601 in UTC with six microsecond digits.
    at: str
    # The bill the row names: set exactly when the kind is
    # `recorded_by_hand`.
    bill: InvoiceBillOut | None


class DuplicateDetailOut(Schema):
    """A possible duplicate of an opened email, and the bill it led to."""

    email: PossibleDuplicateOut
    # Null for one that led to no bill, and null for every one while the
    # opened email's own `to_check` is true, whether there is a bill or not:
    # a bill of the same sender and number is as good as the hidden answer.
    bill: InvoiceBillOut | None


class CheckedAccountOut(Schema):
    id: UUID
    code: str
    name: str


class CheckedBillOut(Schema):
    """The bill a person entered in a check, before seeing the agent's."""

    association: InvoiceNamedOut
    vendor: InvoiceNamedOut
    account: CheckedAccountOut
    fund: InvoiceCodedOut
    invoice_number: str
    invoice_date: datetime.date
    amount_cents: int


class InvoiceRulingOut(Schema):
    """Who was right where the two differ, by one person."""

    id: UUID
    number: int
    verdict: Verdict
    by_id: UUID
    by: str
    # ISO 8601 in UTC with six microsecond digits.
    at: str
    # Whether it is the one that stands: the last.
    counts: bool


class InvoiceCheckOut(Schema):
    id: UUID
    by_id: UUID
    by: str
    # ISO 8601 in UTC with six microsecond digits.
    at: str
    not_a_bill: bool
    # Null exactly where the person said that the email holds no bill.
    bill: CheckedBillOut | None
    differs: list[CheckField]
    # None, one or two, in order.
    rulings: list[InvoiceRulingOut]
    # The key under which the page sends the next ruling; null where none
    # may be made.
    ruling_key: str | None


class InvoiceMistakeOut(Schema):
    """A mistake a person reported in a bill recorded from the reading."""

    id: UUID
    fields: list[CheckField]
    note: str | None
    by_id: UUID
    by: str
    # ISO 8601 in UTC with six microsecond digits.
    at: str


class BooksDifferOut(Schema):
    """The bill in the books that is not the answer of the ruling that
    stands, and in what."""

    bill_id: UUID
    differs: list[CheckField]


class InvoiceEmailDetailOut(Schema):
    id: UUID
    received_date: datetime.date
    from_address: str
    subject: str
    body: str
    status: EmailStatus
    coding: InvoiceCodingOut | None
    # The key under which the page sends the ledger's own command for a
    # bill a person records from this email by hand. It is made here, from
    # the email's id, and the page sends what it was given.
    bill_key: str
    handling: InvoiceHandlingOut | None
    # The bill that stands under the email's key where no handling names
    # it: a person recorded it, and the email does not name it yet.
    unlinked_bill: InvoiceBillOut | None
    # For each of the emails a row of the list gives as
    # `possible_duplicates`, in that order, the email and the bill it led
    # to.
    duplicate_details: list[DuplicateDetailOut]
    # Whether the email was picked for a blind check and waits for it. The
    # coding's proposal and each possible duplicate's bill are then null,
    # whatever there is.
    to_check: bool
    # What the check has come to; null for an email that was not picked.
    check_state: CheckState | None
    check: InvoiceCheckOut | None
    mistake: InvoiceMistakeOut | None
    # Whether a mistake may be reported: the agent's proposal was approved,
    # and none is reported.
    can_report_mistake: bool
    books_differ: BooksDifferOut | None


def email_status(
    handling: str | None, coding_outcome: str | None, proposal_status: str | None
) -> str:
    """An email's status, from the kind of its row of `email_handling`, or
    None when no person has finished it, the outcome of its coding, or
    None when it has none, and the status of that coding's proposal, or
    None when it has none. What a person did comes first:
    `recorded_by_hand` or `set_aside`. Otherwise `new` with no coding,
    `needs_person`, or the status of its proposal. The inbox, the runs of
    the invoice agent and the work items of
    docs/specs/m2-2-work-in-view.md all read an email's status from
    here."""
    if handling is not None:
        return handling
    if coding_outcome is None:
        return "new"
    if coding_outcome == "needs_person" or proposal_status is None:
        return "needs_person"
    return _PROPOSAL_STATUS[proposal_status]


def emails_with_status(status: str) -> Q:
    """The same rule as a condition on an email, for where a page of
    emails is filtered by a status or the emails of one are counted. The
    two statuses of what a person did select by the kind of the email's
    handling, and each of the five others also asks that the email has
    none. `work/tests/test_one_rule.py` holds it to `email_status` for
    emails in every state."""
    handlings = EmailHandling.objects.filter(email_id=OuterRef("pk"))
    if status in HANDLING_KINDS:
        return Q(Exists(handlings.filter(kind=status)))
    # No person has finished the email.
    unfinished = ~Q(Exists(handlings))
    codings = InvoiceCoding.objects.filter(email_id=OuterRef("pk"))
    if status == "new":
        # No coding at all.
        return unfinished & ~Q(Exists(codings))
    if status == "needs_person":
        return unfinished & Q(Exists(codings.filter(outcome="needs_person")))
    of_proposal = next(
        key for key, value in _PROPOSAL_STATUS.items() if value == status
    )
    return unfinished & Q(Exists(codings.filter(proposal__status=of_proposal)))


def emails_not_finished() -> Q:
    """The emails that are not finished, as a condition: the conditions
    `emails_with_status` gives for the statuses of EMAILS_NOT_FINISHED,
    joined by "or", and no condition of its own. It is `status=waiting` of
    the list of the emails."""
    waiting = Q()
    for status in EMAILS_NOT_FINISHED:
        waiting |= emails_with_status(status)
    return waiting


@router.get("/invoice-emails", auth=StaffSessionAuth(), response=InvoiceEmailPage)
def list_invoice_emails(
    request: StaffRequest, params: Query[InvoiceEmailListParams]
) -> dict[str, Any]:
    """The company's invoice emails, newest first, one page at a time: all
    of them, those of one status, or with `waiting` those that are not
    finished. A row holds what the agent found, or why it stopped, and for
    an email a person recorded by hand what the bill holds: each is read
    from the rows, a coding's reason, the payload of the proposal a coding
    names, a handling and the bill it names, and never decided by a
    status. A row also names the email's possible duplicates, by the one
    rule of `agents/duplicates.py`."""
    emails = InboundEmail.objects.all()
    if params.status == "waiting":
        emails = emails.filter(emails_not_finished())
    elif params.status is not None:
        emails = emails.filter(emails_with_status(params.status))
    page, next_cursor = page_newest_first(
        emails, "created_at", params.cursor, params.limit
    )
    # The possible duplicates of each email of the page: at most two
    # statements, the candidates and the pairs a person called different.
    pairs = duplicates.possible_duplicates(page)
    # The status of each email of the page and of each possible duplicate,
    # from its handling, its coding and that coding's proposal, each table
    # read once. A page that was filtered by a status holds emails of that
    # status. A page of the emails that are not finished holds emails of
    # three: each carries its own, worked out by the one function, and none
    # reads `waiting`.
    of_one_status = None if params.status == "waiting" else params.status
    rows = _email_rows(
        [email.id for email in page]
        + [other.id for others in pairs.values() for other in others]
    )
    # The emails of the page whose answer is hidden until a person has checked
    # it, by the one rule: nothing of their proposals is read below.
    covered = checks.covered_emails(email.id for email in page)
    # The proposals the codings of the page's own emails name, and the
    # bills their handlings name: one statement, sent where one names a
    # bill.
    payloads = {
        email.id: payload
        for email in page
        if email.id not in covered and (payload := rows.payload(email.id)) is not None
    }
    named_bills = [
        bill_id
        for bill_id in (rows.bill_id(email.id) for email in page)
        if bill_id is not None
    ]
    bills = {
        bill_id: (association_id, vendor_id, amount_cents)
        for bill_id, association_id, vendor_id, amount_cents in VendorBill.objects.filter(
            pk__in=named_bills
        ).values_list("id", "association_id", "vendor_id", "amount_cents")
    }
    # The associations and the vendors the proposals' payloads and those
    # bills name, each table read with one statement, however long the
    # page is.
    association_names = dict(
        Association.objects.filter(
            pk__in={payload["association_id"] for payload in payloads.values()}
            | {str(association_id) for association_id, _, _ in bills.values()}
        ).values_list("id", "name")
    )
    vendor_names = dict(
        Vendor.objects.filter(
            pk__in={payload["vendor_id"] for payload in payloads.values()}
            | {str(vendor_id) for _, vendor_id, _ in bills.values()}
        ).values_list("id", "name")
    )

    def named(names: dict[UUID, str], row_id: str) -> dict[str, Any] | None:
        """A row a payload or a bill names, by id and name; None for one
        not read."""
        name = names.get(UUID(row_id))
        return None if name is None else {"id": row_id, "name": name}

    items = []
    for email in page:
        payload = payloads.get(email.id)
        bill_id = rows.bill_id(email.id)
        bill = None if bill_id is None else bills.get(bill_id)
        if bill is not None:
            # A person recorded this email's bill by hand: the row holds
            # what the bill holds.
            association = named(association_names, str(bill[0]))
            vendor = named(vendor_names, str(bill[1]))
            amount_cents = bill[2]
        elif payload is not None:
            # What the reading of one email gives under `coding`: the
            # three from the payload of the proposal the coding names.
            association = named(association_names, payload["association_id"])
            vendor = named(vendor_names, payload["vendor_id"])
            amount_cents = payload["amount_cents"]
        else:
            association, vendor, amount_cents = None, None, None
        items.append(
            {
                "id": email.id,
                "received_date": email.received_date,
                "from_address": email.from_address,
                "subject": email.subject,
                "status": of_one_status or rows.status(email.id),
                "association": association,
                "vendor": vendor,
                "amount_cents": amount_cents,
                # The coding's own reason, and none for an email a person
                # finished: read from the handling's row, not from a
                # status.
                "reason": None if rows.finished(email.id) else rows.reason(email.id),
                "possible_duplicates": [
                    _possible_duplicate(other, rows.status(other.id))
                    for other in pairs[email.id]
                ],
                "to_check": email.id in covered,
            }
        )
    return {"items": items, "next_cursor": next_cursor}


@dataclass(frozen=True)
class _EmailRows:
    """What a set of emails' statuses are worked out from, each table read
    once for the set: an email's handling as its kind and the bill it
    names, its coding as its outcome, its proposal's id and its reason,
    and a proposal as its status and its payload."""

    handlings: dict[UUID, tuple[str, UUID | None]]
    codings: dict[UUID, tuple[str, UUID | None, str | None]]
    proposals: dict[UUID, tuple[str, Any]]

    def _proposal(self, email_id: UUID) -> tuple[str, Any] | None:
        coding = self.codings.get(email_id)
        if coding is None or coding[1] is None:
            return None
        return self.proposals.get(coding[1])

    def status(self, email_id: UUID) -> str:
        """The email's status, by the one function."""
        handled = self.handlings.get(email_id)
        coding = self.codings.get(email_id)
        proposal = self._proposal(email_id)
        return email_status(
            None if handled is None else handled[0],
            None if coding is None else coding[0],
            None if proposal is None else proposal[0],
        )

    def finished(self, email_id: UUID) -> bool:
        """Whether a person finished the email: it has a handling."""
        return email_id in self.handlings

    def bill_id(self, email_id: UUID) -> UUID | None:
        """The bill the email's handling names, or None."""
        handled = self.handlings.get(email_id)
        return None if handled is None else handled[1]

    def reason(self, email_id: UUID) -> str | None:
        """The reason of the email's coding, or None."""
        coding = self.codings.get(email_id)
        return None if coding is None else coding[2]

    def payload(self, email_id: UUID) -> Any:
        """The payload of the proposal the email's coding names, or None."""
        proposal = self._proposal(email_id)
        return None if proposal is None else proposal[1]


def _email_rows(email_ids: Iterable[UUID]) -> _EmailRows:
    """The handlings and the codings of these emails and the proposals
    those codings name: three statements, whatever the number of emails."""
    ids = list(dict.fromkeys(email_ids))
    handlings: dict[UUID, tuple[str, UUID | None]] = {
        email_id: (kind, bill_id)
        for email_id, kind, bill_id in EmailHandling.objects.filter(
            email_id__in=ids
        ).values_list("email_id", "kind", "bill_id")
    }
    codings: dict[UUID, tuple[str, UUID | None, str | None]] = {
        email_id: (outcome, proposal_id, reason)
        for email_id, outcome, proposal_id, reason in InvoiceCoding.objects.filter(
            email_id__in=ids
        ).values_list("email_id", "outcome", "proposal_id", "reason")
    }
    proposals = {
        proposal_id: (status, payload)
        for proposal_id, status, payload in Proposal.objects.filter(
            pk__in=[
                proposal_id for _, proposal_id, _ in codings.values() if proposal_id
            ]
        ).values_list("id", "status", "payload")
    }
    return _EmailRows(handlings=handlings, codings=codings, proposals=proposals)


def _possible_duplicate(email: InboundEmail, status: str) -> dict[str, Any]:
    """Another email as a possible duplicate: what a mark names it by."""
    return {
        "id": email.id,
        "received_date": email.received_date,
        "subject": email.subject,
        "status": status,
    }


def _proposal_out(proposal: Proposal) -> dict[str, Any]:
    """A proposal to record an invoice, with its payload turned into names.
    Each row is read by its id."""
    payload = proposal.payload
    association = Association.objects.values("id", "name").get(
        pk=payload["association_id"]
    )
    vendor = Vendor.objects.values("id", "name").get(pk=payload["vendor_id"])
    account = Account.objects.values("code", "name", "fund_id").get(
        pk=payload["expense_account_id"]
    )
    fund = Fund.objects.values("code", "name").get(pk=account["fund_id"])
    agent = Agent.objects.values("id", "name").get(pk=proposal.proposed_by_agent_id)
    return {
        "id": proposal.id,
        "status": proposal.status,
        "proposed_by": {"agent_id": agent["id"], "name": agent["name"]},
        "association": association,
        "vendor": vendor,
        "account": {"code": account["code"], "name": account["name"]},
        "fund": fund,
        "invoice_number": payload["invoice_number"],
        "invoice_date": payload["invoice_date"],
        "amount_cents": payload["amount_cents"],
        "description": payload["description"],
    }


@router.get(
    "/invoice-emails/{email_id}",
    auth=StaffSessionAuth(),
    response={200: InvoiceEmailDetailOut, 404: DetailOut},
)
def get_invoice_email(request: StaffRequest, email_id: UUID) -> Status[dict[str, Any]]:
    """One email with its coding, what a person did with it, the bill that
    stands under its key where the email does not name it yet, and its
    possible duplicates, each with the bill it led to; and its blind check,
    where it was picked for one. Until a person has checked it the answer is
    hidden: the coding's proposal is left out, and so is each possible
    duplicate's bill. An email of another
    company and an id that is no email's both answer 404. It asks the
    database once more for each possible duplicate, to find that bill."""
    email = InboundEmail.objects.filter(pk=email_id).first()
    if email is None:
        return Status(404, _NOT_FOUND)
    coding = InvoiceCoding.objects.filter(email_id=email.id).first()
    proposal = (
        None
        if coding is None or coding.proposal_id is None
        else Proposal.objects.get(pk=coding.proposal_id)
    )
    handled = EmailHandling.objects.filter(email_id=email.id).first()
    # The bill a staff member recorded under the email's key, by the one
    # reading of it. It is sent apart only where no handling names it.
    under_key = handling.bills_under_keys([email.id]).get(email.id)
    if handled is not None and handled.bill_id == under_key:
        under_key = None
    # The possible duplicates, in the order a row of the list gives them,
    # each with its status and the bill it led to.
    others = duplicates.possible_duplicates([email])[email.id]
    rows = _email_rows(other.id for other in others)
    # Whether the answer is hidden, by the one rule.
    covered = email.id in checks.covered_emails([email.id])
    return Status(
        200,
        {
            "id": email.id,
            "received_date": email.received_date,
            "from_address": email.from_address,
            "subject": email.subject,
            "body": email.body,
            "status": email_status(
                None if handled is None else handled.kind,
                None if coding is None else coding.outcome,
                None if proposal is None else proposal.status,
            ),
            "coding": None
            if coding is None
            else {
                "outcome": coding.outcome,
                "reason": coding.reason,
                "model": coding.model,
                "coded_at": iso_utc(coding.created_at),
                "proposal": None
                if proposal is None or covered
                else _proposal_out(proposal),
            },
            "bill_key": handling.bill_key(email.id),
            "handling": None
            if handled is None
            else {
                "kind": handled.kind,
                "reason": handled.reason,
                "note": handled.note,
                "by": _staff_label(handled.staff_user_id, None) or "staff",
                "at": iso_utc(handled.created_at),
                "bill": _bill_out(handled.bill_id),
            },
            "unlinked_bill": _bill_out(under_key),
            "duplicate_details": [
                {
                    "email": _possible_duplicate(other, rows.status(other.id)),
                    # Not looked for while the answer is hidden: it is
                    # as a rule the same bill.
                    "bill": None
                    if covered
                    else _bill_out(handling.bill_of_email(other.id)),
                }
                for other in others
            ],
            "to_check": covered,
            **_check_fields(email.id, coding, proposal),
        },
    )


def _check_fields(
    email_id: UUID, coding: InvoiceCoding | None, proposal: Proposal | None
) -> dict[str, Any]:
    """What a person's check of one email came to: what was entered, the
    rulings, a mistake reported later, and the bill in the books where it is
    not the answer that stands. None of it says what a hidden answer holds:
    before the check there is no check, no ruling and no bill of one."""
    check = (
        InvoiceCheck.objects.filter(email_id=email_id)
        .select_related("association", "vendor", "expense_account__fund")
        .first()
    )
    rulings = (
        []
        if check is None
        else list(
            InvoiceCheckRuling.objects.filter(invoice_check_id=check.id).order_by(
                "number"
            )
        )
    )
    mistake = InvoiceMistake.objects.filter(email_id=email_id).first()
    labels = audit_api.staff_labels(
        row.staff_user_id for row in (check, *rulings, mistake) if row is not None
    )
    verdict = rulings[-1].verdict if rulings else None
    differs: dict[str, Any] | None = None
    if check is not None and verdict is not None and proposal is not None:
        bill = checks.booked_bills([email_id]).get(email_id)
        if bill is not None:
            names = checks.books_differ(
                verdict,
                checks.proposed_values(proposal.payload),
                checks.entered_values(check),
                bill,
            )
            differs = {"bill_id": bill.id, "differs": names} if names else None
    return {
        "check_state": None
        if coding is None or not coding.drawn or proposal is None
        else checks.state_of(
            decided=proposal.status != "pending",
            checked=check is not None,
            differs=check is not None and bool(check.differs),
            verdict=verdict,
            mistaken=mistake is not None,
        ),
        "check": None if check is None else _check_out(check, rulings, labels),
        "mistake": None
        if mistake is None
        else {
            "id": mistake.id,
            "fields": mistake.fields,
            "note": mistake.note,
            "by_id": mistake.staff_user_id,
            "by": labels.get(mistake.staff_user_id, "staff"),
            "at": iso_utc(mistake.created_at),
        },
        "can_report_mistake": proposal is not None
        and proposal.status == "approved"
        and mistake is None,
        "books_differ": differs,
    }


def _check_out(
    check: InvoiceCheck, rulings: Sequence[InvoiceCheckRuling], labels: dict[UUID, str]
) -> dict[str, Any]:
    """A check as a person made it, with its rows turned into names."""
    bill = None
    if (
        check.association is not None
        and check.vendor is not None
        and check.expense_account is not None
    ):
        account = check.expense_account
        bill = {
            "association": {
                "id": check.association_id,
                "name": check.association.name,
            },
            "vendor": {"id": check.vendor_id, "name": check.vendor.name},
            "account": {"id": account.id, "code": account.code, "name": account.name},
            "fund": {"code": account.fund.code, "name": account.fund.name},
            "invoice_number": check.invoice_number,
            "invoice_date": check.invoice_date,
            "amount_cents": check.amount_cents,
        }
    return {
        "id": check.id,
        "by_id": check.staff_user_id,
        "by": labels.get(check.staff_user_id, "staff"),
        "at": iso_utc(check.created_at),
        "not_a_bill": check.not_a_bill,
        "bill": bill,
        "differs": check.differs,
        "rulings": [
            {
                "id": ruling.id,
                "number": ruling.number,
                "verdict": ruling.verdict,
                "by_id": ruling.staff_user_id,
                "by": labels.get(ruling.staff_user_id, "staff"),
                "at": iso_utc(ruling.created_at),
                "counts": ruling is rulings[-1],
            }
            for ruling in rulings
        ],
        "ruling_key": checks.ruling_key(check.id, len(rulings) + 1)
        if check.differs and len(rulings) < 2
        else None,
    }


def _bill_out(bill_id: UUID | None) -> dict[str, Any] | None:
    """A bill with its rows turned into names, read by its id inside the
    fence with one statement; None for no id and for an id that is no
    bill's of the company."""
    if bill_id is None:
        return None
    bill = (
        VendorBill.objects.filter(pk=bill_id)
        .select_related("association", "vendor", "expense_account__fund")
        .first()
    )
    if bill is None:
        return None
    account = bill.expense_account
    return {
        "id": bill.id,
        "association": {"id": bill.association_id, "name": bill.association.name},
        "vendor": {"id": bill.vendor_id, "name": bill.vendor.name},
        "account": {"code": account.code, "name": account.name},
        "fund": {"code": account.fund.code, "name": account.fund.name},
        "invoice_number": bill.invoice_number,
        "invoice_date": bill.invoice_date,
        "amount_cents": bill.amount_cents,
        "description": bill.description,
    }


# --- The form that records a bill by hand ---------------------------------------


class BillOptionsParams(Schema):
    # The day each vendor's standing is asked for, written YYYY-MM-DD, as
    # the bills' list takes it (docs/specs/v2-vendor-records.md). Absent
    # means no standing.
    on: IsoDate | None = None


class BillOptionAccountOut(Schema):
    id: UUID
    code: str
    name: str


class BillOptionFundOut(Schema):
    code: str
    name: str
    # The fund's expense accounts, in the order of their codes.
    accounts: list[BillOptionAccountOut]


class BillOptionAssociationOut(Schema):
    id: UUID
    name: str
    # The funds that have an expense account, in the order of their codes.
    funds: list[BillOptionFundOut]


class BillOptionVendorOut(Schema):
    id: UUID
    name: str
    # Null when the request names no day.
    standing: VendorStandingOut | None


class BillOptionsOut(Schema):
    associations: list[BillOptionAssociationOut]
    vendors: list[BillOptionVendorOut]
    # The days from an invoice day to its due day for a bill nobody gave a
    # due day: the setting of `ledger/due.py`, sent on so that the form
    # writes no number of its own (docs/specs/w1-when-it-is-due.md).
    default_terms_days: int


@router.get("/bill-options", auth=StaffSessionAuth(), response=BillOptionsOut)
def get_bill_options(
    request: StaffRequest, params: Query[BillOptionsParams]
) -> dict[str, Any]:
    """What the form that records an email's bill by hand offers: the
    associations that have an expense account, by name and then id, each
    with its funds in the order of their codes and each fund's expense
    accounts in the order of their codes; and the active vendors, by name
    and then id. An association with no ledger is not among them: the
    ledger's command would refuse it. It is not paged.

    With `on`, each vendor carries its standing on that day, by the one
    rule of `vendors/standing.py`: it warns and blocks nothing. The
    reading reads no date of today, writes nothing, and asks the database
    two times, or three with a day, whatever the number of associations
    and vendors.

    `default_terms_days` is the setting of `ledger/due.py`, read on the
    module when the form's choices are asked: it reads no row."""
    associations: dict[UUID, dict[str, Any]] = {}
    funds: dict[UUID, dict[str, Any]] = {}
    # One statement: every expense account with its fund and its
    # association, in the order the answer holds them.
    for account in (
        Account.objects.filter(type="expense")
        .select_related("association", "fund")
        .order_by("association__name", "association_id", "fund__code", "code", "id")
    ):
        if account.association_id not in associations:
            associations[account.association_id] = {
                "id": account.association_id,
                "name": account.association.name,
                "funds": [],
            }
        if account.fund_id not in funds:
            funds[account.fund_id] = {
                "code": account.fund.code,
                "name": account.fund.name,
                "accounts": [],
            }
            associations[account.association_id]["funds"].append(funds[account.fund_id])
        funds[account.fund_id]["accounts"].append(
            {"id": account.id, "code": account.code, "name": account.name}
        )
    vendors: list[dict[str, Any]] = [
        {"id": vendor_id, "name": name, "standing": None}
        for vendor_id, name in Vendor.objects.filter(is_active=True)
        .order_by("name", "id")
        .values_list("id", "name")
    ]
    if params.on is not None:
        # The facts of the answer's vendors, by one statement more
        # whatever their number, worded for the day handed in.
        facts = standing.standing_facts(vendor["id"] for vendor in vendors)
        for vendor in vendors:
            vendor["standing"] = standing_out(facts[vendor["id"]], params.on)
    return {
        "associations": list(associations.values()),
        "vendors": vendors,
        "default_terms_days": due.DEFAULT_TERMS_DAYS,
    }


# --- Lender questionnaires -------------------------------------------------------

QuestionnaireStatus = Literal["new", "drafted", "needs_person", "finalized"]
# What the list of the questionnaires may be asked for: a status, or
# `waiting`, the questionnaires that are not finished. `waiting` is no
# status of a questionnaire: no answer holds it.
QuestionnaireListStatus = Literal[
    "new", "drafted", "needs_person", "finalized", "waiting"
]
# The statuses of a questionnaire that is not finished. A finalized one is
# finished. Nothing drafts a new questionnaire by itself where no worker
# runs, and the server cannot tell, so a new one waits for someone too.
QUESTIONNAIRES_NOT_FINISHED = ("new", "drafted", "needs_person")
AnswerLabelOut = Literal["supported", "needs_confirmation", "not_found"]


class QuestionnaireListParams(Schema):
    status: QuestionnaireListStatus | None = None
    cursor: str | None = None
    limit: int = Field(50, ge=1, le=200)


class QuestionnaireUnitOut(Schema):
    """A home, by id and label."""

    id: UUID
    label: str


class QuestionnaireItemOut(Schema):
    id: UUID
    received_date: datetime.date
    # The day the lender asks for the answers by; null where none came
    # with the questionnaire (docs/specs/w1-when-it-is-due.md).
    return_by: datetime.date | None
    lender_name: str
    association: AssociationRef
    unit: QuestionnaireUnitOut
    question_count: int
    status: QuestionnaireStatus


class QuestionnairePage(Schema):
    items: list[QuestionnaireItemOut]
    next_cursor: str | None


class QuestionnaireMonthOut(Schema):
    """A month, by its label and its last day."""

    label: str
    last_day: datetime.date


class DraftSectionSourceOut(Schema):
    """A section an answer of a draft cites, with whether an amendment has
    replaced it by now."""

    kind: Literal["section"]
    document_id: UUID
    title: str
    number: str
    heading: str
    replaced: bool


class DraftFigureSourceOut(Schema):
    """A figure an answer of a draft cites: the value is the one the
    answer was drafted from, and `changed` says whether the data sheet
    gives another now for that home and month."""

    kind: Literal["figure"]
    figure: str
    text: str
    value: str
    changed: bool


class SheetSectionSourceOut(Schema):
    """A section an answer of a finalized sheet cites. It was in force
    when the sheet was finalized."""

    kind: Literal["section"]
    document_id: UUID
    title: str
    number: str
    heading: str


class SheetFigureSourceOut(Schema):
    """A figure an answer of a finalized sheet cites, with the text and
    the value stored when the sheet was finalized."""

    kind: Literal["figure"]
    figure: str
    text: str
    value: str


class DraftAnswerOut(Schema):
    question: int
    label: AnswerLabelOut
    answer: str
    value: str | None
    sources: list[
        Annotated[
            DraftSectionSourceOut | DraftFigureSourceOut, Field(discriminator="kind")
        ]
    ]


class SheetAnswerOut(Schema):
    question: int
    label: AnswerLabelOut
    answer: str
    value: str | None
    sources: list[
        Annotated[
            SheetSectionSourceOut | SheetFigureSourceOut, Field(discriminator="kind")
        ]
    ]


class UnusableAnswerOut(Schema):
    question: int
    rule: str


class QuestionnaireProposalOut(Schema):
    id: UUID
    status: Literal["pending", "approved", "rejected"]
    answers: list[DraftAnswerOut]


class QuestionnaireDraftOut(Schema):
    outcome: Literal["proposed", "needs_person"]
    disposition: str
    reason: str | None
    # The answers that were set aside, in question order.
    unusable: list[UnusableAnswerOut]
    model: str
    # ISO 8601 in UTC with six microsecond digits.
    drafted_at: str
    # The closed month the data sheet was for.
    as_of: QuestionnaireMonthOut
    # Whether any document of the association was recorded after the draft
    # was logged.
    documents_recorded_since: bool
    proposal: QuestionnaireProposalOut | None


class QuestionnaireSheetOut(Schema):
    id: UUID
    finalized_at: str
    # Who finalized: the actor's type, and for a staff member whose row is
    # found the id and the label. Both are null for the system actor.
    finalized_by: ActorOut
    as_of: QuestionnaireMonthOut
    answers: list[SheetAnswerOut]
    # The management company's name, read when the sheet is opened, for
    # the preparer's block
    # (docs/specs/r1-who-checked-and-what-was-sent.md).
    company_name: str
    # What people recorded of the sheet as sent to the lender. The row
    # recorded last is first, and stands.
    deliveries: list[AnswerSheetDeliveryOut]


class QuestionnaireContactOut(Schema):
    """The lender's contact, as it was stored. Each of the three is null
    where it did not come with the questionnaire. A page shows each as
    text and never sets one as HTML."""

    name: str | None
    email: str | None
    phone: str | None


class QuestionnaireDetailOut(Schema):
    id: UUID
    received_date: datetime.date
    # The day the lender asks for the answers by, or null.
    return_by: datetime.date | None
    # Always there, with three nulls where no contact was given.
    contact: QuestionnaireContactOut
    lender_name: str
    association: AssociationRef
    unit: QuestionnaireUnitOut
    questions: list[str]
    status: QuestionnaireStatus
    draft: QuestionnaireDraftOut | None
    answer_sheet: QuestionnaireSheetOut | None


class QuestionnaireOptionsOut(Schema):
    association: AssociationRef
    # Every unit of the association, by label and then by id.
    units: list[QuestionnaireUnitOut]
    # Its closed months, newest first.
    closed_months: list[QuestionnaireMonthOut]


def questionnaire_status(
    finalized: bool, draft_outcome: str | None, proposal_status: str | None
) -> str:
    """A questionnaire's status: `finalized` with an answer sheet;
    otherwise `new` with no draft, `drafted` when its draft's outcome is
    `proposed` and that proposal is pending, and `needs_person` in every
    other case, which is a draft that needs a person or one whose proposal
    was rejected."""
    if finalized:
        return "finalized"
    if draft_outcome is None:
        return "new"
    if draft_outcome == "proposed" and proposal_status == "pending":
        return "drafted"
    return "needs_person"


def _of_status(status: str) -> Q:
    """The same rule as a condition on a questionnaire, so that a page can
    be filtered by it."""
    sheets = QuestionnaireAnswerSheet.objects.filter(questionnaire_id=OuterRef("pk"))
    drafts = QuestionnaireDraft.objects.filter(questionnaire_id=OuterRef("pk"))
    pending = drafts.filter(outcome="proposed", proposal__status="pending")
    if status == "finalized":
        return Q(Exists(sheets))
    if status == "new":
        return ~Q(Exists(sheets)) & ~Q(Exists(drafts))
    if status == "drafted":
        return ~Q(Exists(sheets)) & Q(Exists(pending))
    return ~Q(Exists(sheets)) & Q(Exists(drafts)) & ~Q(Exists(pending))


def questionnaires_not_finished() -> Q:
    """The questionnaires that are not finished, as a condition: the
    conditions `_of_status` gives for the statuses of
    QUESTIONNAIRES_NOT_FINISHED, joined by "or", and no condition of its
    own. It is `status=waiting` of the list of the questionnaires."""
    waiting = Q()
    for status in QUESTIONNAIRES_NOT_FINISHED:
        waiting |= _of_status(status)
    return waiting


def _month(period: Period) -> dict[str, Any]:
    return {"label": period.first_day.isoformat()[:7], "last_day": period.last_day}


# A time as `iso_utc` writes it into a cursor.
_CURSOR_TIME = "%Y-%m-%dT%H:%M:%S.%fZ"


def encode_due_cursor(
    return_by: datetime.date | None, moment: datetime.datetime, row_id: UUID
) -> str:
    """The unpadded base64url of the compact JSON array
    [return_by, timestamp, id], the day as text or null."""
    raw = json.dumps(
        [
            None if return_by is None else return_by.isoformat(),
            iso_utc(moment),
            str(row_id),
        ],
        separators=(",", ":"),
    )
    return base64.urlsafe_b64encode(raw.encode()).rstrip(b"=").decode()


def decode_due_cursor(
    cursor: str,
) -> tuple[datetime.date | None, datetime.datetime, UUID]:
    """Reverse encode_due_cursor. Raises ValueError for anything it did
    not make, a cursor of the order by time alone among them."""
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        value = json.loads(base64.b64decode(padded, altchars=b"-_", validate=True))
    except (binascii.Error, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("cursor does not decode") from exc
    if (
        not isinstance(value, list)
        or len(value) != 3
        or not (value[0] is None or isinstance(value[0], str))
        or not isinstance(value[1], str)
        or not isinstance(value[2], str)
    ):
        raise ValueError("cursor is not a [return_by, timestamp, id] array")
    return_by = None if value[0] is None else datetime.date.fromisoformat(value[0])
    moment = datetime.datetime.strptime(value[1], _CURSOR_TIME)
    return return_by, moment.replace(tzinfo=datetime.UTC), UUID(value[2])


def page_due_first(
    rows: QuerySet[LenderQuestionnaire], cursor: str | None, limit: int
) -> tuple[list[LenderQuestionnaire], str | None]:
    """One page of questionnaires by return-by day, the earliest first,
    those with no such day after all that have one, and the cursor for the
    next page, or None when this is the last. Two of one day, and those
    with none, stand as `page_newest_first` puts them: the one taken in
    last first, and then the largest id. So rows none of which holds a day
    stand in that function's order. The time a questionnaire was taken in
    is read only to part two rows the day does not part, and no date of
    today is read."""
    rows = rows.order_by(F("return_by").asc(nulls_last=True), "-created_at", "-id")
    if cursor:
        try:
            return_by, moment, row_id = decode_due_cursor(cursor)
        except ValueError as exc:
            raise ValidationError(
                [{"type": "value_error", "loc": ["query", "cursor"], "msg": str(exc)}]
            ) from exc
        later = Q(created_at__lt=moment) | Q(created_at=moment, id__lt=row_id)
        if return_by is None:
            # After a row with no day: the rows with none that follow it.
            rows = rows.filter(Q(return_by__isnull=True) & later)
        else:
            # After a row with a day: a later day, that day and what
            # follows by time and id, and every row with none.
            rows = rows.filter(
                Q(return_by__gt=return_by)
                | (Q(return_by=return_by) & later)
                | Q(return_by__isnull=True)
            )
    # One row more than asked for: its presence means another page exists.
    fetched = list(rows[: limit + 1])
    page = fetched[:limit]
    next_cursor = (
        encode_due_cursor(page[-1].return_by, page[-1].created_at, page[-1].pk)
        if len(fetched) > limit
        else None
    )
    return page, next_cursor


@router.get(
    "/lender-questionnaires", auth=StaffSessionAuth(), response=QuestionnairePage
)
def list_lender_questionnaires(
    request: StaffRequest, params: Query[QuestionnaireListParams]
) -> dict[str, Any]:
    """The company's lender questionnaires, one page at a time: all of
    them, those of one status, or with `waiting` those that are not
    finished. Each item's status is worked out, whatever was asked for.

    Under `waiting` and under a status of a questionnaire that is not
    finished the list stands by return-by day, the earliest first, those
    with none after them (`page_due_first`). With no status and under
    `finalized` it stands newest first, as it did: a finished
    questionnaire is not due. A cursor of the one order given to the
    other answers 422."""
    questionnaires = LenderQuestionnaire.objects.all()
    if params.status == "waiting":
        questionnaires = questionnaires.filter(questionnaires_not_finished())
    elif params.status is not None:
        questionnaires = questionnaires.filter(_of_status(params.status))
    if params.status == "waiting" or params.status in QUESTIONNAIRES_NOT_FINISHED:
        page, next_cursor = page_due_first(questionnaires, params.cursor, params.limit)
    else:
        page, next_cursor = page_newest_first(
            questionnaires, "created_at", params.cursor, params.limit
        )
    ids = [questionnaire.id for questionnaire in page]
    finalized = set(
        QuestionnaireAnswerSheet.objects.filter(questionnaire_id__in=ids).values_list(
            "questionnaire_id", flat=True
        )
    )
    drafts = {
        questionnaire_id: (outcome, proposal_id)
        for questionnaire_id, outcome, proposal_id in QuestionnaireDraft.objects.filter(
            questionnaire_id__in=ids
        ).values_list("questionnaire_id", "outcome", "proposal_id")
    }
    proposals = dict(
        Proposal.objects.filter(
            pk__in=[proposal_id for _, proposal_id in drafts.values() if proposal_id]
        ).values_list("id", "status")
    )
    associations = dict(
        Association.objects.filter(
            pk__in={questionnaire.association_id for questionnaire in page}
        ).values_list("id", "name")
    )
    units = dict(
        Unit.objects.filter(
            pk__in={questionnaire.unit_id for questionnaire in page}
        ).values_list("id", "label")
    )
    items = []
    for questionnaire in page:
        outcome, proposal_id = drafts.get(questionnaire.id, (None, None))
        items.append(
            {
                "id": questionnaire.id,
                "received_date": questionnaire.received_date,
                "return_by": questionnaire.return_by,
                "lender_name": questionnaire.lender_name,
                "association": {
                    "id": questionnaire.association_id,
                    "name": associations[questionnaire.association_id],
                },
                "unit": {
                    "id": questionnaire.unit_id,
                    "label": units[questionnaire.unit_id],
                },
                "question_count": len(questionnaire.questions),
                "status": questionnaire_status(
                    questionnaire.id in finalized,
                    outcome,
                    None if proposal_id is None else proposals.get(proposal_id),
                ),
            }
        )
    return {"items": items, "next_cursor": next_cursor}


class _Sources:
    """Turns the sources of an answer into what a person can follow. A
    document is read once, through the documents piece's own function, so
    a section is marked as replaced exactly when the documents page marks
    it."""

    def __init__(self) -> None:
        self._documents: dict[str, papers.DocumentRead | None] = {}

    def section(self, source: dict[str, Any], *, in_draft: bool) -> dict[str, Any]:
        document_id = str(source["document_id"])
        if document_id not in self._documents:
            self._documents[document_id] = papers.read(UUID(document_id))
        document = self._documents[document_id]
        section = None if document is None else document.section(source["section"])
        out: dict[str, Any] = {
            "kind": "section",
            "document_id": document_id,
            "title": "" if document is None else document.title,
            "number": source["section"],
            "heading": "" if section is None else section.heading,
        }
        if in_draft:
            # A section that is gone could not be cited any more either.
            out["replaced"] = section is None or section.is_replaced
        return out


def _draft_answers(
    answers: list[dict[str, Any]], sheet: dict[str, Any], sources: _Sources
) -> list[dict[str, Any]]:
    """The answers of a draft's proposal: a figure with the value the
    answer was drafted from and whether the data sheet gives another now,
    a section with whether it is replaced now."""
    out = []
    for answer in answers:
        turned = []
        for source in answer["sources"]:
            if source["kind"] == "section":
                turned.append(sources.section(source, in_draft=True))
                continue
            now = sheet.get(source["figure"])
            turned.append(
                {
                    "kind": "figure",
                    "figure": source["figure"],
                    "text": FIGURE_TEXTS.get(source["figure"], source["figure"]),
                    "value": source["value"],
                    # A figure that is left out of the sheet now has changed
                    # as well.
                    "changed": now is None or now.value != source["value"],
                }
            )
        out.append({**answer, "sources": turned})
    return out


def _sheet_answers(
    answers: list[dict[str, Any]], sources: _Sources
) -> list[dict[str, Any]]:
    """The answers of a finalized sheet: a figure with the text and the
    value stored with it, a section with its document's title and its
    heading."""
    return [
        {
            **answer,
            "sources": [
                sources.section(source, in_draft=False)
                if source["kind"] == "section"
                else source
                for source in answer["sources"]
            ],
        }
        for answer in answers
    ]


@router.get(
    "/lender-questionnaires/{questionnaire_id}",
    auth=StaffSessionAuth(),
    response={200: QuestionnaireDetailOut, 404: DetailOut},
)
def get_lender_questionnaire(
    request: StaffRequest, questionnaire_id: UUID
) -> Status[dict[str, Any]]:
    """One questionnaire with its draft and its answer sheet. A
    questionnaire of another company and an id that is no questionnaire's
    both answer 404."""
    questionnaire = LenderQuestionnaire.objects.filter(pk=questionnaire_id).first()
    if questionnaire is None:
        return Status(404, _NOT_FOUND)
    association = Association.objects.values("id", "name").get(
        pk=questionnaire.association_id
    )
    unit = Unit.objects.values("id", "label").get(pk=questionnaire.unit_id)
    sources = _Sources()

    draft = (
        QuestionnaireDraft.objects.filter(questionnaire_id=questionnaire.id)
        .select_related("as_of_period")
        .first()
    )
    proposal = (
        None
        if draft is None or draft.proposal_id is None
        else Proposal.objects.get(pk=draft.proposal_id)
    )
    draft_out: dict[str, Any] | None = None
    if draft is not None:
        proposal_out = None
        if proposal is not None:
            answers = proposal.payload["answers"]
            # The data sheet as it is now, for that home and the draft's
            # month: read only for a draft that cites a figure.
            cites_a_figure = any(
                source["kind"] == "figure"
                for answer in answers
                for source in answer["sources"]
            )
            sheet = (
                sheet_values(
                    data_sheet(
                        questionnaire.association_id,
                        questionnaire.unit_id,
                        draft.as_of_period,
                    )
                )
                if cites_a_figure
                else {}
            )
            proposal_out = {
                "id": proposal.id,
                "status": proposal.status,
                "answers": _draft_answers(answers, sheet, sources),
            }
        draft_out = {
            "outcome": draft.outcome,
            "disposition": draft.disposition,
            "reason": draft.reason,
            "unusable": draft.unusable,
            "model": draft.model,
            "drafted_at": iso_utc(draft.created_at),
            "as_of": _month(draft.as_of_period),
            # A document recorded after the draft was logged: later by the
            # time it was recorded, and of two recorded at one time, by id.
            "documents_recorded_since": Document.objects.filter(
                Q(created_at__gt=draft.created_at)
                | Q(created_at=draft.created_at, id__gt=draft.id),
                association_id=questionnaire.association_id,
            ).exists(),
            "proposal": proposal_out,
        }

    answer_sheet = (
        QuestionnaireAnswerSheet.objects.filter(questionnaire_id=questionnaire.id)
        .select_related("as_of_period")
        .first()
    )
    sheet_out: dict[str, Any] | None = None
    if answer_sheet is not None:
        # The staff member who finalized, by the label; an id is looked up
        # as a staff member's only where the sheet's type says it is one.
        staff_id = (
            answer_sheet.finalized_by_id
            if answer_sheet.finalized_by_type == "staff"
            else None
        )
        label = None if staff_id is None else _staff_label(staff_id, None)
        sheet_out = {
            "id": answer_sheet.id,
            "finalized_at": iso_utc(answer_sheet.created_at),
            "finalized_by": {
                "type": answer_sheet.finalized_by_type,
                "id": None if label is None else staff_id,
                "label": label,
            },
            "as_of": _month(answer_sheet.as_of_period),
            "answers": _sheet_answers(answer_sheet.answers, sources),
            # The company's name and what was recorded of the sheet as
            # sent. The stored sheet is read and not changed.
            **signoffs_reading.sheet_records(answer_sheet.id, answer_sheet.company_id),
        }

    return Status(
        200,
        {
            "id": questionnaire.id,
            "received_date": questionnaire.received_date,
            "return_by": questionnaire.return_by,
            # The contact of this questionnaire's own row, as stored.
            "contact": {
                "name": questionnaire.contact_name,
                "email": questionnaire.contact_email,
                "phone": questionnaire.contact_phone,
            },
            "lender_name": questionnaire.lender_name,
            "association": association,
            "unit": unit,
            "questions": questionnaire.questions,
            "status": questionnaire_status(
                answer_sheet is not None,
                None if draft is None else draft.outcome,
                None if proposal is None else proposal.status,
            ),
            "draft": draft_out,
            "answer_sheet": sheet_out,
        },
    )


@router.get(
    "/associations/{association_id}/questionnaire-options",
    auth=StaffSessionAuth(),
    response={200: QuestionnaireOptionsOut, 404: DetailOut},
)
def questionnaire_options(
    request: StaffRequest, association_id: UUID
) -> Status[dict[str, Any]]:
    """What the form that takes a questionnaire in offers for an
    association: every unit, by label by code point and then by id, and the
    closed months, newest first, which are none for an association with no
    ledger. Not paged: an association has a few hundred units at most."""
    association = Association.objects.values("id", "name").filter(pk=association_id)
    found = association.first()
    if found is None:
        return Status(404, _NOT_FOUND)
    units = sorted(
        Unit.objects.filter(association_id=association_id).values("id", "label"),
        key=lambda unit: (unit["label"], str(unit["id"])),
    )
    months = Period.objects.filter(
        association_id=association_id, status="closed"
    ).order_by("-first_day")
    return Status(
        200,
        {
            "association": found,
            "units": units,
            "closed_months": [_month(period) for period in months],
        },
    )


# --- The runs of an agent ----------------------------------------------------------

# A run is one piece of work one agent did on one thing. Nothing is stored
# for it: it is read from what the agent's own tables hold. This names the
# kinds of run there are, one for each agent, so that the next agent's runs
# are one entry more. An `invoice_coding` is one InvoiceCoding, a
# `questionnaire_draft` one QuestionnaireDraft and a `board_report_draft`
# one BoardReportDraft. A `photograph_reading` is one PhotographReading
# whose outcome is `proposed` or `needs_person`, of a photograph that was
# not withdrawn (docs/specs/m4-7-2-photograph-reading.md): a reading that
# found nothing is no run, since a round of a hundred homes would bury
# every other agent's runs. An `owner_reply_draft` is one OwnerReplyDraft,
# what the Owner reply agent made of one owner's email
# (docs/specs/m4-2-2-owner-reply-agent.md). An `assistant_reading` is one
# AssistantReading, what the Homeowner assistant made of one question an
# owner asked in the portal (docs/specs/m4-3-homeowner-assistant.md). An
# `architectural_reading` is one ArchitecturalReading, what the
# Architectural request agent found for one owner's request to change a
# home (docs/specs/m4-8-architectural-request-agent.md). A
# `sheet_reading` is one SheetReading, what the Onboarding agent made of one
# association's documents (docs/specs/m5-1-association-onboarding.md). A
# run's id is its kind, written with hyphens, a colon and the id of the
# row it is read from: `invoice-coding:`, `questionnaire-draft:`,
# `board-report-draft:`, `photograph-reading:`, `owner-reply-draft:`,
# `assistant-reading:`, `architectural-reading:` or `sheet-reading:`, and the
# row's id.
RUN_KINDS = (
    "invoice_coding",
    "questionnaire_draft",
    "board_report_draft",
    "photograph_reading",
    "owner_reply_draft",
    "assistant_reading",
    "architectural_reading",
    "sheet_reading",
)
# The kinds of record, one for each agent, in the order of the cards of the
# Agents page (docs/specs/n1-names-and-records.md, part 10), written out,
# so that the order of the cards is no order of the runs. The fourth is the
# close agent's, which has no run on that page: its work is shown on the
# close desk. A `close_preparation` is one ClosePreparation. The fifth is
# the Inspection agent's, the sixth the Owner reply agent's, the seventh
# the Homeowner assistant's, the eighth the Architectural request agent's
# and the ninth the Onboarding agent's. A new agent's record is one name more here, with the rule of its counts in
# `agent_records` below.
RECORD_KINDS = (
    "invoice_coding",
    "questionnaire_draft",
    "board_report_draft",
    "close_preparation",
    "photograph_reading",
    "owner_reply_draft",
    "assistant_reading",
    "architectural_reading",
    "sheet_reading",
)

RunKind = Literal[
    "invoice_coding",
    "questionnaire_draft",
    "board_report_draft",
    "photograph_reading",
    "owner_reply_draft",
    "assistant_reading",
    "architectural_reading",
    "sheet_reading",
]
# What a run came to, in the words its agent's own endpoint has for that
# state. A coding: the status of a coded email, every status but `new`,
# what a person did with the email among them. A questionnaire's draft:
# the status of its questionnaire, every status but `new`. A drafted
# report: `needs_person`, or the status of its proposal. A photograph's
# reading: its photograph's state, one of the five of
# `inspections/status.py`, which are the four names before `replied` here
# and `needs_person`. A drafted reply to an owner's email: the status of
# its email, every status but `new`, by `correspondence/status.py`:
# `drafted`, `needs_person`, `set_aside` and `replied`. A question the
# Homeowner assistant read: the status of the question, every status but
# `new`, by `assistant/status.py`: `needs_person`, `replied` and the three
# names after it. An owner's request the Architectural request agent read:
# `needs_person`, `read` where no day was proposed, or the status of the
# proposal of the day. An association's documents the Onboarding agent read:
# `needs_person` where they were not read, `pending` while a group of its
# rules waits for a person, and `read` once none does.
RunOutcome = Literal[
    "proposed",
    "needs_person",
    "approved",
    "rejected",
    "drafted",
    "finalized",
    "pending",
    "recorded_by_hand",
    "set_aside",
    "finding_proposed",
    "finding_recorded",
    "nothing_found",
    "not_read",
    "replied",
    "to_approve",
    "answered",
    "closed",
    "read",
]
RunTask = Literal[
    # Of an invoice coding.
    "read_email",
    "find_association",
    "find_vendor",
    "choose_account",
    "read_invoice",
    "propose_bill",
    "code_invoice",
    # What a person did with a coding's email, as the run's last step.
    "record_by_hand",
    "set_email_aside",
    # Of a questionnaire's draft.
    "read_questions",
    "read_figures",
    "draft_answers",
    "propose_answers",
    "draft_questionnaire",
    "finalize_answers",
    # Of a drafted report, which has `read_figures` as well.
    "write_report",
    "propose_packet",
    "draft_report",
    # Of a photograph's reading.
    "read_photograph",
    "propose_finding",
    # Of a drafted reply to an owner's email.
    "read_documents",
    "read_account",
    "draft_reply",
    "propose_reply",
    "finalize_reply",
    # Of a question the Homeowner assistant read, which has
    # `read_documents` as well.
    "find_answer",
    "leave_to_person",
    "propose_answer",
    "post_answer",
    # Of an owner's request the Architectural request agent read, which has
    # `read_documents` as well.
    "read_request",
    "leave_out",
    "work_out_day",
    "propose_day",
    # Of an association's documents the Onboarding agent read, which has
    # `read_documents` as well.
    "find_rules",
    "drop_entries",
    "propose_rules",
]


class AgentRunListParams(Schema):
    cursor: str | None = None
    limit: int = Field(50, ge=1, le=200)


class RunAgentOut(Schema):
    id: UUID
    name: str


class RunStepOut(Schema):
    # A name the page words.
    task: RunTask
    # Null, one value, or values in the order fixed for the task.
    result: str | int | list[str | int] | None
    state: Literal["done", "waiting", "flagged"]


class AgentRunOut(Schema):
    # The run's kind, a colon and the id of the row it is read from.
    id: str
    kind: RunKind
    # Null for a drafted report with no proposal, in a company that has no
    # agent of the report runner's name: a drafted report keeps no agent.
    agent: RunAgentOut | None
    # What the run worked on, in the order fixed for its kind. A coding:
    # the email's subject, or null when it has none. A questionnaire's
    # draft: the lender's name and the association's. A drafted report:
    # the association's name and the month, written YYYY-MM. A
    # photograph's reading: the association's name, the home's label and
    # the day the round was walked, written YYYY-MM-DD. A drafted reply to
    # an owner's email: the email's subject as it is stored, which is the
    # empty text for an email with none, and the day it was received,
    # written YYYY-MM-DD. A question the Homeowner assistant read: the
    # association's name, the home's label and the day it was asked,
    # written YYYY-MM-DD, and nothing of its text. An owner's request to
    # change a home: the same three, with the day it was sent. An
    # association's documents: its name and the day a person asked for them
    # to be read, written YYYY-MM-DD.
    subject: str | list[str] | None
    outcome: RunOutcome
    # ISO 8601 in UTC with six microsecond digits.
    started_at: str
    # The last of the run's steps that holds a result, as the run's own
    # reading sends that step; null for a run none of whose steps holds
    # one. It says what waits in the run, or what it came to.
    detail: RunStepOut | None


class AgentRunPage(Schema):
    items: list[AgentRunOut]
    next_cursor: str | None


class RunEmailTriggerOut(Schema):
    """What set an invoice coding off: an email."""

    kind: Literal["invoice_email"]
    from_address: str
    # The email's subject; null when it has none.
    subject: str | None
    received_date: datetime.date


class RunQuestionnaireTriggerOut(Schema):
    """What set a questionnaire's draft off: a lender's questionnaire
    about one home."""

    kind: Literal["lender_questionnaire"]
    lender_name: str
    received_date: datetime.date
    association: AssociationRef
    unit: QuestionnaireUnitOut


class RunMonthTriggerOut(Schema):
    """What set a drafted report off: a closed month of an association."""

    kind: Literal["closed_month"]
    association: AssociationRef
    # Written YYYY-MM.
    period: str


class RunPhotographTriggerOut(Schema):
    """What set a photograph's reading off: a photograph of one home,
    taken in one round. It holds what the photograph's own address needs:
    the association, the round and the photograph."""

    kind: Literal["inspection_photograph"]
    association: AssociationRef
    unit: QuestionnaireUnitOut
    # The day the round was walked.
    walked_on: datetime.date
    round_id: UUID
    photograph_id: UUID


class RunOwnerEmailTriggerOut(Schema):
    """What set a drafted reply off: an owner's email. It holds what the
    email's own address needs, the email, and the association whose
    sections were sent, or would have been. It holds no sender's line and
    nothing of the email's text."""

    kind: Literal["owner_email"]
    email_id: UUID
    # The email's subject; null when it has none.
    subject: str | None
    received_date: datetime.date
    association: AssociationRef


class RunOwnerQuestionTriggerOut(Schema):
    """What set the Homeowner assistant off: a question an owner asked in
    the portal about one home. It holds what the question's own address
    needs, the question, and names it by its home and its day. It holds
    nothing of the question's text and not who asked."""

    kind: Literal["owner_question"]
    question_id: UUID
    association: AssociationRef
    unit: QuestionnaireUnitOut
    asked_on: datetime.date


class RunArchitecturalRequestTriggerOut(Schema):
    """What set the Architectural request agent off: an owner's request to
    change one home. It holds what the request's own address needs, the
    request, and names it by its home and its day. It holds nothing of the
    request's text and not who sent it."""

    kind: Literal["architectural_request"]
    request_id: UUID
    association: AssociationRef
    unit: QuestionnaireUnitOut
    sent_on: datetime.date


class RunRuleSheetTriggerOut(Schema):
    """What set the Onboarding agent off: a person who asked for an
    association's documents to be read. It holds what the rule sheet's own
    address needs, the association, how many documents there were, and the
    day in UTC."""

    kind: Literal["rule_sheet"]
    association: AssociationRef
    documents: int
    asked_on: datetime.date


class RunTrailEntryOut(Schema):
    # ISO 8601 in UTC with six microsecond digits.
    occurred_at: str
    actor_label: str
    command_name: str
    outcome: Outcome


class AgentRunDetailOut(Schema):
    id: str
    kind: RunKind
    agent: RunAgentOut | None
    outcome: RunOutcome
    # One of eight shapes, told apart by its `kind`.
    trigger: Annotated[
        RunEmailTriggerOut
        | RunQuestionnaireTriggerOut
        | RunMonthTriggerOut
        | RunPhotographTriggerOut
        | RunOwnerEmailTriggerOut
        | RunOwnerQuestionTriggerOut
        | RunArchitecturalRequestTriggerOut
        | RunRuleSheetTriggerOut,
        Field(discriminator="kind"),
    ]
    model: str
    prompt_version: str
    started_at: str
    # What the record shows was established, in a fixed order. Not a log of
    # what the model did, which is not stored.
    steps: list[RunStepOut]
    # The audit entries of the run, oldest first.
    trail: list[RunTrailEntryOut]


def _run_id(kind: str, row_id: UUID) -> str:
    return f"{kind.replace('_', '-')}:{row_id}"


def _row_of_run(run_id: str) -> tuple[str, UUID] | None:
    """The kind of the run an id names and the id of the row it is read
    from, or None for an id of another shape: one that begins with no kind
    of `RUN_KINDS`, or whose rest is not an id as this server writes one."""
    try:
        row_id = UUID(run_id.partition(":")[2])
    except ValueError:
        return None
    for kind in RUN_KINDS:
        # One run has one id: only the form the list gives is answered.
        if run_id == _run_id(kind, row_id):
            return kind, row_id
    return None


def report_run_outcome(draft_outcome: str, proposal_status: str | None) -> str:
    """What a drafted report has come to, as the outcome of its run:
    `needs_person` for a month that needs a person, and otherwise the
    status of the draft's proposal, `pending`, `approved` or `rejected`.
    Both endpoints for runs read it from here. The drafted reports'
    endpoint gives the same two fields apart, and its page puts them
    together; a test holds this function to that endpoint's answer for a
    draft in every state."""
    if draft_outcome == "needs_person" or proposal_status is None:
        return "needs_person"
    return proposal_status


def architectural_run_outcome(reading_outcome: str, proposal_status: str | None) -> str:
    """What the reading of an owner's request has come to, as the outcome of
    its run: `needs_person` where nothing was read, `read` where it was and
    no day was proposed, and otherwise the status of the proposal of the
    day. Both endpoints for runs read it from here. It is no status of the
    request: a person decides that beside it."""
    if reading_outcome == "needs_person" or proposal_status is None:
        return reading_outcome
    return proposal_status


def sheet_run_outcome(reading_outcome: str, statuses: Iterable[str]) -> str:
    """What the reading of an association's documents has come to, as the
    outcome of its run: `needs_person` where they were not read, `pending`
    while the proposal of one of its groups waits, and `read` once none
    does. What became of each group is a step of its own: the groups of one
    reading can end each in its own way. Both endpoints for runs read it from
    here."""
    if reading_outcome == "needs_person":
        return reading_outcome
    return "pending" if "pending" in statuses else "read"


# The rows a run is read from, one table for each kind.
_RunRow = (
    InvoiceCoding
    | QuestionnaireDraft
    | BoardReportDraft
    | PhotographReading
    | OwnerReplyDraft
    | AssistantReading
    | ArchitecturalReading
    | SheetReading
)
# The rows that name one proposal each, in a column of their own. A
# photograph's reading names several, in rows of a table of their own, and
# so does an association's sheet, in its own row.
_OneProposalRow = (
    InvoiceCoding
    | QuestionnaireDraft
    | BoardReportDraft
    | OwnerReplyDraft
    | AssistantReading
    | ArchitecturalReading
)


def _reply_runs() -> QuerySet[OwnerReplyDraft]:
    """The Owner reply agent's drafts, each with its email's subject and
    received day and with nothing else of the email: its text and its
    sender's line are not read for a run."""
    return OwnerReplyDraft.objects.select_related("email").defer(
        "email__body", "email__from_address"
    )


def _reply_subject(email: OwnerEmail) -> list[str]:
    """What a drafted reply's run worked on, as two values: the email's
    subject as it is stored, the empty text for an email with none, and
    the day it was received. The page words an email with no subject."""
    return [email.subject, email.received_date.isoformat()]


def _question_runs() -> QuerySet[AssistantReading]:
    """The Homeowner assistant's readings, each with its agent and its
    question's home and day, and with nothing of the question's text, which
    is not read for a run."""
    return AssistantReading.objects.select_related("agent", "question__unit").defer(
        "question__text"
    )


def _architectural_runs() -> QuerySet[ArchitecturalReading]:
    """The Architectural request agent's readings, each with its request's
    home and day, and with nothing of the request's text, which is not read
    for a run."""
    return ArchitecturalReading.objects.select_related("request__unit").defer(
        "request__text"
    )


def _sheet_runs() -> QuerySet[SheetReading]:
    """The Onboarding agent's readings, each with its request, for the day
    it was asked."""
    return SheetReading.objects.select_related("request")


def _groups_proposed(reading: SheetReading) -> list[UUID]:
    """The proposals a reading of an association's documents names, in the
    order of the sheet's groups."""
    return [
        UUID(reading.proposals[group.name])
        for group in GROUPS
        if group.name in reading.proposals
    ]


def _sheet_subject(reading: SheetReading, association_name: str) -> list[str]:
    asked_on = reading.request.created_at.astimezone(datetime.UTC).date()
    return [association_name, asked_on.isoformat()]


def _reading_runs() -> QuerySet[PhotographReading]:
    """The readings that are runs: those that proposed a finding or handed
    their photograph to a person, of a photograph that was not withdrawn.
    A reading that found nothing is no run, and a withdrawn photograph is
    in no run. Each comes with its photograph, its round and its home."""
    return PhotographReading.objects.filter(
        ~Exists(
            InspectionPhotographWithdrawal.objects.filter(
                photograph_id=OuterRef("photograph_id")
            )
        ),
        outcome__in=(PROPOSED, NEEDS_PERSON),
    ).select_related("photograph__round", "photograph__unit")


def _findings_proposed(reading_ids: Sequence[UUID]) -> dict[UUID, list[UUID]]:
    """The findings some readings proposed, by reading: the ids of their
    proposals, in the order of the kinds. One statement for any number of
    readings, and none for none. It is where a run of this kind is wider
    than every other: a reading names several proposals, one for a kind."""
    place = {kind: number for number, kind in enumerate(RULE_KINDS)}
    named = sorted(
        PhotographReadingProposal.objects.filter(
            reading_id__in=list(reading_ids)
        ).values_list("reading_id", "kind", "proposal_id"),
        key=lambda row: place[row[1]],
    )
    found: dict[UUID, list[UUID]] = {}
    for reading_id, _, proposal_id in named:
        found.setdefault(reading_id, []).append(proposal_id)
    return found


# What a photograph's state is worked out from beside its reading's
# outcome, for some photographs, with one statement: how many proposals of
# a finding on it wait, whoever made them, how many findings it holds that
# were not taken back and how many that were, and whether a person has
# marked it as looked at. Every condition is a fragment of the one rule's
# own module, `inspections/status.py`, and none is of this file.
_PHOTOGRAPH_STATE_INPUTS_SQL = f"""
SELECT p.id,
       {waiting_count_sql(FINDING_COMMAND, photograph_id="p.id::text")},
       (SELECT count(*) FROM inspection_finding held
         WHERE held.photograph_id = p.id AND {finding_stands_sql("held")}),
       (SELECT count(*) FROM inspection_finding held
         WHERE held.photograph_id = p.id AND NOT {finding_stands_sql("held")}),
       EXISTS (SELECT 1 FROM photograph_look looked
                WHERE looked.photograph_id = p.id)
  FROM inspection_photograph p
 WHERE p.id = ANY(%s)
"""


def reading_run_outcomes(readings: Sequence[PhotographReading]) -> dict[UUID, str]:
    """What the run of each of these readings came to, by the reading's
    id: its photograph's state, by `photograph_state` of
    `inspections/status.py` and by no rule of its own. One statement for
    any number of readings, and none for none. Both endpoints for runs
    read it from here."""
    if not readings:
        return {}
    of_photograph = {reading.photograph_id: reading for reading in readings}
    with connection.cursor() as cursor:
        cursor.execute(_PHOTOGRAPH_STATE_INPUTS_SQL, [list(of_photograph)])
        rows = cursor.fetchall()
    return {
        of_photograph[photograph_id].id: photograph_state(
            proposals_waiting=int(waiting),
            findings_that_stand=int(stand),
            findings_taken_back=int(taken_back),
            reading_outcome=of_photograph[photograph_id].outcome,
            looked_at=bool(looked_at),
        )
        for photograph_id, waiting, stand, taken_back, looked_at in rows
    }


@router.get("/agent-runs", auth=StaffSessionAuth(), response=AgentRunPage)
def list_agent_runs(
    request: StaffRequest, params: Query[AgentRunListParams]
) -> dict[str, Any]:
    """The runs of the company's agents, of every kind together, newest
    first by the time the row was written and then by its id, one page at a
    time. The number of queries does not grow with the runs."""
    # Each table's newest rows after the cursor, as many as a page holds:
    # the page's runs are among them, whichever kinds it holds. A table
    # that has more says so.
    codings, more_codings = page_newest_first(
        InvoiceCoding.objects.select_related("email"),
        "created_at",
        params.cursor,
        params.limit,
    )
    answers, more_answers = page_newest_first(
        QuestionnaireDraft.objects.select_related("questionnaire", "as_of_period"),
        "created_at",
        params.cursor,
        params.limit,
    )
    reports, more_reports = page_newest_first(
        BoardReportDraft.objects.select_related("period"),
        "created_at",
        params.cursor,
        params.limit,
    )
    readings, more_readings = page_newest_first(
        _reading_runs(), "created_at", params.cursor, params.limit
    )
    replies, more_replies = page_newest_first(
        _reply_runs(), "created_at", params.cursor, params.limit
    )
    questions, more_questions = page_newest_first(
        _question_runs(), "created_at", params.cursor, params.limit
    )
    changes, more_changes = page_newest_first(
        _architectural_runs(), "created_at", params.cursor, params.limit
    )
    sheet_readings, more_sheets = page_newest_first(
        _sheet_runs(), "created_at", params.cursor, params.limit
    )
    newest: list[_RunRow] = sorted(
        [
            *codings,
            *answers,
            *reports,
            *readings,
            *replies,
            *questions,
            *changes,
            *sheet_readings,
        ],
        key=lambda row: (row.created_at, row.id),
        reverse=True,
    )
    page = newest[: params.limit]
    # The cursor is the page's last run, of whichever kind: the next page
    # asks each table for what stands after it.
    left = len(newest) > len(page) or any(
        more is not None
        for more in (
            more_codings,
            more_answers,
            more_reports,
            more_readings,
            more_replies,
            more_questions,
            more_changes,
            more_sheets,
        )
    )
    next_cursor = (
        encode_time_cursor(page[-1].created_at, page[-1].id) if left and page else None
    )

    # The readings of the page: the findings each proposed, read with one
    # statement, and what each one's run came to, with one more.
    read = [row for row in page if isinstance(row, PhotographReading)]
    proposed_by = _findings_proposed([row.id for row in read])
    # And the groups of rules each sheet's reading of the page proposed.
    for row in page:
        if isinstance(row, SheetReading):
            proposed_by[row.id] = _groups_proposed(row)
    reading_outcomes = reading_run_outcomes(read)

    # What each run of the page is shown with, each read by id. A
    # proposal is read with its payload and its decision, for the run's
    # detail: the one a row names, and the several a reading names.
    proposals = {
        proposal.id: proposal
        for proposal in Proposal.objects.filter(
            pk__in=[
                *(
                    row.proposal_id
                    for row in page
                    if not isinstance(row, PhotographReading | SheetReading)
                    and row.proposal_id
                ),
                *(proposal_id for ids in proposed_by.values() for proposal_id in ids),
            ]
        )
    }

    def proposal_of(row: _RunRow) -> Proposal | None:
        """A row's proposal, or None when it has none. A reading names
        its proposals elsewhere, and has none here."""
        if isinstance(row, PhotographReading | SheetReading) or not row.proposal_id:
            return None
        return proposals.get(row.proposal_id)

    def status_of(row: _RunRow) -> str | None:
        """The status of a row's proposal, or None when it has none."""
        found = proposal_of(row)
        return None if found is None else found.status

    # A drafted report keeps no agent: its proposal's, or the company's
    # agent of the report runner's name where it has no proposal.
    agent_ids = {
        row.agent_id for row in page if not isinstance(row, BoardReportDraft)
    } | {proposal.proposed_by_agent_id for proposal in proposals.values()}
    wanted = Q(pk__in=agent_ids)
    if any(isinstance(row, BoardReportDraft) and not row.proposal_id for row in page):
        wanted |= Q(name=REPORT_AGENT_NAME)
    agents = dict(Agent.objects.filter(wanted).values_list("id", "name"))
    by_name = {name: agent_id for agent_id, name in agents.items()}

    def agent_of(row: _RunRow) -> dict[str, Any] | None:
        agent_id: UUID | None
        if not isinstance(row, BoardReportDraft):
            agent_id = row.agent_id
        elif row.proposal_id:
            agent_id = proposals[row.proposal_id].proposed_by_agent_id
        else:
            agent_id = by_name.get(REPORT_AGENT_NAME)
        return None if agent_id is None else {"id": agent_id, "name": agents[agent_id]}

    associations = dict(
        Association.objects.filter(
            pk__in={
                association_id
                for row in page
                if (association_id := _association_of_run(row)) is not None
            }
        ).values_list("id", "name")
    )
    # The answer sheets, each with who made it and when, and no answer.
    sheets = {
        sheet.questionnaire_id: sheet
        for sheet in QuestionnaireAnswerSheet.objects.filter(
            questionnaire_id__in=[
                row.questionnaire_id
                for row in page
                if isinstance(row, QuestionnaireDraft)
            ]
        ).only("questionnaire_id", "finalized_by_type", "finalized_by_id", "created_at")
    }
    finalized = set(sheets)
    # What a person did with the emails of the page's codings, read with
    # one statement, whatever the number of runs.
    handlings = {
        handled.email_id: handled
        for handled in EmailHandling.objects.filter(
            email_id__in=[
                row.email_id for row in page if isinstance(row, InvoiceCoding)
            ]
        )
    }
    # The codings' emails whose answer is hidden until a person has checked
    # it, by the one rule, with one statement: their runs stop at the email.
    covered = checks.covered_emails(
        row.email_id for row in page if isinstance(row, InvoiceCoding)
    )
    # What a person did with the owners' emails of the page's drafted
    # replies, replied or set aside, read with one statement, whatever the
    # number of runs.
    owner_handlings = {
        finished.email_id: finished
        for finished in OwnerEmailHandling.objects.filter(
            email_id__in=[
                row.email_id for row in page if isinstance(row, OwnerReplyDraft)
            ]
        )
    }
    # What stands beside the questions of the page's readings, with four
    # statements, whatever the number of runs.
    standings = standings_of(
        row.question_id for row in page if isinstance(row, AssistantReading)
    )
    # The labels of the staff members who decided a proposal of the page,
    # finalized a questionnaire of it, finished an email of it, finished
    # an owner's email of it or posted an answer of it, read with one
    # statement, by the one rule of a label.
    staff_labels = audit_api.staff_labels(
        {
            proposal.decided_by_staff_id
            for proposal in proposals.values()
            if proposal.decided_by_staff_id
        }
        | {
            sheet.finalized_by_id
            for sheet in sheets.values()
            if sheet.finalized_by_type == "staff" and sheet.finalized_by_id
        }
        | {handled.staff_user_id for handled in handlings.values()}
        | {finished.staff_user_id for finished in owner_handlings.values()}
        | {
            standing.answer.staff_user_id
            for standing in standings.values()
            if standing.answer is not None and standing.answer.staff_user_id
        }
    )

    items = []
    for row in page:
        subject: str | list[str] | None
        handled = None
        finished = None
        standing = None
        if isinstance(row, InvoiceCoding):
            kind = "invoice_coding"
            subject = row.email.subject or None
            handled = handlings.get(row.email_id)
            outcome = email_status(
                None if handled is None else handled.kind,
                row.outcome,
                status_of(row),
            )
        elif isinstance(row, QuestionnaireDraft):
            kind = "questionnaire_draft"
            subject = [
                row.questionnaire.lender_name,
                associations[row.questionnaire.association_id],
            ]
            outcome = questionnaire_status(
                row.questionnaire_id in finalized, row.outcome, status_of(row)
            )
        elif isinstance(row, PhotographReading):
            kind = "photograph_reading"
            subject = [
                associations[row.photograph.round.association_id],
                row.photograph.unit.label,
                row.photograph.round.walked_on.isoformat(),
            ]
            # Its photograph's state, and no rule of its own.
            outcome = reading_outcomes[row.id]
        elif isinstance(row, OwnerReplyDraft):
            kind = "owner_reply_draft"
            subject = _reply_subject(row.email)
            finished = owner_handlings.get(row.email_id)
            # Its email's status, by the one rule, and no rule of its own.
            outcome = owner_email_status(
                None if finished is None else finished.kind,
                row.outcome,
                status_of(row),
            )
        elif isinstance(row, AssistantReading):
            kind = "assistant_reading"
            subject = [
                associations[row.question.association_id],
                row.question.unit.label,
                row.question.asked_on.isoformat(),
            ]
            standing = standings[row.question_id]
            # Its question's status, by the one rule, and no rule of its own.
            outcome = owner_question_status(standing)
        elif isinstance(row, ArchitecturalReading):
            kind = "architectural_reading"
            subject = [
                associations[row.association_id],
                row.request.unit.label,
                row.request.sent_on.isoformat(),
            ]
            outcome = architectural_run_outcome(row.outcome, status_of(row))
        elif isinstance(row, SheetReading):
            kind = "sheet_reading"
            subject = _sheet_subject(row, associations[row.association_id])
            outcome = sheet_run_outcome(
                row.outcome,
                [proposals[one].status for one in proposed_by[row.id]],
            )
        else:
            kind = "board_report_draft"
            subject = [associations[row.association_id], month_label(row.period)]
            outcome = report_run_outcome(row.outcome, status_of(row))
        items.append(
            {
                "id": _run_id(kind, row.id),
                "kind": kind,
                "agent": agent_of(row),
                "subject": subject,
                "outcome": outcome,
                "started_at": iso_utc(row.created_at),
                "detail": run_detail(
                    row,
                    proposal_of(row),
                    sheets.get(row.questionnaire_id)
                    if isinstance(row, QuestionnaireDraft)
                    else None,
                    staff_labels,
                    handled,
                    found=[
                        proposals[proposal_id]
                        for proposal_id in proposed_by.get(row.id, [])
                    ],
                    finished=finished,
                    standing=standing,
                    covered=isinstance(row, InvoiceCoding) and row.email_id in covered,
                ),
            }
        )
    return {"items": items, "next_cursor": next_cursor}


def _association_of_run(row: _RunRow) -> UUID | None:
    """The association a run's row is of, or None for a coding, whose
    email has none. A drafted reply's is the one its row names: the
    association whose sections were sent, or would have been."""
    if isinstance(row, InvoiceCoding):
        return None
    if isinstance(row, QuestionnaireDraft):
        return row.questionnaire.association_id
    if isinstance(row, PhotographReading):
        return row.photograph.round.association_id
    if isinstance(row, AssistantReading):
        return row.question.association_id
    return row.association_id


def _staff_label(
    staff_id: UUID | None, staff_labels: dict[UUID, str] | None
) -> str | None:
    """A staff member's label, the name where one is set and the email
    where none is: from the labels that were read already, where a caller
    hands them in, and otherwise read here, by id, with one statement. It
    comes of `staff_labels` of `audit/api.py` either way, reached through
    that module when it is asked. None for no id and for an id that names
    no staff member of the company."""
    if staff_id is None:
        return None
    if staff_labels is None:
        staff_labels = audit_api.staff_labels([staff_id])
    return staff_labels.get(staff_id)


def _decision(
    proposal: Proposal, staff_labels: dict[UUID, str] | None = None
) -> list[str | int] | None:
    """Who decided a proposal and on which day, as two values: the staff
    member's label and the day; None where the record does not say."""
    if proposal.decided_by_staff_id is None or proposal.decided_at is None:
        return None
    label = _staff_label(proposal.decided_by_staff_id, staff_labels)
    if label is None:
        return None
    day = proposal.decided_at.astimezone(datetime.UTC).date()
    return [label, day.isoformat()]


def _proposal_step(
    task: str, proposal: Proposal, staff_labels: dict[UUID, str] | None = None
) -> dict[str, Any]:
    """The step of a run that is its proposal: it waits while the proposal
    is pending; once the proposal is decided it says who decided and on
    which day, and is done for an approval and flagged for a rejection."""
    if proposal.status == "pending":
        return {"task": task, "result": None, "state": "waiting"}
    return {
        "task": task,
        "result": _decision(proposal, staff_labels),
        "state": "done" if proposal.status == "approved" else "flagged",
    }


def _read_email_step(email: InboundEmail) -> dict[str, Any]:
    """The first step of a coding: the email it read."""
    return {"task": "read_email", "result": email.subject or None, "state": "done"}


def _handling_step(
    handled: EmailHandling, staff_labels: dict[UUID, str] | None = None
) -> dict[str, Any]:
    """The last step of a coding whose email a person finished: who did
    it, by the label, and on which day, in UTC, as two values, by the
    email's row of `email_handling`. It says what the record shows, and
    nothing of why the person did it."""
    day = handled.created_at.astimezone(datetime.UTC).date()
    return {
        "task": "record_by_hand"
        if handled.kind == "recorded_by_hand"
        else "set_email_aside",
        "result": [
            _staff_label(handled.staff_user_id, staff_labels) or "staff",
            day.isoformat(),
        ],
        "state": "done",
    }


def _coding_steps_from_the_invoice(
    coding: InvoiceCoding,
    proposal: Proposal | None,
    staff_labels: dict[UUID, str] | None = None,
    handled: EmailHandling | None = None,
    covered: bool = False,
) -> list[dict[str, Any]]:
    """The steps of a coding from `read_invoice` on, which need no row but
    the coding, its proposal and its email's handling: what the invoice
    said, as the proposal's payload holds it, the proposal's own step, the
    reason of a coding that needs a person, and last, where a person
    finished the email, who did and when. Of a coding whose answer
    is hidden until a person has checked it, what the invoice said is left
    out."""
    steps: list[dict[str, Any]] = []
    if proposal is not None:
        if not covered:
            payload = proposal.payload
            steps.append(
                {
                    "task": "read_invoice",
                    "result": [
                        payload["invoice_number"],
                        payload["invoice_date"],
                        payload["amount_cents"],
                    ],
                    "state": "done",
                }
            )
        steps.append(_proposal_step("propose_bill", proposal, staff_labels))
    if coding.outcome == "needs_person":
        steps.append(
            {"task": "code_invoice", "result": coding.reason, "state": "flagged"}
        )
    if handled is not None:
        steps.append(_handling_step(handled, staff_labels))
    return steps


def _invoice_coding_steps(
    coding: InvoiceCoding,
    email: InboundEmail,
    proposal: Proposal | None,
    handled: EmailHandling | None = None,
    covered: bool = False,
) -> list[dict[str, Any]]:
    """The steps of one coding, in their fixed order: what the record shows
    was established, and nothing about how the model got there. Of
    one whose answer is hidden until a person has checked it, the steps are
    the email and the proposal that waits."""
    steps: list[dict[str, Any]] = [_read_email_step(email)]
    if proposal is not None and not covered:
        # The four that come with a proposal are what the inbox shows of it.
        shown = _proposal_out(proposal)
        steps += [
            {
                "task": "find_association",
                "result": shown["association"]["name"],
                "state": "done",
            },
            {
                "task": "find_vendor",
                "result": shown["vendor"]["name"],
                "state": "done",
            },
            {
                "task": "choose_account",
                "result": [
                    shown["account"]["code"],
                    shown["account"]["name"],
                    shown["fund"]["name"],
                ],
                "state": "done",
            },
        ]
    return steps + _coding_steps_from_the_invoice(
        coding, proposal, None, handled, covered
    )


def _finalized_by(
    sheet: QuestionnaireAnswerSheet, staff_labels: dict[UUID, str] | None = None
) -> list[str | int]:
    """Who finalized a questionnaire and on which day, in UTC, as two
    values: the label of the staff member who did, or the actor's type
    when no staff member did. A name is never one of the three types
    (`ACTOR_WORDS` of `accounts/names.py`), so a page tells the two apart.
    The questionnaire's own endpoint names the same staff member."""
    label = None
    if sheet.finalized_by_type == "staff":
        label = _staff_label(sheet.finalized_by_id, staff_labels)
    day = sheet.created_at.astimezone(datetime.UTC).date()
    return [label or sheet.finalized_by_type, day.isoformat()]


def _questionnaire_draft_steps(
    draft: QuestionnaireDraft,
    proposal: Proposal | None,
    sheet: QuestionnaireAnswerSheet | None,
    staff_labels: dict[UUID, str] | None = None,
) -> list[dict[str, Any]]:
    """The steps of one questionnaire's draft, in their fixed order: what
    the record shows was established. The questionnaire and the month are
    the ones the row names, as `read_email` names the email. No step holds
    the text of a question, an answer, a value or a source: a step counts
    them, and no more."""
    steps: list[dict[str, Any]] = [
        {
            "task": "read_questions",
            "result": len(draft.questionnaire.questions),
            "state": "done",
        },
        {
            "task": "read_figures",
            "result": month_label(draft.as_of_period),
            "state": "done",
        },
    ]
    if proposal is not None:
        # The labels of the answers that stand. An answer that was set
        # aside is in the proposal as `not_found` with a fixed sentence: it
        # is counted as set aside, and not as an answer that found nothing.
        set_aside = {entry["question"] for entry in draft.unusable}
        labels = Counter(
            answer["label"]
            for answer in proposal.payload["answers"]
            if answer["question"] not in set_aside
        )
        steps += [
            {
                "task": "draft_answers",
                "result": [
                    labels["supported"],
                    labels["needs_confirmation"],
                    labels["not_found"],
                    len(draft.unusable),
                ],
                "state": "flagged" if draft.unusable else "done",
            },
            _proposal_step("propose_answers", proposal, staff_labels),
        ]
    if draft.outcome == "needs_person":
        steps.append(
            {"task": "draft_questionnaire", "result": draft.reason, "state": "flagged"}
        )
    if sheet is not None:
        steps.append(
            {
                "task": "finalize_answers",
                "result": _finalized_by(sheet, staff_labels),
                "state": "done",
            }
        )
    return steps


def _board_report_draft_steps(
    draft: BoardReportDraft,
    proposal: Proposal | None,
    staff_labels: dict[UUID, str] | None = None,
) -> list[dict[str, Any]]:
    """The steps of one drafted report, in their fixed order: what the
    record shows was established. The month is the one the row names. No
    step says that a check passed or what a model read: the record does
    not hold that."""
    steps: list[dict[str, Any]] = [
        {"task": "read_figures", "result": month_label(draft.period), "state": "done"}
    ]
    if draft.outcome == "drafted":
        steps.append(
            {
                "task": "write_report",
                # The kinds of the report's statements, in the report's
                # order: as many as the report has statements.
                "result": [statement["kind"] for statement in draft.statements],
                "state": "done",
            }
        )
    if proposal is not None:
        steps.append(_proposal_step("propose_packet", proposal, staff_labels))
    if draft.outcome == "needs_person":
        steps.append(
            {"task": "draft_report", "result": draft.reason, "state": "flagged"}
        )
    return steps


def _photograph_reading_steps(
    reading: PhotographReading,
    found: Sequence[Proposal],
    staff_labels: dict[UUID, str] | None = None,
) -> list[dict[str, Any]]:
    """The steps of one photograph's reading, in their fixed order: what
    the record shows was established. `found` holds the proposals the
    reading names, in the order of the kinds.

    The first step is the reading itself, with what was found or why it
    stopped. For a reading that proposed it holds the kinds found, in the
    order of the kinds. For one that handed the photograph to a person it
    is flagged and holds the stored reason, which the system wrote or the
    model gave and the runner checked, and for a number that is not the
    home's the digits that were read after it, as a second value.

    Then one step for each finding the reading proposed: a reading names
    several proposals where every other run names one. Such a step holds
    the finding's kind and waits while its proposal is pending; once a
    person decided the proposal it holds, after the kind, who decided and
    on which day, and is done for an approval and flagged for a rejection.
    No step holds an observation or anything else of the model's reply but
    the reason and the digits the reading's own row keeps."""
    result: str | list[str | int] | None
    if reading.outcome == NEEDS_PERSON:
        result = reading.reason
        if reading.disposition == "wrong_number" and reading.number_seen is not None:
            result = [reading.reason or "", reading.number_seen]
    elif found:
        result = [proposal.payload["kind"] for proposal in found]
    else:
        result = None
    steps: list[dict[str, Any]] = [
        {
            "task": "read_photograph",
            "result": result,
            "state": "flagged" if reading.outcome == NEEDS_PERSON else "done",
        }
    ]
    for proposal in found:
        step = _proposal_step("propose_finding", proposal, staff_labels)
        kind: str = proposal.payload["kind"]
        decided = step["result"]
        steps.append({**step, "result": kind if decided is None else [kind, *decided]})
    return steps


def _reply_finished_step(
    finished: OwnerEmailHandling, staff_labels: dict[UUID, str] | None = None
) -> dict[str, Any]:
    """The last step of a drafted reply whose email a person finished:
    what the person did, `replied` or `set_aside`, who did it, by the
    label, and on which day, in UTC, as three values, by the email's row
    of `owner_email_handling`. It says what the record shows, and nothing
    of why the person did it: no reason, no note and no letter."""
    day = finished.created_at.astimezone(datetime.UTC).date()
    return {
        "task": "finalize_reply",
        "result": [
            finished.kind,
            _staff_label(finished.staff_user_id, staff_labels) or "staff",
            day.isoformat(),
        ],
        "state": "done",
    }


def _reply_steps_from_the_draft(
    draft: OwnerReplyDraft,
    proposal: Proposal | None,
    finished: OwnerEmailHandling | None,
    staff_labels: dict[UUID, str] | None = None,
) -> list[dict[str, Any]]:
    """The steps of a drafted reply from `draft_reply` on, which need no
    row but the draft, its proposal and its email's handling.

    For a draft that waits as a proposal, `draft_reply` holds three
    counts: the answers that were drafted, which are the parts of the
    proposal's stored payload; the parts of the reply that code left out;
    and the points the reply left for a person. It is flagged where a part
    was left out. Then the proposal's own step. For a draft that needs a
    person there is no draft to count: `draft_reply` holds the
    disposition, a name the page words, and is flagged. Last, where a
    person finished the email, what that person did.

    No step holds a point, an answer, an open point or the stored reason:
    a step counts them, or names what the run came to, and no more."""
    steps: list[dict[str, Any]] = []
    if proposal is not None:
        steps += [
            {
                "task": "draft_reply",
                "result": [
                    len(proposal.payload["parts"]),
                    len(draft.unusable),
                    len(draft.left_open),
                ],
                "state": "flagged" if draft.unusable else "done",
            },
            _proposal_step("propose_reply", proposal, staff_labels),
        ]
    if draft.outcome == "needs_person":
        steps.append(
            {"task": "draft_reply", "result": draft.disposition, "state": "flagged"}
        )
    if finished is not None:
        steps.append(_reply_finished_step(finished, staff_labels))
    return steps


def _owner_reply_draft_steps(
    draft: OwnerReplyDraft,
    association_name: str,
    unit_label: str | None,
    proposal: Proposal | None,
    finished: OwnerEmailHandling | None,
    staff_labels: dict[UUID, str] | None = None,
) -> list[dict[str, Any]]:
    """The steps of one drafted reply, in their fixed order: what the row
    and its proposal show, and nothing about how the model got there.

    `read_documents` holds how many sections the request held and the
    name of the association they are of: the one the row names, whose
    sections were sent, or would have been. `read_account` holds the label
    of the home whose six figures were sent, which is a draft whose row
    names a home, and nothing where none was sent. The rest are those of
    `_reply_steps_from_the_draft`."""
    return [
        {
            "task": "read_documents",
            "result": [draft.sections_sent, association_name],
            "state": "done",
        },
        {"task": "read_account", "result": unit_label, "state": "done"},
        *_reply_steps_from_the_draft(draft, proposal, finished, staff_labels),
    ]


def _question_steps_from_the_reading(
    reading: AssistantReading,
    proposal: Proposal | None,
    standing: Standing,
    staff_labels: dict[UUID, str] | None = None,
) -> list[dict[str, Any]]:
    """The steps of a question the Homeowner assistant read from
    `find_answer` on, which need no row but the reading, its proposal and
    what stands beside its question.

    `find_answer` holds the disposition, a name the page words, how many
    sources were picked, which are those of the proposal or of the answer
    the reading names, and how many picks code left out. It is flagged
    where a person has the question or a pick was left out.
    `leave_to_person` stands where the reading holds a code, and holds the
    codes. Then the proposal's own step, and where an answer is posted, who
    posted it, the staff member's label or the agent's name, and on which
    day, in UTC.

    No step holds a quotation, a figure or a word of the question."""
    picked = 0
    if proposal is not None:
        picked = len(proposal.payload["picks"])
    elif reading.answer_id is not None and standing.answer is not None:
        picked = len(standing.answer.parts)
    steps: list[dict[str, Any]] = [
        {
            "task": "find_answer",
            "result": [reading.disposition, picked, len(reading.left_out)],
            "state": "flagged"
            if reading.outcome == "needs_person" or reading.left_out
            else "done",
        }
    ]
    if reading.codes:
        steps.append(
            {
                "task": "leave_to_person",
                "result": list(reading.codes),
                "state": "flagged",
            }
        )
    if proposal is not None:
        steps.append(_proposal_step("propose_answer", proposal, staff_labels))
    answer = standing.answer
    if answer is not None:
        # An answer an agent posted is the one its own reading names, so the
        # agent is the reading's, which the reading comes with.
        by = (
            reading.agent.name
            if answer.agent_id is not None
            else _staff_label(answer.staff_user_id, staff_labels) or "staff"
        )
        day = answer.created_at.astimezone(datetime.UTC).date()
        steps.append(
            {"task": "post_answer", "result": [by, day.isoformat()], "state": "done"}
        )
    return steps


def _architectural_steps_from_the_reading(
    reading: ArchitecturalReading,
    proposal: Proposal | None,
    staff_labels: dict[UUID, str] | None = None,
) -> list[dict[str, Any]]:
    """The steps of an owner's request the Architectural request agent read
    from `read_request` on, which need no row but the reading and its
    proposal.

    `read_request` holds the disposition, a name the page words, and then
    the parts that stood, in the order of the card; it is flagged where a
    person is needed. `leave_out` stands where code left a part out, and
    holds each one's name with the rule it broke after it, all in one list.
    `work_out_day` stands where the request was read, and holds the day, or
    the name of why there is none, and is then flagged. Then the proposal's
    own step.

    No step holds a quotation or a word of the request."""
    was_read = reading.outcome == "read"
    parts = [
        part
        for part, stood in (
            ("limit", reading.limit_source is not None),
            ("silence", reading.silence_source is not None),
            ("asked", bool(reading.asked)),
            ("given", reading.given_read),
            ("upkeep", reading.upkeep_source is not None),
        )
        if stood
    ]
    steps: list[dict[str, Any]] = [
        {
            "task": "read_request",
            "result": [reading.disposition, *parts],
            "state": "done" if was_read else "flagged",
        }
    ]
    if reading.dropped:
        steps.append(
            {
                "task": "leave_out",
                "result": [
                    name
                    for left_out in reading.dropped
                    for name in (left_out["part"], left_out["rule"])
                ],
                "state": "flagged",
            }
        )
    if was_read:
        steps.append(
            {
                "task": "work_out_day",
                "result": reading.no_day
                if reading.day is None
                else reading.day.isoformat(),
                "state": "flagged" if reading.day is None else "done",
            }
        )
    if proposal is not None:
        steps.append(_proposal_step("propose_day", proposal, staff_labels))
    return steps


def _sheet_steps_from_the_reading(
    reading: SheetReading,
    found: Sequence[Proposal],
    staff_labels: dict[UUID, str] | None = None,
) -> list[dict[str, Any]]:
    """The steps of an association's documents the Onboarding agent read from
    `find_rules` on, which need no row but the reading and its proposals.
    `found` holds the proposals, in the order of the sheet's groups.

    `find_rules` holds the disposition, a name the page words, and, where the
    documents were read, how many of the sheet's rules were found and how
    many a person is needed for by this reading alone; it is flagged where
    the documents were not read. `drop_entries` stands where code dropped an
    entry, and holds how many. Then one step for each group the reading
    proposed, which holds the group's key and, once a person decided it, who
    and on which day.

    No step holds a value or a sentence."""
    was_read = reading.outcome == "read"
    result: list[str | int] = [reading.disposition]
    if was_read:
        answers = from_stored(
            {
                "stood": reading.stood,
                "dropped": reading.dropped,
                "other": reading.other,
            }
        ).answers
        of_the_sheet = [one for one in answers if one.rule in SHEET_RULE_NAMES]
        certain = sum(one.state in (FOUND, NO_RULE_SET) for one in of_the_sheet)
        result += [certain, len(of_the_sheet) - certain]
    steps: list[dict[str, Any]] = [
        {
            "task": "find_rules",
            "result": result,
            "state": "done" if was_read else "flagged",
        }
    ]
    if reading.dropped:
        steps.append(
            {
                "task": "drop_entries",
                "result": len(reading.dropped),
                "state": "flagged",
            }
        )
    group_of = {proposal_id: group for group, proposal_id in reading.proposals.items()}
    for proposal in found:
        step = _proposal_step("propose_rules", proposal, staff_labels)
        group: str = group_of[str(proposal.id)]
        decided = step["result"]
        steps.append(
            {**step, "result": group if decided is None else [group, *decided]}
        )
    return steps


def run_detail(
    row: _RunRow,
    proposal: Proposal | None,
    sheet: QuestionnaireAnswerSheet | None,
    staff_labels: dict[UUID, str],
    handled: EmailHandling | None = None,
    found: Sequence[Proposal] = (),
    finished: OwnerEmailHandling | None = None,
    standing: Standing | None = None,
    covered: bool = False,
) -> dict[str, Any] | None:
    """The detail of a run in the list: the last of its steps that holds
    a result, as the run's own reading sends that step, or None for a run
    none of whose steps holds one. It is worked out from rows the list has
    read, and reads none: the steps are those the functions above give,
    handed the proposal, the answer sheet, the staff members' labels, for a
    coding what a person did with its email and whether its answer is
    hidden, for a photograph's reading
    the proposals it names, in the order of the kinds, for a drafted
    reply what a person did with its owner's email, and for a question the
    Homeowner assistant read what stands beside the question.

    Of a coding the three steps between the email and the invoice are left
    out: they hold names the list does not read, and each stands before
    `read_invoice`, which holds a result whenever they are there, so none
    of them is ever the last that holds one. Of a drafted reply the two
    steps before `draft_reply` are left out for the same reason: that step
    is always there and always holds a result. So is `read_documents` of a
    question, before `find_answer`, of an owner's request, before
    `read_request`, and of an association's documents, before
    `find_rules`."""
    if isinstance(row, InvoiceCoding):
        steps = [
            _read_email_step(row.email),
            *_coding_steps_from_the_invoice(
                row, proposal, staff_labels, handled, covered
            ),
        ]
    elif isinstance(row, QuestionnaireDraft):
        steps = _questionnaire_draft_steps(row, proposal, sheet, staff_labels)
    elif isinstance(row, PhotographReading):
        steps = _photograph_reading_steps(row, found, staff_labels)
    elif isinstance(row, OwnerReplyDraft):
        steps = _reply_steps_from_the_draft(row, proposal, finished, staff_labels)
    elif isinstance(row, AssistantReading):
        steps = _question_steps_from_the_reading(
            row, proposal, standing or Standing(reading=row), staff_labels
        )
    elif isinstance(row, ArchitecturalReading):
        steps = _architectural_steps_from_the_reading(row, proposal, staff_labels)
    elif isinstance(row, SheetReading):
        steps = _sheet_steps_from_the_reading(row, found, staff_labels)
    else:
        steps = _board_report_draft_steps(row, proposal, staff_labels)
    return next((step for step in reversed(steps) if step["result"] is not None), None)


def _trail(
    keys: Sequence[str],
    proposal_id: UUID | None,
    proposal_ids: Sequence[UUID] = (),
) -> list[dict[str, Any]]:
    """Every audit entry of one run, oldest first, each once: the calls
    the runner made for it, found by the idempotency keys it gives them,
    each matched whole and never by its beginning; and every entry that
    names the run's proposal, or, for a run that names several, one of
    `proposal_ids`."""
    of_run = Q(idempotency_key__in=list(keys))
    if proposal_id is not None:
        of_run |= Q(proposal_id=proposal_id)
    if proposal_ids:
        of_run |= Q(proposal_id__in=list(proposal_ids))
    entries = list(AuditEntry.objects.filter(of_run).order_by("occurred_at", "id"))
    labels = actor_labels(entries)
    return [
        {
            "occurred_at": iso_utc(entry.occurred_at),
            "actor_label": labels[entry.id],
            "command_name": entry.command_name,
            "outcome": entry.outcome,
        }
        for entry in entries
    ]


def _proposal_of(row: _OneProposalRow) -> Proposal | None:
    """The proposal a run's row names, or None when it names none."""
    return None if row.proposal_id is None else Proposal.objects.get(pk=row.proposal_id)


def _coding_run(coding: InvoiceCoding) -> dict[str, Any]:
    """One coding as a run. Its runner's two keys are those of
    `agents/invoice.py`."""
    email = InboundEmail.objects.get(pk=coding.email_id)
    proposal = _proposal_of(coding)
    # What a person did with the email, where a person finished it.
    handled = EmailHandling.objects.filter(email_id=coding.email_id).first()
    return {
        "id": _run_id("invoice_coding", coding.id),
        "kind": "invoice_coding",
        "agent": Agent.objects.values("id", "name").get(pk=coding.agent_id),
        "outcome": email_status(
            None if handled is None else handled.kind,
            coding.outcome,
            None if proposal is None else proposal.status,
        ),
        "trigger": {
            "kind": "invoice_email",
            "from_address": email.from_address,
            "subject": email.subject or None,
            "received_date": email.received_date,
        },
        "model": coding.model,
        "prompt_version": coding.prompt_version,
        "started_at": iso_utc(coding.created_at),
        "steps": _invoice_coding_steps(
            coding,
            email,
            proposal,
            handled,
            coding.email_id in checks.covered_emails([coding.email_id]),
        ),
        "trail": _trail(
            [
                f"invoice-agent:log:{coding.email_id}",
                f"invoice-agent:{coding.email_id}",
            ],
            coding.proposal_id,
        ),
    }


def _questionnaire_run(draft: QuestionnaireDraft) -> dict[str, Any]:
    """One questionnaire's draft as a run. Its runner's two keys are those
    of `agents/questionnaire.py`."""
    questionnaire = draft.questionnaire
    proposal = _proposal_of(draft)
    sheet = QuestionnaireAnswerSheet.objects.filter(
        questionnaire_id=questionnaire.id
    ).first()
    return {
        "id": _run_id("questionnaire_draft", draft.id),
        "kind": "questionnaire_draft",
        "agent": Agent.objects.values("id", "name").get(pk=draft.agent_id),
        "outcome": questionnaire_status(
            sheet is not None,
            draft.outcome,
            None if proposal is None else proposal.status,
        ),
        "trigger": {
            "kind": "lender_questionnaire",
            "lender_name": questionnaire.lender_name,
            "received_date": questionnaire.received_date,
            "association": Association.objects.values("id", "name").get(
                pk=questionnaire.association_id
            ),
            "unit": Unit.objects.values("id", "label").get(pk=questionnaire.unit_id),
        },
        "model": draft.model,
        "prompt_version": draft.prompt_version,
        "started_at": iso_utc(draft.created_at),
        "steps": _questionnaire_draft_steps(draft, proposal, sheet),
        "trail": _trail(
            [
                f"lender-agent:log:{questionnaire.id}",
                f"lender-agent:{questionnaire.id}",
            ],
            draft.proposal_id,
        ),
    }


def _board_report_run(draft: BoardReportDraft) -> dict[str, Any]:
    """One drafted report as a run. Its runner's two keys are those of
    `agents/report.py`.

    The row keeps no agent. The run's is the agent of the draft's
    proposal; for a month with no proposal, the company's agent of the
    runner's own name, which is how the runner finds the agent it drafts
    as; and none where the company has none. This reads: the runner's own
    lookup creates the agent it does not find, and is not called."""
    month = month_label(draft.period)
    proposal = _proposal_of(draft)
    agents = Agent.objects.values("id", "name")
    return {
        "id": _run_id("board_report_draft", draft.id),
        "kind": "board_report_draft",
        "agent": agents.filter(name=REPORT_AGENT_NAME).first()
        if proposal is None
        else agents.get(pk=proposal.proposed_by_agent_id),
        "outcome": report_run_outcome(
            draft.outcome, None if proposal is None else proposal.status
        ),
        "trigger": {
            "kind": "closed_month",
            "association": Association.objects.values("id", "name").get(
                pk=draft.association_id
            ),
            "period": month,
        },
        "model": draft.model,
        "prompt_version": draft.prompt_version,
        "started_at": iso_utc(draft.created_at),
        "steps": _board_report_draft_steps(draft, proposal),
        "trail": _trail(
            [
                f"report-agent:log:{draft.association_id}:{month}",
                f"report-agent:{draft.association_id}:{month}",
            ],
            draft.proposal_id,
        ),
    }


def _photograph_reading_run(reading: PhotographReading) -> dict[str, Any]:
    """One photograph's reading as a run. Its runner's keys are those of
    `agents/inspection.py`: the one it logs the reading under, and the one
    it proposes a finding of each kind under, whether it proposed one of
    that kind or not. Its trail holds every entry that names one of the
    proposals the reading names as well: a reading names several. The
    reading comes with its photograph, its round and its home."""
    photograph = reading.photograph
    ids = _findings_proposed([reading.id]).get(reading.id, [])
    proposals = Proposal.objects.in_bulk(ids)
    found = [proposals[proposal_id] for proposal_id in ids]
    return {
        "id": _run_id("photograph_reading", reading.id),
        "kind": "photograph_reading",
        "agent": Agent.objects.values("id", "name").get(pk=reading.agent_id),
        # Its photograph's state, and no rule of its own.
        "outcome": reading_run_outcomes([reading])[reading.id],
        "trigger": {
            "kind": "inspection_photograph",
            "association": Association.objects.values("id", "name").get(
                pk=photograph.round.association_id
            ),
            "unit": {"id": photograph.unit.id, "label": photograph.unit.label},
            "walked_on": photograph.round.walked_on,
            "round_id": photograph.round_id,
            "photograph_id": photograph.id,
        },
        "model": reading.model,
        "prompt_version": reading.prompt_version,
        "started_at": iso_utc(reading.created_at),
        "steps": _photograph_reading_steps(reading, found),
        "trail": _trail(
            [
                f"inspection-agent:log:{photograph.id}",
                *(f"inspection-agent:{photograph.id}:{kind}" for kind in RULE_KINDS),
            ],
            None,
            ids,
        ),
    }


def _owner_reply_run(draft: OwnerReplyDraft) -> dict[str, Any]:
    """One drafted reply to an owner's email as a run. Its runner's two
    keys are those of `agents/owner_reply.py`. Its outcome is its email's
    status, by the one rule of `correspondence/status.py`, from what a
    person did with the email, the draft's outcome and its proposal's
    status. The draft comes with its email, of which the subject and the
    received day are read and nothing else."""
    email = draft.email
    proposal = _proposal_of(draft)
    # What a person did with the email, where a person finished it.
    finished = OwnerEmailHandling.objects.filter(email_id=draft.email_id).first()
    association = Association.objects.values("id", "name").get(pk=draft.association_id)
    unit_label: str | None = None
    if draft.unit_id is not None:
        unit_label = Unit.objects.values_list("label", flat=True).get(pk=draft.unit_id)
    return {
        "id": _run_id("owner_reply_draft", draft.id),
        "kind": "owner_reply_draft",
        "agent": Agent.objects.values("id", "name").get(pk=draft.agent_id),
        "outcome": owner_email_status(
            None if finished is None else finished.kind,
            draft.outcome,
            None if proposal is None else proposal.status,
        ),
        "trigger": {
            "kind": "owner_email",
            "email_id": email.id,
            "subject": email.subject or None,
            "received_date": email.received_date,
            "association": association,
        },
        "model": draft.model,
        "prompt_version": draft.prompt_version,
        "started_at": iso_utc(draft.created_at),
        "steps": _owner_reply_draft_steps(
            draft, association["name"], unit_label, proposal, finished
        ),
        "trail": _trail(
            [
                f"owner-reply-agent:log:{draft.email_id}",
                f"owner-reply-agent:{draft.email_id}",
            ],
            draft.proposal_id,
        ),
    }


def _question_run(reading: AssistantReading) -> dict[str, Any]:
    """One question the Homeowner assistant read as a run. Its runner's two
    keys are those of `assistant/asking.py`, for the reading, and of
    `agents/homeowner_assistant.py`, for the answer it proposed or posted.
    Its outcome is its question's status, by the one rule of
    `assistant/status.py`. The reading comes with its question, of which
    the home and the day are read and nothing of its text."""
    question = reading.question
    proposal = _proposal_of(reading)
    standing = standings_of([question.id])[question.id]
    association = Association.objects.values("id", "name").get(
        pk=question.association_id
    )
    return {
        "id": _run_id("assistant_reading", reading.id),
        "kind": "assistant_reading",
        "agent": Agent.objects.values("id", "name").get(pk=reading.agent_id),
        "outcome": owner_question_status(standing),
        "trigger": {
            "kind": "owner_question",
            "question_id": question.id,
            "association": association,
            "unit": {"id": question.unit_id, "label": question.unit.label},
            "asked_on": question.asked_on,
        },
        "model": reading.model,
        "prompt_version": reading.prompt_version,
        "started_at": iso_utc(reading.created_at),
        "steps": [
            # How many sections the request held, 0 where none was sent, and
            # the association they are of.
            {
                "task": "read_documents",
                "result": [reading.sections_sent, association["name"]],
                "state": "done",
            },
            *_question_steps_from_the_reading(reading, proposal, standing),
        ],
        "trail": _trail(
            [
                f"assistant-reading:{question.id}",
                f"homeowner-assistant:{question.id}",
            ],
            reading.proposal_id,
        ),
    }


def _architectural_run(reading: ArchitecturalReading) -> dict[str, Any]:
    """One owner's request the Architectural request agent read as a run.
    Its runner's two keys are those of `architectural/reading_log.py`, for
    the reading, and of `agents/architectural_request.py`, for the day it
    proposed. The reading comes with its request, of which the home and the
    day are read and nothing of its text."""
    asked = reading.request
    proposal = _proposal_of(reading)
    association = Association.objects.values("id", "name").get(
        pk=reading.association_id
    )
    return {
        "id": _run_id("architectural_reading", reading.id),
        "kind": "architectural_reading",
        "agent": Agent.objects.values("id", "name").get(pk=reading.agent_id),
        "outcome": architectural_run_outcome(
            reading.outcome, None if proposal is None else proposal.status
        ),
        "trigger": {
            "kind": "architectural_request",
            "request_id": asked.id,
            "association": association,
            "unit": {"id": asked.unit_id, "label": asked.unit.label},
            "sent_on": asked.sent_on,
        },
        "model": reading.model,
        "prompt_version": reading.prompt_version,
        "started_at": iso_utc(reading.created_at),
        "steps": [
            # How many sections the request held, 0 where none was sent, and
            # the association they are of.
            {
                "task": "read_documents",
                "result": [reading.sections_sent, association["name"]],
                "state": "done",
            },
            *_architectural_steps_from_the_reading(reading, proposal),
        ],
        "trail": _trail(
            [f"architectural-reading:{asked.id}", f"architectural-day:{asked.id}"],
            reading.proposal_id,
        ),
    }


def _sheet_run(reading: SheetReading) -> dict[str, Any]:
    """One association's documents the Onboarding agent read as a run. Its
    runner's keys are those of `onboarding/reading_log.py`, for the reading,
    and of `agents/onboarding.py`, for each group of rules, whether it
    proposed that group or not. Its trail holds every entry that names one of
    the proposals the reading names as well."""
    asked = reading.request
    ids = _groups_proposed(reading)
    proposals = Proposal.objects.in_bulk(ids)
    found = [proposals[proposal_id] for proposal_id in ids]
    association = Association.objects.values("id", "name").get(
        pk=reading.association_id
    )
    return {
        "id": _run_id("sheet_reading", reading.id),
        "kind": "sheet_reading",
        "agent": Agent.objects.values("id", "name").get(pk=reading.agent_id),
        "outcome": sheet_run_outcome(
            reading.outcome, [proposal.status for proposal in found]
        ),
        "trigger": {
            "kind": "rule_sheet",
            "association": association,
            "documents": len(asked.document_ids),
            "asked_on": asked.created_at.astimezone(datetime.UTC).date(),
        },
        "model": reading.model,
        "prompt_version": reading.prompt_version,
        "started_at": iso_utc(reading.created_at),
        "steps": [
            # How many documents there were, and the association they are of.
            {
                "task": "read_documents",
                "result": [len(asked.document_ids), association["name"]],
                "state": "done",
            },
            *_sheet_steps_from_the_reading(reading, found),
        ],
        "trail": _trail(
            [
                f"sheet-reading:{asked.id}",
                *(group_key(asked.id, group.name) for group in GROUPS),
            ],
            None,
            ids,
        ),
    }


@router.get(
    "/agent-runs/{run_id}",
    auth=StaffSessionAuth(),
    response={200: AgentRunDetailOut, 404: DetailOut},
)
def get_agent_run(request: StaffRequest, run_id: str) -> Status[dict[str, Any]]:
    """One run, with its steps and its trail. An id of another shape, the
    id of a row of another kind's table, a run of another company and an
    id that is no run's all answer 404."""
    named = _row_of_run(run_id)
    if named is None:
        return Status(404, _NOT_FOUND)
    # A kind is read from its own table and no other. Another company's
    # row is outside the fence, and is not found.
    kind, row_id = named
    run: dict[str, Any] | None = None
    if kind == "invoice_coding":
        coding = InvoiceCoding.objects.filter(pk=row_id).first()
        run = None if coding is None else _coding_run(coding)
    elif kind == "questionnaire_draft":
        answers = (
            QuestionnaireDraft.objects.filter(pk=row_id)
            .select_related("questionnaire", "as_of_period")
            .first()
        )
        run = None if answers is None else _questionnaire_run(answers)
    elif kind == "photograph_reading":
        # A reading that found nothing is no run, and neither is the
        # reading of a photograph that was withdrawn: neither is found.
        reading = _reading_runs().filter(pk=row_id).first()
        run = None if reading is None else _photograph_reading_run(reading)
    elif kind == "owner_reply_draft":
        reply = _reply_runs().filter(pk=row_id).first()
        run = None if reply is None else _owner_reply_run(reply)
    elif kind == "assistant_reading":
        read = _question_runs().filter(pk=row_id).first()
        run = None if read is None else _question_run(read)
    elif kind == "architectural_reading":
        change = _architectural_runs().filter(pk=row_id).first()
        run = None if change is None else _architectural_run(change)
    elif kind == "sheet_reading":
        sheet = _sheet_runs().filter(pk=row_id).first()
        run = None if sheet is None else _sheet_run(sheet)
    else:
        report = (
            BoardReportDraft.objects.filter(pk=row_id).select_related("period").first()
        )
        run = None if report is None else _board_report_run(report)
    if run is None:
        return Status(404, _NOT_FOUND)
    return Status(200, run)


# --- Each agent's record --------------------------------------------------------------

# What became of each agent's proposals in the company
# (docs/specs/n1-names-and-records.md, part 10). A record counts decisions
# people made, from the rows the agent's own table holds, from the
# proposals those rows name and, for the invoice agent, from what a person
# did with an email the agent stopped on. It reads no audit entry, no time
# and no clock. It says nothing of what a model read or did, nothing of
# whether a decision was right, and holds no figure of an eval. A proposal
# that no row of the agents' tables names is in no record: a proposal of a
# finding or of a closing that another agent made is in none.

RecordKind = Literal[
    "invoice_coding",
    "questionnaire_draft",
    "board_report_draft",
    "close_preparation",
    "photograph_reading",
    "owner_reply_draft",
    "assistant_reading",
    "architectural_reading",
    "sheet_reading",
]

# The name each runner gives its agent, by the kind of its record: a record
# is named before its agent has run in the company.
RECORD_AGENT_NAMES = {
    "invoice_coding": INVOICE_AGENT_NAME,
    "questionnaire_draft": LENDER_AGENT_NAME,
    "board_report_draft": REPORT_AGENT_NAME,
    "close_preparation": CLOSE_AGENT_NAME,
    "photograph_reading": INSPECTION_AGENT_NAME,
    "owner_reply_draft": OWNER_REPLY_AGENT_NAME,
    "assistant_reading": HOMEOWNER_AGENT_NAME,
    "architectural_reading": ARCHITECTURAL_AGENT_NAME,
    "sheet_reading": ONBOARDING_AGENT_NAME,
}

# The proposals that the steps of the close agent's preparations name, by
# their status, read from the steps' list inside the one statement: a step
# names its proposal in that list and by no key of the database. It runs
# inside the company's fence, as every statement of a reading does, and
# filters by nothing of its own.
_CLOSE_STEPS_SQL = """
SELECT proposal.status, count(*)
  FROM close_preparation AS preparation
 CROSS JOIN LATERAL jsonb_array_elements(preparation.steps) AS step (named)
  JOIN proposal ON proposal.id = (step.named ->> 'proposal_id')::uuid
 GROUP BY proposal.status
"""

# The proposals the Onboarding agent's readings name, by their status, read
# from each row's own object inside the one statement, as the close agent's
# are: a reading names one for each group.
_SHEET_GROUPS_SQL = """
SELECT proposal.status, count(*)
  FROM sheet_reading AS reading
 CROSS JOIN LATERAL jsonb_each_text(reading.proposals) AS named (grouping, id)
  JOIN proposal ON proposal.id = named.id::uuid
 GROUP BY proposal.status
"""


class AgentRecordOut(Schema):
    """What became of one agent's proposals. A proposal is counted once,
    under the first of `waiting`, `as_proposed`, `changed` and `rejected`
    that applies. A count the stored rows cannot tell apart is null."""

    kind: RecordKind
    # The runner's own name for its agent.
    name: str
    # Proposals whose status is `pending`: they wait for a person.
    waiting: int
    # Proposals a person carried out as they stood: approved ones, and for
    # the lender questionnaire agent a rejected one whose questionnaire was
    # finalized with the draft's own answers.
    as_proposed: int
    # Proposals a person carried out after a change. A whole number for
    # the lender questionnaire agent, whose draft and whose answer sheet
    # are both stored, for the invoice agent, for which it counts a
    # rejected proposal whose email a person then recorded the bill of by
    # hand, and for the Owner reply agent, for which it counts
    # a rejected proposal whose email a person replied to: the record does
    # not compare a reply with its draft. Null for the other six, whose
    # record cannot tell a change from a rejection, or has no way to
    # change one.
    changed: int | None
    # Proposals a person rejected, and not counted under the two above.
    rejected: int
    # Rows of the agent's own table whose outcome is `needs_person`: the
    # times the agent stopped and a person was needed. Such a row has no
    # proposal, but for a reading of the Inspection agent that was blocked
    # after it had proposed a finding.
    needs_person: int
    # For the invoice agent, of the codings that need a person: those
    # whose email a person then recorded the bill of by hand, and those
    # whose email a person then set aside. For the Owner reply agent, of
    # the drafts that needed a person: those whose email a person then
    # replied to, and those whose email a person then set aside. Null for
    # the other seven.
    then_by_hand: int | None
    then_set_aside: int | None
    # For the Inspection agent alone, and null for the other eight, but for
    # `read` (docs/specs/m4-7-2-photograph-reading.md). The photographs it read,
    # one reading each, a withdrawn photograph's among them: the card
    # counts what the agent did. And of them, those on which it found
    # nothing. Its `needs_person` counts the readings it handed to a
    # person, and its `waiting`, `as_proposed` and `rejected` the findings
    # its runner proposed.
    # `read` is the Architectural request agent's as well
    # (docs/specs/m4-8-architectural-request-agent.md): the owners' requests
    # it read, which are none of those its `needs_person` counts. And it is
    # the Onboarding agent's (docs/specs/m5-1-association-onboarding.md): the
    # requests to read an association's documents that it read.
    read: int | None
    nothing_found: int | None
    # The closings its runner proposed, by what became of each: those that
    # wait, those a person approved and those a person rejected.
    closings_waiting: int | None
    closings_as_proposed: int | None
    closings_rejected: int | None
    # For the Homeowner assistant alone, and null for the other eight
    # (docs/specs/m4-3-homeowner-assistant.md): the answers it posted with
    # no person between, and the questions it read whose owner asked for a
    # person after the answer. Such a question is counted under what became
    # of its answer as well.
    posted_alone: int | None
    person_asked: int | None


class AgentRecordsOut(Schema):
    # One item for each kind of RECORD_KINDS, in that order.
    items: list[AgentRecordOut]


def answers_changed(
    drafted: list[dict[str, Any]], finalized: list[dict[str, Any]]
) -> bool:
    """Whether what a person finalized for a questionnaire is not what the
    agent drafted for it: for at least one question the label, the
    sentence or the value is not the draft's, or one of the two holds a
    question the other lacks. That is the rule by which the
    questionnaire's own page calls an answer changed. The sources are not
    compared: an answer sheet stores a figure's text with it, so they
    differ in form by design. It reads the two lists and nothing else, and
    no text of an answer leaves it."""

    def told(answers: list[dict[str, Any]]) -> dict[Any, tuple[Any, Any, Any]]:
        return {
            answer["question"]: (answer["label"], answer["answer"], answer["value"])
            for answer in answers
        }

    return told(drafted) != told(finalized)


def _proposals_and_stops(
    rows: QuerySet[QuestionnaireDraft] | QuerySet[BoardReportDraft],
) -> tuple[Counter[str], int]:
    """The rows of one agent's table as a record counts them, with one
    statement: the proposals they name, by status, and how many of the
    rows need a person."""
    proposals: Counter[str] = Counter()
    needs_person = 0
    for outcome, status, count in (
        rows.order_by()
        .values_list("outcome", "proposal__status")
        .annotate(count=Count("id"))
    ):
        if status is not None:
            proposals[status] += count
        if outcome == "needs_person":
            needs_person += count
    return proposals, needs_person


def _record(
    proposals: Counter[str],
    needs_person: int,
    *,
    changed: int | None = None,
    as_drafted: int = 0,
    then_by_hand: int | None = None,
    then_set_aside: int | None = None,
) -> dict[str, int | None]:
    """The counts of one record, from its proposals by status. A proposal
    is counted once: a rejected one that was carried out after a change,
    or carried out with the draft's own answers, is not counted as
    rejected as well."""
    return {
        "waiting": proposals["pending"],
        "as_proposed": proposals["approved"] + as_drafted,
        "changed": changed,
        "rejected": proposals["rejected"] - (changed or 0) - as_drafted,
        "needs_person": needs_person,
        "then_by_hand": then_by_hand,
        "then_set_aside": then_set_aside,
        # The five of the Inspection agent's card: null for every other, but
        # for `read`, which the Architectural request agent and the
        # Onboarding agent have too.
        "read": None,
        "nothing_found": None,
        "closings_waiting": None,
        "closings_as_proposed": None,
        "closings_rejected": None,
        # The two of the Homeowner assistant's.
        "posted_alone": None,
        "person_asked": None,
    }


def _coding_record() -> dict[str, int | None]:
    """The invoice agent's record, with one statement: the codings by
    their outcome, by the status of their proposal and by the kind of
    their email's handling. A rejected proposal whose email a person then
    recorded the bill of by hand was carried out after a change, and is
    counted under `changed` alone. Any other coding that was proposed is
    counted by its proposal, whatever a person did with its email beside;
    the two last counts are of the codings that need a person, by
    what a person then did with the email. No reason of a setting aside,
    no bill and no person is read."""
    proposals: Counter[str] = Counter()
    stopped: Counter[str | None] = Counter()
    changed = 0
    for outcome, status, handled, count in (
        InvoiceCoding.objects.order_by()
        .values_list("outcome", "proposal__status", "email__emailhandling__kind")
        .annotate(count=Count("id"))
    ):
        if status is not None:
            proposals[status] += count
            if status == "rejected" and handled == "recorded_by_hand":
                changed += count
        if outcome == "needs_person":
            stopped[handled] += count
    return _record(
        proposals,
        sum(stopped.values()),
        changed=changed,
        then_by_hand=stopped["recorded_by_hand"],
        then_set_aside=stopped["set_aside"],
    )


def _questionnaire_record() -> dict[str, int | None]:
    """The lender questionnaire agent's record, with two statements: the
    drafts by their outcome and by the status of their proposal; and the
    drafted and the finalized answers of the drafts whose proposal is
    rejected and whose questionnaire has an answer sheet. A questionnaire
    has one draft and at most one sheet, so what was drafted and what was
    finalized are both stored: a rejected proposal with no sheet is
    rejected, one with a sheet that is not the draft's was carried out
    after a change, and one with a sheet whose every answer is the draft's
    was carried out as proposed. An approved proposal is carried out as
    proposed with no comparison, and a pending one waits, also where a
    sheet stands beside it. The second statement is sent whatever the
    first found, so that the reading sends one number of statements."""
    proposals, needs_person = _proposals_and_stops(QuestionnaireDraft.objects.all())
    changed = as_drafted = 0
    for drafted, finalized in QuestionnaireDraft.objects.filter(
        proposal__status="rejected",
        questionnaire__questionnaireanswersheet__isnull=False,
    ).values_list(
        "proposal__payload__answers",
        "questionnaire__questionnaireanswersheet__answers",
    ):
        if answers_changed(drafted, finalized):
            changed += 1
        else:
            as_drafted += 1
    return _record(proposals, needs_person, changed=changed, as_drafted=as_drafted)


def _report_record() -> dict[str, int | None]:
    """The board report agent's record, with one statement. A manager who
    changes the report makes the packet with a call of their own and
    rejects the proposal, and a packet names its month and no draft: the
    record holds a rejected proposal either way, so `changed` is null and
    `rejected` holds both."""
    return _record(*_proposals_and_stops(BoardReportDraft.objects.all()))


def _close_record() -> dict[str, int | None]:
    """The close agent's record, with two statements: the proposals the
    steps of its preparations name, by status, and the preparations that
    need a person. A step is approved as it stands or rejected and nothing
    changes one, so `changed` is null. The first three counts are of
    steps, and the last of months."""
    with connection.cursor() as cursor:
        cursor.execute(_CLOSE_STEPS_SQL)
        proposals = Counter(
            {str(status): int(count) for status, count in cursor.fetchall()}
        )
    return _record(
        proposals, ClosePreparation.objects.filter(outcome="needs_person").count()
    )


def _by_status(rows: QuerySet[Any]) -> Counter[str]:
    """The proposals some rows name, by status, with one statement. Each
    row names one proposal, and a proposal is named by one row."""
    return Counter(
        {
            str(status): int(count)
            for status, count in rows.order_by()
            .values_list("proposal__status")
            .annotate(count=Count("id"))
        }
    )


def _inspection_record() -> dict[str, int | None]:
    """The Inspection agent's record, with three statements: its readings
    by their outcome; the proposals of a finding its readings name, by
    status; and the proposals of a closing its runner logged, by status. A
    person approves a proposed finding or a proposed closing as it stands
    or rejects it and nothing changes one, so `changed` is null.

    The first three counts and `rejected` are of findings and the last
    three of closings; `read`, `nothing_found` and `needs_person` are of
    photographs, one reading each. A reading is counted whatever became of
    its photograph since, a withdrawn one's too: the card counts what the
    agent did. A proposal another agent made is named by no row of the
    runner's two tables, and is in no count."""
    readings = Counter(
        {
            str(outcome): int(count)
            for outcome, count in PhotographReading.objects.order_by()
            .values_list("outcome")
            .annotate(count=Count("id"))
        }
    )
    closings = _by_status(ViolationClosingProposal.objects.all())
    return {
        **_record(
            _by_status(PhotographReadingProposal.objects.all()),
            readings[NEEDS_PERSON],
        ),
        "read": sum(readings.values()),
        "nothing_found": readings[NOTHING_FOUND],
        "closings_waiting": closings["pending"],
        "closings_as_proposed": closings["approved"],
        "closings_rejected": closings["rejected"],
    }


def _owner_reply_record() -> dict[str, int | None]:
    """The Owner reply agent's record, with one statement: its drafts by
    their outcome, by the status of their proposal and by the kind of
    their email's handling (docs/specs/m4-2-2-owner-reply-agent.md, "The
    Agents page").

    A proposal that is pending waits, and one a person approved was
    carried out as proposed. A rejected proposal whose email a person
    replied to is counted as carried out after a change, and one whose
    email holds no reply as rejected: an email holds a reply exactly
    where its handling's kind is `replied`, since the two rows are written
    together and the database holds that a handling names a reply exactly
    when its kind is that. The record does not compare a reply with its
    draft: a reply a person wrote after the draft was rejected, and one
    finalized on a later day with the figures read again, are both
    counted as a change.

    The two last counts are of the drafts that needed a person, by what a
    person then did with the email: replied to it, or set it aside. No
    reason, no note, no letter and no person is read, and nothing of an
    email but its id."""
    proposals: Counter[str] = Counter()
    stopped: Counter[str | None] = Counter()
    changed = 0
    for outcome, status, handled, count in (
        OwnerReplyDraft.objects.order_by()
        .values_list("outcome", "proposal__status", "email__owneremailhandling__kind")
        .annotate(count=Count("id"))
    ):
        if status is not None:
            proposals[status] += count
            if status == "rejected" and handled == "replied":
                changed += count
        if outcome == "needs_person":
            stopped[handled] += count
    return _record(
        proposals,
        sum(stopped.values()),
        changed=changed,
        then_by_hand=stopped["replied"],
        then_set_aside=stopped["set_aside"],
    )


def _assistant_record() -> dict[str, int | None]:
    """The Homeowner assistant's record, with one statement: its readings
    by their outcome and by the status of their proposal, and how many of
    them are of a question whose owner then asked for a person
    (docs/specs/m4-3-homeowner-assistant.md, "The Agents page").

    A proposal that is pending waits, one a person approved was carried out
    as proposed, and every other was rejected: also one a person posted
    with the figures of now, or replied past, by a call of their own.
    `needs_person` counts the readings that led to no answer. A question
    has at most one such press of its owner's, so the join adds no row.
    Nothing of a question or of an answer is read."""
    proposals: Counter[str] = Counter()
    outcomes: Counter[str] = Counter()
    person_asked = 0
    for outcome, status, count, asked in (
        AssistantReading.objects.order_by()
        .values_list("outcome", "proposal__status")
        .annotate(count=Count("id"), asked=Count("question__personasked"))
    ):
        outcomes[outcome] += count
        person_asked += asked
        if status is not None:
            proposals[status] += count
    return {
        **_record(proposals, outcomes["needs_person"]),
        "posted_alone": outcomes["answered"],
        "person_asked": person_asked,
    }


def _architectural_record() -> dict[str, int | None]:
    """The Architectural request agent's record, with one statement: its
    readings by their outcome and by the status of their proposal
    (docs/specs/m4-8-architectural-request-agent.md, "The table, the command
    and the readings").

    A proposed day that is pending waits, one a person approved was recorded
    as proposed, and every other was rejected: also one whose request got
    another day from a person or was decided first. `read` counts the
    requests it read, whether or not a day was proposed, and `needs_person`
    those that were not read. Nothing of a request or of a quotation is
    read."""
    proposals: Counter[str] = Counter()
    outcomes: Counter[str] = Counter()
    for outcome, status, count in (
        ArchitecturalReading.objects.order_by()
        .values_list("outcome", "proposal__status")
        .annotate(count=Count("id"))
    ):
        outcomes[outcome] += count
        if status is not None:
            proposals[status] += count
    return {
        **_record(proposals, outcomes["needs_person"]),
        "read": outcomes["read"],
    }


def _sheet_record() -> dict[str, int | None]:
    """The Onboarding agent's record, with two statements: the groups of
    rules its readings proposed, by the status of each proposal, and its
    readings by their outcome (docs/specs/m5-1-association-onboarding.md).

    A group that is pending waits, one a person approved was recorded as
    proposed, and every other was rejected: also one a person recorded with a
    value changed, since the page then rejects the proposal. The first three
    counts are of groups, and `read` and `needs_person` of requests. No value
    and no sentence is read."""
    with connection.cursor() as cursor:
        cursor.execute(_SHEET_GROUPS_SQL)
        proposals = Counter(
            {str(status): int(count) for status, count in cursor.fetchall()}
        )
    outcomes = Counter(
        dict(
            SheetReading.objects.order_by()
            .values_list("outcome")
            .annotate(count=Count("id"))
        )
    )
    return {
        **_record(proposals, outcomes["needs_person"]),
        "read": outcomes["read"],
    }


def agent_records() -> list[dict[str, Any]]:
    """What became of each agent's proposals in the company: for each kind
    of RECORD_KINDS, in that order, the name its runner gives its agent
    and its counts. It is the one rule of an agent's record, and it is
    counted from the stored rows and from nothing else: at most fourteen
    statements name a table of an agent or `proposal`, whatever the
    associations and the rows. Six are the first four agents', three the
    Inspection agent's, one the Owner reply agent's, one the Homeowner
    assistant's, one the Architectural request agent's and two the
    Onboarding agent's."""
    counts = {
        "invoice_coding": _coding_record,
        "questionnaire_draft": _questionnaire_record,
        "board_report_draft": _report_record,
        "close_preparation": _close_record,
        "photograph_reading": _inspection_record,
        "owner_reply_draft": _owner_reply_record,
        "assistant_reading": _assistant_record,
        "architectural_reading": _architectural_record,
        "sheet_reading": _sheet_record,
    }
    return [
        {"kind": kind, "name": RECORD_AGENT_NAMES[kind], **counts[kind]()}
        for kind in RECORD_KINDS
    ]


@router.get("/agent-records", auth=StaffSessionAuth(), response=AgentRecordsOut)
def list_agent_records(request: StaffRequest) -> dict[str, Any]:
    """Each agent's record: what became of its proposals in the company.
    It needs a staff session and no role, runs inside the company's fence,
    and writes no row and no audit entry."""
    return {"items": agent_records()}


# --- The board report agent ---------------------------------------------------------


class ReportFigureOut(Schema):
    """One figure a statement rests on, as the month's sheet gave it."""

    name: str
    text: str
    value: str


class ReportBillOut(Schema):
    """One bill a statement rests on."""

    vendor: str
    invoice_number: str
    invoice_date: datetime.date
    amount: str


class ReportStatementOut(Schema):
    kind: Literal["cash", "result", "over_budget", "owners", "bills_waiting"]
    text: str
    figures: list[ReportFigureOut]
    bills: list[ReportBillOut]


class ReportMonthOut(Schema):
    # Written YYYY-MM.
    label: str
    first_day: datetime.date


class BoardReportDraftOut(Schema):
    id: UUID
    period: ReportMonthOut
    outcome: Literal["drafted", "needs_person"]
    disposition: (
        Literal["invalid_report", "too_large", "refused", "truncated", "unparsed"]
        | None
    )
    reason: str | None
    # ISO 8601 in UTC with six microsecond digits.
    drafted_at: str
    model: str
    prompt_version: str
    note: str | None
    statements: list[ReportStatementOut]
    proposal_id: UUID | None
    # The proposal's status; null for a month that needs a person.
    status: Literal["pending", "approved", "rejected"] | None
    # Whether the month has a packet now, however it was made.
    packet_made: bool
    # For a pending draft, whether the month's sheet built now is another
    # than the one the draft was made from. False for any other draft.
    figures_changed: bool


class BoardReportDraftList(Schema):
    association: AssociationRef
    items: list[BoardReportDraftOut]


def _figures_changed(draft: BoardReportDraft) -> bool:
    """Whether the sheet of a draft's month, built now, has another hash
    than the draft keeps. A sheet that can no longer be built has changed."""
    try:
        now = report_sheet(draft.association_id, draft.period).figures_sha256
    except PacketContentError:
        return True
    return now != draft.figures_sha256


@router.get(
    "/associations/{association_id}/board-report-drafts",
    auth=StaffSessionAuth(),
    response={200: BoardReportDraftList, 404: DetailOut},
)
def list_board_report_drafts(
    request: StaffRequest, association_id: UUID
) -> Status[dict[str, Any]]:
    """What the board report agent made of an association's closed months,
    the newest month first. An association that is not the company's, or
    has no ledger, answers 404. Nothing is written."""
    association = Association.objects.values("id", "name").filter(pk=association_id)
    found = association.first()
    if found is None or not Fund.objects.filter(association_id=association_id).exists():
        return Status(404, _NOT_FOUND)
    drafts = list(
        BoardReportDraft.objects.filter(association_id=association_id)
        .select_related("period", "proposal")
        .order_by("-period__first_day")
    )
    with_packet = set(
        BoardPacket.objects.filter(
            association_id=association_id,
            period_id__in=[draft.period_id for draft in drafts],
        ).values_list("period_id", flat=True)
    )
    items = []
    for draft in drafts:
        status = None if draft.proposal is None else draft.proposal.status
        items.append(
            {
                "id": draft.id,
                "period": {
                    "label": draft.period.first_day.isoformat()[:7],
                    "first_day": draft.period.first_day,
                },
                "outcome": draft.outcome,
                "disposition": draft.disposition,
                "reason": draft.reason,
                "drafted_at": iso_utc(draft.created_at),
                "model": draft.model,
                "prompt_version": draft.prompt_version,
                "note": draft.note,
                "statements": draft.statements,
                "proposal_id": draft.proposal_id,
                "status": status,
                "packet_made": draft.period_id in with_packet,
                "figures_changed": status == "pending" and _figures_changed(draft),
            }
        )
    return Status(200, {"association": found, "items": items})
