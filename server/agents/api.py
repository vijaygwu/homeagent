"""Read endpoints for the invoice inbox: the emails that were taken in, and
one email with what the agent made of it; and for the runs of an agent: the
list of them, and one run with its steps and its trail. Nothing here
changes a row.

An email's status is worked out, not stored: `new` with no coding,
`needs_person`, or the status of its proposal, `proposed` while that is
pending, then `approved` or `rejected`.
"""

import datetime
from typing import Any, Literal
from uuid import UUID

from django.db.models import Exists, OuterRef, Q
from ninja import Field, Query, Router, Schema, Status

from accounts.auth import StaffRequest, StaffSessionAuth
from accounts.models import StaffUser
from actions.api import ProposedByOut
from actions.models import Agent, Proposal
from agents.models import InboundEmail, InvoiceCoding
from audit.api import Outcome, actor_labels, iso_utc, page_newest_first
from audit.models import AuditEntry
from ledger.api import DetailOut
from ledger.models import Account, Fund
from tenancy.models import Association, Vendor

router = Router()

_NOT_FOUND = {"detail": "not found"}

EmailStatus = Literal["new", "proposed", "needs_person", "approved", "rejected"]

# A proposal's status as an email's: a pending proposal reads `proposed`.
_PROPOSAL_STATUS = {
    "pending": "proposed",
    "approved": "approved",
    "rejected": "rejected",
}


class InvoiceEmailListParams(Schema):
    status: EmailStatus | None = None
    cursor: str | None = None
    limit: int = Field(50, ge=1, le=200)


class InvoiceEmailOut(Schema):
    id: UUID
    received_date: datetime.date
    from_address: str
    subject: str
    status: EmailStatus


class InvoiceEmailPage(Schema):
    items: list[InvoiceEmailOut]
    next_cursor: str | None


class InvoiceNamedOut(Schema):
    """An association or a vendor, by id and name."""

    id: UUID
    name: str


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


class InvoiceEmailDetailOut(Schema):
    id: UUID
    received_date: datetime.date
    from_address: str
    subject: str
    body: str
    status: EmailStatus
    coding: InvoiceCodingOut | None


def email_status(coding_outcome: str | None, proposal_status: str | None) -> str:
    """An email's status, from the outcome of its coding, or None when it
    has none, and the status of that coding's proposal, or None when it has
    none: `new` with no coding, `needs_person`, or the status of its
    proposal. The inbox, the runs of the invoice agent and the work items
    of docs/specs/m2-2-work-in-view.md all read an email's status from
    here."""
    if coding_outcome is None:
        return "new"
    if coding_outcome == "needs_person" or proposal_status is None:
        return "needs_person"
    return _PROPOSAL_STATUS[proposal_status]


def emails_with_status(status: str) -> Q:
    """The same rule as a condition on an email, for where a page of
    emails is filtered by a status or the emails of one are counted.
    `work/tests/test_one_rule.py` holds it to `email_status` for emails in
    every state."""
    codings = InvoiceCoding.objects.filter(email_id=OuterRef("pk"))
    if status == "new":
        # No coding at all.
        return ~Q(Exists(codings))
    if status == "needs_person":
        return Q(Exists(codings.filter(outcome="needs_person")))
    of_proposal = next(
        key for key, value in _PROPOSAL_STATUS.items() if value == status
    )
    return Q(Exists(codings.filter(proposal__status=of_proposal)))


@router.get("/invoice-emails", auth=StaffSessionAuth(), response=InvoiceEmailPage)
def list_invoice_emails(
    request: StaffRequest, params: Query[InvoiceEmailListParams]
) -> dict[str, Any]:
    """The company's invoice emails, newest first, one page at a time."""
    emails = InboundEmail.objects.all()
    if params.status is not None:
        emails = emails.filter(emails_with_status(params.status))
    page, next_cursor = page_newest_first(
        emails, "created_at", params.cursor, params.limit
    )
    # The status of each email of the page, from its coding and that
    # coding's proposal, each read by id. A page that was filtered by a
    # status holds emails of that status.
    codings = {
        email_id: (outcome, proposal_id)
        for email_id, outcome, proposal_id in InvoiceCoding.objects.filter(
            email_id__in=[email.id for email in page]
        ).values_list("email_id", "outcome", "proposal_id")
    }
    proposals = dict(
        Proposal.objects.filter(
            pk__in=[proposal_id for _, proposal_id in codings.values() if proposal_id]
        ).values_list("id", "status")
    )
    items = []
    for email in page:
        outcome, proposal_id = codings.get(email.id, (None, None))
        proposal_status = None if proposal_id is None else proposals.get(proposal_id)
        items.append(
            {
                "id": email.id,
                "received_date": email.received_date,
                "from_address": email.from_address,
                "subject": email.subject,
                "status": params.status or email_status(outcome, proposal_status),
            }
        )
    return {"items": items, "next_cursor": next_cursor}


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
    """One email and its coding. An email of another company and an id that
    is no email's both answer 404."""
    email = InboundEmail.objects.filter(pk=email_id).first()
    if email is None:
        return Status(404, _NOT_FOUND)
    coding = InvoiceCoding.objects.filter(email_id=email.id).first()
    proposal = (
        None
        if coding is None or coding.proposal_id is None
        else Proposal.objects.get(pk=coding.proposal_id)
    )
    return Status(
        200,
        {
            "id": email.id,
            "received_date": email.received_date,
            "from_address": email.from_address,
            "subject": email.subject,
            "body": email.body,
            "status": email_status(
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
                "proposal": None if proposal is None else _proposal_out(proposal),
            },
        },
    )


# --- The runs of an agent ----------------------------------------------------------

# A run is one piece of work one agent did on one thing. Nothing is stored
# for it: it is read from what the agent's own tables hold. This names the
# kinds of run there are, so that the next agent's runs are one entry more.
# An `invoice_coding` is one InvoiceCoding. A run's id is its kind, written
# with hyphens, a colon and the id of the row it is read from:
# `invoice-coding:` and the coding's id.
RUN_KINDS = ("invoice_coding",)

RunKind = Literal["invoice_coding"]
# The status of a coded email: every status but `new`.
RunOutcome = Literal["proposed", "needs_person", "approved", "rejected"]
RunTask = Literal[
    "read_email",
    "find_association",
    "find_vendor",
    "choose_account",
    "read_invoice",
    "propose_bill",
    "code_invoice",
]


class AgentRunListParams(Schema):
    cursor: str | None = None
    limit: int = Field(50, ge=1, le=200)


class RunAgentOut(Schema):
    id: UUID
    name: str


class AgentRunOut(Schema):
    # The run's kind, a colon and the id of the row it is read from.
    id: str
    kind: RunKind
    agent: RunAgentOut
    # The email's subject; null when it has none.
    subject: str | None
    outcome: RunOutcome
    # ISO 8601 in UTC with six microsecond digits.
    started_at: str


class AgentRunPage(Schema):
    items: list[AgentRunOut]
    next_cursor: str | None


class RunTriggerOut(Schema):
    kind: Literal["invoice_email"]
    from_address: str
    # The email's subject; null when it has none.
    subject: str | None
    received_date: datetime.date


class RunStepOut(Schema):
    # A name the page words.
    task: RunTask
    # Null, one value, or values in the order fixed for the task.
    result: str | list[str | int] | None
    state: Literal["done", "waiting", "flagged"]


class RunTrailEntryOut(Schema):
    # ISO 8601 in UTC with six microsecond digits.
    occurred_at: str
    actor_label: str
    command_name: str
    outcome: Outcome


class AgentRunDetailOut(Schema):
    id: str
    kind: RunKind
    agent: RunAgentOut
    outcome: RunOutcome
    trigger: RunTriggerOut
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


@router.get("/agent-runs", auth=StaffSessionAuth(), response=AgentRunPage)
def list_agent_runs(
    request: StaffRequest, params: Query[AgentRunListParams]
) -> dict[str, Any]:
    """The runs of the company's agents, newest first, one page at a time."""
    page, next_cursor = page_newest_first(
        InvoiceCoding.objects.all(), "created_at", params.cursor, params.limit
    )
    # What each run of the page is shown with, each read by id.
    subjects = dict(
        InboundEmail.objects.filter(
            pk__in=[coding.email_id for coding in page]
        ).values_list("id", "subject")
    )
    agents = dict(
        Agent.objects.filter(pk__in={coding.agent_id for coding in page}).values_list(
            "id", "name"
        )
    )
    proposals = dict(
        Proposal.objects.filter(
            pk__in=[coding.proposal_id for coding in page if coding.proposal_id]
        ).values_list("id", "status")
    )
    items = [
        {
            "id": _run_id("invoice_coding", coding.id),
            "kind": "invoice_coding",
            "agent": {"id": coding.agent_id, "name": agents[coding.agent_id]},
            "subject": subjects[coding.email_id] or None,
            "outcome": email_status(
                coding.outcome,
                None
                if coding.proposal_id is None
                else proposals.get(coding.proposal_id),
            ),
            "started_at": iso_utc(coding.created_at),
        }
        for coding in page
    ]
    return {"items": items, "next_cursor": next_cursor}


def _decision(proposal: Proposal) -> list[str | int] | None:
    """Who decided a proposal and on which day, as two values; None where
    the record does not say."""
    if proposal.decided_by_staff_id is None or proposal.decided_at is None:
        return None
    email = (
        StaffUser.objects.filter(pk=proposal.decided_by_staff_id)
        .values_list("email", flat=True)
        .first()
    )
    if email is None:
        return None
    day = proposal.decided_at.astimezone(datetime.UTC).date()
    return [email, day.isoformat()]


def _invoice_coding_steps(
    coding: InvoiceCoding, email: InboundEmail, proposal: Proposal | None
) -> list[dict[str, Any]]:
    """The steps of one coding, in their fixed order: what the record shows
    was established, and nothing about how the model got there."""
    steps: list[dict[str, Any]] = [
        {"task": "read_email", "result": email.subject or None, "state": "done"}
    ]
    if proposal is not None:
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
            {
                "task": "read_invoice",
                "result": [
                    shown["invoice_number"],
                    shown["invoice_date"],
                    shown["amount_cents"],
                ],
                "state": "done",
            },
        ]
        if proposal.status == "pending":
            steps.append({"task": "propose_bill", "result": None, "state": "waiting"})
        else:
            steps.append(
                {
                    "task": "propose_bill",
                    "result": _decision(proposal),
                    "state": "done" if proposal.status == "approved" else "flagged",
                }
            )
    if coding.outcome == "needs_person":
        steps.append(
            {"task": "code_invoice", "result": coding.reason, "state": "flagged"}
        )
    return steps


def _trail(coding: InvoiceCoding) -> list[dict[str, Any]]:
    """Every audit entry of one coding, oldest first, each once: the two
    calls the runner made for the email, found by the idempotency keys it
    gives them (`agents/invoice.py`), and every entry that names the
    coding's proposal."""
    of_run = Q(
        idempotency_key__in=[
            f"invoice-agent:log:{coding.email_id}",
            f"invoice-agent:{coding.email_id}",
        ]
    )
    if coding.proposal_id is not None:
        of_run |= Q(proposal_id=coding.proposal_id)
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


@router.get(
    "/agent-runs/{run_id}",
    auth=StaffSessionAuth(),
    response={200: AgentRunDetailOut, 404: DetailOut},
)
def get_agent_run(request: StaffRequest, run_id: str) -> Status[dict[str, Any]]:
    """One run, with its steps and its trail. An id of another shape, a run
    of another company and an id that is no run's all answer 404."""
    named = _row_of_run(run_id)
    # Every kind there is today is read from a coding. Another company's is
    # outside the fence, and is not found.
    coding = (
        None if named is None else InvoiceCoding.objects.filter(pk=named[1]).first()
    )
    if coding is None:
        return Status(404, _NOT_FOUND)
    email = InboundEmail.objects.get(pk=coding.email_id)
    agent = Agent.objects.values("id", "name").get(pk=coding.agent_id)
    proposal = (
        None
        if coding.proposal_id is None
        else Proposal.objects.get(pk=coding.proposal_id)
    )
    return Status(
        200,
        {
            "id": _run_id("invoice_coding", coding.id),
            "kind": "invoice_coding",
            "agent": agent,
            "outcome": email_status(
                coding.outcome, None if proposal is None else proposal.status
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
            "steps": _invoice_coding_steps(coding, email, proposal),
            "trail": _trail(coding),
        },
    )
