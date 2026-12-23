"""The demo's two steps of the vendors' records, with real commands, on
the world of seed 1 at the small scale (V2-23; hosting rule 4 of
CLAUDE.md).

A hosted copy holds what the first 59 steps loaded. Its next release runs
the whole list on that database: the 59 are found there, and the two steps
of the vendors' records execute: the file is written beside the world and
each of its lines is recorded as the system actor. Every release after
that runs the two again, on a database that visitors have used, and they
must then end well: a release that fails is a deploy that fails.

Nothing is stubbed. The one thing that differs from a host is the scale:
`DEMO_STEPS` of the command's module is put in place with `--scale small`
in its first step, as server/agents/tests/test_close_demo.py does.
scripts/check_prod.sh runs the full world in the image a host runs.
"""

import dataclasses
import datetime
import json
import re
from pathlib import Path
from uuid import UUID

import pytest

from conftest import PASSWORD, executed, staff_actor
from tenancy.context import set_company
from tenancy.models import Vendor
from vendors.models import VendorInsuranceCertificate, VendorLicense, VendorTaxForm
from vendors.standing import standing_facts, vendor_standing
from world import demo
from world.management.commands import load_demo as command
from world.tests.loading import Json, Ran, read_id_map, read_json, read_world, run
from world.tests.test_load_demo import expected_steps
from world.tests.upkeeping import the_four_steps_said
from world.vendor_records import REPORT_FILE, STATED_DAY, VENDOR_RECORDS_FILE

# The steps a hosted copy had run before this piece, and the list's length:
# this piece's two, after them the one of the questionnaire with a
# return-by day (docs/specs/w1-when-it-is-due.md), after it the two of
# the staff's names (docs/specs/n1-names-and-records.md), after them
# the two of who checked and what was sent
# (docs/specs/r1-who-checked-and-what-was-sent.md), after those the
# two of the inspections (docs/specs/m4-7-1-inspections.md), after
# those the one of the agent that reads the photographs
# (docs/specs/m4-7-2-photograph-reading.md), after it the two of the
# owners' emails (docs/specs/m4-2-1-owner-emails.md), after them the one
# of the second budget (docs/specs/m3-4-where-the-assessments-go.md), and
# after it the four of three more kinds
# (docs/specs/m4-7-3-three-more-kinds.md). Written out here, not taken
# from the code.
BEFORE = 59
ALL = 81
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
# What the step after this piece's two executes on a database that does
# not hold it: one questionnaire taken in.
RETURN_BY = 1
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

GAINED = re.compile(r"; the company gained (\d+) audit entries$")


@pytest.fixture
def small_demo(monkeypatch: pytest.MonkeyPatch) -> None:
    """The demo's own steps, with the small scale in the first: step 1 then
    generates the world of seed 1 at the small scale. The staff password is
    set as the loader reads it."""
    monkeypatch.setenv("HA_STAFF_PASSWORD", PASSWORD)
    first = demo.DEMO_STEPS[0]
    assert first.command == "generate_world"
    assert first.arguments == ("--seed", "1", "--scale", "full", "--out", demo.FOLDER)
    small = dataclasses.replace(
        first, arguments=("--seed", "1", "--scale", "small", "--out", demo.FOLDER)
    )
    monkeypatch.setattr(command, "DEMO_STEPS", (small, *demo.DEMO_STEPS[1:]))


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


def rows(company_id: UUID) -> dict[str, int]:
    """How many rows of each of the three tables the company holds."""
    set_company(company_id)
    return {
        "tax_form": VendorTaxForm.objects.count(),
        "insurance": VendorInsuranceCertificate.objects.count(),
        "license": VendorLicense.objects.count(),
    }


def test_the_two_steps_follow_the_59_and_stand_before_the_return_by_day() -> None:
    """protects=a copy that holds what the first 59 steps loaded gains the
    vendors' records at its next load, since the two steps come after;
    fails_when=the two steps are missing, stand before the close desk's
    four or anywhere but directly after them, as the 60th and the 61st,
    one of the 59 before them is changed, moved or renumbered, the second
    writes no report, or the two of the staff's names are not the 63rd and
    the 64th;
    no_claim=the list alone: the test below runs it. The one step after
    the two, of the questionnaire with a return-by day, is held by
    agents/tests/test_return_by_demo.py, the two of the staff's names
    after it by world/tests/test_staff_names_demo.py, the two of who
    checked and what was sent after those by signoffs/tests/test_demo.py,
    the two of the inspections after those by
    `test_the_two_steps_follow_the_66_and_stand_before_the_readings` of
    world/tests/test_inspections_demo.py, the one of the agent's
    reading of the photographs by `test_the_step_is_the_demos_69th` of
    agents/tests/test_photograph_readings_demo.py, the two of the
    owners' emails by
    `test_the_two_steps_are_the_demos_70th_and_71st` of
    world/tests/test_owner_emails_demo.py, the one of the second budget
    by `test_the_step_is_the_demos_72nd` of
    world/tests/test_second_budget_demo.py, and the four of three more
    kinds, the list's last, by
    `test_the_four_steps_are_the_demos_73rd_to_76th` of
    world/tests/test_more_kinds_demo.py.
    """
    folder = Path("/repo/var/world/seed-1-full")
    assert len(demo.DEMO_STEPS) == ALL
    lines = [
        (step.command, step.command_line(folder, expect_replay=False), step.report)
        for step in demo.DEMO_STEPS
    ]
    # The two after the 59, and before the sixteen steps that follow them:
    # the one of the questionnaire with a return-by day, after it the two
    # of the staff's names, after them the two of who checked and what
    # was sent, after those the two of the inspections, after those the
    # one of the agent's reading of the photographs, after it the two
    # of the owners' emails, after them the one of the second budget, and
    # after it the four of three more kinds, which are the list's last.
    assert lines[BEFORE : BEFORE + 2] == [
        ("build_vendor_records", ["--dir", str(folder)], None),
        ("load_vendor_records", ["--dir", str(folder)], "vendor-records-report.json"),
    ]
    assert len(lines[BEFORE + 2 :]) == 20
    assert lines[BEFORE + 3 : BEFORE + 5] == [
        ("build_staff_names", ["--dir", str(folder)], None),
        ("load_staff_names", ["--dir", str(folder)], "staff-names-report.json"),
    ]
    assert REPORT_FILE == "vendor-records-report.json"
    # The 59 before them are as they were, the close desk's four the 56th
    # to the 59th.
    assert [(name, arguments) for name, arguments, _ in lines[:BEFORE]] == (
        expected_steps(folder)[:BEFORE]
    )
    assert [name for name, _, _ in lines[BEFORE - 4 : BEFORE]] == [
        "replay_events",
        "adopt_world_budget",
        "import_statements",
        "seed_close_desk",
    ]
    assert not any(step.takes_expect_replay for step in demo.DEMO_STEPS[BEFORE:])
    # Neither step is given an association, a month or a day, and neither
    # are the three after them. The two after those, of who checked and
    # what was sent, are given an association and a month.
    for step in demo.DEMO_STEPS[BEFORE : BEFORE + 5]:
        assert step.arguments == ("--dir", demo.FOLDER)


@pytest.mark.django_db
def test_the_demo_gains_the_vendors_records_and_leaves_them_to_its_visitors(
    tmp_path: Path, small_demo: None
) -> None:
    """protects=a hosted copy that holds what the first 59 steps loaded
    gains the vendors' records at its next load, once; and no release after
    that fails at the two steps, or records anything, because of what a
    visitor recorded for a vendor;
    fails_when=the two steps fail on the 59's database, execute another
    number of commands than the file has lines, execute anything at a later
    load, or a whole load exits other than 0 or records a row where a
    visitor has recorded a tax form, a newer certificate and a license and
    has made a vendor inactive, or the visitor's rows are gone;
    no_claim=seed 1 at the small scale, in one process; the full world, a
    new process and a new disk for each load are scripts/check_prod.sh's;
    the visitor is the world's admin, and the commands are called as the
    page calls them, not through a browser.
    """
    folder = tmp_path / "world"

    # 1. What a hosted copy holds today: the first 59 steps and nothing
    # more. No file of the records, and no row of the three tables.
    ran = load_demo(folder, "--steps", str(BEFORE))
    assert ran.exit_code == 0, ran.output
    assert ran.output.splitlines()[-1].startswith(
        f"load_demo: the first {BEFORE} of {ALL} steps ran; "
    )
    world, ids = read_world(folder), read_id_map(folder)
    assert (world["seed"], world["scale"]) == (1, "small")
    company_id = UUID(ids["company"])
    assert not (folder / VENDOR_RECORDS_FILE).exists()
    assert rows(company_id) == {"tax_form": 0, "insurance": 0, "license": 0}

    # 2. The next release: the whole list on that database. The 59 are
    # found there, but for the matchings; the two steps execute one
    # command for each line of the file the first of them wrote, and the
    # step after them one more, its questionnaire, the two of the staff's
    # names after it one for each line of theirs, the two of who checked
    # and what was sent after those three: the packet given, its review
    # ratified, and one reconciliation reviewed, the two of the
    # inspections one for each line of theirs, the one of the agent
    # that reads the photographs an entry for each reading and each
    # proposal, the two of the owners' emails one for each line of
    # theirs, the one of the second budget one adoption, and the four of
    # three more kinds, the list's last, one for each line of the world's
    # second files and an entry for each reading and each proposal of
    # their round.
    ran = load_demo(folder)
    lines: list[Json] = [
        json.loads(line)
        for line in (folder / VENDOR_RECORDS_FILE).read_bytes().splitlines()
    ]
    assert len(lines) > 90
    names = len((folder / "staff-names.jsonl").read_bytes().splitlines())
    assert names > 0
    assert gained(ran) == (
        MATCHINGS
        + len(lines)
        + RETURN_BY
        + names
        + 3
        + INSPECTIONS
        + READINGS
        + OWNER_EMAILS
        + SECOND_BUDGET
        + MORE_KINDS
    )
    said = ran.output.splitlines()
    month = f"--dir {folder} --association assoc-001 --period 2025-02"
    assert said[-18:-1] == [
        f"load_demo: step 60 (build_vendor_records) of {ALL}: --dir {folder}",
        f"load_demo: step 61 (load_vendor_records) of {ALL}: --dir {folder}",
        f"load_demo: step 62 (seed_lender_return_by) of {ALL}: --dir {folder}",
        f"load_demo: step 63 (build_staff_names) of {ALL}: --dir {folder}",
        f"load_demo: step 64 (load_staff_names) of {ALL}: --dir {folder}",
        f"load_demo: step 65 (seed_packet_signoffs) of {ALL}: {month}",
        f"load_demo: step 66 (seed_reconciliation_review) of {ALL}: {month}",
        f"load_demo: step 67 (build_inspections) of {ALL}: --dir {folder}",
        f"load_demo: step 68 (load_inspections) of {ALL}: --dir {folder}",
        (
            f"load_demo: step 69 (seed_photograph_readings) of {ALL}: "
            f"--dir {folder} --association assoc-001"
        ),
        f"load_demo: step 70 (build_owner_emails) of {ALL}: --dir {folder}",
        f"load_demo: step 71 (load_owner_emails) of {ALL}: --dir {folder}",
        f"load_demo: step 72 (seed_second_budget) of {ALL}: --dir {folder}",
        *the_four_steps_said(folder, ALL),
    ]
    report = read_json(folder / REPORT_FILE)
    assert (report["commands_issued"], report["commands_executed"]) == (
        len(lines),
        len(lines),
    )
    loaded = {
        kind: sum(1 for line in lines if line["record"] == kind)
        for kind in ("tax_form", "insurance", "license")
    }
    assert rows(company_id) == loaded
    assert run("verify_vendor_records", folder).exit_code == 0
    # On the stated day the five that differ stand one in each state, and
    # the database's own facts say so.
    set_company(company_id)
    facts = standing_facts(UUID(value) for value in ids["vendors"].values())
    day = datetime.date.fromisoformat(STATED_DAY)
    states = sorted(
        state
        for state in (vendor_standing(one, day) for one in facts.values())
        if state != "good"
    )
    assert states == [
        "insurance_expired",
        "insurance_expiring",
        "license_expired",
        "license_expiring",
        "no_tax_form",
    ]

    # 3. The release after that executes nothing at all.
    assert gained(load_demo(folder, "--expect-replay", "--expect-entries", "0")) == 0
    assert rows(company_id) == loaded
    assert run("verify_vendor_records", folder, "--expect-replay").exit_code == 0

    # 4. What a visitor may have done before a release: recorded a tax
    # form for the vendor that had none, a newer certificate and a
    # license, and made one vendor inactive.
    without_form = sorted(vendor["key"] for vendor in world["vendors"])[
        (4 * len(world["vendors"])) // 12
    ]
    assert not any(
        line["vendor"] == without_form and line["record"] == "tax_form"
        for line in lines
    )
    (admin_key,) = [row["key"] for row in world["staff"] if row["role"] == "admin"]
    set_company(company_id)
    admin = staff_actor(UUID(ids["staff"][admin_key]))
    form_id = executed(
        "record_vendor_tax_form",
        {
            "vendor_id": ids["vendors"][without_form],
            "received_on": "2026-12-16",
            "tax_classification": "s_corporation",
        },
        admin,
    )["tax_form_id"]
    certificate_id = executed(
        "record_vendor_insurance",
        {
            "vendor_id": ids["vendors"]["vendor-001"],
            "kind": "general_liability",
            "carrier": "Dunmere Property Mutual",
            "policy_number": "DEMO-GL-000777",
            "expires_on": "2032-01-01",
        },
        admin,
    )["certificate_id"]
    license_id = executed(
        "record_vendor_license",
        {
            "vendor_id": ids["vendors"]["vendor-002"],
            "license_number": "DEMO-LIC-000777",
            "issued_by": "Demo licensing board",
            "expires_on": "2032-01-01",
        },
        admin,
    )["license_id"]
    executed(
        "update_vendor",
        {"vendor_id": ids["vendors"]["vendor-003"], "is_active": False},
        admin,
    )
    visited = {kind: count + 1 for kind, count in loaded.items()}
    assert rows(company_id) == visited

    # A whole load ends well and executes none, and the visitor's rows are
    # there, with the vendor still inactive.
    assert gained(load_demo(folder, "--expect-replay", "--expect-entries", "0")) == 0
    assert rows(company_id) == visited
    set_company(company_id)
    assert VendorTaxForm.objects.filter(pk=form_id).exists()
    assert VendorInsuranceCertificate.objects.filter(pk=certificate_id).exists()
    assert VendorLicense.objects.filter(pk=license_id).exists()
    assert Vendor.objects.get(pk=ids["vendors"]["vendor-003"]).is_active is False
    # The vendor that had no tax form is in good standing now: the
    # visitor's form stands.
    (now,) = standing_facts([UUID(ids["vendors"][without_form])]).values()
    assert vendor_standing(now, day) == "good"
    # The check of the world's own rows fails then, by design: it is no
    # step of the demo.
    ran = run("verify_vendor_records", folder)
    assert ran.exit_code == 1
    assert "3 problems" in ran.output
