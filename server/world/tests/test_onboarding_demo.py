"""The demo's step of an association whose documents nobody has read, with
real commands, on the world of seed 1 at the small scale
(docs/specs/m5-1-association-onboarding.md, "The demo and the gate"; hosting
rule 4 of CLAUDE.md).

A copy that held what the first 79 steps loaded runs the list through this
piece's step on that database at its next release: the 79 are found there,
and the one step of this piece executes. The step after it, the reserve
plan, is server/world/tests/test_reserve_plan_demo.py's. Every release after
that runs this one again, on a database that visitors have used, and it must
then end well and execute nothing: a release that fails is a deploy that
fails.

Nothing is stubbed. The one thing that differs from a host is the scale, as
in server/world/tests/test_architectural_requests_demo.py. Every test here is
rolled back.
"""

import dataclasses
from collections import Counter
from pathlib import Path
from uuid import UUID

import pytest
from django.core.management import get_commands

from agents.tests.close_world import rolled_back
from audit.models import AuditEntry
from conftest import PASSWORD, executed
from documents.models import Document
from onboarding.models import AssociationRule, SheetReading, SheetRequest
from tenancy.context import set_company
from tenancy.models import Association, Ownership, Unit
from world import demo, quillmere
from world.management.commands import load_demo as command
from world.tests.loading import Ran, read_id_map, run
from world.tests.owner_mailing import MANAGER, person
from world.tests.test_load_demo import expected_steps

# The steps a hosted copy had run before this piece, the last of them the
# requests to change a home, the steps with this piece's own, which is where
# every load here stops, and the list. The step after it, a reserve plan
# (docs/specs/f1-reserve-fund-planner.md), is another piece's.
BEFORE = 79
THROUGH = ("--steps", "80")
ALL = 82
SEED = "seed_onboarding"
# The matchings of the fourteen reconciled months, once more at a second
# load.
MATCHING = "match_bank_statement"
MATCHINGS = 28
# What the step leaves on a copy nobody has used, an entry for each call.
BY_COMMAND = {"create_association": 1, "create_unit": 82, "record_document": 6}
GAINED = 89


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


def hosted_copy(folder: Path) -> UUID:
    """What a hosted copy holds before this piece: the first 79 steps. The
    company is left set."""
    ran = run("load_demo", folder, "--steps", str(BEFORE))
    assert ran.exit_code == 0, ran.output
    assert ran.output.splitlines()[-1].startswith(
        f"load_demo: the first {BEFORE} of {ALL} steps ran; "
    )
    company_id = UUID(read_id_map(folder)["company"])
    set_company(company_id)
    assert not Association.objects.filter(name=quillmere.NAME).exists()
    return company_id


def entries(company_id: UUID) -> Counter[str]:
    """How many audit entries the company holds of each command that was
    carried out, and of each that was not, under `<command> <outcome>`."""
    set_company(company_id)
    return Counter(
        name if outcome == "executed" else f"{name} {outcome}"
        for name, outcome in AuditEntry.objects.values_list("command_name", "outcome")
    )


def seed(folder: Path, company_id: UUID) -> list[str]:
    """The command by itself, which must end well: the lines it printed.
    The company is set again afterwards."""
    ran: Ran = run(SEED, folder)
    set_company(company_id)
    assert ran.exit_code == 0, ran.output
    return ran.output.splitlines()


def gained(count: int) -> str:
    return f"onboarding: the company gained {count} audit entries"


def test_the_step_is_the_demos_80th() -> None:
    """protects=hosting rule 4: `load_demo` holds its new step after every
    step a hosted copy holds, and no step that exists is changed;
    fails_when=the list holds another number of steps than 82; the step is
    missing, stands twice or anywhere but as the 80th; it is given anything
    but the folder, writes a report or is handed `--expect-replay`; one of
    the 79 before it is changed or moved; or the help or the docstring of
    `load_demo` does not name `--steps 79`;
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
    assert get_commands()[SEED] == "agents"
    said = "--steps 79 what it held before it gained an association"
    assert said in " ".join(command.Command.help.split())
    assert "--steps 79" in (command.__doc__ or "")


@pytest.mark.django_db
def test_the_next_release_gains_the_association_and_a_later_one_nothing(
    tmp_path: Path, small_demo: None, capsys: pytest.CaptureFixture[str]
) -> None:
    """protects=hosting rule 4 and "The demo": a hosted copy that holds the
    first 79 steps gains Quillmere Commons at its next load, once, on a copy
    that takes in no document from a person, and nobody has read it; a
    release after that, on a copy a visitor has used, executes nothing;
    fails_when=the first 80 steps gain other entries than the 28 matchings and
    the 89 of this step; the association has another number of homes than 82
    or of documents than six, or an owner; a request, a reading or a rule is
    stored; the step prints more than its one line; or, after a visitor had
    its documents read, those 80 steps exit other than 0 or gain an entry;
    no_claim=seed 1 at the small scale, in one process; the full world and
    a new process are scripts/check_prod.sh's.
    """
    folder = tmp_path / "world"
    company_id = hosted_copy(folder)
    before = entries(company_id)
    capsys.readouterr()

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("django.conf.settings.DOCUMENT_ENTRY", False)
        ran = run("load_demo", folder, *THROUGH, "--expect-replay")
    assert ran.exit_code == 0, ran.output
    total = MATCHINGS + sum(BY_COMMAND.values())
    assert total == MATCHINGS + GAINED == 117
    assert ran.output.splitlines()[-2:] == [
        f"load_demo: step {BEFORE + 1} ({SEED}) of {ALL}: --dir {folder}",
        (
            f"load_demo: the first {BEFORE + 1} of {ALL} steps ran; the company "
            f"gained {total} audit entries"
        ),
    ]
    said = [
        line
        for line in capsys.readouterr().out.splitlines()
        if line.startswith("onboarding")
    ]
    assert said == [gained(GAINED)]
    assert entries(company_id) - before == Counter({MATCHING: MATCHINGS} | BY_COMMAND)

    association = Association.objects.get(name=quillmere.NAME)
    assert (association.state, association.fiscal_year_start_month) == ("TX", 1)
    homes = Unit.objects.filter(association_id=association.id)
    assert homes.count() == 82
    assert not Ownership.objects.filter(unit__in=homes).exists()
    kinds = Document.objects.filter(association_id=association.id).values_list(
        "kind", flat=True
    )
    assert len(kinds) == 6 and list(kinds).count("amendment") == 1
    for table in (SheetRequest, SheetReading, AssociationRule):
        assert not table.objects.exists()

    # A visitor has them read, and the release after that finds it so.
    executed(
        "request_sheet_reading",
        {"association_id": str(association.id)},
        person(read_id_map(folder), MANAGER),
    )
    again = run(
        "load_demo", folder, *THROUGH, "--expect-replay", "--expect-entries", "0"
    )
    assert again.exit_code == 0, again.output
    set_company(company_id)
    assert SheetReading.objects.get().disposition == "usable"
    assert homes.count() == 82


@pytest.mark.django_db
def test_the_step_ends_well_where_a_visitor_took_the_name(
    tmp_path: Path, small_demo: None
) -> None:
    """protects=on a copy where a visitor added an association of this name
    before the step came, the release still ends well, and the visitor's
    association is left as it is;
    fails_when=the step exits other than 0, prints more than its line and the
    count, or adds a home or a document to the visitor's; or it adds a second
    association of the name;
    no_claim=seed 1 at the small scale; another refusal takes the same way
    out.
    """
    folder = tmp_path / "world"
    company_id = hosted_copy(folder)
    with rolled_back(company_id):
        executed(
            "create_association",
            {"name": quillmere.NAME, "kind": "condo", "state": "CO"},
            person(read_id_map(folder), "staff-admin"),
        )
        assert seed(folder, company_id) == [
            (
                f"onboarding: an association named {quillmere.NAME} is there already; "
                "the rest was left"
            ),
            # The refused call is an entry.
            gained(1),
        ]
        association = Association.objects.get(name=quillmere.NAME)
        assert association.kind == "condo"
        assert not Unit.objects.filter(association_id=association.id).exists()
        assert not Document.objects.filter(association_id=association.id).exists()
    set_company(company_id)
    assert seed(folder, company_id) == [gained(GAINED)]
    assert seed(folder, company_id) == [gained(0)]
