"""Test support for what came with the agent that reads the photographs
(docs/specs/m4-7-2-photograph-reading.md): the shortest way to a reading,
a proposed finding, a proposed closing, a decision on either, and a
person's look, each through the command that makes it.

A reading and the record of a proposed closing are logged as the system
actor, as the runner logs them; a proposal is an agent's call, which the
action layer holds; an approval and a rejection are a staff member's.
Nothing here writes a row around a command.

`lines_in_force` and `in_force` give the rule lines in force with their
digests, as `inspections/standing.py` and `inspections/status.py` name
them. The five tables and the three commands' names are those of
`inspections/tests/support.py`.

Not a test module. Every name here is made up.
"""

from typing import Any
from uuid import UUID

from actions.actor import Actor
from actions.execute import CommandOutcome
from actions.tests.world import World
from conftest import agent_actor, executed, run_command
from inspections import standing
from inspections.models import (
    InspectionPhotograph,
    InspectionRule,
    PhotographReadingRule,
)
from inspections.status import HeldAgainst, LineInForce
from inspections.tests.support import (
    CLOSE,
    FINDING,
    LAWN,
    LOG_CLOSING,
    LOG_READING,
    LOOKED_AT,
    READING_TABLES,
    run_sql,
    system,
)

APPROVE = "approve_proposal"
REJECT = "reject_proposal"

# The twelve dispositions with the outcome the table of the spec gives
# each, in the order the runner's check gives them.
OUTCOME_OF = {
    "read_nothing": "nothing_found",
    "read_findings": "proposed",
    "declined": "needs_person",
    "no_number": "needs_person",
    "wrong_number": "needs_person",
    "invalid_answer": "needs_person",
    "refused": "needs_person",
    "truncated": "needs_person",
    "unparsed": "needs_person",
    "too_large": "needs_person",
    "rejected_picture": "needs_person",
    "blocked": "needs_person",
}
# A reason a reading that hands a photograph to a person is logged with.
REASON = "The yard and the driveway cannot be seen."
OBSERVATION = "The front lawn has not been mowed."


def reading_rows(using: str = "default") -> dict[str, list[tuple[Any, ...]]]:
    """Every row of each of the five tables visible to the company that
    is set, by id."""
    return {
        table: run_sql(f"SELECT * FROM {table} ORDER BY id", using=using)
        for table in READING_TABLES
    }


# --- The rule lines in force, with their digests -------------------------------


def lines_in_force(association_id: UUID) -> dict[str, LineInForce]:
    """The rule line of each kind in force for an association, with the
    digest of its words as they stand: what `reading_stands` holds a
    reading to."""
    return standing.lines_in_force(association_id)


def in_force(rule: InspectionRule, text_sha256: str) -> LineInForce:
    """A rule line in force with a digest, written out by a test."""
    return LineInForce(rule=rule, text_sha256=text_sha256)


def rules_held(association_id: UUID) -> list[dict[str, Any]]:
    """The `rules` of a reading's payload for the lines in force now, in
    the order of the kinds: what a runner that read them now would log."""
    return [
        {"kind": kind, "rule_id": str(line.rule.id), "text_sha256": line.text_sha256}
        for kind, line in lines_in_force(association_id).items()
    ]


def held_against(reading_id: UUID) -> dict[str, HeldAgainst]:
    """A reading's rows of `photograph_reading_rule`, by kind."""
    return {
        row.kind: HeldAgainst(
            kind=row.kind, rule_id=row.rule_id, text_sha256=row.text_sha256
        )
        for row in PhotographReadingRule.objects.filter(reading_id=reading_id)
    }


# --- A reading --------------------------------------------------------------------


def reading_payload(
    world: World,
    photograph_id: UUID | str,
    disposition: str = "read_nothing",
    /,
    **changed: Any,
) -> dict[str, Any]:
    """A payload `log_photograph_reading` is carried out with for a
    photograph: the outcome the disposition has, a reason where a person
    must look, the lines in force for the photograph's association as
    they stand, no proposal, the fixture's agent and the stand-in's
    name. `changed` stands in the place of any of it, a name of the
    payload that this function takes by its place among them."""
    association_id = InspectionPhotograph.objects.values_list(
        "round__association_id", flat=True
    ).get(pk=photograph_id)
    outcome = OUTCOME_OF[disposition]
    rules = rules_held(association_id)
    payload: dict[str, Any] = {
        "photograph_id": str(photograph_id),
        "agent_id": str(world.company.agent_id),
        "outcome": outcome,
        "disposition": disposition,
        "rules_sent": len(rules),
        "number_seen": None,
        "reason": REASON if outcome == "needs_person" else None,
        "model": "stand-in",
        "prompt_version": "stand-in",
        "input_tokens": 0,
        "output_tokens": 0,
        "cache_read_tokens": 0,
        "cache_write_tokens": 0,
        "rules": rules,
        "proposals": [],
    }
    payload.update(changed)
    if "rules" in changed and "rules_sent" not in changed:
        payload["rules_sent"] = len(payload["rules"])
    return payload


def log_reading(
    world: World,
    photograph_id: UUID | str,
    disposition: str = "read_nothing",
    /,
    **changed: Any,
) -> UUID:
    """A reading the test needs to be there, logged as the system actor:
    its id."""
    result = executed(
        LOG_READING,
        reading_payload(world, photograph_id, disposition, **changed),
        system(world),
    )
    return UUID(result["reading_id"])


# --- A proposal, and a decision on it ---------------------------------------------


def second_agent(world: World, name: str = "Another agent") -> Actor:
    """One more agent of the world's company, as an actor."""
    result = executed("create_agent", {"name": name}, world.admin)
    return agent_actor(UUID(result["agent_id"]))


def _proposed(name: str, payload: dict[str, Any], agent: Actor) -> UUID:
    outcome = run_command(name, payload, agent)
    assert outcome.outcome == "proposed", outcome
    assert outcome.result is not None
    return UUID(outcome.result["proposal_id"])


def propose_finding(
    world: World,
    photograph_id: UUID | str,
    kind: str = LAWN,
    observation: str = OBSERVATION,
    agent: Actor | None = None,
) -> UUID:
    """A proposal of a finding on a photograph, by the fixture's agent or
    by another: its id. It waits."""
    return _proposed(
        FINDING,
        {
            "photograph_id": str(photograph_id),
            "kind": kind,
            "observation": observation,
        },
        agent or world.agent,
    )


def read_with_findings(
    world: World, photograph_id: UUID | str, kinds: tuple[str, ...] = (LAWN,)
) -> tuple[UUID, dict[str, UUID]]:
    """A reading that proposed a finding of each kind, as the runner
    leaves one: the proposals, each by the fixture's agent, and then the
    reading that names them. The reading's id, and the proposals by
    kind."""
    proposals = {kind: propose_finding(world, photograph_id, kind) for kind in kinds}
    reading_id = log_reading(
        world,
        photograph_id,
        "read_findings",
        proposals=[
            {"kind": kind, "proposal_id": str(proposal_id)}
            for kind, proposal_id in proposals.items()
        ],
    )
    return reading_id, proposals


def closing_payload(
    violation_id: UUID | str, photograph_id: UUID | str, from_readings: bool = True
) -> dict[str, Any]:
    """The payload of a cure by a photograph, as the runner proposes one
    with `from_readings`, or as a person sends one without the field."""
    payload: dict[str, Any] = {
        "violation_id": str(violation_id),
        "reason": "cured",
        "photograph_id": str(photograph_id),
        "note": "",
    }
    if from_readings:
        payload["from_readings"] = True
    return payload


def propose_closing(
    world: World,
    violation_id: UUID | str,
    photograph_id: UUID | str,
    from_readings: bool = True,
    agent: Actor | None = None,
) -> UUID:
    """A proposal to close a violation as put right by a photograph, by
    the fixture's agent or by another: its id. It waits."""
    return _proposed(
        CLOSE,
        closing_payload(violation_id, photograph_id, from_readings),
        agent or world.agent,
    )


def log_closing(
    world: World,
    violation_id: UUID | str,
    photograph_id: UUID | str,
    proposal_id: UUID | str,
) -> UUID:
    """The record that the runner proposed a closing, logged as the
    system actor: its id."""
    result = executed(
        LOG_CLOSING,
        {
            "violation_id": str(violation_id),
            "photograph_id": str(photograph_id),
            "agent_id": str(world.company.agent_id),
            "proposal_id": str(proposal_id),
        },
        system(world),
    )
    return UUID(result["closing_proposal_id"])


def approve(
    world: World, proposal_id: UUID | str, actor: Actor | None = None
) -> CommandOutcome:
    """A staff member's approval of a proposal, however it ends."""
    return run_command(APPROVE, {"proposal_id": str(proposal_id)}, actor or world.admin)


def reject(
    world: World, proposal_id: UUID | str, actor: Actor | None = None
) -> CommandOutcome:
    """A staff member's rejection of a proposal, however it ends."""
    return run_command(REJECT, {"proposal_id": str(proposal_id)}, actor or world.admin)


def approved(world: World, proposal_id: UUID | str) -> dict[str, Any]:
    """An approval the test needs to be carried out: the stored command's
    own result."""
    outcome = approve(world, proposal_id)
    assert outcome.outcome == "executed", outcome
    assert outcome.result is not None
    inner: dict[str, Any] = outcome.result["result"]
    return inner


def rejected(world: World, proposal_id: UUID | str) -> None:
    """A rejection the test needs to be carried out."""
    outcome = reject(world, proposal_id)
    assert outcome.outcome == "executed", outcome


# --- A person's look --------------------------------------------------------------


def look(
    world: World, photograph_id: UUID | str, note: str = "", actor: Actor | None = None
) -> UUID:
    """A look the test needs to be there, by the admin or by another
    staff member: its id."""
    result = executed(
        LOOKED_AT,
        {"photograph_id": str(photograph_id), "note": note},
        actor or world.admin,
    )
    return UUID(result["look_id"])
