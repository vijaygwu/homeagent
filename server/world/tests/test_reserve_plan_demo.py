"""The demo's step of one reserve plan (criteria 13 and 35 of
docs/specs/f1-reserve-fund-planner.md; hosting rule 4 of CLAUDE.md).

What the step sends is read from the world's files, so the full world, the
one a host shows, is held here with no database: its plan is the spec's
worked example, and the two starts of the spec are what the independent
calculation of `world/oracle.py` gives. The step itself runs on the world
of seed 1 at the small scale, whose assoc-002 has other homes and other
costs. Every test here is rolled back.
"""

import dataclasses
import datetime
import json
import shutil
from collections import Counter
from pathlib import Path
from uuid import UUID

import pytest
from django.core.management import get_commands

from accounts.models import StaffUser
from agents.tests.close_world import rolled_back
from audit.models import AuditEntry
from conftest import PASSWORD
from documents.models import Document
from documents.tests.support import record, section
from ledger.statements import balance_sheet
from reserves.management.commands.seed_reserve_plan import payload
from reserves.models import ReservePlan
from reserves.projection import work_out
from reserves.tests.planning import example_plan
from reserves.tests.support import save
from tenancy.context import set_company
from world import demo
from world.documents import write_documents
from world.management.commands import load_demo as command
from world.oracle import expected
from world.replay import Target, read_target
from world.tests.conftest import Written
from world.tests.loading import read_id_map, run
from world.tests.owner_mailing import MANAGER, person
from world.tests.test_load_demo import expected_steps

# The steps a hosted copy had run before this piece, the steps with its own,
# which is where the loads here stop, and the list. The step after it, three
# bills to check (docs/specs/a1-agent-track-record.md), is another piece's.
BEFORE = 80
THROUGH = ("--steps", "81")
ALL = 82
SEED = "seed_reserve_plan"
SAVE = "save_reserve_plan"
ASSOCIATION = "assoc-002"
# The matchings of the fourteen reconciled months, once more at a second
# load.
MATCHING = "match_bank_statement"
MATCHINGS = 28


@pytest.fixture
def small_demo(monkeypatch: pytest.MonkeyPatch) -> None:
    """The demo's own steps, with the small scale in the first."""
    monkeypatch.setenv("HA_STAFF_PASSWORD", PASSWORD)
    first = demo.DEMO_STEPS[0]
    assert first.arguments == ("--seed", "1", "--scale", "full", "--out", demo.FOLDER)
    small = dataclasses.replace(
        first, arguments=("--seed", "1", "--scale", "small", "--out", demo.FOLDER)
    )
    monkeypatch.setattr(command, "DEMO_STEPS", (small, *demo.DEMO_STEPS[1:]))


def entries(company_id: UUID) -> Counter[str]:
    set_company(company_id)
    return Counter(AuditEntry.objects.values_list("command_name", flat=True))


def seed(folder: Path, company_id: UUID) -> str:
    """The step by itself, which must end well: the one line it printed."""
    ran = run(SEED, folder)
    set_company(company_id)
    assert ran.exit_code == 0, ran.output
    (line,) = ran.output.splitlines()
    return line


def sends_nothing(folder: Path, company_id: UUID, reason: str) -> None:
    """The step at one release and at the two after it: each says why
    nothing was sent, and none leaves an audit entry."""
    before = entries(company_id)
    for _ in range(3):
        assert seed(folder, company_id) == (
            f"{ASSOCIATION}: {SAVE}: {reason}, so nothing was sent"
        )
        assert entries(company_id) == before


def test_the_step_is_the_demos_81st() -> None:
    """protects=hosting rule 4: `load_demo` holds its new step after every
    step a hosted copy holds, and no step that exists is changed;
    fails_when=the list holds another number of steps than 82; the step is
    missing, stands twice or anywhere but as the 81st; it is given anything
    but the folder, writes a report or is handed `--expect-replay`; one of
    the 80 before it is changed or moved; or the help or the docstring of
    `load_demo` does not name `--steps 80`;
    no_claim=the list alone: the tests below run it.
    """
    folder = Path("/repo/var/world/seed-1-full")
    assert len(demo.DEMO_STEPS) == ALL
    lines = [
        (one.command, one.command_line(folder, expect_replay=True))
        for one in demo.DEMO_STEPS
    ]
    assert lines[BEFORE] == (SEED, ["--dir", str(folder)])
    assert demo.DEMO_STEPS[BEFORE].report is None
    assert [name for name, _ in lines].count(SEED) == 1
    assert [
        (one.command, one.command_line(folder, expect_replay=False))
        for one in demo.DEMO_STEPS[:BEFORE]
    ] == expected_steps(folder)[:BEFORE]
    assert get_commands()[SEED] == "reserves"
    assert "--steps 80 what it held before it gained its reserve plan," in " ".join(
        command.Command.help.split()
    )
    assert "`--steps 80` what it held before it gained its reserve plan," in " ".join(
        (command.__doc__ or "").split()
    )


def test_the_full_worlds_plan_is_the_specs(full_world: Written, tmp_path: Path) -> None:
    """protects=the plan a host shows is the worked example, its costs, its
    years and its sections read from the study on file (criterion 35);
    fails_when=what the step sends for the full world differs in anything
    from the inputs of the example, but for the ids of the two documents,
    or another month, name or staff member is given;
    no_claim=no call is made here: scripts/check_prod.sh reads the plan of
    a loaded host.
    """
    shutil.copy(full_world.folder / "world.json", tmp_path / "world.json")
    write_documents(tmp_path)
    inputs = example_plan()["inputs"]
    special = inputs["special_assessment"]
    assert special is not None
    ids = {
        "assoc-002:reserve_study": inputs["components"][0]["document_id"],
        "assoc-002:declaration": special["document_id"],
    }
    (tmp_path / "documents-report.json").write_text(json.dumps({"documents": ids}))
    world = full_world.world
    (association,) = [one for one in world["associations"] if one["key"] == ASSOCIATION]
    sent = payload(
        tmp_path,
        Target(world, UUID(int=1), ASSOCIATION, str(UUID(int=2)), association, {}),
    )
    assert sent == {
        "association_id": str(UUID(int=2)),
        "period": "2025-12",
        "name": "The roof in 2029",
        **inputs,
    }
    assert [
        one["staff"]
        for one in world["staff_assignments"]
        if one["association"] == ASSOCIATION
    ] == ["staff-manager-2"]


@pytest.mark.parametrize(
    ("key", "last_day", "balance", "cash", "owed_by_operating", "owed_to_vendors"),
    [
        (
            "assoc-002",
            datetime.date(2025, 12, 31),
            7_812_070,
            7_884_248,
            0,
            72_178,
        ),
        # The spec gives this one's balance alone.
        ("assoc-001", datetime.date(2025, 2, 28), 83_168_294, None, None, None),
    ],
)
def test_the_two_starts_of_the_spec(
    full_world: Written,
    key: str,
    last_day: datetime.date,
    balance: int,
    cash: int | None,
    owed_by_operating: int | None,
    owed_to_vendors: int | None,
) -> None:
    """protects=the reserve fund a host's plan starts from is the one the
    spec worked its example from (criterion 13);
    fails_when=the world's events give another fund on that day, by the
    calculation that shares no code with the ledger;
    no_claim=that a loaded ledger gives the same is held by
    scripts/check_prod.sh.
    """
    mine = [event for event in full_world.events if event["association"] == key]
    books = expected(full_world.world, mine, key, last_day).balances
    parts = (
        books["reserve_cash"],
        books["due_from_operating"],
        -books["reserve_payable"],
    )
    assert parts[0] + parts[1] - parts[2] == balance
    if cash is not None:
        assert parts == (cash, owed_by_operating, owed_to_vendors)


@pytest.mark.django_db
def test_the_next_release_gains_the_plan_and_a_later_one_nothing(
    tmp_path: Path, small_demo: None
) -> None:
    """protects=hosting rule 4 and criterion 35: a hosted copy that holds
    the first 80 steps gains one plan at its next load, once, and a release
    after that executes nothing;
    fails_when=the first 81 steps on that database gain other entries than the
    28 matchings and this step's one; the plan is not version 1 of
    assoc-002, from December 2025, by the staff member the world assigns,
    with what the step's own payload holds and the balance sheet's fund; it
    posts to the books; or the load after it exits other than 0 or gains an
    entry;
    no_claim=seed 1 at the small scale, in one process; the figures of the
    full world are held above and by scripts/check_prod.sh.
    """
    folder = tmp_path / "world"
    ran = run("load_demo", folder, "--steps", str(BEFORE))
    assert ran.exit_code == 0, ran.output
    assert ran.output.splitlines()[-1].startswith(
        f"load_demo: the first {BEFORE} of {ALL} steps ran; "
    )
    ids = read_id_map(folder)
    company_id = UUID(ids["company"])
    before = entries(company_id)
    assert not ReservePlan.objects.exists()

    ran = run("load_demo", folder, *THROUGH, "--expect-replay")
    assert ran.exit_code == 0, ran.output
    assert ran.output.splitlines()[-2:] == [
        f"load_demo: step {BEFORE + 1} ({SEED}) of {ALL}: --dir {folder}",
        (
            f"load_demo: the first {BEFORE + 1} of {ALL} steps ran; the company "
            f"gained {MATCHINGS + 1} audit entries"
        ),
    ]
    assert entries(company_id) - before == Counter({MATCHING: MATCHINGS, SAVE: 1})
    plan = ReservePlan.objects.select_related("period").get()
    target = read_target(folder, ASSOCIATION)
    assert str(plan.association_id) == target.association_id
    assert (plan.version, plan.name) == (1, "The roof in 2029")
    assert plan.period.first_day == datetime.date(2025, 12, 1)
    (staff_key,) = [
        one["staff"]
        for one in target.world["staff_assignments"]
        if one["association"] == ASSOCIATION
    ]
    assert (plan.made_by_type, str(plan.made_by_id)) == (
        "staff",
        ids["staff"][staff_key],
    )
    sent = payload(folder, target)
    assert plan.content["inputs"] == {
        name: value
        for name, value in sent.items()
        if name not in ("association_id", "period", "name")
    }
    start = plan.content["start"]
    sheet = balance_sheet(plan.association_id, plan.period.first_day)
    assert sheet is not None
    (reserve,) = [fund for fund in sheet["funds"] if fund["code"] == "reserve"]
    assert start["balance_cents"] == reserve["fund_balance"]["end_cents"]
    assert start["months_left"] == 0 and start["bills"] is not None
    assert plan.content == work_out(plan.content["inputs"], start)

    again = run(
        "load_demo", folder, *THROUGH, "--expect-replay", "--expect-entries", "0"
    )
    assert again.exit_code == 0, again.output
    set_company(company_id)
    assert ReservePlan.objects.count() == 1


@pytest.mark.django_db
def test_the_step_ends_well_where_a_visitor_stood_first(
    tmp_path: Path, small_demo: None
) -> None:
    """protects=a visitor's plan is left alone, and a release never fails
    for what a visitor did (criterion 35);
    fails_when=the step saves a plan beside a visitor's, where a section it
    cites was replaced or where its staff member may not save one; it exits
    other than 0, prints more than one line or leaves an audit entry there,
    at the first release or at either of the two after it; or it does not
    save the plan once nothing stands in the way;
    no_claim=seed 1 at the small scale, the step run by itself. A refusal
    for another reason is sent and leaves its entry: none is known.
    """
    folder = tmp_path / "world"
    ran = run("load_demo", folder, "--steps", str(BEFORE))
    assert ran.exit_code == 0, ran.output
    ids = read_id_map(folder)
    company_id = UUID(ids["company"])
    association_id = UUID(ids["associations"][ASSOCIATION])
    visitor = person(ids, MANAGER)

    with rolled_back(company_id):
        own = save(
            visitor,
            association_id,
            period="2025-12",
            name="A visitor's",
            last_year=2033,
        )
        sends_nothing(folder, company_id, "a plan is there")
        assert ReservePlan.objects.get() == own

    # An amendment of the study's section on the roofing.
    with rolled_back(company_id):
        study = Document.objects.get(
            association_id=association_id, kind="reserve_study"
        )
        record(
            visitor,
            association_id,
            kind="amendment",
            amends=study.id,
            sections=[section("2")],
        )
        sends_nothing(folder, company_id, "a section it cites was replaced")
        assert not ReservePlan.objects.exists()

    # And a staff member who may no longer save one.
    (staff_key,) = [
        one["staff"]
        for one in read_target(folder, ASSOCIATION).world["staff_assignments"]
        if one["association"] == ASSOCIATION
    ]
    with rolled_back(company_id):
        StaffUser.objects.filter(pk=ids["staff"][staff_key]).update(role="read_only")
        sends_nothing(
            folder, company_id, "the staff member who saves it may not save a plan"
        )
        assert not ReservePlan.objects.exists()
    before = entries(company_id)
    assert seed(folder, company_id) == f"{ASSOCIATION}: {SAVE} ended executed"
    assert ReservePlan.objects.get().version == 1
    assert entries(company_id) - before == Counter({SAVE: 1})


def test_a_missing_file_is_said_in_one_line(tmp_path: Path) -> None:
    """protects=a person who runs the step on an empty folder is told what
    to run first;
    fails_when=it exits 0, or ends in a traceback;
    no_claim=the files of the documents are asked for in the same way.
    """
    ran = run(SEED, tmp_path)
    assert ran.exit_code == 1
    assert "world.json" in ran.output and len(ran.output.splitlines()) == 1
