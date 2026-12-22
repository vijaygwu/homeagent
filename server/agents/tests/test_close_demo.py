"""The demo's four steps of the close desk, with real commands, on the
world of seed 1 at the small scale (hosting rule 4 of CLAUDE.md, and CD-15
of docs/specs/m4-5-1-close-desk.md).

A hosted copy holds what the first 55 steps loaded. Its next release runs
the whole list on that database: the 55 are found there, and the four
steps of the close desk execute: January 2025 of a third association is
replayed, its budget adopted, its two statements taken in and its close
prepared. Every release after that runs the steps again, on a database
that visitors have used, and they must then end well: a release that fails
is a deploy that fails. Where a visitor closed the month or left its steps
waiting they execute nothing, and where a visitor rejected its steps the
month is prepared again.

Nothing is stubbed. The one thing that differs from a host is the scale:
`DEMO_STEPS` of the command's module is put in place with `--scale small`
in its first step, as server/agents/tests/test_report_demo.py does.
scripts/check_prod.sh runs the full world in the image a host runs.
"""

import dataclasses
import re
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest

from actions.models import Agent, Proposal
from agents.close import AGENT_NAME
from agents.models import ClosePreparation
from agents.tests.close_support import (
    SEVEN,
    approve_steps,
    carried_out,
    preparations,
    proposals_of,
    reject_pending,
)
from agents.tests.close_world import (
    ASSOCIATION,
    CLOSE_STEPS_SORTED,
    MONTH,
    close_desk_commands,
    rolled_back,
)
from conftest import PASSWORD, staff_actor
from ledger.models import Fund, Period
from tenancy.context import set_company
from vendors.tests.support import vendor_record_commands
from world import demo
from world.management.commands import load_demo as command
from world.tests.loading import Ran, read_id_map, read_world, run
from world.tests.upkeeping import the_four_steps_said

# The steps a hosted copy had run before this piece, and the list's length
# today: the two steps of the vendors' records
# (docs/specs/v2-vendor-records.md) come after this piece's four, and the
# one of the questionnaire with a return-by day
# (docs/specs/w1-when-it-is-due.md) after those, the two of the staff's
# names (docs/specs/n1-names-and-records.md) after it, the two of who
# checked and what was sent
# (docs/specs/r1-who-checked-and-what-was-sent.md) after those, the two of
# the inspections (docs/specs/m4-7-1-inspections.md) after those, the
# one of the agent that reads the photographs
# (docs/specs/m4-7-2-photograph-reading.md) after those, the two of
# the owners' emails (docs/specs/m4-2-1-owner-emails.md) after it, the one
# of the second budget (docs/specs/m3-4-where-the-assessments-go.md) after
# those, and the four of three more kinds
# (docs/specs/m4-7-3-three-more-kinds.md) last. Written out here, not
# taken from the code.
BEFORE = 55
ALL = 78
# Every load here stops at the list's 76th step, with `--steps 76`: the
# step after it, the drafted replies of the Owner reply agent
# (docs/specs/m4-2-2-owner-reply-agent.md), is another piece's, and
# server/world/tests/test_owner_reply_demo.py runs the whole list, also on
# a copy a visitor has used. A load that names `--steps` itself stops
# where it says.
LOADED = 76
# The four steps, in order: their commands, and what follows `--dir`.
STEPS = [
    ("replay_events", ["--association", ASSOCIATION, "--through", "2025-01-31"]),
    ("adopt_world_budget", ["--association", ASSOCIATION, "--year", "2025"]),
    ("import_statements", ["--association", ASSOCIATION, "--period", MONTH]),
    ("seed_close_desk", ["--association", ASSOCIATION, "--period", MONTH]),
]
# What a whole load executes after the first, apart from the steps: the two
# matchings of each of the fourteen reconciled months, once more.
MATCHINGS = 28
# What the list's 62nd step executes on a database that does not hold it:
# one questionnaire taken in, with its return-by day and its contact.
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
# replies and 1 setting aside. None of them leaves a proposal.
OWNER_EMAILS = 16 + 4 + 1
# What the list's 72nd step executes on a database that does not hold it:
# one budget adopted, the world's of 2026 for the second association. It
# leaves no proposal.
SECOND_BUDGET = 1
# What the list's last four steps leave on a database that does not hold
# them, an audit entry for each: one command for each line of the world's
# two second files, which at the small scale hold 2 documents, 5 rule
# lines, one round and its 10 photographs, and then the agent's reading of
# that round, 10 readings recorded and 6 findings proposed.
MORE_KINDS = 2 + 5 + 1 + 10 + 10 + 6
# The proposals that wait before the four steps: the invoice's, the lender
# questionnaire's draft, and the packets of the two drafted board reports.
WAITING_BEFORE = [
    "finalize_lender_questionnaire",
    "make_board_packet",
    "make_board_packet",
    "record_vendor_invoice",
]
# The proposals the list's 69th step leaves waiting: six closings and
# seven findings, each for a person to decide; and with them the six
# findings its 76th step leaves, of the round of the world's second file.
READINGS_WAIT = ["close_violation"] * 6 + ["record_inspection_finding"] * (7 + 6)
STEPS_WAIT = "it has a preparation whose steps wait for a person"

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


def pending(company_id: UUID) -> list[str]:
    """The commands of every proposal of the company that waits, sorted."""
    set_company(company_id)
    return sorted(
        Proposal.objects.filter(status="pending").values_list("command_name", flat=True)
    )


def the_seed(folder: Path, company_id: UUID) -> str:
    """The last step by itself, as `load_demo` calls it: what it printed.
    It must end well."""
    ran = run("seed_close_desk", folder, *STEPS[3][1])
    assert ran.exit_code == 0, ran.output
    set_company(company_id)
    return ran.output.strip()


@pytest.mark.django_db
def test_the_demo_gains_the_month_at_the_close_desk_and_leaves_it_to_its_visitors(
    tmp_path: Path, small_demo: None
) -> None:
    """protects=a hosted copy that holds what the first 55 steps loaded
    gains the month that waits at the close desk at its next load, with
    its seven steps proposed and nothing carried out; and no release after
    that fails at the steps because of what a visitor did with them;
    fails_when=the four steps are not the 56th to the 59th, fail on the
    55's database, prepare another month, carry anything out, or execute
    another number of commands than the events give; or a later load
    executes anything on a copy nobody touched; or a whole load exits
    other than 0 where a visitor approved every step, approved three and
    rejected the rest, or rejected all; or the month does not wait again
    with new proposals after its steps were rejected;
    no_claim=seed 1 at the small scale, in one process; the full world, a
    new process and a new disk for each load are scripts/check_prod.sh's;
    the commands are called as the page calls them, not through a browser;
    the visitor is the world's admin.
    """
    folder = tmp_path / "world"

    # 1. What a hosted copy holds today: the first 55 steps and nothing
    # more. No preparation, no agent of that name, no ledger for the third
    # association, and four proposals that wait.
    ran = load_demo(folder, "--steps", str(BEFORE))
    assert ran.exit_code == 0, ran.output
    assert ran.output.splitlines()[-1].startswith(
        f"load_demo: the first {BEFORE} of {ALL} steps ran; "
    )
    world, ids = read_world(folder), read_id_map(folder)
    assert (world["seed"], world["scale"]) == (1, "small")
    company_id = UUID(ids["company"])
    association_id = UUID(ids["associations"][ASSOCIATION])
    set_company(company_id)
    assert not ClosePreparation.objects.exists()
    assert not Agent.objects.filter(name=AGENT_NAME).exists()
    assert not Fund.objects.filter(association_id=association_id).exists()
    assert pending(company_id) == WAITING_BEFORE

    # 2. The next release: the whole list on that database. The 55 are
    # found there, but for the matchings; this piece's four steps execute,
    # the two of the vendors' records after them, the one of the
    # questionnaire with a return-by day after those, the two of the
    # staff's names after it, one command for each line of the file the
    # first of them wrote, the two of who checked and what was sent after
    # those, three commands: the packet recorded as given, its review as
    # ratified, and one reconciliation as reviewed, the two of the
    # inspections after those, one command for each line of the file the
    # first of them wrote, the one of the agent that reads the
    # photographs after those, an entry for each reading and each
    # proposal, the two of the owners' emails after it, one command for
    # each line of the file the first of them wrote, the one of the
    # second budget after those, one adoption, and the four of three more
    # kinds last, one command for each line of the world's second files
    # and an entry for each reading and each proposal of their round.
    ran = load_demo(folder)
    executed = close_desk_commands(folder)
    records = vendor_record_commands(folder)
    names = len((folder / "staff-names.jsonl").read_bytes().splitlines())
    assert names > 0
    whole = (
        MATCHINGS
        + executed
        + records
        + RETURN_BY
        + names
        + 3
        + INSPECTIONS
        + READINGS
        + OWNER_EMAILS
        + SECOND_BUDGET
        + MORE_KINDS
    )
    assert gained(ran) == whole
    lines = ran.output.splitlines()
    assert lines[-22:-18] == [
        f"load_demo: step {number} ({name}) of {ALL}: --dir {folder} "
        f"{' '.join(arguments)}"
        for number, (name, arguments) in enumerate(STEPS, start=BEFORE + 1)
    ]
    month = f"--dir {folder} --association assoc-001 --period 2025-02"
    assert lines[-18:-1] == [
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
    assert lines[-1] == (
        f"load_demo: the first {LOADED} of {ALL} steps ran; the company gained "
        f"{whole} audit entries"
    )
    # The month waits: one preparation, its seven steps proposed in order
    # by the close agent, and nothing of the close carried out.
    set_company(company_id)
    (first,) = ClosePreparation.objects.select_related("period")
    assert (first.association_id, first.period.first_day.isoformat()[:7]) == (
        association_id,
        MONTH,
    )
    assert (first.number, first.outcome, first.reason) == (1, "prepared", None)
    assert [step["command"] for step in first.steps] == SEVEN
    proposals = proposals_of(first)
    assert [proposal.command_name for proposal in proposals] == SEVEN
    assert {proposal.status for proposal in proposals} == {"pending"}
    agent = Agent.objects.get(name=AGENT_NAME)
    assert {proposal.proposed_by_agent_id for proposal in proposals} == {agent.id}
    nothing = {"matches": 0, "bank_items": 0, "reconciliations": 0, "closed": []}
    assert carried_out(association_id) == nothing
    # With them wait what the list's 69th step proposed, seven findings
    # and six closings, and what its 76th proposed, six findings more.
    assert pending(company_id) == sorted(
        [*WAITING_BEFORE, *CLOSE_STEPS_SORTED, *READINGS_WAIT]
    )

    # 3. The release after that executes nothing at all, and the month is
    # as it was; and so does the last step by itself.
    assert gained(load_demo(folder, "--expect-replay", "--expect-entries", "0")) == 0
    set_company(company_id)
    assert preparations(association_id) == [first]
    assert the_seed(folder, company_id) == (
        f"{ASSOCIATION} {MONTH}: not prepared: {STEPS_WAIT}"
    )
    assert carried_out(association_id) == nothing

    # 4. What a visitor may have done before a release, each time on the
    # demo as it was loaded. The visitor is the world's admin.
    (admin_key,) = [row["key"] for row in world["staff"] if row["role"] == "admin"]
    admin = staff_actor(UUID(ids["staff"][admin_key]))

    def whole_load() -> int:
        """A whole load on the database as it is: it ends well, and no
        loader, replay, budget or document executes a command."""
        count = gained(load_demo(folder, "--expect-replay"))
        set_company(company_id)
        return count

    def january() -> str:
        return str(
            Period.objects.values_list("status", flat=True).get(
                association_id=association_id, first_day=f"{MONTH}-01"
            )
        )

    # A visitor approved every step: the month is closed, and the load
    # executes nothing.
    with rolled_back(company_id):
        approve_steps(admin, first, 7)
        assert january() == "closed"
        assert whole_load() == 0
        assert preparations(association_id) == [first]
        assert the_seed(folder, company_id) == (
            f"{ASSOCIATION} {MONTH}: not prepared: {MONTH} is not its earliest "
            "open month"
        )
        assert pending(company_id) == sorted([*WAITING_BEFORE, *READINGS_WAIT])

    # A visitor approved three steps and left four: they still wait, and
    # the load executes nothing.
    with rolled_back(company_id):
        approve_steps(admin, first, 3)
        assert whole_load() == 0
        assert preparations(association_id) == [first]
        assert [proposal.status for proposal in proposals_of(first)] == [
            "approved"
        ] * 3 + ["pending"] * 4

    # A visitor approved three and rejected the rest: the load prepares the
    # four steps still needed, as number 2, with new proposals: four
    # proposals and the log.
    with rolled_back(company_id):
        approve_steps(admin, first, 3)
        assert reject_pending(admin, first) == 4
        assert whole_load() == 4 + 1
        _, second = preparations(association_id)
        assert (second.number, second.outcome) == (2, "prepared")
        assert [step["command"] for step in second.steps] == SEVEN[3:]
        assert {proposal.status for proposal in proposals_of(second)} == {"pending"}
        assert january() == "open"
        # And the load after that executes nothing.
        assert whole_load() == 0
        assert len(preparations(association_id)) == 2

    # A visitor rejected every step: the month waits again, with seven new
    # proposals, as number 2.
    with rolled_back(company_id):
        assert reject_pending(admin, first, "not now") == 7
        assert pending(company_id) == sorted([*WAITING_BEFORE, *READINGS_WAIT])
        assert whole_load() == 7 + 1
        _, second = preparations(association_id)
        assert (second.number, second.outcome) == (2, "prepared")
        assert [step["command"] for step in second.steps] == SEVEN
        again: list[Any] = proposals_of(second)
        assert {proposal.status for proposal in again} == {"pending"}
        assert not {proposal.id for proposal in again} & {
            proposal.id for proposal in proposals
        }
        assert {proposal.status for proposal in proposals_of(first)} == {"rejected"}
        assert carried_out(association_id) == nothing
        assert pending(company_id) == sorted(
            [*WAITING_BEFORE, *CLOSE_STEPS_SORTED, *READINGS_WAIT]
        )
        assert whole_load() == 0

    # The visits are undone, and the demo is as it was loaded.
    assert preparations(association_id) == [first]
    assert {proposal.status for proposal in proposals_of(first)} == {"pending"}
    assert carried_out(association_id) == nothing
