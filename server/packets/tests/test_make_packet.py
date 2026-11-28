"""manage.py make_packet (H2-5 of docs/specs/h2-demo-year-and-packet.md):
the board packet of one closed month of one association of a loaded world,
made through the action layer as the staff member the world assigns that
association, once.

The folder is written by hand for the fixture's company: a world.json that
names its associations, its staff and who is assigned to which, and an
id-map.json that gives each key its id, as the loader writes one. The books
are those of the packet tests. test_demo_year_and_packet.py, in the world's
tests, runs the command on a loaded small world, and
scripts/check_prod.sh on the full one.
"""

from pathlib import Path
from typing import Any
from uuid import UUID

import pytest

from accounts.models import StaffUser
from actions.models import CommandResult
from actions.tests.world import World
from audit.models import AuditEntry
from ledger.tests.books import new_association
from packets.models import BoardPacket
from packets.tests.support import CONTENT_KEYS, packet_books, packet_rows
from world.generator import dump_line
from world.tests.loading import Ran, run

# The keys the hand-written world gives the fixture's rows.
BOOKS = "assoc-001"
FIXTURE_SECOND = "assoc-002"
NOBODY = "assoc-003"
NOT_LOADED_STAFF = "assoc-004"
NO_SUCH_STAFF = "assoc-005"
READ_ONLY = "assoc-006"
NO_LEDGER = "assoc-007"
MANAGER = "staff-manager-1"
ACCOUNTANT = "staff-accountant-1"


def write_folder(
    folder: Path, world: World, associations: dict[str, UUID]
) -> tuple[Path, dict[str, Any]]:
    """A folder that holds world.json and id-map.json for the fixture's
    company: the associations given, by key, with the manager assigned to
    the first, the accountant to the second, nobody to the third, a staff
    key the loader never made to the fourth, a staff key whose id is no
    staff member's to the fifth and the read-only member to the sixth.
    Returns the folder and the world written."""
    content = {
        "seed": 1,
        "scale": "fixture",
        "associations": [
            {"key": key, "name": f"Association {key}"}
            for key in (*associations, NOBODY)
        ],
        "staff": [
            {"key": MANAGER, "email": world.emails["manager"]},
            {"key": ACCOUNTANT, "email": world.emails["accountant"]},
            {"key": "staff-read-only-1", "email": world.emails["read_only"]},
        ],
        "staff_assignments": [
            {"association": BOOKS, "staff": MANAGER},
            {"association": FIXTURE_SECOND, "staff": ACCOUNTANT},
            {"association": NOT_LOADED_STAFF, "staff": "staff-manager-9"},
            {"association": NO_SUCH_STAFF, "staff": "staff-gone-1"},
            {"association": READ_ONLY, "staff": "staff-read-only-1"},
            {"association": NO_LEDGER, "staff": MANAGER},
            # A second assignment of the first association: the first one
            # in the file is the one that counts.
            {"association": BOOKS, "staff": ACCOUNTANT},
        ],
    }
    id_map = {
        "company": str(world.company.id),
        # Every association but the third has an id here: the third stands
        # for one the world names and nobody is assigned to.
        "associations": {key: str(value) for key, value in associations.items()}
        | {NOBODY: str(world.company.association_ids[0])},
        "staff": {
            MANAGER: str(world.staff_ids["manager"]),
            ACCOUNTANT: str(world.staff_ids["accountant"]),
            "staff-read-only-1": str(world.staff_ids["read_only"]),
            # An id that is no staff member's: the company's own.
            "staff-gone-1": str(world.company.id),
        },
    }
    folder.mkdir(parents=True)
    (folder / "world.json").write_text(dump_line(content), encoding="ascii")
    (folder / "id-map.json").write_text(dump_line(id_map), encoding="ascii")
    return folder, content


def make(folder: Path, association: str, period: str) -> Ran:
    """Run the command as `manage.py` does: the exit status, and what it
    printed, the error's line included. An error that is not the command's
    own, which `manage.py` would print with a traceback, is raised here."""
    return run("make_packet", folder, "--association", association, "--period", period)


def stored(association_id: UUID) -> list[tuple[str, int, str | None, str, UUID | None]]:
    """The packets of one association: month, version, note and maker."""
    return [
        (
            packet.period.first_day.isoformat()[:7],
            packet.version,
            packet.note,
            packet.made_by_type,
            packet.made_by_id,
        )
        for packet in BoardPacket.objects.filter(association_id=association_id)
        .select_related("period")
        .order_by("period__first_day", "version")
    ]


@pytest.mark.django_db
def test_make_packet_makes_one_packet_as_the_assigned_staff_member(
    world: World, tmp_path: Path
) -> None:
    """protects=the demo's packet is made once, through the action layer,
    by the staff member the world assigns the association, and a second
    run makes no second version;
    fails_when=no packet is made, it has a note, another maker or the
    system's, the call is issued under another key, or a second run
    executes;
    no_claim=hand-built books and a hand-written folder; the world's own
    assignment is test_demo_year_and_packet.py's.
    """
    books = packet_books(world)
    association_id = books.association_id
    folder, _ = write_folder(tmp_path / "world", world, {BOOKS: association_id})
    manager_id = world.staff_ids["manager"]
    assert stored(association_id) == []
    entries_before = AuditEntry.objects.count()

    ran = make(folder, BOOKS, "2025-02")
    assert (ran.exit_code, ran.output) == (
        0,
        "assoc-001 2025-02: make_board_packet ended executed\n",
    )
    # One packet: February 2025, version 1, with no note, made by the
    # manager, who is first in the file among those assigned.
    assert stored(association_id) == [("2025-02", 1, None, "staff", manager_id)]
    (packet,) = BoardPacket.objects.filter(association_id=association_id)
    assert set(packet.content) == CONTENT_KEYS
    assert packet.content["balance_sheet"]["period"]["label"] == "2025-02"
    # It went through the action layer, as that staff member, under the
    # key that is fixed for good, with no note in its payload.
    assert AuditEntry.objects.count() == entries_before + 1
    entry = AuditEntry.objects.order_by("-occurred_at", "-id").first()
    assert entry is not None
    assert (
        entry.command_name,
        entry.outcome,
        entry.actor_type,
        entry.actor_id,
        entry.association_id,
        entry.payload,
        entry.idempotency_key,
    ) == (
        "make_board_packet",
        "executed",
        "staff",
        manager_id,
        association_id,
        {"association_id": str(association_id), "period": "2025-02", "note": None},
        "world:1:fixture:make_board_packet:assoc-001:2025-02",
    )
    result = CommandResult.objects.get(
        idempotency_key="world:1:fixture:make_board_packet:assoc-001:2025-02"
    )
    assert (result.actor_type, result.actor_id) == ("staff", manager_id)
    assert result.result == {"board_packet_id": str(packet.id), "version": 1}

    # A second run, and a third: each is a replay. No second version, no
    # audit entry, and the packet's row is as it was.
    rows = packet_rows(association_id)
    for _ in range(2):
        again = make(folder, BOOKS, "2025-02")
        assert (again.exit_code, again.output) == (
            0,
            "assoc-001 2025-02: make_board_packet ended executed (replayed)\n",
        )
        assert packet_rows(association_id) == rows
        assert AuditEntry.objects.count() == entries_before + 1

    # Another closed month of the same association is another packet,
    # which starts again at version 1.
    january = make(folder, BOOKS, "2025-01")
    assert (january.exit_code, january.output) == (
        0,
        "assoc-001 2025-01: make_board_packet ended executed\n",
    )
    assert stored(association_id) == [
        ("2025-01", 1, None, "staff", manager_id),
        ("2025-02", 1, None, "staff", manager_id),
    ]


@pytest.mark.django_db
def test_make_packet_adds_a_version_to_a_month_that_has_a_packet(
    world: World, tmp_path: Path
) -> None:
    """Where a person has already made a packet of the month, the command's
    packet is the next version and the earlier one stays as it was; a
    second run is still a replay."""
    association_id = world.company.association_ids[1]
    folder, _ = write_folder(
        tmp_path / "world", world, {FIXTURE_SECOND: association_id}
    )
    # The fixture's packet: January 2025, made by the admin, with a note.
    admin_id = world.staff_ids["admin"]
    assert stored(association_id) == [
        ("2025-01", 1, "For the board.", "staff", admin_id)
    ]
    rows = packet_rows(association_id)

    ran = make(folder, FIXTURE_SECOND, "2025-01")
    assert (ran.exit_code, ran.output) == (
        0,
        "assoc-002 2025-01: make_board_packet ended executed\n",
    )
    accountant_id = world.staff_ids["accountant"]
    assert stored(association_id) == [
        ("2025-01", 1, "For the board.", "staff", admin_id),
        ("2025-01", 2, None, "staff", accountant_id),
    ]
    assert packet_rows(association_id)[: len(rows)] == rows

    again = make(folder, FIXTURE_SECOND, "2025-01")
    assert (again.exit_code, again.output) == (
        0,
        "assoc-002 2025-01: make_board_packet ended executed (replayed)\n",
    )
    assert len(stored(association_id)) == 2


@pytest.mark.django_db
def test_make_packet_exits_1_with_one_line_that_names_the_reason(
    world: World, tmp_path: Path
) -> None:
    """protects=a load whose packet cannot be made stops with a line a
    person can act on, and makes nothing;
    fails_when=a packet is made for a month that is not closed, for an
    association the world does not have or one with no assigned staff
    member, or by a member whose role may not make one; or the command
    ends with a traceback, more than one line or exit 0;
    no_claim=hand-built books and a hand-written folder.
    """
    books = packet_books(world)
    association_id = books.association_id
    no_ledger = new_association(world.admin)
    folder, _ = write_folder(
        tmp_path / "world",
        world,
        {
            BOOKS: association_id,
            NOT_LOADED_STAFF: association_id,
            NO_SUCH_STAFF: association_id,
            READ_ONLY: association_id,
            NO_LEDGER: no_ledger,
        },
    )
    packets_before = BoardPacket.objects.count()
    id_map = folder / "id-map.json"
    cases = [
        # A month that is not closed: March is open in these books.
        (
            BOOKS,
            "2025-03",
            "assoc-001 2025-03: make_board_packet ended rejected_invalid (period_open)",
        ),
        # A month the ledger does not have.
        (
            BOOKS,
            "2031-01",
            "assoc-001 2031-01: make_board_packet ended rejected_invalid (no_period)",
        ),
        # An association with no ledger.
        (
            NO_LEDGER,
            "2025-02",
            "assoc-007 2025-02: make_board_packet ended rejected_invalid (not_set_up)",
        ),
        # An association that is not in the world.
        ("assoc-099", "2025-02", "assoc-099 is not an association of this world"),
        # One the world names and assigns nobody to.
        (
            NOBODY,
            "2025-02",
            (
                "assoc-003 has no assigned staff member in this world: a packet "
                "is made by a person, and no packet was made"
            ),
        ),
        # One assigned to a staff key the loader's file does not have.
        (
            NOT_LOADED_STAFF,
            "2025-02",
            "the staff key staff-manager-9 is not in id-map.json",
        ),
        # One assigned to a key whose id is no staff member's.
        (
            NO_SUCH_STAFF,
            "2025-02",
            "id-map.json gives staff-gone-1 an id that is no staff member's",
        ),
        # One assigned to a member whose role may not make a packet.
        (
            READ_ONLY,
            "2025-02",
            "assoc-006 2025-02: make_board_packet ended denied_permission (forbidden)",
        ),
        # A month that is not written YYYY-MM.
        (BOOKS, "2025-2", "'2025-2' is not a month written YYYY-MM"),
        (BOOKS, "February", "'February' is not a month written YYYY-MM"),
    ]
    for association, period, line in cases:
        ran = make(folder, association, period)
        assert (ran.exit_code, ran.output) == (1, line), (association, period)
        assert BoardPacket.objects.count() == packets_before

    # The assigned member made inactive: refused, as any staff member's
    # call is.
    StaffUser.objects.filter(pk=world.staff_ids["manager"]).update(is_active=False)
    ran = make(folder, BOOKS, "2025-02")
    assert (ran.exit_code, ran.output) == (
        1,
        "assoc-001 2025-02: make_board_packet ended denied_permission (forbidden)",
    )
    StaffUser.objects.filter(pk=world.staff_ids["manager"]).update(is_active=True)

    # A folder with no loaded world.
    id_map.unlink()
    ran = make(folder, BOOKS, "2025-02")
    assert (ran.exit_code, ran.output) == (
        1,
        f"{id_map} does not exist; run load_world first",
    )
    ran = make(tmp_path / "no-world", BOOKS, "2025-02")
    assert ran.exit_code == 1
    assert ran.output == (
        f"{tmp_path / 'no-world' / 'world.json'} does not exist; run "
        "generate_world first"
    )
    assert BoardPacket.objects.count() == packets_before
