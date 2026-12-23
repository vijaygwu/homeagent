"""manage.py load_demo: the demo's commands in order, the company found
again on a new disk, the two flags the check script holds a load to
(H1-7), and the option that runs the first steps alone (H2-7).

The commands are stubs here: each is recorded and not run, and a test
says what one of them does in its place. scripts/check_prod.sh runs the
real ones, and test_demo_year_and_packet.py runs them on the small world.
The folder holds the tiny world of the loader's tests, of one association
and two staff members.
"""

import json
from collections.abc import Callable
from io import StringIO
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.core.management import call_command, get_commands
from django.core.management.base import CommandError
from django.db import OperationalError, ProgrammingError, transaction

from accounts.bootstrap import create_company
from accounts.models import StaffUser
from actions.actor import Actor
from actions.execute import execute
from actions.tests.world import table_counts
from audit.models import AuditEntry
from conftest import PASSWORD
from tenancy.context import set_company
from world import demo
from world.loader import ID_MAP_FILE, entity_steps, idempotency_key, payload_for
from world.management.commands import load_demo as command
from world.tests.loading import (
    Ran,
    load,
    read_json,
    tiny_dir,
    tiny_world,
    write_world_file,
)

# The first staff email of the tiny world, as of the full one.
FIRST_EMAIL = "admin@example.com"
LOAD_REPORT = "load-report.json"
REPLAY_REPORT = "replay-report.json"
DOCUMENTS_REPORT = "documents-report.json"
VENDOR_RECORDS_REPORT = "vendor-records-report.json"
STAFF_NAMES_REPORT = "staff-names-report.json"
INSPECTIONS_REPORT = "inspections-report.json"
OWNER_EMAILS_REPORT = "owner-emails-report.json"
DOCUMENTS_2_REPORT = "documents-2-report.json"
INSPECTIONS_2_REPORT = "inspections-2-report.json"
# How many steps the demo has, how many it had before the year and the
# packet, how many with them, before the lender questionnaires, and how
# many with those, before the two drafted board reports, and how many with
# those, before the four steps of the close desk, and how many with those,
# before the two steps of the vendors' records, and how many with those,
# before the step of the questionnaire with a return-by day, and how many
# with that, before the two steps of the staff's names, and how many with
# those, before the two steps of who checked and what was sent, and how
# many with those, before the two steps of the inspections, and how many
# with those, before the step of the agent that reads the photographs,
# and how many with that, before the two steps of the owners' emails,
# the one of the second budget, the four of three more kinds and the one
# of the agent that drafts replies to owners' emails, which stand after
# it: written out here, not taken from the code.
STEPS = 82
FIRST_STEPS = 12
YEAR_STEPS = 52
LENDER_STEPS = 53
REPORT_STEPS = 55
CLOSE_STEPS = 59
VENDOR_STEPS = 61
RETURN_BY_STEPS = 62
NAMES_STEPS = 64
SIGNOFF_STEPS = 66
INSPECTION_STEPS = 68
READING_STEPS = 69
# The steps that say in a report how many commands they executed: the
# loader, the first association's two replays, the documents, the second
# association's twelve replays, the third association's one, the load of
# the vendors' records, the load of the staff's names, the load of the
# inspections, the load of the owners' emails, and the two loads of the
# world's second files.
REPORTING = (
    2,
    3,
    7,
    12,
    13,
    17,
    20,
    23,
    26,
    29,
    32,
    35,
    38,
    41,
    44,
    47,
    56,
    61,
    64,
    68,
    71,
    74,
    75,
)
# Of those, the replays, which each add a run to one file.
REPLAYS = (3, 7, 13, 17, 20, 23, 26, 29, 32, 35, 38, 41, 44, 47, 56)


def expected_steps(folder: Path) -> list[tuple[str, list[str]]]:
    """The commands as the two specs list them, written out here and not
    taken from the code: the twelve of docs/specs/h1-demo-hosting.md,
    after them the forty of docs/specs/h2-demo-year-and-packet.md, after
    those the one of docs/specs/m4-6-lender-questionnaire.md, then the two
    of docs/specs/m4-4-board-report-agent.md, then the four of
    docs/specs/m4-5-1-close-desk.md, then the two of
    docs/specs/v2-vendor-records.md, then the one of
    docs/specs/w1-when-it-is-due.md, then the two of
    docs/specs/n1-names-and-records.md, then the two of
    docs/specs/r1-who-checked-and-what-was-sent.md, then the two of
    docs/specs/m4-7-1-inspections.md, then the one of
    docs/specs/m4-7-2-photograph-reading.md, then the two of
    docs/specs/m4-2-1-owner-emails.md, then the one of
    docs/specs/m3-4-where-the-assessments-go.md, and last the four of
    docs/specs/m4-7-3-three-more-kinds.md."""
    d = str(folder)
    month = ["--dir", d, "--association", "assoc-001"]
    year = ["--dir", d, "--association", "assoc-002"]
    desk = ["--dir", d, "--association", "assoc-003"]
    return [
        ("generate_world", ["--seed", "1", "--scale", "full", "--out", d]),
        ("load_world", ["--dir", d]),
        ("replay_events", [*month, "--through", "2025-01-31"]),
        ("adopt_world_budget", [*month, "--year", "2025"]),
        ("reconcile_month", [*month, "--period", "2025-01"]),
        ("close_month", [*month, "--period", "2025-01"]),
        ("replay_events", [*month, "--through", "2025-02-28"]),
        ("reconcile_month", [*month, "--period", "2025-02"]),
        ("close_month", [*month, "--period", "2025-02"]),
        ("seed_invoice_inbox", ["--dir", d]),
        ("build_documents", ["--dir", d]),
        ("load_documents", ["--dir", d]),
        # The fiscal year 2025 of the second association: 37 steps.
        ("replay_events", [*year, "--through", "2025-01-31"]),
        ("adopt_world_budget", [*year, "--year", "2025"]),
        ("reconcile_month", [*year, "--period", "2025-01"]),
        ("close_month", [*year, "--period", "2025-01"]),
        ("replay_events", [*year, "--through", "2025-02-28"]),
        ("reconcile_month", [*year, "--period", "2025-02"]),
        ("close_month", [*year, "--period", "2025-02"]),
        ("replay_events", [*year, "--through", "2025-03-31"]),
        ("reconcile_month", [*year, "--period", "2025-03"]),
        ("close_month", [*year, "--period", "2025-03"]),
        ("replay_events", [*year, "--through", "2025-04-30"]),
        ("reconcile_month", [*year, "--period", "2025-04"]),
        ("close_month", [*year, "--period", "2025-04"]),
        ("replay_events", [*year, "--through", "2025-05-31"]),
        ("reconcile_month", [*year, "--period", "2025-05"]),
        ("close_month", [*year, "--period", "2025-05"]),
        ("replay_events", [*year, "--through", "2025-06-30"]),
        ("reconcile_month", [*year, "--period", "2025-06"]),
        ("close_month", [*year, "--period", "2025-06"]),
        ("replay_events", [*year, "--through", "2025-07-31"]),
        ("reconcile_month", [*year, "--period", "2025-07"]),
        ("close_month", [*year, "--period", "2025-07"]),
        ("replay_events", [*year, "--through", "2025-08-31"]),
        ("reconcile_month", [*year, "--period", "2025-08"]),
        ("close_month", [*year, "--period", "2025-08"]),
        ("replay_events", [*year, "--through", "2025-09-30"]),
        ("reconcile_month", [*year, "--period", "2025-09"]),
        ("close_month", [*year, "--period", "2025-09"]),
        ("replay_events", [*year, "--through", "2025-10-31"]),
        ("reconcile_month", [*year, "--period", "2025-10"]),
        ("close_month", [*year, "--period", "2025-10"]),
        ("replay_events", [*year, "--through", "2025-11-30"]),
        ("reconcile_month", [*year, "--period", "2025-11"]),
        ("close_month", [*year, "--period", "2025-11"]),
        ("replay_events", [*year, "--through", "2025-12-31"]),
        ("reconcile_month", [*year, "--period", "2025-12"]),
        ("close_month", [*year, "--period", "2025-12"]),
        # The months of 2026 opened, and the year closed: two steps.
        ("open_year", [*year, "--first-period", "2026-01"]),
        ("close_year", [*year, "--year", "2025"]),
        # The board packet of the first association's February: one step.
        ("make_packet", [*month, "--period", "2025-02"]),
        # The two lender questionnaires: one step.
        ("seed_lender_questionnaires", ["--dir", d]),
        # The two drafted board reports: two steps.
        ("seed_board_report", [*month, "--period", "2025-01"]),
        ("seed_board_report", [*year, "--period", "2025-12"]),
        # The month that waits at the close desk: four steps.
        ("replay_events", [*desk, "--through", "2025-01-31"]),
        ("adopt_world_budget", [*desk, "--year", "2025"]),
        ("import_statements", [*desk, "--period", "2025-01"]),
        ("seed_close_desk", [*desk, "--period", "2025-01"]),
        # What is on file for every vendor: two steps.
        ("build_vendor_records", ["--dir", d]),
        ("load_vendor_records", ["--dir", d]),
        # The lender questionnaire with a return-by day and a contact: one
        # step.
        ("seed_lender_return_by", ["--dir", d]),
        # What the staff are called: two steps.
        ("build_staff_names", ["--dir", d]),
        ("load_staff_names", ["--dir", d]),
        # Who checked and what was sent: two steps. The packet of the first
        # association's February recorded as given and ratified, and the
        # reconciliation of its operating account for that month as
        # reviewed.
        ("seed_packet_signoffs", [*month, "--period", "2025-02"]),
        ("seed_reconciliation_review", [*month, "--period", "2025-02"]),
        # The inspections: two steps.
        ("build_inspections", ["--dir", d]),
        ("load_inspections", ["--dir", d]),
        # The agent's reading of the first association's latest round, and
        # the closings code proposes from it: one step.
        ("seed_photograph_readings", [*month]),
        # The owners' emails: two steps.
        ("build_owner_emails", ["--dir", d]),
        ("load_owner_emails", ["--dir", d]),
        # The second budget: one step.
        ("seed_second_budget", ["--dir", d]),
        # Three more kinds: four steps. The world's second files written,
        # each loaded by the loader of its first file, which is given the
        # second by name, and the round of the second file read by the
        # agent.
        ("build_upkeep", ["--dir", d]),
        ("load_documents", ["--dir", d, "--file", "documents-2.jsonl"]),
        ("load_inspections", ["--dir", d, "--file", "inspections-2.jsonl"]),
        ("seed_photograph_readings", [*month, "--file", "inspections-2.jsonl"]),
        # The agent that drafts replies to owners' emails: one step, which
        # is given the folder alone.
        ("seed_owner_reply_drafts", ["--dir", d]),
        ("seed_owner_questions", ["--dir", d]),
        ("seed_architectural_requests", ["--dir", d]),
        ("seed_onboarding", ["--dir", d]),
        ("seed_reserve_plan", ["--dir", d]),
        # The three bills that wait for a blind check: one step.
        ("seed_invoice_checks", ["--dir", d]),
    ]


class Stubs:
    """Stands in for `call_command`: each of the demo's commands is
    recorded and not run. `during` holds what a step does in its place, by
    its number from 1: raise, write a file, or add an audit entry."""

    def __init__(self) -> None:
        self.made: list[tuple[str, list[str]]] = []
        self.during: dict[int, Callable[[], None]] = {}

    def __call__(self, name: str, *arguments: str, **options: Any) -> None:
        # A command is given its arguments as `manage.py` would give them,
        # and nothing else.
        assert options == {}
        self.made.append((name, list(arguments)))
        number = len(self.made)
        if number in self.during:
            self.during[number]()


@pytest.fixture
def stubs(monkeypatch: pytest.MonkeyPatch) -> Stubs:
    stubs = Stubs()
    monkeypatch.setattr(command, "call_command", stubs)
    return stubs


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    """A folder that holds the tiny world's world.json and nothing else: a
    new disk after the first step."""
    return tiny_dir(tmp_path)


def run(folder: Path, *flags: str) -> Ran:
    """Run the command as `manage.py` does: the exit status, and what it
    printed, the error's line included."""
    out = StringIO()
    try:
        call_command("load_demo", "--dir", str(folder), *flags, stdout=out, stderr=out)
    except CommandError as exc:
        return Ran(exc.returncode, out.getvalue() + str(exc))
    return Ran(0, out.getvalue())


def fail_with(error: BaseException) -> Callable[[], None]:
    def fail() -> None:
        raise error

    return fail


def write_reports(
    stubs: Stubs, folder: Path, executed: dict[int, int] | None = None
) -> None:
    """Make the stubs of the steps of `REPORTING` write what the real
    commands write: a run added to load-report.json, one to
    replay-report.json for each of the fourteen replays,
    documents-report.json, vendor-records-report.json,
    staff-names-report.json, inspections-report.json,
    owner-emails-report.json, documents-2-report.json and
    inspections-2-report.json. Each says it executed nothing, but for the
    steps `executed` names, and the two of the second files that no call
    was refused and no line passed over."""
    counts = {number: 0 for number in REPORTING} | (executed or {})

    def add_run(name: str, number: int) -> Callable[[], None]:
        def add() -> None:
            path = folder / name
            runs = read_json(path) if path.exists() else []
            run = {
                "run": len(runs) + 1,
                "commands_issued": 13,
                "commands_executed": counts[number],
                "commands_replayed": 13 - counts[number],
            }
            path.write_text(dump(runs + [run]))

        return add

    def write_documents() -> None:
        report = {
            "commands_issued": 5,
            "commands_executed": counts[12],
            "commands_replayed": 5 - counts[12],
            "documents": {},
        }
        (folder / DOCUMENTS_REPORT).write_text(dump(report))

    def write_vendor_records() -> None:
        report = {
            "commands_issued": 5,
            "commands_executed": counts[61],
            "commands_replayed": 5 - counts[61],
            "records": {},
        }
        (folder / VENDOR_RECORDS_REPORT).write_text(dump(report))

    def write_staff_names() -> None:
        report = {
            "commands_issued": 5,
            "commands_executed": counts[64],
            "commands_replayed": 5 - counts[64],
            "staff": {},
        }
        (folder / STAFF_NAMES_REPORT).write_text(dump(report))

    def write_inspections() -> None:
        report = {
            "commands_issued": 5,
            "commands_executed": counts[68],
            "commands_replayed": 5 - counts[68],
            "rows": {},
        }
        (folder / INSPECTIONS_REPORT).write_text(dump(report))

    def write_owner_emails() -> None:
        report = {
            "commands_issued": 5,
            "commands_executed": counts[71],
            "commands_replayed": 5 - counts[71],
            "emails": {},
        }
        (folder / OWNER_EMAILS_REPORT).write_text(dump(report))

    def write_documents_2() -> None:
        (folder / DOCUMENTS_2_REPORT).write_text(
            dump(second_report(counts[74], "documents"))
        )

    def write_inspections_2() -> None:
        (folder / INSPECTIONS_2_REPORT).write_text(
            dump(second_report(counts[75], "rows"))
        )

    stubs.during[2] = add_run(LOAD_REPORT, 2)
    for number in REPLAYS:
        stubs.during[number] = add_run(REPLAY_REPORT, number)
    stubs.during[12] = write_documents
    stubs.during[61] = write_vendor_records
    stubs.during[64] = write_staff_names
    stubs.during[68] = write_inspections
    stubs.during[71] = write_owner_emails
    stubs.during[74] = write_documents_2
    stubs.during[75] = write_inspections_2


def second_report(
    executed: int, ids: str, refused: int = 0, passed_over: int = 0
) -> dict[str, Any]:
    """What a load of one of the world's second files writes: what a load
    of a first file writes, the ids under the name `ids`, and with it how
    many calls were refused and how many lines were passed over. A call
    that was refused is neither executed nor replayed."""
    return {
        "commands_issued": 5 + refused,
        "commands_executed": executed,
        "commands_replayed": 5 - executed,
        ids: {},
        "commands_refused": refused,
        "lines_passed_over": passed_over,
        "passed_over": [],
    }


def dump(value: Any) -> str:
    return json.dumps(value)


def add_audit_entries(company_id: UUID, count: int) -> None:
    """What a command that is executed leaves in the audit log, `count`
    times, for one company."""
    with transaction.atomic():
        set_company(company_id)
        for _ in range(count):
            AuditEntry.objects.create(
                company_id=company_id,
                actor_type="system",
                actor_id=None,
                command_name="stand_in",
                payload={},
                outcome="executed",
                request_id=uuid4(),
            )


def gained_line(count: int) -> str:
    return f"load_demo: all {STEPS} steps ran; the company gained {count} audit entries"


@pytest.mark.django_db
def test_load_demo_runs_its_steps_in_order(stubs: Stubs, folder: Path) -> None:
    """protects=the demo is loaded by the same commands the gate runs;
    fails_when=a step is skipped, reordered or run after a failure,
    `--expect-replay` passes with a command executed, or `--expect-entries`
    passes with another number of audit entries added;
    no_claim=the commands are stubs.
    """
    steps = expected_steps(folder)
    # Every command, in order, with the folder it was given. No company
    # is in the database and the stubs make none, so none is counted and
    # none gained.
    ran = run(folder)
    assert ran.exit_code == 0
    assert stubs.made == steps
    assert ran.output.splitlines()[-1] == gained_line(0)
    assert not (folder / ID_MAP_FILE).exists()

    # It stops at the first that fails and names it.
    stubs.made.clear()
    stubs.during[5] = fail_with(CommandError("2 of 9 commands did not end executed"))
    ran = run(folder)
    assert ran.exit_code == 1
    assert stubs.made == steps[:5]
    last = ran.output.splitlines()[-1]
    assert last.startswith("load_demo: step 5 (reconcile_month) failed: ")
    assert "2 of 9 commands did not end executed" in last
    assert "audit entries" not in ran.output
    del stubs.during[5]

    # --expect-replay: steps 4, 14 and 57, which adopt the three
    # associations' budgets, are run with that flag, and no other is.
    # Nothing was loaded when every report says that nothing was executed.
    stubs.made.clear()
    write_reports(stubs, folder)
    ran = run(folder, "--expect-replay")
    assert ran.exit_code == 0
    with_flag = [*steps]
    for at in (3, 13, 56):
        assert steps[at][0] == "adopt_world_budget"
        with_flag[at] = (steps[at][0], [*steps[at][1], "--expect-replay"])
    assert stubs.made == with_flag

    # It does not pass with a command executed.
    for name in (
        LOAD_REPORT,
        REPLAY_REPORT,
        DOCUMENTS_REPORT,
        VENDOR_RECORDS_REPORT,
        STAFF_NAMES_REPORT,
        INSPECTIONS_REPORT,
        OWNER_EMAILS_REPORT,
        DOCUMENTS_2_REPORT,
        INSPECTIONS_2_REPORT,
    ):
        (folder / name).unlink()
    stubs.made.clear()
    write_reports(stubs, folder, {7: 1})
    ran = run(folder, "--expect-replay")
    assert ran.exit_code == 1
    assert stubs.made == with_flag
    assert ran.output.splitlines()[-2] == gained_line(0)
    last = ran.output.splitlines()[-1]
    assert last == "load_demo: --expect-replay: replay_events executed 1 commands"

    # --expect-entries: it passes when the company gained that many audit
    # entries, here none, and with no other number.
    stubs.made.clear()
    stubs.during.clear()
    assert run(folder, "--expect-entries", "0").exit_code == 0
    assert stubs.made == steps
    ran = run(folder, "--expect-entries", "4")
    assert ran.exit_code == 1
    assert ran.output.splitlines()[-1] == (
        "load_demo: --expect-entries 4: the company gained 0 audit entries"
    )


@pytest.mark.django_db
@pytest.mark.parametrize(
    "error, shown",
    (
        (CommandError("it did not work"), "CommandError: it did not work"),
        # A database's error, as much as a CommandError.
        (
            ProgrammingError('relation "document" does not exist'),
            'ProgrammingError: relation "document" does not exist',
        ),
        (
            OperationalError("server closed\nthe connection"),
            "server closed the connection",
        ),
        (LookupError("no such thing"), "LookupError: no such thing"),
        # Should a command ever exit that way.
        (SystemExit(2), "exited with 2"),
    ),
    ids=("CommandError", "ProgrammingError", "OperationalError", "LookupError", "exit"),
)
@pytest.mark.parametrize("number", (1, 2, 7, 12))
def test_load_demo_stops_at_the_first_step_that_fails(
    stubs: Stubs, folder: Path, number: int, error: BaseException, shown: str
) -> None:
    """Whatever a step raised, `load_demo` exits 1 with one line that names
    the step and the error, and runs no later step, with and without the
    two flags."""
    steps = expected_steps(folder)
    stubs.during[number] = fail_with(error)
    for flags in ((), ("--expect-entries", "0")):
        stubs.made.clear()
        ran = run(folder, *flags)
        assert ran.exit_code == 1
        assert stubs.made == steps[:number]
        last = ran.output.splitlines()[-1]
        assert last.startswith(
            f"load_demo: step {number} ({steps[number - 1][0]}) failed: "
        )
        assert shown in last
        assert "audit entries" not in ran.output


@pytest.mark.django_db
def test_load_demo_goes_on_after_a_step_that_exits_with_0(
    stubs: Stubs, folder: Path
) -> None:
    """Only an exit with a code other than 0 is a failure."""
    stubs.during[3] = fail_with(SystemExit(0))
    ran = run(folder)
    assert ran.exit_code == 0
    assert stubs.made == expected_steps(folder)


@pytest.mark.django_db
@pytest.mark.parametrize("number", REPORTING)
def test_expect_replay_fails_when_any_report_says_a_command_was_executed(
    stubs: Stubs, folder: Path, number: int
) -> None:
    """With `--expect-replay`, every step runs and `load_demo` then exits
    1 when any one of the reports says a command was executed. Without the
    flag the same reports stop nothing."""
    write_reports(stubs, folder, {number: 3})
    ran = run(folder, "--expect-replay")
    assert ran.exit_code == 1
    assert len(stubs.made) == STEPS
    name = expected_steps(folder)[number - 1][0]
    last = ran.output.splitlines()[-1]
    assert last == f"load_demo: --expect-replay: {name} executed 3 commands"

    for report in (
        LOAD_REPORT,
        REPLAY_REPORT,
        DOCUMENTS_REPORT,
        VENDOR_RECORDS_REPORT,
        STAFF_NAMES_REPORT,
        INSPECTIONS_REPORT,
        OWNER_EMAILS_REPORT,
        DOCUMENTS_2_REPORT,
        INSPECTIONS_2_REPORT,
    ):
        (folder / report).unlink()
    assert run(folder).exit_code == 0


@pytest.mark.django_db
def test_expect_replay_stops_where_a_step_fails(stubs: Stubs, folder: Path) -> None:
    """With `--expect-replay` a step that fails still stops the run where it
    is. That is what happens at step 4 on a database that had no budget:
    `adopt_world_budget --expect-replay` adopts it and then fails."""
    write_reports(stubs, folder)
    line = "assoc-001 2025: adopt_budget ended executed"
    stubs.during[4] = fail_with(CommandError(line))
    ran = run(folder, "--expect-replay", "--expect-entries", "0")
    assert ran.exit_code == 1
    assert len(stubs.made) == 4
    assert stubs.made[3][1][-1] == "--expect-replay"
    last = ran.output.splitlines()[-1]
    assert last.startswith("load_demo: step 4 (adopt_world_budget) failed: ")
    assert line in last


@pytest.mark.django_db
@pytest.mark.parametrize("number", REPORTING)
def test_expect_replay_never_reads_an_older_run(
    stubs: Stubs, folder: Path, number: int
) -> None:
    """A step that wrote no run in its report fails the load at that step:
    a run an earlier load left there is not read in its place."""
    write_reports(stubs, folder)
    assert run(folder, "--expect-replay").exit_code == 0
    # The reports of that run are still there. Now one step writes none.
    del stubs.during[number]
    if number == 12:
        (folder / DOCUMENTS_REPORT).unlink()
    if number == 61:
        (folder / VENDOR_RECORDS_REPORT).unlink()
    if number == 64:
        (folder / STAFF_NAMES_REPORT).unlink()
    if number == 68:
        (folder / INSPECTIONS_REPORT).unlink()
    if number == 71:
        (folder / OWNER_EMAILS_REPORT).unlink()
    if number == 74:
        (folder / DOCUMENTS_2_REPORT).unlink()
    if number == 75:
        (folder / INSPECTIONS_2_REPORT).unlink()
    stubs.made.clear()
    ran = run(folder, "--expect-replay")
    assert ran.exit_code == 1
    assert len(stubs.made) == number
    assert f"load_demo: step {number} (" in ran.output.splitlines()[-1]


@pytest.mark.django_db
@pytest.mark.parametrize(
    "added, expected, exit_code",
    ((0, 0, 0), (1, 0, 1), (4, 4, 0), (3, 4, 1), (5, 4, 1), (4, 0, 1)),
)
def test_expect_entries_holds_the_load_to_a_number_of_audit_entries(
    stubs: Stubs, folder: Path, added: int, expected: int, exit_code: int
) -> None:
    """With `--expect-entries N` it exits 0 when every step ran and its
    company has exactly N more audit entries after the last step than
    before the second, and 1 otherwise. An entry added to another company
    changes neither the count nor the exit code. It prints how many the
    company gained."""
    with transaction.atomic():
        company_id, _ = create_company("The demo's own", "first@example.com", PASSWORD)
        other_id, _ = create_company("Another", "second@example.com", PASSWORD)
    # The loader's file names the company, and no step removes it here.
    (folder / ID_MAP_FILE).write_text(dump({"company": str(company_id)}))
    # An entry before the second step is not one the load gained.
    stubs.during[1] = lambda: add_audit_entries(company_id, 2)
    stubs.during[5] = lambda: add_audit_entries(company_id, added)
    stubs.during[6] = lambda: add_audit_entries(other_id, 3)

    ran = run(folder, "--expect-entries", str(expected))
    assert ran.exit_code == exit_code
    assert len(stubs.made) == STEPS
    lines = ran.output.splitlines()
    assert gained_line(added) in lines
    if exit_code:
        assert lines[-1] == (
            f"load_demo: --expect-entries {expected}: the company gained "
            f"{added} audit entries"
        )
    else:
        assert lines[-1] == gained_line(added)

    # Both flags together, and each holds: here a replay that executed two
    # commands fails the load whatever the count of entries is.
    stubs.made.clear()
    write_reports(stubs, folder, {3: 2})
    ran = run(folder, "--expect-replay", "--expect-entries", str(expected))
    assert ran.exit_code == 1
    assert len(stubs.made) == STEPS
    last = ran.output.splitlines()[-1]
    assert "--expect-replay: replay_events executed 2 commands" in last
    assert ("--expect-entries" in last) == bool(exit_code)


@pytest.mark.django_db
def test_load_demo_finds_its_company_again(
    stubs: Stubs, folder: Path, staff_password: str
) -> None:
    """protects=a deploy on a new disk continues the load that is there, and
    never loads into a company that holds something else;
    fails_when=the company's id is not written, it is written for a company
    with another world's data, or an existing file is overwritten;
    no_claim=the commands are stubs.
    """
    # The tiny world is loaded for real, and its disk is then lost: the
    # database holds the company, and the folder only world.json again.
    assert load(folder).exit_code == 0
    company = read_json(folder / ID_MAP_FILE)["company"]
    (folder / ID_MAP_FILE).unlink()
    (folder / LOAD_REPORT).unlink()
    set_company(company)
    rows = table_counts()
    assert rows["association"] == 1

    # The first staff member's company holds a stored result under the
    # loader's key for the world's first entity command: its id is written
    # for the loader, with no other key, before step 2.
    seen: list[Any] = []
    stubs.during[2] = lambda: seen.append(read_json(folder / ID_MAP_FILE))
    ran = run(folder, "--expect-entries", "0")
    assert ran.exit_code == 0
    assert seen == [{"company": company}]
    assert len(stubs.made) == STEPS
    assert read_json(folder / ID_MAP_FILE) == {"company": company}
    # The company's entries were counted, before and after: 13 commands and
    # two staff members, and none gained.
    assert gained_line(0) in ran.output.splitlines()

    # With a file already there it leaves it, whatever it holds.
    stubs.made.clear()
    seen.clear()
    other = {"company": str(uuid4()), "staff": {"staff-admin": "kept"}}
    (folder / ID_MAP_FILE).write_text(dump(other))
    assert run(folder).exit_code == 0
    assert seen == [other]
    assert read_json(folder / ID_MAP_FILE) == other

    # The same emails, and the company holds another world: here the same
    # seed at another scale, whose keys are others. It has an association
    # and no stored result of this world's first command, so nothing is
    # written and no further step is run. The loader alone would have
    # refused here too.
    (folder / ID_MAP_FILE).unlink()
    write_world_file(folder, tiny_world() | {"scale": "full"})
    stubs.made.clear()
    seen.clear()
    ran = run(folder)
    assert ran.exit_code == 1
    assert [name for name, _ in stubs.made] == ["generate_world"]
    assert not (folder / ID_MAP_FILE).exists()
    last = ran.output.splitlines()[-1]
    assert last.startswith("load_demo: find company failed: ")
    assert "something other than this world" in last
    # Nothing in the database changed in any of the three runs.
    set_company(company)
    assert table_counts() == rows


@pytest.mark.django_db
def test_load_demo_continues_a_load_that_died_part_way(
    stubs: Stubs, folder: Path
) -> None:
    """A load that died after its first command left a company with one
    association and the stored result of that command and of no other: this
    world was loaded here in part, so its id is written and the load goes
    on there."""
    world = tiny_world()
    first = entity_steps(world)[0]
    assert first.command == "create_association"
    with transaction.atomic():
        company_id, _ = create_company(world["company"]["name"], FIRST_EMAIL, PASSWORD)
        outcome = execute(
            first.command,
            payload_for(first, {}, {}),
            idempotency_key(world, first),
            Actor.system(company_id),
        )
    assert outcome.outcome == "executed"
    seen: list[Any] = []
    stubs.during[2] = lambda: seen.append(read_json(folder / ID_MAP_FILE))
    ran = run(folder, "--expect-entries", "0")
    assert ran.exit_code == 0
    assert seen == [{"company": str(company_id)}]
    assert len(stubs.made) == STEPS


@pytest.mark.django_db
def test_load_demo_looks_the_email_up_as_the_loader_writes_it(
    stubs: Stubs, folder: Path
) -> None:
    """The world's first staff email is looked up stripped and in lower
    case, which is how the loader stores it."""
    world = tiny_world()
    world["staff"][0]["email"] = "  Admin@Example.COM "
    write_world_file(folder, world)
    with transaction.atomic():
        company_id, _ = create_company("Died early", FIRST_EMAIL, PASSWORD)
    seen: list[Any] = []
    stubs.during[2] = lambda: seen.append(read_json(folder / ID_MAP_FILE))
    assert run(folder).exit_code == 0
    assert seen == [{"company": str(company_id)}]


@pytest.mark.django_db
def test_load_demo_continues_in_a_company_with_no_association(
    stubs: Stubs, folder: Path
) -> None:
    """A load that died before its first command left a company with the
    world's first staff email and no association: its id is written, and
    the load goes on there."""
    with transaction.atomic():
        company_id, _ = create_company("Died early", FIRST_EMAIL, PASSWORD)
    seen: list[Any] = []
    stubs.during[2] = lambda: seen.append(read_json(folder / ID_MAP_FILE))
    ran = run(folder, "--expect-entries", "0")
    assert ran.exit_code == 0
    assert seen == [{"company": str(company_id)}]
    assert len(stubs.made) == STEPS


@pytest.mark.django_db
@pytest.mark.parametrize("member", ("none", "another email", "not active"))
def test_load_demo_goes_on_when_no_active_staff_member_has_the_email(
    stubs: Stubs, folder: Path, member: str
) -> None:
    """With no staff member of the world's first email, and with one who is
    not active, `load_demo` writes nothing and goes on: the loader's step
    is then a first load, or the loader's own refusal."""
    if member != "none":
        email = FIRST_EMAIL if member == "not active" else "someone-else@example.com"
        with transaction.atomic():
            company_id, admin_id = create_company("A company", email, PASSWORD)
            if member == "not active":
                set_company(company_id)
                StaffUser.objects.filter(pk=admin_id).update(is_active=False)
    seen: list[bool] = []
    stubs.during[2] = lambda: seen.append((folder / ID_MAP_FILE).exists())
    ran = run(folder, "--expect-entries", "0")
    assert ran.exit_code == 0
    assert seen == [False]
    assert len(stubs.made) == STEPS
    assert not (folder / ID_MAP_FILE).exists()


@pytest.mark.django_db
@pytest.mark.parametrize(
    "error",
    (OperationalError("the connection is gone"), ProgrammingError("no such function")),
    ids=("OperationalError", "ProgrammingError"),
)
def test_load_demo_names_find_company_when_the_database_fails_there(
    monkeypatch: pytest.MonkeyPatch, stubs: Stubs, folder: Path, error: BaseException
) -> None:
    """A database's error while it finds the company exits 1 and names
    `find company`; step 2 is not run."""

    def no_answer(folder: Path) -> None:
        raise error

    monkeypatch.setattr(command, "find_company", no_answer)
    ran = run(folder)
    assert ran.exit_code == 1
    assert [name for name, _ in stubs.made] == ["generate_world"]
    last = ran.output.splitlines()[-1]
    assert last.startswith("load_demo: find company failed: ")
    assert str(error) in last


@pytest.mark.django_db
def test_find_company_needs_the_worlds_file(stubs: Stubs, tmp_path: Path) -> None:
    """With no world.json after step 1, `find company` fails and says which
    file is missing."""
    ran = run(tmp_path)
    assert ran.exit_code == 1
    assert len(stubs.made) == 1
    last = ran.output.splitlines()[-1]
    assert last.startswith("load_demo: find company failed: ")
    assert "world.json" in last


def test_the_demos_steps_are_the_commands_the_check_scripts_run() -> None:
    """`DEMO_STEPS` begins with the twelve commands of the first spec, and
    each of those is run by one of the four scripts of `make check`,
    directly or through a Makefile target, with the arguments it has
    there."""
    folder = Path("/repo/var/world/seed-1-full")
    assert demo.DEFAULT_DIR == folder
    lines = [
        (step.command, step.command_line(folder, expect_replay=False))
        for step in demo.DEMO_STEPS[:FIRST_STEPS]
    ]
    assert lines == expected_steps(folder)[:FIRST_STEPS]
    assert len(lines) == FIRST_STEPS
    assert [step.report for step in demo.DEMO_STEPS[:FIRST_STEPS]] == [
        None,
        LOAD_REPORT,
        REPLAY_REPORT,
        None,
        None,
        None,
        REPLAY_REPORT,
        None,
        None,
        None,
        None,
        DOCUMENTS_REPORT,
    ]
    repository = Path(__file__).resolve().parents[3]
    scripts = "".join(
        (repository / "scripts" / name).read_text()
        for name in (
            "check_full_world.sh",
            "check_month_close.sh",
            "check_invoice_inbox.sh",
            "check_documents.sh",
        )
    )
    makefile = (repository / "Makefile").read_text()
    # The three the scripts run through a target of the Makefile.
    targets = {
        "generate_world": "make world SEED=1 SCALE=full",
        "load_world": "make load-world SEED=1 SCALE=full",
        "build_documents": "make documents SEED=1 SCALE=full",
        "load_documents": "make load-documents SEED=1 SCALE=full",
    }
    for name, arguments in lines:
        if name in targets:
            assert targets[name] in scripts
            assert f"manage.py {name} " in makefile
        elif name == "replay_events":
            through = arguments[arguments.index("--through") + 1]
            assert f"make replay ASSOC=assoc-001 THROUGH={through} SEED=1" in scripts
            assert "manage.py replay_events " in makefile
        else:
            assert f"manage.py {name} {' '.join(arguments)}\n" in scripts


def test_the_demo_gains_the_year_and_the_packet_after_its_twelve() -> None:
    """protects=a copy that holds what the first twelve steps loaded gains
    the year and the packet at its next load, since they come after;
    fails_when=one of the forty is missing, changed, out of order or among
    the first twelve, a replay writes no report, a budget's adoption is not
    held to a replay, or a step names a command `manage.py` does not have;
    no_claim=the list alone: test_demo_year_and_packet.py runs it.
    """
    folder = Path("/repo/var/world/seed-1-full")
    assert len(demo.DEMO_STEPS) == STEPS
    lines = [
        (step.command, step.command_line(folder, expect_replay=False))
        for step in demo.DEMO_STEPS
    ]
    assert lines[FIRST_STEPS:] == expected_steps(folder)[FIRST_STEPS:]
    assert len(lines[FIRST_STEPS:YEAR_STEPS]) == 40
    assert lines == expected_steps(folder)
    # A replay says in its report how many commands it executed, and no
    # other of the forty writes one.
    assert [
        number
        for number, step in enumerate(demo.DEMO_STEPS, start=1)
        if step.report is not None
    ] == list(REPORTING)
    assert {demo.DEMO_STEPS[number - 1].report for number in REPLAYS} == {REPLAY_REPORT}
    # The second association's budget is held to a replay where the first
    # one's is.
    assert [
        (number, step.command)
        for number, step in enumerate(demo.DEMO_STEPS, start=1)
        if step.takes_expect_replay
    ] == [
        (4, "adopt_world_budget"),
        (14, "adopt_world_budget"),
        (57, "adopt_world_budget"),
    ]
    assert lines[13] == (
        "adopt_world_budget",
        ["--dir", str(folder), "--association", "assoc-002", "--year", "2025"],
    )
    # The year is closed only once its twelve months are, and the months of
    # the next year are open; the packet is the last step of the forty, the
    # lender questionnaires' step comes after it, the two drafted board
    # reports' steps after that, the four of the close desk after those,
    # the two of the vendors' records after them, the step of the
    # questionnaire with a return-by day after those, the two of the
    # staff's names after it, the two of who checked and what was sent
    # after those, the two of the inspections after those, the one of the
    # agent that reads the photographs after those, the two of the
    # owners' emails after it, the one of the second budget after those,
    # and the four of three more kinds last.
    names = [name for name, _ in lines]
    assert names[YEAR_STEPS - 3 :] == [
        "open_year",
        "close_year",
        "make_packet",
        "seed_lender_questionnaires",
        "seed_board_report",
        "seed_board_report",
        "replay_events",
        "adopt_world_budget",
        "import_statements",
        "seed_close_desk",
        "build_vendor_records",
        "load_vendor_records",
        "seed_lender_return_by",
        "build_staff_names",
        "load_staff_names",
        "seed_packet_signoffs",
        "seed_reconciliation_review",
        "build_inspections",
        "load_inspections",
        "seed_photograph_readings",
        "build_owner_emails",
        "load_owner_emails",
        "seed_second_budget",
        "build_upkeep",
        "load_documents",
        "load_inspections",
        "seed_photograph_readings",
        "seed_owner_reply_drafts",
        "seed_owner_questions",
        "seed_architectural_requests",
        "seed_onboarding",
        "seed_reserve_plan",
        "seed_invoice_checks",
    ]
    assert len(lines[LENDER_STEPS:REPORT_STEPS]) == 2
    assert len(lines[REPORT_STEPS:CLOSE_STEPS]) == 4
    assert len(lines[CLOSE_STEPS:VENDOR_STEPS]) == 2
    assert len(lines[VENDOR_STEPS:RETURN_BY_STEPS]) == 1
    assert len(lines[RETURN_BY_STEPS:NAMES_STEPS]) == 2
    assert len(lines[NAMES_STEPS:SIGNOFF_STEPS]) == 2
    assert len(lines[SIGNOFF_STEPS:INSPECTION_STEPS]) == 2
    assert len(lines[INSPECTION_STEPS:READING_STEPS]) == 1
    assert len(lines[READING_STEPS:]) == 13
    assert names.index("open_year") > max(
        at for at, name in enumerate(names) if name == "close_month"
    )
    # Every step is a command `manage.py` has.
    assert set(names) <= set(get_commands())


@pytest.mark.django_db
def test_load_demo_says_each_step_and_the_count_of_the_list(
    monkeypatch: pytest.MonkeyPatch, stubs: Stubs, folder: Path
) -> None:
    """Each step's line gives its number, its command, how many steps the
    list has and its arguments, and the last line the count (H2-7). The
    count is the length of the list: with a list of three, it is three."""
    steps = expected_steps(folder)
    ran = run(folder)
    assert ran.exit_code == 0
    assert ran.output.splitlines() == [
        *(
            f"load_demo: step {number} ({name}) of 82: {' '.join(arguments)}"
            for number, (name, arguments) in enumerate(steps, start=1)
        ),
        "load_demo: all 82 steps ran; the company gained 0 audit entries",
    ]

    # Another list, another count.
    monkeypatch.setattr(command, "DEMO_STEPS", demo.DEMO_STEPS[:3])
    stubs.made.clear()
    ran = run(folder)
    assert ran.exit_code == 0
    assert stubs.made == steps[:3]
    assert ran.output.splitlines() == [
        *(
            f"load_demo: step {number} ({name}) of 3: {' '.join(arguments)}"
            for number, (name, arguments) in enumerate(steps[:3], start=1)
        ),
        "load_demo: all 3 steps ran; the company gained 0 audit entries",
    ]
    stubs.made.clear()
    ran = run(folder, "--steps", "4")
    assert ran.exit_code == 1
    assert stubs.made == []
    assert ran.output == (
        "load_demo: --steps 4: the demo has 3 steps, and the number must be "
        "from 1 to 3; nothing was run"
    )


@pytest.mark.django_db
def test_steps_runs_the_first_steps_and_no_more(stubs: Stubs, folder: Path) -> None:
    """protects=a test and a person can load what a hosted copy held before
    the list grew, and nothing after it;
    fails_when=`--steps N` runs another number of steps than the first N,
    does not say so in its last line, or takes a number the list does not
    have;
    no_claim=the commands are stubs.
    """
    steps = expected_steps(folder)
    # A step after the first twelve would fail: it is never run.
    stubs.during[13] = fail_with(CommandError("not reached"))
    ran = run(folder, "--steps", "12")
    assert ran.exit_code == 0
    assert stubs.made == steps[:12]
    lines = ran.output.splitlines()
    assert lines[0] == (
        f"load_demo: step 1 (generate_world) of 82: {' '.join(steps[0][1])}"
    )
    assert lines[-2] == f"load_demo: step 12 (load_documents) of 82: --dir {folder}"
    assert lines[-1] == (
        "load_demo: the first 12 of 82 steps ran; the company gained 0 audit entries"
    )
    assert len(lines) == 13

    # The whole list, asked for by its number, what the demo held before
    # it gained its three bills to check, 81, before its reserve plan, 80,
    # before an association nobody has read was added, 79, before an owner
    # asked to change their home, 78, before an owner asked questions, 77,
    # before
    # the Owner reply agent drafted replies to its owners' emails, 76,
    # before its three more kinds, 72, before its second budget, 71, before its
    # owners' emails, 69, before the agent read its photographs, 68,
    # before its inspections, 66, before its records of who checked and
    # what was sent, 64, before its staff's names, 62, and before its
    # questionnaire with a return-by day, 61, and one step.
    del stubs.during[13]
    recent = (82, 81, 80, 79, 78, 77, 76)
    earlier = (72, 71, 69, 68, 66, 64, 62, 61, 59, 55, 53, 52)
    for first in (*recent, *earlier, 1, 13):
        stubs.made.clear()
        ran = run(folder, "--steps", str(first))
        assert ran.exit_code == 0
        assert stubs.made == steps[:first]
        assert ran.output.splitlines()[-1] == (
            f"load_demo: the first {first} of 82 steps ran; the company gained "
            "0 audit entries"
        )

    # A number below 1 or above the list's length is refused, and nothing
    # is run.
    for refused in (0, -1, 83, 520):
        stubs.made.clear()
        ran = run(folder, "--steps", str(refused))
        assert ran.exit_code == 1
        assert stubs.made == []
        assert ran.output == (
            f"load_demo: --steps {refused}: the demo has 82 steps, and the "
            "number must be from 1 to 82; nothing was run"
        )

    # A step among the first N that fails still stops the run there.
    stubs.made.clear()
    stubs.during[9] = fail_with(CommandError("it did not work"))
    ran = run(folder, "--steps", "12")
    assert ran.exit_code == 1
    assert stubs.made == steps[:9]
    assert ran.output.splitlines()[-1].startswith(
        "load_demo: step 9 (close_month) failed: "
    )
    assert "steps ran" not in ran.output


@pytest.mark.django_db
def test_steps_holds_with_the_two_flags(stubs: Stubs, folder: Path) -> None:
    """With `--steps N` the two flags hold for the steps that ran: the
    reports of those steps and no others are read, the adoption of a budget
    among them is given `--expect-replay`, and the entries are counted
    after the last of them."""
    with transaction.atomic():
        company_id, _ = create_company("The demo's own", "first@example.com", PASSWORD)
    (folder / ID_MAP_FILE).write_text(dump({"company": str(company_id)}))
    steps = expected_steps(folder)
    # The thirteenth step would say that it executed commands, and the
    # fourteenth would add entries: neither is run.
    write_reports(stubs, folder, {13: 5})
    stubs.during[14] = lambda: add_audit_entries(company_id, 7)
    stubs.during[6] = lambda: add_audit_entries(company_id, 4)

    ran = run(folder, "--steps", "12", "--expect-replay", "--expect-entries", "4")
    assert ran.exit_code == 0, ran.output
    with_flag = steps[:12]
    with_flag[3] = (steps[3][0], [*steps[3][1], "--expect-replay"])
    assert stubs.made == with_flag
    assert ran.output.splitlines()[-1] == (
        "load_demo: the first 12 of 82 steps ran; the company gained 4 audit entries"
    )

    # One step more, and both flags fail the load.
    for name in (LOAD_REPORT, REPLAY_REPORT, DOCUMENTS_REPORT):
        (folder / name).unlink()
    stubs.made.clear()
    ran = run(folder, "--steps", "13", "--expect-replay", "--expect-entries", "3")
    assert ran.exit_code == 1
    assert len(stubs.made) == 13
    assert ran.output.splitlines()[-1] == (
        "load_demo: --expect-replay: replay_events executed 5 commands; "
        "--expect-entries 3: the company gained 4 audit entries"
    )


@pytest.mark.django_db
def test_a_run_that_stops_before_the_loader_counts_no_company(
    stubs: Stubs, folder: Path
) -> None:
    """`--steps 1` runs the generator's step alone: the company is not
    looked for, and the entries of a company whose file an earlier run left
    there are not taken for entries this run gained."""
    with transaction.atomic():
        company_id, _ = create_company("The demo's own", "first@example.com", PASSWORD)
    (folder / ID_MAP_FILE).write_text(dump({"company": str(company_id)}))
    add_audit_entries(company_id, 3)

    def no_answer(folder: Path) -> None:
        raise AssertionError("the company is not looked for before the loader's step")

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(command, "find_company", no_answer)
        ran = run(folder, "--steps", "1", "--expect-entries", "0")
    assert ran.exit_code == 0, ran.output
    assert [name for name, _ in stubs.made] == ["generate_world"]
    assert ran.output.splitlines()[-1] == (
        "load_demo: the first 1 of 82 steps ran; the company gained 0 audit entries"
    )


@pytest.mark.django_db
@pytest.mark.parametrize(
    "number",
    (
        13,
        14,
        16,
        49,
        50,
        51,
        52,
        53,
        54,
        55,
        56,
        57,
        58,
        59,
        60,
        61,
        62,
        63,
        64,
        65,
        66,
        67,
        68,
        69,
        70,
        71,
        72,
        73,
        74,
        75,
        76,
        77,
        78,
        79,
        80,
        81,
        82,
    ),
)
def test_load_demo_stops_at_a_step_of_the_year_or_the_packet_that_fails(
    stubs: Stubs, folder: Path, number: int
) -> None:
    """A step of the forty that fails stops the load where it is, as one of
    the first twelve does: `load_demo` exits 1 with one line that names the
    step and the error, and no later step is run. So does the step of the
    lender questionnaires, so do the two of the drafted board reports, so
    do the four of the close desk, so do the two of the vendors' records,
    `build_vendor_records` and `load_vendor_records`, so does the step of
    the questionnaire with a return-by day, `seed_lender_return_by`, so do
    the two of the staff's names, `build_staff_names` and
    `load_staff_names`, so do the two of who checked and what was sent,
    `seed_packet_signoffs` and `seed_reconciliation_review`, so do the
    two of the inspections, `build_inspections` and `load_inspections`,
    so does the one of the agent that reads the photographs,
    `seed_photograph_readings`, so do the two of the owners' emails,
    `build_owner_emails` and `load_owner_emails`, so does the one of the
    second budget, `seed_second_budget`, and so do the four of three more
    kinds, `build_upkeep`, the two loads of the world's second files and
    the agent's reading of their round, the list's last."""
    steps = expected_steps(folder)
    line = "assoc-002 2025: close_fiscal_year ended rejected_invalid (year_open)"
    stubs.during[number] = fail_with(CommandError(line))
    ran = run(folder)
    assert ran.exit_code == 1
    assert stubs.made == steps[:number]
    last = ran.output.splitlines()[-1]
    assert last == (
        f"load_demo: step {number} ({steps[number - 1][0]}) failed: "
        f"CommandError: {line}"
    )
    assert "audit entries" not in ran.output


@pytest.mark.django_db
def test_steps_finds_the_company_again_as_a_whole_load_does(
    stubs: Stubs, folder: Path, staff_password: str
) -> None:
    """Under `--steps N` the company this world was loaded into is found
    again on a new disk, before the loader's step, as in a whole load: the
    first steps alone also continue a load."""
    assert load(folder).exit_code == 0
    company = read_json(folder / ID_MAP_FILE)["company"]
    (folder / ID_MAP_FILE).unlink()
    (folder / LOAD_REPORT).unlink()

    seen: list[Any] = []
    stubs.during[2] = lambda: seen.append(read_json(folder / ID_MAP_FILE))
    ran = run(folder, "--steps", "2", "--expect-entries", "0")
    assert ran.exit_code == 0, ran.output
    assert seen == [{"company": company}]
    assert [name for name, _ in stubs.made] == ["generate_world", "load_world"]
    assert ran.output.splitlines()[-1] == (
        "load_demo: the first 2 of 82 steps ran; the company gained 0 audit entries"
    )


def passed_over_words(lines: int, refused: int) -> str:
    """What the last line says after the count where the loads of the
    world's second files passed lines over."""
    return (
        f"; {lines} lines of the world's second files were passed over, since "
        f"a visitor's row stands in their way, and {refused} calls were "
        "refused: the count holds an entry for each refused call"
    )


@pytest.mark.django_db
def test_the_last_line_says_what_the_loads_of_the_second_files_passed_over(
    stubs: Stubs, folder: Path
) -> None:
    """protects="Where a visitor's row stands in the way" of
    docs/specs/m4-7-3-three-more-kinds.md: a person who reads how many
    audit entries a load gained, on a copy where a line of the world's
    second files was passed over, is told that the count holds the
    entries of the refused calls, and the two flags hold as they did;
    fails_when=the last line says nothing after the count where a report
    of a second file names a line passed over, or does not add the lines
    and the refused calls of the two reports; it says something where
    both name none, where a report says neither, or for a report of a
    step that did not run; `--expect-replay` fails a load whose calls
    were refused and executed nothing; `--expect-entries` does not count
    the entry of a refused call; or a report that does not parse is read
    as naming none;
    no_claim=the commands are stubs, and the reports are written as the
    loads write them: world/tests/test_more_kinds_demo.py runs the real
    ones on the two copies a visitor used.
    """
    with transaction.atomic():
        company_id, _ = create_company("The demo's own", "first@example.com", PASSWORD)
    (folder / ID_MAP_FILE).write_text(dump({"company": str(company_id)}))

    def second_files(
        documents: tuple[int, int], inspections: tuple[int, int], entries: int
    ) -> None:
        """Make the stubs of the two loads write their reports: for each,
        how many calls were refused and how many lines were passed over,
        with nothing executed; and have the second leave `entries` audit
        entries, as a refused call does."""

        def write_documents_2() -> None:
            report = second_report(0, "documents", *documents)
            (folder / DOCUMENTS_2_REPORT).write_text(dump(report))

        def write_inspections_2() -> None:
            report = second_report(0, "rows", *inspections)
            (folder / INSPECTIONS_2_REPORT).write_text(dump(report))
            add_audit_entries(company_id, entries)

        stubs.during[74] = write_documents_2
        stubs.during[75] = write_inspections_2

    def loaded(*flags: str) -> Ran:
        """One more load, with the steps counted from 1 again."""
        stubs.made.clear()
        return run(folder, *flags)

    # A round was passed over with its ten photographs: one call refused,
    # eleven lines passed over, and the one entry of the refused call.
    # No command was executed, so the load passes `--expect-replay`, and
    # it gained one entry, which `--expect-entries` holds it to.
    write_reports(stubs, folder)
    second_files((0, 0), (1, 11), entries=1)
    ran = loaded("--expect-replay", "--expect-entries", "1")
    assert ran.exit_code == 0, ran.output
    assert len(stubs.made) == STEPS
    assert ran.output.splitlines()[-1] == gained_line(1) + passed_over_words(11, 1)
    ran = loaded("--expect-replay", "--expect-entries", "0")
    assert ran.exit_code == 1
    assert ran.output.splitlines()[-2:] == [
        gained_line(1) + passed_over_words(11, 1),
        "load_demo: --expect-entries 0: the company gained 1 audit entries",
    ]

    # A document was passed over, and the two rule lines that cite it were
    # not sent: the lines and the refused calls of both reports are added.
    second_files((1, 1), (0, 2), entries=1)
    ran = loaded("--expect-replay")
    assert ran.exit_code == 0, ran.output
    assert ran.output.splitlines()[-1] == gained_line(1) + passed_over_words(3, 1)
    second_files((1, 1), (1, 11), entries=2)
    ran = loaded()
    assert ran.exit_code == 0, ran.output
    assert ran.output.splitlines()[-1] == gained_line(2) + passed_over_words(12, 2)

    # The reports of that load are still in the folder. A load that stops
    # before the two loads reads neither, and one that stops between them
    # reads the first alone.
    stubs.during.clear()
    for first in (72, 73):
        ran = loaded("--steps", str(first))
        assert ran.output.splitlines()[-1] == (
            f"load_demo: the first {first} of 82 steps ran; the company gained 0 "
            "audit entries"
        )
    ran = loaded("--steps", "74")
    assert ran.output.splitlines()[-1] == (
        "load_demo: the first 74 of 82 steps ran; the company gained 0 audit entries"
        + passed_over_words(1, 1)
    )

    # Nothing passed over, and a report that says neither, as a first
    # file's does: the line is the line it was.
    second_files((0, 0), (0, 0), entries=0)
    ran = loaded("--expect-entries", "0")
    assert ran.exit_code == 0, ran.output
    assert ran.output.splitlines()[-1] == gained_line(0)
    for name in (DOCUMENTS_2_REPORT, INSPECTIONS_2_REPORT):
        (folder / name).write_text(dump({"commands_executed": 0}))
    stubs.during.clear()
    assert loaded().output.splitlines()[-1] == gained_line(0)

    # A report that does not parse fails the load, and is not read as one
    # that names no line.
    (folder / INSPECTIONS_2_REPORT).write_text("not a report")
    ran = loaded()
    assert ran.exit_code == 1
    last = ran.output.splitlines()[-1]
    assert last.startswith("load_demo: read the lines passed over failed: ")
    assert f"{folder / INSPECTIONS_2_REPORT} does not parse" in last
    assert "steps ran" not in ran.output
