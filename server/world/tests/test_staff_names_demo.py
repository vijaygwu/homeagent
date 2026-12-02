"""The demo's two steps of the staff's names, with real commands, on the
world of seed 1 at the small scale (N1-19 of
docs/specs/n1-names-and-records.md; hosting rule 4 of CLAUDE.md).

A hosted copy holds what the first 62 steps loaded. Its next release runs
the whole list on that database: the 62 are found there, and the two steps
of the staff's names execute: the file is written beside the world and
each of its names is set as the system actor. Every release after that
runs the two again, on a database where visitors have changed names, and
they must then end well: a release that fails is a deploy that fails.

Nothing is stubbed. Two things differ from a host. The scale: `DEMO_STEPS`
of the command's module is put in place with `--scale small` in its first
step, as server/world/tests/test_vendor_records_demo.py does. And the
small scale's staff: its two members both have a name in the table, so the
full scale's read-only member, whom the table leaves with none, is added
to the scale for the length of the test, and step 1 then writes a world of
three staff members. scripts/check_prod.sh runs the full world in the
image a host runs.
"""

import dataclasses
import json
import re
from pathlib import Path
from uuid import UUID

import pytest

from accounts.models import StaffUser
from conftest import PASSWORD, executed, staff_actor
from tenancy.context import set_company
from world import demo, params
from world.management.commands import load_demo as command
from world.staff_names import REPORT_FILE, STAFF_NAMES_FILE
from world.tests.loading import Json, Ran, read_id_map, read_json, read_world, run
from world.tests.test_load_demo import expected_steps

# The steps a hosted copy had run before this piece, the last of them the
# one of the questionnaire with a return-by day
# (docs/specs/w1-when-it-is-due.md), and the list's length today: the two
# steps of who checked and what was sent
# (docs/specs/r1-who-checked-and-what-was-sent.md) come after this
# piece's two, the two of the inspections
# (docs/specs/m4-7-1-inspections.md) after those, the one of the agent
# that reads the photographs (docs/specs/m4-7-2-photograph-reading.md)
# after those, the two of the owners' emails
# (docs/specs/m4-2-1-owner-emails.md) after it, the one of the second
# budget (docs/specs/m3-4-where-the-assessments-go.md) after them, and the
# four of three more kinds (docs/specs/m4-7-3-three-more-kinds.md) last.
# Written out here, not taken from the code.
BEFORE = 62
ALL = 77
# Every load here stops at the list's 76th step, with `--steps 76`: the
# step after it, the drafted replies of the Owner reply agent
# (docs/specs/m4-2-2-owner-reply-agent.md), is another piece's, and
# server/world/tests/test_owner_reply_demo.py runs the whole list, also on
# a copy a visitor has used. A load that names `--steps` itself stops
# where it says.
LOADED = 76
# What a whole load executes after the first, apart from the steps: the two
# matchings of each of the fourteen reconciled months, once more.
MATCHINGS = 28
# What the list's 67th and 68th steps execute on a database that does not
# hold them: one command for each line of the file the first of them writes
# beside the world, which at the small scale holds 8 rule lines, 2 rounds,
# 200 photographs, 16 findings, 15 notices and 2 closings.
INSPECTIONS = 8 + 2 + 200 + 16 + 15 + 2
# What the list's 69th step leaves on a database that does not hold it, an
# audit entry for each: the Inspection agent is made, 98 readings are
# recorded, 7 findings and 6 closings are proposed, and the 6 closings are
# recorded as proposed.
READINGS = 1 + 98 + 7 + 6 + 6
# What the list's 70th and 71st steps execute on a database that does not
# hold them: one command for each line of the file the first of them writes
# beside the world, which at the small scale holds 16 owners' emails, 4
# replies and 1 setting aside.
OWNER_EMAILS = 16 + 4 + 1
# What the list's 72nd step executes on a database that does not hold it:
# one budget adopted, the world's of 2026 for the second association.
SECOND_BUDGET = 1
# What the list's last four steps leave on a database that does not hold
# them, an audit entry for each: one command for each line of the world's
# two second files, which at the small scale hold 2 documents, 5 rule
# lines, one round and its 10 photographs, and then the agent's reading of
# that round, 10 readings recorded and 6 findings proposed.
MORE_KINDS = 2 + 5 + 1 + 10 + 10 + 6
# The full scale's read-only member, as world/params.py writes them.
READ_ONLY = ("staff-readonly", "readonly@example.com", "read_only")
COMMAND = "set_staff_name"

GAINED = re.compile(r"; the company gained (\d+) audit entries$")


@pytest.fixture
def small_demo(monkeypatch: pytest.MonkeyPatch) -> None:
    """The demo's own steps, with the small scale in the first: step 1 then
    generates the world of seed 1 at the small scale, to whose staff the
    read-only member is added here. The staff password is set as the
    loader reads it."""
    monkeypatch.setenv("HA_STAFF_PASSWORD", PASSWORD)
    small = params.SCALES["small"]
    assert READ_ONLY in params.SCALES["full"].staff
    assert READ_ONLY not in small.staff
    monkeypatch.setitem(
        params.SCALES,
        "small",
        dataclasses.replace(small, staff=(*small.staff, READ_ONLY)),
    )
    first = demo.DEMO_STEPS[0]
    assert first.command == "generate_world"
    assert first.arguments == ("--seed", "1", "--scale", "full", "--out", demo.FOLDER)
    as_small = dataclasses.replace(
        first, arguments=("--seed", "1", "--scale", "small", "--out", demo.FOLDER)
    )
    monkeypatch.setattr(command, "DEMO_STEPS", (as_small, *demo.DEMO_STEPS[1:]))


def load_demo(folder: Path, *flags: str) -> Ran:
    """Run `load_demo` on `folder`, as `manage.py` does, through the
    list's 76th step: a `--steps` among the flags stands in its place."""
    return run("load_demo", folder, "--steps", str(LOADED), *flags)


def gained(ran: Ran) -> int:
    """How many audit entries a load that ended well said its company
    gained."""
    assert ran.exit_code == 0, ran.output
    found = GAINED.search(ran.output.splitlines()[-1])
    assert found is not None, ran.output
    return int(found.group(1))


def names(company_id: UUID, ids: Json) -> dict[str, str | None]:
    """What each staff member of the world is called in the database, by
    staff key."""
    set_company(company_id)
    stored = {
        str(staff_id): name
        for staff_id, name in StaffUser.objects.values_list("id", "name")
    }
    return {key: stored[staff_id] for key, staff_id in ids["staff"].items()}


def test_the_two_steps_follow_the_62_and_stand_before_who_checked() -> None:
    """protects=a copy that holds what the first 62 steps loaded gains the
    staff's names at its next load, since the two steps come after;
    fails_when=the two steps are missing, stand before the vendors'
    records' two or the step of the questionnaire with a return-by day, or
    anywhere but directly after the 62, as the 63rd and the 64th, one of
    the 62 before them is changed, moved or renumbered, or the second
    writes no report;
    no_claim=the list alone: the test below runs it. The two steps after
    these two, of who checked and what was sent, are held by
    signoffs/tests/test_demo.py, the two after those, of the
    inspections, by
    `test_the_two_steps_follow_the_66_and_stand_before_the_readings` of
    world/tests/test_inspections_demo.py, the one after those, of the
    agent's reading of the photographs, by
    `test_the_step_is_the_demos_69th` of
    agents/tests/test_photograph_readings_demo.py, the two after
    it, of the owners' emails, by
    `test_the_two_steps_are_the_demos_70th_and_71st` of
    world/tests/test_owner_emails_demo.py, the one after those, of the
    second budget, by `test_the_step_is_the_demos_72nd` of
    world/tests/test_second_budget_demo.py, and the four after it, of
    three more kinds, by `test_the_four_steps_are_the_demos_73rd_to_76th`
    of world/tests/test_more_kinds_demo.py.
    """
    folder = Path("/repo/var/world/seed-1-full")
    assert len(demo.DEMO_STEPS) == ALL
    lines = [
        (step.command, step.command_line(folder, expect_replay=False), step.report)
        for step in demo.DEMO_STEPS
    ]
    # The two after the 62, and before the thirteen steps that follow them.
    assert lines[BEFORE : BEFORE + 2] == [
        ("build_staff_names", ["--dir", str(folder)], None),
        ("load_staff_names", ["--dir", str(folder)], "staff-names-report.json"),
    ]
    assert len(lines[BEFORE + 2 :]) == 13
    assert REPORT_FILE == "staff-names-report.json"
    # The 62 before them are as they were, the vendors' records' two the
    # 60th and the 61st, and the step of the questionnaire with a
    # return-by day the 62nd.
    assert [(name, arguments) for name, arguments, _ in lines[:BEFORE]] == (
        expected_steps(folder)[:BEFORE]
    )
    assert [name for name, _, _ in lines[BEFORE - 3 : BEFORE]] == [
        "build_vendor_records",
        "load_vendor_records",
        "seed_lender_return_by",
    ]
    assert not any(step.takes_expect_replay for step in demo.DEMO_STEPS[BEFORE:])
    # Neither step is given an association, a month or a day. The two
    # after them, of who checked and what was sent, are given an
    # association and a month.
    for step in demo.DEMO_STEPS[BEFORE : BEFORE + 2]:
        assert step.arguments == ("--dir", demo.FOLDER)


@pytest.mark.django_db
def test_the_demo_gains_the_names_and_leaves_them_to_its_visitors(
    tmp_path: Path, small_demo: None
) -> None:
    """protects=a hosted copy that holds what the first 62 steps loaded
    gains the staff's names at its next load, once; and no release after
    that fails at the two steps, or sets a name, because of what a visitor
    called a staff member;
    fails_when=the two steps fail on the 62's database, execute another
    number of commands than the file has lines, execute anything at a
    later load, or a whole load exits other than 0 or sets a name where a
    visitor has changed one name, removed one and named the member who had
    none, or one of the visitor's three is gone;
    no_claim=seed 1 at the small scale with the read-only member added to
    its staff, in one process; the full world, a new process and a new
    disk for each load are scripts/check_prod.sh's; the visitor is the
    world's admin, and the command is called as the page calls it, not
    through a browser.
    """
    folder = tmp_path / "world"

    # 1. What a hosted copy holds today: the first 62 steps and nothing
    # more. No file of the names, and nobody has one.
    ran = load_demo(folder, "--steps", str(BEFORE))
    assert ran.exit_code == 0, ran.output
    assert ran.output.splitlines()[-1].startswith(
        f"load_demo: the first {BEFORE} of {ALL} steps ran; "
    )
    world, ids = read_world(folder), read_id_map(folder)
    assert (world["seed"], world["scale"]) == (1, "small")
    assert [member["key"] for member in world["staff"]] == [
        "staff-admin",
        "staff-manager-1",
        "staff-readonly",
    ]
    company_id = UUID(ids["company"])
    assert not (folder / STAFF_NAMES_FILE).exists()
    nobody = {"staff-admin": None, "staff-manager-1": None, "staff-readonly": None}
    assert names(company_id, ids) == nobody

    # 2. The next release: the whole list on that database. The 62 are
    # found there, but for the matchings; the two steps execute one
    # command for each line of the file the first of them wrote, the two
    # steps of who checked and what was sent after them three: the packet
    # recorded as given, its review as ratified, and one reconciliation as
    # reviewed, the two of the inspections after those one for each
    # line of the file the first of them wrote, the one of the agent
    # that reads the photographs after those an entry for each reading
    # and each proposal, the two of the owners' emails after it one for
    # each line of the file the first of them wrote, the one of the
    # second budget one adoption, and the four of three more kinds last,
    # one for each line of the world's second files and an entry for each
    # reading and each proposal of their round.
    ran = load_demo(folder)
    lines: list[Json] = [
        json.loads(line)
        for line in (folder / STAFF_NAMES_FILE).read_bytes().splitlines()
    ]
    assert lines == [
        {"key": "staff-admin", "name": "Morgan Ellery"},
        {"key": "staff-manager-1", "name": "Dana Whitcombe"},
    ]
    assert gained(ran) == (
        MATCHINGS
        + len(lines)
        + 3
        + INSPECTIONS
        + READINGS
        + OWNER_EMAILS
        + SECOND_BUDGET
        + MORE_KINDS
    )
    said = ran.output.splitlines()
    assert said[-15:-13] == [
        f"load_demo: step 63 (build_staff_names) of {ALL}: --dir {folder}",
        f"load_demo: step 64 (load_staff_names) of {ALL}: --dir {folder}",
    ]
    report = read_json(folder / REPORT_FILE)
    assert (report["commands_issued"], report["commands_executed"]) == (
        len(lines),
        len(lines),
    )
    loaded = {
        "staff-admin": "Morgan Ellery",
        "staff-manager-1": "Dana Whitcombe",
        "staff-readonly": None,
    }
    assert names(company_id, ids) == loaded
    assert run("verify_staff_names", folder).exit_code == 0

    # 3. The release after that executes nothing at all.
    assert gained(load_demo(folder, "--expect-replay", "--expect-entries", "0")) == 0
    assert names(company_id, ids) == loaded
    assert run("verify_staff_names", folder, "--expect-replay").exit_code == 0

    # 4. What a visitor may have done before a release: changed one name,
    # removed one, and named the member who had none.
    set_company(company_id)
    admin = staff_actor(UUID(ids["staff"]["staff-admin"]))
    visited = {
        "staff-admin": "Jordan Ellery",
        "staff-manager-1": None,
        "staff-readonly": "Avery Quillfeather",
    }
    for key, name in visited.items():
        executed(COMMAND, {"staff_user_id": ids["staff"][key], "name": name}, admin)
    assert names(company_id, ids) == visited

    # A whole load ends well and executes none, and the visitor's three
    # are there.
    assert gained(load_demo(folder, "--expect-replay", "--expect-entries", "0")) == 0
    assert names(company_id, ids) == visited
    # The check of the world's own names fails then, by design: it is no
    # step of the demo.
    ran = run("verify_staff_names", folder)
    assert ran.exit_code == 1
    assert "3 problems" in ran.output
