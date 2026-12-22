"""The demo's 76th step, the Inspection agent's reading of the round of the
world's second file, with real commands, on the world of seed 1 at the
small scale (criterion 20 and "What `make check` and the demo run" of
docs/specs/m4-7-3-three-more-kinds.md; hosting rule 4 and inspection rules
18, 22 and 23 of CLAUDE.md).

`manage.py seed_photograph_readings --dir D --association assoc-001 --file
inspections-2.jsonl` reads the round the load of the second file recorded,
of the homes of `assoc-001` after its first hundred, with a stand-in for
the model that is handed the scenes of that file's pictures, and then has
code propose closings. A release runs it on a database that visitors have
used, and it must then end well, read no photograph a second time and
never read a round a person started, though that round stand on the same
day. Without `--file` the command is the demo's 69th step as it was.

Nothing is stubbed but the choice of the model in the one test that reads
what the stand-in is handed and asked: there the stand-in the command
builds stands behind a recorder. The one thing that differs from a host
is the scale: `DEMO_STEPS` of the demo's command is put in place with
`--scale small` in its first step, as
server/agents/tests/test_photograph_readings_demo.py does. On the small
world `assoc-001` has ten homes after its first hundred, and the
association keeps the walls itself, so that five rule lines are in force
for it and no mildew is drawn; the full world's fifty photographs and six
rule lines are scripts/check_more_kinds.sh's and scripts/check_prod.sh's.

What a count is held to is read from the world's own files, by
world/tests/inspecting.py and world/tests/upkeeping.py, and from
`right_reading` of the world, and not from the tables of the module that
wrote the second file.

One loaded demo serves several copies: what a visitor does and the runs
after it are inside a savepoint that is rolled back. Every test here is
rolled back.
"""

import dataclasses
import datetime
import re
from collections import Counter
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from django.db import connection
from pytest_django.fixtures import Settings

from actions.actor import Actor
from actions.models import Agent, Proposal
from agents.inspection_model import (
    InspectionModel,
    InspectionRequest,
    PhotographReply,
    build_inspection_model,
)
from agents.management.commands import seed_photograph_readings as seed_command
from agents.tests.close_world import rolled_back
from audit.models import AuditEntry
from conftest import PASSWORD, executed, staff_actor
from inspections.bytes_beside import beside
from inspections.models import (
    InspectionFinding,
    InspectionPhotograph,
    InspectionRound,
    PhotographReading,
    PhotographReadingProposal,
    PhotographReadingRule,
    ViolationClosing,
    ViolationClosingProposal,
)
from tenancy.context import set_company
from world import demo, pictures
from world.inspection_cases import RightReading, right_reading
from world.management.commands import load_demo as command
from world.sightings import InForce
from world.tests.inspecting import (
    LAWN,
    TRASH,
    VEHICLES,
    WALKED,
    left,
    read_folder,
    scene_from,
    table_rows,
)
from world.tests.loading import Json, Ran, read_id_map, read_json, read_world, run
from world.tests.upkeeping import (
    INSPECTIONS_2_REPORT,
    MAILBOX,
    ROUND_FROM,
    ROUND_KEY,
    WEEDS,
    Upkept,
    build_upkeep,
    load_round,
    load_standards,
    read_upkept,
)

# The steps a hosted copy had run before this piece, the last of them the
# one of the second budget (docs/specs/m3-4-where-the-assessments-go.md),
# the steps with the three of this piece that write and load the second
# files, and the list's length with the fourth, which is the seed's.
# Written out here, not taken from the code.
EARLIER = 72
LOADED = 75
ALL = 79
SEED = "seed_photograph_readings"
# The second file of inspections, which `--file` names, and no other.
SECOND_FILE = "inspections-2.jsonl"
# What the step leaves on a copy that holds the first 75 steps, an audit
# entry for each of its 16 calls: 10 readings are recorded and 6 findings
# are proposed, which are calls that were not carried out and stand under
# their command and their outcome. The agent is there, made by the 69th
# step, and no closing is proposed.
BY_COMMAND = {
    "log_photograph_reading": 10,
    "record_inspection_finding proposed": 6,
}
SEEDED = 10 + 6
# What the 69th step left of its own, which this step leaves as it is: 98
# readings of round 2, 7 proposals of a finding and 6 to close.
EARLIER_READINGS = 98
EARLIER_FINDINGS = 7
EARLIER_CLOSINGS = 6
# The rule lines in force for `assoc-001` on the small world, in the order
# of the kinds: the three of the first file, and of the second the one for
# weeds and the one for the mailbox. The association keeps the walls, so
# it has no rule on mildew.
IN_FORCE = (LAWN, TRASH, VEHICLES, WEEDS, MAILBOX)
FINDING = "record_inspection_finding"
CLOSING = "close_violation"
AGENT = "Inspection agent"
# The model's id and the name of its fixed text, of a reading the stand-in
# made, and the version of the fixed text a request of the runner is built
# with: the one in use, which names the six kinds.
STAND_IN = "stand-in"
FIXED_TEXT = "v3"
# Why the covered photograph went to a person, as its reading keeps it:
# the stand-in's own words.
COVERED = "The yard and the driveway cannot be seen."
# The five tables of what the agent read and of a person's look.
READING_TABLES = (
    "photograph_reading",
    "photograph_reading_rule",
    "photograph_reading_proposal",
    "violation_closing_proposal",
    "photograph_look",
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
    """Run `load_demo` on `folder`, as `manage.py` does."""
    return run("load_demo", folder, *flags)


@dataclasses.dataclass(frozen=True)
class Copy:
    """A copy that holds the first steps of the demo, with the ids its
    loads gave their rows. The company is set."""

    folder: Path
    world: Json
    ids: Json
    company_id: UUID

    @property
    def upkept(self) -> Upkept:
        """The world's files with the second files, read back from the
        folder once `build_upkeep` has written them."""
        return read_upkept("the demo's", self.folder, {})

    @property
    def made(self) -> Json:
        """The report of the load of the second file: the id of every row
        its lines made, and the lines it passed over."""
        found: Json = read_json(self.folder / INSPECTIONS_2_REPORT)
        return found

    @property
    def first_made(self) -> Json:
        """The 68th step's report: the id of every row the first file's
        lines made."""
        found: Json = read_json(self.folder / "inspections-report.json")
        return found

    def home_of(self, upkept: Upkept) -> dict[str, str]:
        """A home of the round's by its id."""
        return {self.ids["units"][unit["key"]]: unit["key"] for unit in upkept.homes}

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


def hosted_copy(folder: Path, steps: int) -> Copy:
    """A copy that holds the first `steps` steps of the demo and nothing
    more, with the company set."""
    ran = load_demo(folder, "--steps", str(steps))
    assert ran.exit_code == 0, ran.output
    assert ran.output.splitlines()[-1].startswith(
        f"load_demo: the first {steps} of {ALL} steps ran; "
    )
    world, ids = read_world(folder), read_id_map(folder)
    assert (world["seed"], world["scale"]) == (1, "small")
    company_id = UUID(ids["company"])
    set_company(company_id)
    return Copy(folder=folder, world=world, ids=ids, company_id=company_id)


def seed(copy: Copy, *flags: str) -> Ran:
    """The command by itself, as `load_demo` calls it, with the flags
    given after the association. The company is set again afterwards."""
    ran = run(SEED, copy.folder, "--association", WALKED, *flags)
    set_company(copy.company_id)
    return ran


def seed_of_the_second(copy: Copy) -> list[str]:
    """The 76th step by itself: what it printed. It must end well."""
    ran = seed(copy, "--file", SECOND_FILE)
    assert ran.exit_code == 0, ran.output
    return ran.output.splitlines()


def totals(
    photographs: int,
    nothing: int,
    with_findings: int,
    findings: int,
    handed: int,
    open_violations: int,
    closings: int,
) -> list[str]:
    """The two lines of the command's totals, written out: none is left
    with no reading and none is passed over."""
    return [
        (
            f"{photographs} photographs: {nothing} with nothing found, "
            f"{with_findings} with {findings} findings proposed, {handed} need a "
            "person, 0 left with no reading, 0 passed over"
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


def own_number(upkept: Upkept, unit: str) -> str:
    """The digits a home's street begins with, as written: its number."""
    found = re.match(r"[0-9]+", upkept.first.unit(unit)["street"])
    assert found is not None, unit
    return found.group()


def right_by_home(upkept: Upkept, rules: dict[str, InForce]) -> dict[str, RightReading]:
    """What the world calls right for each picture of the round, by the
    home's key, under the rules given: `right_reading` of the world, handed
    the scene the file's line holds, the day the round was walked and the
    home's own number."""
    found = {}
    for line in upkept.of("photograph"):
        right = right_reading(
            scene_from(line["scene"]),
            rules,
            upkept.day,
            own_number(upkept, line["unit"]),
        )
        assert right is not None, line["key"]
        found[line["unit"]] = right
    return found


def readings_of_the_round(
    copy: Copy, upkept: Upkept, rules_sent: int
) -> dict[str, tuple[str, str, str | None, str | None]]:
    """What the agent made of each photograph of the second file's round,
    by the home's key: the outcome, how it got there, the reason and the
    digits read. Every such reading is by the stand-in and counts the rule
    lines in force, and every other reading of the company is of round 2,
    as the 69th step left it."""
    home_of = copy.home_of(upkept)
    round_id = copy.made["rows"][ROUND_KEY]
    earlier_round = copy.first_made["rows"][f"{WALKED}:round:2"]
    found = {}
    elsewhere = 0
    for one in PhotographReading.objects.select_related("photograph"):
        if str(one.photograph.round_id) != round_id:
            assert str(one.photograph.round_id) == earlier_round
            elsewhere += 1
            continue
        assert (one.model, one.prompt_version, one.rules_sent) == (
            STAND_IN,
            STAND_IN,
            rules_sent,
        )
        home = home_of[str(one.photograph.unit_id)]
        assert home not in found
        found[home] = (one.outcome, one.disposition, one.reason, one.number_seen)
    assert elsewhere == EARLIER_READINGS
    return found


def findings_of_the_round(copy: Copy, upkept: Upkept) -> dict[str, list[str]]:
    """The kinds of the findings the agent proposed on the photographs of
    the second file's round, by the home's key, in the order they were
    proposed: each proposal names the home's photograph of that round and
    its kind, holds one sentence of what is seen, is the agent's and
    waits."""
    home_of = copy.home_of(upkept)
    round_id = copy.made["rows"][ROUND_KEY]
    agent = Agent.objects.get(name=AGENT)
    found: dict[str, list[str]] = {}
    for row in PhotographReadingProposal.objects.select_related(
        "reading__photograph", "proposal"
    ).order_by("id"):
        if str(row.reading.photograph.round_id) != round_id:
            continue
        home = home_of[str(row.reading.photograph.unit_id)]
        proposal = row.proposal
        assert proposal.command_name == FINDING
        photograph_id = copy.made["rows"][f"{ROUND_KEY}:{home}"]
        assert proposal.payload["photograph_id"] == photograph_id
        assert proposal.payload["kind"] == row.kind
        assert proposal.payload["observation"].strip()
        assert (proposal.status, proposal.proposed_by_agent_id) == ("pending", agent.id)
        found.setdefault(home, []).append(row.kind)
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


class Recorder:
    """Stands in the place of the command's choice of a model: the
    stand-in is built as the command builds it, and what it was handed as
    the pictures it knows, and every request it is asked, are kept. It
    answers as the stand-in answers."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.known: list[dict[str, pictures.Scene]] = []
        self.requests: list[InspectionRequest] = []
        real = build_inspection_model
        recorder = self

        class Recording:
            model_id = STAND_IN

            def __init__(self, inner: InspectionModel) -> None:
                self.inner = inner

            def answer(self, request: InspectionRequest) -> PhotographReply:
                recorder.requests.append(request)
                return self.inner.answer(request)

        def build(model_id: str, guard: None, *, known: Any = None) -> InspectionModel:
            assert (model_id, guard) == (STAND_IN, None)
            recorder.known.append(dict(known))
            return Recording(real(model_id, guard, known=known))

        monkeypatch.setattr(seed_command, "build_inspection_model", build)

    def clear(self) -> None:
        self.known.clear()
        self.requests.clear()


def pictures_of(lines: list[Json]) -> set[str]:
    """The SHA-256 of every picture some lines of a file of inspections
    name."""
    return {line["sha256"] for line in lines if line["type"] == "photograph"}


def a_persons_round_with_a_picture(copy: Copy, walked_on: str) -> tuple[str, str]:
    """As the manager, on a copy that takes in a photograph from a person:
    start a round of the walked association for a day and add to it the
    picture of round 1 of the first of its homes, which the company holds.
    The ids of the round and the photograph."""
    manager = copy.manager
    walked = read_folder("the demo's", copy.folder)
    home = walked.homes[0]["key"]
    started = executed(
        "start_inspection_round",
        {"association_id": copy.ids["associations"][WALKED], "walked_on": walked_on},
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
    return started["round_id"], added["photograph_id"]


def load_the_second_files(copy: Copy) -> None:
    """The demo's 73rd, 74th and 75th steps by themselves: the second
    files written beside the world and loaded. Each must end well. The
    company is set again afterwards."""
    for step in (build_upkeep, load_standards, load_round):
        ran = step(copy.folder)
        assert ran.exit_code == 0, ran.output
    set_company(copy.company_id)


def test_the_seed_takes_the_second_files_name_and_no_other(tmp_path: Path) -> None:
    """protects="What `make check` and the demo run": `--file` names the
    world's second file of inspections and nothing else, so that the seed
    is never run on a file nobody loaded;
    fails_when=the seed given `--file` with another name, the first file's
    among them, exits 0, reads a file of the folder before it refuses, or
    refuses in other words than `load_inspections` refuses its `--file`
    with;
    no_claim=the folder is empty, so a command that read anything would
    say that a file is missing; no database is asked.
    """
    for name in ("inspections.jsonl", "inspections-3.jsonl", ""):
        refused = run(SEED, tmp_path, "--association", WALKED, "--file", name)
        assert refused.exit_code == 1
        assert refused.output == (
            f"--file takes the name inspections-2.jsonl and no other: {name!r} "
            "was given"
        )
        # The loader's own words for its own option.
        loader = run("load_inspections", tmp_path, "--file", name)
        assert (loader.exit_code, loader.output) == (1, refused.output)
    assert SECOND_FILE == "inspections-2.jsonl"
    assert list(tmp_path.iterdir()) == []


@pytest.mark.django_db
def test_the_seed_reads_the_round_of_the_second_file_and_proposes_six_findings(
    tmp_path: Path, small_demo: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=criterion 20 and inspection rules 18, 22 and 23: on a copy
    that holds the earlier steps and the second files, the seed with
    `--file` has the agent read the ten photographs of the round the load
    recorded, against the five rule lines in force, and propose a finding
    of each kind a picture shows, with nothing carried out and no closing
    proposed; run again it executes nothing; and without `--file` it is
    the 69th step as it was, and reads nothing of the second file;
    fails_when=on a copy that holds the first 75 steps the seed without
    `--file` executes anything, is handed other pictures than the first
    file's or reads a photograph of the second file's round; the seed
    with `--file` exits other than 0; leaves other audit entries than 16,
    10 `log_photograph_reading` and 6 `record_inspection_finding` that
    end `proposed`; reads another photograph than the ten of the round
    the load recorded; is handed other pictures than the ten the second
    file names; builds a request under another fixed text than the one in
    use, with other rules than the five in force in the order of the
    kinds, or for another day than the round's; records a reading that is
    not the stand-in's or counts other than five rules, or holds it
    against another rule line than the five the two loads recorded;
    finds nothing on another number of photographs than 3, proposes on
    another number than 6 or hands another than the one covered
    photograph to a person; proposes a finding of another kind than
    `right_reading` names for the photograph's scene, so other than 2 of
    weeds, 3 of the mailbox and 1 of the lawn, or a finding of the lawn
    on a picture of weeds, whose `may_also` holds the lawn; proposes a
    closing, records a finding, a violation or a closing, or changes a
    row of the ten tables or a reading of round 2; or a second run exits
    other than 0, executes anything or reads a photograph a second time;
    no_claim=seed 1 at the small scale, in one process: ten photographs
    and five rules where the full world has fifty and six, and no
    mildew. The stand-in is no model. Which home shows what is the
    file's, held by world/tests/test_upkeep.py: here each reading and
    each proposal is held to its own photograph's scene. That the 69th
    step makes the calls it made on a copy that holds the first 68 steps
    is `test_the_next_release_gains_the_readings_and_a_later_one_gains_
    nothing` of agents/tests/test_photograph_readings_demo.py, whose
    counts this piece did not move.
    """
    copy = hosted_copy(tmp_path / "world", LOADED)
    company_id = copy.company_id
    upkept = copy.upkept
    homes = [unit["key"] for unit in upkept.homes]
    assert len(homes) == 10 and len(upkept.of("photograph")) == 10
    round_id = copy.made["rows"][ROUND_KEY]
    assert ROUND_KEY == "assoc-001:round:3"
    assert upkept.day == datetime.date.fromisoformat(ROUND_FROM)

    # What the copy holds: the readings and the proposals of the 69th
    # step, of round 2, and none of the second file's round.
    assert reading_counts() == {
        "photograph_reading": EARLIER_READINGS,
        "photograph_reading_rule": EARLIER_READINGS * 3,
        "photograph_reading_proposal": EARLIER_FINDINGS,
        "violation_closing_proposal": EARLIER_CLOSINGS,
        "photograph_look": 0,
    }
    assert (waiting(FINDING), waiting(CLOSING)) == (EARLIER_FINDINGS, EARLIER_CLOSINGS)
    before = entries_by_command(company_id)
    as_loaded, as_read = table_rows(), reading_rows()
    recorder = Recorder(monkeypatch)

    # Without `--file` the command is the 69th step: it is handed the
    # first file's pictures, finds round 2 read and executes nothing.
    # Twelve violations are not closed, and none gains a closing.
    ran = seed(copy)
    assert ran.exit_code == 0, ran.output
    assert ran.output.splitlines() == totals(0, 0, 0, 0, 0, 12, 0)
    assert recorder.known == [
        {
            line["sha256"]: scene_from(line["scene"])
            for line in upkept.first.of("photograph")
        }
    ]
    assert len(recorder.known[0]) == len(pictures_of(upkept.first.lines))
    assert not pictures_of(upkept.first.lines) & pictures_of(upkept.lines)
    assert recorder.requests == []
    assert entries_by_command(company_id) == before
    assert reading_rows() == as_read and table_rows() == as_loaded
    recorder.clear()

    # With `--file`: the ten photographs of the round the load recorded,
    # each read once, 16 calls.
    said = seed_of_the_second(copy)
    assert said[-2:] == totals(10, 3, 6, 6, 1, 12, 0)
    assert len(said) == 10 + 2
    gained = entries_by_command(company_id) - before
    assert gained == Counter(BY_COMMAND)
    assert sum(gained.values()) == SEEDED == 16

    # The stand-in was handed the scenes of the second file's pictures and
    # no other, and was asked once for each photograph of the round, under
    # the fixed text in use, with the five rules in force in the order of
    # the kinds, the round's day and that photograph's picture.
    assert recorder.known == [
        {line["sha256"]: scene_from(line["scene"]) for line in upkept.of("photograph")}
    ]
    assert len(recorder.known[0]) == 10
    assert len(recorder.requests) == 10
    for request in recorder.requests:
        assert request.prompt.version == FIXED_TEXT
        assert [rule.kind for rule in request.rules] == list(IN_FORCE)
        assert request.walked_on == upkept.day
    assert sorted(request.picture.sha256 for request in recorder.requests) == sorted(
        pictures_of(upkept.lines)
    )

    # Ten readings, of the ten homes of the round, each by the stand-in
    # and each counting five rules: what each came to is what the world
    # calls right for the home's own picture.
    rules = upkept.in_force()
    assert tuple(rules) == IN_FORCE
    right = right_by_home(upkept, rules)
    read = readings_of_the_round(copy, upkept, rules_sent=5)
    assert sorted(read) == sorted(homes)
    proposed = findings_of_the_round(copy, upkept)
    handed = [home for home in homes if right[home].outcome == "needs_person"]
    finds = [home for home in homes if right[home].kinds]
    clean = [home for home in homes if home not in handed and home not in finds]
    assert (len(clean), len(finds), len(handed)) == (3, 6, 1)
    for home in homes:
        scene = upkept.photograph(home)["scene"]
        if home in handed:
            # The covered picture, which the stand-in declines.
            assert scene["covered"] is True
            assert read[home] == ("needs_person", "declined", COVERED, scene["number"])
            assert home not in proposed
        elif home in finds:
            assert read[home] == ("proposed", "read_findings", None, scene["number"])
            # A finding of each kind the world names for the scene, in
            # the order of the kinds, and of no other.
            assert proposed[home] == list(right[home].kinds)
        else:
            assert read[home] == (
                "nothing_found",
                "read_nothing",
                None,
                scene["number"],
            )
            assert home not in proposed
    assert sorted(proposed) == sorted(finds)
    assert Counter(kind for kinds in proposed.values() for kind in kinds) == Counter(
        {WEEDS: 2, MAILBOX: 3, LAWN: 1}
    )
    # A picture of weeds beside a kept lawn: the world's texts do not say
    # whether the lawn's rule is broken too, so the lawn is `may_also`
    # there and nowhere else, and the stand-in names weeds alone.
    with_weeds = [home for home in homes if WEEDS in right[home].kinds]
    assert len(with_weeds) == 2
    for home in homes:
        assert right[home].may_also == ((LAWN,) if home in with_weeds else ())
    for home in with_weeds:
        assert proposed[home] == [WEEDS]

    # Each reading was held against the five rule lines in force, the
    # three the first file's load recorded and the two of the second.
    lines_in_force = {
        kind: (copy.made if kind in (WEEDS, MAILBOX) else copy.first_made)["rows"][
            f"{WALKED}:rule:{kind}"
        ]
        for kind in IN_FORCE
    }
    held: dict[UUID, dict[str, str]] = {}
    for row in PhotographReadingRule.objects.filter(
        reading__photograph__round_id=UUID(round_id)
    ):
        held.setdefault(row.reading_id, {})[row.kind] = str(row.rule_id)
    assert len(held) == 10
    assert all(one == lines_in_force for one in held.values())

    # No closing is proposed, nothing is carried out for the agent, and
    # what the 69th step read and every row of the ten tables are as they
    # were.
    assert reading_counts() == {
        "photograph_reading": EARLIER_READINGS + 10,
        "photograph_reading_rule": EARLIER_READINGS * 3 + 10 * 5,
        "photograph_reading_proposal": EARLIER_FINDINGS + 6,
        "violation_closing_proposal": EARLIER_CLOSINGS,
        "photograph_look": 0,
    }
    assert (waiting(FINDING), waiting(CLOSING)) == (
        EARLIER_FINDINGS + 6,
        EARLIER_CLOSINGS,
    )
    assert of_the_agent() == {(FINDING, "proposed"), (CLOSING, "proposed")}
    assert table_rows() == as_loaded
    now_read = reading_rows()
    for table in READING_TABLES:
        assert now_read[table][: len(as_read[table])] == as_read[table], table
    assert not InspectionFinding.objects.filter(
        photograph__round_id=UUID(round_id)
    ).exists()

    # Run again, with `--file` and without: nothing is executed, and no
    # photograph is read a second time.
    entries = entries_by_command(company_id)
    recorder.clear()
    assert seed_of_the_second(copy) == totals(0, 0, 0, 0, 0, 12, 0)
    ran = seed(copy)
    assert ran.exit_code == 0, ran.output
    assert ran.output.splitlines() == totals(0, 0, 0, 0, 0, 12, 0)
    assert recorder.requests == []
    assert entries_by_command(company_id) == entries
    assert reading_rows() == now_read and table_rows() == as_loaded


@pytest.mark.django_db
def test_the_seed_on_a_copy_a_person_has_used_reads_no_round_of_a_persons(
    tmp_path: Path, small_demo: None, settings: Settings
) -> None:
    """protects=criterion 20, hosting rule 4 and inspection rule 23: the
    seed with `--file` reads the round the load recorded and no other, so
    that a release ends well, and reads nothing, where a person started a
    round of `assoc-001` for the round's day before the second files were
    first loaded; it does not run on a load that was not made; and where a
    person has decided proposals of the 69th step it adds its 16 entries
    and proposes no closing;
    fails_when=on a copy that holds the first 72 steps and a person's
    round of `assoc-001` for 2025-05-12 with a photograph in it, once the
    second files are loaded, the seed with `--file` exits other than 0,
    prints anything but its one line, which names the round's key and the
    refusal, leaves an audit entry, a reading or a proposal, or reads the
    person's photograph, the first time or the second; with the load's
    report gone it exits 0 or reads anything; on a copy where the second
    files are loaded and a manager has approved one proposed closing of
    the 69th step, rejected another and approved one proposed finding on
    a new condition, it leaves other entries than its 16, proposes a
    closing, or finds other than 3 photographs with nothing, 6 with a
    finding and 1 for a person; or a second run there executes anything;
    no_claim=seed 1 at the small scale, in one process; the person is the
    manager the world assigns the association, the commands are called as
    the page calls them, not through a browser, and the copy takes in a
    photograph from a person, which a hosted copy does not. The three
    steps before the seed are run by themselves and not through
    `load_demo`: world/tests/test_more_kinds_demo.py runs the list. What
    the loads do on such a copy is world/tests/test_upkeep_copies.py's.
    """
    copy = hosted_copy(tmp_path / "world", EARLIER)
    company_id = copy.company_id
    assert not (copy.folder / SECOND_FILE).exists()
    assert not (copy.folder / INSPECTIONS_2_REPORT).exists()
    as_held = reading_rows()
    assert reading_counts()["photograph_reading"] == EARLIER_READINGS
    settings.PHOTOGRAPH_UPLOADS = True

    # A person started a round for the day of the second file's round and
    # added a photograph to it, before the second files were first loaded.
    # The load passes the world's round over with its ten photographs, and
    # the seed finds no id for the round's key in the load's report: it
    # reads nothing, says so in one line and ends well, every time.
    with rolled_back(company_id):
        persons_round, persons_photograph = a_persons_round_with_a_picture(
            copy, ROUND_FROM
        )
        load_the_second_files(copy)
        made = copy.made
        assert ROUND_KEY not in made["rows"]
        assert (made["commands_refused"], made["lines_passed_over"]) == (1, 11)
        (on_the_day,) = InspectionRound.objects.filter(
            association_id=copy.ids["associations"][WALKED], walked_on=ROUND_FROM
        )
        assert (str(on_the_day.id), on_the_day.started_by_type) == (
            persons_round,
            "staff",
        )
        entries, rows = entries_by_command(company_id), table_rows()
        for _ in range(2):
            assert seed_of_the_second(copy) == [
                (
                    f"{ROUND_KEY}: the load of {SECOND_FILE} passed this round "
                    f"over (round_exists), since another round of {WALKED} holds "
                    "its day: no photograph is read and nothing is proposed"
                )
            ]
            assert entries_by_command(company_id) == entries
            assert reading_rows() == as_held and table_rows() == rows
        assert not PhotographReading.objects.filter(
            photograph_id=UUID(persons_photograph)
        ).exists()
        assert (
            InspectionPhotograph.objects.filter(round_id=UUID(persons_round)).count()
            == 1
        )

        # Without the load's report the seed does not run: the load that
        # says which round to read was not made.
        (copy.folder / INSPECTIONS_2_REPORT).unlink()
        ran = seed(copy, "--file", SECOND_FILE)
        assert ran.exit_code == 1
        assert ran.output == (
            f"{copy.folder / INSPECTIONS_2_REPORT} is missing; run "
            f"load_inspections --file {SECOND_FILE} first"
        )
        assert entries_by_command(company_id) == entries
        assert reading_rows() == as_held and table_rows() == rows
    assert reading_rows() == as_held

    # What a person may have decided of the 69th step's proposals before
    # the release that first carries the step: approved the first proposed
    # closing and rejected the second, and approved the first proposed
    # finding on a new condition, which opens a violation whose last
    # sighting is of round 2. The seed adds its 16 entries and proposes no
    # closing: no home of a violation has a photograph in the round.
    with rolled_back(company_id):
        manager = copy.manager
        after = left(read_folder("the demo's", copy.folder))
        closings = sorted(
            ViolationClosingProposal.objects.select_related("proposal"),
            key=lambda row: str(row.id),
        )
        assert len(closings) == EARLIER_CLOSINGS
        closed = executed(
            "approve_proposal", {"proposal_id": str(closings[0].proposal_id)}, manager
        )
        closing = ViolationClosing.objects.get(pk=closed["result"]["closing_id"])
        assert closing.violation_id == closings[0].violation_id
        executed(
            "reject_proposal", {"proposal_id": str(closings[1].proposal_id)}, manager
        )
        new_home, new_kind = after.new[0]
        new_photograph = copy.first_made["rows"][f"{WALKED}:round:2:{new_home}"]
        (finding_proposal,) = Proposal.objects.filter(
            command_name=FINDING,
            status="pending",
            payload__photograph_id=new_photograph,
            payload__kind=new_kind,
        )
        approved = executed(
            "approve_proposal", {"proposal_id": str(finding_proposal.id)}, manager
        )
        assert approved["result"]["opened"] is True
        assert (waiting(FINDING), waiting(CLOSING)) == (
            EARLIER_FINDINGS - 1,
            EARLIER_CLOSINGS - 2,
        )
        load_the_second_files(copy)
        before, rows = entries_by_command(company_id), table_rows()
        # Fourteen violations and the one the finding opened, three of
        # them closed: twelve are not, and none gains a closing.
        said = seed_of_the_second(copy)
        assert said[-2:] == totals(10, 3, 6, 6, 1, 12, 0)
        assert entries_by_command(company_id) - before == Counter(BY_COMMAND)
        assert ViolationClosingProposal.objects.count() == EARLIER_CLOSINGS
        assert (waiting(FINDING), waiting(CLOSING)) == (
            EARLIER_FINDINGS - 1 + 6,
            EARLIER_CLOSINGS - 2,
        )
        assert table_rows() == rows
        entries, now_read = entries_by_command(company_id), reading_rows()
        assert seed_of_the_second(copy) == totals(0, 0, 0, 0, 0, 12, 0)
        assert entries_by_command(company_id) == entries
        assert reading_rows() == now_read and table_rows() == rows
    assert reading_rows() == as_held
