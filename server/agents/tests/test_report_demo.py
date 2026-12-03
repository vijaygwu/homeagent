"""The demo's two steps of the drafted board reports, with real commands,
on the world of seed 1 at the small scale (hosting rule 4 of CLAUDE.md,
and BR-14 of docs/specs/m4-4-board-report-agent.md).

A hosted copy holds what the first 53 steps loaded. Its next release runs
the whole list on that database: the 53 are found there, and the two steps
of the reports execute. Every release after that runs the steps again, on
a database that visitors have used, and they must then execute nothing and
end well: a release that fails is a deploy that fails.

Nothing is stubbed. The one thing that differs from a host is the scale:
`DEMO_STEPS` of the command's module is put in place with `--scale small`
in its first step, as server/agents/tests/test_lender_demo.py does.
scripts/check_prod.sh runs the full world in the image a host runs.
"""

import dataclasses
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from django.db import transaction

from actions.models import Agent, Proposal
from agents.models import BoardReportDraft
from agents.tests.close_world import CLOSE_STEPS_SORTED, close_desk_commands
from conftest import PASSWORD, run_command, staff_actor
from packets.models import BoardPacket
from tenancy.context import set_company
from vendors.tests.support import vendor_record_commands
from world import demo
from world.management.commands import load_demo as command
from world.tests.loading import Json, Ran, read_id_map, read_world, run

# The association with two closed months, whose January is drafted, and
# the one with the closed year, whose December is. Written out here, not
# taken from the code.
FIRST = ("assoc-001", "2025-01")
SECOND = ("assoc-002", "2025-12")
AGENT = "Board report agent"
MAKE = "make_board_packet"
# The steps a hosted copy had run before this piece, the places of this
# piece's two steps, and the list's length today: the four steps of the
# close desk (docs/specs/m4-5-1-close-desk.md) come after them, the two
# of the vendors' records (docs/specs/v2-vendor-records.md) after those,
# the one of the questionnaire with a return-by day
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
# (docs/specs/m4-7-3-three-more-kinds.md) last.
BEFORE = 53
PLACES = (54, 55)
ALL = 77
# Every load here stops at the list's 76th step, with `--steps 76`: the
# step after it, the drafted replies of the Owner reply agent
# (docs/specs/m4-2-2-owner-reply-agent.md), is another piece's, and
# server/world/tests/test_owner_reply_demo.py runs the whole list, also on
# a copy a visitor has used. A load that names `--steps` itself stops
# where it says.
LOADED = 76
STEP = "seed_board_report"
# What the two steps execute on a database that does not hold them: the
# agent created, and for each month the packet proposed as the agent and
# the draft logged.
SEEDED = 5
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
# that round, 10 readings recorded and 6 findings proposed, which wait.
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


def step(folder: Path, month: tuple[str, str]) -> Ran:
    """One of the two steps by itself, as `load_demo` calls it."""
    return run(STEP, folder, "--association", month[0], "--period", month[1])


def gained(ran: Ran) -> int:
    """How many audit entries a load that ended well said its company
    gained."""
    assert ran.exit_code == 0, ran.output
    found = GAINED.search(ran.output.splitlines()[-1])
    assert found is not None, ran.output
    return int(found.group(1))


def stored(company_id: UUID) -> dict[str, list[tuple[Any, ...]]]:
    """Every draft, every proposal of a packet and every packet of the
    company, as a later run of the steps must leave them."""
    set_company(company_id)
    return {
        "drafts": list(
            BoardReportDraft.objects.order_by("period__first_day").values_list(
                "id", "association_id", "period__first_day", "outcome", "proposal_id"
            )
        ),
        "proposals": list(
            Proposal.objects.filter(command_name=MAKE)
            .order_by("created_at", "id")
            .values_list("id", "status")
        ),
        "packets": list(
            BoardPacket.objects.order_by("created_at", "id").values_list(
                "id", "association_id", "period__first_day", "version", "note"
            )
        ),
    }


def assert_seeded(folder: Path) -> tuple[BoardReportDraft, BoardReportDraft]:
    """The company holds exactly the two drafts the steps leave: January
    2025 of the first association and December 2025 of the second, each
    drafted by the stand-in, each with a pending proposal of the month's
    packet whose note is the draft's."""
    ids = read_id_map(folder)
    set_company(UUID(ids["company"]))
    drafts = list(
        BoardReportDraft.objects.select_related("period", "proposal").order_by(
            "period__first_day"
        )
    )
    assert len(drafts) == 2
    for draft, (key, month) in zip(drafts, (FIRST, SECOND), strict=True):
        assert draft.association_id == UUID(ids["associations"][key])
        assert draft.period.first_day.isoformat()[:7] == month
        assert draft.period.status == "closed"
        assert (draft.outcome, draft.disposition, draft.reason) == (
            "drafted",
            None,
            None,
        )
        assert (draft.model, draft.prompt_version) == ("stand-in", "stand-in")
        proposal = draft.proposal
        assert proposal is not None
        assert (proposal.status, proposal.command_name) == ("pending", MAKE)
        assert Agent.objects.get(pk=proposal.proposed_by_agent_id).name == AGENT
        assert proposal.payload == {
            "association_id": ids["associations"][key],
            "period": month,
            "note": draft.note,
        }
        kinds = [statement["kind"] for statement in draft.statements]
        assert kinds[:2] == ["cash", "result"] and "owners" in kinds
        assert draft.note == "\n\n".join(one["text"] for one in draft.statements)
    first, second = drafts
    return first, second


def run_the_steps_again(folder: Path, whole_load: bool = False) -> list[str]:
    """The two steps once more on the database as it is, and after them a
    whole load when that is asked for: each must end well and execute
    nothing, and leave every draft, proposal and packet as it was. Returns
    what the two steps printed."""
    company_id = UUID(read_id_map(folder)["company"])
    before = stored(company_id)
    entries = demo.audit_entry_count(folder)
    printed = []
    for month in (FIRST, SECOND):
        ran = step(folder, month)
        assert ran.exit_code == 0, ran.output
        printed.append(ran.output.strip())
    assert demo.audit_entry_count(folder) == entries
    if whole_load:
        load = load_demo(folder, "--expect-replay", "--expect-entries", "0")
        assert gained(load) == 0
    assert stored(company_id) == before
    return printed


def admin_of(folder: Path) -> Callable[[str, Json], Json]:
    """Runs a command as the world's admin, which must be executed."""
    world, ids = read_world(folder), read_id_map(folder)
    (admin_key,) = [row["key"] for row in world["staff"] if row["role"] == "admin"]
    admin_id = UUID(ids["staff"][admin_key])
    company_id = UUID(ids["company"])

    def as_admin(name: str, payload: Json) -> Json:
        set_company(company_id)
        outcome = run_command(name, payload, staff_actor(admin_id))
        assert (outcome.outcome, outcome.error_code) == ("executed", None), outcome
        assert outcome.result is not None
        return outcome.result

    return as_admin


@pytest.mark.django_db
def test_the_demo_gains_the_two_drafts_and_leaves_them_to_its_visitors(
    tmp_path: Path, small_demo: None
) -> None:
    """protects=a hosted copy that holds what the first 53 steps loaded
    gains the two drafted reports at its next load, each with its packet
    proposed and waiting; and no release after that fails at the steps
    because of what a visitor did with them: run again they execute
    nothing and exit 0, and so does the whole load;
    fails_when=the steps are not the 54th and the 55th, fail on the 53's database,
    draft another month, with another model or with no proposal, make a
    packet, or execute another number of commands than five; or a step,
    run again, drafts a month a second time, executes any command, changes
    a draft, a proposal or a packet, or exits other than 0, on a copy
    nobody touched or after a visitor made the packet as drafted, rejected
    a draft, made the packet with a changed report and rejected the draft,
    or made a packet by hand and left the draft waiting;
    no_claim=seed 1 at the small scale, in one process; the full world, a
    new process and a new disk for each load are scripts/check_prod.sh's;
    the commands are called as the page calls them, not through a browser;
    the whole load is run after two of the four visits.
    """
    folder = tmp_path / "world"

    # 1. What a hosted copy holds today: the first 53 steps and nothing
    # more. No draft, no agent of that name, and the two proposals that
    # wait are the invoice's and the lender questionnaire's.
    ran = load_demo(folder, "--steps", str(BEFORE))
    assert ran.exit_code == 0, ran.output
    assert ran.output.splitlines()[-1].startswith(
        f"load_demo: the first {BEFORE} of {ALL} steps ran; "
    )
    ids = read_id_map(folder)
    company_id = UUID(ids["company"])
    set_company(company_id)
    assert not BoardReportDraft.objects.exists()
    assert not Agent.objects.filter(name=AGENT).exists()
    assert sorted(
        Proposal.objects.filter(status="pending").values_list("command_name", flat=True)
    ) == ["finalize_lender_questionnaire", "record_vendor_invoice"]
    # The demo's one packet, of the first association's February.
    the_packet = stored(company_id)["packets"]
    assert [(row[2].isoformat(), row[3]) for row in the_packet] == [("2025-02-01", 1)]

    # 2. The next release: the whole list on that database. The 53 are
    # found there, but for the matchings; this piece's two steps execute,
    # the four of the close desk after them, the two of the vendors'
    # records after those, the one of the questionnaire with a return-by
    # day after those, the two of the staff's names after it, one command
    # for each line of the file the first of them wrote, the two of who
    # checked and what was sent after those, three commands: the packet
    # recorded as given, its review as ratified, and one reconciliation as
    # reviewed, the two of the inspections after those, one command for
    # each line of the file the first of them wrote, the one of the
    # agent that reads the photographs after those, an entry for each
    # reading and each proposal, the two of the owners' emails after it,
    # one command for each line of the file the first of them wrote, the
    # one of the second budget after those, one adoption, and the four of
    # three more kinds last, one command for each line of the world's
    # second files and an entry for each reading and each proposal of
    # their round.
    ran = load_demo(folder)
    close_desk = close_desk_commands(folder)
    records = vendor_record_commands(folder)
    names = len((folder / "staff-names.jsonl").read_bytes().splitlines())
    assert names > 0
    whole = (
        MATCHINGS
        + SEEDED
        + close_desk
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
    # The steps are the 54th and the 55th, in this order, the four of the
    # close desk come after them, the two of the vendors' records after
    # those, the one of the questionnaire with a return-by day after
    # those, the two of the staff's names after it, the two of who checked
    # and what was sent after those, the two of the inspections after
    # those, the one of the agent's reading after those, the two of the
    # owners' emails after it, the one of the second budget after those,
    # the four of three more kinds last, and the load says so.
    lines = ran.output.splitlines()
    assert lines[-24:-22] == [
        (
            f"load_demo: step {PLACES[0]} ({STEP}) of {ALL}: --dir {folder} "
            f"--association {FIRST[0]} --period {FIRST[1]}"
        ),
        (
            f"load_demo: step {PLACES[1]} ({STEP}) of {ALL}: --dir {folder} "
            f"--association {SECOND[0]} --period {SECOND[1]}"
        ),
    ]
    assert [line.split(" of ")[0] for line in lines[-22:-1]] == [
        "load_demo: step 56 (replay_events)",
        "load_demo: step 57 (adopt_world_budget)",
        "load_demo: step 58 (import_statements)",
        "load_demo: step 59 (seed_close_desk)",
        "load_demo: step 60 (build_vendor_records)",
        "load_demo: step 61 (load_vendor_records)",
        "load_demo: step 62 (seed_lender_return_by)",
        "load_demo: step 63 (build_staff_names)",
        "load_demo: step 64 (load_staff_names)",
        "load_demo: step 65 (seed_packet_signoffs)",
        "load_demo: step 66 (seed_reconciliation_review)",
        "load_demo: step 67 (build_inspections)",
        "load_demo: step 68 (load_inspections)",
        "load_demo: step 69 (seed_photograph_readings)",
        "load_demo: step 70 (build_owner_emails)",
        "load_demo: step 71 (load_owner_emails)",
        "load_demo: step 72 (seed_second_budget)",
        "load_demo: step 73 (build_upkeep)",
        "load_demo: step 74 (load_documents)",
        "load_demo: step 75 (load_inspections)",
        f"load_demo: step {LOADED} (seed_photograph_readings)",
    ]
    assert lines[-1] == (
        f"load_demo: the first {LOADED} of {ALL} steps ran; the company gained "
        f"{whole} audit entries"
    )
    first, second = assert_seeded(folder)
    assert sorted(
        Proposal.objects.filter(status="pending").values_list("command_name", flat=True)
    ) == sorted(
        [
            "finalize_lender_questionnaire",
            MAKE,
            MAKE,
            "record_vendor_invoice",
            *CLOSE_STEPS_SORTED,
            # What the list's 69th step proposed: six closings and seven
            # findings.
            *["close_violation"] * 6,
            *["record_inspection_finding"] * 7,
            # What the list's 76th step proposed: six findings more.
            *["record_inspection_finding"] * 6,
        ]
    )
    # No packet came of it: the agent only proposes.
    assert stored(company_id)["packets"] == the_packet

    # 3. The release after that executes nothing at all, and the two are
    # as they were; and so do the steps by themselves.
    as_loaded = stored(company_id)
    assert gained(load_demo(folder, "--expect-replay", "--expect-entries", "0")) == 0
    assert stored(company_id) == as_loaded
    assert run_the_steps_again(folder) == [
        f"{FIRST[0]} {FIRST[1]}: skipped: it has a draft already",
        f"{SECOND[0]} {SECOND[1]}: skipped: it has a draft already",
    ]

    # 4. What a visitor may have done before a release, each time on the
    # demo as it was loaded.
    as_admin = admin_of(folder)
    assert first.proposal_id is not None and second.proposal_id is not None

    def make_as_drafted() -> None:
        as_admin("approve_proposal", {"proposal_id": str(first.proposal_id)})

    def reject() -> None:
        as_admin("reject_proposal", {"proposal_id": str(second.proposal_id)})

    def make_with_changes() -> None:
        as_admin(
            MAKE,
            {
                "association_id": ids["associations"][FIRST[0]],
                "period": FIRST[1],
                "note": "Changed by a manager.",
            },
        )
        as_admin(
            "reject_proposal",
            {"proposal_id": str(first.proposal_id), "reason": "made with changes"},
        )

    def make_by_hand_and_leave_the_draft() -> None:
        as_admin(
            MAKE,
            {"association_id": ids["associations"][SECOND[0]], "period": SECOND[1]},
        )

    # What a visitor does; what the two proposals then are; how many
    # packets the company then holds; and whether the whole load is run as
    # well.
    visits: list[tuple[Callable[[], None], tuple[str, str], int, bool]] = [
        (make_as_drafted, ("approved", "pending"), 2, True),
        (reject, ("pending", "rejected"), 1, False),
        (make_with_changes, ("rejected", "pending"), 2, True),
        (make_by_hand_and_leave_the_draft, ("pending", "pending"), 2, False),
    ]
    for visit, statuses, packets, whole_load in visits:
        savepoint = transaction.savepoint_create()
        visit()
        now = stored(company_id)
        assert tuple(status for _, status in now["proposals"]) == statuses, (
            visit.__name__
        )
        assert len(now["packets"]) == packets, visit.__name__
        assert now["drafts"] == as_loaded["drafts"]
        assert run_the_steps_again(folder, whole_load) == [
            f"{FIRST[0]} {FIRST[1]}: skipped: it has a draft already",
            f"{SECOND[0]} {SECOND[1]}: skipped: it has a draft already",
        ], visit.__name__
        transaction.savepoint_rollback(savepoint)

    # The visits are undone, and the demo is as it was loaded.
    assert stored(company_id) == as_loaded
    assert_seeded(folder)


@pytest.mark.django_db
def test_a_packet_made_by_hand_before_the_steps_first_run(
    tmp_path: Path, small_demo: None
) -> None:
    """protects=a release does not fail, and drafts nothing over a person's
    work, on a copy where a visitor made the packet of one of the two
    months before the steps first ran;
    fails_when=the whole load exits other than 0, the month that has a
    packet is drafted all the same, or the other month is not;
    no_claim=the one visit tried is a packet of the first association's
    January, made by the admin; the small world.
    """
    folder = tmp_path / "world"
    assert load_demo(folder, "--steps", str(BEFORE)).exit_code == 0
    ids = read_id_map(folder)
    company_id = UUID(ids["company"])
    admin_of(folder)(
        MAKE,
        {
            "association_id": ids["associations"][FIRST[0]],
            "period": FIRST[1],
            "note": "Written by a visitor.",
        },
    )

    # The first step by itself, on a copy that has no agent of that name
    # yet: it says why it drafts nothing, and executes nothing at all.
    entries = demo.audit_entry_count(folder)
    alone = step(folder, FIRST)
    assert alone.exit_code == 0, alone.output
    assert alone.output.strip() == (
        f"{FIRST[0]} {FIRST[1]}: skipped: a packet of the month was made already"
    )
    assert demo.audit_entry_count(folder) == entries
    set_company(company_id)
    assert not Agent.objects.filter(name=AGENT).exists()

    # The whole load ends well. The first step executes nothing; the
    # second creates the agent, proposes and logs: three commands. The
    # four steps of the close desk execute after them, the two of the
    # vendors' records after those, the one of the questionnaire with a
    # return-by day after those, the two of the staff's names after it,
    # the two of who checked and what was sent after those: three commands
    # more, the packet of the first association's February recorded as
    # given, its review as ratified, and one reconciliation as reviewed;
    # the two of the inspections after those, one command for each line of
    # the file the first of them wrote; the one of the agent that
    # reads the photographs after those, an entry for each reading and
    # each proposal; the two of the owners' emails after it, one command
    # for each line of the file the first of them wrote; the one of the
    # second budget after those, one adoption; and the four of three more
    # kinds last, one command for each line of the world's second files
    # and an entry for each reading and each proposal of their round.
    ran = load_demo(folder)
    names = len((folder / "staff-names.jsonl").read_bytes().splitlines())
    assert names > 0
    assert gained(ran) == (
        MATCHINGS
        + 3
        + close_desk_commands(folder)
        + vendor_record_commands(folder)
        + RETURN_BY
        + names
        + 3
        + INSPECTIONS
        + READINGS
        + OWNER_EMAILS
        + SECOND_BUDGET
        + MORE_KINDS
    )
    set_company(company_id)
    (draft,) = BoardReportDraft.objects.select_related("period")
    assert draft.association_id == UUID(ids["associations"][SECOND[0]])
    assert draft.period.first_day.isoformat()[:7] == SECOND[1]
    assert draft.outcome == "drafted"
    assert list(
        Proposal.objects.filter(command_name=MAKE).values_list("status", flat=True)
    ) == ["pending"]
    # The steps by themselves say so, and the load after that executes
    # nothing.
    assert run_the_steps_again(folder, whole_load=True) == [
        f"{FIRST[0]} {FIRST[1]}: skipped: a packet of the month was made already",
        f"{SECOND[0]} {SECOND[1]}: skipped: it has a draft already",
    ]


@pytest.mark.django_db
def test_the_step_fails_for_a_month_that_is_not_closed(
    tmp_path: Path, small_demo: None
) -> None:
    """protects=the step says so, and fails the load, when the month it is
    to draft is not a closed month of the world;
    fails_when=the step exits 0 for a month that is not closed, or for an
    association the world does not have;
    no_claim=the cause tried is a world that is loaded and not replayed.
    """
    folder = tmp_path / "world"
    # The world loaded and nothing replayed: no association has a ledger.
    assert load_demo(folder, "--steps", "2").exit_code == 0
    company_id = UUID(read_id_map(folder)["company"])
    entries = demo.audit_entry_count(folder)

    ran = step(folder, FIRST)
    assert ran.exit_code == 1
    assert ran.output.strip() == (
        f"{FIRST[0]} {FIRST[1]}: not drafted: its ledger has no such month"
    )
    unknown = step(folder, ("assoc-999", "2025-01"))
    assert unknown.exit_code == 1
    assert unknown.output.strip() == "assoc-999 is not an association of this world"
    assert demo.audit_entry_count(folder) == entries
    set_company(company_id)
    assert not BoardReportDraft.objects.exists()
    assert not Agent.objects.filter(name=AGENT).exists()
