"""Test support for the invoice agent's track record: a bill the agent read,
picked for a blind check or not, and what a person does with it
(docs/specs/a1-agent-track-record.md).

Everything goes the way the product goes: the runner reads the email with a
scripted model, its proposal and its coding are the action layer's, and a
person's check, ruling, report, decision and bill are the commands a page
sends. The company must be set.

Not a test module. Everything here is made up.
"""

from dataclasses import dataclass
from typing import Any
from uuid import UUID, uuid4

from actions.draw import drawn as is_drawn
from actions.execute import CommandOutcome, execute
from agents.handling import agent_key, bill_key
from agents.invoice import code_emails
from agents.model import STAND_IN_MODEL, ModelReply
from agents.models import InvoiceCoding
from agents.tests.support import Inbox, ScriptedInvoiceModel
from conftest import ApiClient, executed, run_command

Json = dict[str, Any]
TRACK_RECORD = "/api/agent-track-record"
STAND_IN = (STAND_IN_MODEL, STAND_IN_MODEL)


@dataclass(frozen=True)
class Read:
    """An email the agent read and proposed a bill from, with the payload of
    its proposal as it is stored."""

    email_id: UUID
    coding_id: UUID
    proposal_id: UUID
    payload: Json


def an_email_that_is(inbox: Inbox, drawn: bool, **parts: str) -> UUID:
    """An email whose draw comes out this way: emails are taken in until one
    does, as chance would have it. The others are left uncoded."""
    for _ in range(200):
        email_id = inbox.take_in(source_key=f"draw:{uuid4().hex}", **parts)
        if is_drawn(inbox.company_id, agent_key(email_id)) == drawn:
            return email_id
    raise AssertionError("200 emails and none was drawn that way")


def read_bill(
    inbox: Inbox,
    *,
    drawn: bool | None = True,
    version: tuple[str, str] = STAND_IN,
    email: dict[str, str] | None = None,
    **fields: Any,
) -> Read:
    """An email the agent read. `drawn` says whether it is picked for a
    check; None leaves the draw out, as an eval does. `fields` are the
    answer's, over a right one with a number of its own. For another model
    than the stand-in an email is found whose real draw is `drawn`."""
    model, prompt_version = version
    if model == STAND_IN_MODEL or drawn is None:
        email_id = inbox.take_in(**(email or {}))
    else:
        email_id = an_email_that_is(inbox, drawn, **(email or {}))
    answer = inbox.coded(**{"invoice_number": inbox.number(), **fields})
    reply = ModelReply(
        answer=answer, no_answer=None, model=model, prompt_version=prompt_version
    )
    (coded,) = code_emails(
        inbox.company_id,
        [email_id],
        ScriptedInvoiceModel(reply),
        draw=None if drawn is None else lambda _: drawn,
    )
    assert (coded.state, coded.outcome) == ("coded", "proposed"), coded
    coding = InvoiceCoding.objects.select_related("proposal").get(email_id=email_id)
    assert coding.drawn is drawn
    assert coding.proposal is not None
    return Read(email_id, coding.id, coding.proposal.id, coding.proposal.payload)


def as_read(read: Read, **change: Any) -> Json:
    """The bill of a check that says what the agent said, but for `change`."""
    bill = {name: value for name, value in read.payload.items()}
    del bill["description"]
    return {**bill, **change}


def try_check(
    inbox: Inbox, read: Read, role: str = "accountant", **change: Any
) -> CommandOutcome:
    """A person's check of an email: what the agent said but for `change`."""
    return run_command(
        "check_invoice_coding",
        {
            "email_id": str(read.email_id),
            "not_a_bill": False,
            "bill": as_read(read, **change),
        },
        inbox.world.actors[role],
    )


def check(inbox: Inbox, read: Read, role: str = "accountant", **change: Any) -> UUID:
    """The id of a check that was stored."""
    outcome = try_check(inbox, read, role, **change)
    assert outcome.outcome == "executed" and outcome.result is not None, outcome
    return UUID(outcome.result["check_id"])


def try_settle(
    inbox: Inbox, check_id: UUID, verdict: str, role: str = "accountant"
) -> CommandOutcome:
    return run_command(
        "settle_invoice_check",
        {"check_id": str(check_id), "verdict": verdict},
        inbox.world.actors[role],
    )


def settle(
    inbox: Inbox, check_id: UUID, verdict: str, role: str = "accountant"
) -> None:
    outcome = try_settle(inbox, check_id, verdict, role)
    assert outcome.outcome == "executed", outcome


def try_report(
    inbox: Inbox,
    read: Read,
    fields: list[str],
    note: str | None = None,
    role: str = "accountant",
) -> CommandOutcome:
    return run_command(
        "report_invoice_mistake",
        {"email_id": str(read.email_id), "fields": fields, "note": note},
        inbox.world.actors[role],
    )


def report(
    inbox: Inbox, read: Read, fields: list[str], note: str | None = None
) -> None:
    outcome = try_report(inbox, read, fields, note)
    assert outcome.outcome == "executed", outcome


def approve(inbox: Inbox, read: Read, role: str = "manager") -> None:
    executed(
        "approve_proposal",
        {"proposal_id": str(read.proposal_id)},
        inbox.world.actors[role],
    )


def reject(
    inbox: Inbox, read: Read, reason: str | None = None, role: str = "manager"
) -> None:
    more = {} if reason is None else {"reason": reason}
    executed(
        "reject_proposal",
        {"proposal_id": str(read.proposal_id), **more},
        inbox.world.actors[role],
    )


def record_by_hand(
    inbox: Inbox, read: Read, role: str = "manager", **change: Any
) -> UUID:
    """A person's own bill of an email, as the page records one: under the
    email's key, and then named by its handling. The bill's id."""
    actor = inbox.world.actors[role]
    outcome = execute(
        "record_vendor_invoice",
        {**read.payload, "description": "Recorded by hand", **change},
        bill_key(read.email_id),
        actor,
    )
    assert outcome.outcome == "executed" and outcome.result is not None, outcome
    executed("mark_email_recorded", {"email_id": str(read.email_id)}, actor)
    return UUID(outcome.result["bill_id"])


def track_record(client: ApiClient) -> Json:
    """The reading, which must answer 200 with its three parts."""
    response = client.get(TRACK_RECORD)
    assert response.status_code == 200, response.content
    body: Json = response.json()
    assert set(body) == {"checks", "on_auto", "kinds"}
    return body


def version_of(body: Json, version: tuple[str, str] = STAND_IN) -> Json:
    """The counts of one version of the invoice agent."""
    (found,) = [
        entry
        for entry in body["checks"]["versions"]
        if (entry["model"], entry["prompt_version"]) == version
    ]
    held: Json = found
    return held


def opened(client: ApiClient, email_id: UUID) -> Json:
    """One email of the inbox, which must answer 200."""
    response = client.get(f"/api/invoice-emails/{email_id}")
    assert response.status_code == 200, response.content
    body: Json = response.json()
    return body
