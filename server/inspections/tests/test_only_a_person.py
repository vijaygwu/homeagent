"""A person decides (docs/specs/m4-7-1-inspections.md, "Commands" and
acceptance criterion 9): an agent may propose six of the seven commands
and no more, whatever level is set, and cannot call the seventh,
`add_inspection_photograph`, at all, since a proposal cannot hold bytes.
Of the staff an admin and a manager carry each out, and an accountant and
a read-only member none. The system actor carries out each, which is how
the world's loader records the made-up company's history.

Every call here is made on rows of its own: a home, a round, a
photograph and a violation that no other call has touched.
"""

import datetime
import itertools
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

import pytest

from actions.actor import Actor
from actions.execute import CommandOutcome, autonomy_level
from actions.models import AutonomySetting, Proposal
from actions.registry import CONTROL_COMMANDS, registered_commands
from actions.tests.world import ROLES, World, audit_entry_of, table_counts
from conftest import run_command
from inspections.bytes_beside import beside
from inspections.models import Violation
from inspections.rules import notice_draft
from inspections.tests import files
from inspections.tests.support import (
    ADD,
    CLOSE,
    COMMANDS,
    FINDING,
    INSPECTION_TABLES,
    LAWN,
    NOTICE,
    PROPOSED_ONLY,
    READING_COMMANDS,
    ROUND,
    RULE,
    VEHICLES,
    WITHDRAW,
    add_payload,
    added,
    inspection_rows,
    record_finding,
    record_rule,
    run_sql,
    start_round,
    system,
)

# The seven, written out, in name order as the registry lists them.
SEVEN = (
    "add_inspection_photograph",
    "close_violation",
    "make_violation_notice",
    "record_inspection_finding",
    "record_inspection_rule",
    "start_inspection_round",
    "withdraw_inspection_photograph",
)
# The three the package gained with the agent that reads the photographs
# (docs/specs/m4-7-2-photograph-reading.md), written out the same way: the
# two records only the system actor writes, and a person's look.
THREE_MORE = (
    "log_closing_proposal",
    "log_photograph_reading",
    "record_photograph_looked_at",
)
# The picture of the world in these tests: a file the company holds from
# the system actor, which a staff member may then add again.
WORLD_PICTURE = files.PNG_8_BY_6
# For each command: the table its row goes to, the name of the row's id in
# the result, and the pair of columns that names who carried it out.
ROW_OF = {
    RULE: ("inspection_rule", "rule_id", "recorded_by"),
    ROUND: ("inspection_round", "round_id", "started_by"),
    ADD: ("inspection_photograph", "photograph_id", "added_by"),
    WITHDRAW: ("inspection_photograph_withdrawal", "withdrawal_id", "withdrawn_by"),
    FINDING: ("inspection_finding", "finding_id", "recorded_by"),
    NOTICE: ("violation_notice", "notice_id", "made_by"),
    CLOSE: ("violation_closing", "closing_id", "closed_by"),
}
# The rows of the ten tables a call that is carried out adds.
GAINS = {
    RULE: {"inspection_rule": 1},
    ROUND: {"inspection_round": 1},
    ADD: {"inspection_photograph": 1, "inspection_photograph_image": 1},
    WITHDRAW: {"inspection_photograph_withdrawal": 1},
    FINDING: {"violation": 1, "inspection_finding": 1},
    NOTICE: {"violation_notice": 1, "violation_notice_sighting": 1},
    CLOSE: {"violation_closing": 1},
}


def _never() -> bytes:
    raise AssertionError("the bytes were asked for")


@dataclass
class Walk:
    """What a call of each of the seven needs, made anew for each call:
    the lawn's rule in force and the world's picture held by the company,
    once, and then a day, a round, a home, a photograph and a violation of
    its own for every payload."""

    world: World
    _days: Iterator[int] = field(default_factory=lambda: itertools.count())

    def __post_init__(self) -> None:
        record_rule(self.world, LAWN)
        added(system(self.world), self._round()[0], self._home(), WORLD_PICTURE)

    def _day(self) -> datetime.date:
        """A day no earlier call took."""
        return datetime.date(2026, 1, 1) + datetime.timedelta(days=next(self._days))

    def _round(self) -> tuple[UUID, datetime.date]:
        day = self._day()
        return start_round(self.world, day.isoformat()), day

    def _home(self) -> UUID:
        return self.world.fresh_unit()

    def _photograph(self) -> tuple[UUID, datetime.date]:
        """A photograph nothing uses, of a home of its own in a round of
        its own, added by the system actor: a file of its own too."""
        round_id, day = self._round()
        content = WORLD_PICTURE + day.isoformat().encode()
        return added(system(self.world), round_id, self._home(), content), day

    def _violation(self) -> tuple[UUID, datetime.date]:
        """An open violation of the lawn with one sighting and no notice."""
        photograph_id, day = self._photograph()
        found = record_finding(self.world, photograph_id)
        return UUID(found["violation_id"]), day

    def payload(
        self, command: str, *, with_digest: bool = True
    ) -> tuple[dict[str, Any], bytes | None]:
        """A payload a person's call of the command is carried out with,
        and the bytes that go beside the call, or None. A notice's payload
        holds the digest of the draft a person would have read, unless
        `with_digest` is false, as the system actor's holds none."""
        world = self.world
        if command == RULE:
            return {
                "association_id": str(world.association_id),
                "kind": VEHICLES,
                "document_id": str(world.company.document_id),
                "section_number": "1",
                "pickup_weekday": None,
                "in_force": True,
            }, None
        if command == ROUND:
            return {
                "association_id": str(world.association_id),
                "walked_on": self._day().isoformat(),
            }, None
        if command == ADD:
            round_id, _ = self._round()
            return add_payload(round_id, self._home(), WORLD_PICTURE), WORLD_PICTURE
        if command == WITHDRAW:
            photograph_id, _ = self._photograph()
            return {
                "photograph_id": str(photograph_id),
                "why": "Added by mistake.",
            }, None
        if command == FINDING:
            photograph_id, _ = self._photograph()
            return {
                "photograph_id": str(photograph_id),
                "kind": LAWN,
                "observation": "The front lawn has not been mowed.",
            }, None
        if command == NOTICE:
            violation_id, day = self._violation()
            notice_date = day + datetime.timedelta(days=2)
            cure_by = day + datetime.timedelta(days=16)
            notice: dict[str, Any] = {
                "violation_id": str(violation_id),
                "notice_date": notice_date.isoformat(),
                "cure_by": cure_by.isoformat(),
            }
            if with_digest:
                draft = notice_draft(
                    Violation.objects.get(pk=violation_id), notice_date, cure_by
                )
                notice["letter_sha256"] = draft.letter_sha256
            return notice, None
        assert command == CLOSE
        violation_id, _ = self._violation()
        return {
            "violation_id": str(violation_id),
            "reason": "withdrawn",
            "note": "Recorded by mistake.",
        }, None


def _run(
    command: str, payload: dict[str, Any], sent: bytes | None, actor: Actor
) -> CommandOutcome:
    """Call a command, with the bytes beside the call where it has any."""
    if sent is None:
        return run_command(command, payload, actor)
    with beside(sent):
        return run_command(command, payload, actor)


def _state() -> tuple[dict[str, list[tuple[Any, ...]]], dict[str, int]]:
    """Every row of the ten tables, and the row count of every table."""
    return inspection_rows(), table_counts()


def _set_level(
    world: World, command: str, level: str | None, association_id: UUID | None = None
) -> None:
    """A level for the command written by raw SQL, around
    `set_autonomy_level`, for the company or for one association; or no
    level at all."""
    run_sql("DELETE FROM autonomy_setting WHERE command_name = %s", [command])
    if level is not None:
        run_sql(
            "INSERT INTO autonomy_setting (company_id, association_id, "
            "command_name, level) VALUES (%s, %s, %s, %s)",
            [world.company.id, association_id, command, level],
        )


def test_the_registry_holds_the_seven_commands() -> None:
    """protects=the seven commands are what the spec says of them: each
    for an admin and a manager, none moves money, six closed to an agent's
    carrying out, and the seventh a control command;
    fails_when=a command of the package is missing or one more comes from
    it; one allows another role than admin and manager; one moves money;
    one of the six an agent may propose is open to agents at `auto` or is
    a control command; or `add_inspection_photograph` is no control
    command; or, of the three the package gained since, a record has a
    staff role or is no control command, or a person's look allows another
    role than admin and manager, is open to agents at `auto` or is a
    control command;
    no_claim=what the registry says; what a call does is in the tests
    below, and for the three that came since in the tests of the piece
    that added them.
    """
    from_the_package = {
        name: command
        for name, command in registered_commands().items()
        if command.__module__.startswith("inspections.commands.")
    }
    assert tuple(from_the_package) == tuple(sorted(SEVEN + THREE_MORE))
    assert len(from_the_package) == 10
    assert set(COMMANDS) == set(SEVEN) and set(PROPOSED_ONLY) == set(SEVEN) - {ADD}
    assert set(READING_COMMANDS) == set(THREE_MORE)
    for name in SEVEN:
        command = from_the_package[name]
        assert command.name == name
        assert command.__module__ == f"inspections.commands.{name}"
        assert command.permission_roles == {"admin", "manager"}, name
        assert command.moves_money is False, name
        if name == "add_inspection_photograph":
            assert name in CONTROL_COMMANDS
        else:
            assert command.agent_may_execute is False, name
            assert name not in CONTROL_COMMANDS
    for name in THREE_MORE:
        command = from_the_package[name]
        assert command.name == name
        assert command.__module__ == f"inspections.commands.{name}"
        assert command.moves_money is False, name
        if name == "record_photograph_looked_at":
            assert command.permission_roles == {"admin", "manager"}
            assert command.agent_may_execute is False
            assert name not in CONTROL_COMMANDS
        else:
            # A record of what the agent did: no staff role, and closed to
            # every agent at every level.
            assert command.permission_roles == frozenset(), name
            assert name in CONTROL_COMMANDS


@pytest.mark.django_db
def test_an_agent_cannot_add_a_photograph_at_any_level(world: World) -> None:
    """protects=criterion 9 and inspection rule 2: an agent cannot call
    `add_inspection_photograph` at all, whatever level is set: no
    photograph comes from an agent, and none waits as a proposal, which
    cannot hold bytes;
    fails_when=an agent's call, with a payload a person's call is carried
    out with and bytes beside it, ends as anything but `denied_permission`
    with `forbidden`, with no level set, or at `off`, `suggest` or `auto`
    written for the company or for the association; it stores a proposal,
    a stored result, or a row of the ten tables; or the bytes beside the
    call are asked for;
    no_claim=one agent; the levels are written by raw SQL, since
    `set_autonomy_level` takes none for a control command.
    """
    walk = Walk(world)
    association_id = world.association_id
    levels: list[tuple[str | None, UUID | None]] = [(None, None)]
    for stored in ("off", "suggest", "auto"):
        levels += [(stored, None), (stored, association_id)]
    for level, scope in levels:
        _set_level(world, ADD, level, scope)
        assert autonomy_level(association_id, ADD) == (level or "suggest")
        payload, sent = walk.payload(ADD)
        assert sent is not None
        rows, counts = _state()
        with beside(_never):
            outcome = run_command(ADD, payload, world.agent)
        assert (outcome.outcome, outcome.error_code, outcome.result) == (
            "denied_permission",
            "forbidden",
            None,
        ), (level, scope, outcome)
        assert _state() == (
            rows,
            {**counts, "audit_entry": counts["audit_entry"] + 1},
        ), (level, scope)
        entry = audit_entry_of(outcome)
        assert (entry.command_name, entry.actor_type, entry.proposal_id) == (
            ADD,
            "agent",
            None,
        )
        # The same payload is a person's to carry out.
        assert _run(ADD, payload, sent, world.admin).outcome == "executed"
    assert not Proposal.objects.filter(command_name=ADD).exists()


@pytest.mark.django_db
@pytest.mark.parametrize("command", PROPOSED_ONLY)
def test_an_agent_proposes_each_of_the_other_six_and_no_more(
    world: World, command: str
) -> None:
    """protects=criterion 9 and inspection rule 2: a person records every
    rule line, round, withdrawal, finding, notice and closing: an agent's
    call is proposed, at `suggest` and at `auto` alike, and is blocked at
    `off`, and a proposal holds no row of the ten tables;
    fails_when=an agent's call of the command, with a payload a person's
    call is carried out with, ends as anything but `proposed` with no
    level set, at a stored `suggest`, or at an `auto` written for the
    company or for the association; ends as anything but `blocked_off` at
    `off`; a proposed call stores anything but its proposal, its stored
    result and its audit entry, or a blocked one anything but its audit
    entry; a row of the ten tables is written by either; the proposal
    does not hold the command, the payload and the association, or does
    not wait; or `auto` can be set for the command by `set_autonomy_level`;
    no_claim=one agent; the stored rows of `auto` and of `off` are
    written by raw SQL, around `set_autonomy_level`; what a person's
    approval of such a proposal then does is not shown here.
    """
    walk = Walk(world)
    association_id = world.association_id
    assert not AutonomySetting.objects.filter(command_name=command).exists()

    for level, scope, ending in (
        (None, None, "proposed"),
        ("suggest", None, "proposed"),
        ("auto", None, "proposed"),
        ("auto", association_id, "proposed"),
        ("off", None, "blocked_off"),
        ("off", association_id, "blocked_off"),
    ):
        _set_level(world, command, level, scope)
        assert autonomy_level(association_id, command) == (level or "suggest")
        payload, sent = walk.payload(command)
        assert sent is None
        rows, counts = _state()
        outcome = run_command(command, payload, world.agent)
        assert outcome.outcome == ending, (level, scope, outcome)
        made = 1 if ending == "proposed" else 0
        assert _state() == (
            rows,
            {
                **counts,
                "proposal": counts["proposal"] + made,
                "command_result": counts["command_result"] + made,
                "audit_entry": counts["audit_entry"] + 1,
            },
        ), (level, scope)
        if ending == "blocked_off":
            assert (outcome.error_code, outcome.result) == ("blocked_off", None)
            continue
        assert outcome.result is not None
        assert set(outcome.result) == {"proposal_id"}
        proposal = Proposal.objects.get(pk=outcome.result["proposal_id"])
        assert (
            proposal.command_name,
            proposal.status,
            proposal.association_id,
            proposal.proposed_by_agent_id,
        ) == (command, "pending", association_id, world.agent.id)
        # The proposal holds what the agent sent: every name of the
        # payload as it was, and nothing but an empty value under a name
        # the payload left out.
        stored = dict(proposal.payload)
        assert {name: stored[name] for name in payload} == payload
        left_out = [stored[name] for name in stored if name not in payload]
        assert all(value in (None, "") for value in left_out), stored

    # `auto` cannot be set for the command by the command that sets a
    # level, for the company or for the association.
    _set_level(world, command, None)
    for scope_of in ({}, {"association_id": str(association_id)}):
        not_allowed = run_command(
            "set_autonomy_level",
            {**scope_of, "command_name": command, "level": "auto"},
            world.admin,
        )
        assert (not_allowed.outcome, not_allowed.error_code) == (
            "rejected_invalid",
            "validation_error",
        ), not_allowed
    assert not AutonomySetting.objects.filter(command_name=command).exists()


@pytest.mark.django_db
@pytest.mark.parametrize("command", COMMANDS)
def test_an_admin_and_a_manager_carry_each_out_and_no_other_role(
    world: World, command: str
) -> None:
    """protects=the roles of the seven commands: an admin and a manager
    record what an inspection finds, and an accountant and a read-only
    member change nothing of it;
    fails_when=an admin's or a manager's call of the command, with a
    payload made for that call, is not carried out, stores other rows of
    the ten tables than the command's own, or stores a row that does not
    name that staff member as the one who carried it out; or an
    accountant's or a read-only member's call ends as anything but
    `denied_permission` with `forbidden`, or stores anything but its
    audit entry;
    no_claim=a notice's payload holds the digest of the draft as
    `notice_draft` of inspections/rules.py gives it, which the draft's
    reading hands a page; the photograph a person adds is one the company
    holds from the system actor.
    """
    walk = Walk(world)
    table, result_key, by = ROW_OF[command]
    assert set(ROLES) == {"admin", "manager", "accountant", "read_only"}
    for role in ROLES:
        payload, sent = walk.payload(command)
        rows, counts = _state()
        outcome = _run(command, payload, sent, world.actors[role])
        after_rows, after_counts = _state()
        gained = {
            name: len(after_rows[name]) - len(rows[name]) for name in INSPECTION_TABLES
        }
        if role in ("admin", "manager"):
            assert (outcome.outcome, outcome.error_code) == ("executed", None), (
                role,
                outcome,
            )
            assert gained == {
                name: GAINS[command].get(name, 0) for name in INSPECTION_TABLES
            }, role
            assert outcome.result is not None
            assert run_sql(
                f"SELECT {by}_type, {by}_id FROM {table} WHERE id = %s",
                [outcome.result[result_key]],
            ) == [("staff", world.staff_ids[role])], role
        else:
            assert (outcome.outcome, outcome.error_code, outcome.result) == (
                "denied_permission",
                "forbidden",
                None,
            ), (role, outcome)
            assert (after_rows, after_counts) == (
                rows,
                {**counts, "audit_entry": counts["audit_entry"] + 1},
            ), role


@pytest.mark.django_db
@pytest.mark.parametrize("command", COMMANDS)
def test_the_system_actor_carries_each_out(world: World, command: str) -> None:
    """protects=the world's loader can record the made-up company's
    history, and the release job the demo's: the system actor carries out
    each of the seven commands, a notice with no digest among them;
    fails_when=the system actor's call of the command is not carried out,
    stores other rows of the ten tables than the command's own, or stores
    a row that names anyone, or any type but `system`, as the one who
    carried it out;
    no_claim=one call of each; the loader itself is a later step's.
    """
    walk = Walk(world)
    table, result_key, by = ROW_OF[command]
    payload, sent = walk.payload(command, with_digest=False)
    assert "letter_sha256" not in payload
    rows = inspection_rows()
    outcome = _run(command, payload, sent, system(world))
    assert (outcome.outcome, outcome.error_code) == ("executed", None), outcome
    after = inspection_rows()
    assert {name: len(after[name]) - len(rows[name]) for name in INSPECTION_TABLES} == {
        name: GAINS[command].get(name, 0) for name in INSPECTION_TABLES
    }
    assert outcome.result is not None
    assert run_sql(
        f"SELECT {by}_type, {by}_id FROM {table} WHERE id = %s",
        [outcome.result[result_key]],
    ) == [("system", None)]
    entry = audit_entry_of(outcome)
    assert (entry.command_name, entry.actor_type, entry.actor_id) == (
        command,
        "system",
        None,
    )
