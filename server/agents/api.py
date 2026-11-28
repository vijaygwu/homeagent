"""Read endpoints for the invoice inbox: the emails that were taken in, and
one email with what the agent made of it. Nothing here changes a row.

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
from actions.api import ProposedByOut
from actions.models import Agent, Proposal
from agents.models import InboundEmail, InvoiceCoding
from audit.api import iso_utc, page_newest_first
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
