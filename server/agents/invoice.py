"""The invoice agent's runner: codes emails, one model call each.

`code_emails(company_id, email_ids, model)` is the one entry point. It
codes exactly the emails it is given and no others. Nothing is stored about
work to do: a person, a script or the worker (`server/agents/work.py`) runs
it, through `manage.py code_invoice_emails` or the eval.

The model is not trusted. Its answer is checked against the lists that
were sent before anything is proposed, and nothing in an email can reach a
command except through the seven checked fields. In this version the agent
may only suggest: the runner refuses to work while the level of
`record_vendor_invoice` is `auto`, and if that command is carried out all
the same, because the level changed while the model was being called, it
rolls everything back and stops.

The company fence is set per transaction, so the runner works in short
transactions with the company set in each: one to read the email and the
lists, none while the model is called, and one to write.

This module joins world/loader.py and world/replay.py as a file that may
build the system actor: the system records what the agent did, through
`log_invoice_coding`, which no agent and no staff member may call.
"""

import datetime
import re
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from django.db import transaction
from django.db.models import Exists, OuterRef

from actions.actor import Actor
from actions.execute import CommandOutcome, execute
from actions.models import Agent, AutonomySetting
from agents import handling
from agents.model import (
    CURRENT_PROMPT,
    AccountEntry,
    AssociationEntry,
    EmailText,
    InvoiceAnswer,
    InvoiceModel,
    ModelNoAnswer,
    ModelRejected,
    ModelReply,
    ModelRequest,
    ModelRetryable,
    Prompt,
    VendorEntry,
)
from agents.models import (
    MAX_REASON_LENGTH,
    EmailHandling,
    InboundEmail,
    InvoiceCoding,
)
from ledger.chart import ACCOUNTS
from ledger.models import Account
from tenancy.context import set_company
from tenancy.models import VENDOR_TRADES, Association, Vendor

AGENT_NAME = "Invoice agent"
RECORD_COMMAND = "record_vendor_invoice"

# The first attempt and at most two more, and only after a failure that
# came back as an answer from the API: a rate limit or a server error.
MAX_ATTEMPTS = 3
# How long to wait before the second and the third attempt, in seconds,
# unless the API names a longer wait, which is kept up to the cap.
RETRY_PAUSES = (5.0, 30.0)
RETRY_PAUSE_CAP = 90.0

# What a coded answer's fields must hold.
MAX_AMOUNT_CENTS = 10**12
MAX_INVOICE_NUMBER_LENGTH = 100
MAX_DESCRIPTION_LENGTH = 200
_ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")

# The fields a coded answer needs, in the order the schema lists them.
CODED_FIELDS = (
    "association_id",
    "vendor_id",
    "invoice_number",
    "invoice_date",
    "amount_cents",
    "account_role",
    "description",
)

# The twelve expense accounts an invoice can be coded to, as the chart
# lists them: the accounts of the twelve vendor trades.
EXPENSE_ACCOUNTS = tuple(
    AccountEntry(role=account.role, name=account.name)
    for account in ACCOUNTS
    if account.role in {f"expense_{trade}" for trade in VENDOR_TRADES}
)

# The reasons the system writes for a person. None quotes the answer.
NO_ANSWER_REASONS = {
    "refused": "The model refused to answer for this email.",
    "truncated": "The model's reply was cut off before it was complete.",
    "unparsed": "The model's reply could not be read as an answer.",
}
NO_LEDGER_REASON = (
    "The model coded the invoice to an association that has no ledger, so "
    "there is no expense account to record it against."
)


# How `log_invoice_coding` ends when the email was coded while the model
# was being called. Another run of this runner logged it under the same
# key with other content (`key_reuse_mismatch`); or it was logged under
# another key, and the command found the coding (`already_coded`) or the
# unique key did (`duplicate`).
ALREADY_CODED_CODES = ("already_coded", "duplicate", "key_reuse_mismatch")


class RunStopped(Exception):
    """The run stops with an error, for a reason the caller prints.
    `manage.py` exits 1."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def system_actor(company_id: UUID) -> Actor:
    """The system actor for a company: what records a coding, takes in the
    emails of the eval and of the seeded inbox, and creates the agent."""
    return Actor.system(company_id)


# --- Checking an answer, with no database --------------------------------------


@dataclass(frozen=True)
class CheckedCoding:
    """A coded answer whose seven fields passed every check that needs no
    database."""

    association_id: UUID
    vendor_id: UUID
    invoice_number: str
    invoice_date: str
    amount_cents: int
    account_role: str
    description: str


@dataclass(frozen=True)
class NeedsPerson:
    """An email handed to a person: how it got there, and why."""

    disposition: str
    reason: str


def _invalid(rule: str) -> NeedsPerson:
    return NeedsPerson("invalid_answer", f"The model's answer was not usable: {rule}.")


def check_answer(
    answer: InvoiceAnswer, request: ModelRequest
) -> CheckedCoding | NeedsPerson:
    """What can be checked from the answer and the lists that were sent.

    An answer that breaks a rule is not a decline and not a coding: it is
    an `invalid_answer`, and the reason kept for the person is one written
    here, naming the rule broken, never text taken from the answer.
    """
    if answer.outcome == "needs_person":
        reason = answer.reason.strip() if isinstance(answer.reason, str) else ""
        if not 1 <= len(reason) <= MAX_REASON_LENGTH:
            return _invalid(
                "it said the invoice needs a person without a reason of 1 to "
                f"{MAX_REASON_LENGTH} characters"
            )
        return NeedsPerson("declined", reason)
    if answer.outcome != "coded":
        return _invalid("its outcome is neither coded nor needs_person")

    missing = [name for name in CODED_FIELDS if getattr(answer, name) is None]
    if missing:
        return _invalid(f"its coding left out {', '.join(missing)}")

    associations = {str(entry.id): entry.id for entry in request.associations}
    vendors = {str(entry.id): entry.id for entry in request.vendors}
    roles = [entry.role for entry in request.accounts]
    association_id = associations.get(str(answer.association_id))
    if association_id is None:
        return _invalid("its association_id is not one of the associations it was sent")
    vendor_id = vendors.get(str(answer.vendor_id))
    if vendor_id is None:
        return _invalid("its vendor_id is not one of the vendors it was sent")
    if answer.account_role not in roles:
        return _invalid("its account_role is not one of the twelve expense accounts")
    invoice_date = answer.invoice_date
    if not isinstance(invoice_date, str) or not _ISO_DATE.fullmatch(invoice_date):
        return _invalid("its invoice_date is not a date written YYYY-MM-DD")
    try:
        datetime.date.fromisoformat(invoice_date)
    except ValueError:
        return _invalid("its invoice_date is not a day of the calendar")
    amount = answer.amount_cents
    if (
        isinstance(amount, bool)
        or not isinstance(amount, int)
        or not 1 <= amount <= MAX_AMOUNT_CENTS
    ):
        return _invalid(f"its amount_cents is not from 1 to {MAX_AMOUNT_CENTS}")
    # A command's payload removes the whitespace at the two ends of every
    # string, so the lengths are measured on what would be stored.
    invoice_number = str(answer.invoice_number).strip()
    if not 1 <= len(invoice_number) <= MAX_INVOICE_NUMBER_LENGTH:
        return _invalid(
            f"its invoice_number is not 1 to {MAX_INVOICE_NUMBER_LENGTH} characters"
        )
    description = str(answer.description).strip()
    if not 1 <= len(description) <= MAX_DESCRIPTION_LENGTH:
        return _invalid(
            f"its description is not 1 to {MAX_DESCRIPTION_LENGTH} characters"
        )
    return CheckedCoding(
        association_id=association_id,
        vendor_id=vendor_id,
        invoice_number=invoice_number,
        invoice_date=invoice_date,
        amount_cents=amount,
        account_role=str(answer.account_role),
        description=description,
    )


def check_reply(
    reply: ModelReply, request: ModelRequest
) -> CheckedCoding | NeedsPerson:
    """What the runner makes of a reply: a coding to propose, or an email
    for a person. A refusal, a reply cut off for length and a reply that
    does not parse are not answers."""
    if reply.answer is None:
        kind = reply.no_answer or "unparsed"
        return NeedsPerson(kind, NO_ANSWER_REASONS[kind])
    return check_answer(reply.answer, request)


# --- What a run did ------------------------------------------------------------


@dataclass(frozen=True)
class Coded:
    """What became of one email the runner was given."""

    email_id: UUID
    # `coded`: a coding was logged. `skipped`: the email already had one, so
    # the model was not called. `left`: the model call failed three times,
    # the email has no coding and a later run takes it up again.
    state: str
    coding_id: UUID | None = None
    outcome: str | None = None
    disposition: str | None = None
    proposal_id: UUID | None = None
    reason: str | None = None
    reply: ModelReply | None = None
    # Why an email was left uncoded.
    failure: str | None = None


# --- The request ---------------------------------------------------------------


def build_request(
    email: InboundEmail, purpose: dict[str, str], prompt: Prompt = CURRENT_PROMPT
) -> ModelRequest:
    """The request for one email, from the company that is set: the
    instructions, the twelve expense accounts, the associations by name
    then id, and the active vendors by name then id. Only the last part,
    the email, differs between two emails of one company."""
    associations = tuple(
        AssociationEntry(id=row[0], name=row[1], kind=row[2], state=row[3])
        for row in Association.objects.order_by("name", "id").values_list(
            "id", "name", "kind", "state"
        )
    )
    vendors = tuple(
        VendorEntry(id=row[0], name=row[1], trade=row[2], email=row[3])
        for row in Vendor.objects.filter(is_active=True)
        .order_by("name", "id")
        .values_list("id", "name", "trade", "email")
    )
    return ModelRequest(
        prompt=prompt,
        accounts=EXPENSE_ACCOUNTS,
        associations=associations,
        vendors=vendors,
        email=EmailText(
            from_address=email.from_address,
            subject=email.subject,
            received_date=email.received_date.isoformat(),
            body=email.body,
        ),
        purpose=purpose,
    )


# --- The run -------------------------------------------------------------------


def _agent(company_id: UUID) -> Agent:
    """The company's agent named "Invoice agent", created as the system
    actor if there is none. The company must be set."""
    agent = Agent.objects.filter(name=AGENT_NAME).first()
    if agent is not None:
        return agent
    outcome = execute(
        "create_agent",
        {"name": AGENT_NAME},
        "invoice-agent:create_agent",
        system_actor(company_id),
    )
    if outcome.outcome != "executed" or outcome.result is None:
        raise RunStopped(f"create_agent: {AGENT_NAME} {_ended(outcome)}")
    return Agent.objects.get(pk=outcome.result["agent_id"])


def _level_is_auto() -> bool:
    """Whether the level of `record_vendor_invoice` for agents is `auto`,
    for the company or for any association. The company must be set."""
    return AutonomySetting.objects.filter(
        command_name=RECORD_COMMAND, level="auto"
    ).exists()


def _only_suggests() -> None:
    """Stop the run if the level of `record_vendor_invoice` for agents is
    `auto`, for the company or for any association."""
    if _level_is_auto():
        raise RunStopped(
            f"the level of {RECORD_COMMAND} is auto, for the company or for an "
            "association; in this version the invoice agent may only suggest, "
            "so nothing is coded"
        )


def _ended(outcome: CommandOutcome) -> str:
    """How a call ended, as a reason: the outcome, and its error code when
    that says more."""
    code = outcome.error_code
    if code is None or code == outcome.outcome:
        return outcome.outcome
    return f"{outcome.outcome} ({code})"


def wait_between_attempts(seconds: float) -> None:
    """Wait before another attempt of a call the API answered with a rate
    limit or a server error."""
    time.sleep(seconds)


def _ask(
    model: InvoiceModel, request: ModelRequest, pause: Callable[[float], None]
) -> ModelReply | str:
    """The model's reply, or why there is none after the last attempt. A
    failure with no answer, and a request the API refused outright, stop
    the run."""
    failure = ""
    for attempt in range(MAX_ATTEMPTS):
        try:
            return model.answer(request)
        except ModelRetryable as exc:
            failure = exc.reason
            if attempt + 1 < MAX_ATTEMPTS:
                wait = max(RETRY_PAUSES[attempt], exc.retry_after or 0.0)
                pause(min(wait, RETRY_PAUSE_CAP))
        except (ModelNoAnswer, ModelRejected) as exc:
            raise RunStopped(exc.reason) from None
    return failure


def code_emails(
    company_id: UUID,
    email_ids: Iterable[UUID],
    model: InvoiceModel,
    *,
    purpose_of: Callable[[UUID], dict[str, str]] | None = None,
    on_coded: Callable[[Coded], None] | None = None,
    pause: Callable[[float], None] | None = None,
    prompt: Prompt = CURRENT_PROMPT,
    draw: Callable[[UUID], bool] | None = None,
) -> list[Coded]:
    """Code exactly the emails given, one model call at a time, and return
    what became of each. An email that has a coding is passed over and the
    model is not called for it. `on_coded` is called as each email is done.
    `pause` waits between two attempts of one call; left out, it sleeps.
    `draw` says of an email whether its proposal is picked for a blind check;
    it is asked once the model has answered and the agent has proposed, so
    nothing the model is sent can hold it. Left out, the codings are no part
    of any record of checks, as those of an eval are not.

    Raises RunStopped, or the spend guard's own error, when the run cannot
    go on; the emails not yet reached get no coding. At the level `auto`
    it stops at the first email that has no coding, before reading it.
    """
    wait = wait_between_attempts if pause is None else pause
    done = []
    for email_id in email_ids:
        coded = _code_one(company_id, email_id, model, purpose_of, wait, prompt, draw)
        done.append(coded)
        if on_coded is not None:
            on_coded(coded)
    return done


def _code_one(
    company_id: UUID,
    email_id: UUID,
    model: InvoiceModel,
    purpose_of: Callable[[UUID], dict[str, str]] | None,
    pause: Callable[[float], None],
    prompt: Prompt,
    draw: Callable[[UUID], bool] | None,
) -> Coded:
    # 1 and 2, and the reading: one transaction with the company set.
    with transaction.atomic():
        set_company(company_id)
        # First, so that a run with nothing left to do ends well whatever the
        # level is. Of an email that has no coding nothing is read at `auto`.
        if InvoiceCoding.objects.filter(email_id=email_id).exists():
            return Coded(email_id=email_id, state="skipped")
        agent = _agent(company_id)
        _only_suggests()
        email = InboundEmail.objects.filter(pk=email_id).first()
        if email is None:
            raise RunStopped(f"{email_id} is not an email of this company")
        purpose = (
            {"email": str(email_id)} if purpose_of is None else purpose_of(email_id)
        )
        request = build_request(email, purpose, prompt)

    # 3. The call. No transaction of this function is open.
    reply = _ask(model, request, pause)
    if isinstance(reply, str):
        return Coded(email_id=email_id, state="left", failure=reply)

    # 4. What can be checked with no database.
    checked = check_reply(reply, request)

    # 5. Everything that needs the database, inside the fence.
    try:
        with transaction.atomic():
            set_company(company_id)
            return _write(company_id, email_id, agent, reply, checked, draw)
    except _AlreadyCoded:
        return Coded(email_id=email_id, state="skipped")


class _AlreadyCoded(Exception):
    """Raised inside the writing transaction to roll it back."""


def _write(
    company_id: UUID,
    email_id: UUID,
    agent: Agent,
    reply: ModelReply,
    checked: CheckedCoding | NeedsPerson,
    draw: Callable[[UUID], bool] | None,
) -> Coded:
    """Propose the coding as the agent, if there is one, and log what became
    of the email as the system actor. The company must be set, inside the
    transaction that both belong to."""
    proposal_id: str | None = None
    if isinstance(checked, CheckedCoding):
        proposed = _propose(checked, agent, email_id)
        if isinstance(proposed, NeedsPerson):
            checked = proposed
        else:
            proposal_id = proposed
    if isinstance(checked, NeedsPerson):
        outcome, disposition, reason = (
            "needs_person",
            checked.disposition,
            checked.reason,
        )
    else:
        outcome, disposition, reason = "proposed", "coded", None
    payload: dict[str, Any] = {
        "email_id": str(email_id),
        "agent_id": str(agent.id),
        "outcome": outcome,
        "disposition": disposition,
        "proposal_id": proposal_id,
        "reason": reason,
        "model": reply.model,
        "prompt_version": reply.prompt_version,
        "input_tokens": reply.input_tokens,
        "output_tokens": reply.output_tokens,
        "cache_read_tokens": reply.cache_read_tokens,
        "cache_write_tokens": reply.cache_write_tokens,
    }
    # An email the agent stopped at has no answer to check: nothing is said
    # of a draw for it.
    if draw is not None and outcome == "proposed":
        payload["drawn"] = draw(email_id)
    logged = execute(
        "log_invoice_coding",
        payload,
        f"invoice-agent:log:{email_id}",
        system_actor(company_id),
    )
    if logged.outcome != "executed" or logged.result is None:
        if logged.error_code in ALREADY_CODED_CODES:
            # Another run coded the email meanwhile. Nothing of this one is
            # kept, its proposal included.
            raise _AlreadyCoded
        raise RunStopped(f"log_invoice_coding: {email_id} {_ended(logged)}")
    return Coded(
        email_id=email_id,
        state="coded",
        coding_id=UUID(logged.result["coding_id"]),
        outcome=outcome,
        disposition=disposition,
        proposal_id=None if proposal_id is None else UUID(proposal_id),
        reason=reason,
        reply=reply,
    )


def _propose(checked: CheckedCoding, agent: Agent, email_id: UUID) -> str | NeedsPerson:
    """Call `record_vendor_invoice` as the agent, and return the proposal's
    id, or why the email goes to a person. The company must be set."""
    # The expense account of that role in that association. An association
    # with no ledger has none.
    account_id = (
        Account.objects.filter(
            association_id=checked.association_id,
            role=checked.account_role,
            type="expense",
        )
        .values_list("id", flat=True)
        .first()
    )
    if account_id is None:
        return NeedsPerson("invalid_answer", NO_LEDGER_REASON)
    payload: dict[str, Any] = {
        "association_id": str(checked.association_id),
        "vendor_id": str(checked.vendor_id),
        "invoice_number": checked.invoice_number,
        "invoice_date": checked.invoice_date,
        "amount_cents": checked.amount_cents,
        "expense_account_id": str(account_id),
        "description": checked.description,
    }
    outcome = execute(
        RECORD_COMMAND, payload, handling.agent_key(email_id), Actor.for_agent(agent)
    )
    if outcome.outcome == "proposed" and outcome.result is not None:
        proposal_id: str = outcome.result["proposal_id"]
        return proposal_id
    if outcome.outcome == "executed":
        # Someone set the level to auto while the model was being called.
        # Raising rolls the whole transaction back, bill and entry included.
        raise RunStopped(
            f"{RECORD_COMMAND} was carried out for email {email_id}: its level "
            "was set to auto while the model was being called; the invoice was "
            "not recorded and nothing of this email is kept"
        )
    # blocked_off, or any refusal.
    return NeedsPerson("blocked", _ended(outcome)[:MAX_REASON_LENGTH])


# --- For the commands ----------------------------------------------------------


def uncoded_email_ids(company_id: UUID, limit: int | None = None) -> list[UUID]:
    """The company's emails the runner takes up, oldest first: those that
    have no coding, that no person has finished, and under whose key no
    bill stands that a person recorded by hand
    (docs/specs/i2-a-next-step-in-the-inbox.md). An email a person set
    aside or recorded by hand is not coded, and neither is one whose bill a
    person recorded and which does not name that bill yet: approving a
    coding of it could record a second bill of the one email.

    The condition of the status is written here and not asked of
    `agents/api.py`, which imports this module; a test holds the choice to
    the emails the one rule calls `new`, less those with a bill under
    their key. The limit counts what is left: the emails with no coding
    and no handling are taken oldest first, those with a bill under their
    key are dropped, and the rest is cut at the limit."""
    with transaction.atomic():
        set_company(company_id)
        emails = list(
            InboundEmail.objects.filter(
                ~Exists(InvoiceCoding.objects.filter(email_id=OuterRef("pk"))),
                ~Exists(EmailHandling.objects.filter(email_id=OuterRef("pk"))),
            )
            .order_by("created_at", "id")
            .values_list("id", flat=True)
        )
        recorded = handling.bills_under_keys(emails)
        left = [email_id for email_id in emails if email_id not in recorded]
        return left if limit is None else left[:limit]


def coding_outcomes(company_id: UUID, email_ids: list[UUID]) -> list[str | None]:
    """The outcome of each email's coding, in the order given: `proposed`,
    `needs_person`, or None for an email that has no coding."""
    with transaction.atomic():
        set_company(company_id)
        outcomes = dict(
            InvoiceCoding.objects.filter(email_id__in=email_ids).values_list(
                "email_id", "outcome"
            )
        )
    return [outcomes.get(email_id) for email_id in email_ids]


def held_back_by_auto(company_id: UUID, source_keys: Iterable[str]) -> bool:
    """Whether a seed is to leave its emails alone: the level of
    `record_vendor_invoice` is `auto` somewhere in the company, so the runner
    would stop, and one of the emails, named by its source key, has no coding
    yet or is not there. A demo's step asks this before it takes anything in,
    since a setting a visitor changed must not fail a release."""
    keys = set(source_keys)
    with transaction.atomic():
        set_company(company_id)
        coded = InvoiceCoding.objects.filter(email__source_key__in=keys).count()
        return coded < len(keys) and _level_is_auto()


HELD_BACK = (
    f"the level of {RECORD_COMMAND} is auto, for the company or for an "
    "association; no email was taken in or read"
)


def take_in_email(
    company_id: UUID, payload: dict[str, Any], idempotency_key: str
) -> CommandOutcome:
    """Run `receive_invoice_email` as the system actor, in a transaction of
    its own."""
    with transaction.atomic():
        set_company(company_id)
        return execute(
            "receive_invoice_email",
            payload,
            idempotency_key,
            system_actor(company_id),
        )
