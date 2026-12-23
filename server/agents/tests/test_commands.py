"""The two commands of the invoice agent (A1-1, A1-7): taking an email in,
and logging what the agent made of it."""

import json
import os
import subprocess
import sys
from typing import Any
from uuid import UUID, uuid4

import pytest

from actions.actor import Actor
from actions.models import AutonomySetting, Proposal
from actions.registry import CONTROL_COMMANDS, registered_commands
from actions.tests.world import (
    ROLES,
    audit_entry_of,
    post_command,
    table_counts,
)
from agents.models import InboundEmail, InvoiceCoding
from agents.tests.support import Inbox
from conftest import TwoCompanies, executed, run_command
from ledger.tests.actors import system_actor
from tenancy.context import set_company

# The staff roles allowed to call each of the agents' commands, copied by
# hand from docs/specs/m4-1-invoice-agent.md.
AGENT_ROLE_TABLE: dict[str, frozenset[str]] = {
    "receive_invoice_email": frozenset({"admin", "manager", "accountant"}),
    "log_invoice_coding": frozenset(),
    # M4 agent 6, from docs/specs/m4-6-lender-questionnaire.md.
    "receive_lender_questionnaire": frozenset({"admin", "manager", "accountant"}),
    "finalize_lender_questionnaire": frozenset({"admin", "manager"}),
    "log_questionnaire_draft": frozenset(),
    # M4 agent 4, from docs/specs/m4-4-board-report-agent.md.
    "log_board_report_draft": frozenset(),
    # M4 agent 5, first piece, from docs/specs/m4-5-1-close-desk.md.
    "log_close_preparation": frozenset(),
    # The inbox's next step, from
    # docs/specs/i2-a-next-step-in-the-inbox.md.
    "mark_email_recorded": frozenset({"admin", "manager", "accountant"}),
    "mark_email_set_aside": frozenset({"admin", "manager", "accountant"}),
    "mark_emails_different": frozenset({"admin", "manager", "accountant"}),
    # The agents' track record, from docs/specs/a1-agent-track-record.md.
    "check_invoice_coding": frozenset({"admin", "manager", "accountant"}),
    "settle_invoice_check": frozenset({"admin", "manager", "accountant"}),
    "report_invoice_mistake": frozenset({"admin", "manager", "accountant"}),
}


def _agent_commands() -> dict[str, Any]:
    return {
        name: command
        for name, command in registered_commands().items()
        if command.__module__.startswith("agents.commands.")
    }


def test_registry_holds_exactly_the_thirteen_agent_commands() -> None:
    """The agents app registers its thirteen commands and no other, each under
    its own name and for the roles the spec gives it. None moves money.
    The four that log what an agent did are control commands, which keeps
    every agent out, and so are the three by which a person says how right
    the invoice agent was; the other six are not. The three of the inbox's next
    step are kept from an agent the other way: each sets
    `agent_may_execute` to false, so an agent may propose one and no
    more."""
    commands = _agent_commands()
    assert set(commands) == set(AGENT_ROLE_TABLE)
    for name, command in commands.items():
        assert command.name == name
        assert command.moves_money is False
        assert command.permission_roles == AGENT_ROLE_TABLE[name]
    assert "log_invoice_coding" in CONTROL_COMMANDS
    assert "log_questionnaire_draft" in CONTROL_COMMANDS
    assert "log_board_report_draft" in CONTROL_COMMANDS
    assert "log_close_preparation" in CONTROL_COMMANDS
    for name in (
        "check_invoice_coding",
        "settle_invoice_check",
        "report_invoice_mistake",
    ):
        assert name in CONTROL_COMMANDS
        assert commands[name].agent_may_execute is False
    assert "receive_invoice_email" not in CONTROL_COMMANDS
    assert "receive_lender_questionnaire" not in CONTROL_COMMANDS
    assert "finalize_lender_questionnaire" not in CONTROL_COMMANDS
    assert "mark_email_recorded" not in CONTROL_COMMANDS
    assert "mark_email_set_aside" not in CONTROL_COMMANDS
    assert "mark_emails_different" not in CONTROL_COMMANDS
    assert commands["mark_email_recorded"].agent_may_execute is False
    assert commands["mark_email_set_aside"].agent_may_execute is False
    assert commands["mark_emails_different"].agent_may_execute is False


@pytest.mark.parametrize("testing", [False, True])
def test_agent_commands_register_at_start_up(testing: bool) -> None:
    """A new Python process registers the thirteen commands when Django
    starts,
    with and without TESTING."""
    env = {key: value for key, value in os.environ.items() if key != "HA_TESTING"}
    env["DJANGO_SETTINGS_MODULE"] = "homeagent.settings"
    if testing:
        env["HA_TESTING"] = "1"
    script = (
        "import django; django.setup(); "
        "from actions.registry import registered_commands; "
        "print(' '.join(name for name, command in registered_commands().items() "
        "if command.__module__.startswith('agents.commands.')))"
    )
    done = subprocess.run(
        [sys.executable, "-c", script],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    assert done.stdout.split() == [
        "check_invoice_coding",
        "finalize_lender_questionnaire",
        "log_board_report_draft",
        "log_close_preparation",
        "log_invoice_coding",
        "log_questionnaire_draft",
        "mark_email_recorded",
        "mark_email_set_aside",
        "mark_emails_different",
        "receive_invoice_email",
        "receive_lender_questionnaire",
        "report_invoice_mistake",
        "settle_invoice_check",
    ]


# --- A1-1: receive_invoice_email -------------------------------------------------

INNER = "Bill to: Abbott Townhomes   \n\n\tInvoice number: 17 \n\n\nAmount due: $5.00"


@pytest.mark.django_db
def test_an_email_is_stored_as_it_arrived(inbox: Inbox) -> None:
    """Each field is stored with the whitespace at its two ends removed and
    nothing inside it changed: a body with blank lines, tabs and trailing
    spaces inside it comes back the same. The call concerns no association.
    A second call with the same source key ends `duplicate`."""
    payload = {
        "source_key": "  mailbox:42 ",
        "received_date": "2025-03-10",
        "from_address": "\tGreenway Lawn Care <greenway-billing@example.com>  ",
        "subject": "  Invoice 17\n",
        "body": f"\n\n  {INNER}\n \t",
    }
    before = table_counts()
    outcome = run_command("receive_invoice_email", payload, inbox.admin)
    assert outcome.outcome == "executed" and outcome.result is not None
    email = InboundEmail.objects.get(pk=outcome.result["email_id"])
    assert (
        email.source_key,
        email.received_date.isoformat(),
        email.from_address,
        email.subject,
        email.body,
    ) == (
        "mailbox:42",
        "2025-03-10",
        "Greenway Lawn Care <greenway-billing@example.com>",
        "Invoice 17",
        INNER,
    )
    assert email.company_id == inbox.company_id
    assert audit_entry_of(outcome).association_id is None
    assert table_counts() == {
        **before,
        "inbound_email": before["inbound_email"] + 1,
        "command_result": before["command_result"] + 1,
        "audit_entry": before["audit_entry"] + 1,
    }

    # The same source key again, whatever else the email holds.
    again = run_command(
        "receive_invoice_email",
        {**payload, "source_key": "mailbox:42", "body": "Another body"},
        inbox.admin,
    )
    assert (again.outcome, again.error_code) == ("rejected_invalid", "duplicate")
    assert InboundEmail.objects.filter(source_key="mailbox:42").count() == 1
    # An empty subject is an email all the same.
    no_subject = run_command(
        "receive_invoice_email",
        {**payload, "source_key": "mailbox:43", "subject": "   "},
        inbox.admin,
    )
    assert no_subject.outcome == "executed" and no_subject.result is not None
    assert InboundEmail.objects.get(pk=no_subject.result["email_id"]).subject == ""


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("change", "detail"),
    [
        ({"body": "b" * 20_001}, "payload.body: string_too_long"),
        ({"body": ""}, "payload.body: string_too_short"),
        ({"body": " \n\t "}, "payload.body: string_too_short"),
        ({"source_key": ""}, "payload.source_key: string_too_short"),
        ({"source_key": "k" * 201}, "payload.source_key: string_too_long"),
        ({"from_address": ""}, "payload.from_address: string_too_short"),
        ({"from_address": "f" * 321}, "payload.from_address: string_too_long"),
        ({"subject": "s" * 501}, "payload.subject: string_too_long"),
        ({"received_date": "10 March 2025"}, "payload.received_date: date_format"),
        ({"association_id": str(uuid4())}, "payload.association_id: extra_forbidden"),
    ],
)
def test_an_email_that_breaks_a_rule_is_refused(
    inbox: Inbox, change: dict[str, str], detail: str
) -> None:
    """A body of 20,001 characters, an empty body, an empty source key and
    every other length out of bounds end `validation_error`, and nothing is
    stored."""
    before = InboundEmail.objects.count()
    outcome = run_command(
        "receive_invoice_email", {**inbox.email(), **change}, inbox.admin
    )
    assert (outcome.outcome, outcome.error_code, outcome.detail) == (
        "rejected_invalid",
        "validation_error",
        detail,
    )
    assert InboundEmail.objects.count() == before


@pytest.mark.django_db
def test_the_longest_email_fits(inbox: Inbox) -> None:
    """A body of exactly 20,000 characters, a source key of 200, a sender
    of 320 and a subject of 500 are taken."""
    outcome = run_command(
        "receive_invoice_email",
        {
            "source_key": "k" * 200,
            "received_date": "2025-03-10",
            "from_address": "f" * 320,
            "subject": "s" * 500,
            "body": "b" * 20_000,
        },
        inbox.admin,
    )
    assert outcome.outcome == "executed" and outcome.result is not None
    assert len(InboundEmail.objects.get(pk=outcome.result["email_id"]).body) == 20_000


@pytest.mark.django_db
@pytest.mark.parametrize("escaped", [False, True])
def test_the_largest_email_fits_in_a_request(inbox: Inbox, escaped: bool) -> None:
    """Over HTTP, a body of 20,000 four-byte characters ends `executed`,
    sent as themselves, which is about 85,000 bytes, and sent with each one
    escaped, which is about 250,000."""
    body = "\U0001f600" * 20_000
    request = json.dumps(
        {
            "idempotency_key": uuid4().hex,
            "payload": {**inbox.email(), "body": body},
        },
        ensure_ascii=escaped,
    )
    size = len(request.encode())
    assert (240_000 < size < 260_000) if escaped else (80_000 < size < 90_000)
    response = inbox.world.client("admin").post(
        "/api/commands/receive_invoice_email", request
    )
    assert response.status_code == 200, response.content[:300]
    answer = response.json()
    assert answer["outcome"] == "executed"
    assert InboundEmail.objects.get(pk=answer["result"]["email_id"]).body == body


@pytest.mark.django_db
def test_who_may_take_an_email_in(inbox: Inbox) -> None:
    """An admin, a manager and an accountant get `executed`; a read-only
    user gets `denied_permission`; in process and over HTTP."""
    world = inbox.world
    for role in ROLES:
        outcome = run_command(
            "receive_invoice_email", inbox.email(), world.actors[role]
        )
        expected = (
            ("executed", None)
            if role in AGENT_ROLE_TABLE["receive_invoice_email"]
            else ("denied_permission", "forbidden")
        )
        assert (outcome.outcome, outcome.error_code) == expected, role
        response = post_command(
            world.client(role), "receive_invoice_email", inbox.email()
        )
        assert response.status_code == (200 if expected[0] == "executed" else 403), role


@pytest.mark.django_db
def test_an_agent_that_takes_an_email_in_only_proposes_it(inbox: Inbox) -> None:
    """Taking an email in is an ordinary command: at the default level an
    agent's call becomes a proposal, and no email is stored."""
    before = InboundEmail.objects.count()
    outcome = run_command("receive_invoice_email", inbox.email(), inbox.world.agent)
    assert outcome.outcome == "proposed"
    assert InboundEmail.objects.count() == before


# --- A1-7: log_invoice_coding ----------------------------------------------------


def _needs_person(inbox: Inbox, email_id: UUID, **change: Any) -> dict[str, Any]:
    return {
        "email_id": str(email_id),
        "agent_id": str(inbox.world.company.agent_id),
        "outcome": "needs_person",
        "disposition": "declined",
        "proposal_id": None,
        "reason": "no association is named",
        "model": "stand-in",
        "prompt_version": "stand-in",
        "input_tokens": 0,
        "output_tokens": 0,
        "cache_read_tokens": 0,
        "cache_write_tokens": 0,
        **change,
    }


@pytest.mark.django_db
def test_only_the_system_logs_a_coding(inbox: Inbox) -> None:
    """`log_invoice_coding` ends `denied_permission` for every staff role,
    in process and over HTTP, and for an agent with the command's level at
    `off`, at `suggest` and at `auto`, with no proposal created; and
    `executed` for the system actor. A second coding of one email ends
    `already_coded`."""
    world = inbox.world
    email_id = inbox.take_in()
    payload = _needs_person(inbox, email_id)
    before = table_counts()
    denied = ("denied_permission", "forbidden")

    for role in ROLES:
        outcome = run_command("log_invoice_coding", payload, world.actors[role])
        assert (outcome.outcome, outcome.error_code) == denied, role
        response = post_command(world.client(role), "log_invoice_coding", payload)
        assert response.status_code == 403, role
        assert response.json()["outcome"] == "denied_permission"

    # The payload validator refuses a level for a control command, so the
    # rows that try to open the door are inserted through the ORM.
    setting = AutonomySetting.objects.create(
        company_id=inbox.company_id, command_name="log_invoice_coding", level="off"
    )
    for level in ("off", "suggest", "auto"):
        setting.level = level
        setting.save(update_fields=["level"])
        outcome = run_command("log_invoice_coding", payload, world.agent)
        assert (outcome.outcome, outcome.error_code) == denied, level
        assert outcome.result is None
    setting.delete()

    # Nothing but audit entries came of any of it.
    calls = 2 * len(ROLES) + 3
    assert table_counts() == {**before, "audit_entry": before["audit_entry"] + calls}
    assert not InvoiceCoding.objects.filter(email_id=email_id).exists()
    assert Proposal.objects.count() == before["proposal"]

    system = system_actor(inbox.company_id)
    logged = run_command("log_invoice_coding", payload, system)
    assert logged.outcome == "executed" and logged.result is not None
    coding = InvoiceCoding.objects.get(pk=logged.result["coding_id"])
    assert (
        coding.email_id,
        coding.agent_id,
        coding.outcome,
        coding.disposition,
        coding.proposal_id,
        coding.reason,
        coding.model,
        coding.prompt_version,
    ) == (
        email_id,
        world.company.agent_id,
        "needs_person",
        "declined",
        None,
        "no association is named",
        "stand-in",
        "stand-in",
    )
    entry = audit_entry_of(logged)
    assert (entry.actor_type, entry.actor_id, entry.association_id) == (
        "system",
        None,
        None,
    )

    second = run_command(
        "log_invoice_coding", {**payload, "reason": "another reason"}, system
    )
    assert (second.outcome, second.error_code) == ("rejected_invalid", "already_coded")
    assert InvoiceCoding.objects.filter(email_id=email_id).count() == 1


@pytest.mark.django_db
def test_a_logged_coding_keeps_its_proposal_and_its_tokens(inbox: Inbox) -> None:
    """A coding whose outcome is `proposed` names its proposal, and the
    four token counts are stored as given."""
    email_id = inbox.take_in()
    proposal_id = inbox.world.pending_proposal()
    logged = run_command(
        "log_invoice_coding",
        _needs_person(
            inbox,
            email_id,
            outcome="proposed",
            disposition="coded",
            proposal_id=str(proposal_id),
            reason=None,
            model="claude-opus-5-5",
            prompt_version="v1",
            input_tokens=120,
            output_tokens=80,
            cache_read_tokens=900,
            cache_write_tokens=7,
        ),
        system_actor(inbox.company_id),
    )
    assert logged.outcome == "executed" and logged.result is not None
    coding = InvoiceCoding.objects.get(pk=logged.result["coding_id"])
    assert (coding.outcome, coding.disposition, coding.proposal_id, coding.reason) == (
        "proposed",
        "coded",
        proposal_id,
        None,
    )
    assert (
        coding.input_tokens,
        coding.output_tokens,
        coding.cache_read_tokens,
        coding.cache_write_tokens,
        coding.model,
        coding.prompt_version,
    ) == (120, 80, 900, 7, "claude-opus-5-5", "v1")


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("change", "detail"),
    [
        ({"outcome": "proposed"}, "payload: disposition_not_of_outcome"),
        ({"disposition": "coded"}, "payload: disposition_not_of_outcome"),
        (
            {"outcome": "proposed", "disposition": "coded", "reason": None},
            "payload: proposal_not_of_outcome",
        ),
        ({"proposal_id": "PROPOSAL"}, "payload: proposal_not_of_outcome"),
        ({"reason": None}, "payload: reason_not_of_outcome"),
        (
            {
                "outcome": "proposed",
                "disposition": "coded",
                "proposal_id": "PROPOSAL",
            },
            "payload: reason_not_of_outcome",
        ),
        ({"reason": ""}, "payload.reason: string_too_short"),
        ({"reason": "r" * 501}, "payload.reason: string_too_long"),
        ({"outcome": "approved"}, "payload.outcome: literal_error"),
        ({"disposition": "guessed"}, "payload.disposition: literal_error"),
        ({"input_tokens": -1}, "payload.input_tokens: greater_than_equal"),
        ({"output_tokens": "7"}, "payload.output_tokens: int_type"),
        ({"model": ""}, "payload.model: string_too_short"),
        ({"prompt_version": ""}, "payload.prompt_version: string_too_short"),
    ],
)
def test_a_coding_whose_fields_do_not_go_together_is_refused(
    inbox: Inbox, change: dict[str, Any], detail: str
) -> None:
    """The payload itself refuses a coding whose proposal, reason and
    disposition do not go with its outcome, before the database is asked."""
    email_id = inbox.take_in()
    if change.get("proposal_id") == "PROPOSAL":
        change = {**change, "proposal_id": str(inbox.world.pending_proposal())}
    outcome = run_command(
        "log_invoice_coding",
        _needs_person(inbox, email_id, **change),
        system_actor(inbox.company_id),
    )
    assert (outcome.outcome, outcome.error_code, outcome.detail) == (
        "rejected_invalid",
        "validation_error",
        detail,
    )
    assert not InvoiceCoding.objects.filter(email_id=email_id).exists()


@pytest.mark.django_db
def test_a_coding_cannot_name_another_companys_rows(
    two_companies: TwoCompanies,
) -> None:
    """With ids of company B, the system actor of company A gets `not_found`
    for the email, the agent and the proposal alike, and no row of B
    changes."""
    a, b = two_companies.a, two_companies.b
    set_company(a.id)
    system = Actor.system(a.id)
    email_id = UUID(
        executed(
            "receive_invoice_email",
            {
                "source_key": "cross:1",
                "received_date": "2025-03-10",
                "from_address": "billing@example.com",
                "subject": "Invoice",
                "body": "An invoice",
            },
            system,
        )["email_id"]
    )
    own = {
        "email_id": str(email_id),
        "agent_id": str(a.agent_id),
        "outcome": "needs_person",
        "disposition": "declined",
        "reason": "no association is named",
        "model": "stand-in",
        "prompt_version": "stand-in",
        "input_tokens": 0,
        "output_tokens": 0,
        "cache_read_tokens": 0,
        "cache_write_tokens": 0,
    }
    proposed = {
        **own,
        "outcome": "proposed",
        "disposition": "coded",
        "reason": None,
    }
    crossings = [
        {**own, "email_id": str(b.email_id)},
        {**own, "agent_id": str(b.agent_id)},
        {**proposed, "proposal_id": str(b.proposal_id)},
    ]
    for payload in crossings:
        outcome = run_command("log_invoice_coding", payload, system)
        assert (outcome.outcome, outcome.error_code) == (
            "rejected_invalid",
            "not_found",
        )
    assert InvoiceCoding.objects.count() == 1
    set_company(b.id)
    assert InvoiceCoding.objects.count() == 1
    assert InboundEmail.objects.count() == 2
