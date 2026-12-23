"""The demo's forty steps after its twelve, with real commands, on the
world of seed 1 at the small scale (H2-1 to H2-4 and H2-6 of
docs/specs/h2-demo-year-and-packet.md).

A hosted copy holds what the first twelve steps loaded. Its next release
runs the whole list on that database: the twelve are found there, and the
forty execute. This test does the same in one process: `load_demo --steps
12`, then `load_demo` three times, then it reads the database, and then
it approves the invoice that waits in the inbox, which is dated in the
first association's March.

Nothing is stubbed. The one thing that differs from a host is the scale:
`DEMO_STEPS` of the command's module is put in place with `--scale small`
in its first step, so that step 1 generates the small world. No option and
no variable names a scale. scripts/check_prod.sh runs the full world in
the image a host runs.
"""

import dataclasses
import datetime
import re
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest

from actions.models import Proposal
from agents.models import InboundEmail, InvoiceCoding
from conftest import PASSWORD, run_command, staff_actor
from ledger.models import (
    Budget,
    FiscalYearClose,
    Fund,
    JournalEntry,
    Period,
    VendorBill,
)
from packets.models import BoardPacket
from tenancy.context import set_company
from world import demo
from world.management.commands import load_demo as command
from world.tests.loading import Json, Ran, read_id_map, read_world, run
from world.tests.replaying import (
    SET_UP_COMMANDS,
    money_events,
    read_events,
    reconcile_commands,
)

# The association with two closed months, the inbox's invoice and the
# packet, and the one with the closed year. Written out here, not taken
# from the code.
FIRST = "assoc-001"
SECOND = "assoc-002"
# The association whose January waits at the close desk
# (docs/specs/m4-5-1-close-desk.md).
THIRD = "assoc-003"
MONTHS_2025 = [f"2025-{month:02d}" for month in range(1, 13)]
MONTHS_2026 = [f"2026-{month:02d}" for month in range(1, 13)]
# The steps a hosted copy had run before this piece, and all the list
# has: this piece's forty, after them the one of the lender
# questionnaires (docs/specs/m4-6-lender-questionnaire.md), and after it
# the two of the drafted board reports
# (docs/specs/m4-4-board-report-agent.md), and after those the four of the
# close desk (docs/specs/m4-5-1-close-desk.md), and after those the two of
# the vendors' records (docs/specs/v2-vendor-records.md), and after them
# the one of the questionnaire with a return-by day
# (docs/specs/w1-when-it-is-due.md), and after it the two of the staff's
# names (docs/specs/n1-names-and-records.md), and after them the two of
# who checked and what was sent
# (docs/specs/r1-who-checked-and-what-was-sent.md), and after those the
# two of the inspections (docs/specs/m4-7-1-inspections.md), and after
# those the one of the agent that reads the photographs
# (docs/specs/m4-7-2-photograph-reading.md), and after it the two of the
# owners' emails (docs/specs/m4-2-1-owner-emails.md), and after them the
# one of the second budget (docs/specs/m3-4-where-the-assessments-go.md),
# and after it the four of three more kinds
# (docs/specs/m4-7-3-three-more-kinds.md).
BEFORE = 12
ALL = 82
# Every load here stops at the list's 76th step, with `--steps 76`: the
# step after it, the drafted replies of the Owner reply agent
# (docs/specs/m4-2-2-owner-reply-agent.md), is another piece's, and
# server/world/tests/test_owner_reply_demo.py runs the whole list, also on
# a copy a visitor has used. A load that names `--steps` itself stops
# where it says.
LOADED = 76
# What the lender questionnaires' step executes on a database that does
# not hold it: two questionnaires taken in, the agent created, a draft
# proposed and logged.
QUESTIONNAIRES = 5
# What the two steps of the board reports execute there: the agent created,
# and for each of the two months the packet proposed and the draft logged.
REPORTS = 5
# What the step of the questionnaire with a return-by day executes there:
# one questionnaire taken in, and nothing drafted.
RETURN_BY = 1
# What the two steps of the inspections execute there: one command for
# each line of the file the first of them writes beside the world, which
# at the small scale holds 8 rule lines, 2 rounds, 200 photographs, 16
# findings, 15 notices and 2 closings.
INSPECTIONS = 8 + 2 + 200 + 16 + 15 + 2
# What the step of the agent that reads the photographs leaves there, an
# audit entry for each: the Inspection agent is made, 98 readings are
# recorded, 7 findings and 6 closings are proposed, and the 6 closings are
# recorded as proposed. And the proposals it leaves waiting.
READINGS = 1 + 98 + 7 + 6 + 6
READINGS_WAIT = ["close_violation"] * 6 + ["record_inspection_finding"] * 7
# What the two steps of the owners' emails execute there: one command for
# each line of the file the first of them writes beside the world, which
# at the small scale holds 16 owners' emails, 4 replies and 1 setting
# aside. None of them leaves a proposal.
OWNER_EMAILS = 16 + 4 + 1
# What the step of the second budget executes there: one budget adopted,
# the world's of 2026 for the second association.
SECOND_BUDGET = 1
# What the four steps of three more kinds leave there, an audit entry for
# each: one command for each line of the world's two second files, which
# at the small scale hold 2 documents, 5 rule lines, one round and its 10
# photographs, and then the agent's reading of that round, 10 readings
# recorded and 6 findings proposed. And the proposals they leave waiting.
MORE_KINDS = 2 + 5 + 1 + 10 + 10 + 6
MORE_KINDS_WAIT = ["record_inspection_finding"] * 6
# The world's second file of documents, as the check is given it once the
# 74th step has loaded it.
ALSO = ("--also", "documents-2.jsonl")
# The seven steps of the month that waits at the close desk, as the
# proposals that wait name their commands, sorted.
CLOSE_STEPS = [
    "close_period",
    "match_bank_statement",
    "match_bank_statement",
    "reconcile_bank_account",
    "reconcile_bank_account",
    "record_bank_item",
    "record_bank_item",
]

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


def months(association_id: str, status: str) -> list[str]:
    """The months of an association's ledger that have that status, in
    order, written YYYY-MM."""
    return [
        first_day.isoformat()[:7]
        for first_day in Period.objects.filter(
            association_id=association_id, status=status
        )
        .order_by("first_day")
        .values_list("first_day", flat=True)
    ]


def packets() -> list[tuple[Any, ...]]:
    """Every board packet of the company that is set."""
    return [
        (
            str(packet.association_id),
            packet.period.first_day.isoformat()[:7],
            packet.version,
            packet.note,
            packet.made_by_type,
            None if packet.made_by_id is None else str(packet.made_by_id),
        )
        for packet in BoardPacket.objects.select_related("period").order_by(
            "created_at", "id"
        )
    ]


def year_commands(events: list[Json]) -> int:
    """How many commands the second association's year takes when none of
    it is in the database, counted from the events alone: the ledger and
    its two bank accounts, one command for each money event of 2025, the
    budget, each month's statements taken in, matched and reconciled with
    its fees and interest recorded, the twelve closes, the months of 2026
    opened and the year closed."""
    return (
        SET_UP_COMMANDS
        + len(money_events(events, SECOND, "2025-12-31"))
        + 1
        + sum(reconcile_commands(events, SECOND, period) for period in MONTHS_2025)
        + 12
        + 2
    )


def close_desk_commands(events: list[Json]) -> int:
    """How many commands the four steps of the close desk execute on a
    database that does not hold them, counted from the events alone: the
    third association's ledger and its two bank accounts, one command for
    each of its money events of January 2025, the budget, the two
    statements taken in, the agent created, the seven steps proposed and
    the preparation logged."""
    return (
        SET_UP_COMMANDS
        + len(money_events(events, THIRD, "2025-01-31"))
        + 1
        + 2
        + 1
        + len(CLOSE_STEPS)
        + 1
    )


def vendor_record_commands(folder: Path) -> int:
    """How many commands the two steps of the vendors' records execute on a
    database that does not hold them: one for each line of the file the
    first of the two writes beside the world, counted here from the file."""
    lines = (folder / "vendor-records.jsonl").read_bytes().splitlines()
    assert len(lines) > 90
    return len(lines)


def staff_name_commands(folder: Path) -> int:
    """How many commands the two steps of the staff's names execute on a
    database that does not hold them: one for each line of the file the
    first of the two writes beside the world, counted here from the file."""
    lines = (folder / "staff-names.jsonl").read_bytes().splitlines()
    assert len(lines) > 0
    return len(lines)


def verify(command_name: str, folder: Path, *flags: str) -> None:
    ran = run(command_name, folder, *flags)
    assert ran.exit_code == 0, ran.output


@pytest.mark.django_db
def test_a_database_that_holds_the_twelve_gains_the_year_and_the_packet(
    tmp_path: Path, small_demo: None
) -> None:
    """protects=a hosted copy that holds what the first twelve steps loaded
    gains the closed year and the packet at its next load, loads nothing at
    the loads after it, and a visitor can still approve the invoice that
    waits in the inbox;
    fails_when=a step of the forty fails on the twelve's database, a month
    of the second association stays open, its year is not closed, the
    packet is another association's, another month's, the system's, has a
    note or gets a second version, a later load executes anything but the
    matchings, what the twelve left is changed, or the first association's
    March is closed;
    no_claim=seed 1 at the small scale, in one process; the full world, a
    new process and a new disk for each load are scripts/check_prod.sh's.
    """
    folder = tmp_path / "world"

    # 1. What a hosted copy holds today: the first twelve steps and nothing
    # more.
    ran = load_demo(folder, "--steps", str(BEFORE))
    twelve = gained(ran)
    assert ran.output.splitlines()[-1].startswith(
        f"load_demo: the first {BEFORE} of {ALL} steps ran; "
    )
    world = read_world(folder)
    assert (world["seed"], world["scale"]) == (1, "small")
    ids = read_id_map(folder)
    events = read_events(folder)
    first, second = ids["associations"][FIRST], ids["associations"][SECOND]
    # The manager the world gives the first association, by the generator's
    # rule: the first association gets the first manager.
    (manager_key,) = [
        row["staff"]
        for row in world["staff_assignments"]
        if row["association"] == FIRST
    ]
    assert manager_key == "staff-manager-1"
    manager_id = ids["staff"][manager_key]

    set_company(UUID(ids["company"]))
    assert months(first, "closed") == ["2025-01", "2025-02"]
    assert not Fund.objects.filter(association_id=second).exists()
    assert packets() == []
    first_entries = JournalEntry.objects.filter(association_id=first).count()
    assert first_entries > 0

    # 2. The next release: the whole list on that database. The twelve are
    # found there, but for the four matchings of their two months, which
    # execute once more and match nothing; the forty execute, the step of
    # the lender questionnaires after them, the two of the drafted board
    # reports after that, the four of the close desk after those, the two
    # of the vendors' records after them, the one of the questionnaire
    # with a return-by day after those, the two of the staff's names
    # after it, the two of who checked and what was sent after those,
    # which execute three commands: the packet recorded as given, its
    # review as ratified, and one reconciliation as reviewed, the two
    # of the inspections after those, which execute one command for each
    # line of the file the first of them wrote, the one of the agent
    # that reads the photographs after those, which leaves an entry for
    # each reading and each proposal, the two of the owners' emails
    # after it, which execute one command for each line of the file the
    # first of them wrote, the one of the second budget after them, which
    # adopts one budget, and the four of three more kinds last, which
    # execute one command for each line of the world's second files and
    # leave an entry for each reading and each proposal of their round.
    upgrade = gained(load_demo(folder))
    assert upgrade == (
        4
        + year_commands(events)
        + 1
        + QUESTIONNAIRES
        + REPORTS
        + close_desk_commands(events)
        + vendor_record_commands(folder)
        + RETURN_BY
        + staff_name_commands(folder)
        + 3
        + INSPECTIONS
        + READINGS
        + OWNER_EMAILS
        + SECOND_BUDGET
        + MORE_KINDS
    )
    set_company(UUID(ids["company"]))
    the_packet = [(first, "2025-02", 1, None, "staff", manager_id)]
    assert packets() == the_packet

    # 3. The release after that executes the two matchings of each of the
    # second association's twelve months, as the first association's
    # executed above, and no command else: every report says so.
    assert gained(load_demo(folder, "--expect-replay")) == 24
    assert packets() == the_packet

    # 4. And the one after that executes nothing at all.
    assert gained(load_demo(folder, "--expect-replay", "--expect-entries", "0")) == 0
    assert packets() == the_packet
    # The first load loaded the company, so the line's number is not one
    # that every load prints.
    assert twelve > 24

    # H2-1. The second association: twelve closed months, the year closed,
    # the months of 2026 open, and the product's own checks of December
    # and of the year end.
    set_company(UUID(ids["company"]))
    assert months(second, "closed") == MONTHS_2025
    assert months(second, "open") == MONTHS_2026
    (closed_year,) = FiscalYearClose.objects.filter(association_id=second)
    assert (closed_year.first_month, closed_year.last_day) == (
        datetime.date(2025, 1, 1),
        datetime.date(2025, 12, 31),
    )
    assert closed_year.closing_entry is not None
    assert closed_year.closing_entry.entry_date == datetime.date(2026, 1, 1)
    december = ("--association", SECOND, "--period", "2025-12")
    verify("verify_ledger", folder, *december, "--expect-replay")
    verify("verify_statements", folder, *december)
    verify("verify_year_end", folder, "--association", SECOND, "--year", "2025")

    # H2-2. The first association has what the twelve left: January and
    # February closed and every other month open, March among them, no
    # year closed, the budget adopted, the same entries in its books, and
    # the books, the statements and the documents as the files give them.
    set_company(UUID(ids["company"]))
    assert months(first, "closed") == ["2025-01", "2025-02"]
    assert months(first, "open") == MONTHS_2025[2:]
    assert not FiscalYearClose.objects.filter(association_id=first).exists()
    assert list(
        Budget.objects.filter(association_id=first).values_list(
            "first_month", flat=True
        )
    ) == [datetime.date(2025, 1, 1)]
    assert JournalEntry.objects.filter(association_id=first).count() == first_entries
    for period in ("2025-01", "2025-02"):
        month = ("--association", FIRST, "--period", period)
        verify("verify_ledger", folder, *month, "--expect-replay")
        verify("verify_statements", folder, *month)
    # The documents of both files: the 74th step loaded the world's second
    # file, and the check holds the database to the files it is named.
    verify("verify_documents", folder, *ALSO, "--expect-replay")
    # The three emails, and the one invoice that waits. One proposal more
    # waits since the lender questionnaires' step: the draft of the first
    # association's questionnaire, which
    # agents/tests/test_lender_demo.py looks at. And two more since the
    # steps of the drafted board reports: the packets of the first
    # association's January and of the second one's December, which
    # agents/tests/test_report_demo.py looks at. And seven more since the
    # steps of the close desk: the steps that close the third
    # association's January, which agents/tests/test_close_demo.py looks
    # at. And thirteen more since the step of the agent that reads the
    # photographs: seven findings and six closings, which
    # agents/tests/test_photograph_readings_demo.py looks at. And six
    # more since the steps of three more kinds: the findings that agent
    # proposed on the round of the world's second file, which
    # agents/tests/test_more_kinds_seed.py looks at.
    set_company(UUID(ids["company"]))
    assert sorted(InboundEmail.objects.values_list("source_key", flat=True)) == [
        "demo:1",
        "demo:2",
        "demo:3",
    ]
    assert sorted(
        Proposal.objects.filter(status="pending").values_list("command_name", flat=True)
    ) == sorted(
        [
            "finalize_lender_questionnaire",
            "make_board_packet",
            "make_board_packet",
            "record_vendor_invoice",
            *CLOSE_STEPS,
            *READINGS_WAIT,
            *MORE_KINDS_WAIT,
        ]
    )
    (pending,) = Proposal.objects.filter(
        status="pending", command_name="record_vendor_invoice"
    )
    # And exactly one packet in the whole company: February 2025 of the
    # first association, version 1, with no note, made by its manager.
    assert packets() == the_packet

    # H2-6. A visitor approves the invoice that waits: the proposal is the
    # one the first email was coded to, and the bill it records is dated in
    # the first association's March, which is open.
    email = InboundEmail.objects.get(source_key="demo:1")
    coding = InvoiceCoding.objects.get(email_id=email.id)
    assert coding.proposal_id == pending.id
    assert pending.association_id == UUID(first)
    assert pending.command_name == "record_vendor_invoice"
    outcome = run_command(
        "approve_proposal",
        {"proposal_id": str(pending.id)},
        staff_actor(UUID(manager_id)),
    )
    assert (outcome.outcome, outcome.error_code) == ("executed", None), outcome
    bill = VendorBill.objects.get(association_id=first, invoice_number="DEMO-0001")
    assert bill.invoice_date == datetime.date(2025, 3, 10)
    assert bill.entry.entry_date == datetime.date(2025, 3, 10)
    # No invoice waits any more; the questionnaire's draft still does, and
    # so do the two drafted board reports, the seven steps of the close
    # and the nineteen proposals of the agent that reads the photographs,
    # thirteen of the round of March and six of the round of May.
    assert sorted(
        Proposal.objects.filter(status="pending").values_list("command_name", flat=True)
    ) == sorted(
        [
            "finalize_lender_questionnaire",
            "make_board_packet",
            "make_board_packet",
            *CLOSE_STEPS,
            *READINGS_WAIT,
            *MORE_KINDS_WAIT,
        ]
    )
    assert months(first, "closed") == ["2025-01", "2025-02"]
