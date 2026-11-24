"""Idempotency keys: a repeated call takes effect once, a different call
under the same key is refused, and a call that did not succeed can be retried."""

from typing import Any

import pytest

from accounts.models import StaffUser
from actions.actor import CommandContext
from actions.commands.create_vendor import (
    CreateVendor,
    CreateVendorPayload,
    CreateVendorResult,
)
from actions.execute import CommandOutcome
from actions.models import CommandResult, Proposal
from actions.tests.world import World, table_counts
from conftest import TwoCompanies, run_command, staff_actor
from tenancy.context import set_company
from tenancy.models import Vendor


def _stored(outcome: CommandOutcome) -> tuple[str, dict[str, Any] | None, Any]:
    return outcome.outcome, outcome.result, outcome.audit_id


@pytest.mark.django_db
def test_idempotent_replay(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    """protects=a repeated call takes effect once and a failed call can be
    retried;
    fails_when=row or audit count rises on a replay, or a retry after
    failure is refused;
    no_claim=sequential calls only.
    """
    manager = world.actors["manager"]
    payload = {"name": "Replay Plumbing", "trade": "plumbing"}

    # The same call twice: one row, one audit entry, the same answer.
    first = run_command("create_vendor", payload, manager, "replay-key")
    assert (first.outcome, first.replayed) == ("executed", False)
    after_first = table_counts()
    second = run_command("create_vendor", payload, manager, "replay-key")
    assert second.replayed is True
    assert _stored(second) == _stored(first)
    assert (second.error_code, second.detail) == (None, None)
    assert table_counts() == after_first
    assert Vendor.objects.filter(name="Replay Plumbing").count() == 1

    # Still a replay after the actor's role was changed: nothing is
    # re-checked, not even permission.
    StaffUser.objects.filter(pk=world.staff_ids["manager"]).update(role="read_only")
    third = run_command("create_vendor", payload, manager, "replay-key")
    assert third.replayed is True
    assert _stored(third) == _stored(first)
    assert table_counts() == after_first
    # A new call by the same user is denied, so the replay was not a re-run.
    fresh = run_command("create_vendor", world.valid_payload("create_vendor"), manager)
    assert fresh.outcome == "denied_permission"
    StaffUser.objects.filter(pk=world.staff_ids["manager"]).update(role="manager")

    # The same key for a different payload, command or actor is refused.
    before = table_counts()
    mismatches = [
        run_command(
            "create_vendor", {**payload, "trade": "pool"}, manager, "replay-key"
        ),
        run_command("create_person", {"full_name": "Pat Key"}, manager, "replay-key"),
        run_command("create_vendor", payload, world.admin, "replay-key"),
    ]
    for mismatch in mismatches:
        assert (mismatch.outcome, mismatch.error_code, mismatch.detail) == (
            "rejected_invalid",
            "key_reuse_mismatch",
            "key_reuse_mismatch",
        )
        assert (mismatch.result, mismatch.replayed) == (None, False)
    # Each refusal is audited; nothing else changed, the stored result included.
    assert table_counts() == {**before, "audit_entry": before["audit_entry"] + 3}
    # And the original call still replays afterwards.
    again = run_command("create_vendor", payload, manager, "replay-key")
    assert again.replayed is True
    assert _stored(again) == _stored(first)

    # A call that ended rejected_invalid can be sent again with the same key.
    taken = {"name": "Alder Landscaping", "trade": "landscaping"}
    duplicate = run_command("create_vendor", taken, manager, "retry-rejected")
    assert (duplicate.outcome, duplicate.error_code) == (
        "rejected_invalid",
        "duplicate",
    )
    assert not CommandResult.objects.filter(idempotency_key="retry-rejected").exists()
    Vendor.objects.filter(pk=world.company.vendor_id).update(name="Alder Lawn Care")
    retried = run_command("create_vendor", taken, manager, "retry-rejected")
    assert (retried.outcome, retried.replayed) == ("executed", False)
    assert retried.audit_id != duplicate.audit_id

    # So can a call that ended failed.
    def boom(payload: CreateVendorPayload, ctx: CommandContext) -> CreateVendorResult:
        raise RuntimeError("handler failed")

    crash = {"name": "Crash Roofing", "trade": "roofing"}
    with monkeypatch.context() as patch:
        patch.setattr(CreateVendor, "handle", staticmethod(boom))
        failed = run_command("create_vendor", crash, manager, "retry-failed")
    assert (failed.outcome, failed.error_code) == ("failed", "internal_error")
    assert not CommandResult.objects.filter(idempotency_key="retry-failed").exists()
    recovered = run_command("create_vendor", crash, manager, "retry-failed")
    assert (recovered.outcome, recovered.replayed) == ("executed", False)
    assert Vendor.objects.filter(name="Crash Roofing").count() == 1
    # And from then on that key replays the success.
    assert run_command("create_vendor", crash, manager, "retry-failed").replayed

    # An agent's proposed call returns the same proposal when sent again.
    suggestion = {"name": "Agent Paving", "trade": "paving"}
    proposed = run_command("create_vendor", suggestion, world.agent, "agent-key")
    assert proposed.outcome == "proposed" and proposed.result is not None
    proposals = Proposal.objects.count()
    after_proposed = table_counts()
    resent = run_command("create_vendor", suggestion, world.agent, "agent-key")
    assert resent.replayed is True
    assert _stored(resent) == _stored(proposed)
    assert resent.result == {"proposal_id": proposed.result["proposal_id"]}
    assert Proposal.objects.count() == proposals
    assert table_counts() == after_proposed


@pytest.mark.django_db
def test_denied_and_blocked_calls_free_the_key(world: World) -> None:
    """Only executed, proposed and held_over_cap are stored against the
    key. A denied or blocked call leaves no stored result."""
    payload = world.valid_payload("create_unit")
    denied = run_command("create_unit", payload, world.actors["read_only"], "free-1")
    assert denied.outcome == "denied_permission"

    run_command(
        "set_autonomy_level",
        {"command_name": "create_unit", "level": "off"},
        world.admin,
    )
    blocked = run_command("create_unit", payload, world.agent, "free-2")
    assert blocked.outcome == "blocked_off"
    assert not CommandResult.objects.filter(
        idempotency_key__in=["free-1", "free-2"]
    ).exists()

    held = run_command(
        "test_spend",
        {"association_id": str(world.association_id), "amount_cents": 10_001},
        world.agent,
        "kept",
    )
    assert held.outcome == "held_over_cap"
    stored = CommandResult.objects.get(idempotency_key="kept")
    assert (stored.outcome, stored.result, stored.audit_id) == (
        "held_over_cap",
        held.result,
        held.audit_id,
    )


@pytest.mark.django_db
def test_keys_are_scoped_to_the_company(
    world: World, two_companies: TwoCompanies
) -> None:
    """The same key in another company is another key."""
    payload = {"name": "Shared Key Pools", "trade": "pool"}
    first = run_command("create_vendor", payload, world.admin, "shared-key")
    set_company(two_companies.b.id)
    other = run_command(
        "create_vendor", payload, staff_actor(two_companies.b.admin_id), "shared-key"
    )
    assert (first.outcome, other.outcome) == ("executed", "executed")
    assert other.replayed is False
    assert other.result != first.result
