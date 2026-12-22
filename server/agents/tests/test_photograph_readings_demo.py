"""The demo's step of the agent that reads the photographs, with real
commands, on the world of seed 1 at the small scale (criterion 14 and "What
`make check` and the demo run" of docs/specs/m4-7-2-photograph-reading.md;
hosting rule 4 of CLAUDE.md).

A hosted copy holds what the first 68 steps loaded. Its next release runs
the whole list on that database: the 68 are found there, and the 69th step
has the Inspection agent read round 2 of `assoc-001` with a stand-in for
the model, and then code proposes closings. Nothing is carried out: every
finding and every closing waits for a person. Every release after that runs
the step again, on a database that visitors have used, and it must then end
well and read no photograph a second time: a release that fails is a deploy
that fails.

Nothing is stubbed. The one thing that differs from a host is the scale:
`DEMO_STEPS` of the command's module is put in place with `--scale small`
in its first step, as server/world/tests/test_inspections_demo.py does. The
world's inspections hold the same lines of `assoc-001` at either scale, two
rounds of a hundred homes, so the counts here are a hosted copy's.
scripts/check_prod.sh, which names this file, runs the full world in the
image a host runs.

What a count is held to is read from the world's own files, by
world/tests/inspecting.py, and not from the tables of the module that wrote
them.

The list's last step is this command once more, given the world's second
file of inspections by name (docs/specs/m4-7-3-three-more-kinds.md): it
reads another round, of other homes, against two rules more. The loads
here stop at the 72nd step, with `--steps 72`, so that every reading,
every proposal and every row of the copy is this step's and is held as it
was: the four steps after it are run by server/world/tests/
test_more_kinds_demo.py, and the seed with `--file` by server/agents/
tests/test_more_kinds_seed.py, which also holds that this step executes
nothing on a copy that holds the second file's round.

Every test here is rolled back.
"""

import dataclasses
import re
from collections import Counter
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from django.core.management import get_commands
from django.db import connection
from pytest_django.fixtures import Settings

from actions.actor import Actor
from actions.models import Agent, Proposal
from agents.tests.close_world import rolled_back
from audit.models import AuditEntry
from conftest import PASSWORD, ApiClient, executed, staff_actor
from inspections.bytes_beside import beside
from inspections.models import (
    InspectionFinding,
    InspectionPhotograph,
    PhotographReading,
    PhotographReadingProposal,
    ViolationClosing,
    ViolationClosingProposal,
)
from tenancy.context import set_company
from world import demo, pictures
from world.documents import REPORT_FILE as DOCUMENTS_REPORT_FILE
from world.management.commands import load_demo as command
from world.tests.inspecting import (
    LAWN,
    SMALL_ROWS,
    TRASH,
    VEHICLES,
    WALKED,
    Folder,
    Left,
    left,
    read_folder,
    row_counts,
    scene_from,
    table_rows,
)
from world.tests.loading import Json, Ran, read_id_map, read_json, read_world, run
from world.tests.test_load_demo import expected_steps

# The steps a hosted copy had run before this piece, the last of them the
# second of the inspections (docs/specs/m4-7-1-inspections.md), and the
# list's length with this piece's one and, after it, the two of the
# owners' emails (docs/specs/m4-2-1-owner-emails.md), the one of the
# second budget (docs/specs/m3-4-where-the-assessments-go.md) and the
# four of three more kinds (docs/specs/m4-7-3-three-more-kinds.md).
# Written out here, not taken from the code.
BEFORE = 68
ALL = 81
# What a load here is handed so that it stops at the 72nd step, the one
# of the second budget: the four after it read and load the world's
# second files, which are another piece's, and so is the one after those,
# the drafted replies of the Owner reply agent
# (docs/specs/m4-2-2-owner-reply-agent.md).
THROUGH = ("--steps", "72")
SEED = "seed_photograph_readings"
# What a whole load executes after the first, apart from the steps: the two
# matchings of each of the fourteen reconciled months, once more.
MATCHINGS = 28
MATCHING = "match_bank_statement"
# What the step leaves on a copy that holds the first 68 steps, an audit
# entry for each of its 118 calls: the agent is made, 98 readings are
# recorded, 7 findings and 6 closings are proposed, which are calls that
# were not carried out and stand under their command and their outcome,
# and the 6 closings are recorded as proposed.
BY_COMMAND = {
    "create_agent": 1,
    "log_photograph_reading": 98,
    "record_inspection_finding proposed": 7,
    "close_violation proposed": 6,
    "log_closing_proposal": 6,
}
READINGS = 1 + 98 + 7 + 6 + 6
# What the two steps after it execute on a copy that does not hold them:
# one command for each line of the file the first of them writes beside
# the world, which at the small scale holds 16 owners' emails, 4 replies
# and 1 setting aside.
OWNER_EMAILS_BY_COMMAND = {
    "receive_owner_email": 16,
    "finalize_owner_reply": 4,
    "set_owner_email_aside": 1,
}
OWNER_EMAILS = 16 + 4 + 1
# What the step after those executes on a copy that does not hold it, the
# 72nd: one budget adopted, the world's of 2026 for the second
# association.
SECOND_BUDGET = 1
# What the same step leaves on a copy as the first piece's browser file
# left it, where a manager has recorded two of the findings and one of the
# closings by hand: 112 calls, 10 of them ending `proposed`.
AFTER_THE_BROWSER = {
    "create_agent": 1,
    "log_photograph_reading": 96,
    "record_inspection_finding proposed": 5,
    "close_violation proposed": 5,
    "log_closing_proposal": 5,
}
# The eleven proposals that wait on a copy that holds the first 68 steps,
# by their commands, sorted: the draft of a lender questionnaire, the
# packets of two drafted board reports, the invoice's, and the seven steps
# of a prepared close.
ELEVEN = [
    "close_period",
    "finalize_lender_questionnaire",
    "make_board_packet",
    "make_board_packet",
    "match_bank_statement",
    "match_bank_statement",
    "reconcile_bank_account",
    "reconcile_bank_account",
    "record_bank_item",
    "record_bank_item",
    "record_vendor_invoice",
]
FINDING = "record_inspection_finding"
CLOSING = "close_violation"
AGENT = "Inspection agent"
# The model's id and the name of its fixed text, of a reading the stand-in
# made.
STAND_IN = "stand-in"
# Why a photograph went to a person, as its reading keeps it: the
# stand-in's own words for a covered picture and for a rule it cannot hold
# a scene to, and the runner's for a number that is not the home's.
COVERED = "The yard and the driveway cannot be seen."
NO_RULE = "The stand-in cannot read this rule."
NOT_THIS_HOMES = "The number read in the picture is not this home's."
# The five tables of what the agent read and of a person's look.
READING_TABLES = (
    "photograph_reading",
    "photograph_reading_rule",
    "photograph_reading_proposal",
    "violation_closing_proposal",
    "photograph_look",
)
# The day of the round the first piece's browser file starts, and of the
# one a visitor starts here: after both rounds of the world.
LATER_DAY = "2025-04-07"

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


@dataclasses.dataclass(frozen=True)
class Copy:
    """A copy that holds the first 68 steps, with what the world's files
    say of its two rounds and the ids the loads gave their rows."""

    folder: Path
    world: Json
    ids: Json
    company_id: UUID
    walked: Folder
    after: Left
    # The 68th step's report: the id of every row its lines made.
    made: Json

    @property
    def homes(self) -> list[str]:
        """The hundred homes of the two rounds, by label."""
        return [unit["key"] for unit in self.walked.homes]

    @property
    def home_of(self) -> dict[str, str]:
        """A home's key by its id."""
        return {self.ids["units"][unit]: unit for unit in self.homes}

    def round(self, number: int) -> str:
        """The id of round `number`."""
        found: str = self.made["rows"][f"{WALKED}:round:{number}"]
        return found

    def photograph(self, number: int, unit: str) -> str:
        """The id of a home's photograph of round `number`."""
        found: str = self.made["rows"][f"{WALKED}:round:{number}:{unit}"]
        return found

    def violation(self, unit: str, kind: str) -> str:
        """The id of the violation round 1 opened for a home and a kind."""
        found: str = self.made["violations"][f"{unit}:{kind}:1"]
        return found

    def scene(self, number: int, unit: str) -> Json:
        """What the file says a home's picture of round `number` holds."""
        scene: Json = self.walked.photograph(number, unit)["scene"]
        return scene

    @property
    def recorded(self) -> list[str]:
        """The homes whose photograph of round 2 holds a finding in the
        world's file: the runner passes them over."""
        return [
            line["photograph"].rsplit(":", 1)[1]
            for line in self.walked.of("finding")
            if line["photograph"].startswith(f"{WALKED}:round:2:")
        ]

    @property
    def covered(self) -> list[str]:
        """The homes whose picture of round 2 is covered."""
        return [unit for unit in self.homes if self.scene(2, unit)["covered"]]

    @property
    def other_number(self) -> list[str]:
        """The homes whose picture of round 2 shows another number than
        their picture of round 1."""
        return [
            unit
            for unit in self.homes
            if self.scene(2, unit)["number"] != self.scene(1, unit)["number"]
        ]

    @property
    def plain(self) -> list[str]:
        """The homes that show nothing in either round, are covered in
        neither and show their own number: by label."""
        return [
            unit
            for unit in self.after.clean
            if unit not in self.covered and unit not in self.other_number
        ]

    def staff(self, key: str) -> Actor:
        """A staff member of the world as an actor. The company must be
        set."""
        return staff_actor(UUID(self.ids["staff"][key]))

    @property
    def manager(self) -> Actor:
        """The manager the world assigns the walked association."""
        (key,) = [
            row["staff"]
            for row in self.world["staff_assignments"]
            if row["association"] == WALKED
        ]
        (role,) = [row["role"] for row in self.world["staff"] if row["key"] == key]
        assert role == "manager"
        return self.staff(key)

    @property
    def manager_email(self) -> str:
        (key,) = [
            row["staff"]
            for row in self.world["staff_assignments"]
            if row["association"] == WALKED
        ]
        (email,) = [row["email"] for row in self.world["staff"] if row["key"] == key]
        found: str = email
        return found


def hosted_copy(folder: Path) -> Copy:
    """What a hosted copy holds today: the first 68 steps and nothing more,
    with the company set. The world's file is what the spec says of it: 14
    conditions in round 1, 6 of them still there in round 2 and 2 of those
    recorded there, 8 gone and 6 of those not closed, 3 new, 2 covered
    pictures and 1 with another home's number."""
    ran = load_demo(folder, "--steps", str(BEFORE))
    assert ran.exit_code == 0, ran.output
    assert ran.output.splitlines()[-1].startswith(
        f"load_demo: the first {BEFORE} of {ALL} steps ran; "
    )
    world, ids = read_world(folder), read_id_map(folder)
    assert (world["seed"], world["scale"]) == (1, "small")
    walked = read_folder("the demo's", folder)
    copy = Copy(
        folder=folder,
        world=world,
        ids=ids,
        company_id=UUID(ids["company"]),
        walked=walked,
        after=left(walked),
        made=read_json(folder / "inspections-report.json"),
    )
    after = copy.after
    assert (
        len(after.first),
        len(after.still),
        len(after.unrecorded),
        len(after.gone),
        len(after.gone_open),
        len(after.new),
    ) == (14, 6, 4, 8, 6, 3)
    assert (len(copy.recorded), len(copy.covered), len(copy.other_number)) == (2, 2, 1)
    assert set(copy.recorded) == {unit for unit, _ in after.still} - {
        unit for unit, _ in after.unrecorded
    }
    # The covered pictures and the one with another number are of homes
    # that show nothing in either round.
    assert set(copy.covered) | set(copy.other_number) <= set(after.clean)
    assert not set(copy.covered) & set(copy.other_number)
    set_company(copy.company_id)
    return copy


def seed(copy: Copy) -> list[str]:
    """The step by itself, as `load_demo` calls it: the two lines of its
    totals. It must end well. The company is set again afterwards."""
    ran = run(SEED, copy.folder, "--association", WALKED)
    assert ran.exit_code == 0, ran.output
    set_company(copy.company_id)
    return ran.output.splitlines()[-2:]


def totals(
    photographs: int,
    nothing: int,
    findings: int,
    handed: int,
    open_violations: int,
    closings: int,
    passed_over: int = 0,
) -> list[str]:
    """The two lines of the step's totals, written out: a photograph the
    stand-in reads holds one finding at most, and none is left with no
    reading."""
    return [
        (
            f"{photographs} photographs: {nothing} with nothing found, {findings} "
            f"with {findings} findings proposed, {handed} need a person, 0 left "
            f"with no reading, {passed_over} passed over"
        ),
        (
            f"{open_violations} violations that are not closed: {closings} "
            f"closings proposed, {open_violations - closings} passed over"
        ),
    ]


def entries_by_command(company_id: UUID) -> Counter[str]:
    """How many audit entries the company holds of each command that was
    carried out, and of each that was not, under `<command> <outcome>`."""
    set_company(company_id)
    return Counter(
        name if outcome == "executed" else f"{name} {outcome}"
        for name, outcome in AuditEntry.objects.values_list("command_name", "outcome")
    )


def waiting(company_id: UUID) -> list[str]:
    """The commands of every proposal of the company that waits, sorted."""
    set_company(company_id)
    return sorted(
        Proposal.objects.filter(status="pending").values_list("command_name", flat=True)
    )


def reading_rows() -> dict[str, list[tuple[Any, ...]]]:
    """Every row of each of the five tables that the company that is set
    holds, by id."""
    rows = {}
    with connection.cursor() as cursor:
        for table in READING_TABLES:
            cursor.execute(f"SELECT * FROM {table} ORDER BY id")
            rows[table] = list(cursor.fetchall())
    return rows


def reading_counts() -> dict[str, int]:
    return {table: len(rows) for table, rows in reading_rows().items()}


def readings(copy: Copy) -> dict[str, tuple[str, str, str | None, str | None]]:
    """What the agent made of each photograph it read, by the home's key:
    the outcome, how it got there, the reason and the digits read. Every
    reading is of a photograph of round 2, by the stand-in, and counts the
    three rule lines in force."""
    home_of = copy.home_of
    found = {}
    for one in PhotographReading.objects.select_related("photograph"):
        assert str(one.photograph.round_id) == copy.round(2)
        assert (one.model, one.prompt_version, one.rules_sent) == (
            STAND_IN,
            STAND_IN,
            3,
        )
        home = home_of[str(one.photograph.unit_id)]
        assert home not in found
        found[home] = (one.outcome, one.disposition, one.reason, one.number_seen)
    return found


def homes_by_outcome(
    read: dict[str, tuple[str, str, str | None, str | None]],
) -> dict[str, set[str]]:
    """The homes whose photograph was read, by the reading's outcome."""
    found: dict[str, set[str]] = {
        "nothing_found": set(),
        "proposed": set(),
        "needs_person": set(),
    }
    for home, (outcome, _, _, _) in read.items():
        found[outcome].add(home)
    return found


def findings_proposed(copy: Copy) -> dict[tuple[str, str], Proposal]:
    """The findings the agent proposed, by the home's key and the kind:
    each names the home's photograph of round 2 and that kind, and holds
    one sentence of what is seen."""
    home_of = copy.home_of
    found = {}
    for row in PhotographReadingProposal.objects.select_related(
        "reading__photograph", "proposal"
    ):
        home = home_of[str(row.reading.photograph.unit_id)]
        proposal = row.proposal
        assert proposal.command_name == FINDING
        assert proposal.payload["photograph_id"] == copy.photograph(2, home)
        assert proposal.payload["kind"] == row.kind
        assert proposal.payload["observation"].strip()
        assert (home, row.kind) not in found
        found[(home, row.kind)] = proposal
    return found


def closings_proposed(copy: Copy) -> dict[tuple[str, str], Proposal]:
    """The closings the agent proposed, by the home's key and the kind of
    the violation: each names that violation and the home's photograph of
    round 2, as put right, from the readings."""
    home_of = copy.home_of
    found = {}
    for row in ViolationClosingProposal.objects.select_related("violation", "proposal"):
        home = home_of[str(row.violation.unit_id)]
        kind = row.violation.kind
        proposal = row.proposal
        assert proposal.command_name == CLOSING
        assert proposal.payload == {
            "violation_id": copy.violation(home, kind),
            "reason": "cured",
            "photograph_id": copy.photograph(2, home),
            "note": "",
            "from_readings": True,
        }
        assert str(row.photograph_id) == copy.photograph(2, home)
        assert (home, kind) not in found
        found[(home, kind)] = proposal
    return found


def of_the_agent() -> set[tuple[str, str]]:
    """The command and the outcome of every audit entry of a call the
    Inspection agent made."""
    agent = Agent.objects.get(name=AGENT)
    return set(
        AuditEntry.objects.filter(actor_type="agent", actor_id=agent.id).values_list(
            "command_name", "outcome"
        )
    )


def record_rule_again(copy: Copy, kind: str, **changed: Any) -> None:
    """As the manager, record the walked association's rule line of a kind
    again, as the world's file has it but for what is `changed`."""
    line = copy.walked.rule(WALKED, kind)
    assert line is not None
    documents = read_json(copy.folder / DOCUMENTS_REPORT_FILE)["documents"]
    payload = {
        "association_id": copy.ids["associations"][WALKED],
        "kind": kind,
        "document_id": documents[line["document"]],
        "section_number": line["section"],
        "pickup_weekday": line["pickup_weekday"],
        "in_force": True,
        **changed,
    }
    executed("record_inspection_rule", payload, copy.manager)


def start_a_round_with_a_picture(copy: Copy, home: str) -> tuple[str, str]:
    """As the manager, on a copy that takes in a photograph from a person:
    start a round for a later day and add to it a home's picture of round
    1, which the company holds. The ids of the round and the photograph."""
    manager = copy.manager
    started = executed(
        "start_inspection_round",
        {"association_id": copy.ids["associations"][WALKED], "walked_on": LATER_DAY},
        manager,
    )
    content = pictures.draw(scene_from(copy.scene(1, home)))
    with beside(content):
        added = executed(
            "add_inspection_photograph",
            {
                "round_id": started["round_id"],
                "unit_id": copy.ids["units"][home],
                "sha256": copy.walked.photograph(1, home)["sha256"],
                "byte_count": len(content),
            },
            manager,
        )
    return started["round_id"], added["photograph_id"]


def test_the_step_is_the_demos_69th() -> None:
    """protects=a copy that holds what the first 68 steps loaded gains the
    agent's readings at its next load, after its inspections are loaded,
    since the step comes after them;
    fails_when=the list holds another number of steps than 81, the step is
    missing, its command stands in the list another number of times than
    twice, here and 76th, or the step anywhere but 69th, with anything
    in the seven places after it but the two steps of the owners' emails,
    the one of the second budget and the four of three more kinds, the
    last of them this command with `--file`, is given anything but the
    folder and `--association assoc-001`, writes a report or takes
    `--expect-replay`, one of the 68 before it is changed, moved or
    renumbered, `manage.py` has no such command in the app `agents`, or
    the help of `load_demo` does not name `--steps 68`;
    no_claim=the list alone: the tests below run it. The 68 are held to
    the list world/tests/test_load_demo.py writes out, the two steps
    after this one, of the owners' emails, by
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
        (one.command, one.command_line(folder, expect_replay=False), one.report)
        for one in demo.DEMO_STEPS
    ]
    # The one after the 68, with the two of the owners' emails, the one of
    # the second budget and the four of three more kinds after it: the
    # 69th to the 76th by their places.
    assert lines[BEFORE : BEFORE + 8] == [
        (SEED, ["--dir", str(folder), "--association", "assoc-001"], None),
        ("build_owner_emails", ["--dir", str(folder)], None),
        ("load_owner_emails", ["--dir", str(folder)], "owner-emails-report.json"),
        ("seed_second_budget", ["--dir", str(folder)], None),
        ("build_upkeep", ["--dir", str(folder)], None),
        (
            "load_documents",
            ["--dir", str(folder), "--file", "documents-2.jsonl"],
            "documents-2-report.json",
        ),
        (
            "load_inspections",
            ["--dir", str(folder), "--file", "inspections-2.jsonl"],
            "inspections-2-report.json",
        ),
        (
            SEED,
            [
                "--dir",
                str(folder),
                "--association",
                "assoc-001",
                "--file",
                "inspections-2.jsonl",
            ],
            None,
        ),
    ]
    assert WALKED == "assoc-001"
    # The 68 before it are as they were, the two of the inspections the
    # 67th and the 68th: a round is loaded before it is read.
    assert [(name, arguments) for name, arguments, _ in lines[:BEFORE]] == (
        expected_steps(folder)[:BEFORE]
    )
    assert [name for name, _, _ in lines[BEFORE - 2 : BEFORE]] == [
        "build_inspections",
        "load_inspections",
    ]
    # The command stands twice: here, for the first file, and last, for
    # the second, which it is given by name.
    assert [name for name, _, _ in lines].count(SEED) == 2
    # It is given the folder and the association, writes no report, and
    # is not handed `--expect-replay`: a load holds it by its entries.
    the_step = demo.DEMO_STEPS[BEFORE]
    assert the_step.command == SEED
    assert the_step.arguments == (
        "--dir",
        demo.FOLDER,
        "--association",
        "assoc-001",
    )
    assert the_step.report is None and not the_step.takes_expect_replay
    assert the_step.command_line(folder, expect_replay=True) == [
        "--dir",
        str(folder),
        "--association",
        "assoc-001",
    ]
    assert get_commands()[SEED] == "agents"
    assert (
        "--steps 68 what it held before the Inspection agent read a round "
        in command.Command.help
    )


@pytest.mark.django_db
def test_the_next_release_gains_the_readings_and_a_later_one_gains_nothing(
    tmp_path: Path, small_demo: None, settings: Settings
) -> None:
    """protects=criterion 14, on a copy as the first piece's load left it:
    a hosted copy that holds what the first 68 steps loaded gains the
    agent's readings and its proposals at its next load, once, with
    nothing carried out for the agent; and no release after that fails at
    the step, reads a photograph again or proposes anything, because of
    what a visitor approved, rejected, marked or started;
    fails_when=the list through its 72nd step on the 68's database gains
    other audit entries than 168, the 28 matchings, the 118 of the step:
    1 `create_agent`, 98 `log_photograph_reading`, 7
    `record_inspection_finding` and 6 `close_violation` that end
    `proposed`, and 6 `log_closing_proposal`, the 21 of the two steps
    of the owners' emails after it and the 1 of the second budget; the
    step reads another
    photograph than the 98 of round 2 that hold no finding; proposes a
    finding anywhere but on the 4 homes whose condition is still there and
    not recorded and the 3 with a new condition, each of its kind; hands
    to a person another photograph than the two covered ones, declined,
    and the one with another home's number; finds nothing on another
    number than 88; proposes another closing than the six of the
    violations whose condition is gone and that are not closed, four of
    them on the two homes that had two, or one for a violation whose
    condition is still there; the proposals that wait are not 24, the
    eleven and those thirteen; a finding, a violation or a closing is
    carried out for the agent; a later load executes anything or changes a
    row; or such a load exits other than 0, executes anything, changes a
    row or reads the photograph of the round started since, where a
    visitor has approved a proposed finding and a proposed closing,
    rejected one of each, marked a covered photograph as looked at and
    started a round with a picture;
    no_claim=every load here stops at the 72nd step, with `--steps 72`:
    the four steps after it, the last of which reads the round of the
    world's second file, are run by world/tests/test_more_kinds_demo.py;
    seed 1 at the small scale, in one process; the full world, a
    new process and a new disk for each load are scripts/check_prod.sh's;
    the visitor is the manager the world assigns the association, and the
    commands are called as the page calls them, not through a browser.
    """
    copy = hosted_copy(tmp_path / "world")
    folder, company_id, after = copy.folder, copy.company_id, copy.after

    # 1. What a hosted copy holds today: the first 68 steps and nothing
    # more. No agent of that name, no row of the five tables, and the
    # eleven proposals that wait.
    assert not Agent.objects.filter(name=AGENT).exists()
    assert reading_counts() == dict.fromkeys(READING_TABLES, 0)
    assert row_counts() == SMALL_ROWS
    assert waiting(company_id) == ELEVEN and len(ELEVEN) == 11
    before = entries_by_command(company_id)
    as_loaded = table_rows()

    # 2. The next release: the list through its 72nd step on that
    # database. The 68 are found there, but for the matchings; the step
    # makes its 118 calls, each with its audit entry, the two steps of the
    # owners' emails after it execute one command for each line of their
    # file, 21, and the step of the second budget adopts one budget.
    ran = load_demo(folder, *THROUGH)
    assert READINGS == 118 and OWNER_EMAILS == 21
    assert MATCHINGS + READINGS + OWNER_EMAILS + SECOND_BUDGET == 168
    assert gained(ran) == 168
    assert ran.output.splitlines()[-5:] == [
        (
            f"load_demo: step 69 ({SEED}) of {ALL}: --dir {folder} "
            f"--association {WALKED}"
        ),
        f"load_demo: step 70 (build_owner_emails) of {ALL}: --dir {folder}",
        f"load_demo: step 71 (load_owner_emails) of {ALL}: --dir {folder}",
        f"load_demo: step 72 (seed_second_budget) of {ALL}: --dir {folder}",
        (
            f"load_demo: the first 72 of {ALL} steps ran; the company gained 168 "
            "audit entries"
        ),
    ]
    set_company(company_id)
    assert entries_by_command(company_id) - before == Counter(
        {
            MATCHING: MATCHINGS,
            **BY_COMMAND,
            **OWNER_EMAILS_BY_COMMAND,
            "adopt_budget": SECOND_BUDGET,
        }
    )
    assert sum(BY_COMMAND.values()) == READINGS
    assert sum(OWNER_EMAILS_BY_COMMAND.values()) == OWNER_EMAILS

    # 98 readings of round 2: every home but the two whose photograph
    # holds a finding.
    read = readings(copy)
    assert len(read) == 98
    assert set(read) == set(copy.homes) - set(copy.recorded)
    by_outcome = homes_by_outcome(read)
    # 7 proposals of a finding on 7 photographs: 4 on homes whose
    # condition is still there and 3 new, each of the kind the home shows.
    proposed = findings_proposed(copy)
    assert set(proposed) == {*after.unrecorded, *after.new}
    assert len(proposed) == 7
    assert by_outcome["proposed"] == {unit for unit, _ in proposed}
    assert len(by_outcome["proposed"]) == 7
    for home in by_outcome["proposed"]:
        assert read[home][1:3] == ("read_findings", None)
    # 3 need a person: the two covered ones, which the stand-in declines,
    # and the one with another home's number, which the runner's check
    # finds. Each keeps the digits read.
    (stray,) = copy.other_number
    assert {home: read[home] for home in by_outcome["needs_person"]} == {
        **{
            home: ("needs_person", "declined", COVERED, copy.scene(2, home)["number"])
            for home in copy.covered
        },
        stray: (
            "needs_person",
            "wrong_number",
            NOT_THIS_HOMES,
            copy.scene(2, stray)["number"],
        ),
    }
    # 88 with nothing found: every other home that was read, none of which
    # shows a thing in round 2.
    assert len(by_outcome["nothing_found"]) == 88
    assert by_outcome["nothing_found"] == {
        unit
        for unit in copy.homes
        if not copy.walked.shows(2, unit) and unit not in copy.covered and unit != stray
    }
    for home in by_outcome["nothing_found"]:
        assert read[home][1:3] == ("read_nothing", None)
    # 6 proposals to close, for the six violations whose condition is gone
    # and that are not closed, four of them on the two homes that had two.
    # The six whose condition is still there get none: two have a finding
    # of round 2, and four a proposal.
    closings = closings_proposed(copy)
    assert set(closings) == set(after.gone_open)
    assert sorted(Counter(unit for unit, _ in closings).values()) == [1, 1, 2, 2]
    assert not set(closings) & set(after.still)
    assert len(after.still) == 6
    assert set(after.still) == {
        *((unit, kind) for unit, kind in after.still if unit in copy.recorded),
        *after.unrecorded,
    }
    assert reading_counts() == {
        "photograph_reading": 98,
        "photograph_reading_rule": 98 * 3,
        "photograph_reading_proposal": 7,
        "violation_closing_proposal": 6,
        "photograph_look": 0,
    }
    # The proposals that wait: the eleven, and 7 more of a finding and 6
    # more to close, 24 in all.
    assert waiting(company_id) == sorted([*ELEVEN, *[CLOSING] * 6, *[FINDING] * 7])
    assert len(waiting(company_id)) == 24
    agent = Agent.objects.get(name=AGENT)
    assert Proposal.objects.filter(proposed_by_agent=agent).count() == 13
    assert {*proposed.values(), *closings.values()} == set(
        Proposal.objects.filter(proposed_by_agent=agent, status="pending")
    )
    # Nothing is carried out for the agent: its calls ended `proposed`,
    # and every row of the inspections is as the 68th step left it, 16
    # findings, 14 violations and 2 closings among them.
    assert of_the_agent() == {(FINDING, "proposed"), (CLOSING, "proposed")}
    assert row_counts() == SMALL_ROWS
    assert table_rows() == as_loaded
    as_read = reading_rows()

    # 3. The release after that executes nothing at all, and so does the
    # step by itself: no photograph is read a second time.
    assert (
        gained(load_demo(folder, *THROUGH, "--expect-replay", "--expect-entries", "0"))
        == 0
    )
    set_company(company_id)
    assert seed(copy) == totals(0, 0, 0, 0, open_violations=12, closings=0)
    assert reading_rows() == as_read and table_rows() == as_loaded
    assert entries_by_command(company_id) - before == Counter(
        {
            MATCHING: MATCHINGS,
            **BY_COMMAND,
            **OWNER_EMAILS_BY_COMMAND,
            "adopt_budget": SECOND_BUDGET,
        }
    )

    # 4. What a visitor may have done before a release, as the manager of
    # the association: approved the first proposed finding on a new
    # condition, rejected the first on a condition that is still there,
    # marked the first covered photograph as looked at, approved the first
    # proposed closing and rejected the second, and started a round for a
    # later day with a picture of a home that shows nothing.
    settings.PHOTOGRAPH_UPLOADS = True
    manager = copy.manager
    new_home, new_kind = after.new[0]
    approved = executed(
        "approve_proposal",
        {"proposal_id": str(proposed[(new_home, new_kind)].id)},
        manager,
    )
    finding = InspectionFinding.objects.get(pk=approved["result"]["finding_id"])
    assert (finding.recorded_by_type, finding.recorded_by_id) == ("staff", manager.id)
    assert str(finding.photograph_id) == copy.photograph(2, new_home)
    executed(
        "reject_proposal",
        {"proposal_id": str(proposed[after.unrecorded[0]].id)},
        manager,
    )
    looked = executed(
        "record_photograph_looked_at",
        {"photograph_id": copy.photograph(2, copy.covered[0]), "note": ""},
        manager,
    )
    first_closing, second_closing = sorted(closings)[:2]
    closed = executed(
        "approve_proposal",
        {"proposal_id": str(closings[first_closing].id)},
        manager,
    )
    closing = ViolationClosing.objects.get(pk=closed["result"]["closing_id"])
    assert (closing.closed_by_type, closing.closed_by_id) == ("staff", manager.id)
    assert str(closing.violation_id) == copy.violation(*first_closing)
    executed(
        "reject_proposal",
        {"proposal_id": str(closings[second_closing].id)},
        manager,
    )
    _, later_photograph = start_a_round_with_a_picture(copy, copy.plain[0])
    assert reading_counts()["photograph_look"] == 1
    assert looked["look_id"]
    assert waiting(company_id) == sorted([*ELEVEN, *[CLOSING] * 4, *[FINDING] * 5])
    as_visited, as_decided = table_rows(), reading_rows()
    entries = entries_by_command(company_id)

    # A load through the 72nd step ends well and executes nothing, and
    # every row, the visitor's among them, is as it was. The photograph of
    # the round the
    # visitor started is not read, and nothing is proposed in the place of
    # what the visitor rejected.
    assert (
        gained(load_demo(folder, *THROUGH, "--expect-replay", "--expect-entries", "0"))
        == 0
    )
    set_company(company_id)
    assert table_rows() == as_visited and reading_rows() == as_decided
    assert entries_by_command(company_id) == entries
    assert not PhotographReading.objects.filter(
        photograph_id=UUID(later_photograph)
    ).exists()
    # The step by itself says so: the approved finding opened a violation
    # and the approved closing closed one, so twelve are not closed.
    assert seed(copy) == totals(0, 0, 0, 0, open_violations=12, closings=0)
    assert entries_by_command(company_id) == entries
    assert waiting(company_id) == sorted([*ELEVEN, *[CLOSING] * 4, *[FINDING] * 5])


@pytest.mark.django_db
def test_the_seed_on_what_the_browser_file_left_and_a_closing_that_became_possible(
    tmp_path: Path, small_demo: None, settings: Settings
) -> None:
    """protects=criterion 14, on a copy as the first piece's browser file
    left it, which is what scripts/check_photograph_readings.sh meets: the
    seed reads what a manager has not decided by hand and proposes no
    closing of a violation a manager closed; run again it executes
    nothing; and on a copy a person has changed since it reads no
    photograph a second time and proposes a closing that has become
    possible;
    fails_when=where a manager has recorded a finding on the home with the
    new lawn condition and made its notice, recorded a finding on the
    first home whose condition is still there, closed the violation of
    the first home whose one condition is gone, started a third round
    with a picture added, withdrawn and added again, and recorded the
    rule line for vehicles again as it stood, the seed leaves anything
    but 96 readings, 5 proposals of a finding, 3 on homes whose condition
    is still there and 2 new, 3 photographs that need a person, 88 with
    nothing found and 5 proposals to close, by 112 calls of which 10 end
    `proposed`, or reads a photograph of the third round; a second run
    there executes anything; or, on a copy the seed has read, where a
    manager then records a finding on the photograph of round 1 of a home
    that shows nothing in either round, a second run does anything but
    propose that one violation's closing, by 2 calls, or a third run
    executes anything;
    no_claim=seed 1 at the small scale, in one process; the browser file's
    rows are named here by the rule web/e2e/inspections-rows.ts states,
    each the first of its kind by its home's label, and the commands are
    called as the page calls them, not through a browser: only the draft
    of the notice is read through its endpoint. scripts/
    check_photograph_readings.sh reads the same counts after the browser
    file itself, on the full world.
    """
    copy = hosted_copy(tmp_path / "world")
    company_id, after = copy.company_id, copy.after
    settings.PHOTOGRAPH_UPLOADS = True

    # The rows the browser file changes, each the first of its kind by
    # its home's label.
    (new_lawn,) = [unit for unit, kind in after.new if kind == LAWN]
    still_home, still_kind = after.unrecorded[0]
    conditions = Counter(unit for unit, _ in after.first)
    put_right_home, put_right_kind = next(
        (unit, kind) for unit, kind in after.gone_open if conditions[unit] == 1
    )
    clean = copy.plain[0]

    with rolled_back(company_id):
        manager = copy.manager
        found = executed(
            FINDING,
            {
                "photograph_id": copy.photograph(2, new_lawn),
                "kind": LAWN,
                "observation": "The front lawn has grown tall since the last round.",
            },
            manager,
        )
        assert found["opened"] is True
        client = ApiClient()
        assert client.login(copy.manager_email).status_code == 200
        days = {"notice_date": "2025-03-14", "cure_by": "2025-03-28"}
        draft = client.get(
            f"/api/violations/{found['violation_id']}/notice-draft", days
        )
        assert draft.status_code == 200, draft.content
        set_company(company_id)
        executed(
            "make_violation_notice",
            {
                "violation_id": found["violation_id"],
                **days,
                "letter_sha256": draft.json()["letter_sha256"],
            },
            manager,
        )
        seen_again = executed(
            FINDING,
            {
                "photograph_id": copy.photograph(2, still_home),
                "kind": still_kind,
                "observation": "It is as it was in the round before.",
            },
            manager,
        )
        assert seen_again["opened"] is False
        executed(
            CLOSING,
            {
                "violation_id": copy.violation(put_right_home, put_right_kind),
                "reason": "cured",
                "photograph_id": copy.photograph(2, put_right_home),
                "note": "",
            },
            manager,
        )
        third_round, first_added = start_a_round_with_a_picture(copy, clean)
        executed(
            "withdraw_inspection_photograph",
            {"photograph_id": first_added, "why": "Added by mistake."},
            manager,
        )
        content = pictures.draw(scene_from(copy.scene(1, clean)))
        with beside(content):
            added_again = executed(
                "add_inspection_photograph",
                {
                    "round_id": third_round,
                    "unit_id": copy.ids["units"][clean],
                    "sha256": copy.walked.photograph(1, clean)["sha256"],
                    "byte_count": len(content),
                },
                manager,
            )
        record_rule_again(copy, VEHICLES)
        # What the browser file leaves: 3 rounds, 202 photographs, each
        # with its bytes, of which 1 is withdrawn, 18 findings, 15
        # violations, 16 notices and 3 closings, and one more rule line.
        assert row_counts() == {
            **SMALL_ROWS,
            "inspection_round": 3,
            "inspection_photograph": 202,
            "inspection_photograph_image": 202,
            "inspection_photograph_withdrawal": 1,
            "inspection_finding": 18,
            "violation": 15,
            "violation_notice": 16,
            "violation_notice_sighting": 17,
            "violation_closing": 3,
            "inspection_rule": SMALL_ROWS["inspection_rule"] + 1,
        }
        as_left, before = table_rows(), entries_by_command(company_id)

        # The seed, the first time: 112 calls, 10 of them ending
        # `proposed`. Fifteen violations, three of them closed.
        assert seed(copy) == totals(96, 88, 5, 3, open_violations=12, closings=5)
        gained_here = entries_by_command(company_id) - before
        assert gained_here == Counter(AFTER_THE_BROWSER)
        assert sum(gained_here.values()) == 112
        assert sum(count for name, count in gained_here.items() if " " in name) == 10
        read = readings(copy)
        assert len(read) == 96
        assert set(read) == set(copy.homes) - {*copy.recorded, new_lawn, still_home}
        by_outcome = homes_by_outcome(read)
        proposed = findings_proposed(copy)
        assert set(proposed) == {
            *after.unrecorded[1:],
            *((unit, kind) for unit, kind in after.new if unit != new_lawn),
        }
        assert (len(after.unrecorded[1:]), len(proposed)) == (3, 5)
        assert by_outcome["needs_person"] == {*copy.covered, *copy.other_number}
        assert len(by_outcome["nothing_found"]) == 88
        closings = closings_proposed(copy)
        assert set(closings) == set(after.gone_open) - {
            (put_right_home, put_right_kind)
        }
        assert len(closings) == 5
        assert reading_counts() == {
            "photograph_reading": 96,
            "photograph_reading_rule": 96 * 3,
            "photograph_reading_proposal": 5,
            "violation_closing_proposal": 5,
            "photograph_look": 0,
        }
        # No photograph of the round the manager started is read, and
        # nothing is carried out for the agent.
        assert not PhotographReading.objects.filter(
            photograph_id__in=[first_added, added_again["photograph_id"]]
        ).exists()
        assert (
            InspectionPhotograph.objects.filter(round_id=UUID(third_round)).count() == 2
        )
        assert of_the_agent() == {(FINDING, "proposed"), (CLOSING, "proposed")}
        assert table_rows() == as_left
        as_read, entries = reading_rows(), entries_by_command(company_id)

        # The second time: none.
        assert seed(copy) == totals(0, 0, 0, 0, open_violations=12, closings=0)
        assert entries_by_command(company_id) == entries
        assert reading_rows() == as_read and table_rows() == as_left

    # A closing that has become possible since. On the copy as the load
    # left it the seed runs, and then a manager records a finding on the
    # photograph of round 1 of a home that shows nothing in either round:
    # a violation whose last sighting is of round 1, at a home whose
    # photograph of round 2 the agent read and found nothing on.
    with rolled_back(company_id):
        assert seed(copy) == totals(98, 88, 7, 3, open_violations=12, closings=6)
        before = entries_by_command(company_id)
        as_read = reading_rows()
        opened = executed(
            FINDING,
            {
                "photograph_id": copy.photograph(1, clean),
                "kind": LAWN,
                "observation": "The front lawn was tall on the first walk.",
            },
            copy.manager,
        )
        assert opened["opened"] is True
        entries = entries_by_command(company_id)
        assert entries - before == Counter({FINDING: 1})
        # No photograph is read a second time, and the one closing is
        # proposed, by its two calls.
        assert seed(copy) == totals(0, 0, 0, 0, open_violations=13, closings=1)
        assert entries_by_command(company_id) - entries == Counter(
            {"close_violation proposed": 1, "log_closing_proposal": 1}
        )
        (row,) = ViolationClosingProposal.objects.filter(
            violation_id=opened["violation_id"]
        )
        assert str(row.photograph_id) == copy.photograph(2, clean)
        now_read = reading_rows()
        assert len(now_read["violation_closing_proposal"]) == 7
        assert {
            table: rows
            for table, rows in now_read.items()
            if table != "violation_closing_proposal"
        } == {
            table: rows
            for table, rows in as_read.items()
            if table != "violation_closing_proposal"
        }
        # And a third time: none.
        entries = entries_by_command(company_id)
        assert seed(copy) == totals(0, 0, 0, 0, open_violations=13, closings=0)
        assert entries_by_command(company_id) == entries
        assert reading_rows() == now_read


@pytest.mark.django_db
def test_the_seed_ends_well_on_a_rule_recorded_again_and_where_agents_are_off(
    tmp_path: Path, small_demo: None
) -> None:
    """protects=criterion 14 and "What `make check` and the demo run": a
    release does not fail at the step because a visitor has recorded a
    rule line again, with another pickup day or another section, before
    the copy gained the step or after it, and the step proposes nothing
    where an admin has switched agents off for the command;
    fails_when=on a copy that holds the first 68 steps the seed exits
    other than 0, or: where the rule line for trash containers was
    recorded again with the pickup day after the day round 2 was walked,
    it does anything but hand the photographs that show containers to a
    person, with the stand-in's reason, beside the three, propose the
    other findings, and propose the closings but those of trash
    containers; where the rule line for vehicles was recorded again
    citing the section of the trash containers' rule, it does anything
    but hand all 98 photographs to a person and propose nothing; where
    the trash containers' line is recorded again after the seed ran, a
    second run executes anything; where `record_inspection_finding` is at
    `off` for the association, it reads a photograph or proposes
    anything; where `close_violation` is, it proposes a closing, or reads
    and proposes other than on a copy nobody has touched; or a second run
    executes anything in any of them;
    no_claim=seed 1 at the small scale, in one process; a rule line is
    recorded as the manager and a level set as the admin, as the pages
    call the commands, not through a browser. What the stand-in makes of
    a rule it cannot read is its own: a model's answer to such a rule is
    the eval's.
    """
    copy = hosted_copy(tmp_path / "world")
    company_id, after = copy.company_id, copy.after
    association_id = copy.ids["associations"][WALKED]
    trash_line = copy.walked.rule(WALKED, TRASH)
    assert trash_line is not None
    walked_on = copy.walked.day(2)
    # The day after the one round 2 was walked: with it as the pickup day
    # the round was walked the day before, when one wording lets the
    # containers out and a picture does not say when.
    day_after = (walked_on.weekday() + 1) % 7
    assert trash_line["pickup_weekday"] not in (walked_on.weekday(), day_after)
    with_containers = {
        unit for unit in copy.homes if TRASH in copy.walked.shows(2, unit)
    } - set(copy.recorded)
    showing = {*after.unrecorded, *after.new}
    assert with_containers and with_containers < {unit for unit, _ in showing}

    # Another pickup day, before the seed's first run. The photographs
    # that show containers go to a person, since the stand-in cannot hold
    # them to that day; no closing is proposed for trash containers, since
    # the round was walked the day before the pickup day.
    with rolled_back(company_id):
        record_rule_again(copy, TRASH, pickup_weekday=day_after)
        before = entries_by_command(company_id)
        finds = {pair for pair in showing if pair[0] not in with_containers}
        closes = {pair for pair in after.gone_open if pair[1] != TRASH}
        assert len(closes) < len(after.gone_open)
        handed = 3 + len(with_containers)
        assert seed(copy) == totals(
            98,
            98 - len(finds) - handed,
            len(finds),
            handed,
            open_violations=12,
            closings=len(closes),
        )
        read = readings(copy)
        by_outcome = homes_by_outcome(read)
        assert by_outcome["needs_person"] == {
            *with_containers,
            *copy.covered,
            *copy.other_number,
        }
        for home in with_containers:
            assert read[home][:3] == ("needs_person", "declined", NO_RULE)
        assert set(findings_proposed(copy)) == finds
        assert set(closings_proposed(copy)) == closes
        assert entries_by_command(company_id) - before == Counter(
            {
                "create_agent": 1,
                "log_photograph_reading": 98,
                "record_inspection_finding proposed": len(finds),
                "close_violation proposed": len(closes),
                "log_closing_proposal": len(closes),
            }
        )
        entries, as_read = entries_by_command(company_id), reading_rows()
        assert seed(copy) == totals(0, 0, 0, 0, open_violations=12, closings=0)
        assert entries_by_command(company_id) == entries
        assert reading_rows() == as_read

    # Another section, before the seed's first run: the rule line for
    # vehicles cites the section of the trash containers' rule, whose text
    # is no wording of parking. The stand-in can hold no picture to it, so
    # every photograph goes to a person and nothing is proposed.
    with rolled_back(company_id):
        vehicles_line = copy.walked.rule(WALKED, VEHICLES)
        assert vehicles_line is not None
        assert vehicles_line["document"] == trash_line["document"]
        assert vehicles_line["section"] != trash_line["section"]
        record_rule_again(copy, VEHICLES, section_number=trash_line["section"])
        before = entries_by_command(company_id)
        assert seed(copy) == totals(98, 0, 0, 98, open_violations=12, closings=0)
        read = readings(copy)
        assert len(read) == 98
        assert Counter((one[0], one[1], one[2]) for one in read.values()) == Counter(
            {
                ("needs_person", "declined", NO_RULE): 96,
                ("needs_person", "declined", COVERED): 2,
            }
        )
        assert {home for home, one in read.items() if one[2] == COVERED} == set(
            copy.covered
        )
        assert entries_by_command(company_id) - before == Counter(
            {"create_agent": 1, "log_photograph_reading": 98}
        )
        assert not findings_proposed(copy) and not closings_proposed(copy)
        entries = entries_by_command(company_id)
        assert seed(copy) == totals(0, 0, 0, 0, open_violations=12, closings=0)
        assert entries_by_command(company_id) == entries

    # Another pickup day, after the seed's first run: a second run ends
    # well and executes nothing. The readings were held against the line
    # that stood, and none is made again.
    with rolled_back(company_id):
        assert seed(copy) == totals(98, 88, 7, 3, open_violations=12, closings=6)
        record_rule_again(copy, TRASH, pickup_weekday=day_after)
        entries, as_read = entries_by_command(company_id), reading_rows()
        assert seed(copy) == totals(0, 0, 0, 0, open_violations=12, closings=0)
        assert entries_by_command(company_id) == entries
        assert reading_rows() == as_read

    # Agents switched off for the finding's command, for the association:
    # nothing is read, so nothing is proposed, a closing neither. The
    # agent's own row may be made before the level is known.
    admin = copy.staff("staff-admin")
    with rolled_back(company_id):
        executed(
            "set_autonomy_level",
            {"association_id": association_id, "command_name": FINDING, "level": "off"},
            admin,
        )
        before = entries_by_command(company_id)
        assert seed(copy) == totals(
            98, 0, 0, 0, open_violations=12, closings=0, passed_over=98
        )
        assert entries_by_command(company_id) - before in (
            Counter(),
            Counter({"create_agent": 1}),
        )
        assert reading_counts() == dict.fromkeys(READING_TABLES, 0)
        assert waiting(company_id) == ELEVEN
        entries = entries_by_command(company_id)
        assert seed(copy) == totals(
            98, 0, 0, 0, open_violations=12, closings=0, passed_over=98
        )
        assert entries_by_command(company_id) == entries

    # Agents switched off for the closing's command: the photographs are
    # read as on a copy nobody has touched, and no closing is proposed.
    with rolled_back(company_id):
        executed(
            "set_autonomy_level",
            {"association_id": association_id, "command_name": CLOSING, "level": "off"},
            admin,
        )
        before = entries_by_command(company_id)
        assert seed(copy) == totals(98, 88, 7, 3, open_violations=12, closings=0)
        assert entries_by_command(company_id) - before == Counter(
            {
                "create_agent": 1,
                "log_photograph_reading": 98,
                "record_inspection_finding proposed": 7,
            }
        )
        assert set(findings_proposed(copy)) == showing
        assert not closings_proposed(copy)
        assert waiting(company_id) == sorted([*ELEVEN, *[FINDING] * 7])
        entries = entries_by_command(company_id)
        assert seed(copy) == totals(0, 0, 0, 0, open_violations=12, closings=0)
        assert entries_by_command(company_id) == entries
