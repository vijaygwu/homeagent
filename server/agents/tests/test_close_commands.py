"""`log_close_preparation` (CD-6): only the system runs it, and it refuses
each of its four cases."""

from typing import Any
from uuid import UUID, uuid4

import pytest

from actions.registry import CONTROL_COMMANDS, get_command
from actions.tests.world import World, table_counts
from agents.close_sheet import sha256_of
from agents.models import ClosePreparation
from agents.tests.close_support import (
    JANUARY,
    SEVEN,
    Desk,
    build_desk,
    preparations,
    proposals_of,
)
from conftest import executed, run_command
from ledger.tests.actors import system_actor
from ledger.tests.books import new_books
from ledger.tests.closing import close
from tenancy.context import set_company

LOG = "log_close_preparation"


def _needs_person(desk: Desk, **fields: Any) -> dict[str, Any]:
    return {
        "association_id": str(desk.association_id),
        "period": JANUARY,
        "number": 1,
        "outcome": "needs_person",
        "reason": "not_tied",
        "steps": [],
        **fields,
    }


def _proposed(desk: Desk) -> list[dict[str, str]]:
    """The seven steps of the desk's close, each proposed by the fixture's
    agent, as the log keeps them."""
    sheet_steps = [
        ("match_bank_statement", {"statement_id": str(desk.operating_statement)}),
        (
            "record_bank_item",
            {"bank_line_id": str(desk.line(desk.operating_statement, 4))},
        ),
        ("reconcile_bank_account", {"statement_id": str(desk.operating_statement)}),
        ("match_bank_statement", {"statement_id": str(desk.reserve_statement)}),
        (
            "record_bank_item",
            {"bank_line_id": str(desk.line(desk.reserve_statement, 2))},
        ),
        ("reconcile_bank_account", {"statement_id": str(desk.reserve_statement)}),
        (
            "close_period",
            {"association_id": str(desk.association_id), "period": JANUARY},
        ),
    ]
    assert [command for command, _ in sheet_steps] == SEVEN
    return [
        {"command": command, "proposal_id": str(desk.world.propose(command, payload))}
        for command, payload in sheet_steps
    ]


def _prepared(desk: Desk, steps: list[dict[str, str]], **fields: Any) -> dict[str, Any]:
    sheet = desk.sheet()
    return {
        "association_id": str(desk.association_id),
        "period": JANUARY,
        "number": 1,
        "outcome": "prepared",
        "steps": steps,
        "sheet": sheet.hashed,
        "figures_sha256": sheet.figures_sha256,
        **fields,
    }


def _refused(world: World, payload: dict[str, Any], code: str) -> None:
    """The system's call ends `rejected_invalid` with that code, and leaves
    an audit entry and nothing else."""
    before = table_counts()
    outcome = run_command(LOG, payload, system_actor(world.company.id))
    assert (outcome.outcome, outcome.error_code) == ("rejected_invalid", code), outcome
    assert table_counts() == {**before, "audit_entry": before["audit_entry"] + 1}


@pytest.mark.django_db
def test_only_the_system_logs_a_preparation(world: World) -> None:
    """protects=what the close agent did is recorded by the system and by
    nothing else: no person and no agent can write a preparation;
    fails_when=a staff member of any role or an agent is let through, or
    the command is no control command;
    no_claim=the fixture's agent stands for every agent; the close agent
    itself is tried in the runner's test.
    """
    desk = build_desk(world)
    assert LOG in CONTROL_COMMANDS
    assert get_command(LOG).permission_roles == frozenset()
    assert get_command(LOG).moves_money is False
    before = table_counts()
    callers = [*world.actors.values(), world.agent]
    for actor in callers:
        denied = run_command(LOG, _needs_person(desk), actor)
        assert (denied.outcome, denied.error_code) == (
            "denied_permission",
            "forbidden",
        ), actor
    assert table_counts() == {
        **before,
        "audit_entry": before["audit_entry"] + len(callers),
    }
    assert preparations(desk.association_id) == []

    # Over HTTP a staff member is refused the same way.
    for role in world.actors:
        response = world.client(role).post(
            f"/api/commands/{LOG}",
            {"idempotency_key": uuid4().hex, "payload": _needs_person(desk)},
        )
        assert response.status_code == 403, role
    set_company(world.company.id)
    assert preparations(desk.association_id) == []

    # The system's call is carried out.
    result = executed(LOG, _needs_person(desk), system_actor(world.company.id))
    (preparation,) = preparations(desk.association_id)
    assert UUID(result["preparation_id"]) == preparation.id
    assert (preparation.outcome, preparation.reason, preparation.number) == (
        "needs_person",
        "not_tied",
        1,
    )
    assert (preparation.steps, preparation.sheet, preparation.figures_sha256) == (
        [],
        None,
        None,
    )


@pytest.mark.django_db
def test_the_log_refuses_its_four_cases(world: World) -> None:
    """protects=a preparation on the desk is of an open month, the only one
    whose steps wait, and what a person approves from it is the close it
    shows;
    fails_when=a preparation is logged for a month the ledger does not
    have or a closed one, beside an open preparation, with a step whose
    proposal is of another command, of another association or already
    decided, with a last step that is not the month's close, or with a
    hash that is not the sheet's;
    no_claim=the system is the only caller, so these checks bind the
    runner alone.
    """
    desk = build_desk(world)
    system = system_actor(world.company.id)
    steps = _proposed(desk)

    # 1. A month the ledger does not have.
    _refused(world, _needs_person(desk, period="2031-01"), "no_period")
    # 2. A closed month.
    closed = new_books(world.admin)
    close(world.admin, closed.association_id, JANUARY)
    _refused(
        world,
        _needs_person(desk, association_id=str(closed.association_id)),
        "period_closed",
    )

    # 4. `proposal_mismatch`, in each of its ways. A proposal of another
    # command: the first step is said to be the reconciliation.
    wrong_command = [{**steps[0], "command": "reconcile_bank_account"}, *steps[1:]]
    _refused(world, _prepared(desk, wrong_command), "proposal_mismatch")
    # A proposal of another association: the first step of another desk.
    other = build_desk(world)
    foreign = _proposed(other)
    _refused(world, _prepared(desk, [foreign[0], *steps[1:]]), "proposal_mismatch")
    # A last step that is not the month's close: no close at all, the close
    # of another association, and the close of another month.
    _refused(world, _prepared(desk, steps[:-1]), "proposal_mismatch")
    _refused(world, _prepared(desk, [*steps[:-1], foreign[-1]]), "proposal_mismatch")
    february = {
        "command": "close_period",
        "proposal_id": str(
            world.propose(
                "close_period",
                {"association_id": str(desk.association_id), "period": "2025-02"},
            )
        ),
    }
    _refused(world, _prepared(desk, [*steps[:-1], february]), "proposal_mismatch")
    # One proposal named twice.
    _refused(world, _prepared(desk, [steps[0], *steps]), "proposal_mismatch")
    # A hash that is not the sheet's, and a sheet that is not the hash's.
    _refused(
        world, _prepared(desk, steps, figures_sha256="0" * 64), "proposal_mismatch"
    )
    changed = {**(desk.sheet().hashed or {}), "entries": 0}
    _refused(world, _prepared(desk, steps, sheet=changed), "proposal_mismatch")
    assert sha256_of(changed) != desk.sheet().figures_sha256
    # A proposal that is already decided: the first step, once rejected.
    decided = _proposed(desk)
    executed("reject_proposal", {"proposal_id": decided[0]["proposal_id"]}, world.admin)
    _refused(world, _prepared(desk, decided), "proposal_mismatch")
    # A proposal that does not exist is not found.
    missing = [{**steps[0], "proposal_id": str(uuid4())}, *steps[1:]]
    _refused(world, _prepared(desk, missing), "not_found")
    assert preparations(desk.association_id) == []

    # What the rules allow goes in.
    result = executed(LOG, _prepared(desk, steps), system)
    (preparation,) = preparations(desk.association_id)
    assert UUID(result["preparation_id"]) == preparation.id
    assert preparation.steps == steps
    assert [proposal.status for proposal in proposals_of(preparation)] == [
        "pending"
    ] * 7
    assert preparation.sheet == desk.sheet().hashed
    assert preparation.figures_sha256 == desk.sheet().figures_sha256

    # 3. The month now has an open preparation: nothing is logged beside
    # it, neither another close nor a month that needs a person.
    again = _prepared(desk, _proposed(desk), number=2)
    _refused(world, again, "already_prepared")
    _refused(world, _needs_person(desk, number=2), "already_prepared")
    # Still open with one step pending and the others rejected.
    for step in steps[1:]:
        executed("reject_proposal", {"proposal_id": step["proposal_id"]}, world.admin)
    _refused(world, _needs_person(desk, number=2), "already_prepared")
    # With no step pending it is open no longer. A number that is taken is
    # refused by the table; the next one goes in.
    executed("reject_proposal", {"proposal_id": steps[0]["proposal_id"]}, world.admin)
    _refused(world, _needs_person(desk, number=1), "duplicate")
    executed(LOG, _needs_person(desk, number=2), system)
    assert [one.number for one in preparations(desk.association_id)] == [1, 2]


@pytest.mark.django_db
def test_a_payload_has_the_fields_of_its_outcome(world: World) -> None:
    """protects=a logged preparation has the fields of its outcome and no
    others: a prepared month has steps, a sheet and its hash, and no
    reason; a month that needs a person has one of the four reasons and
    none of the three;
    fails_when=a payload with a reason outside the four, with a field of
    the other outcome, without one of its own, with a number below 1, with
    a step of a command that is no step of a close, or with a field the
    command does not have is let through to the handler;
    no_claim=the same is held in the database by the table's own test.
    """
    desk = build_desk(world)
    steps = _proposed(desk)
    good = _prepared(desk, steps)
    for payload in (
        _needs_person(desk, reason=None),
        _needs_person(desk, reason="no_statement"),
        _needs_person(desk, steps=steps),
        _needs_person(desk, sheet=good["sheet"]),
        _needs_person(desk, figures_sha256=good["figures_sha256"]),
        _needs_person(desk, number=0),
        _needs_person(desk, outcome="closed"),
        {**good, "reason": "not_tied"},
        {**good, "steps": []},
        {**good, "sheet": None},
        {**good, "figures_sha256": None},
        {**good, "figures_sha256": "abc"},
        {**good, "steps": [{**steps[0], "command": "pay_vendor_bill"}, *steps[1:]]},
        {**good, "note": "an extra field"},
    ):
        _refused(world, payload, "validation_error")
    assert not ClosePreparation.objects.filter(
        association_id=desk.association_id
    ).exists()
