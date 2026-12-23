"""Agents: autonomy levels, spend caps, and the commands they can never call."""

from typing import Any
from uuid import UUID

import pytest

from actions.actor import Actor
from actions.execute import autonomy_level, spend_cap_cents
from actions.models import Agent, AutonomySetting, Proposal, SpendCap
from actions.registry import CONTROL_COMMANDS
from actions.tests.world import World, audit_entry_of, table_counts
from agents.tests.check_rows import one_of_each as one_of_each_of_checks
from architectural.tests.raw_rows import request_row
from assistant.tests.raw_rows import a_login, question_row
from conftest import TwoCompanies, agent_actor, executed, run_command, staff_actor
from correspondence.tests.raw_rows import insert
from onboarding.tests.raw_rows import sheet_request_row
from tenancy.context import set_company
from tenancy.models import Unit, Vendor


def _set_level(world: World, command_name: str, level: str, association: Any) -> None:
    executed(
        "set_autonomy_level",
        {
            "association_id": None if association is None else str(association),
            "command_name": command_name,
            "level": level,
        },
        world.admin,
    )


@pytest.mark.django_db
def test_agent_autonomy_levels(world: World) -> None:
    """protects=off, suggest and auto behave as specified;
    fails_when=a blocked or proposed call changes data, or auto does not
    execute;
    no_claim=in-process agent actor; no HTTP agent path exists.
    """
    association, other_association = world.company.association_ids
    agent = world.agent

    def create_unit(association_id: UUID = association) -> Any:
        payload = {
            **world.valid_payload("create_unit"),
            "association_id": str(association_id),
        }
        return run_command("create_unit", payload, agent), payload

    def units() -> int:
        return Unit.objects.count()

    def pending() -> int:
        return Proposal.objects.filter(status="pending").count()

    units_at_start, pending_at_start = units(), pending()

    # No setting row at all: the default is suggest.
    assert not AutonomySetting.objects.filter(command_name="create_unit").exists()
    outcome, payload = create_unit()
    assert (outcome.outcome, outcome.error_code, outcome.detail) == (
        "proposed",
        None,
        None,
    )
    assert (units(), pending()) == (units_at_start, pending_at_start + 1)
    assert outcome.result is not None
    proposal = Proposal.objects.get(pk=outcome.result["proposal_id"])
    assert (proposal.command_name, proposal.reason, proposal.status) == (
        "create_unit",
        "suggest",
        "pending",
    )
    assert (proposal.association_id, proposal.proposed_by_agent_id) == (
        association,
        agent.id,
    )
    assert proposal.payload == payload
    entry = audit_entry_of(outcome)
    assert (entry.outcome, entry.proposal_id, entry.association_id) == (
        "proposed",
        proposal.id,
        association,
    )
    assert (entry.actor_type, entry.actor_id) == ("agent", agent.id)
    assert (entry.error_code, entry.error_detail) == (None, None)

    # off: blocked, and nothing but the audit entry is written.
    _set_level(world, "create_unit", "off", association)
    before = table_counts()
    outcome, _ = create_unit()
    assert (outcome.outcome, outcome.result) == ("blocked_off", None)
    assert table_counts() == {**before, "audit_entry": before["audit_entry"] + 1}
    assert audit_entry_of(outcome).outcome == "blocked_off"

    # suggest, set explicitly: one more pending proposal and no unit.
    _set_level(world, "create_unit", "suggest", association)
    outcome, _ = create_unit()
    assert outcome.outcome == "proposed"
    assert (units(), pending()) == (units_at_start, pending_at_start + 2)

    # auto: the unit exists and no proposal was made.
    _set_level(world, "create_unit", "auto", association)
    outcome, payload = create_unit()
    assert outcome.outcome == "executed"
    assert outcome.result is not None
    assert Unit.objects.get(pk=outcome.result["unit_id"]).label == payload["label"]
    assert (units(), pending()) == (units_at_start + 1, pending_at_start + 2)
    assert audit_entry_of(outcome).proposal_id is None

    # The association's setting overrides the company's, in both directions.
    _set_level(world, "create_unit", "off", None)
    assert create_unit()[0].outcome == "executed"
    assert create_unit(other_association)[0].outcome == "blocked_off"
    _set_level(world, "create_unit", "auto", None)
    _set_level(world, "create_unit", "off", association)
    assert create_unit()[0].outcome == "blocked_off"
    assert create_unit(other_association)[0].outcome == "executed"

    # create_vendor has no association, so the company-level setting applies.
    def create_vendor() -> Any:
        return run_command("create_vendor", world.valid_payload("create_vendor"), agent)

    vendors = Vendor.objects.count()
    assert create_vendor().outcome == "proposed"
    _set_level(world, "create_vendor", "auto", association)
    assert create_vendor().outcome == "proposed"
    _set_level(world, "create_vendor", "auto", None)
    assert create_vendor().outcome == "executed"
    _set_level(world, "create_vendor", "off", None)
    assert create_vendor().outcome == "blocked_off"
    assert Vendor.objects.count() == vendors + 1

    # An inactive agent is denied whatever the level.
    _set_level(world, "create_vendor", "auto", None)
    Agent.objects.filter(pk=world.company.agent_id).update(is_active=False)
    before = table_counts()
    denied = create_vendor()
    assert (denied.outcome, denied.error_code) == ("denied_permission", "forbidden")
    assert table_counts() == {**before, "audit_entry": before["audit_entry"] + 1}


@pytest.mark.django_db
def test_agent_without_a_row_is_denied(
    world: World, two_companies: TwoCompanies
) -> None:
    """An agent actor whose row is not in the actor's company is denied."""
    ghost = Actor(
        type="agent",
        id=UUID("01960000-0000-7000-8000-00000000dead"),
        company_id=world.company.id,
    )
    outcome = run_command("create_vendor", world.valid_payload("create_vendor"), ghost)
    assert (outcome.outcome, outcome.error_code) == ("denied_permission", "forbidden")

    # Another company's agent, pointed at this company, is no agent here.
    foreign = Actor(
        type="agent", id=two_companies.b.agent_id, company_id=world.company.id
    )
    outcome = run_command(
        "create_vendor", world.valid_payload("create_vendor"), foreign
    )
    assert (outcome.outcome, outcome.error_code) == ("denied_permission", "forbidden")


@pytest.mark.django_db
def test_spend_cap_boundary(world: World) -> None:
    """protects=caps hold at the boundary and fail closed;
    fails_when=an amount above the cap executes, or an amount equal to it
    is held;
    no_claim=uses the test-only `test_spend` command.
    """
    agent = world.agent
    capped, uncapped = world.company.association_ids

    def spend(association_id: UUID, amount: int) -> Any:
        return run_command(
            "test_spend",
            {"association_id": str(association_id), "amount_cents": amount},
            agent,
        )

    # The fixture leaves the agent at auto for test_spend, company-wide.
    assert autonomy_level(capped, "test_spend") == "auto"

    # With no cap row anywhere the cap is zero: any amount above 0 is held.
    # No command removes a cap, so the fixture's row is deleted directly.
    SpendCap.objects.all().delete()
    for amount in (1, 10_000, 10**12):
        held = spend(uncapped, amount)
        assert held.outcome == "held_over_cap", amount
    assert spend(uncapped, 0).outcome == "executed"

    # With a cap of 10,000: equal passes, one cent more is held.
    executed(
        "set_spend_cap",
        {
            "association_id": str(capped),
            "command_name": "test_spend",
            "cap_cents": 10_000,
        },
        world.admin,
    )
    at_cap = spend(capped, 10_000)
    assert (at_cap.outcome, at_cap.result) == ("executed", {"amount_cents": 10_000})

    before = table_counts()
    over = spend(capped, 10_001)
    assert (over.outcome, over.error_code, over.detail) == ("held_over_cap", None, None)
    assert over.result is not None
    proposal = Proposal.objects.get(pk=over.result["proposal_id"])
    assert (proposal.reason, proposal.status, proposal.command_name) == (
        "over_cap",
        "pending",
        "test_spend",
    )
    assert proposal.payload == {"association_id": str(capped), "amount_cents": 10_001}
    assert (proposal.association_id, proposal.proposed_by_agent_id) == (
        capped,
        agent.id,
    )
    entry = audit_entry_of(over)
    assert (entry.outcome, entry.proposal_id) == ("held_over_cap", proposal.id)
    assert table_counts() == {
        **before,
        "audit_entry": before["audit_entry"] + 1,
        "proposal": before["proposal"] + 1,
        "command_result": before["command_result"] + 1,
    }

    # The cap is the association's alone: the other one still has none.
    assert spend(uncapped, 1).outcome == "held_over_cap"

    # At suggest the call is proposed as a suggestion before any cap applies.
    executed(
        "set_autonomy_level",
        {
            "association_id": str(capped),
            "command_name": "test_spend",
            "level": "suggest",
        },
        world.admin,
    )
    suggested = spend(capped, 10_001)
    assert suggested.outcome == "proposed"
    assert suggested.result is not None
    assert Proposal.objects.get(pk=suggested.result["proposal_id"]).reason == "suggest"

    # Staff are not held to the agents' cap.
    staff = run_command(
        "test_spend",
        {"association_id": str(uncapped), "amount_cents": 10**12},
        world.admin,
    )
    assert staff.outcome == "executed"


@pytest.mark.django_db
def test_agent_cannot_call_control_commands(world: World) -> None:
    """protects=an agent cannot change its own limits or approve proposals;
    fails_when=any control command returns anything but `denied_permission`;
    no_claim=none beyond protects.
    """
    agent = world.agent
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
    # The payload validator refuses an autonomy row for a control command,
    # so the rows that try to open the door are inserted through the ORM.
    settings = {
        name: AutonomySetting.objects.create(
            company_id=world.company.id, command_name=name, level="suggest"
        )
        for name in CONTROL_COMMANDS
    }
    # A question of an owner's login of this company, about a home of it: the
    # agent is refused although every row the payload names is there.
    login_id, unit_id = a_login(world.company.id), world.company.unit_ids[0]
    asked = insert(
        "owner_question",
        question_row(
            world.company.id, login_id, world.company.association_ids[0], unit_id
        ),
    )
    # And a request to change that home, which the same holds of.
    change = insert(
        "architectural_request",
        request_row(
            world.company.id, login_id, world.company.association_ids[0], unit_id
        ),
    )
    # And a request to read an association's documents.
    to_read = insert(
        "sheet_request",
        sheet_request_row(
            world.company.id,
            world.company.association_ids[0],
            world.staff_ids["manager"],
            [world.company.document_id],
        ),
    )
    # And a check of what the invoice agent read, with its email.
    checked = one_of_each_of_checks(world.company.id)
    about_a_question = {
        "request_sheet_reading": {
            "association_id": str(world.company.association_ids[0])
        },
        "log_sheet_reading": {
            "request_id": str(to_read),
            "agent_id": str(world.company.agent_id),
            "outcome": "needs_person",
            "disposition": "level_off",
            "model": "stand-in",
            "prompt_version": "stand-in",
            "input_tokens": 0,
            "output_tokens": 0,
            "cache_read_tokens": 0,
            "cache_write_tokens": 0,
        },
        "check_invoice_coding": {
            "email_id": str(checked["inbound_email"]),
            "not_a_bill": True,
            "bill": None,
        },
        "settle_invoice_check": {
            "check_id": str(checked["invoice_check"]),
            "verdict": "agent_right",
        },
        "report_invoice_mistake": {
            "email_id": str(checked["inbound_email"]),
            "fields": ["amount"],
            "note": None,
        },
        "ask_owner_question": {
            "portal_user_id": str(login_id),
            "unit_id": str(unit_id),
            "text": "May I keep a second cat?",
        },
        "ask_for_a_person": {
            "portal_user_id": str(login_id),
            "question_id": str(asked),
        },
        "submit_architectural_request": {
            "portal_user_id": str(login_id),
            "unit_id": str(unit_id),
            "kind": "fence",
            "text": "A cedar fence along the back.",
            "follows_id": None,
        },
        "log_architectural_reading": {
            "request_id": str(change),
            "agent_id": str(world.company.agent_id),
            "outcome": "needs_person",
            "disposition": "level_off",
            "sections_sent": 0,
            "model": "stand-in",
            "prompt_version": "stand-in",
            "input_tokens": 0,
            "output_tokens": 0,
            "cache_read_tokens": 0,
            "cache_write_tokens": 0,
        },
        "log_assistant_reading": {
            "question_id": str(asked),
            "agent_id": str(world.company.agent_id),
            "outcome": "needs_person",
            "disposition": "nothing_picked",
            "codes": ["not_answered"],
            "left_out": [],
            "sections_sent": 0,
            "model": "stand-in",
            "prompt_version": "v1",
            "input_tokens": 0,
            "output_tokens": 0,
            "cache_read_tokens": 0,
            "cache_write_tokens": 0,
        },
    }

    for level in ("off", "suggest", "auto"):
        for name in sorted(CONTROL_COMMANDS):
            setting = settings[name]
            setting.level = level
            setting.save(update_fields=["level"])
            # Valid references: for approval and rejection, a proposal that
            # really is pending.
            payload = about_a_question.get(name) or world.valid_payload(name)
            before = table_counts()
            outcome = run_command(name, payload, agent)
            assert (outcome.outcome, outcome.error_code, outcome.detail) == (
                "denied_permission",
                "forbidden",
                "forbidden",
            ), (name, level)
            assert outcome.result is None
            assert table_counts() == {
                **before,
                "audit_entry": before["audit_entry"] + 1,
            }, (name, level)

    # Nothing the agent tried took effect.
    assert Agent.objects.count() == 1
    assert set(
        AutonomySetting.objects.exclude(command_name__in=CONTROL_COMMANDS).values_list(
            "command_name", "level"
        )
    ) == {("test_spend", "auto")}
    assert list(SpendCap.objects.values_list("command_name", "cap_cents")) == [
        ("test_spend", 10_000)
    ]
    assert not Proposal.objects.exclude(status="pending").exists()


@pytest.mark.django_db
def test_autonomy_and_cap_lookup_order(world: World) -> None:
    """The association's row wins, then the company's row, then the default:
    `suggest` for a level, zero for a cap."""
    first, second = world.company.association_ids
    company_id = world.company.id

    assert autonomy_level(first, "create_unit") == "suggest"
    assert autonomy_level(None, "create_unit") == "suggest"
    assert spend_cap_cents(first, "create_unit") == 0
    assert spend_cap_cents(None, "create_unit") == 0

    AutonomySetting.objects.create(
        company_id=company_id, command_name="create_unit", level="auto"
    )
    SpendCap.objects.create(
        company_id=company_id, command_name="create_unit", cap_cents=500
    )
    assert autonomy_level(first, "create_unit") == "auto"
    assert autonomy_level(None, "create_unit") == "auto"
    assert spend_cap_cents(second, "create_unit") == 500

    AutonomySetting.objects.create(
        company_id=company_id,
        association_id=first,
        command_name="create_unit",
        level="off",
    )
    SpendCap.objects.create(
        company_id=company_id,
        association_id=first,
        command_name="create_unit",
        cap_cents=0,
    )
    assert autonomy_level(first, "create_unit") == "off"
    assert autonomy_level(second, "create_unit") == "auto"
    assert autonomy_level(None, "create_unit") == "auto"
    assert spend_cap_cents(first, "create_unit") == 0
    assert spend_cap_cents(second, "create_unit") == 500
    assert spend_cap_cents(None, "create_unit") == 500

    # A row for another command is not consulted.
    assert autonomy_level(first, "create_person") == "suggest"
    assert spend_cap_cents(first, "create_person") == 0


@pytest.mark.django_db
def test_limits_of_one_company_do_not_reach_another(
    two_companies: TwoCompanies,
) -> None:
    """Company A's autonomy settings and caps mean nothing to B's agent."""
    a, b = two_companies.a, two_companies.b
    set_company(a.id)
    executed(
        "set_autonomy_level",
        {"command_name": "create_person", "level": "auto"},
        staff_actor(a.admin_id),
    )
    set_company(b.id)
    outcome = run_command(
        "create_person", {"full_name": "Birch Person"}, agent_actor(b.agent_id)
    )
    assert outcome.outcome == "proposed"
