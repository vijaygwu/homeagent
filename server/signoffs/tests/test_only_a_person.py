"""Only a person records (R1-9): a review of a reconciliation, a packet
given to the board, its review ratified and an answer sheet sent are each a
person's word. An agent may propose one and no more, whatever level is
set, the system actor is refused as not allowed, and a row names the staff
member who carried the command out.

What the registry says of the four is in test_registry.py; who of the
staff may call each is in the tests of each command.
"""

from typing import Any
from uuid import UUID

import pytest

from actions.execute import autonomy_level
from actions.models import AutonomySetting, Proposal
from actions.tests.world import World, audit_entry_of, table_counts
from conftest import executed, run_command
from ledger.tests.actors import system_actor
from ledger.tests.banking import reconcile
from signoffs.tests.support import (
    COMMANDS,
    GIVEN,
    RATIFIED,
    RESULT_KEYS,
    REVIEW,
    ROLES_OF,
    SENT,
    TABLES,
    finalized_on,
    given_payload,
    made_on,
    ratified_payload,
    review_payload,
    run_sql,
    sent_payload,
    signoff_rows,
)
from signoffs.tests.test_tables import RECORDER

# The day before any packet or sheet of a test was made.
LONG_BEFORE = "2000-01-01"


def _a_new_reconciliation(world: World) -> UUID:
    """One more reconciliation of the fixture's statement, by the system
    actor: the statement's latest, with the stored figures, and with no
    review. Any person of the three roles may review it."""
    result = reconcile(system_actor(world.company.id), world.company.bank_statement_id)
    return UUID(result["reconciliation_id"])


def _payload(world: World, command: str) -> dict[str, Any]:
    """A payload a person's call of the command is carried out with: a
    review of a reconciliation that has none, and a record of the
    fixture's packet or of its answer sheet on the day it was made."""
    company = world.company
    if command == REVIEW:
        return review_payload(_a_new_reconciliation(world))
    if command == GIVEN:
        return given_payload(company.board_packet_id)
    if command == RATIFIED:
        return ratified_payload(company.board_packet_id)
    assert command == SENT
    return sent_payload(company.answer_sheet_id)


def _refused_for_a_person(world: World, command: str) -> tuple[dict[str, Any], str]:
    """A payload a person's call of the command is refused with, by a code
    of the handler's own, and that code: a review of the fixture's
    reconciliation, which the fixture's admin has reviewed, and a day
    before the packet was made or the sheet was finalized."""
    company = world.company
    if command == REVIEW:
        return review_payload(company.reconciliation_id), "already_reviewed"
    if command == GIVEN:
        assert LONG_BEFORE < made_on(company.board_packet_id).isoformat()
        return (
            given_payload(company.board_packet_id, given_on=LONG_BEFORE),
            "given_before_made",
        )
    if command == RATIFIED:
        return (
            ratified_payload(company.board_packet_id, ratified_on=LONG_BEFORE),
            "ratified_before_made",
        )
    assert command == SENT
    assert LONG_BEFORE < finalized_on(company.answer_sheet_id).isoformat()
    return (
        sent_payload(company.answer_sheet_id, sent_on=LONG_BEFORE),
        "sent_before_finalized",
    )


def _state() -> tuple[dict[str, list[tuple[Any, ...]]], dict[str, int]]:
    """Every row of the four tables, and the row count of every table."""
    return signoff_rows(), table_counts()


def _set_level(
    world: World, association_id: UUID | None, command: str, level: str
) -> None:
    """A level for the command written by raw SQL, around
    `set_autonomy_level`, for the company or for one association."""
    run_sql("DELETE FROM autonomy_setting WHERE command_name = %s", [command])
    run_sql(
        "INSERT INTO autonomy_setting (company_id, association_id, command_name, "
        "level) VALUES (%s, %s, %s, %s)",
        [world.company.id, association_id, command, level],
    )


@pytest.mark.django_db
@pytest.mark.parametrize("command", COMMANDS)
def test_only_a_person_records(world: World, command: str) -> None:
    """protects=R1-9 and design rule 2: only a person records one of the
    four, whatever level is set for agents, and the row names the person
    who carried the command out;
    fails_when=an agent's call is carried out at any level, is not
    proposed with no level set or at a stored `auto`, is not blocked at
    Off, or writes a row of the four tables; `auto` can be set for the
    command, for the company or for an association; the system actor's
    call is carried out, ends as anything but `denied_permission` with
    `forbidden`, as when the handler refuses it with a code of its own or
    does not refuse it, or stores anything but its audit entry; a
    read-only member, or a role the command does not allow, can approve an
    agent's proposal of it; or the row a staff member's approval of such a
    proposal writes names anyone but that staff member;
    no_claim=one agent; the stored rows of `auto` and of `off` are written
    by raw SQL, around `set_autonomy_level`.
    """
    company = world.company
    admin, agent = world.admin, world.agent
    table = TABLES[command]
    # The reconciliation, the packet and the answer sheet of the fixture
    # are all of the company's second association.
    association_id = company.association_ids[1]
    payload = _payload(world, command)

    # With no level set the agent's call is proposed, and nothing is
    # stored but the proposal, its stored result and its audit entry.
    assert not AutonomySetting.objects.filter(command_name=command).exists()
    assert autonomy_level(association_id, command) == "suggest"
    rows, counts = _state()
    proposed = run_command(command, payload, agent)
    assert (proposed.outcome, proposed.error_code) == ("proposed", None), proposed
    assert _state() == (
        rows,
        {
            **counts,
            "proposal": counts["proposal"] + 1,
            "command_result": counts["command_result"] + 1,
            "audit_entry": counts["audit_entry"] + 1,
        },
    )
    assert proposed.result is not None
    proposal = Proposal.objects.get(pk=proposed.result["proposal_id"])
    assert (
        proposal.command_name,
        proposal.reason,
        proposal.status,
        proposal.association_id,
    ) == (command, "suggest", "pending", association_id)

    # `auto` cannot be set for the command, for the company or for the
    # association: nothing is stored for either.
    for scope in ({}, {"association_id": str(association_id)}):
        not_allowed = run_command(
            "set_autonomy_level",
            {**scope, "command_name": command, "level": "auto"},
            admin,
        )
        assert (not_allowed.outcome, not_allowed.error_code, not_allowed.detail) == (
            "rejected_invalid",
            "validation_error",
            "payload: level_not_allowed",
        ), (scope, not_allowed)
    assert not AutonomySetting.objects.filter(command_name=command).exists()

    # With a row of `auto` written around that command, for the company
    # and then for the association, the agent's call still ends `proposed`
    # and no row of the four tables is written. At Off it is blocked.
    for scope_id, level, ending in (
        (None, "auto", "proposed"),
        (association_id, "auto", "proposed"),
        (None, "off", "blocked_off"),
    ):
        _set_level(world, scope_id, command, level)
        assert autonomy_level(association_id, command) == level
        rows, counts = _state()
        at_level = run_command(command, payload, agent)
        assert at_level.outcome == ending, (scope_id, level, at_level)
        made = 1 if ending == "proposed" else 0
        assert _state() == (
            rows,
            {
                **counts,
                "proposal": counts["proposal"] + made,
                "command_result": counts["command_result"] + made,
                "audit_entry": counts["audit_entry"] + 1,
            },
        ), (scope_id, level)
    run_sql("DELETE FROM autonomy_setting WHERE command_name = %s", [command])

    # The system actor passes the permission step and is refused by the
    # handler as not allowed, as `approve_proposal` refuses it: the call
    # stores nothing but its audit entry.
    system = system_actor(company.id)
    rows, counts = _state()
    by_system = run_command(command, payload, system)
    assert (by_system.outcome, by_system.error_code, by_system.result) == (
        "denied_permission",
        "forbidden",
        None,
    ), by_system
    assert _state() == (rows, {**counts, "audit_entry": counts["audit_entry"] + 1})
    entry = audit_entry_of(by_system)
    assert (
        entry.command_name,
        entry.outcome,
        entry.error_code,
        entry.actor_type,
        entry.actor_id,
        entry.association_id,
    ) == (command, "denied_permission", "forbidden", "system", None, association_id)
    deciding = run_command(
        "approve_proposal", {"proposal_id": str(proposal.id)}, system
    )
    assert (deciding.outcome, deciding.error_code) == (
        by_system.outcome,
        by_system.error_code,
    )
    assert signoff_rows() == rows

    # Who may not carry the command out may not approve a proposal of it:
    # a read-only member, and for an answer sheet an accountant.
    for role in ("read_only", "accountant", "manager", "admin"):
        if role in ROLES_OF[command]:
            continue
        denied = run_command(
            "approve_proposal", {"proposal_id": str(proposal.id)}, world.actors[role]
        )
        assert (denied.outcome, denied.error_code) == (
            "denied_permission",
            "forbidden",
        ), (role, denied)
    proposal.refresh_from_db()
    assert proposal.status == "pending"
    assert signoff_rows() == rows

    # A manager approves the first proposal: the one row it writes names
    # the manager, and neither the agent that proposed nor anyone else.
    approved = executed(
        "approve_proposal", {"proposal_id": str(proposal.id)}, world.actors["manager"]
    )
    assert approved["status"] == "approved"
    row_id = UUID(approved["result"][RESULT_KEYS[command]])
    after = signoff_rows()
    assert {name: len(found) for name, found in after.items()} == {
        name: len(found) + (1 if name == table else 0) for name, found in rows.items()
    }
    assert run_sql(
        f"SELECT {RECORDER[table]} FROM {table} WHERE id = %s", [row_id]
    ) == [(world.staff_ids["manager"],)]
    assert world.staff_ids["manager"] != company.admin_id


@pytest.mark.django_db
@pytest.mark.parametrize("command", COMMANDS)
def test_the_system_actor_is_refused_before_anything_is_read(
    world: World, command: str
) -> None:
    """protects=R1-9: each handler refuses a caller that is no staff member
    first, before it reads the reconciliation, the packet or the sheet, so
    that the system actor's call always ends as not allowed and never by a
    code that says something of the row;
    fails_when=the system actor's call of a payload a person is refused
    with ends as that person's does, `rejected_invalid` with the handler's
    own code, or is carried out, as when the handler looks at the row
    before it looks at the caller;
    no_claim=one payload for each command, which the admin's call is
    refused with: a second review of one reconciliation, and a day before
    the packet was made or the sheet was finalized.
    """
    payload, code = _refused_for_a_person(world, command)
    rows, counts = _state()
    by_a_person = run_command(command, payload, world.admin)
    assert (by_a_person.outcome, by_a_person.error_code) == (
        "rejected_invalid",
        code,
    ), by_a_person
    by_system = run_command(command, payload, system_actor(world.company.id))
    assert (by_system.outcome, by_system.error_code) == (
        "denied_permission",
        "forbidden",
    ), by_system
    # Neither call stored anything but its audit entry.
    assert _state() == (rows, {**counts, "audit_entry": counts["audit_entry"] + 2})
