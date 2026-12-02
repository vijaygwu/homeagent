"""The demo's four steps of three more kinds, with real commands, on the
world of seed 1 at the small scale (criterion 21 and "What `make check`
and the demo run" of docs/specs/m4-7-3-three-more-kinds.md; hosting rule 4
of CLAUDE.md).

A hosted copy holds what the first 72 steps loaded. Its next release runs
the whole list on that database: the 72 are found there, and the four
steps execute: the world's second files are written beside the world, the
standards of upkeep and then their rule lines, one more round and its
photographs are recorded as the system actor, and the Inspection agent
reads that round with a stand-in for the model. Every release after that
runs the four again, on a database that visitors have used, and they must
then end well, execute nothing and read no photograph a second time: a
release that fails is a deploy that fails.

Two rows of a visitor can stand in the way of the second files before
the steps first run: a round of `assoc-001` on the round's day, and a
document of `assoc-001` under the title of its standards. The loads then
pass that line over with what rests on it, the release ends well, and
every release after it sends that one call again and is refused again:
one refused entry in the audit log for each release, which `load_demo`
names in its last line. What the loads themselves do on those two copies
is shown at the loader's own level, with more ways of each, by
server/world/tests/test_upkeep_copies.py, and what the seed does by
server/agents/tests/test_more_kinds_seed.py; here each goes through
`load_demo`, with every step of the demo before the four.

Nothing is stubbed but the counting of the pictures drawn. The one thing
that differs from a host is the scale: `DEMO_STEPS` of the command's
module is put in place with `--scale small` in its first step, as
server/world/tests/test_inspections_demo.py does. On the small world the
second files hold 2 documents, 5 rule lines, the round and 10
photographs, where the full world's hold 35, 95, the round and 50;
scripts/check_more_kinds.sh and scripts/check_prod.sh hold the full
world's counts.

One loaded demo serves several copies: what a visitor does and the loads
after it run inside a savepoint that is rolled back. Every test here is
rolled back.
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
from actions.tests.world import table_counts
from agents.tests.close_world import rolled_back
from audit.models import AuditEntry
from conftest import PASSWORD, ApiClient, executed, staff_actor
from documents.models import Document
from inspections.bytes_beside import beside
from inspections.models import (
    InspectionFinding,
    InspectionPhotograph,
    InspectionRound,
    InspectionRule,
    PhotographReading,
    PhotographReadingProposal,
    Violation,
)
from tenancy.context import set_company
from world import demo, pictures
from world.management.commands import load_demo as command
from world.tests.inspecting import (
    LAWN,
    LOADER,
    SMALL_ROWS,
    WALKED,
    Draws,
    read_folder,
    row_counts,
    scene_from,
    table_rows,
)
from world.tests.loading import Json, Ran, read_id_map, read_json, read_world, run
from world.tests.test_load_demo import expected_steps
from world.tests.upkeeping import (
    DOCUMENTS_2_REPORT,
    INSPECTIONS_2_REPORT,
    MAILBOX,
    NEW_KINDS,
    ROUND_FROM,
    ROUND_KEY,
    SMALL_COMMANDS_2,
    SMALL_ROWS_2,
    WEEDS,
    passed,
    read_lines,
    standards_title,
    verify_both_documents,
    verify_both_inspections,
)

# The steps a hosted copy had run before this piece, the last of them the
# one of the second budget (docs/specs/m3-4-where-the-assessments-go.md),
# and the list's length with this piece's four. Written out here, not
# taken from the code.
BEFORE = 72
ALL = 77
# Every load here stops at the list's 76th step, with `--steps 76`: the
# step after it, the drafted replies of the Owner reply agent
# (docs/specs/m4-2-2-owner-reply-agent.md), is another piece's, and
# server/world/tests/test_owner_reply_demo.py runs the whole list, also on
# a copy a visitor has used. A load that names `--steps` itself stops
# where it says.
LOADED = 76
BUILD = "build_upkeep"
LOAD_DOCUMENTS = "load_documents"
LOAD_INSPECTIONS = "load_inspections"
SEED = "seed_photograph_readings"
# The world's two second files and the report each load writes, written
# out here.
DOCUMENTS_2 = "documents-2.jsonl"
INSPECTIONS_2 = "inspections-2.jsonl"
# What a whole load executes after the first, apart from the steps: the two
# matchings of each of the fourteen reconciled months, once more.
MATCHINGS = 28
MATCHING = "match_bank_statement"
# What the four steps leave on a copy that holds the first 72, an audit
# entry for each call. The two loads carry out one command for each line
# of the second files, which at the small scale hold 2 documents, 5 rule
# lines, the round and its 10 photographs: 18. The seed then logs 10
# readings and proposes 6 findings, which are calls that were not carried
# out and stand under their command and their outcome: 16. The agent is
# there, made by the 69th step, and no closing is proposed.
BY_COMMAND = {
    "record_document": 2,
    "record_inspection_rule": 5,
    "start_inspection_round": 1,
    "add_inspection_photograph": 10,
    "log_photograph_reading": 10,
    "record_inspection_finding proposed": 6,
}
LOADS = 2 + 5 + 1 + 10
SEEDED = 10 + 6
MORE_KINDS = LOADS + SEEDED
# What the 69th step left: 98 readings of round 2, 7 proposals of a
# finding and 6 to close.
EARLIER_READINGS = 98
EARLIER_FINDINGS = 7
EARLIER_CLOSINGS = 6
FINDING = "record_inspection_finding"
CLOSING = "close_violation"
RECORD = "record_document"
START = "start_inspection_round"
AGENT = "Inspection agent"
STAND_IN = "stand-in"
# Why the covered photograph went to a person, as its reading keeps it.
COVERED = "The yard and the driveway cannot be seen."
# The one line the seed prints where the load passed the round over since
# a person's round holds its day.
PASSED_OVER = (
    "assoc-001:round:3: the load of inspections-2.jsonl passed this round over "
    "(round_exists), since another round of assoc-001 holds its day: no "
    "photograph is read and nothing is proposed"
)
# The module that writes the second files, which asks for each picture of
# its round once, for its SHA-256.
UPKEEP_BUILDER = "world.upkeep"
# The five tables of what the agent read and of a person's look.
READING_TABLES = (
    "photograph_reading",
    "photograph_reading_rule",
    "photograph_reading_proposal",
    "violation_closing_proposal",
    "photograph_look",
)

# The last line of a load, with what it says after the count where a line
# of the second files was passed over.
GAINED = re.compile(
    r"^load_demo: the first 76 of 77 steps ran; the company gained (\d+) audit entries"
    r"(?:; (\d+) lines of the world's second files were passed over, since a "
    r"visitor's row stands in their way, and (\d+) calls were refused: the "
    r"count holds an entry for each refused call)?$"
)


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


def gained(ran: Ran) -> tuple[int, int, int]:
    """What the last line of a whole load that ended well said: how many
    audit entries its company gained, and, where it names them, how many
    lines of the second files were passed over and how many calls were
    refused; 0 and 0 where it names none."""
    assert ran.exit_code == 0, ran.output
    found = GAINED.match(ran.output.splitlines()[-1])
    assert found is not None, ran.output
    entries, lines, refused = found.groups()
    return int(entries), int(lines or 0), int(refused or 0)


def entries_by_command(company_id: UUID) -> Counter[str]:
    """How many audit entries the company holds of each command that was
    carried out, and of each that was not, under `<command> <outcome>`."""
    set_company(company_id)
    return Counter(
        name if outcome == "executed" else f"{name} {outcome}"
        for name, outcome in AuditEntry.objects.values_list("command_name", "outcome")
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


def waiting(command_name: str) -> int:
    """How many proposals of a command wait, of the company that is
    set."""
    return Proposal.objects.filter(status="pending", command_name=command_name).count()


def counted(report: Json) -> tuple[int, int, int, int, int]:
    """What a load of a second file says in its report that it issued,
    executed, replayed and was refused, and how many lines it passed
    over."""
    return (
        report["commands_issued"],
        report["commands_executed"],
        report["commands_replayed"],
        report["commands_refused"],
        report["lines_passed_over"],
    )


@dataclasses.dataclass(frozen=True)
class Copy:
    """A copy that holds the first 72 steps, with the ids its loads gave
    their rows. The company is set."""

    folder: Path
    world: Json
    ids: Json
    company_id: UUID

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

    def report(self, name: str) -> Json:
        found: Json = read_json(self.folder / name)
        return found

    def round_of_may(self) -> list[InspectionRound]:
        """The rounds of the walked association on the day of the second
        file's round: one at most, which the database holds."""
        return list(
            InspectionRound.objects.filter(
                association_id=self.ids["associations"][WALKED], walked_on=ROUND_FROM
            )
        )


def hosted_copy(folder: Path) -> Copy:
    """What a hosted copy holds today: the first 72 steps and nothing
    more. No second file and no report of one, no document under the
    standards' title, no rule line of a new kind, no round on the round's
    day, and of the agent's readings those of round 2 alone. The company
    is left set."""
    ran = load_demo(folder, "--steps", str(BEFORE))
    assert ran.exit_code == 0, ran.output
    assert ran.output.splitlines()[-1].startswith(
        f"load_demo: the first {BEFORE} of {ALL} steps ran; "
    )
    world, ids = read_world(folder), read_id_map(folder)
    assert (world["seed"], world["scale"]) == (1, "small")
    company_id = UUID(ids["company"])
    for name in (DOCUMENTS_2, INSPECTIONS_2, DOCUMENTS_2_REPORT, INSPECTIONS_2_REPORT):
        assert not (folder / name).exists(), name
    set_company(company_id)
    copy = Copy(folder=folder, world=world, ids=ids, company_id=company_id)
    assert row_counts() == SMALL_ROWS
    assert not Document.objects.filter(title__startswith="Standards for").exists()
    assert not InspectionRule.objects.filter(kind__in=NEW_KINDS).exists()
    assert copy.round_of_may() == []
    assert reading_counts() == {
        "photograph_reading": EARLIER_READINGS,
        "photograph_reading_rule": EARLIER_READINGS * 3,
        "photograph_reading_proposal": EARLIER_FINDINGS,
        "violation_closing_proposal": EARLIER_CLOSINGS,
        "photograph_look": 0,
    }
    return copy


def step_lines(folder: Path) -> list[str]:
    """The four steps as `load_demo` announces them."""
    return [
        f"load_demo: step 73 ({BUILD}) of {ALL}: --dir {folder}",
        (
            f"load_demo: step 74 ({LOAD_DOCUMENTS}) of {ALL}: --dir {folder} "
            f"--file {DOCUMENTS_2}"
        ),
        (
            f"load_demo: step 75 ({LOAD_INSPECTIONS}) of {ALL}: --dir {folder} "
            f"--file {INSPECTIONS_2}"
        ),
        (
            f"load_demo: step {LOADED} ({SEED}) of {ALL}: --dir {folder} "
            f"--association {WALKED} --file {INSPECTIONS_2}"
        ),
    ]


def readings_of_may(copy: Copy) -> list[PhotographReading]:
    """The agent's readings of the photographs of the round the load of
    the second file recorded, each by the stand-in."""
    round_id = copy.report(INSPECTIONS_2_REPORT)["rows"][ROUND_KEY]
    found = list(PhotographReading.objects.filter(photograph__round_id=UUID(round_id)))
    for one in found:
        assert (one.model, one.prompt_version) == (STAND_IN, STAND_IN)
    return found


def findings_of_may(copy: Copy) -> list[PhotographReadingProposal]:
    """The findings the agent proposed on the photographs of that round,
    in the order they were proposed."""
    round_id = copy.report(INSPECTIONS_2_REPORT)["rows"][ROUND_KEY]
    return list(
        PhotographReadingProposal.objects.filter(
            reading__photograph__round_id=UUID(round_id)
        )
        .select_related("proposal")
        .order_by("id")
    )


def test_the_four_steps_are_the_demos_73rd_to_76th() -> None:
    """protects=criterion 21 and hosting rule 4: `load_demo` holds its four
    new steps last, after every step a hosted copy holds, so that a copy
    that holds what the first 72 steps loaded gains the three more kinds
    at its next load, and no step that exists loads anything it did not
    load;
    fails_when=the list holds another number of steps than 77; one of the
    four is missing, stands twice or anywhere but as the 73rd to the 76th,
    in the order the files are written, the documents loaded, the
    inspections loaded and the round read; a load is given anything but
    the folder and its second file by name, or the seed anything but the
    folder, `assoc-001` and the second file of inspections; a load writes
    another report than the one of its second file, the first or the
    fourth writes one, or one of them is handed `--expect-replay`; a step
    but the two loads is said to pass lines over; one of the 72 before
    them is changed, moved, renumbered or given `--file`; `manage.py` has
    no such command; or the help or the docstring of `load_demo` does not
    name `--steps 72` with the three more kinds;
    no_claim=the list alone: the tests below run it. The 72 are held to
    the list world/tests/test_load_demo.py writes out.
    """
    folder = Path("/repo/var/world/seed-1-full")
    assert len(demo.DEMO_STEPS) == ALL
    lines = [
        (one.command, one.command_line(folder, expect_replay=False), one.report)
        for one in demo.DEMO_STEPS
    ]
    # The four after the 72, the 73rd to the 76th by their places.
    assert lines[BEFORE : BEFORE + 4] == [
        (BUILD, ["--dir", str(folder)], None),
        (
            LOAD_DOCUMENTS,
            ["--dir", str(folder), "--file", "documents-2.jsonl"],
            "documents-2-report.json",
        ),
        (
            LOAD_INSPECTIONS,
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
    assert (DOCUMENTS_2_REPORT, INSPECTIONS_2_REPORT) == (
        "documents-2-report.json",
        "inspections-2-report.json",
    )
    assert WALKED == "assoc-001"
    # The 72 before them are as they were, the step of the second budget
    # the 72nd, and none of them is given a file by name: each load of a
    # first file reads the file it read and writes the report it wrote.
    assert [(name, arguments) for name, arguments, _ in lines[:BEFORE]] == (
        expected_steps(folder)[:BEFORE]
    )
    assert lines[BEFORE - 1][0] == "seed_second_budget"
    assert not [one for one in demo.DEMO_STEPS[:BEFORE] if "--file" in one.arguments]
    assert lines[11] == (
        LOAD_DOCUMENTS,
        ["--dir", str(folder)],
        "documents-report.json",
    )
    assert lines[67] == (
        LOAD_INSPECTIONS,
        ["--dir", str(folder)],
        "inspections-report.json",
    )
    assert lines[68] == (SEED, ["--dir", str(folder), "--association", WALKED], None)
    names = [name for name, _, _ in lines]
    assert (
        names.count(BUILD),
        names.count(LOAD_DOCUMENTS),
        names.count(LOAD_INSPECTIONS),
        names.count(SEED),
    ) == (1, 2, 2, 2)
    # None of the four is handed `--expect-replay`: `load_demo` reads the
    # two loads' reports, and holds the seed by its entries. The two loads,
    # and no other step, say in their reports what they passed over.
    for the_step in demo.DEMO_STEPS[BEFORE : BEFORE + 4]:
        assert not the_step.takes_expect_replay
        assert the_step.command_line(folder, expect_replay=True) == (
            the_step.command_line(folder, expect_replay=False)
        )
    assert [
        number
        for number, one in enumerate(demo.DEMO_STEPS, start=1)
        if one.may_pass_over
    ] == [74, 75]
    commands = get_commands()
    assert (
        commands[BUILD],
        commands[LOAD_DOCUMENTS],
        commands[LOAD_INSPECTIONS],
        commands[SEED],
    ) == ("world", "world", "world", "agents")
    # `load_demo` says how to load what the demo held before the four, in
    # its help and in its docstring.
    said = "--steps 72 what it held before it gained its three more kinds"
    assert said in " ".join(command.Command.help.split())
    assert command.__doc__ is not None
    assert f"`--steps 72` {said.removeprefix('--steps 72 ')}" in " ".join(
        command.__doc__.split()
    )


@pytest.mark.django_db
def test_the_demo_gains_its_three_more_kinds_once_and_leaves_them_to_its_visitors(
    tmp_path: Path, small_demo: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=criterion 21 and hosting rule 4: `--steps 72` loads what
    the demo held before it gained its three more kinds; a hosted copy
    that holds that gains them at its next load, once, with nothing that
    the first 72 steps did not load before; and no release after that
    fails at the four steps, records anything, draws a picture as a load
    or reads a photograph a second time, because a visitor approved a
    proposed finding of the new round or rejected one;
    fails_when=`--steps 72` leaves a second file, a report of one, a
    document under the standards' title, a rule line of a new kind, a
    round on the round's day or a reading of another round than round 2;
    the whole list on that database gains other audit entries than 62,
    the 28 matchings, which a second load of the first 72 steps gained
    before this piece, and the 34 of the four steps: 2 `record_document`,
    5 `record_inspection_rule`, 1 `start_inspection_round` and 10
    `add_inspection_photograph`, each as the system actor, 10
    `log_photograph_reading`, and 6 `record_inspection_finding` that end
    `proposed`; `--expect-replay` does not say of that load, with exit 1,
    that `load_documents` executed 2 commands and `load_inspections` 16,
    or says it of another step; the ten tables of the inspections gain
    other rows than 5 rule lines, 1 round and 10 photographs with their
    pictures, or the documents other than 2 with 5 sections; the round's
    readings are not 10, 3 with nothing found, 6 with a finding proposed
    and 1 for a person, or a closing is proposed; the list of the agents'
    runs does not open with the seven photographs of the round that were
    not passed as clean, before the sixteen runs the demo held, or the
    association's proposals to decide are not counted as 22, the sixteen
    it held and the six proposed findings, of which the reading's first
    twenty hold the first four, each of its kind, of the round's day and
    leading to its photograph in the round; the two checks with
    `--also` fail; a later load under `--expect-replay` exits other than
    0, gains an entry, changes a row, has the loader draw a picture or
    does not say in each of the two reports that it replayed every
    command, with no call refused and no line passed over; or, where a
    manager has approved one proposed finding of the new round and
    rejected another, a whole load under both flags exits other than 0,
    gains an entry, changes a row or a reading, or reads a photograph a
    second time;
    no_claim=seed 1 at the small scale, in one process: 18 commands and
    16 entries of the seed where the full world has 181 and 62; the full
    world, a new process and a new disk for each load are
    scripts/check_prod.sh's; the visitor is the manager the world assigns
    the association, and the commands are called as the page calls them,
    not through a browser. Which home shows what, and what each reading
    is held to, is agents/tests/test_more_kinds_seed.py's.
    """
    folder = tmp_path / "world"
    draws = Draws(monkeypatch)

    # 1. What a hosted copy holds today: the first 72 steps and nothing
    # more, which is what `--steps 72` loads.
    copy = hosted_copy(folder)
    company_id = copy.company_id
    before = entries_by_command(company_id)
    documents_before = Document.objects.count()
    as_held, as_read = table_rows(), reading_rows()
    assert (waiting(FINDING), waiting(CLOSING)) == (EARLIER_FINDINGS, EARLIER_CLOSINGS)
    draws.clear()

    # 2. The next release: the whole list on that database. The 72 are
    # found there, but for the matchings; the two loads execute one
    # command for each line of the two files the first of the four wrote,
    # 18; and the seed leaves 16 entries more: 62 in all. The load is run
    # under `--expect-replay`, which runs every step all the same and then
    # says, with exit 1, which of the steps that write a report executed a
    # command: the two loads of the second files, and no other.
    ran = load_demo(folder, "--expect-replay")
    assert (LOADS, SEEDED, MORE_KINDS) == (18, 16, 34)
    assert LOADS == SMALL_COMMANDS_2 and MATCHINGS + MORE_KINDS == 62
    assert ran.exit_code == 1, ran.output
    assert ran.output.splitlines()[-6:] == [
        *step_lines(folder),
        (
            f"load_demo: the first {LOADED} of {ALL} steps ran; the company gained "
            "62 audit entries"
        ),
        (
            f"load_demo: --expect-replay: {LOAD_DOCUMENTS} executed 2 commands, "
            f"{LOAD_INSPECTIONS} executed 16 commands"
        ),
    ]
    # Exactly the matchings, which the 72 gained at a second load before
    # this piece, and the calls of the four steps.
    set_company(company_id)
    assert entries_by_command(company_id) - before == Counter(
        {MATCHING: MATCHINGS, **BY_COMMAND}
    )
    assert sum(BY_COMMAND.values()) == MORE_KINDS
    # The loads' commands were each carried out as the system actor, and
    # the findings were proposed by the agent and not carried out.
    agent_id = Agent.objects.get(name=AGENT).id
    assert set(
        AuditEntry.objects.filter(
            command_name__in=[
                RECORD,
                "record_inspection_rule",
                START,
                "add_inspection_photograph",
            ]
        ).values_list("actor_type", "actor_id", "outcome")
    ) == {("system", None, "executed")}
    assert set(
        AuditEntry.objects.filter(
            command_name=FINDING, actor_type="agent", actor_id=agent_id
        ).values_list("outcome", flat=True)
    ) == {"proposed"}
    # The two reports, each of its own file.
    documents_report = copy.report(DOCUMENTS_2_REPORT)
    inspections_report = copy.report(INSPECTIONS_2_REPORT)
    assert counted(documents_report) == (2, 2, 0, 0, 0)
    assert counted(inspections_report) == (16, 16, 0, 0, 0)
    assert documents_report["passed_over"] == inspections_report["passed_over"] == []
    lines = read_lines(folder / INSPECTIONS_2)
    assert sorted(inspections_report["rows"]) == sorted(line["key"] for line in lines)
    assert len(lines) == 16 and len(read_lines(folder / DOCUMENTS_2)) == 2
    # The rows: 5 rule lines, the round and 10 photographs, each with its
    # picture, and 2 documents of 5 sections in all. Every row the copy
    # held is as it was.
    more = {
        table: count
        for table, count in SMALL_ROWS_2.items()
        if table.startswith("inspection")
    }
    assert more == {
        "inspection_rule": 5,
        "inspection_round": 1,
        "inspection_photograph": 10,
        "inspection_photograph_image": 10,
    }
    with_the_second = {
        table: count + more.get(table, 0) for table, count in SMALL_ROWS.items()
    }
    assert row_counts() == with_the_second
    as_loaded = table_rows()
    for table, rows in as_held.items():
        assert [row for row in as_loaded[table] if row in rows] == rows, table
    assert Document.objects.count() == documents_before + SMALL_ROWS_2["document"]
    assert Document.objects.filter(title__startswith="Standards for").count() == 2
    (walked,) = copy.round_of_may()
    assert (str(walked.id), walked.started_by_type) == (
        inspections_report["rows"][ROUND_KEY],
        "system",
    )
    assert InspectionPhotograph.objects.filter(round_id=walked.id).count() == 10
    assert verify_both_documents(folder).exit_code == 0
    assert verify_both_inspections(folder).exit_code == 0
    # The pictures: the step that writes the files drew each of the round's
    # ten for its SHA-256, and the loader asked for each as its command was
    # carried out.
    assert draws.by(UPKEEP_BUILDER) == 10 and draws.by(LOADER) == 10
    # The round as the agent read it: 10 readings, 3 with nothing found,
    # 6 with a finding proposed and 1 for a person, the covered one; 6
    # findings, 2 of weeds, 3 of the mailbox and 1 of the lawn; and no
    # closing. What the 69th step read is as it was.
    read = readings_of_may(copy)
    assert Counter(one.outcome for one in read) == Counter(
        {"nothing_found": 3, "proposed": 6, "needs_person": 1}
    )
    assert {one.rules_sent for one in read} == {5}
    (handed,) = [one for one in read if one.outcome == "needs_person"]
    assert (handed.disposition, handed.reason) == ("declined", COVERED)
    proposed = findings_of_may(copy)
    assert Counter(row.kind for row in proposed) == Counter(
        {WEEDS: 2, MAILBOX: 3, LAWN: 1}
    )
    assert reading_counts() == {
        "photograph_reading": EARLIER_READINGS + 10,
        "photograph_reading_rule": EARLIER_READINGS * 3 + 10 * 5,
        "photograph_reading_proposal": EARLIER_FINDINGS + 6,
        "violation_closing_proposal": EARLIER_CLOSINGS,
        "photograph_look": 0,
    }
    now_read = reading_rows()
    for table in READING_TABLES:
        assert now_read[table][: len(as_read[table])] == as_read[table], table
    assert (waiting(FINDING), waiting(CLOSING)) == (
        EARLIER_FINDINGS + 6,
        EARLIER_CLOSINGS,
    )
    # What the demo then shows of the round, by the two readings the
    # Agents page and Work ask: the seven photographs the agent did not
    # pass as clean are its newest runs, before the sixteen the demo held;
    # and the six proposed findings are the newest of the association's
    # proposals to decide, after the sixteen it held, each of its kind,
    # of the round's day, leading to its photograph in the round.
    # `proposed` holds them in the order they were made.
    (admin_email,) = [
        row["email"] for row in copy.world["staff"] if row["role"] == "admin"
    ]
    client = ApiClient()
    assert client.login(admin_email).status_code == 200
    listed = client.get("/api/agent-runs", {})
    assert listed.status_code == 200, listed.content
    assert listed.json()["next_cursor"] is None
    runs = listed.json()["items"]
    assert len(runs) == 16 + 7
    assert [(one["kind"], one["agent"]["name"]) for one in runs[:7]] == [
        ("photograph_reading", AGENT)
    ] * 7
    assert Counter(one["outcome"] for one in runs[:7]) == Counter(
        {"finding_proposed": 6, "needs_person": 1}
    )
    assert {one["subject"][2] for one in runs[:7]} == {ROUND_FROM}
    # After them the ten of round 2, as they were.
    assert [one["kind"] for one in runs[7:17]] == ["photograph_reading"] * 10
    assert ROUND_FROM not in {one["subject"][2] for one in runs[7:17]}
    assert "photograph_reading" not in {one["kind"] for one in runs[17:]}
    queue = client.get(
        "/api/work/queue", {"association_id": copy.ids["associations"][WALKED]}
    )
    assert queue.status_code == 200, queue.content
    (to_decide,) = [
        entry for entry in queue.json()["kinds"] if entry["kind"] == "proposal"
    ]
    # The count is exact, and the reading sends the first twenty, oldest
    # first: the sixteen and the first four of the six.
    assert (to_decide["count"], len(to_decide["items"])) == (16 + 6, 20)
    newest = to_decide["items"][16:]
    assert [item["title"] for item in newest] == [FINDING] * 4
    assert [item["thing"]["rule_kind"] for item in newest] == [
        row.kind for row in proposed[:4]
    ]
    assert {item["thing"]["day"] for item in newest} == {ROUND_FROM}
    assert [item["target"]["photograph_id"] for item in newest] == [
        row.proposal.payload["photograph_id"] for row in proposed[:4]
    ]
    assert {
        (item["target"]["page"], item["target"]["round_id"]) for item in newest
    } == {("inspections", inspections_report["rows"][ROUND_KEY])}
    set_company(company_id)

    # 3. The release after that executes nothing at all: the two loads are
    # replays, the loader asks for no picture, and no photograph is read a
    # second time.
    draws.clear()
    assert gained(load_demo(folder, "--expect-replay", "--expect-entries", "0")) == (
        0,
        0,
        0,
    )
    set_company(company_id)
    assert draws.by(LOADER) == 0 and draws.by(UPKEEP_BUILDER) == 10
    assert table_rows() == as_loaded and reading_rows() == now_read
    assert counted(copy.report(DOCUMENTS_2_REPORT)) == (2, 0, 2, 0, 0)
    assert counted(copy.report(INSPECTIONS_2_REPORT)) == (16, 0, 16, 0, 0)
    assert copy.report(DOCUMENTS_2_REPORT) == {
        **documents_report,
        "commands_executed": 0,
        "commands_replayed": 2,
    }
    assert copy.report(INSPECTIONS_2_REPORT) == {
        **inspections_report,
        "commands_executed": 0,
        "commands_replayed": 16,
    }
    assert verify_both_documents(folder, "--expect-replay").exit_code == 0
    assert verify_both_inspections(folder, "--expect-replay").exit_code == 0

    # 4. What a visitor may have done before a release, as the manager of
    # the association: approved the first proposed finding of the new
    # round, which records it as the manager's and opens a violation, and
    # rejected the second.
    manager = copy.manager
    approved = executed(
        "approve_proposal", {"proposal_id": str(proposed[0].proposal_id)}, manager
    )
    finding = InspectionFinding.objects.get(pk=approved["result"]["finding_id"])
    assert (finding.recorded_by_type, finding.recorded_by_id) == ("staff", manager.id)
    assert finding.kind == proposed[0].kind
    assert str(finding.photograph.round_id) == inspections_report["rows"][ROUND_KEY]
    assert approved["result"]["opened"] is True
    assert Violation.objects.filter(pk=approved["result"]["violation_id"]).exists()
    executed("reject_proposal", {"proposal_id": str(proposed[1].proposal_id)}, manager)
    assert (waiting(FINDING), waiting(CLOSING)) == (
        EARLIER_FINDINGS + 4,
        EARLIER_CLOSINGS,
    )
    as_visited, as_decided = table_rows(), reading_rows()
    entries, counts = entries_by_command(company_id), table_counts()

    # A whole load ends well and executes nothing, and every row, the
    # visitor's among them, is as it was: no photograph is read a second
    # time, nothing is proposed in the place of what the visitor rejected,
    # and no closing is proposed for the violation the finding opened.
    draws.clear()
    assert gained(load_demo(folder, "--expect-replay", "--expect-entries", "0")) == (
        0,
        0,
        0,
    )
    set_company(company_id)
    assert draws.by(LOADER) == 0
    assert table_rows() == as_visited and reading_rows() == as_decided
    assert entries_by_command(company_id) == entries
    assert table_counts() == counts
    assert (waiting(FINDING), waiting(CLOSING)) == (
        EARLIER_FINDINGS + 4,
        EARLIER_CLOSINGS,
    )
    assert len(readings_of_may(copy)) == 10


@pytest.mark.django_db
def test_a_copy_a_visitor_used_before_the_four_steps_first_ran_still_ends_well(
    tmp_path: Path,
    small_demo: None,
    settings: Settings,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """protects=criterion 21, on the two copies of criterion 11, each
    through `load_demo`: the release that first carries the four steps
    ends well where a person started a round of `assoc-001` for the
    round's day, and where a person recorded a document of `assoc-001`
    under the title of its standards; it loads everything that does not
    rest on that line; every release after it ends well, executes no
    command and sends that one call again; and the last line says that
    the count of entries holds the refused call;
    fails_when=on a copy that holds the 72 and a person's round of
    `assoc-001` for 2025-05-12 with a photograph in it, the whole list
    exits other than 0; gains other audit entries than 36, the 28
    matchings, 2 documents, 5 rule lines and the one refused call of the
    round; loads the world's round or a photograph of it; the seed reads
    a photograph, the person's among them, or does not say that the
    round was passed over; the last line does not name 11 lines passed
    over and 1 call refused; or a second or a third load, under
    `--expect-replay` and `--expect-entries 1`, exits other than 0, gains
    anything but that one refused call once more, or does not name the
    lines again; on a copy that holds the 72 and a person's document
    under the standards' title of `assoc-001`, the whole list exits other
    than 0; gains other entries than 55, the 28 matchings, 1 document
    carried out and 1 refused, 3 rule lines, the round, 10 photographs,
    10 readings and 1 finding proposed; records a rule line of a new
    kind for `assoc-001`; the seed reads the ten photographs against
    other rules than the three in force, finds nothing on another number
    than 8, proposes another finding than the one of the lawn, or hands
    another than the covered photograph to a person; the last line does
    not name 3 lines passed over and 1 call refused; or a second or a
    third load gains anything but the document's refused call once more;
    or a load that stops before the four steps, in a folder that still
    holds the reports of such a load, names a line passed over in its
    last line or gains other entries than the 28 matchings;
    no_claim=seed 1 at the small scale, in one process; the person is the
    manager the world assigns the association, the commands are called
    as the page calls them, and the copy takes in a photograph from a
    person, which a hosted copy does not. Each copy is undone before the
    next. What the seed printed is read from what the process wrote out,
    since `load_demo` does not hand a step its own output. A load under
    `--expect-entries 0` fails on such a copy, by the one refused call;
    world/tests/test_load_demo.py shows the flag and the last line with
    stubs.
    """
    folder = tmp_path / "world"
    copy = hosted_copy(folder)
    company_id = copy.company_id
    before = entries_by_command(company_id)
    as_held, as_read = table_rows(), reading_rows()
    settings.PHOTOGRAPH_UPLOADS = True
    manager = copy.manager
    walked = read_folder("the demo's", folder)

    def seed_said() -> list[str]:
        """What the seed of the second file printed since this was last
        asked, among what the process wrote out: its one line for a round
        that was passed over, and the first line of its totals."""
        return [
            line
            for line in capsys.readouterr().out.splitlines()
            if line.startswith(f"{ROUND_KEY}: ") or " photographs: " in line
        ]

    # A. A person started a round of the walked association for the day of
    # the second file's round, and added a photograph to it, before the
    # steps first ran. The release ends well: the standards and their rule
    # lines are loaded, the world's round is refused and passed over with
    # its ten photographs, and the seed reads nothing.
    with rolled_back(company_id):
        home = walked.homes[0]["key"]
        started = executed(
            START,
            {
                "association_id": copy.ids["associations"][WALKED],
                "walked_on": ROUND_FROM,
            },
            manager,
        )
        line = walked.photograph(1, home)
        content = pictures.draw(scene_from(line["scene"]))
        with beside(content):
            added = executed(
                "add_inspection_photograph",
                {
                    "round_id": started["round_id"],
                    "unit_id": copy.ids["units"][home],
                    "sha256": line["sha256"],
                    "byte_count": len(content),
                },
                manager,
            )
        visited = entries_by_command(company_id)
        assert visited - before == Counter({START: 1, "add_inspection_photograph": 1})
        refused = f"{START} rejected_invalid"
        seed_said()

        first = load_demo(folder)
        assert MATCHINGS + 2 + 5 + 1 == 36
        assert gained(first) == (36, 11, 1)
        assert first.output.splitlines()[-5:-1] == step_lines(folder)
        set_company(company_id)
        # The round is the sixth line of its file, after the five rule
        # lines, and its ten photographs the lines after it.
        photographs = [
            line
            for line in read_lines(folder / INSPECTIONS_2)
            if line["type"] == "photograph"
        ]
        assert len(photographs) == 10
        over = [
            passed(6, "round", ROUND_KEY, "round_exists"),
            *(
                passed(7 + at, "photograph", line["key"], "round_exists", ROUND_KEY)
                for at, line in enumerate(photographs)
            ),
        ]
        assert entries_by_command(company_id) - visited == Counter(
            {
                MATCHING: MATCHINGS,
                RECORD: 2,
                "record_inspection_rule": 5,
                refused: 1,
            }
        )
        assert seed_said()[-1:] == [PASSED_OVER]
        report = copy.report(INSPECTIONS_2_REPORT)
        assert counted(report) == (6, 5, 0, 1, 11)
        assert report["passed_over"] == over
        assert counted(copy.report(DOCUMENTS_2_REPORT)) == (2, 2, 0, 0, 0)
        # The person's round stands alone on its day, with its one
        # photograph, which has no reading; the standards and the five
        # rule lines are there.
        (on_the_day,) = copy.round_of_may()
        assert (str(on_the_day.id), on_the_day.started_by_type) == (
            started["round_id"],
            "staff",
        )
        assert [
            str(one.id)
            for one in InspectionPhotograph.objects.filter(round_id=on_the_day.id)
        ] == [added["photograph_id"]]
        assert InspectionPhotograph.objects.count() == 201
        assert reading_rows() == as_read
        assert Document.objects.filter(title__startswith="Standards for").count() == 2
        assert InspectionRule.objects.filter(kind__in=NEW_KINDS).count() == 5
        rows = table_rows()

        # The two releases after it: no command is executed, the round's
        # call is sent again and refused again, and nothing that rests on
        # the round is sent. The load gains that one entry and says so.
        for _ in range(2):
            audits = entries_by_command(company_id)
            later = load_demo(folder, "--expect-replay", "--expect-entries", "1")
            assert gained(later) == (1, 11, 1)
            set_company(company_id)
            assert entries_by_command(company_id) - audits == Counter({refused: 1})
            assert counted(copy.report(DOCUMENTS_2_REPORT)) == (2, 0, 2, 0, 0)
            assert counted(copy.report(INSPECTIONS_2_REPORT)) == (6, 0, 5, 1, 11)
            assert copy.report(INSPECTIONS_2_REPORT)["passed_over"] == over
            assert seed_said()[-1:] == [PASSED_OVER]
            assert table_rows() == rows and reading_rows() == as_read
    assert table_rows() == as_held and reading_rows() == as_read

    # B. A person recorded a document of the walked association under the
    # title of its standards before the steps first ran. The release ends
    # well: that document and the two rule lines that cite it are passed
    # over, the other association's standards with their three rule
    # lines, the round and its ten photographs are loaded, and the seed
    # reads the round against the rules in force, which hold none of the
    # new kinds for `assoc-001`.
    with rolled_back(company_id):
        title = standards_title(copy.world, WALKED)
        recorded = executed(
            RECORD,
            {
                "association_id": copy.ids["associations"][WALKED],
                "kind": "rules",
                "title": title,
                "effective_date": "2025-04-01",
                "sections": [
                    {"number": "1", "heading": "A made-up heading", "body": "By hand."}
                ],
            },
            manager,
        )
        visited = entries_by_command(company_id)
        assert visited - before == Counter({RECORD: 1})
        refused = f"{RECORD} rejected_invalid"
        standards = f"{WALKED}:upkeep"
        resting = [
            passed(1, "rule", f"{WALKED}:rule:weeds", "title_taken", standards),
            passed(2, "rule", f"{WALKED}:rule:mailbox", "title_taken", standards),
        ]
        seed_said()

        first = load_demo(folder)
        assert MATCHINGS + 1 + 1 + 3 + 1 + 10 + 10 + 1 == 55
        assert gained(first) == (55, 3, 1)
        assert first.output.splitlines()[-5:-1] == step_lines(folder)
        set_company(company_id)
        assert entries_by_command(company_id) - visited == Counter(
            {
                MATCHING: MATCHINGS,
                RECORD: 1,
                refused: 1,
                "record_inspection_rule": 3,
                START: 1,
                "add_inspection_photograph": 10,
                "log_photograph_reading": 10,
                "record_inspection_finding proposed": 1,
            }
        )
        documents_report = copy.report(DOCUMENTS_2_REPORT)
        assert counted(documents_report) == (2, 1, 0, 1, 1)
        assert documents_report["passed_over"] == [
            passed(1, "document", f"{WALKED}:upkeep", "title_taken")
        ]
        report = copy.report(INSPECTIONS_2_REPORT)
        assert counted(report) == (14, 14, 0, 0, 2)
        assert report["passed_over"] == resting
        # The person's document stands alone under the title, and the
        # walked association has no rule line of a new kind.
        (under_the_title,) = Document.objects.filter(title=title)
        assert str(under_the_title.id) == recorded["document_id"]
        assert not InspectionRule.objects.filter(
            association_id=copy.ids["associations"][WALKED], kind__in=NEW_KINDS
        ).exists()
        assert InspectionRule.objects.filter(kind__in=NEW_KINDS).count() == 3
        # The round is loaded and read against the three rules in force:
        # 10 readings, 8 with nothing found, the weeds and the mailboxes
        # among them, 1 with a finding proposed, of the lawn, and the
        # covered one for a person.
        assert seed_said()[-1:] == [
            (
                "10 photographs: 8 with nothing found, 1 with 1 findings proposed, "
                "1 need a person, 0 left with no reading, 0 passed over"
            )
        ]
        read = readings_of_may(copy)
        assert Counter(one.outcome for one in read) == Counter(
            {"nothing_found": 8, "proposed": 1, "needs_person": 1}
        )
        assert {one.rules_sent for one in read} == {3}
        assert [row.kind for row in findings_of_may(copy)] == [LAWN]
        assert reading_counts() == {
            "photograph_reading": EARLIER_READINGS + 10,
            "photograph_reading_rule": EARLIER_READINGS * 3 + 10 * 3,
            "photograph_reading_proposal": EARLIER_FINDINGS + 1,
            "violation_closing_proposal": EARLIER_CLOSINGS,
            "photograph_look": 0,
        }
        rows, now_read = table_rows(), reading_rows()

        # The two releases after it: the document's call is sent again
        # and refused again, which is the one entry the load gains, and
        # no photograph is read a second time.
        for _ in range(2):
            audits = entries_by_command(company_id)
            later = load_demo(folder, "--expect-replay", "--expect-entries", "1")
            assert gained(later) == (1, 3, 1)
            set_company(company_id)
            assert entries_by_command(company_id) - audits == Counter({refused: 1})
            assert counted(copy.report(DOCUMENTS_2_REPORT)) == (2, 0, 1, 1, 1)
            assert counted(copy.report(INSPECTIONS_2_REPORT)) == (14, 0, 14, 0, 2)
            assert copy.report(INSPECTIONS_2_REPORT)["passed_over"] == resting
            assert seed_said()[-1:] == [
                (
                    "0 photographs: 0 with nothing found, 0 with 0 findings "
                    "proposed, 0 need a person, 0 left with no reading, 0 passed "
                    "over"
                )
            ]
            assert table_rows() == rows and reading_rows() == now_read
    assert table_rows() == as_held and reading_rows() == as_read

    # The folder still holds the two reports of the last load, which name
    # lines passed over. A load that stops before the four steps reads
    # neither: its last line is the line it was, and it gains the
    # matchings alone, as a second load of the 72 did before this piece.
    assert copy.report(DOCUMENTS_2_REPORT)["lines_passed_over"] == 1
    assert copy.report(INSPECTIONS_2_REPORT)["lines_passed_over"] == 2
    earlier = load_demo(folder, "--steps", str(BEFORE), "--expect-replay")
    assert earlier.exit_code == 0, earlier.output
    assert earlier.output.splitlines()[-1] == (
        f"load_demo: the first {BEFORE} of {ALL} steps ran; the company gained "
        f"{MATCHINGS} audit entries"
    )
