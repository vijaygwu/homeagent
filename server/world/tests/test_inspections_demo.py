"""The demo's two steps of the inspections, with real commands, on the
world of seed 1 at the small scale (criterion 20 and "What `make check`
and the demo run" of docs/specs/m4-7-1-inspections.md; hosting rule 4 of
CLAUDE.md).

A hosted copy holds what the first 66 steps loaded. Its next release runs
the whole list on that database: the 66 are found there, and the two steps
of the inspections execute: the file is written beside the world and each
of its lines is recorded as the system actor, a picture drawn for each
photograph as its command is carried out. Every release after that runs
the two again, on a database that visitors have used, and they must then
end well, execute nothing and draw nothing: a release that fails is a
deploy that fails.

Nothing is stubbed but the counting of the pictures drawn. The one thing
that differs from a host is the scale: `DEMO_STEPS` of the command's
module is put in place with `--scale small` in its first step, as
server/agents/tests/test_close_demo.py does. scripts/check_prod.sh, which
names this file, runs the full world in the image a host runs.

Every test here is rolled back.
"""

import dataclasses
import re
from collections import Counter
from pathlib import Path
from uuid import UUID

import pytest
from django.core.management import get_commands

from actions.models import Agent
from actions.tests.world import table_counts
from audit.models import AuditEntry
from conftest import PASSWORD, ApiClient, executed, staff_actor
from inspections.models import (
    InspectionFinding,
    InspectionRule,
    Violation,
    ViolationClosing,
    ViolationNotice,
)
from tenancy.context import set_company
from world import demo, pictures
from world.documents import REPORT_FILE as DOCUMENTS_REPORT_FILE
from world.inspections import INSPECTIONS_FILE, REPORT_FILE
from world.management.commands import load_demo as command
from world.tests.inspecting import (
    BUILDER,
    COMMANDS,
    LAWN,
    LOADER,
    NO_ROWS,
    SMALL_ROWS,
    WALKED,
    Draws,
    left,
    read_folder,
    row_counts,
    table_rows,
    written,
)
from world.tests.loading import Ran, read_id_map, read_json, read_world, run
from world.tests.test_load_demo import expected_steps

# The steps a hosted copy had run before this piece, the last of them the
# second of who checked and what was sent
# (docs/specs/r1-who-checked-and-what-was-sent.md), and the list's length
# with this piece's two and, after them, the one step of the agent that
# reads the photographs (docs/specs/m4-7-2-photograph-reading.md) and,
# after it, the two of the owners' emails
# (docs/specs/m4-2-1-owner-emails.md), the one of the second budget
# (docs/specs/m3-4-where-the-assessments-go.md) and the four of three
# more kinds (docs/specs/m4-7-3-three-more-kinds.md). Written out here,
# not taken from the code.
BEFORE = 66
ALL = 80
# What a load of the first two tests here is handed so that it stops at
# the list's 76th step: the step after it, the drafted replies of the
# Owner reply agent (docs/specs/m4-2-2-owner-reply-agent.md), is another
# piece's, and server/world/tests/test_owner_reply_demo.py runs the whole
# list, also on a copy a visitor has used. The last test here runs all 80.
THROUGH = ("--steps", "76")
# What a whole load executes after the first, apart from the steps: the two
# matchings of each of the fourteen reconciled months, once more.
MATCHINGS = 28
MATCHING = "match_bank_statement"
# What the two steps execute on a database that does not hold them: one
# command for each line of the file the first of them writes beside the
# world. At the small scale that file holds 8 rule lines, a line for
# vehicles and one for trash containers for each of the three associations
# and one for the lawn for the two whose owners keep their lots, and, for
# the walked association at any scale, 2 rounds, 200 photographs, 16
# findings, 15 notices and 2 closings.
BY_COMMAND = {
    "record_inspection_rule": 8,
    "start_inspection_round": 2,
    "add_inspection_photograph": 200,
    "record_inspection_finding": 16,
    "make_violation_notice": 15,
    "close_violation": 2,
}
INSPECTIONS = 8 + 2 + 200 + 16 + 15 + 2
# What the step after the two executes on a database that does not hold
# it, the 69th, which has the Inspection agent read round 2 with a
# stand-in and then proposes closings: the agent is made, 98 readings are
# recorded, 7 findings and 6 closings are proposed, which are no commands
# carried out and each leave an audit entry all the same, and the 6
# closings are recorded as proposed. An entry of a call that was not
# carried out stands under its command and its outcome.
READINGS_BY_COMMAND = {
    "create_agent": 1,
    "log_photograph_reading": 98,
    "record_inspection_finding proposed": 7,
    "close_violation proposed": 6,
    "log_closing_proposal": 6,
}
READINGS = 1 + 98 + 7 + 6 + 6
# What the two steps after that execute on a database that does not hold
# them, the 70th and the 71st, of the owners' emails: one command for each
# line of the file the first of them writes beside the world, which at
# the small scale holds 16 emails, 4 replies and 1 setting aside.
OWNER_EMAILS_BY_COMMAND = {
    "receive_owner_email": 16,
    "finalize_owner_reply": 4,
    "set_owner_email_aside": 1,
}
OWNER_EMAILS = 16 + 4 + 1
# What the step after those executes on a database that does not hold it,
# the 72nd: one budget adopted, the world's of 2026 for the second
# association.
SECOND_BUDGET = 1
# What the four steps after that execute on a database that does not hold
# them, the 73rd to the 76th, of three more kinds: one command for each
# line of the world's two second files, which at the small scale hold 2
# documents, 5 rule lines, one more round of the walked association and
# its 10 photographs, and then the agent's reading of that round, 10
# readings recorded and 6 findings proposed.
MORE_KINDS_BY_COMMAND = {
    "record_document": 2,
    "record_inspection_rule": 5,
    "start_inspection_round": 1,
    "add_inspection_photograph": 10,
    "log_photograph_reading": 10,
    "record_inspection_finding proposed": 6,
}
MORE_KINDS = 2 + 5 + 1 + 10 + 10 + 6
# The rows of the ten tables once the second file of inspections is loaded
# beside the first: 5 rule lines, 1 round and 10 photographs more, each
# photograph with its picture.
ROWS = {
    **SMALL_ROWS,
    "inspection_rule": 8 + 5,
    "inspection_round": 2 + 1,
    "inspection_photograph": 200 + 10,
    "inspection_photograph_image": 200 + 10,
}
# The second file of inspections, as the check is given it.
ALSO = ("--also", "inspections-2.jsonl")
# The module that writes the world's second files, which asks for each
# picture of its round once, for its SHA-256.
UPKEEP_BUILDER = "world.upkeep"

GAINED = re.compile(r"; the company gained (\d+) audit entries$")
# A step as `load_demo` announces it: its number, its command and what it
# hands the command.
STEP = re.compile(r"^load_demo: step (\d+) \((\w+)\) of 80: (.*)$")
# The file each step that says how many commands it executed says it in.
# The loader's and the replays' hold one run for each time the step ran
# since the generator's step last removed them; the five others hold the
# one run of the step that wrote them last. Two of the loads stand in the
# list a second time, given the world's second file by name: each then
# says it in a report of that file's own.
SECOND_REPORTS = {
    "load_documents": "documents-2-report.json",
    "load_inspections": "inspections-2-report.json",
}
REPORTS = {
    "load_world": "load-report.json",
    "replay_events": "replay-report.json",
    "load_documents": "documents-report.json",
    "load_vendor_records": "vendor-records-report.json",
    "load_staff_names": "staff-names-report.json",
    "load_inspections": "inspections-report.json",
    "load_owner_emails": "owner-emails-report.json",
}
# The twenty-three steps that write such a report, each by its number and
# its command, a replay with its association and the day it replays
# through, and how many commands each executes on a database that holds
# the demo: none. Written out here, not taken from the code.
EXECUTED_NOTHING = {
    "step 2 (load_world)": 0,
    "step 3 (replay_events assoc-001 through 2025-01-31)": 0,
    "step 7 (replay_events assoc-001 through 2025-02-28)": 0,
    "step 12 (load_documents)": 0,
    "step 13 (replay_events assoc-002 through 2025-01-31)": 0,
    "step 17 (replay_events assoc-002 through 2025-02-28)": 0,
    "step 20 (replay_events assoc-002 through 2025-03-31)": 0,
    "step 23 (replay_events assoc-002 through 2025-04-30)": 0,
    "step 26 (replay_events assoc-002 through 2025-05-31)": 0,
    "step 29 (replay_events assoc-002 through 2025-06-30)": 0,
    "step 32 (replay_events assoc-002 through 2025-07-31)": 0,
    "step 35 (replay_events assoc-002 through 2025-08-31)": 0,
    "step 38 (replay_events assoc-002 through 2025-09-30)": 0,
    "step 41 (replay_events assoc-002 through 2025-10-31)": 0,
    "step 44 (replay_events assoc-002 through 2025-11-30)": 0,
    "step 47 (replay_events assoc-002 through 2025-12-31)": 0,
    "step 56 (replay_events assoc-003 through 2025-01-31)": 0,
    "step 61 (load_vendor_records)": 0,
    "step 64 (load_staff_names)": 0,
    "step 68 (load_inspections)": 0,
    "step 71 (load_owner_emails)": 0,
    "step 74 (load_documents)": 0,
    "step 75 (load_inspections)": 0,
}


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


def drawn_anew_from_here(monkeypatch: pytest.MonkeyPatch) -> list[pictures.Scene]:
    """Every scene that is drawn anew from here on, past what `draw`
    remembers: `world.pictures.canvas` paints as it does, and its scene is
    kept in the list given back."""
    drawn: list[pictures.Scene] = []
    real = pictures.canvas

    def canvas(scene: pictures.Scene) -> list[bytes]:
        drawn.append(scene)
        return real(scene)

    monkeypatch.setattr(pictures, "canvas", canvas)
    return drawn


def executed_by_step(folder: Path, said: list[str], ran: int = ALL) -> dict[str, int]:
    """How many commands each step that writes a report executed, in the
    load that said `said`, which ran the list's first `ran` steps, all of
    them unless told: for each such step, under its number and its
    command as the load's own line names them, the `commands_executed` of
    the run the step wrote in its report. The loader's report holds this
    load's one run. The replays' holds one run for each replay of this
    load, in the order of the steps: each is held to the association and
    the day its step's line names. A load that its step's line hands
    `--file` wrote the report of its second file."""
    steps = [found.groups() for line in said if (found := STEP.match(line))]
    assert [int(number) for number, _, _ in steps] == list(range(1, ran + 1))
    replays = read_json(folder / REPORTS["replay_events"])
    read = 0
    executed = {}
    for number, name, arguments in steps:
        if name not in REPORTS:
            continue
        label = f"step {number} ({name})"
        if name == "replay_events":
            run = replays[read]
            read += 1
            words = arguments.split()
            association = words[words.index("--association") + 1]
            through = words[words.index("--through") + 1]
            assert (run["association"], run["through"]) == (association, through)
            label = f"step {number} ({name} {association} through {through})"
        elif name == "load_world":
            (run,) = read_json(folder / REPORTS[name])
        elif "--file" in arguments.split():
            run = read_json(folder / SECOND_REPORTS[name])
        else:
            run = read_json(folder / REPORTS[name])
        # The step issued commands, and each was executed or replayed.
        assert run["commands_issued"] > 0, label
        assert (
            run["commands_executed"] + run["commands_replayed"]
            == run["commands_issued"]
        ), label
        executed[label] = run["commands_executed"]
    assert read == len(replays)
    return executed


def entries_by_command(company_id: UUID) -> Counter[str]:
    """How many audit entries the company holds of each command that was
    carried out, and of each that was not, under `<command> <outcome>`."""
    set_company(company_id)
    return Counter(
        name if outcome == "executed" else f"{name} {outcome}"
        for name, outcome in AuditEntry.objects.values_list("command_name", "outcome")
    )


def test_the_two_steps_follow_the_66_and_stand_before_the_readings() -> None:
    """protects=a copy that holds what the first 66 steps loaded gains the
    inspections at its next load, after its documents are recorded, since
    the two steps come after;
    fails_when=the list holds another number of steps than 80, the two
    steps are missing, stand anywhere but directly after the 66, as the
    67th and the 68th, with another number of steps than nine after them,
    the loader's command stands in the list another number of times than
    twice, here and for the world's second file,
    are given anything but the folder, the second writes another report
    than the one `load_demo` reads under `--expect-replay`, one of the 66
    before them is changed, moved or renumbered, or `manage.py` has no
    such command in the app `world`;
    no_claim=the list alone: the test below runs it. The 66 are held to
    the list world/tests/test_load_demo.py writes out, the step after
    the two, the agent's reading of the photographs, by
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
        (one.command, one.command_line(folder, expect_replay=False), one.report)
        for one in demo.DEMO_STEPS
    ]
    # The two by their places, the 67th and the 68th.
    assert lines[BEFORE : BEFORE + 2] == [
        ("build_inspections", ["--dir", str(folder)], None),
        ("load_inspections", ["--dir", str(folder)], "inspections-report.json"),
    ]
    assert len(lines[BEFORE + 2 :]) == 12
    assert REPORT_FILE == "inspections-report.json"
    # The 66 before them are as they were, the two of who checked and what
    # was sent the 65th and the 66th.
    assert [(name, arguments) for name, arguments, _ in lines[:BEFORE]] == (
        expected_steps(folder)[:BEFORE]
    )
    assert [name for name, _, _ in lines[BEFORE - 2 : BEFORE]] == [
        "seed_packet_signoffs",
        "seed_reconciliation_review",
    ]
    names = [name for name, _, _ in lines]
    # The loader's command stands a second time, as the 75th step, where
    # it is given the world's second file by name.
    assert (names.count("build_inspections"), names.count("load_inspections")) == (
        1,
        2,
    )
    # The world is loaded and its documents are recorded before a rule
    # line cites one.
    assert names.index("load_world") < names.index("load_documents") < BEFORE
    # Neither step is given an association, a month or a day, and neither
    # is handed `--expect-replay`: `load_demo` reads the second's report.
    for the_step in demo.DEMO_STEPS[BEFORE : BEFORE + 2]:
        assert the_step.arguments == ("--dir", demo.FOLDER)
        assert not the_step.takes_expect_replay
        assert the_step.command_line(folder, expect_replay=True) == [
            "--dir",
            str(folder),
        ]
    commands = get_commands()
    assert (commands["build_inspections"], commands["load_inspections"]) == (
        "world",
        "world",
    )


@pytest.mark.django_db
def test_the_demo_gains_the_inspections_and_leaves_them_to_its_visitors(
    tmp_path: Path, small_demo: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=a hosted copy that holds what the first 66 steps loaded
    gains the inspections at its next load, once; and no release after
    that fails at the two steps, records anything or draws a picture,
    because of what a visitor found, wrote or closed at a home;
    fails_when=the two steps fail on the 66's database, or the whole load
    gains other audit entries than the 28 matchings, the 243 of the
    two steps, 8 rule lines, 2 rounds, 200 photographs, 16 findings, 15
    notices and 2 closings, the 118 of the step after them, the
    agent's reading of round 2, the 21 of the two steps after that,
    the owners' emails, the 1 of the second budget and the 34 of the
    four steps of three more kinds; `--expect-replay` does not say of
    that load, with exit 1, that `load_inspections` executed 243
    commands and `load_owner_emails` 21, and of the two loads of the
    world's second files that `load_documents` executed 2 and
    `load_inspections` 16, or says it of another step; a later load
    executes a command of the two
    steps, has the loader draw a picture or draws one anew; or a whole
    load exits other than 0, executes anything or changes a row of the
    ten tables where a visitor has, as a manager, recorded a finding,
    made a notice with the digest the draft's reading gave, closed a
    violation and recorded a rule line again;
    no_claim=seed 1 at the small scale, in one process, where the builder
    draws each picture once and remembers it; the full world, a new
    process and a new disk for each load are scripts/check_prod.sh's; the
    visitor is the manager the world assigns the association, and the
    commands are called as the page calls them, not through a browser:
    only the draft is read through its endpoint.
    """
    folder = tmp_path / "world"
    draws = Draws(monkeypatch)
    drawn_anew = drawn_anew_from_here(monkeypatch)

    # 1. What a hosted copy holds today: the first 66 steps and nothing
    # more. No file of the inspections, no row of the ten tables, and no
    # picture drawn.
    ran = load_demo(folder, "--steps", str(BEFORE))
    assert ran.exit_code == 0, ran.output
    assert ran.output.splitlines()[-1].startswith(
        f"load_demo: the first {BEFORE} of {ALL} steps ran; "
    )
    world, ids = read_world(folder), read_id_map(folder)
    assert (world["seed"], world["scale"]) == (1, "small")
    company_id = UUID(ids["company"])
    assert not (folder / INSPECTIONS_FILE).exists()
    assert not (folder / REPORT_FILE).exists()
    set_company(company_id)
    assert row_counts() == NO_ROWS
    assert draws.callers == [] and drawn_anew == []
    before = entries_by_command(company_id)
    assert not [name for name in before if name.split()[0] in BY_COMMAND]

    # 2. The next release: the whole list on that database. The 66 are
    # found there, but for the matchings; the two steps execute one
    # command for each line of the file the first of them wrote: 243, and
    # with the 28 matchings 271; the step after them, the agent's
    # reading of round 2, leaves 118 entries more, 389 in all; the
    # two steps after it, of the owners' emails, execute 21 more, 410 in
    # all; the step of the second budget adopts one budget, 411; and the
    # four steps of three more kinds leave 34 more, 445 in all. The load
    # is run under `--expect-replay`, which runs every step
    # all the same and then says, with exit 1, which of the steps that
    # write a report executed a command: the second of the two, the
    # second of the owners' emails and the two loads of the world's
    # second files, and no other.
    ran = load_demo(folder, *THROUGH, "--expect-replay")
    assert INSPECTIONS == 243 and MATCHINGS + INSPECTIONS == 271
    assert READINGS == 118 and MATCHINGS + INSPECTIONS + READINGS == 389
    assert OWNER_EMAILS == 21 and MORE_KINDS == 34
    assert (
        MATCHINGS + INSPECTIONS + READINGS + OWNER_EMAILS + SECOND_BUDGET + MORE_KINDS
        == 445
    )
    assert ran.exit_code == 1, ran.output
    said = ran.output.splitlines()
    assert said[-12:] == [
        f"load_demo: step 67 (build_inspections) of {ALL}: --dir {folder}",
        f"load_demo: step 68 (load_inspections) of {ALL}: --dir {folder}",
        (
            f"load_demo: step 69 (seed_photograph_readings) of {ALL}: "
            f"--dir {folder} --association {WALKED}"
        ),
        f"load_demo: step 70 (build_owner_emails) of {ALL}: --dir {folder}",
        f"load_demo: step 71 (load_owner_emails) of {ALL}: --dir {folder}",
        f"load_demo: step 72 (seed_second_budget) of {ALL}: --dir {folder}",
        f"load_demo: step 73 (build_upkeep) of {ALL}: --dir {folder}",
        (
            f"load_demo: step 74 (load_documents) of {ALL}: --dir {folder} "
            "--file documents-2.jsonl"
        ),
        (
            f"load_demo: step 75 (load_inspections) of {ALL}: --dir {folder} "
            "--file inspections-2.jsonl"
        ),
        (
            f"load_demo: step 76 (seed_photograph_readings) of {ALL}: "
            f"--dir {folder} --association {WALKED} --file inspections-2.jsonl"
        ),
        (
            f"load_demo: the first 76 of {ALL} steps ran; the company gained 445 "
            "audit entries"
        ),
        (
            "load_demo: --expect-replay: load_inspections executed 243 commands, "
            "load_owner_emails executed 21 commands, load_documents executed 2 "
            "commands, load_inspections executed 16 commands"
        ),
    ]
    assert executed_by_step(folder, said, ran=76) == {
        **EXECUTED_NOTHING,
        "step 68 (load_inspections)": 243,
        "step 71 (load_owner_emails)": 21,
        "step 74 (load_documents)": 2,
        "step 75 (load_inspections)": 16,
    }
    # Exactly the commands of the two steps, each carried out, the
    # matchings, what the step after the two leaves, the commands of
    # the two steps of the owners' emails, the one adoption of the second
    # budget, and what the four steps of three more kinds leave, which
    # send some of the same commands once more.
    assert entries_by_command(company_id) - before == Counter(
        {
            MATCHING: MATCHINGS,
            **BY_COMMAND,
            **READINGS_BY_COMMAND,
            **OWNER_EMAILS_BY_COMMAND,
            "adopt_budget": SECOND_BUDGET,
        }
    ) + Counter(MORE_KINDS_BY_COMMAND)
    assert sum(MORE_KINDS_BY_COMMAND.values()) == MORE_KINDS
    assert sum(OWNER_EMAILS_BY_COMMAND.values()) == OWNER_EMAILS
    assert sorted(BY_COMMAND) == sorted(COMMANDS.values())
    # The two steps' commands were each carried out as the system actor.
    # The step after them has the Inspection agent call two of them, a
    # finding and a closing, which are proposed and not carried out.
    agent_id = Agent.objects.get(name="Inspection agent").id
    assert set(
        AuditEntry.objects.filter(command_name__in=BY_COMMAND).values_list(
            "actor_type", "actor_id", "outcome"
        )
    ) == {("system", None, "executed"), ("agent", agent_id, "proposed")}
    lines = written(folder)
    assert len(lines) == INSPECTIONS
    report = read_json(folder / REPORT_FILE)
    assert (
        report["commands_issued"],
        report["commands_executed"],
        report["commands_replayed"],
    ) == (243, 243, 0)
    # The rows of the file, and with them those of the world's second
    # file, which the 75th step loaded: the check holds the database to
    # both.
    assert row_counts() == ROWS
    assert run("verify_inspections", folder, *ALSO).exit_code == 0
    # The builder drew each of the 200 pictures for its SHA-256, and the
    # loader asked for each as its command was carried out. So it was
    # with the 10 pictures of the second file, which its own builder drew.
    assert draws.by(BUILDER) == 200 and draws.by(LOADER) == 200 + 10
    assert draws.by(UPKEEP_BUILDER) == 10
    assert len(draws.callers) == 400 + 20
    assert len(drawn_anew) <= 200 + 10
    as_loaded = table_rows()

    # 3. The release after that executes nothing at all: the two steps
    # are a replay, the loader asks for no picture, and none is drawn
    # anew.
    draws.clear()
    drawn_anew.clear()
    assert (
        gained(load_demo(folder, *THROUGH, "--expect-replay", "--expect-entries", "0"))
        == 0
    )
    assert draws.by(LOADER) == 0
    assert draws.callers == [BUILDER] * 200 + [UPKEEP_BUILDER] * 10
    assert drawn_anew == []
    set_company(company_id)
    assert table_rows() == as_loaded
    again = read_json(folder / REPORT_FILE)
    assert again == {
        "commands_issued": 243,
        "commands_executed": 0,
        "commands_replayed": 243,
        "rows": report["rows"],
        "violations": report["violations"],
    }
    assert run("verify_inspections", folder, *ALSO, "--expect-replay").exit_code == 0

    # 4. What a visitor may have done before a release, as the manager of
    # the association: recorded a finding on the home whose lawn is new in
    # round 2, made the notice the draft's reading showed, closed a
    # violation whose condition is gone with the home's photograph of
    # round 2, and recorded the rule line for vehicles again as it stands.
    file = read_folder("the demo's", folder)
    seen = left(file)
    (manager_key,) = [
        row["staff"]
        for row in world["staff_assignments"]
        if row["association"] == WALKED
    ]
    ((manager_email, manager_role),) = [
        (row["email"], row["role"])
        for row in world["staff"]
        if row["key"] == manager_key
    ]
    assert manager_role == "manager"
    set_company(company_id)
    visitor = staff_actor(UUID(ids["staff"][manager_key]))
    assert visitor.type == "staff" and visitor.id is not None
    (home,) = [unit for unit, kind in seen.new if kind == LAWN]
    found = executed(
        "record_inspection_finding",
        {
            "photograph_id": report["rows"][f"{WALKED}:round:2:{home}"],
            "kind": LAWN,
            "observation": "The front lawn has grown tall since the last round.",
        },
        visitor,
    )
    assert found["opened"] is True
    client = ApiClient()
    assert client.login(manager_email).status_code == 200
    days = {"notice_date": "2025-03-14", "cure_by": "2025-03-28"}
    draft = client.get(f"/api/violations/{found['violation_id']}/notice-draft", days)
    assert draft.status_code == 200, draft.content
    set_company(company_id)
    made = executed(
        "make_violation_notice",
        {
            "violation_id": found["violation_id"],
            **days,
            "letter_sha256": draft.json()["letter_sha256"],
        },
        visitor,
    )
    assert made["number"] == 1
    gone_home, gone_kind = seen.gone_open[0]
    closed = executed(
        "close_violation",
        {
            "violation_id": report["violations"][f"{gone_home}:{gone_kind}:1"],
            "reason": "cured",
            "photograph_id": report["rows"][f"{WALKED}:round:2:{gone_home}"],
            "note": "",
        },
        visitor,
    )
    documents = read_json(folder / DOCUMENTS_REPORT_FILE)["documents"]
    recorded = executed(
        "record_inspection_rule",
        {
            "association_id": ids["associations"][WALKED],
            "kind": "vehicles",
            "document_id": documents[f"{WALKED}:rules"],
            "section_number": "2",
            "pickup_weekday": None,
            "in_force": True,
        },
        visitor,
    )
    visited = {
        **ROWS,
        "inspection_finding": 17,
        "violation": 15,
        "violation_notice": 16,
        "violation_notice_sighting": 17,
        "violation_closing": 3,
        "inspection_rule": ROWS["inspection_rule"] + 1,
    }
    assert row_counts() == visited
    as_visited = table_rows()
    entries = entries_by_command(company_id)

    # A whole load ends well and executes nothing, no step fails, the
    # loader asks for no picture, and every row of the ten tables, the
    # visitor's among them, is as it was.
    draws.clear()
    assert (
        gained(load_demo(folder, *THROUGH, "--expect-replay", "--expect-entries", "0"))
        == 0
    )
    assert draws.by(LOADER) == 0 and drawn_anew == []
    set_company(company_id)
    assert table_rows() == as_visited
    assert entries_by_command(company_id) == entries
    assert read_json(folder / REPORT_FILE) == again
    by_the_visitor = ("staff", visitor.id)
    finding = InspectionFinding.objects.get(pk=found["finding_id"])
    assert (finding.recorded_by_type, finding.recorded_by_id) == by_the_visitor
    assert Violation.objects.filter(pk=found["violation_id"]).exists()
    notice = ViolationNotice.objects.get(pk=made["notice_id"])
    assert (notice.made_by_type, notice.made_by_id) == by_the_visitor
    assert notice.letter == draft.json()["letter"]
    closing = ViolationClosing.objects.get(pk=closed["closing_id"])
    assert (closing.closed_by_type, closing.closed_by_id) == by_the_visitor
    rule = InspectionRule.objects.get(pk=recorded["rule_id"])
    assert (rule.recorded_by_type, rule.recorded_by_id) == by_the_visitor
    # The check of the world's own rows fails then, by design: it is no
    # step of the demo. It names the visitor's five rows.
    ran = run("verify_inspections", folder, *ALSO)
    assert ran.exit_code == 1
    assert "5 problems" in ran.output
    for row_id, kind in (
        (recorded["rule_id"], "rule"),
        (found["violation_id"], "violation"),
        (found["finding_id"], "finding"),
        (made["notice_id"], "notice"),
        (closed["closing_id"], "closing"),
    ):
        assert f"{row_id}: a {kind} of the company" in ran.output


@pytest.mark.django_db
def test_all_80_steps_under_expect_replay_execute_nothing_and_draw_no_picture(
    tmp_path: Path, small_demo: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=a release on a hosted copy that holds the whole demo, all
    80 steps, changes nothing there: every step finds its work done, and
    the pictures the copy holds are not drawn again;
    fails_when=on a database that holds all 80 steps the whole list, run
    under `--expect-replay`, exits other than 0; one of the twenty-three
    steps that write a report, the loader, the fifteen replays, the
    documents, the vendors' records, the staff's names, the inspections,
    the owners' emails and the two loads of the world's second files, each
    held by its number and its name, says in the report it wrote in that
    load that it executed a command, or issued none; an adoption of a
    budget is not handed the flag; the load gains an audit entry or a row
    of any table; the loader asks for a picture, or a picture is drawn
    anew;
    no_claim=seed 1 at the small scale, in one process. The step that
    writes the file asks `draw` for each of the 200 pictures in every
    load, for its SHA-256, and the step that writes the second files for
    each of its 10: here each is answered from what `draw` remembers
    of the first load, so nothing is drawn anew; in a new process, as on
    a host, those steps draw the 210 once more, and only the loader draws
    none. The load before the one that is held gains the 28 matchings,
    which every load after a first executes once more and no report
    counts: it is held to them and to nothing else. The steps that write
    no report are held by the audit entries and the rows, which do not
    grow, and not one by one: the flag holds the steps that write a
    report, and `--expect-entries 0` the others, the 69th and the 76th
    among them, which each have the Inspection agent read a round and
    write none.
    """
    folder = tmp_path / "world"
    draws = Draws(monkeypatch)
    drawn_anew = drawn_anew_from_here(monkeypatch)

    # 1. The whole demo, on a database that holds nothing of it.
    first = load_demo(folder)
    assert first.exit_code == 0, first.output
    assert first.output.splitlines()[-1].startswith(
        f"load_demo: all {ALL} steps ran; the company gained "
    )
    world, ids = read_world(folder), read_id_map(folder)
    assert (world["seed"], world["scale"]) == (1, "small")
    company_id = UUID(ids["company"])
    set_company(company_id)
    assert row_counts() == ROWS
    by_step = executed_by_step(folder, first.output.splitlines())
    assert by_step["step 68 (load_inspections)"] == INSPECTIONS
    assert by_step["step 74 (load_documents)"] == 2
    assert by_step["step 75 (load_inspections)"] == 16

    # 2. The load after it finds all 80 steps there. Under the flag it
    # exits 0, and every report says that nothing was executed. It gains
    # the 28 matchings, which no report counts, and nothing else.
    before = entries_by_command(company_id)
    second = load_demo(folder, "--expect-replay", "--expect-entries", str(MATCHINGS))
    assert gained(second) == MATCHINGS
    assert entries_by_command(company_id) - before == Counter({MATCHING: MATCHINGS})
    assert executed_by_step(folder, second.output.splitlines()) == EXECUTED_NOTHING

    # 3. And the load after that, the one that is held here: the whole
    # list under `--expect-replay`, on a database that holds all of it.
    set_company(company_id)
    counts = table_counts()
    rows = table_rows()
    entries = entries_by_command(company_id)
    written_at = {
        name: (folder / name).stat().st_mtime_ns
        for name in (*REPORTS.values(), *SECOND_REPORTS.values())
    }
    draws.clear()
    drawn_anew.clear()
    ran = load_demo(folder, "--expect-replay", "--expect-entries", "0")
    assert ran.exit_code == 0, ran.output
    said = ran.output.splitlines()
    assert said[-1] == (
        f"load_demo: all {ALL} steps ran; the company gained 0 audit entries"
    )
    # Every report was written anew by this load, and each of the
    # twenty-three steps says in its own that it executed nothing.
    for name, at in written_at.items():
        assert (folder / name).stat().st_mtime_ns > at, name
    assert len(written_at) == 9
    assert len(EXECUTED_NOTHING) == 23 and set(EXECUTED_NOTHING.values()) == {0}
    assert executed_by_step(folder, said) == EXECUTED_NOTHING
    inspections_report = read_json(folder / REPORT_FILE)
    assert (
        inspections_report["commands_issued"],
        inspections_report["commands_executed"],
        inspections_report["commands_replayed"],
    ) == (243, 0, 243)
    # The three adoptions of a budget write no report: each is handed the
    # flag, and fails the load itself if it executes a command.
    budgets = [line for line in said if " (adopt_world_budget) " in line]
    assert len(budgets) == 3
    assert all(line.endswith(" --expect-replay") for line in budgets)
    # No picture: the loader asked for none, and none was drawn anew. The
    # step that writes the file asked for its 200, and the step that
    # writes the second files for its 10, from what is remembered.
    assert draws.by(LOADER) == 0
    assert drawn_anew == []
    assert draws.callers == [BUILDER] * 200 + [UPKEEP_BUILDER] * 10
    # Nothing was executed at all: no audit entry and no row of any table
    # more, and the ten tables are row for row what they were.
    set_company(company_id)
    assert table_counts() == counts
    assert table_rows() == rows
    assert entries_by_command(company_id) == entries
    assert run("verify_inspections", folder, *ALSO, "--expect-replay").exit_code == 0
