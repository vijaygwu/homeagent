"""The registry, the actor, the error text and the payload hash."""

import dataclasses
import hashlib
import os
import subprocess
import sys
from typing import Any
from uuid import UUID

import pytest

from accounts.models import StaffUser
from actions.actor import Actor, CommandContext
from actions.execute import payload_sha256
from actions.models import Agent
from actions.registry import (
    CONTROL_COMMANDS,
    Command,
    CommandError,
    UnknownCommand,
    error_text,
    get_command,
    payload_error_detail,
    register,
    registered_commands,
    request_error_detail,
)
from actions.tests.world import COMMAND_NAMES, ROLE_TABLE

COMPANY = UUID("01960000-0000-7000-8000-00000000000a")


def test_registry_holds_the_14_commands_and_test_spend() -> None:
    """The 14 commands are registered, plus test_spend under TESTING, each
    under its own name and with the roles of the command table."""
    # The commands of server/actions/commands/. Other apps register their
    # own, and their own tests list them.
    commands = {
        name: command
        for name, command in registered_commands().items()
        if command.__module__.startswith("actions.commands.")
    }
    assert set(commands) == {*COMMAND_NAMES, "test_spend"}
    assert len(COMMAND_NAMES) == 14
    for name, command in commands.items():
        assert command.name == name
    assert {
        n: c.permission_roles for n, c in commands.items() if n != "test_spend"
    } == (ROLE_TABLE)
    assert commands["test_spend"].permission_roles == {"admin"}


def _registered_in_a_fresh_process(testing: bool) -> list[str]:
    """The names of the commands of server/actions/commands/ that a new
    Python process registers at Django start-up."""
    env = {key: value for key, value in os.environ.items() if key != "HA_TESTING"}
    env["DJANGO_SETTINGS_MODULE"] = "homeagent.settings"
    if testing:
        env["HA_TESTING"] = "1"
    script = (
        "import django; django.setup(); "
        "from actions.registry import registered_commands; "
        "print(' '.join(name for name, command in registered_commands().items() "
        "if command.__module__.startswith('actions.commands.')))"
    )
    done = subprocess.run(
        [sys.executable, "-c", script],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    return done.stdout.split()


def test_test_spend_is_registered_only_under_testing() -> None:
    """Outside TESTING the server knows the 14 commands and no test_spend;
    under TESTING it knows test_spend too. Checked in fresh processes,
    because this one has already imported the module."""
    assert _registered_in_a_fresh_process(testing=False) == sorted(COMMAND_NAMES)
    assert _registered_in_a_fresh_process(testing=True) == sorted(
        [*COMMAND_NAMES, "test_spend"]
    )


def test_control_commands_are_the_twenty_four_named() -> None:
    """The control commands are exactly the twenty-four an agent can never
    call: the five of the action layer, the one that logs an agent's coding,
    the one that logs an agent's draft of a lender questionnaire, the one
    that logs an agent's draft of a board report, the one that logs an
    agent's preparation of a month's close, the one that adds an inspection
    photograph, whose bytes come beside its call, the one that logs an
    agent's reading of a photograph, the one that logs a closing its runner
    proposed, the one that logs an agent's draft of a reply to an
    owner's email, the one by which the system asks a question for an
    owner signed in to the portal, the one by which it sends an invoice for
    a vendor signed in to its own, the one by which it sends an answered
    question to the staff for its owner, the one that logs what the
    assistant made of a question, the one by which the system sends an
    architectural request for an owner, the one that logs what an agent
    found for such a request, the one by which a person asks for an
    association's documents to be read, the one that logs what the agent
    read in them, and the three by which a person says how right the invoice
    agent was: a check, the ruling on one, and a mistake found later."""
    assert CONTROL_COMMANDS == {
        "set_autonomy_level",
        "set_spend_cap",
        "create_agent",
        "approve_proposal",
        "reject_proposal",
        "log_invoice_coding",
        "log_questionnaire_draft",
        "log_board_report_draft",
        "log_close_preparation",
        "add_inspection_photograph",
        "log_photograph_reading",
        "log_closing_proposal",
        "log_owner_reply_draft",
        "ask_owner_question",
        "submit_vendor_invoice",
        "ask_for_a_person",
        "log_assistant_reading",
        "submit_architectural_request",
        "log_architectural_reading",
        "request_sheet_reading",
        "log_sheet_reading",
        "check_invoice_coding",
        "settle_invoice_check",
        "report_invoice_mistake",
    }
    assert len(CONTROL_COMMANDS) == 24
    assert CONTROL_COMMANDS <= set(registered_commands())


def test_unknown_command_and_double_registration() -> None:
    """An unregistered name raises UnknownCommand; a name cannot be
    registered twice."""
    with pytest.raises(UnknownCommand):
        get_command("no_such_command")

    class Twice(Command):
        name = "create_vendor"

    with pytest.raises(RuntimeError, match="registered twice"):
        register(Twice)
    assert get_command("create_vendor") is not Twice


def test_actor_constructors() -> None:
    """The three constructors set type, id and company, and nothing else."""
    row_id = UUID("01960000-0000-7000-8000-000000000001")
    staff = Actor.for_staff(StaffUser(id=row_id, company_id=COMPANY))
    agent = Actor.for_agent(Agent(id=row_id, company_id=COMPANY))
    system = Actor.system(COMPANY)
    assert (staff.type, staff.id, staff.company_id) == ("staff", row_id, COMPANY)
    assert (agent.type, agent.id, agent.company_id) == ("agent", row_id, COMPANY)
    assert (system.type, system.id, system.company_id) == ("system", None, COMPANY)
    # Frozen: an actor cannot be turned into another after it is built.
    with pytest.raises(dataclasses.FrozenInstanceError):
        agent.__setattr__("type", "system")

    request_id = UUID("01960000-0000-7000-8000-0000000000ff")
    ctx = CommandContext(system, COMPANY, request_id)
    assert (ctx.actor, ctx.company_id, ctx.request_id) == (system, COMPANY, request_id)


def test_payload_sha256_is_the_hash_of_canonical_json() -> None:
    """The hash is over JSON with sorted keys and compact separators, so key
    order does not matter and any value does."""
    canonical = b'{"email":null,"name":"Green Lawn Co","trade":"landscaping"}'
    expected = hashlib.sha256(canonical).hexdigest()
    payload = {"name": "Green Lawn Co", "trade": "landscaping", "email": None}
    assert payload_sha256(payload) == expected
    assert payload_sha256(dict(reversed(payload.items()))) == expected
    assert payload_sha256({**payload, "trade": "pool"}) != expected
    assert payload_sha256({**payload, "name": "Green Lawn Co "}) != expected


def test_payload_error_detail_prefixes_payload() -> None:
    """In process, every loc starts with `payload`; errors join with `; `
    and carry no input values."""
    errors: list[dict[str, Any]] = [
        {"type": "string_too_short", "loc": ("name",), "msg": "m", "input": "SECRET"},
        {"type": "missing", "loc": ("trade",), "msg": "m", "input": {"k": "SECRET"}},
        {"type": "uuid_parsing", "loc": ("person_ids", 1), "msg": "m", "input": "x"},
        {"type": "no_changes", "loc": (), "msg": "m", "input": {}},
    ]
    detail = payload_error_detail(errors)
    assert detail == (
        "payload.name: string_too_short; payload.trade: missing; "
        "payload.person_ids.1: uuid_parsing; payload: no_changes"
    )
    assert "SECRET" not in detail


def test_request_error_detail_drops_leading_body_segments() -> None:
    """Over HTTP, every leading `body` segment is dropped, so the text is
    the same as in process."""
    errors = [
        {"type": "missing", "loc": ["body", "body", "idempotency_key"], "msg": "m"},
        {
            "type": "string_too_short",
            "loc": ["body", "body", "payload", "name"],
            "msg": "m",
        },
        {"type": "model_attributes_type", "loc": ["body", "body"], "msg": "m"},
        {"type": "missing", "loc": ["body", "payload", "body"], "msg": "m"},
    ]
    assert request_error_detail(errors) == (
        "idempotency_key: missing; payload.name: string_too_short; "
        "body: model_attributes_type; payload.body: missing"
    )


def test_error_text_per_code() -> None:
    """not_found and internal_error have fixed text; any other code is its
    own text, unless the handler gave one."""
    assert error_text("not_found") == "not found"
    assert error_text("internal_error") == "internal error"
    assert error_text("duplicate") == "duplicate"
    assert CommandError("start_not_after_current").detail == "start_not_after_current"
    assert CommandError("not_found").detail == "not found"
    assert CommandError("validation_error", "payload.name: missing").detail == (
        "payload.name: missing"
    )
    assert CommandError("duplicate").code == "duplicate"
