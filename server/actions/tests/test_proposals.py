"""Proposals: approval, rejection, and the list staff decide from."""

from typing import Any
from uuid import UUID

import pytest

from accounts.models import StaffUser
from actions.actor import Actor
from actions.models import Proposal
from actions.tests.world import World, audit_entry_of, table_counts
from audit.models import AuditEntry
from conftest import executed, run_command
from tenancy.models import Unit


def _unit_payload(world: World, label: str) -> dict[str, Any]:
    return {
        "association_id": str(world.association_id),
        "label": label,
        "street": "1 Proposal Way",
        "city": "Springfield",
        "postal_code": "00000",
    }


def _status(proposal_id: UUID) -> str:
    return Proposal.objects.values_list("status", flat=True).get(pk=proposal_id)


@pytest.mark.django_db
def test_approve_proposal_flow(world: World) -> None:
    """protects=approval runs the stored command once and is role-checked;
    fails_when=a second approval creates a row, a role outside the stored
    command's roles can approve, or a failed approval leaves the proposal
    non-pending;
    no_claim=sequential approvals only.
    """
    manager = world.actors["manager"]
    accountant = world.actors["accountant"]
    payload = _unit_payload(world, "P1")
    proposal_id = world.propose("create_unit", payload)
    assert not Unit.objects.filter(label="P1").exists()
    audit_before = AuditEntry.objects.count()

    # Approval runs the stored command once.
    approved = run_command(
        "approve_proposal", {"proposal_id": str(proposal_id)}, manager
    )
    assert approved.outcome == "executed"
    unit = Unit.objects.get(label="P1")
    assert approved.result == {
        "proposal_id": str(proposal_id),
        "status": "approved",
        "result": {"unit_id": str(unit.id)},
    }
    proposal = Proposal.objects.get(pk=proposal_id)
    assert (proposal.status, proposal.decided_by_staff_id) == ("approved", manager.id)
    assert proposal.decided_at is not None

    # Two audit entries with one request id: the stored command first, with
    # the approver as its actor, then the approval itself.
    stored, approval = AuditEntry.objects.order_by("occurred_at", "id")[audit_before:]
    assert stored.request_id == approval.request_id
    assert (stored.command_name, stored.outcome, stored.payload) == (
        "create_unit",
        "executed",
        payload,
    )
    assert (stored.actor_type, stored.actor_id) == ("staff", manager.id)
    assert (stored.proposal_id, stored.idempotency_key) == (proposal_id, None)
    assert stored.association_id == world.association_id
    assert (approval.command_name, approval.outcome) == ("approve_proposal", "executed")
    assert (approval.proposal_id, approval.id) == (proposal_id, approved.audit_id)
    assert approval.association_id == world.association_id

    # A second approval, with a new key, is refused and creates nothing.
    before = table_counts()
    again = run_command("approve_proposal", {"proposal_id": str(proposal_id)}, manager)
    assert (again.outcome, again.error_code, again.detail) == (
        "rejected_invalid",
        "proposal_not_pending",
        "proposal_not_pending",
    )
    assert table_counts() == {**before, "audit_entry": before["audit_entry"] + 1}
    assert Unit.objects.filter(label="P1").count() == 1

    # Rejection sets the status and creates nothing.
    rejected_id = world.propose("create_unit", _unit_payload(world, "P2"))
    before = table_counts()
    rejected = run_command(
        "reject_proposal",
        {"proposal_id": str(rejected_id), "reason": "Not this quarter"},
        accountant,
    )
    assert rejected.result == {"proposal_id": str(rejected_id), "status": "rejected"}
    proposal = Proposal.objects.get(pk=rejected_id)
    assert (proposal.status, proposal.decided_by_staff_id) == (
        "rejected",
        accountant.id,
    )
    assert proposal.decided_at is not None
    assert table_counts() == {
        **before,
        "audit_entry": before["audit_entry"] + 1,
        "command_result": before["command_result"] + 1,
    }
    assert not Unit.objects.filter(label="P2").exists()
    rejection = audit_entry_of(rejected)
    # The reason is kept in the audit entry's payload and nowhere else.
    assert rejection.payload == {
        "proposal_id": str(rejected_id),
        "reason": "Not this quarter",
    }
    assert rejection.proposal_id == rejected_id
    # A rejected proposal can be neither approved nor rejected again.
    for name in ("approve_proposal", "reject_proposal"):
        late = run_command(name, {"proposal_id": str(rejected_id)}, manager)
        assert late.error_code == "proposal_not_pending", name
    assert not Unit.objects.filter(label="P2").exists()

    # An accountant may approve, but not a command an accountant cannot run.
    unit_proposal = world.propose("create_unit", _unit_payload(world, "P3"))
    before = table_counts()
    denied = run_command(
        "approve_proposal", {"proposal_id": str(unit_proposal)}, accountant
    )
    assert (denied.outcome, denied.error_code) == ("denied_permission", "forbidden")
    assert _status(unit_proposal) == "pending"
    assert table_counts() == {**before, "audit_entry": before["audit_entry"] + 1}
    assert not Unit.objects.filter(label="P3").exists()

    # The stored command now fails: its label was taken meanwhile. The
    # approval ends with the stored command's outcome and stays pending.
    executed("create_unit", _unit_payload(world, "P3"), world.admin)
    before = table_counts()
    failed = run_command(
        "approve_proposal", {"proposal_id": str(unit_proposal)}, manager
    )
    assert (failed.outcome, failed.error_code, failed.detail) == (
        "rejected_invalid",
        "duplicate",
        "duplicate",
    )
    proposal = Proposal.objects.get(pk=unit_proposal)
    assert (proposal.status, proposal.decided_by_staff_id, proposal.decided_at) == (
        "pending",
        None,
        None,
    )
    # A failed approval writes only its own entry, not one for the stored
    # command.
    assert table_counts() == {**before, "audit_entry": before["audit_entry"] + 1}
    assert Unit.objects.filter(label="P3").count() == 1


@pytest.mark.django_db
def test_approval_rechecks_the_stored_payload_and_references(world: World) -> None:
    """A stored payload that no longer validates, or names a row that is no
    longer there, ends the approval with that error and stays pending."""
    proposal_id = world.propose("create_unit", _unit_payload(world, "S1"))
    proposal = Proposal.objects.get(pk=proposal_id)

    proposal.payload = {**proposal.payload, "label": ""}
    proposal.save(update_fields=["payload"])
    invalid = run_command(
        "approve_proposal", {"proposal_id": str(proposal_id)}, world.admin
    )
    assert (invalid.outcome, invalid.error_code, invalid.detail) == (
        "rejected_invalid",
        "validation_error",
        "payload.label: string_too_short",
    )

    proposal.payload = {
        **proposal.payload,
        "label": "S1",
        "association_id": "01960000-0000-7000-8000-00000000dead",
    }
    proposal.save(update_fields=["payload"])
    missing = run_command(
        "approve_proposal", {"proposal_id": str(proposal_id)}, world.admin
    )
    assert (missing.outcome, missing.error_code, missing.detail) == (
        "rejected_invalid",
        "not_found",
        "not found",
    )
    assert _status(proposal_id) == "pending"
    assert not Unit.objects.filter(label="S1").exists()


@pytest.mark.django_db
def test_approving_an_over_cap_proposal_runs_it(world: World) -> None:
    """A call held over the cap runs when staff approve it: the cap binds
    agents, not the staff user who takes the decision."""
    held = run_command(
        "test_spend",
        {"association_id": str(world.association_id), "amount_cents": 10_001},
        world.agent,
    )
    assert held.outcome == "held_over_cap" and held.result is not None
    approved = executed(
        "approve_proposal", {"proposal_id": held.result["proposal_id"]}, world.admin
    )
    assert approved["result"] == {"amount_cents": 10_001}
    # test_spend is admin only, so a manager cannot approve it.
    again = run_command(
        "test_spend",
        {"association_id": str(world.association_id), "amount_cents": 10_002},
        world.agent,
    )
    assert again.result is not None
    denied = run_command(
        "approve_proposal",
        {"proposal_id": again.result["proposal_id"]},
        world.actors["manager"],
    )
    assert denied.outcome == "denied_permission"


@pytest.mark.django_db
def test_deciding_a_proposal_needs_a_staff_user(world: World) -> None:
    """A system actor has no staff user to record, so it can neither
    approve nor reject; a deactivated approver cannot approve."""
    proposal_id = world.pending_proposal()
    system = Actor.system(world.company.id)
    for name in ("approve_proposal", "reject_proposal"):
        outcome = run_command(name, {"proposal_id": str(proposal_id)}, system)
        assert (outcome.outcome, outcome.error_code) == (
            "denied_permission",
            "forbidden",
        ), name
    assert _status(proposal_id) == "pending"

    manager = world.actors["manager"]
    StaffUser.objects.filter(pk=world.staff_ids["manager"]).update(is_active=False)
    outcome = run_command(
        "approve_proposal", {"proposal_id": str(proposal_id)}, manager
    )
    assert outcome.outcome == "denied_permission"
    assert _status(proposal_id) == "pending"


@pytest.mark.django_db
def test_rejection_needs_only_its_own_roles(world: World) -> None:
    """An accountant can reject a create_unit proposal they could not
    approve; a read-only user can do neither."""
    proposal_id = world.propose("create_unit", _unit_payload(world, "R1"))
    read_only = run_command(
        "reject_proposal", {"proposal_id": str(proposal_id)}, world.actors["read_only"]
    )
    assert read_only.outcome == "denied_permission"
    assert _status(proposal_id) == "pending"
    executed(
        "reject_proposal", {"proposal_id": str(proposal_id)}, world.actors["accountant"]
    )
    assert _status(proposal_id) == "rejected"
