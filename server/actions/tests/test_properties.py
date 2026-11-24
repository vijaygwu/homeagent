"""Properties of the action layer that hold for any sequence of calls.

Each Hypothesis example runs inside its own nested transaction, which is
rolled back, so every example starts from the same world. The world is built
once per test, outside the examples and without a fixture: these tests use
the django_db mark only, so Hypothesis has no function-scoped fixture to
object to.
"""

from typing import Any
from uuid import UUID

import pytest
from django.db import transaction
from hypothesis import example, given, settings
from hypothesis import strategies as st

from actions.actor import Actor
from actions.execute import SUCCESS_OUTCOMES, CommandOutcome
from actions.models import Agent, AutonomySetting, Proposal, SpendCap
from actions.tests.world import ROLES, World, build_world, table_counts
from audit.models import OUTCOMES, AuditEntry
from conftest import agent_actor, build_company, executed, run_command

# One call: (who, which command, which variant of its payload, which key).
# A small pool of keys makes replays and key mismatches common.
ACTORS = (*ROLES, "agent", "second_agent")
COMMANDS = (
    "create_association",
    "create_unit",
    "create_person",
    "set_ownership",
    "set_residency",
    "set_board_seat",
    "create_vendor",
    "update_vendor",
    "assign_staff",
    "create_agent",
    "set_autonomy_level",
    "set_spend_cap",
    "approve_proposal",
    "reject_proposal",
    "test_spend",
)
calls = st.lists(
    st.tuples(
        st.sampled_from(ACTORS),
        st.sampled_from(COMMANDS),
        st.integers(min_value=0, max_value=3),
        st.integers(min_value=0, max_value=5),
    ),
    max_size=30,
)
# No deadline: an example is up to 30 commands against a real database.
PROPERTY = settings(deadline=None)

Call = tuple[str, str, int, int]

# Explicit examples, run every time before the generated ones, so that each
# property is always checked on a sequence that reaches every outcome. Against
# the Scene below they end, in order, as the comments say.
EVERY_OUTCOME: list[Call] = [
    ("admin", "create_vendor", 0, 0),  # executed
    ("admin", "create_vendor", 0, 0),  # a replay
    ("manager", "create_vendor", 0, 0),  # rejected_invalid: key reuse
    ("read_only", "create_unit", 0, 1),  # denied_permission
    ("agent", "create_vendor", 1, 2),  # proposed
    ("agent", "update_vendor", 0, 3),  # blocked_off
    ("agent", "test_spend", 1, 4),  # held_over_cap
    ("admin", "approve_proposal", 0, 5),  # executed, with a second entry
]
EVERY_AGENT_OUTCOME: list[Call] = [
    ("agent", "create_person", 0, 0),  # executed
    ("second_agent", "create_vendor", 0, 1),  # proposed
    ("agent", "update_vendor", 0, 2),  # blocked_off
    ("second_agent", "set_autonomy_level", 0, 3),  # denied_permission
    ("agent", "test_spend", 1, 4),  # held_over_cap
    ("second_agent", "approve_proposal", 0, 5),  # denied_permission
    ("agent", "reject_proposal", 1, 0),  # rejected_invalid: key reuse
    ("second_agent", "set_spend_cap", 0, 1),  # rejected_invalid: key reuse
    ("agent", "create_agent", 0, 3),  # denied_permission
]

MISSING = "01960000-0000-7000-8000-00000000dead"


class Scene:
    """A world for the properties: every role, two agents, and autonomy
    settings that let agents reach every outcome."""

    def __init__(self) -> None:
        company = build_company("Alder Management", "admin@alder.example.com", "Alder")
        self.world: World = build_world(company)
        admin = self.world.admin
        second = executed("create_agent", {"name": "Second Agent"}, admin)
        self.actors: dict[str, Actor] = {
            **self.world.actors,
            "agent": self.world.agent,
            "second_agent": agent_actor(UUID(second["agent_id"])),
        }
        for command_name, level in (
            ("create_person", "auto"),
            ("create_unit", "auto"),
            ("update_vendor", "off"),
        ):
            executed(
                "set_autonomy_level",
                {"command_name": command_name, "level": level},
                admin,
            )
        # Proposals for the approval and rejection calls to decide.
        self.proposals = [str(self.world.pending_proposal()) for _ in range(3)]

    def payload(self, name: str, variant: int) -> dict[str, Any]:
        """A payload for `name`. Variants 0 and 1 are valid as far as the
        payload goes, 2 is invalid, and 3 names a row that does not exist."""
        company = self.world.company
        association = str(company.association_ids[variant % 2])
        unit = str(company.unit_ids[variant % 2])
        person = str(company.person_ids[variant % 2])
        if name == "create_association":
            names = ("Property Commons", "Property Villas", "", "Alder Association 1")
            return {"name": names[variant], "kind": "hoa", "state": "TX"}
        if name == "create_unit":
            return {
                "association_id": MISSING if variant == 3 else association,
                "label": ("P1", "P2", "", "P3")[variant],
                "street": "1 Property Way",
                "city": "Springfield",
                "postal_code": "00000",
            }
        if name == "create_person":
            return {"full_name": ("Pat One", "Pat Two", "", "Pat Three")[variant]}
        if name in ("set_ownership", "set_residency"):
            return {
                "unit_id": MISSING if variant == 3 else unit,
                "person_ids": [person, person] if variant == 2 else [person],
                "start_date": ("2025-01-01", "2026-01-01", "2025-01-01", "2025-01-01")[
                    variant
                ],
            }
        if name == "set_board_seat":
            return {
                "association_id": association,
                "person_id": MISSING if variant == 3 else person,
                "title": "chair" if variant == 2 else "director",
                "start_date": "2025-01-01",
            }
        if name == "create_vendor":
            names = ("Property Pools", "Property Paving", "", "Alder Landscaping")
            return {"name": names[variant], "trade": "pool"}
        if name == "update_vendor":
            payload = {"vendor_id": MISSING if variant == 3 else str(company.vendor_id)}
            return (
                payload if variant == 2 else {**payload, "phone": f"555-010{variant}"}
            )
        if name == "assign_staff":
            return {
                "association_id": association,
                "staff_user_id": MISSING if variant == 3 else str(company.admin_id),
                "assigned": "maybe" if variant == 2 else variant == 0,
            }
        if name == "create_agent":
            return {
                "name": ("Property Agent", "Alder Agent", "", "Third Agent")[variant]
            }
        if name == "set_autonomy_level":
            return {
                "association_id": MISSING if variant == 3 else None,
                "command_name": "approve_proposal" if variant == 2 else "create_vendor",
                "level": "auto" if variant == 0 else "off",
            }
        if name == "set_spend_cap":
            return {
                "association_id": MISSING if variant == 3 else None,
                "command_name": "create_unit" if variant == 2 else "test_spend",
                "cap_cents": 5_000 * (variant + 1),
            }
        if name in ("approve_proposal", "reject_proposal"):
            return {
                "proposal_id": (*self.proposals[:2], "not-a-uuid", MISSING)[variant]
            }
        if name == "test_spend":
            return {
                "association_id": MISSING if variant == 3 else association,
                "amount_cents": (100, 10_001, -1, 100)[variant],
            }
        raise KeyError(name)

    def run(self, call: Call) -> CommandOutcome:
        actor, name, variant, key = call
        return run_command(
            name, self.payload(name, variant), self.actors[actor], f"property-{key}"
        )


def _limits() -> dict[str, list[tuple[Any, ...]]]:
    """Every row agents must not be able to change: the settings and caps
    that bind them, the agents themselves, and each proposal's status."""
    return {
        "autonomy_setting": list(
            AutonomySetting.objects.order_by("id").values_list(
                "id", "association_id", "command_name", "level"
            )
        ),
        "spend_cap": list(
            SpendCap.objects.order_by("id").values_list(
                "id", "association_id", "command_name", "cap_cents"
            )
        ),
        "agent": list(
            Agent.objects.order_by("id").values_list("id", "name", "is_active")
        ),
        "proposal_status": list(
            Proposal.objects.order_by("id").values_list(
                "id", "status", "decided_by_staff_id", "decided_at"
            )
        ),
    }


@pytest.mark.django_db
def test_every_call_that_is_not_a_replay_is_audited_once() -> None:
    """For any sequence of calls by any actors, the audit entries added
    equal the calls that were not replays plus the successful approvals."""
    scene = Scene()
    seen_outcomes: set[str] = set()

    @PROPERTY
    @given(calls)
    @example(EVERY_OUTCOME)
    def check(sequence: list[Call]) -> None:
        with transaction.atomic():
            before = AuditEntry.objects.count()
            expected = 0
            for call in sequence:
                outcome = scene.run(call)
                seen_outcomes.add(outcome.outcome)
                if outcome.replayed:
                    continue
                expected += 1
                if call[1] == "approve_proposal" and outcome.outcome == "executed":
                    expected += 1
            assert AuditEntry.objects.count() - before == expected
            transaction.set_rollback(True)

    check()
    # The explicit example alone reaches every outcome a call can have.
    assert seen_outcomes == set(OUTCOMES) - {"failed"}


@pytest.mark.django_db
def test_agents_cannot_change_their_limits() -> None:
    """For any sequence of calls by agent actors, no row in
    autonomy_setting, spend_cap or agent changes, and no proposal changes
    status."""
    scene = Scene()
    agent_calls = calls.map(
        lambda sequence: [
            (("agent", "second_agent")[index % 2], name, variant, key)
            for index, (_, name, variant, key) in enumerate(sequence)
        ]
    )
    seen_outcomes: set[str] = set()

    @PROPERTY
    @given(agent_calls)
    @example(EVERY_AGENT_OUTCOME)
    def check(sequence: list[Call]) -> None:
        with transaction.atomic():
            before = _limits()
            proposals_before = len(before["proposal_status"])
            for call in sequence:
                seen_outcomes.add(scene.run(call).outcome)
            after = _limits()
            # New proposals may appear; the ones that existed are untouched.
            assert (
                after["proposal_status"][:proposals_before]
                == (before["proposal_status"])
            )
            assert all(
                status == "pending"
                for _, status, _, _ in after["proposal_status"][proposals_before:]
            )
            del before["proposal_status"], after["proposal_status"]
            assert after == before
            transaction.set_rollback(True)

    check()
    assert seen_outcomes == set(OUTCOMES) - {"failed"}


@pytest.mark.django_db
def test_resending_a_successful_call_changes_no_row_count() -> None:
    """Sending again any call that ended executed, proposed or
    held_over_cap, with the same key, leaves every table's row count
    unchanged."""
    scene = Scene()
    resent = 0

    resent_outcomes: set[str] = set()

    @PROPERTY
    @given(calls)
    @example(EVERY_OUTCOME)
    def check(sequence: list[Call]) -> None:
        nonlocal resent
        with transaction.atomic():
            for call in sequence:
                outcome = scene.run(call)
                if outcome.outcome not in SUCCESS_OUTCOMES:
                    continue
                before = table_counts()
                again = scene.run(call)
                resent += 1
                resent_outcomes.add(outcome.outcome)
                assert again.replayed is True
                assert (again.outcome, again.result, again.audit_id) == (
                    outcome.outcome,
                    outcome.result,
                    outcome.audit_id,
                )
                assert table_counts() == before
            transaction.set_rollback(True)

    check()
    assert resent > 0
    assert resent_outcomes == SUCCESS_OUTCOMES
