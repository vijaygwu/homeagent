"""`add_inspection_photograph` (docs/specs/m4-7-1-inspections.md, "Where
the bytes travel", "Commands" and acceptance criterion 5, and the
command's half of criterion 8): a photograph of one home in one round.
The payload names the bytes by their SHA-256 and their count, the bytes
come beside the call, and what the file is, is read from the bytes.

The refusals, in the order the spec gives them: `uploads_off`,
`bytes_missing`, `bytes_differ`, `not_an_image`, `image_too_large`,
`not_a_world_picture` for a staff member alone, `wrong_association` and
`duplicate`. Every file is written out byte by byte in files.py. That an
agent cannot call the command, and which roles may, is in
test_only_a_person.py; the bytes beside a call are in test_bytes_beside.py.
"""

import re
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from pytest_django.fixtures import Settings

from actions.actor import Actor, CommandContext
from actions.execute import CommandOutcome
from actions.models import CommandResult
from actions.registry import registered_commands
from actions.tests.world import World, audit_entry_of, table_counts
from conftest import TwoCompanies, run_command, staff_actor
from inspections.bytes_beside import beside
from inspections.models import InspectionPhotograph, InspectionPhotographImage
from inspections.tests import files
from inspections.tests.support import (
    ADD,
    WITHDRAW,
    add_payload,
    add_photograph,
    added,
    inspection_rows,
    sha256,
    start_round,
    system,
)
from ledger.tests.actors import system_actor
from tenancy.context import set_company

# The picture of the world in these tests: a file the system actor added,
# which a staff member may then add again.
WORLD_PICTURE = files.PNG_8_BY_6
# The largest file a photograph may be.
MOST_BYTES = 1_500_000
# What a statement that locks a row ends with.
LOCK = re.compile(r"\bFOR (NO KEY )?UPDATE\b")


def _call(
    actor: Actor,
    round_id: UUID | str,
    unit_id: UUID | str,
    sent: bytes | None,
    named: bytes,
) -> CommandOutcome:
    """Call the command with a payload that names the file `named`, and
    with the bytes `sent` beside the call, or with none."""
    payload = add_payload(round_id, unit_id, named)
    if sent is None:
        return run_command(ADD, payload, actor)
    with beside(sent):
        return run_command(ADD, payload, actor)


def _state() -> tuple[dict[str, list[tuple[Any, ...]]], dict[str, int]]:
    """Every row of the ten tables, and the row count of every table."""
    return inspection_rows(), table_counts()


def _is_refused(
    outcome: CommandOutcome,
    code: str,
    before: tuple[dict[str, list[tuple[Any, ...]]], dict[str, int]],
) -> None:
    """The call ended `rejected_invalid` with `code`, and stored nothing
    but its audit entry."""
    assert (outcome.outcome, outcome.error_code, outcome.result) == (
        "rejected_invalid",
        code,
        None,
    ), outcome
    rows, counts = before
    assert _state() == (rows, {**counts, "audit_entry": counts["audit_entry"] + 1})
    entry = audit_entry_of(outcome)
    assert (entry.command_name, entry.outcome, entry.error_code) == (
        ADD,
        "rejected_invalid",
        code,
    )


def _withdraw(world: World, photograph_id: UUID) -> None:
    outcome = run_command(
        WITHDRAW,
        {"photograph_id": str(photograph_id), "why": "Added to the wrong home."},
        world.admin,
    )
    assert outcome.outcome == "executed", outcome


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("content", "width", "height"),
    [
        (files.PNG_8_BY_6, 8, 6),
        (files.PNG_1_BY_1, 1, 1),
        (files.PNG_4096_BY_4096, 4096, 4096),
        (files.PNG_8_BY_6[:33] + b"<p>broken further on</p>", 8, 6),
    ],
    ids=["8 by 6", "1 by 1", "4,096 by 4,096", "8 by 6, broken after its header"],
)
def test_the_system_actor_adds_a_png_with_the_size_its_bytes_give(
    world: World, content: bytes, width: int, height: int
) -> None:
    """protects=criterion 5: a photograph is stored whole, as a PNG of
    the width and the height its own bytes give, and its bytes are in no
    payload, no result and no audit entry;
    fails_when=the system actor's call with a PNG beside it is not
    carried out, for the smallest picture, the largest, or one that is
    broken after its header; the result or the photograph's row holds
    another type, width or height than the file's header, or another
    round, home, SHA-256 or count than the payload's, or names anyone as
    the one who added it; the stored bytes are not the file's; the call
    stores more than one photograph, one row of bytes, its stored result
    and its audit entry; or the audit entry's payload or the stored
    result holds a name besides the four of each;
    no_claim=the files hold a header and no pixel: nothing here shows
    that a stored picture can be drawn.
    """
    unit_id = world.company.unit_ids[0]
    round_id = start_round(world, "2025-02-12")
    payload = add_payload(round_id, unit_id, content)
    assert payload == {
        "round_id": str(round_id),
        "unit_id": str(unit_id),
        "sha256": sha256(content),
        "byte_count": len(content),
    }
    rows, counts = _state()
    with beside(content):
        outcome = run_command(ADD, payload, system(world))
    assert (outcome.outcome, outcome.error_code) == ("executed", None), outcome
    assert outcome.result is not None
    photograph_id = UUID(outcome.result["photograph_id"])
    assert outcome.result == {
        "photograph_id": str(photograph_id),
        "content_type": "image/png",
        "width": width,
        "height": height,
    }
    photograph = InspectionPhotograph.objects.get(pk=photograph_id)
    assert (
        photograph.company_id,
        photograph.round_id,
        photograph.unit_id,
        photograph.sha256,
        photograph.byte_count,
        photograph.content_type,
        photograph.width,
        photograph.height,
        photograph.added_by_type,
        photograph.added_by_id,
    ) == (
        world.company.id,
        round_id,
        unit_id,
        sha256(content),
        len(content),
        "image/png",
        width,
        height,
        "system",
        None,
    )
    image = InspectionPhotographImage.objects.get(photograph_id=photograph_id)
    assert (bytes(image.content), image.sha256) == (content, sha256(content))
    after = inspection_rows()
    assert {table: len(found) - len(rows[table]) for table, found in after.items()} == {
        table: 1
        if table in ("inspection_photograph", "inspection_photograph_image")
        else 0
        for table in rows
    }
    assert table_counts() == {
        **counts,
        "inspection_photograph": counts["inspection_photograph"] + 1,
        "inspection_photograph_image": counts["inspection_photograph_image"] + 1,
        "command_result": counts["command_result"] + 1,
        "audit_entry": counts["audit_entry"] + 1,
    }
    # What the action layer kept of the call: the four names of the
    # payload, the four of the result, and no byte of the file.
    entry = audit_entry_of(outcome)
    assert (entry.command_name, entry.outcome, entry.payload) == (
        ADD,
        "executed",
        payload,
    )
    stored = CommandResult.objects.get(audit_id=entry.id)
    assert stored.result == outcome.result


@pytest.mark.django_db
def test_bytes_that_differ_from_the_payload_are_refused(world: World) -> None:
    """protects=criterion 5: the photograph a payload names is the one
    that is stored: bytes with another SHA-256 or another count than the
    payload's are refused with `bytes_differ`;
    fails_when=the system actor's call ends as anything but
    `rejected_invalid` with `bytes_differ`, or stores anything but its
    audit entry, where the bytes beside it are another file than the one
    named, a file of the same length with another SHA-256, the file named
    with one byte more or one byte fewer, or the file named under a count
    one too high or one too low;
    no_claim=the system actor; a count outside 1 to 1,500,000 is a payload
    that is not valid, which another test of this file shows.
    """
    unit_id = world.company.unit_ids[0]
    round_id = start_round(world, "2025-02-12")
    named = files.PNG_8_BY_6
    assert len(files.PNG_1_BY_1) == len(named)
    for sent in (
        files.PNG_4096_BY_4096 + b"another file",
        files.PNG_1_BY_1,
        named + b"\x00",
        named[:-1],
    ):
        before = _state()
        outcome = _call(system(world), round_id, unit_id, sent, named)
        _is_refused(outcome, "bytes_differ", before)
    for wrong_count in (len(named) + 1, len(named) - 1):
        before = _state()
        payload = {**add_payload(round_id, unit_id, named), "byte_count": wrong_count}
        with beside(named):
            outcome = run_command(ADD, payload, system(world))
        _is_refused(outcome, "bytes_differ", before)
    # The file named, as it is, is taken.
    assert _call(system(world), round_id, unit_id, named, named).outcome == "executed"


@pytest.mark.django_db
@pytest.mark.parametrize(
    "name",
    [
        "a JPEG",
        "a GIF",
        "an SVG",
        "a text file",
        "a PNG cut off inside its header",
        "a PNG cut off after its height",
        "a PNG whose first chunk is gAMA",
        "a PNG whose first chunk is tEXt",
        "a PNG's header after a JPEG's first bytes",
    ],
)
def test_a_file_that_is_no_png_is_refused(world: World, name: str) -> None:
    """protects=criterion 5 and inspection rule 4: what a file is comes
    from its own bytes, and nothing but a PNG is stored as a photograph;
    fails_when=the system actor's call with a JPEG, a GIF, an SVG, a text
    file, a PNG cut off inside its header, before its height or after it,
    a PNG whose first chunk is not `IHDR`, or a header chunk in a file
    that does not begin with a PNG's signature beside it, named rightly
    by its SHA-256 and its count, ends as anything but `rejected_invalid`
    with `not_an_image`, or stores anything but its audit entry;
    no_claim=the system actor, who is held to no other rule of what a
    file is; each file is written out in files.py.
    """
    content = {
        **files.NOT_PNG,
        "a PNG cut off inside its header": files.PNG_CUT_IN_HEADER,
        "a PNG cut off after its height": files.PNG_CUT_AFTER_ITS_SIZE,
        "a PNG whose first chunk is gAMA": files.PNG_GAMMA_FIRST,
        "a PNG whose first chunk is tEXt": files.PNG_TEXT_FIRST,
        "a PNG's header after a JPEG's first bytes": files.HEADER_WITHOUT_SIGNATURE,
    }[name]
    round_id = start_round(world, "2025-02-12")
    before = _state()
    outcome = add_photograph(
        system(world), round_id, world.company.unit_ids[0], content
    )
    _is_refused(outcome, "not_an_image", before)


@pytest.mark.django_db
@pytest.mark.parametrize(
    "content",
    [
        files.PNG_WIDTH_4097,
        files.PNG_WIDTH_0,
        files.PNG_HEIGHT_4097,
        files.PNG_HEIGHT_0,
    ],
    ids=["4,097 wide", "width 0", "4,097 tall", "height 0"],
)
def test_a_png_with_no_size_or_one_too_large_is_refused(
    world: World, content: bytes
) -> None:
    """protects=criterion 5: a stored photograph has a width and a height
    from 1 to 4,096, so that a page can lay it out: a PNG whose header
    says less or more is refused with `image_too_large`, and not as a file
    that is no image;
    fails_when=the system actor's call with a PNG 4,097 pixels wide, of
    width 0, 4,097 pixels tall or of height 0 ends as anything but
    `rejected_invalid` with `image_too_large`, or stores anything but its
    audit entry;
    no_claim=a picture of 1 by 1 and one of 4,096 by 4,096 are taken,
    which the first test of this file shows.
    """
    round_id = start_round(world, "2025-02-12")
    before = _state()
    outcome = add_photograph(
        system(world), round_id, world.company.unit_ids[0], content
    )
    _is_refused(outcome, "image_too_large", before)


@pytest.mark.django_db
def test_a_home_of_another_association_is_refused(world: World) -> None:
    """protects=criterion 5: a round holds photographs of its own
    association's homes: a home of another association is refused with
    `wrong_association`;
    fails_when=the system actor's call for a round of the fixture's first
    association and the home of its second, or for a round of the second
    and a home of the first, ends as anything but `rejected_invalid` with
    `wrong_association`, or stores anything but its audit entry; or the
    same file for the round's own home is not taken;
    no_claim=both associations are of one company; a home of another
    company is the last test's of this file.
    """
    first_home, second_home = world.company.unit_ids
    second_association = world.company.association_ids[1]
    first_round = start_round(world, "2025-02-12")
    second_round = start_round(world, "2025-02-12", association_id=second_association)
    for round_id, unit_id in ((first_round, second_home), (second_round, first_home)):
        before = _state()
        outcome = add_photograph(system(world), round_id, unit_id, WORLD_PICTURE)
        _is_refused(outcome, "wrong_association", before)
    for round_id, unit_id in ((first_round, first_home), (second_round, second_home)):
        outcome = add_photograph(system(world), round_id, unit_id, WORLD_PICTURE)
        assert outcome.outcome == "executed", outcome


@pytest.mark.django_db
def test_a_file_the_home_holds_in_the_round_is_refused_and_taken_elsewhere(
    world: World,
) -> None:
    """protects=criterion 5: a home has a file once in a round, and may
    have it again once the first was withdrawn: the same file for the same
    home and round is refused with `duplicate`, and is taken for a second
    home, for the same home in another round, and for the same home and
    round once the first was withdrawn;
    fails_when=a second call with the file a home holds in a round, by the
    system actor or by a staff member, ends as anything but
    `rejected_invalid` with `duplicate`, or stores anything but its audit
    entry; another file for that home and round, the same file for a
    second home, or the same file for that home in another round is not
    taken; the same file is refused for that home and round after the
    first photograph was withdrawn; or, with the second photograph in the
    first one's place, a third call is not refused with `duplicate`
    again;
    no_claim=every call is under a key of its own: the same key and
    payload would be a replay, which test_bytes_beside.py shows.
    """
    home = world.company.unit_ids[0]
    second_home = world.fresh_unit()
    round_id = start_round(world, "2025-02-12")
    later_round = start_round(world, "2025-03-12")
    first = added(system(world), round_id, home, WORLD_PICTURE)

    for actor in (system(world), world.admin, world.actors["manager"]):
        before = _state()
        outcome = add_photograph(actor, round_id, home, WORLD_PICTURE)
        _is_refused(outcome, "duplicate", before)

    # Another file for the home, and the same file elsewhere.
    added(system(world), round_id, home, files.PNG_1_BY_1)
    added(system(world), round_id, second_home, WORLD_PICTURE)
    added(world.admin, later_round, home, WORLD_PICTURE)

    # Once the first was withdrawn the home takes the file again, once.
    _withdraw(world, first)
    second = added(world.admin, round_id, home, WORLD_PICTURE)
    assert second != first
    before = _state()
    outcome = add_photograph(system(world), round_id, home, WORLD_PICTURE)
    _is_refused(outcome, "duplicate", before)
    held = InspectionPhotograph.objects.filter(
        round_id=round_id, unit_id=home, sha256=sha256(WORLD_PICTURE)
    )
    assert set(held.values_list("id", flat=True)) == {first, second}


@pytest.mark.django_db
def test_a_person_adds_only_a_picture_the_world_drew(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=criterion 5 and inspection rule 5: no copy takes from a
    person a picture the world did not draw, so no photograph of a real
    place is taken in: a staff member's file is taken only when the
    company already holds a photograph with that SHA-256 that the system
    actor added;
    fails_when=an admin's or a manager's call with a valid PNG the company
    does not hold ends as anything but `rejected_invalid` with
    `not_a_world_picture`, or stores anything but its audit entry, also
    where the company holds another picture from the system actor, or
    where another company holds that very file from its own system actor;
    the system actor's call with the same file is not taken; or, once it
    is, the staff member's call with it for another home and for another
    round is not taken, or its row does not name the staff member;
    no_claim=a copy that takes in a photograph from a person at all,
    which every test of this folder runs on unless it says otherwise.
    """
    home = world.company.unit_ids[0]
    second_home = world.fresh_unit()
    round_id = start_round(world, "2025-02-12")
    later_round = start_round(world, "2025-03-12")
    # The company holds one picture from the system actor, and another
    # company holds the file a person is about to send.
    added(system(world), round_id, home, files.PNG_1_BY_1)
    theirs = two_companies.b
    set_company(theirs.id)
    their_round = run_command(
        "start_inspection_round",
        {"association_id": str(theirs.association_ids[0]), "walked_on": "2025-02-12"},
        staff_actor(theirs.admin_id),
    )
    assert their_round.result is not None
    added(
        system_actor(theirs.id),
        their_round.result["round_id"],
        theirs.unit_ids[0],
        WORLD_PICTURE,
    )
    set_company(world.company.id)
    assert not InspectionPhotograph.objects.filter(
        sha256=sha256(WORLD_PICTURE)
    ).exists()

    for role in ("admin", "manager"):
        before = _state()
        outcome = add_photograph(world.actors[role], round_id, home, WORLD_PICTURE)
        _is_refused(outcome, "not_a_world_picture", before)

    # The system actor's is taken, and then a person's, elsewhere.
    added(system(world), round_id, home, WORLD_PICTURE)
    by_admin = added(world.admin, round_id, second_home, WORLD_PICTURE)
    by_manager = added(world.actors["manager"], later_round, home, WORLD_PICTURE)
    assert list(
        InspectionPhotograph.objects.filter(pk__in=[by_admin, by_manager])
        .order_by("id")
        .values_list("added_by_type", "added_by_id", "sha256")
    ) == [
        ("staff", world.admin.id, sha256(WORLD_PICTURE)),
        ("staff", world.staff_ids["manager"], sha256(WORLD_PICTURE)),
    ]


@pytest.mark.django_db
def test_a_picture_a_person_added_is_not_the_worlds_by_that_alone(
    world: World,
) -> None:
    """protects=criterion 5 and inspection rule 5: the picture a person
    may add is one the system actor added: a photograph the company holds
    under a staff member's name does not make its file a picture of the
    world;
    fails_when=a staff member's call with a file the company holds only
    in a photograph a staff member added ends as anything but
    `rejected_invalid` with `not_a_world_picture`, as when the command
    asks only whether the company holds the file, or stores anything but
    its audit entry; or the same call is not carried out once the system
    actor has added the file;
    no_claim=the staff member's photograph is stored by the test, around
    the command, with its bytes: the command gives a person no way to add
    a file the system actor did not, so no call leaves such a row.
    """
    home = world.company.unit_ids[0]
    second_home = world.fresh_unit()
    round_id = start_round(world, "2025-02-12")
    later_round = start_round(world, "2025-03-12")
    by_a_person = InspectionPhotograph.objects.create(
        company_id=world.company.id,
        round_id=round_id,
        unit_id=home,
        sha256=sha256(WORLD_PICTURE),
        byte_count=len(WORLD_PICTURE),
        content_type="image/png",
        width=8,
        height=6,
        added_by_type="staff",
        added_by_id=world.admin.id,
    )
    InspectionPhotographImage.objects.create(
        company_id=world.company.id,
        photograph_id=by_a_person.id,
        sha256=sha256(WORLD_PICTURE),
        content=WORLD_PICTURE,
    )
    manager = world.actors["manager"]
    before = _state()
    outcome = add_photograph(manager, round_id, second_home, WORLD_PICTURE)
    _is_refused(outcome, "not_a_world_picture", before)

    added(system(world), later_round, home, WORLD_PICTURE)
    added(manager, round_id, second_home, WORLD_PICTURE)


# For the order of the refusals: who calls, whether the copy takes in a
# photograph from a person, the bytes beside the call, the file the payload
# names, whether the home is the round's association's, and the code the
# call must end with. Each call has at least two things wrong, and ends
# with the one the spec names first.
# fmt: off
ORDER = {
    "off, and nothing beside the call": (
        "admin", False, None, WORLD_PICTURE, True, "uploads_off"
    ),
    "off, a text beside the call, another file named, another association": (
        "manager", False, files.TEXT, files.PNG_1_BY_1, False, "uploads_off"
    ),
    "off, and a file the home holds": (
        "admin", False, WORLD_PICTURE, WORLD_PICTURE, True, "uploads_off"
    ),
    "nothing beside, a file the company does not hold, another association": (
        "admin", True, None, files.PNG_1_BY_1, False, "bytes_missing"
    ),
    "nothing beside, and a file the home holds": (
        "system", True, None, WORLD_PICTURE, True, "bytes_missing"
    ),
    "a text that differs from the file named, another association": (
        "system", True, files.TEXT, WORLD_PICTURE, False, "bytes_differ"
    ),
    "a picture of no width that differs from the file named": (
        "admin", True, files.PNG_WIDTH_0, files.PNG_1_BY_1, True, "bytes_differ"
    ),
    "another picture than the file named, which the home holds": (
        "system", True, files.PNG_1_BY_1, WORLD_PICTURE, True, "bytes_differ"
    ),
    "a JPEG the company does not hold, another association": (
        "admin", True, files.JPEG, files.JPEG, False, "not_an_image"
    ),
    "a text, another association": (
        "system", True, files.TEXT, files.TEXT, False, "not_an_image"
    ),
    "a picture of no width the company does not hold": (
        "admin", True, files.PNG_WIDTH_0, files.PNG_WIDTH_0, True, "image_too_large"
    ),
    "a picture too wide, another association": (
        "system", True, files.PNG_WIDTH_4097, files.PNG_WIDTH_4097, False,
        "image_too_large",
    ),
    "a picture the company does not hold, another association": (
        "manager", True, files.PNG_1_BY_1, files.PNG_1_BY_1, False,
        "not_a_world_picture",
    ),
    "a picture of the world, another association": (
        "admin", True, WORLD_PICTURE, WORLD_PICTURE, False, "wrong_association"
    ),
    "a picture of the world the home holds": (
        "admin", True, WORLD_PICTURE, WORLD_PICTURE, True, "duplicate"
    ),
}
# fmt: on


@pytest.mark.django_db
@pytest.mark.parametrize("case", sorted(ORDER))
def test_a_call_with_two_things_wrong_ends_with_the_earlier_code(
    world: World, settings: Settings, case: str
) -> None:
    """protects=criterion 5: the refusals come in the order the spec
    gives them, `uploads_off`, `bytes_missing`, `bytes_differ`,
    `not_an_image`, `image_too_large`, `not_a_world_picture`,
    `wrong_association`, `duplicate`, so that a page and a loader are told
    the same thing for the same call, and a copy that takes in nothing
    says so before it looks at anything;
    fails_when=a call that has two or more things wrong ends with a later
    code than the first of them in that order, or stores anything but its
    audit entry;
    no_claim=pairs that cannot be met in one call are not shown: no bytes
    with anything the bytes would say, a file that is no image with a
    size, a file the company does not hold with a file the home holds,
    and a home of another association with a file that home holds in the
    round. The last case has one thing wrong and shows that the home
    holds the file the other cases name.
    """
    role, uploads, sent, named, own_home, code = ORDER[case]
    home = world.company.unit_ids[0] if own_home else world.company.unit_ids[1]
    round_id = start_round(world, "2025-02-12")
    added(system(world), round_id, world.company.unit_ids[0], WORLD_PICTURE)
    actor = system(world) if role == "system" else world.actors[role]
    settings.PHOTOGRAPH_UPLOADS = uploads
    before = _state()
    outcome = _call(actor, round_id, home, sent, named)
    _is_refused(outcome, code, before)


@pytest.mark.django_db
def test_a_copy_that_takes_in_none_refuses_a_person_and_not_the_system_actor(
    world: World, settings: Settings
) -> None:
    """protects=criterion 8 and inspection rule 5: a hosted copy takes in
    no photograph from a person, and the release job still loads the
    demo's drawn pictures: with `PHOTOGRAPH_UPLOADS` false a staff
    member's call ends `uploads_off` and the system actor's is carried
    out;
    fails_when=with the setting false the system actor's call is not
    carried out; an admin's or a manager's call with a picture the company
    holds from the system actor, for a home that does not hold it, ends
    as anything but `rejected_invalid` with `uploads_off`, or stores
    anything but its audit entry; or the same call is not carried out
    once the setting is true, so that something else had stopped it;
    no_claim=the setting is set in the test; that it is false on a hosted
    copy is test_settings.py's, and the withdrawal's half is
    test_withdraw.py's.
    """
    settings.PHOTOGRAPH_UPLOADS = False
    home = world.company.unit_ids[0]
    second_home = world.fresh_unit()
    round_id = start_round(world, "2025-02-12")
    by_system = add_photograph(system(world), round_id, home, WORLD_PICTURE)
    assert (by_system.outcome, by_system.error_code) == ("executed", None), by_system
    for role in ("admin", "manager"):
        before = _state()
        outcome = add_photograph(
            world.actors[role], round_id, second_home, WORLD_PICTURE
        )
        _is_refused(outcome, "uploads_off", before)
    settings.PHOTOGRAPH_UPLOADS = True
    taken = add_photograph(world.admin, round_id, second_home, WORLD_PICTURE)
    assert taken.outcome == "executed", taken


@pytest.mark.django_db
@pytest.mark.parametrize(
    "changes",
    [
        {"byte_count": 0},
        {"byte_count": MOST_BYTES + 1},
        {"byte_count": str(len(WORLD_PICTURE))},
        {"sha256": sha256(WORLD_PICTURE).upper()},
        {"sha256": sha256(WORLD_PICTURE)[:63]},
        {"sha256": sha256(WORLD_PICTURE) + "0"},
        {"sha256": None},
        {"content": "iVBORw0KGgo="},
        {"content_type": "image/png"},
        {"width": 8, "height": 6},
    ],
    ids=[
        "a count of nothing",
        "a count of 1,500,001",
        "a count as text",
        "a SHA-256 in capitals",
        "a SHA-256 of 63 characters",
        "a SHA-256 of 65 characters",
        "no SHA-256",
        "the file's bytes in the payload",
        "a type in the payload",
        "a size in the payload",
    ],
)
def test_a_payload_that_is_not_valid_adds_no_photograph(
    world: World, changes: dict[str, Any]
) -> None:
    """protects=a photograph's payload names its bytes and says nothing
    else of them: a count from 1 to 1,500,000, a SHA-256 of 64 lower-case
    hexadecimal characters, and no name for the bytes, for a type or for
    a size, which are read from the file and from nothing a request says;
    fails_when=the system actor's call with the right bytes beside it and
    a count of 0, of 1,500,001 or as text, a SHA-256 in capitals, of 63
    or of 65 characters or left out, or one more name, `content`,
    `content_type` or `width` and `height`, ends as anything but
    `rejected_invalid` with `validation_error`, or stores anything but
    its audit entry;
    no_claim=the refusal's text is not held; what the action layer keeps
    of a payload that is not valid is the action layer's.
    """
    round_id = start_round(world, "2025-02-12")
    payload = {
        **add_payload(round_id, world.company.unit_ids[0], WORLD_PICTURE),
        **changes,
    }
    before = _state()
    with beside(WORLD_PICTURE):
        outcome = run_command(ADD, payload, system(world))
    _is_refused(outcome, "validation_error", before)


@pytest.mark.django_db
def test_the_largest_file_is_taken(world: World) -> None:
    """protects=a photograph of 1,500,000 bytes, the largest the command
    names, is stored whole: the limit is where the spec puts it;
    fails_when=the system actor's call with a PNG of exactly 1,500,000
    bytes is not carried out, or the stored row holds another count or
    other bytes;
    no_claim=the file is a header and zeros; one byte more is a payload
    that is not valid, which the test before this one shows.
    """
    content = WORLD_PICTURE + bytes(MOST_BYTES - len(WORLD_PICTURE))
    assert len(content) == MOST_BYTES
    round_id = start_round(world, "2025-02-12")
    photograph_id = added(system(world), round_id, world.company.unit_ids[0], content)
    photograph = InspectionPhotograph.objects.get(pk=photograph_id)
    assert (photograph.byte_count, photograph.sha256) == (MOST_BYTES, sha256(content))
    image = InspectionPhotographImage.objects.get(photograph_id=photograph_id)
    assert bytes(image.content) == content


@pytest.mark.django_db
def test_the_homes_lock_is_taken_first(world: World) -> None:
    """protects=two calls for one home run one after the other, so that
    the second sees the file the first stored and a home never holds a
    file twice in a round: the handler takes the home's lock before it
    reads or decides anything;
    fails_when=the first statement the handler sends is not the reading
    of the home's row for an update, or the handler locks more than that
    one row;
    no_claim=the handler is run by itself, outside the action layer, in
    one transaction. That two calls at the same moment cannot both store
    the file needs two connections and a test that commits, and is not
    shown here.
    """
    command = registered_commands()[ADD]
    round_id = start_round(world, "2025-02-12")
    payload = add_payload(round_id, world.company.unit_ids[0], WORLD_PICTURE)
    ctx = CommandContext(
        actor=system(world), company_id=world.company.id, request_id=uuid4()
    )
    with CaptureQueriesContext(connection) as captured, beside(WORLD_PICTURE):
        command.handle(command.Payload.model_validate(payload), ctx)
    statements = [query["sql"] for query in captured.captured_queries]
    assert any(sql.lstrip().upper().startswith("INSERT") for sql in statements)
    locking = [index for index, sql in enumerate(statements) if LOCK.search(sql)]
    assert locking == [0], statements
    assert 'FROM "unit"' in statements[0]


@pytest.mark.django_db
def test_a_photograph_names_no_row_of_another_company(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=no photograph reaches across companies: another company's
    round and another company's home are as rows that do not exist;
    fails_when=the system actor's call for another company's home in its
    own round, or for its own home in another company's round, ends as
    anything but `rejected_invalid` with `not_found`, or stores anything
    but its audit entry;
    no_claim=the fence itself is another part's.
    """
    theirs = two_companies.b
    set_company(theirs.id)
    their_round = run_command(
        "start_inspection_round",
        {"association_id": str(theirs.association_ids[0]), "walked_on": "2025-02-12"},
        staff_actor(theirs.admin_id),
    )
    assert their_round.result is not None
    set_company(world.company.id)
    round_id = start_round(world, "2025-02-12")
    for named_round, named_home in (
        (round_id, theirs.unit_ids[0]),
        (their_round.result["round_id"], world.company.unit_ids[0]),
    ):
        before = _state()
        outcome = add_photograph(system(world), named_round, named_home, WORLD_PICTURE)
        _is_refused(outcome, "not_found", before)
