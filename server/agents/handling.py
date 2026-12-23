"""What a person did with an invoice email, and the bill that stands under
an email's key (docs/specs/i2-a-next-step-in-the-inbox.md).

Five rules, each written here once:

- `bill_key`: the key under which the ledger's own command,
  `record_vendor_invoice`, records the bill a person types from an email.
  One key holds one result, so one email leads to at most one bill by hand.
- `bills_under_keys`: the bill that stands under an email's key. It reads
  the action layer's stored results, as the Audit log's reading does, and
  writes nothing.
- `waits_for_a_person`: whether an email is new or needs a person, which
  the command that sets an email aside asks.
- `bill_of_email`: whether an email led to a bill, and to which.
- `agent_key`: the key under which the invoice agent makes its one call for
  an email, from which its draw is worked out.

This module imports neither `agents/api.py` nor `agents/invoice.py`: the
commands and the runner both import it, and the first of the two imports
the runner's module through `agents/report.py`. So `waits_for_a_person`
writes a part of the status's rule itself, and a test holds it to
`email_status` for an email in every state. It reads no record of a vendor.
"""

from collections.abc import Iterable
from uuid import UUID

from actions.actor import CommandContext
from actions.models import CommandResult, Proposal
from actions.registry import CommandDenied
from agents.models import EmailHandling, InvoiceCoding
from ledger.models import VendorBill

# The ledger's command a person's bill is recorded by, as it is.
RECORD_COMMAND = "record_vendor_invoice"


def person(ctx: CommandContext) -> UUID:
    """The staff member who carries a command of the inbox's next step
    out. Only a person finishes an email or calls two emails different: the
    system actor is refused, as it is where a proposal is decided, and an
    agent's call never reaches a handler, since each of the commands that
    ask this sets `agent_may_execute` to false."""
    if ctx.actor.type != "staff" or ctx.actor.id is None:
        raise CommandDenied
    return ctx.actor.id


def bill_key(email_id: UUID) -> str:
    """The idempotency key of the one call of `record_vendor_invoice` that
    records an email's bill by hand: made of the email's own id, and of
    nothing a page holds. The reading of one email sends it, and the page
    sends what it was given."""
    return f"invoice-inbox:bill:{email_id}"


def agent_key(email_id: UUID) -> str:
    """The idempotency key of the invoice agent's one call of
    `record_vendor_invoice` for an email. Whether that call is picked for a
    blind check is worked out from it (`actions/draw.py`)."""
    return f"invoice-agent:{email_id}"


def bills_under_keys(email_ids: Iterable[UUID]) -> dict[UUID, UUID]:
    """For each of the emails, the id of the bill that the stored result
    under its key names, where a staff member carried `record_vendor_invoice`
    out under that key; nothing for every other email. A call an agent
    proposed under the key, one the system actor carried out, and a call of
    another command are no bill recorded by hand.

    One statement, whatever the number of emails, inside the company's
    fence. It gives ids: a caller that sends the bill, or needs its
    association, reads the bill's row by that id."""
    emails = {bill_key(email_id): email_id for email_id in email_ids}
    stored = CommandResult.objects.filter(
        idempotency_key__in=list(emails),
        command_name=RECORD_COMMAND,
        outcome="executed",
        actor_type="staff",
    ).values_list("idempotency_key", "result")
    return {
        emails[key]: UUID(result["bill_id"])
        for key, result in stored
        if result is not None
    }


def waits_for_a_person(email_id: UUID) -> bool:
    """Whether an email waits for a person: no person has finished it, and
    it is new or needs a person. It reads the email's handling, its coding
    and that coding's proposal, and says "waits" exactly where
    `email_status` of `agents/api.py` gives `new` or `needs_person`."""
    if EmailHandling.objects.filter(email_id=email_id).exists():
        return False
    coding = (
        InvoiceCoding.objects.filter(email_id=email_id)
        .values_list("outcome", "proposal_id")
        .first()
    )
    if coding is None:
        # New: nothing has coded it.
        return True
    outcome, proposal_id = coding
    if outcome == "needs_person":
        return True
    # A coding that was proposed reads as its proposal does, and none of a
    # proposal's three statuses waits for this; with no proposal to read,
    # the email needs a person.
    return proposal_id is None or not Proposal.objects.filter(pk=proposal_id).exists()


def bill_of_email(email_id: UUID) -> UUID | None:
    """The bill an email led to, or None: the bill its handling names; or,
    for an email whose proposal was approved, the bill of the vendor and
    the invoice number of that proposal's payload, which the ledger's key
    on a vendor's invoice number makes one bill."""
    handled: UUID | None = (
        EmailHandling.objects.filter(email_id=email_id, bill_id__isnull=False)
        .values_list("bill_id", flat=True)
        .first()
    )
    if handled is not None:
        return handled
    payload = (
        Proposal.objects.filter(
            invoicecoding__email_id=email_id,
            command_name=RECORD_COMMAND,
            status="approved",
        )
        .values_list("payload", flat=True)
        .first()
    )
    if payload is None:
        return None
    approved: UUID | None = (
        VendorBill.objects.filter(
            vendor_id=payload["vendor_id"], invoice_number=payload["invoice_number"]
        )
        .values_list("id", flat=True)
        .first()
    )
    return approved
