"""The three commands that came with the agent that reads the photographs
(docs/specs/m4-7-2-photograph-reading.md, "Commands", and criterion 23):
`log_photograph_reading` and `log_closing_proposal`, which only the
system actor may call, and `record_photograph_looked_at`, a person's
word.

Who may call each, what each refuses, what is not valid, and the rows
each writes, held to the spec's tables value by value. Every test is
rolled back, and every row is made through a command.
"""

import datetime
import itertools
import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.actor import CommandContext
from actions.execute import CommandOutcome, autonomy_level
from actions.models import AutonomySetting, Proposal
from actions.registry import CONTROL_COMMANDS, registered_commands
from actions.tests.world import ROLES, World, audit_entry_of, table_counts
from conftest import TwoCompanies, run_command
from inspections.models import (
    READING_DISPOSITIONS,
    READING_OUTCOMES,
    PhotographLook,
    PhotographReading,
    PhotographReadingProposal,
    PhotographReadingRule,
    ViolationClosingProposal,
)
from inspections.tests.readings_support import (
    OUTCOME_OF,
    REASON,
    approve,
    log_closing,
    log_reading,
    look,
    propose_closing,
    propose_finding,
    reading_payload,
    reject,
    rules_held,
)
from inspections.tests.support import (
    LAWN,
    LOG_CLOSING,
    LOG_READING,
    LOOKED_AT,
    READING_COMMANDS,
    READING_TABLES,
    TRASH,
    VEHICLES,
    WITHDRAW,
    added,
    close_as_withdrawn,
    inspection_rows,
    png,
    record_finding,
    record_rule,
    run_sql,
    start_round,
    system,
)
from ledger.tests.actors import system_actor
from tenancy.context import set_company

# The id of no row.
MISSING = "01960000-0000-7000-8000-00000000dead"
DIGEST = "0123456789abcdef" * 4
# A person's look, as this file calls the command.
LOOK = LOOKED_AT


@dataclass
class Walk:
    """What a call of each of the three needs, made anew for each call:
    the lawn's rule and the vehicles' in force, once, and then a day, a
    round, a home, a photograph and a violation of its own."""

    world: World
    _days: Iterator[int] = field(default_factory=lambda: itertools.count())

    def __post_init__(self) -> None:
        record_rule(self.world, LAWN)
        record_rule(self.world, VEHICLES, section_number="2")

    def day(self) -> str:
        """A day no earlier call took."""
        day = datetime.date(2026, 1, 1) + datetime.timedelta(days=next(self._days))
        return day.isoformat()

    def photograph(self, unit_id: UUID | None = None) -> UUID:
        """A photograph nothing uses, of a home of its own, or of the
        home given, in a round of its own: a file of its own too."""
        round_id = start_round(self.world, self.day())
        content = png(tail=f"photograph {self.world.number()}".encode())
        return added(
            system(self.world), round_id, unit_id or self.world.fresh_unit(), content
        )

    def violation(self) -> tuple[UUID, UUID, UUID]:
        """An open violation of the lawn with one sighting, and a later
        photograph of its home: the violation, the home and that
        photograph."""
        unit_id = self.world.fresh_unit()
        found = record_finding(self.world, self.photograph(unit_id))
        return UUID(found["violation_id"]), unit_id, self.photograph(unit_id)


def _state() -> tuple[dict[str, list[tuple[Any, ...]]], dict[str, int]]:
    """Every row of the fifteen tables, and the row count of every
    table."""
    rows = inspection_rows()
    assert set(READING_TABLES) < set(rows) and len(rows) == 15
    return rows, table_counts()


def _stored_only_its_entry(
    before: tuple[dict[str, list[tuple[Any, ...]]], dict[str, int]],
) -> None:
    rows, counts = before
    assert _state() == (rows, {**counts, "audit_entry": counts["audit_entry"] + 1})


def _ended(outcome: CommandOutcome, how: str, code: str | None) -> None:
    assert (outcome.outcome, outcome.error_code) == (how, code), outcome


def _not_valid(outcome: CommandOutcome, said: str) -> None:
    """The call was refused as not valid, and the detail names the rule
    that was broken or the field that was."""
    _ended(outcome, "rejected_invalid", "validation_error")
    assert outcome.detail is not None and said in outcome.detail, (said, outcome)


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


def _levels(world: World) -> list[tuple[str | None, UUID | None]]:
    """No level, and each of the three, for the company and for the
    association."""
    levels: list[tuple[str | None, UUID | None]] = [(None, None)]
    for stored in ("off", "suggest", "auto"):
        levels += [(stored, None), (stored, world.association_id)]
    return levels


def _closing(walk: Walk) -> dict[str, Any]:
    """A payload `log_closing_proposal` is carried out with: a violation,
    a later photograph of its home, and the fixture's agent's proposal to
    close the one from the other."""
    world = walk.world
    violation_id, _, photograph_id = walk.violation()
    return {
        "violation_id": str(violation_id),
        "photograph_id": str(photograph_id),
        "agent_id": str(world.company.agent_id),
        "proposal_id": str(propose_closing(world, violation_id, photograph_id)),
    }


# --- What the registry says -------------------------------------------------------


def test_the_registry_holds_the_three_commands() -> None:
    """protects=the three commands are what the spec says of them: the
    two records are the system's alone, with no staff role and a name
    among the control commands, and a look is an admin's or a manager's,
    closed to an agent's carrying out;
    fails_when=one of the three is missing from the package or has
    another module; a record allows a staff role or is no control
    command; the look allows another role than admin and manager, is open
    to agents at `auto`, or is a control command; or one moves money;
    no_claim=what the registry says; what a call does is in the tests
    below.
    """
    commands = registered_commands()
    assert sorted(READING_COMMANDS) == [
        "log_closing_proposal",
        "log_photograph_reading",
        "record_photograph_looked_at",
    ]
    for name in READING_COMMANDS:
        command = commands[name]
        assert command.name == name
        assert command.__module__ == f"inspections.commands.{name}"
        assert command.moves_money is False, name
    for name in (LOG_READING, LOG_CLOSING):
        assert commands[name].permission_roles == frozenset(), name
        assert name in CONTROL_COMMANDS, name
    assert commands[LOOK].permission_roles == {"admin", "manager"}
    assert commands[LOOK].agent_may_execute is False
    assert LOOK not in CONTROL_COMMANDS
    assert READING_OUTCOMES == ("nothing_found", "proposed", "needs_person")
    assert tuple(OUTCOME_OF) == READING_DISPOSITIONS
    assert len(READING_DISPOSITIONS) == 12


# --- Only the system actor logs ---------------------------------------------------


@pytest.mark.django_db
@pytest.mark.parametrize("command", [LOG_READING, LOG_CLOSING])
def test_only_the_system_actor_logs_what_the_agent_did(
    world: World, command: str
) -> None:
    """protects=the record of what the agent read and of what its runner
    proposed is the system's: no person and no agent can write one,
    whatever level is set, so a card of the agent counts nothing an agent
    or a person said of itself;
    fails_when=a call of the command by a staff member of any of the four
    roles, or by an agent with no level set or at `off`, `suggest` or
    `auto` for the company or for the association, ends as anything but
    `denied_permission` with `forbidden`, or stores anything but its
    audit entry, a proposal among it; or the system actor's call with the
    same payload is not carried out;
    no_claim=one agent; the levels are written by raw SQL, since
    `set_autonomy_level` takes none for a control command.
    """
    walk = Walk(world)

    def payload() -> dict[str, Any]:
        if command == LOG_CLOSING:
            return _closing(walk)
        return reading_payload(world, walk.photograph())

    assert set(ROLES) == {"admin", "manager", "accountant", "read_only"}
    for role in ROLES:
        sent = payload()
        before = _state()
        _ended(
            run_command(command, sent, world.actors[role]),
            "denied_permission",
            "forbidden",
        )
        _stored_only_its_entry(before)
    for level, scope in _levels(world):
        _set_level(world, command, level, scope)
        assert autonomy_level(world.association_id, command) == (level or "suggest")
        sent = payload()
        before = _state()
        outcome = run_command(command, sent, world.agent)
        _ended(outcome, "denied_permission", "forbidden")
        assert outcome.result is None, (level, scope)
        _stored_only_its_entry(before)
        entry = audit_entry_of(outcome)
        assert (entry.command_name, entry.actor_type, entry.proposal_id) == (
            command,
            "agent",
            None,
        )
        # The same payload is the system's to carry out.
        assert run_command(command, sent, system(world)).outcome == "executed"
    assert not Proposal.objects.filter(command_name=command).exists()


# --- log_photograph_reading -------------------------------------------------------


@pytest.mark.django_db
def test_a_reading_is_logged_as_the_table_has_it(world: World) -> None:
    """protects=a reading is the agent's record that it looked: one row
    with what it made of the photograph, a row for each rule line it was
    held against, with the digest of the words that were sent, and a row
    for each finding it led to;
    fails_when=the system actor's call is not carried out; its result
    holds anything but the reading's id; the row of `photograph_reading`
    does not hold, to the value, the photograph, the agent, the outcome,
    the disposition, how many rule lines were sent, the digits read, the
    reason, the model, the fixed text's name and the four token counts;
    the rows of `photograph_reading_rule` are not one for each line, with
    its kind, its line and its digest, or those of
    `photograph_reading_proposal` not one for each proposal, with its
    kind; a row of another table of the fifteen is written; or the entry
    stands under another association than the photograph's;
    no_claim=two readings: one that proposed two findings, with a number
    read and token counts, and one that handed its photograph to a
    person, with a reason and no proposal.
    """
    walk = Walk(world)
    photograph_id = walk.photograph()
    lines = rules_held(world.association_id)
    assert [line["kind"] for line in lines] == [LAWN, VEHICLES]
    proposals = {
        kind: propose_finding(world, photograph_id, kind) for kind in (LAWN, VEHICLES)
    }
    payload = reading_payload(
        world,
        photograph_id,
        "read_findings",
        number_seen="0616",
        model="claude-opus-5-5",
        prompt_version="v1",
        input_tokens=700,
        output_tokens=80,
        cache_read_tokens=3_000,
        cache_write_tokens=12,
        proposals=[
            {"kind": kind, "proposal_id": str(proposal_id)}
            for kind, proposal_id in proposals.items()
        ],
    )
    rows, counts = _state()
    outcome = run_command(LOG_READING, payload, system(world))
    _ended(outcome, "executed", None)
    assert outcome.result is not None and set(outcome.result) == {"reading_id"}
    reading_id = UUID(outcome.result["reading_id"])
    assert audit_entry_of(outcome).association_id == world.association_id

    reading = PhotographReading.objects.get(pk=reading_id)
    assert (
        reading.company_id,
        reading.photograph_id,
        reading.agent_id,
        reading.outcome,
        reading.disposition,
        reading.rules_sent,
        reading.number_seen,
        reading.reason,
        reading.model,
        reading.prompt_version,
        reading.input_tokens,
        reading.output_tokens,
        reading.cache_read_tokens,
        reading.cache_write_tokens,
    ) == (
        world.company.id,
        photograph_id,
        world.company.agent_id,
        "proposed",
        "read_findings",
        2,
        "0616",
        None,
        "claude-opus-5-5",
        "v1",
        700,
        80,
        3_000,
        12,
    )
    assert sorted(
        PhotographReadingRule.objects.filter(reading_id=reading_id).values_list(
            "company_id", "kind", "rule_id", "text_sha256"
        )
    ) == sorted(
        (world.company.id, line["kind"], UUID(line["rule_id"]), line["text_sha256"])
        for line in lines
    )
    assert sorted(
        PhotographReadingProposal.objects.filter(reading_id=reading_id).values_list(
            "company_id", "kind", "proposal_id"
        )
    ) == sorted(
        (world.company.id, kind, proposal_id) for kind, proposal_id in proposals.items()
    )
    after_rows, after_counts = _state()
    gained = {
        table: len(after_rows[table]) - len(rows[table])
        for table in after_rows
        if len(after_rows[table]) != len(rows[table])
    }
    assert gained == {
        "photograph_reading": 1,
        "photograph_reading_rule": 2,
        "photograph_reading_proposal": 2,
    }
    assert after_counts == {
        **counts,
        **{table: counts[table] + more for table, more in gained.items()},
        "command_result": counts["command_result"] + 1,
        "audit_entry": counts["audit_entry"] + 1,
    }

    # One that handed its photograph to a person: a reason, no proposal,
    # nothing read of a number, and no token.
    other = walk.photograph()
    declined = PhotographReading.objects.get(
        pk=log_reading(world, other, "declined", reason="  A hedge hides the yard. ")
    )
    assert (
        declined.outcome,
        declined.disposition,
        declined.number_seen,
        # A payload's texts lose the white space at their ends.
        declined.reason,
        declined.model,
        declined.input_tokens,
    ) == ("needs_person", "declined", None, "A hedge hides the yard.", "stand-in", 0)
    assert not PhotographReadingProposal.objects.filter(reading_id=declined.id).exists()
    assert PhotographReadingRule.objects.filter(reading_id=declined.id).count() == 2


@pytest.mark.django_db
@pytest.mark.parametrize("disposition", READING_DISPOSITIONS)
def test_each_disposition_goes_with_its_outcome_and_no_other(
    world: World, disposition: str
) -> None:
    """protects=the spec's table of a reading: the outcome is
    `nothing_found` exactly for `read_nothing` and `proposed` exactly for
    `read_findings`, and each of the ten others hands the photograph to a
    person;
    fails_when=a reading of the disposition is not carried out with the
    outcome the table gives it, or the row does not hold the two; or it
    is carried out, or refused as anything but not valid, with either of
    the two other outcomes, whatever reason and proposals are sent with
    it; or a disposition that is none of the twelve is taken;
    no_claim=each of the twelve with each of the three outcomes; a
    reading that proposed names one proposal, and one that needs a person
    a reason.
    """
    walk = Walk(world)
    right = OUTCOME_OF[disposition]

    def sent(outcome: str) -> dict[str, Any]:
        photograph_id = walk.photograph()
        proposals = []
        if outcome == "proposed":
            proposal_id = propose_finding(world, photograph_id)
            proposals = [{"kind": LAWN, "proposal_id": str(proposal_id)}]
        return reading_payload(
            world,
            photograph_id,
            disposition,
            outcome=outcome,
            reason=REASON if outcome == "needs_person" else None,
            proposals=proposals,
        )

    for outcome in READING_OUTCOMES:
        payload = sent(outcome)
        before = _state()
        ended = run_command(LOG_READING, payload, system(world))
        if outcome == right:
            _ended(ended, "executed", None)
            assert ended.result is not None
            row = PhotographReading.objects.get(pk=ended.result["reading_id"])
            assert (row.outcome, row.disposition) == (right, disposition)
        else:
            _not_valid(ended, "disposition_not_of_outcome")
            _stored_only_its_entry(before)
    # A thirteenth is no disposition.
    odd = {**reading_payload(world, walk.photograph()), "disposition": "looked"}
    _not_valid(run_command(LOG_READING, odd, system(world)), "disposition")


@pytest.mark.django_db
def test_a_reading_that_breaks_a_rule_of_its_payload_is_not_valid(
    world: World,
) -> None:
    """protects=a reading's row says one thing: a reason exactly when a
    person must look, as many rule lines as were sent, one for a kind, a
    proposal only of a kind that was sent and only where the reading
    proposed or was blocked, and each value in the form its column has;
    fails_when=a payload that breaks one of these, alone, is carried out
    or is refused as anything but not valid with the rule's name, or
    stores anything but its audit entry; or one of the payloads at an
    edge, written beside it, is not carried out: a reason of 500
    characters, a number of 20 digits or of one, the three rule lines in
    force, a reading that was blocked with the proposal made before it
    was, and one with no rule line at all;
    no_claim=each payload differs from one that is carried out in the
    one value written here. A reading held against six rule lines, the
    most since the kinds are six, is test_six_kinds.py's.
    """
    walk = Walk(world)
    record_rule(world, TRASH)
    lines = rules_held(world.association_id)
    assert [line["kind"] for line in lines] == [LAWN, TRASH, VEHICLES]
    lawn, trash, vehicles = lines

    def refused(said: str, disposition: str = "read_nothing", **changed: Any) -> None:
        photograph_id = changed.pop("on", None) or walk.photograph()
        payload = reading_payload(world, photograph_id, disposition, **changed)
        before = _state()
        _not_valid(run_command(LOG_READING, payload, system(world)), said)
        _stored_only_its_entry(before)

    def taken(disposition: str = "read_nothing", **changed: Any) -> PhotographReading:
        photograph_id = changed.pop("on", None) or walk.photograph()
        return PhotographReading.objects.get(
            pk=log_reading(world, photograph_id, disposition, **changed)
        )

    def proposal(photograph_id: UUID, kind: str = LAWN) -> dict[str, str]:
        return {
            "kind": kind,
            "proposal_id": str(propose_finding(world, photograph_id, kind)),
        }

    # A reason exactly when a person must look, of 1 to 500 characters.
    refused("reason_not_of_outcome", reason="Nothing was found.")
    refused("reason_not_of_outcome", "declined", reason=None)
    refused("reason", "declined", reason="")
    refused("reason", "declined", reason="   ")
    refused("reason", "declined", reason="r" * 501)
    assert len(taken("declined", reason="r" * 500).reason or "") == 500

    # The digits read: 1 to 20 of 0 to 9, or none.
    for number in ("", "12a", "1 2", "-12", "12.0", "٣", "1" * 21):
        refused("number_seen", number_seen=number)
    assert taken(number_seen="0").number_seen == "0"
    assert taken(number_seen="0" * 20).number_seen == "0" * 20

    # As many rule lines as were sent, six at most, one for a kind.
    refused("rules_not_as_sent", rules_sent=2)
    refused("rules_not_as_sent", rules=[lawn], rules_sent=2)
    refused("rules_not_as_sent", rules=[lawn, lawn])
    refused("rules_sent", rules_sent=7)
    refused("rules_sent", rules_sent=-1)
    refused(
        "rules",
        rules=[lawn, trash, vehicles, lawn, trash, vehicles, lawn],
        rules_sent=7,
    )
    refused("kind", rules=[{**lawn, "kind": "fence"}])
    for digest in (DIGEST.upper(), DIGEST[:-1], DIGEST + "0", "g" * 64, ""):
        refused("text_sha256", rules=[{**lawn, "text_sha256": digest}])
    assert taken().rules_sent == 3
    assert taken(rules=[]).rules_sent == 0

    # A proposal is of a kind that was sent, one for a kind.
    photograph_id = walk.photograph()
    refused(
        "proposals_not_of_rules",
        "read_findings",
        on=photograph_id,
        rules=[lawn],
        proposals=[proposal(photograph_id, VEHICLES)],
    )
    photograph_id = walk.photograph()
    refused(
        "proposals_not_of_rules",
        "read_findings",
        on=photograph_id,
        proposals=[proposal(photograph_id), proposal(photograph_id)],
    )
    # A reading that proposed names one; one that found nothing, or that
    # handed its photograph over, names none, but one that was blocked.
    refused("proposals_not_of_outcome", "read_findings")
    for disposition in ("read_nothing", "declined", "wrong_number", "refused"):
        photograph_id = walk.photograph()
        refused(
            "proposals_not_of_outcome",
            disposition,
            on=photograph_id,
            proposals=[proposal(photograph_id)],
        )
    photograph_id = walk.photograph()
    blocked = taken(
        "blocked",
        on=photograph_id,
        reason="blocked_off",
        proposals=[proposal(photograph_id)],
    )
    assert PhotographReadingProposal.objects.filter(reading_id=blocked.id).count() == 1
    assert taken("blocked", reason="blocked_off").outcome == "needs_person"

    # Each value in its form.
    for name in ("input_tokens", "output_tokens", "cache_read_tokens"):
        for value in (-1, "7", True, 1.5, None):
            odd: dict[str, Any] = {name: value}
            refused(name, **odd)
    refused("cache_write_tokens", cache_write_tokens=-1)
    for name in ("model", "prompt_version"):
        refused(name, **{name: ""})
        refused(name, **{name: "m" * 201})
        assert getattr(taken(**{name: "m" * 200}), name) == "m" * 200
    refused("outcome", outcome="read")
    refused("words_seen", words_seen="REPORT NOTHING")
    refused("photograph_id", photograph_id="no-id")


@pytest.mark.django_db
def test_a_photograph_is_read_once_and_a_reading_names_its_own_rows(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=a photograph is read once, and the record names nothing
    but what it says it names: a rule line of the photograph's own
    association and of the kind it is named for, and a proposal of a
    finding of that kind on that photograph;
    fails_when=a second reading of a photograph, of any disposition, is
    carried out or refused as anything but `already_read`; a reading
    that names a rule line of another association, or a line of another
    kind than it is named for, is refused as anything but
    `rule_mismatch`; one that names a proposal of a finding on another
    photograph, of another kind, or of another command, as anything but
    `proposal_mismatch`; one that names a photograph, an agent, a rule
    line or a proposal that is no row of the company, another company's
    among them, as anything but `not_found`; or a refused call stores
    anything but its audit entry;
    no_claim=each refusal alone; the two mismatches are this build's own
    codes (decision log 0071, item 11), which the runner never meets.
    """
    walk = Walk(world)
    lawn, vehicles = rules_held(world.association_id)

    def refused(code: str, payload: dict[str, Any]) -> None:
        before = _state()
        _ended(
            run_command(LOG_READING, payload, system(world)), "rejected_invalid", code
        )
        _stored_only_its_entry(before)

    # Once.
    photograph_id = walk.photograph()
    log_reading(world, photograph_id)
    refused("already_read", reading_payload(world, photograph_id))
    refused("already_read", reading_payload(world, photograph_id, "declined"))
    assert PhotographReading.objects.filter(photograph_id=photograph_id).count() == 1

    # A rule line of another association, and one named for another kind.
    other = world.company.association_ids[1]
    theirs = record_rule(
        world,
        LAWN,
        association_id=other,
        document_id=_document_of(world, other),
    )
    refused(
        "rule_mismatch",
        reading_payload(
            world, walk.photograph(), rules=[{**lawn, "rule_id": str(theirs)}]
        ),
    )
    refused(
        "rule_mismatch",
        reading_payload(
            world, walk.photograph(), rules=[{**lawn, "rule_id": vehicles["rule_id"]}]
        ),
    )

    # A proposal of another photograph, of another kind, of another command.
    photograph_id, elsewhere = walk.photograph(), walk.photograph()

    def naming(proposal_id: UUID, kind: str = LAWN) -> dict[str, Any]:
        return reading_payload(
            world,
            photograph_id,
            "read_findings",
            proposals=[{"kind": kind, "proposal_id": str(proposal_id)}],
        )

    refused("proposal_mismatch", naming(propose_finding(world, elsewhere)))
    refused(
        "proposal_mismatch", naming(propose_finding(world, photograph_id, VEHICLES))
    )
    violation_id, _, later = walk.violation()
    refused("proposal_mismatch", naming(propose_closing(world, violation_id, later)))
    refused("proposal_mismatch", naming(world.pending_proposal()))
    # The photograph's own, of the kind: carried out.
    own = propose_finding(world, photograph_id)
    assert run_command(LOG_READING, naming(own), system(world)).outcome == "executed"

    # A row that is none of the company's.
    theirs_too = two_companies.b
    for changed in (
        {"photograph_id": MISSING},
        {"agent_id": MISSING},
        {"agent_id": str(theirs_too.agent_id)},
        {"rules": [{**lawn, "rule_id": MISSING}]},
    ):
        refused("not_found", reading_payload(world, walk.photograph(), **changed))
    for proposal_id in (MISSING, str(theirs_too.proposal_id)):
        refused(
            "not_found",
            reading_payload(
                world,
                walk.photograph(),
                "read_findings",
                proposals=[{"kind": LAWN, "proposal_id": proposal_id}],
            ),
        )


def _document_of(world: World, association_id: UUID) -> UUID:
    """A document of another association of the company, made up here."""
    result = run_command(
        "record_document",
        {
            "association_id": str(association_id),
            "kind": "rules",
            "title": "Rules of Alder Association 2",
            "effective_date": "2021-06-01",
            "sections": [
                {
                    "number": "1",
                    "heading": "Lawns",
                    "body": "The owner of a home keeps its lawn mown.",
                }
            ],
        },
        world.admin,
    )
    assert result.outcome == "executed" and result.result is not None, result
    return UUID(result.result["document_id"])


# --- log_closing_proposal ---------------------------------------------------------


@pytest.mark.django_db
def test_a_proposed_closing_is_logged_once_for_a_photograph(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=a closing is proposed from a photograph once, and the
    record names the proposal to close that violation from that
    photograph and no other, so that a rejected closing is not proposed
    again from the same picture and the agent's card counts its own;
    fails_when=the system actor's call is not carried out, its result
    holds anything but the row's id, or the row does not hold the
    violation, the photograph, the agent and the proposal; a row of
    another of the fifteen tables is written; a second record for the
    violation and the photograph, with another proposal, is refused as
    anything but `already_proposed`; a record for another photograph of
    the home is refused; one that names a proposal to close another
    violation, a proposal from another photograph, or a proposal of
    another command, is refused as anything but `proposal_mismatch`; one
    that names a row that is none of the company's as anything but
    `not_found`; or a refused call stores anything but its audit entry;
    no_claim=the proposals are the fixture's agent's own; the mismatch
    is this build's own code (decision log 0071, item 11).
    """
    walk = Walk(world)
    payload = _closing(walk)
    violation_id, photograph_id = payload["violation_id"], payload["photograph_id"]
    rows, counts = _state()
    outcome = run_command(LOG_CLOSING, payload, system(world))
    _ended(outcome, "executed", None)
    assert outcome.result is not None
    assert set(outcome.result) == {"closing_proposal_id"}
    assert audit_entry_of(outcome).association_id == world.association_id
    row = ViolationClosingProposal.objects.get(pk=outcome.result["closing_proposal_id"])
    assert (
        row.company_id,
        str(row.violation_id),
        str(row.photograph_id),
        row.agent_id,
        str(row.proposal_id),
    ) == (
        world.company.id,
        violation_id,
        photograph_id,
        world.company.agent_id,
        payload["proposal_id"],
    )
    after_rows, after_counts = _state()
    assert {
        table: len(after_rows[table]) - len(rows[table]) for table in after_rows
    } == {
        **dict.fromkeys(after_rows, 0),
        "violation_closing_proposal": 1,
    }
    assert after_counts == {
        **counts,
        "violation_closing_proposal": counts["violation_closing_proposal"] + 1,
        "command_result": counts["command_result"] + 1,
        "audit_entry": counts["audit_entry"] + 1,
    }

    def refused(code: str, sent: dict[str, Any]) -> None:
        before = _state()
        _ended(run_command(LOG_CLOSING, sent, system(world)), "rejected_invalid", code)
        _stored_only_its_entry(before)

    # Once for the violation and the photograph, whatever the proposal:
    # the first was rejected, and a second was made from the same picture.
    assert reject(world, payload["proposal_id"]).outcome == "executed"
    again = propose_closing(world, violation_id, photograph_id)
    refused("already_proposed", {**payload, "proposal_id": str(again)})
    # Another photograph of the home is another closing.
    unit_id = ViolationClosingProposal.objects.get(pk=row.id).violation.unit_id
    another = walk.photograph(unit_id)
    log_closing(
        world, violation_id, another, propose_closing(world, violation_id, another)
    )

    # A proposal that is not one to close this violation from this
    # photograph.
    fresh = _closing(walk)
    other = _closing(walk)
    refused("proposal_mismatch", {**fresh, "proposal_id": other["proposal_id"]})
    second_photograph = walk.photograph()
    refused("proposal_mismatch", {**fresh, "photograph_id": str(second_photograph)})
    refused(
        "proposal_mismatch",
        {
            **fresh,
            "proposal_id": str(
                propose_finding(world, UUID(fresh["photograph_id"]), LAWN)
            ),
        },
    )
    refused(
        "proposal_mismatch", {**fresh, "proposal_id": str(world.pending_proposal())}
    )
    for name, value in (
        ("violation_id", MISSING),
        ("photograph_id", MISSING),
        ("agent_id", str(two_companies.b.agent_id)),
        ("proposal_id", str(two_companies.b.proposal_id)),
    ):
        refused("not_found", {**fresh, name: value})
    for name in ("violation_id", "photograph_id", "agent_id", "proposal_id"):
        left_out = {key: value for key, value in fresh.items() if key != name}
        before = _state()
        _not_valid(run_command(LOG_CLOSING, left_out, system(world)), name)
        _stored_only_its_entry(before)
    # As it stands it is carried out.
    assert run_command(LOG_CLOSING, fresh, system(world)).outcome == "executed"


# --- record_photograph_looked_at --------------------------------------------------


@pytest.mark.django_db
def test_an_admin_and_a_manager_mark_a_photograph_and_no_other_role(
    world: World,
) -> None:
    """protects=criterion 23: a look is a person's word, stored under
    that person: an admin and a manager mark a photograph as looked at,
    and an accountant and a read-only member do not;
    fails_when=an admin's or a manager's call is not carried out, its
    result holds anything but the look's id, the row does not hold the
    photograph, that staff member and the note as it was given, with the
    white space at its ends removed, or a row of another of the fifteen
    tables is written; or an accountant's or a read-only member's call
    ends as anything but `denied_permission` with `forbidden`, or stores
    anything but its audit entry;
    no_claim=a photograph of its own for each call, that nothing uses.
    """
    walk = Walk(world)
    for role in ROLES:
        photograph_id = walk.photograph()
        rows, counts = _state()
        outcome = run_command(
            LOOK,
            {"photograph_id": str(photograph_id), "note": f"  Looked, as {role}. "},
            world.actors[role],
        )
        if role not in ("admin", "manager"):
            _ended(outcome, "denied_permission", "forbidden")
            _stored_only_its_entry((rows, counts))
            continue
        _ended(outcome, "executed", None)
        assert outcome.result is not None and set(outcome.result) == {"look_id"}
        assert audit_entry_of(outcome).association_id == world.association_id
        row = PhotographLook.objects.get(pk=outcome.result["look_id"])
        assert (row.company_id, row.photograph_id, row.staff_user_id, row.note) == (
            world.company.id,
            photograph_id,
            world.staff_ids[role],
            f"Looked, as {role}.",
        )
        after_rows, after_counts = _state()
        assert {
            table: len(after_rows[table]) - len(rows[table]) for table in after_rows
        } == {**dict.fromkeys(after_rows, 0), "photograph_look": 1}
        assert after_counts == {
            **counts,
            "photograph_look": counts["photograph_look"] + 1,
            "command_result": counts["command_result"] + 1,
            "audit_entry": counts["audit_entry"] + 1,
        }
    assert PhotographLook.objects.count() == 2

    # The look names the person who looked, whoever added the photograph:
    # one the manager added, of a file the company holds, is the admin's
    # look when the admin marks it.
    held = png(tail=b"a file the company holds")
    added(system(world), start_round(world, walk.day()), world.fresh_unit(), held)
    by_manager = added(
        world.actors["manager"],
        start_round(world, walk.day()),
        world.fresh_unit(),
        held,
    )
    row = PhotographLook.objects.get(pk=look(world, by_manager))
    assert (row.photograph_id, row.staff_user_id) == (
        by_manager,
        world.staff_ids["admin"],
    )


@pytest.mark.django_db
def test_an_agent_proposes_a_look_and_no_more_and_the_system_is_refused(
    world: World,
) -> None:
    """protects=criterion 23 and inspection rule 2: a reading is never a
    person's look: an agent's call is proposed, at `suggest` and at
    `auto` alike, and blocked at `off`, and the system actor, which has
    no staff member to name, is refused as not allowed;
    fails_when=an agent's call ends as anything but `proposed` with no
    level set, at a stored `suggest`, or at an `auto` written for the
    company or for the association, or as anything but `blocked_off` at
    `off`; a proposed call stores anything but its proposal, its stored
    result and its audit entry; a look is written by an agent's call or
    by the system actor's; the system actor's call ends as anything but
    `denied_permission` with `forbidden`; `auto` can be set for the
    command by `set_autonomy_level`; or the proposal a manager approves
    is not carried out as that manager;
    no_claim=one agent; the stored rows of `auto` and of `off` are
    written by raw SQL, around `set_autonomy_level`.
    """
    walk = Walk(world)
    association_id = world.association_id
    assert not AutonomySetting.objects.filter(command_name=LOOK).exists()
    proposed: list[tuple[UUID, UUID]] = []
    for level, scope, ending in (
        (None, None, "proposed"),
        ("suggest", None, "proposed"),
        ("auto", None, "proposed"),
        ("auto", association_id, "proposed"),
        ("off", None, "blocked_off"),
        ("off", association_id, "blocked_off"),
    ):
        _set_level(world, LOOK, level, scope)
        assert autonomy_level(association_id, LOOK) == (level or "suggest")
        photograph_id = walk.photograph()
        rows, counts = _state()
        outcome = run_command(
            LOOK, {"photograph_id": str(photograph_id), "note": ""}, world.agent
        )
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
        if made:
            assert outcome.result is not None
            proposed.append((UUID(outcome.result["proposal_id"]), photograph_id))
    assert not PhotographLook.objects.exists()

    # `auto` cannot be set for the command.
    _set_level(world, LOOK, None)
    for scope_of in ({}, {"association_id": str(association_id)}):
        _not_valid(
            run_command(
                "set_autonomy_level",
                {**scope_of, "command_name": LOOK, "level": "auto"},
                world.admin,
            ),
            "",
        )

    # The system actor has no staff member to name.
    photograph_id = walk.photograph()
    before = _state()
    _ended(
        run_command(
            LOOK,
            {"photograph_id": str(photograph_id), "note": ""},
            system_actor(world.company.id),
        ),
        "denied_permission",
        "forbidden",
    )
    _stored_only_its_entry(before)

    # A proposed look a manager approves is that manager's.
    proposal_id, photograph_id = proposed[0]
    assert approve(world, proposal_id, world.actors["manager"]).outcome == "executed"
    row = PhotographLook.objects.get(photograph_id=photograph_id)
    assert row.staff_user_id == world.staff_ids["manager"]
    assert PhotographLook.objects.count() == 1


@pytest.mark.django_db
def test_a_photograph_is_marked_once_and_a_withdrawn_one_never(world: World) -> None:
    """protects=criterion 23: a photograph is marked as looked at once,
    whatever its state, and a withdrawn photograph, which is shown to
    nobody, is not marked at all;
    fails_when=a look at a withdrawn photograph is refused as anything
    but `withdrawn`; a second look, by the same person or by another, as
    anything but `already_looked_at`; `withdrawn` is not asked first; a
    refused call stores anything but its audit entry; a photograph that
    holds a finding, one whose finding was taken back, one the agent
    read, or one a proposal waits on is not marked; a note of 300
    characters is not taken or one of 301 is; a payload with no note is
    not marked with an empty one; or a photograph that is no row of the
    company is answered anything but `not_found`;
    no_claim=the refusals each alone and the two together; the lock on
    the home is the next test's.
    """
    walk = Walk(world)

    def marked(photograph_id: UUID, **sent: Any) -> CommandOutcome:
        return run_command(
            LOOK, {"photograph_id": str(photograph_id), **sent}, world.admin
        )

    def refused(code: str, photograph_id: UUID, actor_role: str = "admin") -> None:
        before = _state()
        outcome = run_command(
            LOOK,
            {"photograph_id": str(photograph_id), "note": "Again."},
            world.actors[actor_role],
        )
        _ended(outcome, "rejected_invalid", code)
        _stored_only_its_entry(before)

    def withdrawn(photograph_id: UUID) -> None:
        ended = run_command(
            WITHDRAW,
            {"photograph_id": str(photograph_id), "why": "Added by mistake."},
            world.admin,
        )
        assert ended.outcome == "executed", ended

    # Once, by anybody.
    once = walk.photograph()
    look(world, once, "Nothing to record.")
    refused("already_looked_at", once)
    refused("already_looked_at", once, "manager")
    assert PhotographLook.objects.filter(photograph_id=once).count() == 1

    # A withdrawn photograph, marked before or not.
    gone = walk.photograph()
    withdrawn(gone)
    refused("withdrawn", gone)
    withdrawn(once)
    refused("withdrawn", once)

    # Whatever its state.
    with_finding = walk.photograph()
    record_finding(world, with_finding)
    taken_back = walk.photograph()
    close_as_withdrawn(world, record_finding(world, taken_back)["violation_id"])
    read = walk.photograph()
    log_reading(world, read)
    handed_over = walk.photograph()
    log_reading(world, handed_over, "declined")
    waited_on = walk.photograph()
    propose_finding(world, waited_on)
    for photograph_id in (with_finding, taken_back, read, handed_over, waited_on):
        assert marked(photograph_id, note="").outcome == "executed", photograph_id

    # A note is at most 300 characters, and none is an empty one.
    assert marked(walk.photograph(), note="n" * 300).outcome == "executed"
    too_long = walk.photograph()
    before = _state()
    _not_valid(marked(too_long, note="n" * 301), "note")
    _stored_only_its_entry(before)
    without = walk.photograph()
    assert marked(without).outcome == "executed"
    assert PhotographLook.objects.get(photograph_id=without).note == ""
    before = _state()
    _ended(marked(UUID(MISSING), note=""), "rejected_invalid", "not_found")
    _stored_only_its_entry(before)
    _not_valid(marked(walk.photograph(), note="", looked_at="2025-03-12"), "looked_at")


@pytest.mark.django_db
def test_a_look_and_the_two_records_take_the_homes_lock_first(world: World) -> None:
    """protects=a look, a reading and the record of a proposed closing of
    one home run one after the other, as the runner's write is: each
    handler takes the home's lock before it asks what it refuses;
    fails_when=a handler sends no statement that reads the home's row
    for an update, locks more than that one row, or reads a withdrawal,
    a look, a reading or a record of a proposed closing before it holds
    the lock;
    no_claim=each handler is run by itself, outside the action layer, in
    one transaction; the photograph's or the violation's own row is read
    before the lock, since it names the home.
    """
    lock = re.compile(r"\bFOR (NO KEY )?UPDATE\b")
    walk = Walk(world)
    commands = registered_commands()
    set_company(world.company.id)
    for name, payload, actor, deciding in (
        (
            LOOK,
            {"photograph_id": str(walk.photograph()), "note": ""},
            world.admin,
            ("inspection_photograph_withdrawal", "photograph_look"),
        ),
        (
            LOG_READING,
            reading_payload(world, walk.photograph()),
            system(world),
            ("photograph_reading",),
        ),
        (LOG_CLOSING, _closing(walk), system(world), ("violation_closing_proposal",)),
    ):
        command = commands[name]
        valid = command.Payload.model_validate(payload)
        ctx = CommandContext(
            actor=actor, company_id=world.company.id, request_id=uuid4()
        )
        with CaptureQueriesContext(connection) as captured:
            command.handle(valid, ctx)
        statements = [query["sql"] for query in captured.captured_queries]
        locking = [index for index, sql in enumerate(statements) if lock.search(sql)]
        assert len(locking) == 1, (name, statements)
        assert 'FROM "unit"' in statements[locking[0]], name
        asked = [
            index
            for index, sql in enumerate(statements)
            if any(f'"{table}"' in sql for table in deciding)
        ]
        assert len(asked) >= len(deciding), (name, statements)
        assert locking[0] < min(asked), (name, statements)
