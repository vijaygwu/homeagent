"""The demo's two steps of who checked and what was sent, with real
commands, on the world of seed 1 at the small scale (R1-21 and R1-22 of
docs/specs/r1-who-checked-and-what-was-sent.md; hosting rule 4 of
CLAUDE.md).

A hosted copy holds what the first 64 steps loaded. Its next release runs
the whole list on that database: the 64 are found there, and the two steps
execute three commands, each as the manager the world assigns the first
association: the packet of its February, version 1, is recorded as given
to the board and its review as ratified, and the reconciliation of its
operating account for February is recorded as reviewed. Every release
after that runs the two again, on a database that visitors have used, and
they must then end well and send nothing where a record is there: a
release that fails is a deploy that fails.

Nothing is stubbed. The one thing that differs from a host is the scale:
`DEMO_STEPS` of the command's module is put in place with `--scale small`
in its first step, as server/agents/tests/test_close_demo.py does.
scripts/check_prod.sh runs the full world in the image a host runs.

Every test here is rolled back.
"""

import dataclasses
import datetime
import re
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from django.core.management import get_commands

from accounts.models import StaffUser
from actions.actor import Actor
from agents.tests.close_world import rolled_back
from audit.models import AuditEntry
from conftest import PASSWORD, executed, staff_actor
from ledger.models import BankReconciliation
from packets.models import BoardPacket
from signoffs.models import (
    AnswerSheetDelivery,
    PacketDelivery,
    PacketRatification,
    ReconciliationReview,
)
from signoffs.tests.support import GIVEN, RATIFIED, REVIEW, utc_day
from tenancy.context import set_company
from world import demo
from world.management.commands import load_demo as command
from world.tests.loading import Ran, read_id_map, read_world, run
from world.tests.test_load_demo import expected_steps

# The steps a hosted copy had run before this piece, the last of them the
# second of the staff's names (docs/specs/n1-names-and-records.md), and
# the list's length today: the two steps of the inspections
# (docs/specs/m4-7-1-inspections.md) come after this piece's two, the
# one of the agent that reads the photographs
# (docs/specs/m4-7-2-photograph-reading.md) after those, the two of
# the owners' emails (docs/specs/m4-2-1-owner-emails.md) after it, the one
# of the second budget (docs/specs/m3-4-where-the-assessments-go.md) after
# those, and the four of three more kinds
# (docs/specs/m4-7-3-three-more-kinds.md) last. Written out here, not
# taken from the code.
BEFORE = 64
ALL = 82
# Every load here stops at the list's 76th step, with `--steps 76`: the
# step after it, the drafted replies of the Owner reply agent
# (docs/specs/m4-2-2-owner-reply-agent.md), is another piece's, and
# server/world/tests/test_owner_reply_demo.py runs the whole list, also on
# a copy a visitor has used. A load that names `--steps` itself stops
# where it says.
LOADED = 76
# The association whose packet and whose reconciliation the two steps
# record for, the month, and the two steps with what follows `--dir`.
FIRST = "assoc-001"
MONTH = "2025-02"
MONTH_FIRST_DAY = datetime.date(2025, 2, 1)
PACKET_STEP = "seed_packet_signoffs"
REVIEW_STEP = "seed_reconciliation_review"
# What the first step says of how the demo's packet was given.
DEMO_METHOD = "email"
DEMO_GIVEN_TO = "The board of directors"
# The names the world's replay gives an association's two bank accounts.
OPERATING = "Operating account"
RESERVE = "Reserve account"
# The key each of the three commands is sent under, for seed 1 at the
# small scale, as the spec writes it.
KEYS = {
    GIVEN: f"world:1:small:{GIVEN}:{FIRST}:{MONTH}",
    RATIFIED: f"world:1:small:{RATIFIED}:{FIRST}:{MONTH}",
    REVIEW: f"world:1:small:{REVIEW}:{FIRST}:operating:{MONTH}",
}
# What a whole load executes after the first, apart from the steps: the two
# matchings of each of the fourteen reconciled months, once more.
MATCHINGS = 28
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
# replies and 1 setting aside.
OWNER_EMAILS = 16 + 4 + 1
# What the list's 72nd step executes on a database that does not hold it:
# one budget adopted, the world's of 2026 for the second association.
SECOND_BUDGET = 1
# What the list's last four steps leave on a database that does not hold
# them, an audit entry for each: one command for each line of the world's
# two second files, which at the small scale hold 2 documents, 5 rule
# lines, one round and its 10 photographs, and then the agent's reading of
# that round, 10 readings recorded and 6 findings proposed.
MORE_KINDS = 2 + 5 + 1 + 10 + 10 + 6
# What each step says of a record that is there.
THERE = "a record is there, so nothing was sent"
REVIEWED = "a review is there, so nothing was sent"
RECONCILED_AGAIN = "the account was reconciled again, so nothing was sent"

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


def step(name: str, folder: Path, association: str = FIRST, period: str = MONTH) -> Ran:
    """One of the two steps by itself, as `load_demo` calls it."""
    return run(name, folder, "--association", association, "--period", period)


@dataclasses.dataclass(frozen=True)
class Loaded:
    """What the two steps record for, as the database that holds the first
    64 steps has it, read here and not taken from the steps' code."""

    company_id: UUID
    association_id: UUID
    # The manager the world assigns the first association, and its admin,
    # who is the visitor.
    manager_id: UUID
    admin: Actor
    # Version 1 of the packet of February, and the UTC day it was made.
    packet_id: UUID
    made_on: datetime.date
    # The one reconciliation of each account's statement of February, and
    # the operating account's statement.
    operating_reconciliation_id: UUID
    reserve_reconciliation_id: UUID
    operating_statement_id: UUID


def loaded(folder: Path) -> Loaded:
    """Read what the first 64 steps left for the two steps to record for:
    one packet of February, made by the manager the world assigns the
    first association, and one reconciliation, the system's, of each of
    its two accounts' statements of that month. The company is left set."""
    world, ids = read_world(folder), read_id_map(folder)
    assert (world["seed"], world["scale"]) == (1, "small")
    company_id = UUID(ids["company"])
    association_id = UUID(ids["associations"][FIRST])
    # The manager the world gives the first association, by the generator's
    # rule: the first association gets the first manager.
    (manager_key,) = [
        row["staff"]
        for row in world["staff_assignments"]
        if row["association"] == FIRST
    ]
    assert manager_key == "staff-manager-1"
    roles = {row["key"]: row["role"] for row in world["staff"]}
    assert roles[manager_key] == "manager"
    (admin_key,) = [key for key, role in roles.items() if role == "admin"]
    manager_id = UUID(ids["staff"][manager_key])
    set_company(company_id)
    (packet,) = BoardPacket.objects.filter(
        association_id=association_id, period__first_day=MONTH_FIRST_DAY
    )
    assert (packet.version, packet.made_by_type, packet.made_by_id) == (
        1,
        "staff",
        manager_id,
    )
    reconciliations: dict[str, BankReconciliation] = {}
    for name in (OPERATING, RESERVE):
        (reconciliations[name],) = BankReconciliation.objects.filter(
            association_id=association_id,
            statement__bank_account__name=name,
            statement__period__first_day=MONTH_FIRST_DAY,
        )
        # The demo's own load reconciles as the system actor.
        assert reconciliations[name].reconciled_by_type == "system"
    return Loaded(
        company_id=company_id,
        association_id=association_id,
        manager_id=manager_id,
        admin=staff_actor(UUID(ids["staff"][admin_key])),
        packet_id=packet.id,
        made_on=utc_day(packet.created_at),
        operating_reconciliation_id=reconciliations[OPERATING].id,
        reserve_reconciliation_id=reconciliations[RESERVE].id,
        operating_statement_id=reconciliations[OPERATING].statement_id,
    )


def records(company_id: UUID) -> dict[str, list[tuple[Any, ...]]]:
    """Every row of the four tables the company holds, oldest first,
    without its own id and the time it was stored."""
    set_company(company_id)
    return {
        "deliveries": list(
            PacketDelivery.objects.order_by("id").values_list(
                "packet_id", "given_on", "method", "given_to", "recorded_by_id"
            )
        ),
        "ratifications": list(
            PacketRatification.objects.order_by("id").values_list(
                "packet_id", "ratified_on", "recorded_by_id"
            )
        ),
        "reviews": list(
            ReconciliationReview.objects.order_by("id").values_list(
                "reconciliation_id", "reviewed_by_id"
            )
        ),
        "sheets sent": list(
            AnswerSheetDelivery.objects.order_by("id").values_list(
                "answer_sheet_id", "sent_on", "method", "sent_to", "recorded_by_id"
            )
        ),
    }


NOTHING: dict[str, list[tuple[Any, ...]]] = {
    "deliveries": [],
    "ratifications": [],
    "reviews": [],
    "sheets sent": [],
}


def the_demos_own(held: Loaded) -> dict[str, list[tuple[Any, ...]]]:
    """What the two steps leave on a database nobody touched: one delivery
    and one ratification of version 1 of the packet, on the UTC day it was
    made, and one review of the operating account's reconciliation, each
    recorded by the manager; nothing for the reserve account, and no answer
    sheet sent."""
    return {
        "deliveries": [
            (
                held.packet_id,
                held.made_on,
                DEMO_METHOD,
                DEMO_GIVEN_TO,
                held.manager_id,
            )
        ],
        "ratifications": [(held.packet_id, held.made_on, held.manager_id)],
        "reviews": [(held.operating_reconciliation_id, held.manager_id)],
        "sheets sent": [],
    }


def sent(company_id: UUID) -> dict[str, list[tuple[Any, ...]]]:
    """What was sent under each of the three keys: for each command, the
    audit entries under its key, each as its command, how it ended and who
    called."""
    set_company(company_id)
    return {
        name: list(
            AuditEntry.objects.filter(idempotency_key=key)
            .order_by("id")
            .values_list("command_name", "outcome", "actor_type", "actor_id")
        )
        for name, key in KEYS.items()
    }


NOTHING_SENT: dict[str, list[tuple[Any, ...]]] = {GIVEN: [], RATIFIED: [], REVIEW: []}


def test_the_two_steps_follow_the_64_and_stand_before_the_inspections() -> None:
    """protects=R1-21: a copy that holds what the first 64 steps loaded
    gains the records of who checked and what was sent at its next load,
    after its staff are named, since the two steps come after;
    fails_when=the list holds another number of steps than 82, the two
    steps are missing, stand before the two of the staff's names or
    anywhere but directly after the 64, as the 65th and the 66th, with
    another number of steps than eleven after them, are given another
    association or another month than February 2025 of `assoc-001`, write
    a report or take `--expect-replay`, one of the 64 before them is
    changed, moved or renumbered, or `manage.py` has no such command in
    the app `signoffs`;
    no_claim=the list alone: the tests below run it. The 64 are held to
    the list world/tests/test_load_demo.py writes out, which is the list
    `main` held when this piece's branch was cut. The two steps after
    these two, of the inspections, are held by
    `test_the_two_steps_follow_the_66_and_stand_before_the_readings` of
    world/tests/test_inspections_demo.py, the one after those, of the
    agent's reading of the photographs, by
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
    month = ["--dir", str(folder), "--association", FIRST, "--period", MONTH]
    # The two after the 64, and before the eleven steps that follow them.
    assert lines[BEFORE : BEFORE + 2] == [
        (PACKET_STEP, month, None),
        (REVIEW_STEP, month, None),
    ]
    assert len(lines[BEFORE + 2 :]) == 16
    # The 64 before them are as they were, the two of the staff's names
    # the 63rd and the 64th.
    assert len(expected_steps(folder)) == ALL
    assert [(name, arguments) for name, arguments, _ in lines[:BEFORE]] == (
        expected_steps(folder)[:BEFORE]
    )
    assert [name for name, _, _ in lines[BEFORE - 2 : BEFORE]] == [
        "build_staff_names",
        "load_staff_names",
    ]
    names = [name for name, _, _ in lines]
    assert (names.count(PACKET_STEP), names.count(REVIEW_STEP)) == (1, 1)
    # The packet is made before it is recorded as given, and the month is
    # reconciled before its reconciliation is recorded as reviewed.
    assert names.index("make_packet") < names.index(PACKET_STEP)
    assert lines[names.index("make_packet")][1] == month
    assert lines[7] == ("reconcile_month", month, None)
    # Neither step is held to a replay, and neither writes a report: each
    # sends nothing where a record is there.
    for the_step in demo.DEMO_STEPS[BEFORE : BEFORE + 2]:
        assert not the_step.takes_expect_replay
        assert the_step.report is None
        assert the_step.arguments == (
            "--dir",
            demo.FOLDER,
            "--association",
            FIRST,
            "--period",
            MONTH,
        )
    commands = get_commands()
    assert (commands[PACKET_STEP], commands[REVIEW_STEP]) == ("signoffs", "signoffs")


@pytest.mark.django_db
def test_the_demo_gains_the_three_records_once(
    tmp_path: Path, small_demo: None
) -> None:
    """protects=R1-21: a hosted copy that holds what the first 64 steps
    loaded gains three rows at its next load, the demo's packet recorded
    as given to the board and its review as ratified, and the operating
    account's reconciliation of that month as reviewed, each by the
    manager the world assigns the association; and the release after that
    sends nothing;
    fails_when=the two steps fail on the 64's database, execute another
    number of commands than three, send one as the system actor or as
    another person than that manager, under another key than the spec
    writes, record for another packet, another day than the UTC day the
    packet was made, another way or another text of to whom, review the
    reserve account's reconciliation, record that an answer sheet was
    sent, or a later load or a step run alone sends any command or exits
    other than 0;
    no_claim=seed 1 at the small scale, in one process; the full world, a
    new process and a new disk for each load are scripts/check_prod.sh's;
    the demo holds no answer sheet, so nothing of a sheet is recorded.
    """
    folder = tmp_path / "world"

    # 1. What a hosted copy holds today: the first 64 steps and nothing
    # more. The packet and the two reconciliations are there, and no row of
    # the four tables.
    ran = load_demo(folder, "--steps", str(BEFORE))
    assert ran.exit_code == 0, ran.output
    assert ran.output.splitlines()[-1].startswith(
        f"load_demo: the first {BEFORE} of {ALL} steps ran; "
    )
    held = loaded(folder)
    assert records(held.company_id) == NOTHING
    assert sent(held.company_id) == NOTHING_SENT

    # 2. The next release: the whole list on that database. The 64 are
    # found there, but for the matchings; the two steps execute three
    # commands, the two of the inspections after them one for each
    # line of the file the first of them wrote, the one of the agent
    # that reads the photographs leaves an entry for each reading and each
    # proposal, the two of the owners' emails execute one command for
    # each line of the file the first of them wrote, the one of the second
    # budget adopts one budget, and the four of three more kinds execute
    # one command for each line of the world's second files and leave an
    # entry for each reading and each proposal of their round. The load is
    # not run under `--expect-replay`: a list whose 68th, 71st, 74th and
    # 75th steps write a
    # report cannot be a replay on a copy that does not hold those steps.
    # The exact sum holds in the flag's place that no loader, replay,
    # budget's adoption or document executed a command, since every
    # command writes one audit entry.
    ran = load_demo(folder)
    assert gained(ran) == (
        MATCHINGS
        + 3
        + INSPECTIONS
        + READINGS
        + OWNER_EMAILS
        + SECOND_BUDGET
        + MORE_KINDS
    )
    said = ran.output.splitlines()
    month = f"--dir {folder} --association {FIRST} --period {MONTH}"
    assert said[-13:-11] == [
        f"load_demo: step 65 ({PACKET_STEP}) of {ALL}: {month}",
        f"load_demo: step 66 ({REVIEW_STEP}) of {ALL}: {month}",
    ]
    assert said[-1] == (
        f"load_demo: the first {LOADED} of {ALL} steps ran; the company gained "
        f"{MATCHINGS + 3 + INSPECTIONS + READINGS + OWNER_EMAILS + SECOND_BUDGET + MORE_KINDS} "
        "audit entries"
    )
    # Three rows: the packet's two and one review, of the operating
    # account's reconciliation. The reserve account's has none.
    as_loaded = the_demos_own(held)
    assert records(held.company_id) == as_loaded
    assert not ReconciliationReview.objects.filter(
        reconciliation_id=held.reserve_reconciliation_id
    ).exists()
    # One call under each of the three keys, each carried out as the
    # manager, and none as the system actor.
    by_the_manager = ("executed", "staff", held.manager_id)
    assert sent(held.company_id) == {
        GIVEN: [(GIVEN, *by_the_manager)],
        RATIFIED: [(RATIFIED, *by_the_manager)],
        REVIEW: [(REVIEW, *by_the_manager)],
    }
    assert StaffUser.objects.get(pk=held.manager_id).role == "manager"
    # The packet and the reconciliations are as they were.
    assert loaded(folder) == held

    # 3. The release after that executes nothing at all, and the three
    # rows are the only ones; and so does each step by itself, which says
    # why it sent nothing.
    assert gained(load_demo(folder, "--expect-replay", "--expect-entries", "0")) == 0
    assert records(held.company_id) == as_loaded
    entries = demo.audit_entry_count(folder)
    alone = step(PACKET_STEP, folder)
    assert alone.exit_code == 0, alone.output
    assert alone.output.splitlines() == [
        f"{FIRST} {MONTH}: {GIVEN}: {THERE}",
        f"{FIRST} {MONTH}: {RATIFIED}: {THERE}",
    ]
    alone = step(REVIEW_STEP, folder)
    assert alone.exit_code == 0, alone.output
    assert alone.output.splitlines() == [
        f"{FIRST} {MONTH} operating: {REVIEW}: {REVIEWED}"
    ]
    assert demo.audit_entry_count(folder) == entries
    assert records(held.company_id) == as_loaded
    assert {name: len(calls) for name, calls in sent(held.company_id).items()} == {
        GIVEN: 1,
        RATIFIED: 1,
        REVIEW: 1,
    }


@pytest.mark.django_db
def test_the_seeds_leave_a_visitors_records(tmp_path: Path, small_demo: None) -> None:
    """protects=R1-22: no release fails at the two steps, or records
    anything beside a visitor's record, because of what a visitor did
    before the steps first ran: a visitor's delivery, ratification and
    review stand alone, a reconciliation a visitor made again is left with
    no review, and the records are still version 1's where a visitor made
    version 2;
    fails_when=a whole load exits other than 0, or sends a command for a
    record that is there, on a copy where a visitor recorded a delivery of
    the demo's packet, a ratification of it and a review of the operating
    account's reconciliation; or stores a review, or fails, where a
    visitor reconciled that account again; or records for version 2 where
    a visitor made one; or a step sends its second command where only the
    first record is there, or the other way round; or a step exits 0 when
    a call it sends does not end `executed`;
    no_claim=seed 1 at the small scale, in one process, each visit undone
    before the next; the visitor is the world's admin, and the commands
    are called as the pages call them, not through a browser; a
    reconciliation whose figures are no longer the books' is not tried:
    the demo's February is closed, and nothing posts into a closed month;
    the call that does not end `executed` is one of a manager who is no
    longer active.
    """
    folder = tmp_path / "world"
    ran = load_demo(folder, "--steps", str(BEFORE))
    assert ran.exit_code == 0, ran.output
    held = loaded(folder)
    company_id = held.company_id
    assert records(company_id) == NOTHING
    admin = held.admin
    admin_id = admin.id
    assert admin_id is not None and admin_id != held.manager_id
    day = held.made_on.isoformat()
    # The delivery a visitor records, as its row then reads: at a meeting,
    # where the demo's own is by email.
    by_the_visitor = (
        held.packet_id,
        held.made_on,
        "meeting",
        "The five directors",
        admin_id,
    )

    def given_by_the_visitor() -> None:
        executed(
            GIVEN,
            {
                "board_packet_id": str(held.packet_id),
                "given_on": day,
                "method": "meeting",
                "given_to": "The five directors",
            },
            admin,
        )

    def ratified_by_the_visitor() -> None:
        executed(
            RATIFIED,
            {"board_packet_id": str(held.packet_id), "ratified_on": day},
            admin,
        )

    def whole_load() -> int:
        """A whole load on the database as it is, which holds the 64 and
        not the two steps of the inspections nor the one of the agent's
        reading after them nor the two of the owners' emails after it nor
        the one of the second budget nor the four of three more kinds
        after those: it
        ends well, and what the company gained is
        returned. It is not run under `--expect-replay`: the list's 68th
        step writes a report and executes its commands on such a copy, the
        69th leaves its entries, the 71st writes a report and executes
        its commands too, and so do the 74th and the 75th, after which the
        76th leaves its entries. The exact sum each caller holds the
        load to is what
        shows that no loader, replay, budget's adoption or document
        executed a command, since every command writes one audit entry.
        The company is set again."""
        count = gained(load_demo(folder))
        set_company(company_id)
        return count

    # A visitor recorded all three before the steps first ran: the load
    # ends well and sends nothing for them, and the visitor's rows are the
    # only ones.
    with rolled_back(company_id):
        given_by_the_visitor()
        ratified_by_the_visitor()
        executed(
            REVIEW,
            {"reconciliation_id": str(held.operating_reconciliation_id)},
            admin,
        )
        visited = {
            "deliveries": [by_the_visitor],
            "ratifications": [(held.packet_id, held.made_on, admin_id)],
            "reviews": [(held.operating_reconciliation_id, admin_id)],
            "sheets sent": [],
        }
        assert records(company_id) == visited
        assert whole_load() == (
            MATCHINGS
            + INSPECTIONS
            + READINGS
            + OWNER_EMAILS
            + SECOND_BUDGET
            + MORE_KINDS
        )
        assert records(company_id) == visited
        assert sent(company_id) == NOTHING_SENT
        # And each step by itself says so.
        assert step(PACKET_STEP, folder).output.splitlines() == [
            f"{FIRST} {MONTH}: {GIVEN}: {THERE}",
            f"{FIRST} {MONTH}: {RATIFIED}: {THERE}",
        ]
        assert step(REVIEW_STEP, folder).output.splitlines() == [
            f"{FIRST} {MONTH} operating: {REVIEW}: {REVIEWED}"
        ]
        assert records(company_id) == visited
    assert records(company_id) == NOTHING

    # A visitor reconciled the operating account again: the demo's own
    # reconciliation is no longer the statement's latest. The load ends
    # well, records the packet's two and stores no review.
    with rolled_back(company_id):
        again = UUID(
            executed(
                "reconcile_bank_account",
                {"statement_id": str(held.operating_statement_id)},
                admin,
            )["reconciliation_id"]
        )
        assert again != held.operating_reconciliation_id
        assert whole_load() == (
            MATCHINGS
            + 2
            + INSPECTIONS
            + READINGS
            + OWNER_EMAILS
            + SECOND_BUDGET
            + MORE_KINDS
        )
        after = records(company_id)
        assert after["reviews"] == []
        assert (after["deliveries"], after["ratifications"]) == (
            the_demos_own(held)["deliveries"],
            the_demos_own(held)["ratifications"],
        )
        assert sent(company_id)[REVIEW] == []
        said = step(REVIEW_STEP, folder)
        assert said.exit_code == 0, said.output
        assert said.output.splitlines() == [
            f"{FIRST} {MONTH} operating: {REVIEW}: {RECONCILED_AGAIN}"
        ]
        assert records(company_id)["reviews"] == []
        # The visitor's reconciliation is there, the latest of two.
        assert list(
            BankReconciliation.objects.filter(statement_id=held.operating_statement_id)
            .order_by("id")
            .values_list("id", flat=True)
        ) == [held.operating_reconciliation_id, again]
    assert records(company_id) == NOTHING

    # A visitor made version 2 of the packet: the records are version 1's.
    with rolled_back(company_id):
        second = executed(
            "make_board_packet",
            {
                "association_id": str(held.association_id),
                "period": MONTH,
                "note": "A second version, made by a visitor.",
            },
            admin,
        )
        assert second["version"] == 2
        assert whole_load() == (
            MATCHINGS
            + 3
            + INSPECTIONS
            + READINGS
            + OWNER_EMAILS
            + SECOND_BUDGET
            + MORE_KINDS
        )
        assert records(company_id) == the_demos_own(held)
        assert not PacketDelivery.objects.filter(
            packet_id=second["board_packet_id"]
        ).exists()
        assert not PacketRatification.objects.filter(
            packet_id=second["board_packet_id"]
        ).exists()
    assert records(company_id) == NOTHING

    # A visitor recorded one of the packet's two and not the other: the
    # step sends the one that is missing, and nothing for the one that is
    # there.
    with rolled_back(company_id):
        ratified_by_the_visitor()
        said = step(PACKET_STEP, folder)
        assert said.exit_code == 0, said.output
        assert said.output.splitlines() == [
            f"{FIRST} {MONTH}: {GIVEN} ended executed",
            f"{FIRST} {MONTH}: {RATIFIED}: {THERE}",
        ]
        set_company(company_id)
        after = records(company_id)
        assert after["deliveries"] == the_demos_own(held)["deliveries"]
        assert after["ratifications"] == [(held.packet_id, held.made_on, admin_id)]
    with rolled_back(company_id):
        given_by_the_visitor()
        said = step(PACKET_STEP, folder)
        assert said.exit_code == 0, said.output
        assert said.output.splitlines() == [
            f"{FIRST} {MONTH}: {GIVEN}: {THERE}",
            f"{FIRST} {MONTH}: {RATIFIED} ended executed",
        ]
        set_company(company_id)
        after = records(company_id)
        assert after["deliveries"] == [by_the_visitor]
        assert after["ratifications"] == the_demos_own(held)["ratifications"]
    assert records(company_id) == NOTHING

    # A call that does not end `executed` fails the step: here the manager
    # is no longer active, so each of the two steps is refused its first
    # command, exits 1 with that one line, and stores nothing.
    with rolled_back(company_id):
        StaffUser.objects.filter(pk=held.manager_id).update(is_active=False)
        refused = step(PACKET_STEP, folder)
        assert refused.exit_code == 1
        assert refused.output.splitlines() == [
            f"{FIRST} {MONTH}: {GIVEN} ended denied_permission (forbidden)"
        ]
        refused = step(REVIEW_STEP, folder)
        assert refused.exit_code == 1
        assert refused.output.splitlines() == [
            f"{FIRST} {MONTH} operating: {REVIEW} ended denied_permission (forbidden)"
        ]
        assert records(company_id) == NOTHING
    # The visits are undone, and the copy holds what the 64 left.
    assert records(company_id) == NOTHING
    assert loaded(folder) == held


@pytest.mark.django_db
def test_a_step_fails_where_there_is_nothing_to_record_for(
    tmp_path: Path, small_demo: None
) -> None:
    """protects=each step says so in one line, and fails the load, where
    the month has no packet or the operating account no reconciliation of
    the month, and for an association or a month it cannot read;
    fails_when=a step exits 0 with nothing to record for, prints more than
    its one line, or sends a command;
    no_claim=the cause tried is a world that is loaded and not replayed.
    """
    folder = tmp_path / "world"
    # The world loaded and nothing replayed: no association has a ledger,
    # a packet or a reconciliation.
    assert load_demo(folder, "--steps", "2").exit_code == 0
    company_id = UUID(read_id_map(folder)["company"])
    entries = demo.audit_entry_count(folder)

    ran = step(PACKET_STEP, folder)
    assert ran.exit_code == 1
    assert ran.output.splitlines() == [
        f"{FIRST} {MONTH}: the month has no board packet, so nothing was recorded"
    ]
    ran = step(REVIEW_STEP, folder)
    assert ran.exit_code == 1
    assert ran.output.splitlines() == [
        (
            f"{FIRST} {MONTH}: the operating account has no reconciliation of the "
            "month, so nothing was recorded"
        )
    ]
    for name in (PACKET_STEP, REVIEW_STEP):
        unknown = step(name, folder, association="assoc-999")
        assert unknown.exit_code == 1
        assert unknown.output.strip() == (
            "assoc-999 is not an association of this world"
        )
        no_month = step(name, folder, period="2025-13")
        assert no_month.exit_code == 1
        assert no_month.output.strip() == "'2025-13' is not a month written YYYY-MM"
    assert demo.audit_entry_count(folder) == entries
    assert records(company_id) == NOTHING
