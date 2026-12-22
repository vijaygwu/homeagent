"""Who may call what: the staff role matrix, the company fence as commands
see it, and the one place a system actor may be built."""

import re
from pathlib import Path

import pytest

from accounts.models import StaffUser
from actions.tests.world import (
    COMMAND_NAMES,
    ROLE_TABLE,
    ROLES,
    World,
)
from conftest import run_command

SERVER_ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.django_db
def test_role_matrix(world: World) -> None:
    """protects=staff permissions match the command table;
    fails_when=any role and command pair differs from the table;
    no_claim=does not cover agents.
    """
    assert set(ROLE_TABLE) == set(COMMAND_NAMES)
    wrong = []
    for name in COMMAND_NAMES:
        for role in ROLES:
            # A fresh, valid payload for every pair, so the only thing that
            # can stop the call is the caller's role.
            payload = world.valid_payload(name)
            outcome = run_command(name, payload, world.actors[role])
            expected: tuple[str, str | None] = (
                ("executed", None)
                if role in ROLE_TABLE[name]
                else ("denied_permission", "forbidden")
            )
            if (outcome.outcome, outcome.error_code) != expected:
                wrong.append((name, role, outcome.outcome, outcome.error_code))
    assert wrong == []
    # 14 commands by 4 roles, and both answers occur.
    assert len(COMMAND_NAMES) * len(ROLES) == 56


@pytest.mark.django_db
def test_permission_is_read_from_the_row_at_call_time(world: World) -> None:
    """The actor carries no role or active flag: a staff user whose role
    was lowered, or who was deactivated, is denied on the next call."""
    manager = world.actors["manager"]
    manager_id = world.staff_ids["manager"]
    allowed = run_command(
        "create_person", world.valid_payload("create_person"), manager
    )
    assert allowed.outcome == "executed"

    StaffUser.objects.filter(pk=manager_id).update(role="read_only")
    lowered = run_command(
        "create_person", world.valid_payload("create_person"), manager
    )
    assert (lowered.outcome, lowered.error_code) == ("denied_permission", "forbidden")

    StaffUser.objects.filter(pk=manager_id).update(role="admin", is_active=False)
    inactive = run_command(
        "create_person", world.valid_payload("create_person"), manager
    )
    assert (inactive.outcome, inactive.error_code) == ("denied_permission", "forbidden")


# --- C2-11: where a system actor may be built ------------------------------


# The three files outside tests/ folders that may build a system actor: the
# loader; the replay of M1 child 4, which `manage.py close_month` gets its
# actor from as well; and the invoice agent's runner, where the system
# records what the agent did. M2 piece 1 adds a fourth: the step that loads
# the world's documents, which records each one as the system actor.
SYSTEM_ACTOR_FILES = {
    "world/loader.py",
    "world/replay.py",
    "agents/invoice.py",
    "world/documents_load.py",
    # M4 agent 6: the lender questionnaire agent's runner, where the system
    # records what that agent did. The seeding command and the eval get the
    # actor from it.
    "agents/questionnaire.py",
    # M4 agent 4: the board report agent's runner, where the system
    # records what that agent did. The seeding command and the eval get
    # the actor from it.
    "agents/report.py",
    # M4 agent 5, first piece: the close agent's runner, where the system
    # records what that agent did. The seeding command prepares a month by
    # the runner's own code.
    "agents/close.py",
    # The vendors' records: the step that loads the world's vendor
    # records, which records each one as the system actor.
    "world/vendor_records_load.py",
    # The staff's names: the step that loads the names of the world's
    # staff, which sets each one as the system actor.
    "world/staff_names_load.py",
    # The inspections: the step that loads the world's rule lines, rounds,
    # photographs, findings, notices and closings, which records each one
    # as the system actor.
    "world/inspections_load.py",
    # M4 agent 7, second piece: the Inspection agent's runner, where the
    # system records what the agent read and which closings its runner
    # proposed. The seeding command gets the actor from it.
    "agents/inspection.py",
    # M4 agent 2, second piece: the Owner reply agent's runner, where the
    # system records what the agent made of an owner's email. The seeding
    # command gets the actor from it.
    "agents/owner_reply.py",
    # M4 agent 3, part 1a: the portal's owners' questions, where the system
    # asks for a signed-in owner.
    "assistant/asking.py",
    # M3-6: the vendor portal's submissions, where the system sends an
    # invoice for a signed-in vendor.
    "vendorportal/submitting.py",
    # M2-3: architectural requests, where the system sends one for a
    # signed-in owner.
    "architectural/submitting.py",
    # M4-8: the same app's log of what the Architectural request agent found,
    # where the system records it.
    "architectural/reading_log.py",
    # M5-1: the log of what the Onboarding agent read in an association's
    # documents, where the system records it.
    "onboarding/reading_log.py",
}


def test_system_actor_is_built_only_by_the_loader_and_tests() -> None:
    """`Actor.system(` appears in no file under server/ outside
    world/loader.py, world/replay.py, agents/invoice.py, world/documents_load.py,
    agents/questionnaire.py, agents/report.py, agents/close.py,
    world/vendor_records_load.py, world/staff_names_load.py,
    world/inspections_load.py, agents/inspection.py, agents/owner_reply.py,
    assistant/asking.py, vendorportal/submitting.py,
    architectural/submitting.py, architectural/reading_log.py,
    onboarding/reading_log.py and tests/ folders."""
    call = re.compile(r"Actor\s*\.\s*system\s*\(")
    offenders = []
    scanned = 0
    for path in sorted(SERVER_ROOT.rglob("*.py")):
        relative = path.relative_to(SERVER_ROOT)
        if "tests" in relative.parts or relative.as_posix() in SYSTEM_ACTOR_FILES:
            continue
        scanned += 1
        if call.search(path.read_text()):
            offenders.append(relative.as_posix())
    assert offenders == []
    # The scan really walked the server tree, this module's own app included.
    assert scanned > 40
    assert call.search("actor = Actor.system(company_id)")
    assert (SERVER_ROOT / "actions" / "execute.py").is_file()
