"""The demo's step of the second budget, with real commands, on the world
of seed 1 at the small scale (criterion 11 and "What the demo gains" of
docs/specs/m3-4-where-the-assessments-go.md; hosting rule 4 of CLAUDE.md).

A hosted copy holds what the first 71 steps loaded: the world's budget of
2025 for each of its three associations that have books, and the fiscal
year 2025 of `assoc-002` closed. Its next release runs the whole list on
that database: the 71 are found there, and the 72nd step adopts the
world's budget of 2026 for `assoc-002`, as the system actor, so that one
association has the budgets of two years. Every release after that runs
the step again, on a database that visitors have used, and it must then
end well and send nothing: a fiscal year has one budget, a budget is never
changed, and a release that fails is a deploy that fails.

The seed is shown by itself first, on a small world that is loaded and
whose `assoc-002` has a ledger and its budget of 2025, and then through
`load_demo`, with every step of the demo before it, as
server/world/tests/test_owner_emails_demo.py shows the two steps before
it. Nothing is stubbed but the seed's look, in the one test that says so:
`budget_stands` of the command's module is answered there as if no budget
stood, which is how a person's adoption between the look and the call is
shown in one process. The one thing that differs from a host in the loads
is the scale: `DEMO_STEPS` of the command's module is put in place with
`--scale small` in its first step. scripts/check_prod.sh holds the full
world.

The list has four steps after this one, those of three more kinds
(docs/specs/m4-7-3-three-more-kinds.md). The loads here stop at the 72nd
step, with `--steps 72`: each is held under `--expect-replay` on a copy
that holds the first 71 steps, which the two loads of the world's second
files, the 74th and the 75th, would not pass the first time they run.
What the four do on such a copy is server/world/tests/
test_more_kinds_demo.py's.

Every test here is rolled back.
"""

import dataclasses
import datetime
import re
import shutil
from collections import Counter
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from django.core.management import get_commands

from actions.actor import Actor
from agents.tests.close_world import rolled_back
from audit.models import AuditEntry
from conftest import PASSWORD, executed, run_command, staff_actor
from ledger.models import Account, Budget, BudgetLine, JournalEntry
from tenancy.context import set_company
from world import demo
from world.budget import world_budget
from world.generator import WORLD_FILE
from world.loader import ID_MAP_FILE
from world.management.commands import load_demo as command
from world.management.commands import seed_second_budget as seed
from world.replay import Target, read_target
from world.tests.conftest import Written
from world.tests.loading import (
    Json,
    Ran,
    read_id_map,
    read_world,
    run,
    write_world_file,
)
from world.tests.replaying import copy_dir, loaded_dir, replay
from world.tests.test_load_demo import expected_steps

# The steps a hosted copy had run before this piece, the last of them the
# second of the owners' emails (docs/specs/m4-2-1-owner-emails.md), and
# the list's length with this piece's one and, after it, the four of three
# more kinds (docs/specs/m4-7-3-three-more-kinds.md). Written out here,
# not taken from the code.
BEFORE = 71
ALL = 76
# What a load here is handed so that it stops at this piece's step, the
# 72nd: the four after it are another piece's.
THROUGH = ("--steps", "72")
STEP = "seed_second_budget"
# The association the step adopts a budget for and the year, and the two
# other associations of the demo that have books. Written out here: the
# step is given neither.
FIRST = "assoc-001"
SECOND = "assoc-002"
THIRD = "assoc-003"
YEAR = 2026
# The key the step's one call is sent under, for seed 1 at the small
# scale: the one `manage.py adopt_world_budget` sends that year's under.
KEY = "world:1:small:adopt_budget:assoc-002:2026"
ADOPT = "adopt_budget"
# What a whole load executes after the first, apart from the steps: the two
# matchings of each of the fourteen reconciled months, once more.
MATCHINGS = 28
MATCHING = "match_bank_statement"
# What the step executes on a database that does not hold it: one budget
# adopted.
SECOND_BUDGET = 1
# The one line the step prints, for each of its four endings that are no
# failure.
ADOPTED = "assoc-002 2026: adopt_budget ended executed"
REPLAYED = "assoc-002 2026: adopt_budget ended executed (replayed)"
THERE = "assoc-002 2026: a budget of that year is there, so nothing was sent"
ADOPTED_FIRST = (
    "assoc-002 2026: adopt_budget ended rejected_invalid (already_adopted): "
    "a budget of that year was adopted first, and it stands"
)
# The line of a call that is refused for another reason, which is a
# failure: the one `manage.py adopt_world_budget` prints.
KEY_HELD = "assoc-002 2026: adopt_budget ended rejected_invalid (key_reuse_mismatch)"
# The sixteen accounts of the world's budget, by their roles: the two
# assessments, the interest, the bank's fee, the nine trades of the
# operating fund and the three of the reserve fund.
ROLES = (
    "operating_assessment_revenue",
    "reserve_assessment_revenue",
    "reserve_interest_income",
    "expense_bank_fees",
    "expense_landscaping",
    "expense_pool",
    "expense_janitorial",
    "expense_pest_control",
    "expense_plumbing",
    "expense_electrical",
    "expense_hvac",
    "expense_general_handyman",
    "expense_tree_service",
    "expense_roofing",
    "expense_painting",
    "expense_paving",
)
# The day the direct tests replay an association's events through, which
# sets its ledger up: the first day of the world.
LEDGER_DAY = "2025-01-01"
# What a person adopts in these tests: a budget of two accounts, with a
# figure of its own for each month, adopted on a day of its own. The
# world's budget has sixteen accounts and one figure for all twelve months
# of each, so no line of this one is the world's.
PERSONS_DAY = datetime.date(2025, 11, 18)
PERSONS_LINES = {
    "operating_assessment_revenue": [1_000_000 + 1_000 * month for month in range(12)],
    "expense_landscaping": [40_000 + 100 * month for month in range(12)],
}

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
    """Run `load_demo` on `folder`, as `manage.py` does."""
    return run("load_demo", folder, *flags)


def gained(ran: Ran) -> int:
    """How many audit entries a load that ended well said its company
    gained."""
    assert ran.exit_code == 0, ran.output
    found = GAINED.search(ran.output.splitlines()[-1])
    assert found is not None, ran.output
    return int(found.group(1))


def entries_by_command(company_id: UUID) -> Counter[str]:
    """How many audit entries the company holds of each command that was
    carried out, and of each that was not, under `<command> <outcome>`."""
    set_company(company_id)
    return Counter(
        name if outcome == "executed" else f"{name} {outcome}"
        for name, outcome in AuditEntry.objects.values_list("command_name", "outcome")
    )


@dataclasses.dataclass(frozen=True)
class Loaded:
    """A world that is loaded, as its folder's two files describe it, and
    the world's admin, who is the person of these tests."""

    folder: Path
    world: Json
    ids: Json
    company_id: UUID
    admin: Actor

    def association(self, key: str) -> UUID:
        return UUID(self.ids["associations"][key])


def read_loaded(folder: Path) -> Loaded:
    """What the two files of `folder` say of the world loaded from it. The
    company is left set."""
    world, ids = read_world(folder), read_id_map(folder)
    assert (world["seed"], world["scale"]) == (1, "small")
    company_id = UUID(ids["company"])
    set_company(company_id)
    (admin_key,) = [row["key"] for row in world["staff"] if row["role"] == "admin"]
    admin = staff_actor(UUID(ids["staff"][admin_key]))
    assert admin.type == "staff" and admin.id is not None
    return Loaded(folder, world, ids, company_id, admin)


def a_loaded_world(folder: Path, small_world: Written, *with_a_ledger: str) -> Loaded:
    """Seed 1's small world, loaded from the new folder `folder`, with the
    ledger of each association named set up as the demo sets one up, by a
    replay of its events, here through the world's first day alone; and,
    where `assoc-002` is among them, with the world's budget of 2025
    adopted for it, as the demo's 14th step adopts it. HA_STAFF_PASSWORD
    must be set. The company is left set."""
    folder.mkdir()
    loaded_dir(folder, small_world)
    for association in with_a_ledger:
        replayed = replay(folder, association, through=LEDGER_DAY)
        assert replayed.exit_code == 0, replayed.output
    if SECOND in with_a_ledger:
        adopted = run(
            "adopt_world_budget", folder, "--association", SECOND, "--year", "2025"
        )
        assert adopted.exit_code == 0, adopted.output
    return read_loaded(folder)


@dataclasses.dataclass(frozen=True)
class Adopted:
    """One budget as the database holds it: the day its adoption counts
    from, who adopted it, and for each of its accounts, by the account's
    role, its amounts for the year's twelve months in order."""

    adopted_on: datetime.date
    by_type: str
    by_id: UUID | None
    lines: dict[str, list[int]]


def first_month(year: int) -> datetime.date:
    return datetime.date(year, 1, 1)


def budgets(association_id: UUID) -> list[datetime.date]:
    """The fiscal years an association has a budget for, each by its first
    month, in order. The company must be set."""
    return list(
        Budget.objects.filter(association_id=association_id)
        .order_by("first_month")
        .values_list("first_month", flat=True)
    )


def budget_of(association_id: UUID, year: int) -> Adopted:
    """The one budget an association holds for the fiscal year that starts
    in January of `year`, each of its accounts held to one amount for each
    of that year's twelve months. The company must be set."""
    (budget,) = Budget.objects.filter(
        association_id=association_id, first_month=first_month(year)
    )
    months = [datetime.date(year, month, 1) for month in range(1, 13)]
    by_role: dict[str, list[tuple[datetime.date, int]]] = {}
    for role, month, cents in (
        BudgetLine.objects.filter(budget_id=budget.id)
        .order_by("month")
        .values_list("account__role", "month", "amount_cents")
    ):
        by_role.setdefault(role, []).append((month, cents))
    for role, amounts in by_role.items():
        assert [month for month, _ in amounts] == months, role
    return Adopted(
        budget.adopted_on,
        budget.adopted_by_type,
        budget.adopted_by_id,
        {role: [cents for _, cents in amounts] for role, amounts in by_role.items()},
    )


def budget_rows(company_id: UUID) -> dict[str, list[dict[str, Any]]]:
    """Every row of the two budget tables the company holds, whole, with
    its id and the time it was stored."""
    set_company(company_id)
    return {
        "ledger_budget": [dict(row) for row in Budget.objects.order_by("id").values()],
        "ledger_budget_line": [
            dict(row) for row in BudgetLine.objects.order_by("id").values()
        ],
    }


def rows_more(
    before: dict[str, list[dict[str, Any]]], after: dict[str, list[dict[str, Any]]]
) -> dict[str, int]:
    """How many rows each of the two tables holds in `after` that it did
    not hold in `before`, every row of `before` being in `after` as it
    was."""
    more = {}
    for table, rows in before.items():
        assert [row for row in rows if row not in after[table]] == [], table
        more[table] = len([row for row in after[table] if row not in rows])
    return more


def a_persons_budget(held: Loaded, association: str, year: int) -> Adopted:
    """The world's admin adopts a budget of the test's own for a year of
    an association, through the ledger's own command, under a key of the
    call's own. Returns the budget as the database must then hold it. The
    company must be set."""
    association_id = held.ids["associations"][association]
    accounts = dict(
        Account.objects.filter(
            association_id=association_id, role__in=PERSONS_LINES
        ).values_list("role", "id")
    )
    assert sorted(accounts) == sorted(PERSONS_LINES)
    executed(
        ADOPT,
        {
            "association_id": association_id,
            "first_month": f"{year:04d}-01",
            "adopted_on": PERSONS_DAY.isoformat(),
            "lines": [
                {"account_id": str(accounts[role]), "monthly_cents": cents}
                for role, cents in PERSONS_LINES.items()
            ],
        },
        held.admin,
    )
    return Adopted(PERSONS_DAY, "staff", held.admin.id, PERSONS_LINES)


def the_worlds_budget(world: Json) -> Adopted:
    """The budget the step leaves, written against the world's own rule:
    adopted on the year's first day, as the system actor, the sixteen
    accounts each with that rule's one figure for all twelve months."""
    figures = world_budget(world, SECOND, YEAR)
    assert sorted(figures) == sorted(ROLES) and len(ROLES) == 16
    return Adopted(
        first_month(YEAR),
        "system",
        None,
        {role: [figures[role]] * 12 for role in ROLES},
    )


def the_steps_call(company_id: UUID) -> list[tuple[Any, ...]]:
    """Every audit entry under the key of the step's one call: its
    command, how it ended, the refusal's code, who called, and the
    association and the fiscal year it names."""
    set_company(company_id)
    return [
        (
            entry.command_name,
            entry.outcome,
            entry.error_code,
            entry.actor_type,
            entry.actor_id,
            entry.association_id,
            entry.payload["first_month"],
        )
        for entry in AuditEntry.objects.filter(idempotency_key=KEY)
    ]


def test_the_step_is_the_demos_72nd() -> None:
    """protects=criterion 11: `load_demo` holds the step as its 72nd, after
    every step a hosted copy holds, so that a copy that holds what the
    first 71 steps loaded gains the second budget at its next load;
    fails_when=the list holds another number of steps than 76, the step is
    missing, stands twice or anywhere but 72nd, another step stands 72nd,
    it is given anything but the folder, writes a report or is handed
    `--expect-replay`, one of the 71 before it is changed, moved or
    renumbered, `manage.py` has no such command in the app `world`, the
    command takes an association, a year or `--expect-replay`, the help or
    the docstring of `load_demo` does not name `--steps 71` with the
    second budget, or the association and the year the command reads from
    `world.demo` are not `assoc-002` and 2026;
    no_claim=the list alone: the tests below run it. The 71 are held to
    the list world/tests/test_load_demo.py writes out.
    """
    folder = Path("/repo/var/world/seed-1-full")
    assert len(demo.DEMO_STEPS) == ALL
    lines = [
        (one.command, one.command_line(folder, expect_replay=False), one.report)
        for one in demo.DEMO_STEPS
    ]
    # The one after the 71, the 72nd by its place.
    assert lines[BEFORE : BEFORE + 1] == [(STEP, ["--dir", str(folder)], None)]
    # The 71 before it are as they were, the two of the owners' emails the
    # 70th and the 71st.
    assert [(name, arguments) for name, arguments, _ in lines[:BEFORE]] == (
        expected_steps(folder)[:BEFORE]
    )
    assert [name for name, _, _ in lines[BEFORE - 2 : BEFORE]] == [
        "build_owner_emails",
        "load_owner_emails",
    ]
    names = [name for name, _, _ in lines]
    assert names.count(STEP) == 1
    # The association's budget of the year before is adopted by the 14th
    # step, once its ledger is set up by the 13th.
    year = ["--dir", str(folder), "--association", SECOND]
    assert lines[12:14] == [
        ("replay_events", [*year, "--through", "2025-01-31"], "replay-report.json"),
        ("adopt_world_budget", [*year, "--year", "2025"], None),
    ]
    # It is given the folder alone, writes no report, and is not handed
    # `--expect-replay`: a load holds it by its entries.
    the_step = demo.DEMO_STEPS[BEFORE]
    assert demo.DEMO_STEPS.index(the_step) == BEFORE
    assert the_step.command == STEP
    assert the_step.arguments == ("--dir", demo.FOLDER)
    assert the_step.report is None and not the_step.takes_expect_replay
    assert the_step.command_line(folder, expect_replay=True) == ["--dir", str(folder)]
    assert get_commands()[STEP] == "world"
    # The association and the year are the demo's own, the association
    # whose year is closed and the year after that one, and the command
    # takes neither, nor the flag: each is refused before anything is read.
    assert (demo.YEAR_ASSOCIATION, demo.YEAR + 1) == (SECOND, YEAR)
    for more in (("--association", SECOND), ("--year", "2026"), ("--expect-replay",)):
        refused = run(STEP, folder, *more)
        assert refused.exit_code != 0
        assert f"unrecognized arguments: {' '.join(more)}" in refused.output
    # `load_demo` says how to load what the demo held before the step, in
    # its help and in its docstring.
    said = "--steps 71 what it held before it gained its second budget"
    assert said in " ".join(command.Command.help.split())
    assert command.__doc__ is not None
    assert f"`--steps 71` {said.removeprefix('--steps 71 ')}" in " ".join(
        command.__doc__.split()
    )


@pytest.mark.django_db
def test_the_seed_adopts_the_worlds_budget_and_run_again_executes_nothing(
    tmp_path: Path, small_world: Written, staff_password: str
) -> None:
    """protects=criterion 11: the seed adopts the world's budget of 2026
    for `assoc-002` where none stands, beside the budget of 2025 the
    association holds, and executes nothing on a second run;
    fails_when=on a loaded world whose `assoc-002` has a ledger and its
    budget of 2025 the seed exits other than 0, prints anything but its
    one line, leaves `assoc-002` with other budgets than those of 2025
    and 2026 or the one of 2025 changed, adopts on another day than
    2026-01-01 or as another actor than the system, under another key
    than `adopt_world_budget` sends that year's, writes for one of the
    sixteen accounts another amount in one of the twelve months than
    `world.budget.world_budget` gives for 2026, or for the two assessment
    accounts another than the units of `assoc-002` times the figures
    `world.json` holds for 2026, writes another audit entry than one
    `adopt_budget` that was carried out, or posts an entry into any
    books; or, run again, exits other than 0, writes an audit entry,
    changes, adds or removes a row of `ledger_budget` or
    `ledger_budget_line`, or does not say that a budget of that year is
    there;
    no_claim=seed 1 at the small scale, by the command alone:
    `assoc-002` has no closed month here, which the adoption does not
    ask for; the load of a hosted copy is the last test's.
    """
    held = a_loaded_world(tmp_path / "world", small_world, SECOND)
    folder, company_id, world = held.folder, held.company_id, held.world
    second = held.association(SECOND)
    # What the association holds: the budget of 2025, the demo's own.
    assert budgets(second) == [first_month(2025)]
    of_2025 = budget_of(second, 2025)
    assert (of_2025.adopted_on, of_2025.by_type) == (first_month(2025), "system")
    before_rows, before = budget_rows(company_id), entries_by_command(company_id)
    posted = JournalEntry.objects.count()

    # The first run: one line, and exit 0.
    ran = run(STEP, folder)
    assert (ran.exit_code, ran.output.splitlines()) == (0, [ADOPTED])
    set_company(company_id)
    # The budget of 2026 stands beside the one of 2025, which is as it was.
    assert budgets(second) == [first_month(2025), first_month(YEAR)]
    assert budget_of(second, 2025) == of_2025
    of_2026 = budget_of(second, YEAR)
    assert of_2026 == the_worlds_budget(world)
    assert (of_2026.adopted_on, of_2026.by_type, of_2026.by_id) == (
        datetime.date(2026, 1, 1),
        "system",
        None,
    )
    assert sorted(of_2026.lines) == sorted(ROLES)
    assert {len(amounts) for amounts in of_2026.lines.values()} == {12}
    # The assessments, worked out here from world.json's own figures of
    # 2026: every unit of the association is billed the year's monthly
    # assessment, the reserve share of it apart.
    units = sum(1 for unit in world["units"] if unit["association"] == SECOND)
    (association,) = [row for row in world["associations"] if row["key"] == SECOND]
    billed = association["assessment_cents_2026"]
    reserve = association["reserve_cents_2026"]
    assert units > 0 and 0 < reserve < billed
    assert of_2026.lines["operating_assessment_revenue"] == (
        [units * (billed - reserve)] * 12
    )
    assert of_2026.lines["reserve_assessment_revenue"] == [units * reserve] * 12
    assert (
        sum(of_2026.lines["operating_assessment_revenue"])
        + sum(of_2026.lines["reserve_assessment_revenue"])
        == 12 * units * billed
    )
    # It is the year's own budget and not the one of 2025 again: the
    # world bills this association more in 2026.
    assert billed > association["assessment_cents_2025"]
    assert of_2026.lines != of_2025.lines
    # One budget and its 192 lines more, and every row that was there as
    # it was.
    after_rows = budget_rows(company_id)
    assert rows_more(before_rows, after_rows) == {
        "ledger_budget": 1,
        "ledger_budget_line": 16 * 12,
    }
    # One audit entry: the adoption, carried out as the system actor,
    # under the world's key for that association and that year.
    assert entries_by_command(company_id) - before == Counter({ADOPT: SECOND_BUDGET})
    assert the_steps_call(company_id) == [
        (ADOPT, "executed", None, "system", None, second, "2026-01")
    ]
    # A budget is a plan beside the books: nothing was posted.
    assert JournalEntry.objects.count() == posted

    # Run again it executes nothing: no audit entry, no row of the two
    # tables changed, and the line says that a budget is there.
    entries = entries_by_command(company_id)
    again = run(STEP, folder)
    assert (again.exit_code, again.output.splitlines()) == (0, [THERE])
    assert budget_rows(company_id) == after_rows
    assert entries_by_command(company_id) == entries
    assert len(the_steps_call(company_id)) == 1


@pytest.mark.django_db
def test_the_seed_sends_nothing_where_a_person_adopted_a_budget_of_that_year(
    tmp_path: Path, small_world: Written, staff_password: str
) -> None:
    """protects=criterion 11 and hosting rule 4: where a person adopted a
    budget of 2026 for `assoc-002` first, the seed writes nothing and
    exits 0, and that person's budget stands; and a person's budget of
    another year, or of another association, does not stop the seed;
    fails_when=where the world's admin has adopted a budget of 2026 for
    `assoc-002`, with figures that are not the world's, the seed exits
    other than 0, sends a call, so that an audit entry is written, a
    refused one among them, changes, adds or removes a row of the two
    budget tables, or does not say that a budget of that year is there;
    or, where the admin has adopted a budget of 2027 for `assoc-002` and
    one of 2026 for `assoc-001` and none of 2026 for `assoc-002`, the
    seed does not adopt the world's budget of 2026 for `assoc-002`, or
    changes one of the person's two;
    no_claim=the person is the world's admin, and the command is called
    in process, under a key of the call's own: no page adopts a budget.
    The small world has no accountant.
    """
    held = a_loaded_world(tmp_path / "world", small_world, FIRST, SECOND)
    folder, company_id = held.folder, held.company_id
    first, second = held.association(FIRST), held.association(SECOND)
    figures = world_budget(held.world, SECOND, YEAR)
    for role, cents in PERSONS_LINES.items():
        assert figures[role] not in cents and len(set(cents)) == 12

    # A person adopted a budget of that year first: nothing is sent.
    with rolled_back(company_id):
        persons = a_persons_budget(held, SECOND, YEAR)
        assert budget_of(second, YEAR) == persons
        rows, entries = budget_rows(company_id), entries_by_command(company_id)
        ran = run(STEP, folder)
        assert (ran.exit_code, ran.output.splitlines()) == (0, [THERE])
        # No audit entry at all, not even of a call that was refused.
        assert entries_by_command(company_id) == entries
        assert the_steps_call(company_id) == []
        # The person's budget stands with its own figures, and is the
        # association's one budget of that year.
        assert budget_rows(company_id) == rows
        assert budgets(second) == [first_month(2025), first_month(YEAR)]
        assert budget_of(second, YEAR) == persons
        assert persons.lines != the_worlds_budget(held.world).lines
    assert budgets(second) == [first_month(2025)]

    # A person's budget of another year of that association, and of that
    # year of another association: neither is a budget of 2026 of
    # `assoc-002`, and the seed adopts the world's.
    with rolled_back(company_id):
        later = a_persons_budget(held, SECOND, YEAR + 1)
        other = a_persons_budget(held, FIRST, YEAR)
        rows, entries = budget_rows(company_id), entries_by_command(company_id)
        ran = run(STEP, folder)
        assert (ran.exit_code, ran.output.splitlines()) == (0, [ADOPTED])
        assert entries_by_command(company_id) - entries == Counter({ADOPT: 1})
        assert budgets(second) == [
            first_month(2025),
            first_month(YEAR),
            first_month(YEAR + 1),
        ]
        assert budget_of(second, YEAR) == the_worlds_budget(held.world)
        assert budget_of(second, YEAR + 1) == later
        assert budgets(first) == [first_month(YEAR)]
        assert budget_of(first, YEAR) == other
        assert rows_more(rows, budget_rows(company_id)) == {
            "ledger_budget": 1,
            "ledger_budget_line": 16 * 12,
        }
    assert budgets(second) == [first_month(2025)]
    assert budgets(first) == []


@pytest.mark.django_db
def test_an_adoption_between_the_look_and_the_call_is_no_failure_of_the_seed(
    tmp_path: Path,
    small_world: Written,
    staff_password: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=criterion 11: the seed exits 0 where a person's adoption
    comes between its look and its call, and the person's budget stands;
    and where its own adoption is found by the call alone, the call is a
    replay;
    fails_when=with the look answered as if no budget stood, on a copy
    where the world's admin has adopted a budget of 2026 for `assoc-002`:
    the seed exits other than 0, sends no call, writes another audit
    entry than the one of its call, `adopt_budget` refused
    `already_adopted` as the system actor, changes the person's budget,
    leaves a second budget of that year, or does not say that a budget
    was adopted first; or, on a copy that holds the seed's own budget:
    the seed exits other than 0, writes an audit entry, changes a row, or
    does not say that its call was a replay; or the look as it is does
    not say of a budget of 2026 of `assoc-002` that it stands, whoever
    adopted it, or says so of a budget of another year;
    no_claim=the look is replaced, for the two runs that say so, by a
    stand-in that says no budget stands: two processes are not raced. The
    refusal is the ledger's own, of its command as it is.
    """
    held = a_loaded_world(tmp_path / "world", small_world, SECOND)
    folder, company_id = held.folder, held.company_id
    second = held.association(SECOND)
    target = read_target(folder, SECOND)
    asked: list[tuple[str, int]] = []

    def no_budget_stands(target: Target, year: int) -> bool:
        asked.append((target.association_key, year))
        return False

    # The look as it is: the budget of 2025 is no budget of 2026.
    assert seed.budget_stands(target, 2025) is True
    assert seed.budget_stands(target, YEAR) is False
    set_company(company_id)

    # A person's budget, which the look does not see: the call is sent
    # and refused, and that is no failure.
    with rolled_back(company_id):
        persons = a_persons_budget(held, SECOND, YEAR)
        assert seed.budget_stands(target, YEAR) is True
        assert seed.budget_stands(target, YEAR + 1) is False
        rows, entries = budget_rows(company_id), entries_by_command(company_id)
        with monkeypatch.context() as patch:
            patch.setattr(seed, "budget_stands", no_budget_stands)
            ran = run(STEP, folder)
        assert asked == [(SECOND, YEAR)]
        assert (ran.exit_code, ran.output.splitlines()) == (0, [ADOPTED_FIRST])
        # Exactly one audit entry more: the call, refused.
        assert entries_by_command(company_id) - entries == Counter(
            {f"{ADOPT} rejected_invalid": 1}
        )
        assert the_steps_call(company_id) == [
            (
                ADOPT,
                "rejected_invalid",
                "already_adopted",
                "system",
                None,
                second,
                "2026-01",
            )
        ]
        # The person's budget stands, and no second budget of that year.
        assert budget_rows(company_id) == rows
        assert budgets(second) == [first_month(2025), first_month(YEAR)]
        assert budget_of(second, YEAR) == persons
    assert budgets(second) == [first_month(2025)]
    asked.clear()

    # The seed's own budget, which the look does not see: the call is a
    # replay, which writes nothing.
    adopted = run(STEP, folder)
    assert (adopted.exit_code, adopted.output.splitlines()) == (0, [ADOPTED])
    assert seed.budget_stands(target, YEAR) is True
    rows, entries = budget_rows(company_id), entries_by_command(company_id)
    with monkeypatch.context() as patch:
        patch.setattr(seed, "budget_stands", no_budget_stands)
        ran = run(STEP, folder)
    assert asked == [(SECOND, YEAR)]
    assert (ran.exit_code, ran.output.splitlines()) == (0, [REPLAYED])
    assert entries_by_command(company_id) == entries
    assert budget_rows(company_id) == rows
    assert budget_of(second, YEAR) == the_worlds_budget(held.world)
    assert len(the_steps_call(company_id)) == 1


@pytest.mark.django_db
def test_any_other_ending_exits_1_with_one_line(
    tmp_path: Path, small_world: Written, staff_password: str
) -> None:
    """protects=criterion 11 and "What the demo gains": the seed fails the
    load, with the one line `manage.py adopt_world_budget` would print,
    for every ending but an adoption, a budget that stands and the
    refusal `already_adopted`;
    fails_when=the seed exits 0, prints more than one line or another
    line than `adopt_world_budget` prints for the same folder, or leaves
    a budget: for a folder with no `id-map.json`; for a world that is
    loaded and whose `assoc-002` has no ledger; for a world whose
    `world.json` gives `assoc-002` no assessment of 2026; or where its
    call is refused for another reason than `already_adopted`, here
    `key_reuse_mismatch`, a call of another year that holds the world's
    key;
    no_claim=one refusal other than `already_adopted` is tried, the one
    a test can reach through the command as it is. The world with no
    figure is a copy of the folder whose `world.json` this test rewrote
    with the one key taken out: the generator writes none such.
    """

    def as_adopt_world_budget_ends(where: Path) -> str:
        """The one line `manage.py adopt_world_budget` prints for that
        folder, the association and the year, with exit 1."""
        ran = run(
            "adopt_world_budget", where, "--association", SECOND, "--year", str(YEAR)
        )
        (line,) = ran.output.splitlines()
        assert ran.exit_code == 1
        return line

    # A folder that holds the world's file and no id-map.json: nothing
    # was loaded from it.
    bare = tmp_path / "bare"
    bare.mkdir()
    shutil.copy(small_world.folder / WORLD_FILE, bare / WORLD_FILE)
    ran = run(STEP, bare)
    assert (ran.exit_code, ran.output.splitlines()) == (
        1,
        [f"{bare / ID_MAP_FILE} does not exist; run load_world first"],
    )
    assert ran.output == as_adopt_world_budget_ends(bare)

    # The world loaded and `assoc-002` not replayed: it has no ledger, so
    # no account a budget could name.
    held = a_loaded_world(tmp_path / "world", small_world)
    folder, company_id = held.folder, held.company_id
    second = held.association(SECOND)
    nothing, entries = budget_rows(company_id), entries_by_command(company_id)
    assert nothing == {"ledger_budget": [], "ledger_budget_line": []}
    ran = run(STEP, folder)
    no_ledger = (
        "assoc-002 has no account with the role expense_bank_fees; run "
        "replay_events first"
    )
    assert (ran.exit_code, ran.output.splitlines()) == (1, [no_ledger])
    assert ran.output == as_adopt_world_budget_ends(folder)
    assert budget_rows(company_id) == nothing
    assert entries_by_command(company_id) == entries

    # The ledger set up, and a world.json that gives the association no
    # assessment of 2026: there is no budget to work out.
    replayed = replay(folder, SECOND, through=LEDGER_DAY)
    assert replayed.exit_code == 0, replayed.output
    entries = entries_by_command(company_id)
    no_figure = copy_dir(folder, tmp_path / "no-figure")
    rewritten = read_world(no_figure)
    (association,) = [row for row in rewritten["associations"] if row["key"] == SECOND]
    del association["assessment_cents_2026"]
    write_world_file(no_figure, rewritten)
    ran = run(STEP, no_figure)
    no_budget = (
        "world.json gives assoc-002 no assessment_cents_2026: there is no "
        "budget to work out for 2026"
    )
    assert (ran.exit_code, ran.output.splitlines()) == (1, [no_budget])
    assert ran.output == as_adopt_world_budget_ends(no_figure)
    assert budget_rows(company_id) == nothing
    assert entries_by_command(company_id) == entries

    # Another refusal than `already_adopted`: the world's key holds a
    # call of another year, a person's, so the step's call is refused as
    # another call under that key. The look finds no budget of 2026.
    with rolled_back(company_id):
        accounts = dict(
            Account.objects.filter(
                association_id=second, role__in=PERSONS_LINES
            ).values_list("role", "id")
        )
        under_the_key = run_command(
            ADOPT,
            {
                "association_id": str(second),
                "first_month": f"{YEAR + 1:04d}-01",
                "adopted_on": PERSONS_DAY.isoformat(),
                "lines": [
                    {"account_id": str(accounts[role]), "monthly_cents": cents}
                    for role, cents in PERSONS_LINES.items()
                ],
            },
            held.admin,
            key=KEY,
        )
        assert under_the_key.outcome == "executed", under_the_key
        assert budgets(second) == [first_month(YEAR + 1)]
        rows, entries = budget_rows(company_id), entries_by_command(company_id)
        ran = run(STEP, folder)
        assert (ran.exit_code, ran.output.splitlines()) == (1, [KEY_HELD])
        assert entries_by_command(company_id) - entries == Counter(
            {f"{ADOPT} rejected_invalid": 1}
        )
        assert budget_rows(company_id) == rows
        assert budgets(second) == [first_month(YEAR + 1)]
    assert budget_rows(company_id) == nothing


def hosted_copy(folder: Path) -> Loaded:
    """What a hosted copy holds today: the first 71 steps and nothing
    more. Each of the three associations that have books holds one budget,
    the world's of 2025, adopted as the system actor, and no call of a
    budget of 2026 was ever sent. The company is left set."""
    ran = load_demo(folder, "--steps", str(BEFORE))
    assert ran.exit_code == 0, ran.output
    assert ran.output.splitlines()[-1].startswith(
        f"load_demo: the first {BEFORE} of {ALL} steps ran; "
    )
    held = read_loaded(folder)
    for association in (FIRST, SECOND, THIRD):
        assert budgets(held.association(association)) == [first_month(2025)]
        assert budget_of(held.association(association), 2025).by_type == "system"
    assert Budget.objects.count() == 3
    assert sorted(
        AuditEntry.objects.filter(command_name=ADOPT).values_list(
            "idempotency_key", "outcome", "actor_type"
        )
    ) == [
        (f"world:1:small:adopt_budget:{association}:2025", "executed", "system")
        for association in (FIRST, SECOND, THIRD)
    ]
    assert the_steps_call(held.company_id) == []
    return held


@pytest.mark.django_db
def test_the_demo_gains_the_second_budget_once_and_leaves_a_visitors_budget(
    tmp_path: Path, small_demo: None, capsys: pytest.CaptureFixture[str]
) -> None:
    """protects=criterion 11 and hosting rule 4: `--steps 71` loads what
    the demo held before it gained its second budget; a hosted copy that
    holds that gains the budget at its next load, once; a load of a copy
    that holds it gains no audit entry; and no release fails at the step,
    or sends anything, because a visitor adopted a budget of 2026 for
    `assoc-002` before the step first ran;
    fails_when=`--steps 71` leaves `assoc-002` with another budget than
    the one of 2025, or an audit entry of a budget of 2026; the load
    through the step on that database, under `--expect-replay`, exits
    other than 0, gains other audit entries than 29, the 28 matchings and
    1 `adopt_budget` carried out as the system actor, does not name the
    step as the 72nd of 76 in its last line but one, leaves `assoc-002`
    with other budgets than those of 2025 and 2026, the later one not
    the world's, or `assoc-001` or `assoc-003` with another than the one
    of 2025; the load after that, under `--expect-replay` and
    `--expect-entries 0`, exits other than 0, gains an entry or changes a
    row of the two budget tables; on a copy that holds the 71 and a
    visitor's budget of 2026 for `assoc-002`, the load through the step
    exits other than 0, gains other entries than the 28 matchings, an
    entry of a refused call among them, or changes the visitor's budget,
    or the load after it gains an entry; or, on a copy that holds the 71
    and a visitor's budget of 2027 for `assoc-002` and of 2026 for
    `assoc-001`, that load does not gain the 28 matchings and the one
    adoption, or changes one of the visitor's two;
    no_claim=every load here stops at the step, the 72nd, with `--steps
    72`: the four steps after it are another piece's, and are run by
    world/tests/test_more_kinds_demo.py;
    seed 1 at the small scale, in one process; the full world, a
    new process and a new disk for each load are scripts/check_prod.sh's;
    the visitor is the world's admin, and the command is called in
    process, not through a browser; each visit is undone before the next.
    What the step itself printed is read from what the process wrote
    out, since `load_demo` does not hand a step its own output.
    """
    folder = tmp_path / "world"

    # 1. What a hosted copy holds today: the first 71 steps and nothing
    # more, which is what `--steps 71` loads. One budget for each of the
    # three associations, of 2025.
    held = hosted_copy(folder)
    company_id = held.company_id
    first, second, third = (held.association(key) for key in (FIRST, SECOND, THIRD))
    before = entries_by_command(company_id)
    as_held = budget_rows(company_id)
    the_step = f"load_demo: step {BEFORE + 1} ({STEP}) of {ALL}: --dir {folder}"

    def step_said() -> list[str]:
        """The lines of the seed among what the process wrote out since
        this was last asked."""
        return [
            line
            for line in capsys.readouterr().out.splitlines()
            if line.startswith(f"{SECOND} {YEAR}: ")
        ]

    # 2. A visitor adopted a budget of 2026 for that association before
    # the release that first carries the step. The release ends well: the
    # step looks, finds the budget and sends nothing, so the load gains
    # the matchings alone, with no refused call among them, and the
    # visitor's budget stands. So does the release after it.
    with rolled_back(company_id):
        visitors = a_persons_budget(held, SECOND, YEAR)
        rows, visited = budget_rows(company_id), entries_by_command(company_id)
        step_said()
        ran = load_demo(folder, *THROUGH, "--expect-replay")
        assert gained(ran) == MATCHINGS
        assert ran.output.splitlines()[-2] == the_step
        assert step_said() == [THERE]
        assert entries_by_command(company_id) - visited == Counter(
            {MATCHING: MATCHINGS}
        )
        assert the_steps_call(company_id) == []
        assert budget_rows(company_id) == rows
        assert budgets(second) == [first_month(2025), first_month(YEAR)]
        assert budget_of(second, YEAR) == visitors
        later = load_demo(folder, *THROUGH, "--expect-replay", "--expect-entries", "0")
        assert gained(later) == 0
        assert step_said() == [THERE]
        assert budget_rows(company_id) == rows
    assert budget_rows(company_id) == as_held

    # A visitor's budget of another year of that association, and of
    # that year of another association, do not stop the step: it adopts
    # the world's budget of 2026 for `assoc-002`, beside them.
    with rolled_back(company_id):
        of_2027 = a_persons_budget(held, SECOND, YEAR + 1)
        of_the_first = a_persons_budget(held, FIRST, YEAR)
        visited = entries_by_command(company_id)
        step_said()
        assert gained(load_demo(folder, *THROUGH, "--expect-replay")) == (
            MATCHINGS + SECOND_BUDGET
        )
        assert step_said() == [ADOPTED]
        assert entries_by_command(company_id) - visited == Counter(
            {MATCHING: MATCHINGS, ADOPT: SECOND_BUDGET}
        )
        assert budgets(second) == [
            first_month(2025),
            first_month(YEAR),
            first_month(YEAR + 1),
        ]
        assert budget_of(second, YEAR) == the_worlds_budget(held.world)
        assert budget_of(second, YEAR + 1) == of_2027
        assert budgets(first) == [first_month(2025), first_month(YEAR)]
        assert budget_of(first, YEAR) == of_the_first
    assert budget_rows(company_id) == as_held

    # 3. The next release, on the copy as it was loaded: the list through
    # this step. The 71 are found there, but for the matchings, and the
    # step adopts one budget: 29 entries. The load is run under
    # `--expect-replay`, which every step that writes a report and the
    # three adoptions of 2025 pass, and which is not handed to this step.
    step_said()
    ran = load_demo(folder, *THROUGH, "--expect-replay")
    assert MATCHINGS + SECOND_BUDGET == 29
    assert gained(ran) == 29
    assert ran.output.splitlines()[-2:] == [
        the_step,
        (
            f"load_demo: the first {BEFORE + 1} of {ALL} steps ran; the company "
            "gained 29 audit entries"
        ),
    ]
    assert step_said() == [ADOPTED]
    assert entries_by_command(company_id) - before == Counter(
        {MATCHING: MATCHINGS, ADOPT: SECOND_BUDGET}
    )
    assert the_steps_call(company_id) == [
        (ADOPT, "executed", None, "system", None, second, "2026-01")
    ]
    # `assoc-002` holds exactly two budgets, of 2025 and of 2026, the
    # later one the world's, and the two others one each.
    assert budgets(second) == [first_month(2025), first_month(YEAR)]
    assert budget_of(second, YEAR) == the_worlds_budget(held.world)
    assert budgets(first) == [first_month(2025)]
    assert budgets(third) == [first_month(2025)]
    assert Budget.objects.count() == 4
    as_loaded = budget_rows(company_id)
    assert rows_more(as_held, as_loaded) == {
        "ledger_budget": 1,
        "ledger_budget_line": 16 * 12,
    }

    # 4. The release after that executes nothing at all: the step finds
    # the budget and sends nothing, and no row of the two tables changes.
    entries = entries_by_command(company_id)
    again = load_demo(folder, *THROUGH, "--expect-replay", "--expect-entries", "0")
    assert gained(again) == 0
    assert again.output.splitlines()[-2] == the_step
    assert step_said() == [THERE]
    assert budget_rows(company_id) == as_loaded
    assert entries_by_command(company_id) == entries
    assert len(the_steps_call(company_id)) == 1
