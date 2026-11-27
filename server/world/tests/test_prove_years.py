"""`prove_years`, `verify_year_end`, `open_year` and `close_year` at small
scale (L9-18 to L9-20 of docs/specs/m1-9-year-end.md): one association of
the small world taken through a year end and one month more by the
program of `make check-years`; the summary and the shards, with no replay;
and the proof stopping at a step that failed, and naming it.

The whole of both years, step 6, a shard run with real associations, the
summary passing on real books and `--expect-replay` on a whole run are
proved by `make check-years SCALE=small` alone.
"""

import dataclasses
import datetime
import json
from collections.abc import Callable
from pathlib import Path
from time import monotonic
from typing import Any
from uuid import UUID

import pytest

from actions.execute import CommandOutcome
from conftest import TwoCompanies, executed, staff_actor
from ledger import statements
from ledger.balances import account_balances
from ledger.models import Account, FiscalYearClose, JournalEntry, Period
from ledger.tests.books import new_books
from tenancy.context import set_company
from world import replay as replaying_module
from world.generator import EVENTS_FILE, WORLD_FILE
from world.loader import ID_MAP_FILE, write_json
from world.management.commands import prove_years
from world.management.commands import verify_ledger as ledger_command
from world.management.commands import verify_statements as statements_command
from world.management.commands import verify_year_end as year_end_command
from world.management.commands.verify_world import Check
from world.tests.conftest import Written
from world.tests.loading import Json, Ran, read_id_map, run
from world.tests.replaying import (
    MONEY_TYPES,
    REPLAY_REPORT_FILE,
    copy_dir,
    failed_checks,
    loaded_dir,
    read_events,
    write_events,
)

# The association of seed 1 at small scale that bills once a year, and
# what the spec's second table under "What the founder should see" gives
# for it, in cents: its two fund balance accounts once 2025 is closed.
ANNUAL = "assoc-002"
OPERATING_ONCE_2025_IS_CLOSED = 11_379_566
RESERVE_ONCE_2025_IS_CLOSED = 26_913_591
# Its replay through 2025-12-31 executes 3 set-up commands and 1,242 money
# commands, and a replay through 2026-01-31 on top of it 241 more.
FIRST_REPLAY = 3 + 1_242
SECOND_REPLAY = 241
THIRTEEN_MONTHS = [
    *(f"2025-{month:02d}" for month in range(1, 13)),
    "2026-01",
]
# What `verify_ledger` and `verify_statements` check for a month, and
# `verify_year_end` for a year, written out here and not imported.
LEDGER_CHECKS = 52
STATEMENT_CHECKS = 36
YEAR_END_CHECKS = (
    "year closed",
    "closing entry",
    "year-end problems",
    "next January",
    "December statements",
    "December balances",
)


@pytest.fixture
def folder(tmp_path: Path, small_world: Written, staff_password: str) -> Path:
    """A folder of its own holding seed 1's small world and its events,
    loaded into a company of its own."""
    world_dir = tmp_path / "world"
    world_dir.mkdir()
    return loaded_dir(world_dir, small_world)


def prove(folder: Path, *flags: str) -> Ran:
    return run("prove_years", folder, *flags)


def open_year(folder: Path, association: str, first_period: str) -> Ran:
    return run(
        "open_year",
        folder,
        "--association",
        association,
        "--first-period",
        first_period,
    )


def close_year(folder: Path, association: str, year: int) -> Ran:
    return run("close_year", folder, "--association", association, "--year", str(year))


def verify_year_end(folder: Path, association: str, year: int = 2025) -> Ran:
    return run(
        "verify_year_end", folder, "--association", association, "--year", str(year)
    )


def _ok(ran: Ran) -> str:
    assert ran.exit_code == 0, ran.output
    return ran.output


def _company(folder: Path) -> UUID:
    return UUID(read_id_map(folder)["company"])


def _association_id(folder: Path, key: str) -> UUID:
    return UUID(read_id_map(folder)["associations"][key])


def _closed_months(folder: Path, key: str) -> list[str]:
    """The closed months of an association, in order, read from the
    database."""
    set_company(_company(folder))
    return [
        first_day.isoformat()[:7]
        for first_day in Period.objects.filter(
            association_id=_association_id(folder, key), status="closed"
        )
        .order_by("first_day")
        .values_list("first_day", flat=True)
    ]


def _entries(folder: Path, name: str) -> list[Json]:
    held: list[Json] = json.loads((folder / "years" / f"{name}.json").read_bytes())
    return held


def _failing(place: int, checks: list[Check]) -> list[Check]:
    """The checks, with the one at `place` made to fail."""
    return [
        dataclasses.replace(check, holds=False) if at == place else check
        for at, check in enumerate(checks)
    ]


# --- L9-18: a year end and one month more ----------------------------------------


@pytest.mark.django_db
def test_small_world_year_end(
    folder: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=the proof's own program takes one association of the small
    world through a year end and one month more, writes what it did, stops
    at a failed year-end check, and on a second run executes no command of
    either replay; each way a year end can be wrong for the world is
    caught;
    fails_when=a step or check fails or is skipped, the entry or a figure
    differs, a failed check or a changed invoice goes unnoticed, or a
    second run replays an event again;
    no_claim=`assoc-002`, seed 1, small scale; thirteen months, not 24;
    `verify_year_end` for 2026 runs only in `make check-years`.
    """
    started = monotonic()
    association_id = _association_id(folder, ANNUAL)
    flags = ("--association", ANNUAL, "--through", "2026-01")
    real_year_end_checks = year_end_command.year_end_checks

    # The first run, with the second of the six year-end checks made to
    # fail by a stub. It gets as far as the year end of 2025 and stops
    # there, naming the step and the year.
    with monkeypatch.context() as patch:
        patch.setattr(
            year_end_command,
            "year_end_checks",
            lambda *arguments: _failing(1, real_year_end_checks(*arguments)),
        )
        first = prove(folder, *flags)
    assert first.exit_code == 1, first.output
    assert f"{ANNUAL}: verify_year_end for 2025 failed: 1 of 6 checks failed" in (
        first.output
    )
    assert "FAILED  closing entry" in first.output
    # In the database twelve periods are closed and the row for 2025
    # exists: the year was closed before its check failed.
    assert _closed_months(folder, ANNUAL) == THIRTEEN_MONTHS[:12]
    row = FiscalYearClose.objects.get(association_id=association_id)
    assert (row.first_month, row.last_day, row.closed_by_type, row.closed_by_id) == (
        datetime.date(2025, 1, 1),
        datetime.date(2025, 12, 31),
        "system",
        None,
    )
    # The run's file holds no entry: the association was not finished.
    assert _entries(folder, ANNUAL) == []
    # Its replays wrote their two runs into the run's own report, which is
    # read here before the next run removes it.
    replays = _entries(folder, f"{ANNUAL}-replay")
    assert [(entry["through"], entry["commands_executed"]) for entry in replays] == [
        ("2025-12-31", FIRST_REPLAY),
        ("2026-01-31", SECOND_REPLAY),
    ]
    assert [entry["commands_issued"] for entry in replays] == [
        FIRST_REPLAY,
        FIRST_REPLAY + SECOND_REPLAY,
    ]
    assert not (folder / REPLAY_REPORT_FILE).exists()

    # The second run, with no stub, goes through.
    second = _ok(prove(folder, *flags))
    assert second.count("\n") == 1 and second.startswith(
        f"{ANNUAL}: 13 months and 1 years closed and verified; "
        f"{13 * LEDGER_CHECKS} ledger checks, {13 * STATEMENT_CHECKS} statement "
        "checks and 6 year-end checks hold; the replays executed 0 commands; in "
    )
    (entry,) = _entries(folder, ANNUAL)
    assert set(entry) == {
        "association",
        "commands_executed",
        "months",
        "years",
        "statements_reconciled",
        "checks",
        "matchings",
        "other_commands_executed",
        "seconds",
        "step_seconds",
    }
    assert entry["association"] == ANNUAL
    # The thirteen months from 2025-01 to 2026-01 in order, and the year.
    assert entry["months"] == THIRTEEN_MONTHS
    assert entry["years"] == [2025]
    assert entry["statements_reconciled"] == 26
    assert entry["checks"] == {
        "ledger": 13 * LEDGER_CHECKS,
        "statements": 13 * STATEMENT_CHECKS,
        "year_end": len(YEAR_END_CHECKS),
    }
    # The run before had done both replays.
    assert entry["commands_executed"] == [0, 0]
    # The two statements of January 2026 taken in, the fee and the interest
    # recorded, the two reconciliations and the close of that month, which
    # the run before never reached.
    assert entry["other_commands_executed"] == 7
    # The two matchings of January, which matched its lines, and the 24 of
    # 2025 again, which matched nothing.
    assert entry["matchings"]["executed"] == 26
    assert entry["matchings"]["lines_matched"] > 0
    assert set(entry["step_seconds"]) == {
        "replay",
        "adopt_world_budget",
        "reconcile_month",
        "close_month",
        "verify_ledger",
        "verify_statements",
        "open_year",
        "close_year",
        "verify_year_end",
    }
    # The steps' times add up to no more than the whole run's, give or
    # take the rounding of each to a thousandth of a second.
    assert 0 < sum(entry["step_seconds"].values()) <= entry["seconds"] + 0.01
    # The run's own report again: both replays executed nothing.
    assert [
        (replayed["commands_executed"], replayed["commands_replayed"])
        for replayed in _entries(folder, f"{ANNUAL}-replay")
    ] == [(0, FIRST_REPLAY), (0, FIRST_REPLAY + SECOND_REPLAY)]
    # `replay-report.json` was not written.
    assert not (folder / REPLAY_REPORT_FILE).exists()
    assert sorted(path.name for path in (folder / "years").iterdir()) == [
        f"{ANNUAL}-replay.json",
        f"{ANNUAL}.json",
    ]

    # The books: thirteen months closed, one year closed with one
    # `year_end` entry dated 2026-01-01, and the two fund balance accounts
    # at the figures of the spec's second table.
    assert _closed_months(folder, ANNUAL) == THIRTEEN_MONTHS
    (closing,) = JournalEntry.objects.filter(
        association_id=association_id, kind="year_end"
    )
    assert closing.entry_date == datetime.date(2026, 1, 1)
    assert FiscalYearClose.objects.get(
        association_id=association_id
    ).closing_entry_id == (closing.id)
    balances = account_balances(association_id, datetime.date(2026, 1, 31))
    by_role = {
        account.role: balances[account.id]
        for account in Account.objects.filter(association_id=association_id)
    }
    assert -by_role["operating_fund_balance"] == OPERATING_ONCE_2025_IS_CLOSED
    assert -by_role["reserve_fund_balance"] == RESERVE_ONCE_2025_IS_CLOSED

    # On the same books, as commands: the months of 2026 are opened and
    # 2025 is closed already, and each says so.
    assert _ok(open_year(folder, ANNUAL, "2026-01")).strip() == (
        f"{ANNUAL} 2026-01: open_next_year ended executed (replayed)"
    )
    assert _ok(close_year(folder, ANNUAL, 2025)).strip() == (
        f"{ANNUAL} 2025: close_fiscal_year ended executed (replayed)"
    )
    # 2026 is another year, closed under a key of its own: its months are
    # open, and the command says so.
    still_open = close_year(folder, ANNUAL, 2026)
    assert still_open.exit_code == 1
    assert still_open.output.splitlines()[0] == (
        f"{ANNUAL} 2026: close_fiscal_year ended rejected_invalid (year_open)"
    )
    # The year end verifies: one line for each of the six checks, by name.
    verified = _ok(verify_year_end(folder, ANNUAL))
    assert verified.splitlines()[-1] == f"{ANNUAL} 2025: all 6 checks hold"
    assert [line.split(":")[0] for line in verified.splitlines()[:-1]] == [
        f"ok      {name}" for name in YEAR_END_CHECKS
    ]

    # Against a copy of the three files in which one vendor invoice of 2025
    # has another amount, it fails: the closing entry, the fund balances
    # and December are no longer what the files give.
    changed = copy_dir(folder, tmp_path / "another-amount")
    assert sorted(path.name for path in changed.iterdir()) == sorted(
        [WORLD_FILE, ID_MAP_FILE, EVENTS_FILE, "load-report.json"]
    )
    events = read_events(changed)
    invoice = next(
        event
        for event in events
        if event["type"] == "vendor_invoice_received"
        and event["association"] == ANNUAL
        and event["date"].startswith("2025")
    )
    invoice["amount_cents"] += 1
    write_events(changed, events)
    against = verify_year_end(changed, ANNUAL)
    assert against.exit_code == 1, against.output
    assert failed_checks(against.output) == [
        "closing entry",
        "next January",
        "December statements",
        "December balances",
    ]
    assert f"{ANNUAL} 2025: 4 of 6 checks failed" in against.output

    # It fails, and names its third check, when a stub makes
    # `year_end_problems` return one line.
    with monkeypatch.context() as patch:
        patch.setattr(
            year_end_command, "year_end_problems", lambda _: ["a year end gone wrong"]
        )
        third = verify_year_end(folder, ANNUAL)
    assert third.exit_code == 1, third.output
    assert failed_checks(third.output) == ["year-end problems"]
    assert "a year end gone wrong" in third.output

    # It fails, and names its fifth, when a stub adds one cent to
    # December's `end_cents`.
    def one_cent_more(association: UUID, first_day: datetime.date) -> Any:
        body = statements.balance_sheet(association, first_day)
        if body is not None and first_day == datetime.date(2025, 12, 1):
            body["funds"][0]["fund_balance"]["end_cents"] += 1
        return body

    with monkeypatch.context() as patch:
        patch.setattr(
            statements_command,
            "STATEMENTS",
            tuple(
                (name, one_cent_more if name == "balance sheet" else function)
                for name, function in statements_command.STATEMENTS
            ),
        )
        fifth = verify_year_end(folder, ANNUAL)
    assert fifth.exit_code == 1, fifth.output
    assert failed_checks(fifth.output) == ["December statements"]
    # With the stubs gone it holds again.
    assert _ok(verify_year_end(folder, ANNUAL)).splitlines()[-1] == (
        f"{ANNUAL} 2025: all 6 checks hold"
    )
    # The time this test took is written in docs/progress/m1-child-9.md.
    # It is expected to be under 180 seconds, and is not asserted.
    print(f"test_small_world_year_end took {monotonic() - started:.1f} seconds")
    print(f"step_seconds of the second run: {entry['step_seconds']}")


# --- L9-19: the summary and the shards, with no replay ---------------------------

KEYS = ["assoc-001", "assoc-002", "assoc-003"]
ALL_MONTHS = [f"{year}-{month:02d}" for year in (2025, 2026) for month in range(1, 13)]
# What the hand-written world's replays executed: three commands of
# set-up each, and 40, 50 and 60 money commands.
REPLAYED = {"assoc-001": [33, 10], "assoc-002": [43, 10], "assoc-003": [53, 10]}
COMMANDS = 3 * 3 + 40 + 50 + 60


def _entry(key: str, **changes: Any) -> Json:
    """One association's entry as a whole run of both years writes it."""
    return {
        "association": key,
        "commands_executed": REPLAYED[key],
        "months": list(ALL_MONTHS),
        "years": [2025, 2026],
        "statements_reconciled": 48,
        "checks": {"ledger": 24 * 52, "statements": 24 * 36, "year_end": 12},
        "matchings": {"executed": 48, "lines_matched": 500},
        "other_commands_executed": 300,
        "seconds": 1.5,
        "step_seconds": {},
        **changes,
    }


def _shard_files(folder: Path, shards: dict[int, Any], of: int = 2) -> Path:
    """Write hand-written shard files into a new `years/` of `folder`: for
    each shard its entries, or whatever else a broken file holds."""
    years = folder / "years"
    years.mkdir(exist_ok=True)
    for path in years.iterdir():
        path.unlink()
    for shard, entries in shards.items():
        write_json(years / f"{shard}-of-{of}.json", entries)
    return folder


def _complete() -> dict[int, list[Json]]:
    """The two shard files of a complete run of three associations: the
    first and the third in shard 1, and the second in shard 2."""
    return {
        1: [_entry("assoc-001"), _entry("assoc-003")],
        2: [_entry("assoc-002")],
    }


def _with(key: str, **changes: Any) -> dict[int, list[Json]]:
    """The complete set, with one association's entry changed."""
    return {
        shard: [
            _entry(entry["association"], **changes)
            if entry["association"] == key
            else entry
            for entry in entries
        ]
        for shard, entries in _complete().items()
    }


def _checks(**changes: int) -> dict[str, int]:
    return {"ledger": 24 * 52, "statements": 24 * 36, "year_end": 12, **changes}


# Each broken set of files, with the words the file half says about it.
BROKEN: dict[str, tuple[Callable[[], dict[int, Any]], str]] = {
    "a missing file": (
        lambda: {1: _complete()[1]},
        "2-of-2.json does not exist",
    ),
    "a missing association": (
        lambda: {1: [_entry("assoc-001")], 2: _complete()[2]},
        "assoc-003 is in the files 0 times, not once",
    ),
    "a doubled association": (
        lambda: {1: _complete()[1], 2: [_entry("assoc-002"), _entry("assoc-003")]},
        "assoc-003 is in the files 2 times, not once",
    ),
    "a month missing": (
        lambda: _with("assoc-002", months=ALL_MONTHS[:-1]),
        "assoc-002: months is ",
    ),
    "a month listed twice in place of another": (
        lambda: _with("assoc-002", months=[*ALL_MONTHS[:6], *ALL_MONTHS[5:-1]]),
        "assoc-002: months is ",
    ),
    "two months out of order": (
        lambda: _with(
            "assoc-001", months=[ALL_MONTHS[1], ALL_MONTHS[0], *ALL_MONTHS[2:]]
        ),
        "assoc-001: months is ",
    ),
    "a missing year": (
        lambda: _with("assoc-003", years=[2025]),
        "assoc-003: years is [2025], not [2025, 2026]",
    ),
    "a statement short": (
        lambda: _with("assoc-001", statements_reconciled=47),
        "assoc-001: statements_reconciled is 47, not 48",
    ),
    "a statement too many": (
        lambda: _with("assoc-001", statements_reconciled=49),
        "assoc-001: statements_reconciled is 49, not 48",
    ),
    "a ledger check short": (
        lambda: _with("assoc-002", checks=_checks(ledger=24 * 52 - 1)),
        "assoc-002: ledger checks is 1247, not 1248",
    ),
    "a ledger check too many": (
        lambda: _with("assoc-002", checks=_checks(ledger=24 * 52 + 1)),
        "assoc-002: ledger checks is 1249, not 1248",
    ),
    "a statement check short": (
        lambda: _with("assoc-003", checks=_checks(statements=24 * 36 - 1)),
        "assoc-003: statement checks is 863, not 864",
    ),
    "a statement check too many": (
        lambda: _with("assoc-003", checks=_checks(statements=24 * 36 + 1)),
        "assoc-003: statement checks is 865, not 864",
    ),
    "a year-end check short": (
        lambda: _with("assoc-001", checks=_checks(year_end=11)),
        "assoc-001: year-end checks is 11, not 12",
    ),
    "a year-end check too many": (
        lambda: _with("assoc-001", checks=_checks(year_end=13)),
        "assoc-001: year-end checks is 13, not 12",
    ),
    "an association of no world": (
        lambda: (
            {1: [*_complete()[1], _entry("assoc-002") | {"association": "x"}]}
            | {2: _complete()[2]}
        ),
        "x is in the files and is no association of the world",
    ),
    "a file that is no list": (
        lambda: {1: _complete()[1], 2: {"association": "assoc-002"}},
        "2-of-2.json is not a JSON array of entries",
    ),
}


@pytest.mark.django_db
def test_summary_and_shards(tmp_path: Path, two_companies: TwoCompanies) -> None:
    """protects=the long check's last word cannot be yes when an
    association is missing, doubled or short of a month;
    fails_when=a broken set of files, or books that are not closed, pass
    the summary; a key lands in no shard or in two;
    no_claim=hand-written files; the fixture's books.
    """
    # The file half, on hand-written shard files for a hand-written world
    # of three associations: a complete set passes, with its totals.
    folder = _shard_files(tmp_path, _complete())
    totals, problems = prove_years.file_half(folder, 2, KEYS, COMMANDS)
    assert problems == []
    assert totals == {
        "associations": 3,
        "months": 72,
        "years": 6,
        "statements": 144,
        "ledger checks": 3 * 24 * 52,
        "statement checks": 3 * 24 * 36,
        "year-end checks": 36,
        "commands": 159,
    }
    # And each broken set fails, in words that say what is wrong with it.
    for name, (broken, words) in BROKEN.items():
        _, problems = prove_years.file_half(
            _shard_files(tmp_path, broken()), 2, KEYS, COMMANDS
        )
        assert len(problems) >= 1, name
        assert any(words in problem for problem in problems), (name, problems)
    # A missing file is the missing association's too, and nothing else.
    _, problems = prove_years.file_half(
        _shard_files(tmp_path, {1: _complete()[1]}), 2, KEYS, COMMANDS
    )
    assert len(problems) == 3 and "assoc-002 is in the files 0 times" in problems[1]
    assert "the replays executed 106 commands" in problems[2]
    # The commands the files report against what the world's events give:
    # one more and one fewer both fail, on that count alone.
    _shard_files(tmp_path, _complete())
    for commands in (COMMANDS + 1, COMMANDS - 1):
        _, problems = prove_years.file_half(tmp_path, 2, KEYS, commands)
        assert problems == [
            f"the replays executed 159 commands, and the world's events give {commands}"
        ]
    one_more = _with("assoc-003", commands_executed=[53, 11])
    _, problems = prove_years.file_half(
        _shard_files(tmp_path, one_more), 2, KEYS, COMMANDS
    )
    assert problems == [
        "the replays executed 160 commands, and the world's events give 159"
    ]
    # The same complete set read as four shards is short of two files.
    _, problems = prove_years.file_half(
        _shard_files(tmp_path, _complete()), 4, KEYS, COMMANDS
    )
    assert sum("does not exist" in problem for problem in problems) == 4

    # The database half is told the months and the numbers to expect. The
    # fixture's second association has one closed month, January 2025, one
    # closed fiscal year, and one bank statement, which is reconciled.
    company = two_companies.a
    set_company(company.id)
    mine = {"second": str(company.association_ids[1])}
    assert prove_years.database_problems(mine, ["2025-01"], 1, 1) == []
    # Told the 24 months, 2 years and 48 statements of the world, it fails
    # on each of the three.
    problems = prove_years.database_problems(mine, ALL_MONTHS, 2, 48)
    assert problems == [
        (
            "second: 1 months are closed, from 2025-01 to 2025-01, not the 24 from "
            "2025-01 to 2026-12"
        ),
        "second: 1 fiscal years are closed, not 2",
        "second: 1 bank statements, 1 of them reconciled, not 48 and all reconciled",
    ]
    # Each of the three on its own, and a statement that is not reconciled.
    assert len(prove_years.database_problems(mine, ["2025-02"], 1, 1)) == 1
    assert len(prove_years.database_problems(mine, ["2025-01"], 0, 1)) == 1
    assert len(prove_years.database_problems(mine, ["2025-01"], 1, 2)) == 1
    # The first association has no closed month, no closed year and no
    # bank statement: it passes when told nothing is closed, and both are
    # looked at when both are named.
    first = {"first": str(company.association_ids[0])}
    assert prove_years.database_problems(first, [], 0, 0) == []
    assert len(prove_years.database_problems(mine | first, ["2025-01"], 1, 1)) == 3
    # A statement that is taken in and not reconciled is not one of the
    # reconciled; once it is reconciled it is.
    admin = staff_actor(company.admin_id)
    third = new_books(admin)
    account = executed(
        "open_bank_account",
        {
            "association_id": str(third.association_id),
            "account_role": "operating_cash",
            "name": "An account of its own",
            "opened_on": "2025-01-01",
            "opening_balance_cents": 0,
        },
        admin,
    )
    statement = executed(
        "import_bank_statement",
        {
            "bank_account_id": account["bank_account_id"],
            "period": "2025-01",
            "opening_balance_cents": 0,
            "closing_balance_cents": 0,
            "lines": [],
        },
        admin,
    )
    unreconciled = {"third": str(third.association_id)}
    assert prove_years.database_problems(unreconciled, [], 0, 1) == [
        "third: 1 bank statements, 0 of them reconciled, not 1 and all reconciled"
    ]
    executed(
        "reconcile_bank_account", {"statement_id": statement["statement_id"]}, admin
    )
    assert prove_years.database_problems(unreconciled, [], 0, 1) == []

    # The shards. For the three keys of the small world and 1, 2 and 4
    # shards, every key is in exactly one shard.
    for shards in (1, 2, 4):
        held = [
            prove_years.shard_keys(KEYS[::-1], shard, shards)
            for shard in range(1, shards + 1)
        ]
        assert sorted(key for keys in held for key in keys) == KEYS, shards
    # With two, the first holds two associations; with four, one is empty.
    assert prove_years.shard_keys(KEYS, 1, 2) == ["assoc-001", "assoc-003"]
    assert prove_years.shard_keys(KEYS, 2, 2) == ["assoc-002"]
    assert [prove_years.shard_keys(KEYS, shard, 4) for shard in (1, 2, 3, 4)] == [
        ["assoc-001"],
        ["assoc-002"],
        ["assoc-003"],
        [],
    ]
    # Fifty keys in four shards: 13, 13, 12 and 12, and none twice.
    fifty = [f"assoc-{number:03d}" for number in range(1, 51)]
    four = [prove_years.shard_keys(fifty, shard, 4) for shard in (1, 2, 3, 4)]
    assert [len(keys) for keys in four] == [13, 13, 12, 12]
    assert sorted(key for keys in four for key in keys) == fifty
    assert four[3][:2] == ["assoc-004", "assoc-008"]

    # The check behind `--expect-replay`. A second run executes the two
    # matchings of each month again, which match nothing, and a third run
    # none: both pass.
    quiet = {
        "association": "assoc-002",
        "commands_executed": [0, 0],
        "other_commands_executed": 0,
    }
    second_run = {**quiet, "matchings": {"executed": 48, "lines_matched": 0}}
    third_run = {**quiet, "matchings": {"executed": 0, "lines_matched": 0}}
    assert prove_years.replay_problems(second_run) == []
    assert prove_years.replay_problems(third_run) == []
    # It fails with a command executed by a replay, the first or the
    # second; with one other command executed; and with one line matched.
    for change in (
        {"commands_executed": [1, 0]},
        {"commands_executed": [0, 1]},
        {"other_commands_executed": 1},
        {"matchings": {"executed": 48, "lines_matched": 1}},
    ):
        problems = prove_years.replay_problems({**second_run, **change})
        assert len(problems) == 1 and problems[0].startswith("assoc-002: "), change
    assert len(prove_years.replay_problems(_entry("assoc-001"))) == 3


def _hand_written_folder(folder: Path, association_ids: dict[str, str]) -> Path:
    """A folder holding a hand-written world of three associations, an
    id-map.json that gives them the ids named, and an event file of 150
    money events and three that are not."""
    write_json(
        folder / WORLD_FILE,
        {"seed": 1, "scale": "small", "associations": [{"key": key} for key in KEYS]},
    )
    write_json(
        folder / ID_MAP_FILE,
        {
            "company": "01960000-0000-7000-8000-0000000000c9",
            "associations": association_ids,
        },
    )
    events: list[Json] = []
    for key, (first, second) in REPLAYED.items():
        events += [
            {
                "type": "payment_received",
                "seq": number,
                "date": "2025-01-05",
                "association": key,
            }
            for number in range(first + second - 3)
        ]
        events.append(
            {
                "type": "bank_statement",
                "seq": 1,
                "date": "2025-01-31",
                "association": key,
            }
        )
    write_events(folder, events)
    return folder


@pytest.mark.django_db
def test_the_summary_command_reads_the_files_and_the_database(
    tmp_path: Path, two_companies: TwoCompanies
) -> None:
    """`prove_years --summary 2` counts the money events from the event
    file itself, prints the totals of the shard files, and reads the books
    of every association of id-map.json: with complete files and books
    that are not closed it exits 1 and says what the books lack; and an
    association that id-map.json does not hold is a problem of its own."""
    company = two_companies.a
    second = str(company.association_ids[1])
    folder = _hand_written_folder(tmp_path, dict.fromkeys(KEYS, second))
    write_json(
        folder / ID_MAP_FILE,
        {"company": str(company.id), "associations": dict.fromkeys(KEYS, second)},
    )
    _shard_files(folder, _complete())
    assert prove_years.money_events(folder / EVENTS_FILE) == 150

    ran = prove(folder, "--summary", "2")
    assert ran.exit_code == 1, ran.output
    # The file half holds: the totals are the complete set's.
    assert (
        "2 shards: 3 associations, 72 months closed, 6 years closed, 144 "
        "statements reconciled, 3744 ledger checks, 2592 statement checks, 36 "
        "year-end checks, 159 commands executed by the replays"
    ) in ran.output
    # The database half does not: the fixture's books have one closed
    # month, one closed year and one statement, under each of the keys.
    assert ran.output.count("1 months are closed") == 3
    assert ran.output.count("1 fiscal years are closed, not 2") == 3
    assert ran.output.count("1 bank statements, 1 of them reconciled") == 3
    assert "the summary does not hold: 9 problems" in ran.output
    assert "the summary holds" not in ran.output

    # One event more in the file is one command the replays did not
    # execute.
    events = read_events(folder)
    write_events(folder, [*events, {**events[0], "type": "reserve_transfer"}])
    ran = prove(folder, "--summary", "2")
    assert (
        "the replays executed 159 commands, and the world's events give 160"
        in ran.output
    )
    assert "the summary does not hold: 10 problems" in ran.output
    write_events(folder, events)

    # An association of the world that id-map.json does not hold.
    write_json(
        folder / ID_MAP_FILE,
        {"company": str(company.id), "associations": {"assoc-001": second}},
    )
    ran = prove(folder, "--summary", "2")
    assert ran.exit_code == 1, ran.output
    for key in ("assoc-002", "assoc-003"):
        assert f"{key} is not in " in ran.output
    assert "the summary does not hold: 5 problems" in ran.output
    # With a broken file the totals are still printed, and say less.
    _shard_files(folder, {1: _complete()[1]})
    ran = prove(folder, "--summary", "2")
    assert "2 shards: 2 associations, 48 months closed" in ran.output
    # `--summary` takes no month and no `--expect-replay`.
    for flags in (("--through", "2026-03"), ("--expect-replay",)):
        refused = prove(folder, "--summary", "2", *flags)
        assert refused.exit_code != 0
        assert "takes neither" in refused.output


BAD_ARGUMENTS: tuple[tuple[str, ...], ...] = (
    ("--shard", "5/4"),
    ("--shard", "0/4"),
    ("--shard", "1/0"),
    ("--shard", "2"),
    ("--shard", "one/four"),
    ("--association", "assoc-001", "--through", "2025-06"),
    ("--association", "assoc-001", "--through", "2027-01"),
    ("--association", "assoc-001", "--through", "2026-13"),
    ("--shard", "1/4", "--through", "2025-12"),
    ("--summary", "0"),
    ("--summary", "four"),
    ("--association", "assoc-001", "--shard", "1/4"),
    (),
)


@pytest.mark.parametrize("flags", BAD_ARGUMENTS, ids=" ".join)
def test_prove_years_refuses_a_bad_argument(
    tmp_path: Path, flags: tuple[str, ...]
) -> None:
    """A shard whose number is not from 1 to the number of shards, a
    `--through` that is not a month of 2026, no association, shard or
    summary, and two of them at once are each refused as a bad argument
    is, with nothing run and nothing written."""
    folder = _hand_written_folder(tmp_path, {})
    before = sorted(path.name for path in folder.iterdir())

    def must_not_run(*arguments: Any) -> Json:
        raise AssertionError(f"an association was run: {arguments}")

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(prove_years, "prove_association", must_not_run)
        ran = prove(folder, *flags)
    assert ran.exit_code != 0, ran.output
    assert ran.output.startswith("Error: "), ran.output
    assert sorted(path.name for path in folder.iterdir()) == before
    assert not (folder / "years").exists()


def test_a_shard_stops_at_its_first_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With a stub in place of the function that runs one association,
    which succeeds for the first of a shard's two and fails for the second,
    the run exits 1 naming the second, its step and what the step was for,
    and the shard's file holds the first one's entry. A shard with no
    association writes an empty list and exits 0."""
    ids = {
        key: f"01960000-0000-7000-8000-00000000000{number}"
        for number, key in enumerate(KEYS, start=1)
    }
    folder = _hand_written_folder(tmp_path, ids)
    calls: list[tuple[str, str, int, str | None, str]] = []

    def stub(
        folder: Path,
        target: Any,
        events: list[Json],
        through: str | None,
        report_file: str,
    ) -> Json:
        key = target.association_key
        calls.append((key, target.association_id, len(events), through, report_file))
        # Every event handed over is the association's own.
        assert {event["association"] for event in events} == {key}
        if key == "assoc-003":
            raise prove_years.StepFailed(
                "close_month",
                "2025-07",
                "close_period ended rejected_invalid (not_reconciled): Reserve account",
            )
        return _entry(key)

    monkeypatch.setattr(prove_years, "prove_association", stub)
    # A file left by an earlier run of the same shard is removed first.
    _shard_files(folder, {1: [_entry("assoc-002")]})
    write_json(folder / "years" / "1-of-2-replay.json", [{"run": 1}])

    ran = prove(folder, "--shard", "1/2")
    assert ran.exit_code == 1, ran.output
    # One line for the association that went through, and the failure:
    # the association, the step, and the month it was for.
    assert ran.output.splitlines()[0].startswith(
        "assoc-001: 24 months and 2 years closed and verified; 1248 ledger checks, "
        "864 statement checks and 12 year-end checks hold; the replays executed "
        "43 commands; in "
    )
    assert ran.output.splitlines()[-1] == (
        "assoc-003: close_month for 2025-07 failed: close_period ended "
        "rejected_invalid (not_reconciled): Reserve account"
    )
    # The shard's two associations, in key order, each with its own id and
    # its own events, the whole of both years, and the shard's own report.
    assert calls == [
        ("assoc-001", ids["assoc-001"], 41, None, "years/1-of-2-replay.json"),
        ("assoc-003", ids["assoc-003"], 61, None, "years/1-of-2-replay.json"),
    ]
    # The shard's file holds the first one's entry, and the report of the
    # earlier run is gone.
    assert _entries(folder, "1-of-2") == [_entry("assoc-001")]
    assert not (folder / "years" / "1-of-2-replay.json").exists()

    # The other shard goes through, with the month to stop after handed on.
    calls.clear()
    ran = prove(folder, "--shard", "2/2", "--through", "2026-03")
    assert ran.exit_code == 0, ran.output
    assert calls == [
        ("assoc-002", ids["assoc-002"], 51, "2026-03", "years/2-of-2-replay.json")
    ]
    assert _entries(folder, "2-of-2") == [_entry("assoc-002")]
    # A shard with no association writes an empty list and exits 0.
    calls.clear()
    ran = prove(folder, "--shard", "4/4")
    assert (ran.exit_code, ran.output, calls) == (0, "", [])
    assert _entries(folder, "4-of-4") == []
    # One association by name: its files are named for it.
    ran = prove(folder, "--association", "assoc-002")
    assert ran.exit_code == 0, ran.output
    assert calls == [
        ("assoc-002", ids["assoc-002"], 51, None, "years/assoc-002-replay.json")
    ]
    assert _entries(folder, "assoc-002") == [_entry("assoc-002")]
    # With `--expect-replay` the same run exits 1: its entry says commands
    # were executed. With an entry that says none were, it exits 0.
    ran = prove(folder, "--association", "assoc-002", "--expect-replay")
    assert ran.exit_code == 1, ran.output
    assert "assoc-002: the replays executed [43, 10] commands, not none" in ran.output
    assert "assoc-002: 300 commands outside the replays were executed" in ran.output
    assert "assoc-002: the matchings matched 500 lines, not none" in ran.output
    monkeypatch.setattr(
        prove_years,
        "prove_association",
        lambda *arguments: _entry(
            "assoc-002",
            commands_executed=[0, 0],
            other_commands_executed=0,
            matchings={"executed": 48, "lines_matched": 0},
        ),
    )
    ran = prove(folder, "--association", "assoc-002", "--expect-replay")
    assert ran.exit_code == 0, ran.output
    # An association the world does not hold is refused before anything
    # is written.
    ran = prove(folder, "--association", "assoc-999")
    assert ran.exit_code == 1
    assert "assoc-999 is not an association of this world" in ran.output
    assert not (folder / "years" / "assoc-999.json").exists()


# --- L9-20: the proof stops at a step that failed, and names it --------------------


@pytest.mark.django_db
def test_prove_years_stops_at_a_failed_reconciliation(folder: Path) -> None:
    """protects=a month whose bank does not agree stops the proof and is
    named, and the world's own commands say why the year cannot close;
    fails_when=it goes on, or names the wrong step or month;
    no_claim=one payment changed by a cent.
    """
    # One owner payment dated from the 5th to the 20th of January 2025 is
    # raised by one cent in the event file before the run: the bank's
    # deposit of that day no longer agrees with the books.
    events = read_events(folder)
    payment = next(
        event
        for event in events
        if event["type"] == "payment_received"
        and event["association"] == ANNUAL
        and "2025-01-05" <= event["date"] <= "2025-01-20"
    )
    payment["amount_cents"] += 1
    write_events(folder, events)

    ran = prove(folder, "--association", ANNUAL)
    assert ran.exit_code == 1, ran.output
    assert ran.output.startswith(f"{ANNUAL}: reconcile_month for 2025-01 failed: ")
    assert "reconcile_bank_account ended rejected_invalid (unmatched_lines)" in (
        ran.output
    )
    # January is open, and nothing after it was tried.
    assert _closed_months(folder, ANNUAL) == []
    assert _entries(folder, ANNUAL) == []
    assert [
        (entry["through"], entry["commands_executed"])
        for entry in _entries(folder, f"{ANNUAL}-replay")
    ] == [("2025-12-31", FIRST_REPLAY)]

    # On those books the year end does not verify, and its first check is
    # among the failed: there is no closed year.
    verified = verify_year_end(folder, ANNUAL)
    assert verified.exit_code == 1, verified.output
    failed = failed_checks(verified.output)
    assert failed[0] == "year closed"
    assert "FAILED  year closed: expected closed by system:None, found no closed " in (
        verified.output
    )
    # The world's own commands say why the year cannot close, and that the
    # next twelve months can be opened all the same.
    closed = close_year(folder, ANNUAL, 2025)
    assert closed.exit_code == 1
    assert closed.output.splitlines()[0] == (
        f"{ANNUAL} 2025: close_fiscal_year ended rejected_invalid (year_open)"
    )
    assert _ok(open_year(folder, ANNUAL, "2026-01")).strip() == (
        f"{ANNUAL} 2026-01: open_next_year ended executed"
    )
    set_company(_company(folder))
    association_id = _association_id(folder, ANNUAL)
    assert Period.objects.filter(association_id=association_id).count() == 24
    assert not FiscalYearClose.objects.filter(association_id=association_id).exists()
    # A second opening of the same months is a replay, and the months after
    # them are refused while 24 are open.
    assert _ok(open_year(folder, ANNUAL, "2026-01")).strip().endswith(" (replayed)")
    too_many = open_year(folder, ANNUAL, "2027-01")
    assert too_many.exit_code == 1
    assert too_many.output.splitlines()[0] == (
        f"{ANNUAL} 2027-01: open_next_year ended rejected_invalid (too_many_open)"
    )


@pytest.mark.django_db
def test_prove_years_stops_at_a_failed_check(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=a failed check of the books or of the statements stops the
    proof and is named;
    fails_when=it goes on past a check that did not hold, or names the
    wrong step or month;
    no_claim=two stubbed checks; of the nine steps four are made to fail by
    a test, and the other five rest on the one rule the function has for
    all.
    """
    real_ledger_checks = ledger_command.ledger_checks
    real_statement_checks = statements_command.statement_checks

    def ledger_checks(target: Any, period: str, want: Any) -> list[Check]:
        checks = real_ledger_checks(target, period, want)
        return _failing(3, checks) if period == "2025-02" else checks

    def statement_checks(
        target: Any, period: str, want: Any, monthly: Any
    ) -> tuple[list[Check], float]:
        checks, elapsed = real_statement_checks(target, period, want, monthly)
        return (_failing(7, checks) if period == "2025-02" else checks), elapsed

    # With one check of the books made to fail for February, the proof
    # stops at `verify_ledger` for that month.
    with monkeypatch.context() as patch:
        patch.setattr(ledger_command, "ledger_checks", ledger_checks)
        ran = prove(folder, "--association", ANNUAL)
    assert ran.exit_code == 1, ran.output
    assert ran.output.startswith(
        f"{ANNUAL}: verify_ledger for 2025-02 failed: 1 of {LEDGER_CHECKS} checks "
        "failed, the first: FAILED  "
    )
    # January and February are closed, and March was not tried.
    assert _closed_months(folder, ANNUAL) == ["2025-01", "2025-02"]
    assert _entries(folder, ANNUAL) == []

    # Run again on the same books with that stub gone and one check of the
    # statements made to fail for February: the proof gets one step further
    # and stops at `verify_statements` for that month.
    with monkeypatch.context() as patch:
        patch.setattr(statements_command, "statement_checks", statement_checks)
        ran = prove(folder, "--association", ANNUAL)
    assert ran.exit_code == 1, ran.output
    assert ran.output.startswith(
        f"{ANNUAL}: verify_statements for 2025-02 failed: 1 of {STATEMENT_CHECKS} "
        "checks failed, the first: FAILED  "
    )
    assert _closed_months(folder, ANNUAL) == ["2025-01", "2025-02"]
    assert _entries(folder, ANNUAL) == []
    # The second run's replay executed nothing: the first had done it.
    assert [
        (entry["through"], entry["commands_executed"])
        for entry in _entries(folder, f"{ANNUAL}-replay")
    ] == [("2025-12-31", 0)]


# --- What a caller has already read ------------------------------------------------


@pytest.mark.django_db
def test_the_replay_takes_what_a_caller_has_read(folder: Path) -> None:
    """`replay` and `reconcile_month` work from the association and the
    events a caller hands them, and `replay` writes its run into the report
    file the caller names; each step of a reconciliation says which command
    it was, whether it was a replay, and how many lines a matching
    matched. Called without those keywords they read the files as before."""
    target = replaying_module.read_target(folder, ANNUAL)
    mine = [event for event in read_events(folder) if event["association"] == ANNUAL]
    first_ten_days = [event for event in mine if event["date"] <= "2025-01-10"]
    money = [event for event in first_ten_days if event["type"] in MONEY_TYPES]
    assert 0 < len(money) < len(first_ten_days) < len(mine)
    (folder / "years").mkdir()

    # Only the events handed over are recorded, though the day asked for
    # is the month's last and the file holds the whole month.
    entry = replaying_module.replay(
        folder,
        ANNUAL,
        datetime.date(2025, 1, 31),
        report_file="years/mine.json",
        target=target,
        events=first_ten_days,
    )
    assert (entry["run"], entry["commands_issued"], entry["commands_executed"]) == (
        1,
        3 + len(money),
        3 + len(money),
    )
    assert entry["events_skipped"] == len(first_ten_days) - len(money)
    # The run is in the file named, and `replay-report.json` was not
    # written.
    assert _entries(folder, "mine") == [entry]
    assert not (folder / REPLAY_REPORT_FILE).exists()
    # Events of another association in the list are passed over, and a
    # later day in the list is not recorded before its day.
    again = replaying_module.replay(
        folder,
        ANNUAL,
        datetime.date(2025, 1, 10),
        report_file="years/mine.json",
        target=target,
        events=read_events(folder),
    )
    assert (again["run"], again["commands_issued"], again["commands_executed"]) == (
        2,
        3 + len(money),
        0,
    )
    # Without the keywords the files are read, as before: the rest of
    # January is recorded and the run goes into `replay-report.json`.
    whole = replaying_module.replay(folder, ANNUAL, datetime.date(2025, 1, 31))
    january = [
        event
        for event in mine
        if event["date"] <= "2025-01-31" and event["type"] in MONEY_TYPES
    ]
    assert (whole["run"], whole["commands_issued"], whole["commands_executed"]) == (
        1,
        3 + len(january),
        len(january) - len(money),
    )
    assert len(_entries(folder, "mine")) == 2
    assert json.loads((folder / REPLAY_REPORT_FILE).read_bytes()) == [whole]

    # A reconciliation from a list that holds no statement of the month
    # has nothing to take in.
    with pytest.raises(replaying_module.ReplayError, match="has no bank_statement"):
        replaying_module.reconcile_month(
            folder, ANNUAL, "2025-01", target=target, events=first_ten_days
        )
    # From the association's own events it goes through, and each step
    # says what it was.
    steps = replaying_module.reconcile_month(
        folder, ANNUAL, "2025-01", target=target, events=mine
    )
    assert all(step.executed and not step.replayed for step in steps)
    assert [step.command for step in steps] == [
        "import_bank_statement",
        "match_bank_statement",
        "record_bank_item",
        "reconcile_bank_account",
        "import_bank_statement",
        "match_bank_statement",
        "record_bank_item",
        "reconcile_bank_account",
    ]
    matched = [step.lines_matched for step in steps]
    assert matched[1] > 0 and matched[0] == matched[2] == matched[3] == 0
    assert f": matched {matched[1]} lines, " in steps[1].text
    # A second time, from the file: every step is a replay but the two
    # matchings, which run again and match nothing.
    second = replaying_module.reconcile_month(folder, ANNUAL, "2025-01")
    assert [(step.command, step.replayed, step.lines_matched) for step in second] == [
        ("import_bank_statement", True, 0),
        ("match_bank_statement", False, 0),
        ("reconcile_bank_account", True, 0),
        ("import_bank_statement", True, 0),
        ("match_bank_statement", False, 0),
        ("reconcile_bank_account", True, 0),
    ]
    # The month closes and the next twelve open from the same `Target`.
    closed = replaying_module.close_month(folder, ANNUAL, "2025-01", target=target)
    opened = replaying_module.open_year(folder, ANNUAL, "2026-01", target=target)
    assert (closed.outcome, opened.outcome) == ("executed", "executed")
    refused = replaying_module.close_year(folder, ANNUAL, 2025, target=target)
    assert (refused.outcome, refused.error_code) == ("rejected_invalid", "year_open")
    # Another year is another call, under a key of its own.
    refused = replaying_module.close_year(folder, ANNUAL, 2026, target=target)
    assert (refused.outcome, refused.error_code) == ("rejected_invalid", "year_open")
    assert _closed_months(folder, ANNUAL) == ["2025-01"]


def test_open_year_and_close_year_refuse_what_is_no_month_or_year(
    tmp_path: Path,
) -> None:
    """`open_year` takes a month written YYYY-MM and `close_year` a year
    from 2000 to 2099, and both name a folder that holds no world."""
    for first_period in ("2026", "2026-13", "26-01"):
        ran = open_year(tmp_path, ANNUAL, first_period)
        assert ran.exit_code == 1
        assert ran.output == f"{first_period!r} is not a month written YYYY-MM"
    for year in (1999, 2100):
        ran = close_year(tmp_path, ANNUAL, year)
        assert ran.exit_code == 1
        assert ran.output == f"{year} is not a year from 2000 to 2099"
    for ran in (
        open_year(tmp_path, ANNUAL, "2026-01"),
        close_year(tmp_path, ANNUAL, 2025),
        verify_year_end(tmp_path, ANNUAL),
    ):
        assert ran.exit_code == 1
        assert "world.json does not exist" in ran.output
    assert verify_year_end(tmp_path, ANNUAL, 2099).output == (
        "2099 is not a year from 2000 to 2098"
    )


# --- The order of the steps, and the one rule for a step that fails ---------------


def _outcome(
    outcome: str = "executed",
    error_code: str | None = None,
    detail: str | None = None,
    replayed: bool = False,
) -> CommandOutcome:
    return CommandOutcome(
        outcome=outcome,
        result={},
        audit_id=None,
        error_code=error_code,
        detail=detail,
        replayed=replayed,
    )


class _Stubs:
    """Stand-ins for the nine kinds of step, which note the order they are
    called in and can be told to fail one step for one month, year or day."""

    def __init__(self, patch: pytest.MonkeyPatch) -> None:
        self.calls: list[tuple[str, str]] = []
        # The step to fail, what it is for, and how: a refused command, an
        # error raised, or a check that does not hold.
        self.fail: tuple[str, str, Any] | None = None
        # Whether every command but a matching is a replay, as on a second
        # run, and whether the matchings are replays too, as on a third.
        self.replayed = False
        self.matchings_replayed = False
        # What every step must be handed: the association and, where it
        # reads them, its events and the name of the replays' report.
        self.target: Any = None
        self.events: list[Json] = []
        for name in (
            "replay",
            "adopt_world_budget",
            "reconcile_month",
            "close_month",
            "open_year",
            "close_year",
        ):
            patch.setattr(prove_years, name, self._step(name))
        for name in ("expected", "expected_statements", "oracle_budget"):
            patch.setattr(prove_years, name, lambda *arguments: None)
        patch.setattr(ledger_command, "ledger_checks", self._checks("verify_ledger"))
        patch.setattr(
            statements_command,
            "statement_checks",
            lambda target, period, *rest: (
                self._checks("verify_statements")(target, period),
                0.0,
            ),
        )
        patch.setattr(year_end_command, "year_end_expected", lambda *arguments: None)
        patch.setattr(
            year_end_command, "year_end_checks", self._checks("verify_year_end")
        )

    def _failing(self, step: str, what_for: str) -> Any:
        self.calls.append((step, what_for))
        if self.fail is not None and self.fail[:2] == (step, what_for):
            return self.fail[2]
        return None

    def _step(self, name: str) -> Callable[..., Any]:
        def step(
            folder: Path, key: str, what: Any, *arguments: Any, **keywords: Any
        ) -> Any:
            what_for = (
                what.isoformat() if isinstance(what, datetime.date) else str(what)
            )
            # Every step is handed what was read once, by keyword.
            handed: dict[str, Any] = {"target": self.target}
            if name in ("replay", "reconcile_month"):
                handed["events"] = self.events
            if name == "replay":
                handed["report_file"] = "x.json"
            assert keywords == handed, (name, sorted(keywords))
            assert keywords["target"] is self.target
            failure = self._failing(name, what_for)
            if isinstance(failure, Exception):
                raise failure
            if name == "replay":
                return {"commands_executed": 0 if self.replayed else 40}
            if name == "reconcile_month":
                steps = [
                    replaying_module.Step(
                        f"{key} {what} {account}: {command} ended executed",
                        True,
                        command=command,
                        replayed=(
                            self.matchings_replayed
                            if command == "match_bank_statement"
                            else self.replayed
                        ),
                        lines_matched=0 if self.replayed else 3 * matched,
                    )
                    for account in ("operating", "reserve")
                    for command, matched in (
                        ("import_bank_statement", 0),
                        ("match_bank_statement", 1),
                        ("record_bank_item", 0),
                        ("reconcile_bank_account", 0),
                    )
                ]
                if failure is not None:
                    steps[5] = replaying_module.Step(failure, False, command="x")
                return steps
            if failure is not None:
                return _outcome("rejected_invalid", failure, failure)
            return _outcome(replayed=self.replayed)

        return step

    def _checks(self, name: str) -> Callable[..., list[Check]]:
        def checks(target: Any, what: Any, *arguments: Any) -> list[Check]:
            failure = self._failing(name, str(what))
            if isinstance(failure, Exception):
                raise failure
            return [
                Check("the first", True, "", ""),
                Check("the second", failure is None, "one thing", "another"),
            ]

        return checks


def _expected_order(through: str | None = None) -> list[tuple[str, str]]:
    """The steps of one association, in the order the spec gives them."""

    def months(year: int) -> list[tuple[str, str]]:
        return [
            (step, f"{year}-{month:02d}")
            for month in range(1, 13)
            if through is None or f"{year}-{month:02d}" <= through
            for step in (
                "reconcile_month",
                "close_month",
                "verify_ledger",
                "verify_statements",
            )
        ]

    last_day = "2026-12-31" if through is None else f"{through}-31"
    return [
        ("replay", "2025-12-31"),
        ("adopt_world_budget", "2025"),
        *[(step, month) for step, month in months(2025) if month[:4] == "2025"],
        ("open_year", "2026-01"),
        ("adopt_world_budget", "2026"),
        ("replay", last_day),
        ("close_year", "2025"),
        ("verify_year_end", "2025"),
        *months(2026),
        *(
            [
                ("open_year", "2027-01"),
                ("close_year", "2026"),
                ("verify_year_end", "2026"),
            ]
            if through is None
            else []
        ),
    ]


@pytest.mark.django_db
def test_the_steps_of_an_association_in_order_and_the_rule_for_a_failed_one(
    tmp_path: Path, two_companies: TwoCompanies
) -> None:
    """With a stand-in for each of the nine kinds of step, `prove_association`
    runs them in the order the spec gives, for both years and for a run
    stopped after a month of 2026, and counts what they did. Each kind of
    step, failed once, stops the run there and is named with what it was
    for: a command that does not end `executed`, a `ReplayError`, a key
    that `id-map.json` lacks, and a check that does not hold."""
    folder = _hand_written_folder(
        tmp_path, {"assoc-001": str(two_companies.a.association_ids[0])}
    )
    write_json(
        folder / ID_MAP_FILE,
        {
            "company": str(two_companies.a.id),
            "associations": {"assoc-001": str(two_companies.a.association_ids[0])},
        },
    )
    target = prove_years.target_of(
        json.loads((folder / WORLD_FILE).read_bytes()),
        json.loads((folder / ID_MAP_FILE).read_bytes()),
        folder,
        "assoc-001",
    )
    events: list[Json] = [{"type": "payment_received", "association": "assoc-001"}]
    with pytest.MonkeyPatch.context() as patch:
        stubs = _Stubs(patch)
        stubs.target, stubs.events = target, events

        def prove(through: str | None = None) -> Json:
            stubs.calls.clear()
            return prove_years.prove_association(
                folder, target, events, through, "x.json"
            )

        # Both years: every step, in order, and what the entry counts.
        entry = prove()
        assert stubs.calls == _expected_order()
        assert len(stubs.calls) == 2 + 48 + 3 + 2 + 48 + 3
        assert entry["association"] == "assoc-001"
        assert entry["months"] == ALL_MONTHS and entry["years"] == [2025, 2026]
        assert entry["commands_executed"] == [40, 40]
        assert entry["statements_reconciled"] == 48
        # Two checks a step, for 24 months and 2 years.
        assert entry["checks"] == {"ledger": 48, "statements": 48, "year_end": 4}
        # Two matchings a month, three lines each; and outside the replays
        # and the matchings: two adoptions, two openings, two closes of a
        # year, and for each month six steps of a reconciliation and a close.
        assert entry["matchings"] == {"executed": 48, "lines_matched": 144}
        assert entry["other_commands_executed"] == 6 + 24 * 7
        assert set(entry["step_seconds"]) == set(prove_years.STEPS)
        assert prove_years.replay_problems(entry) != []

        # A second run, on books where everything is done: the replays and
        # every other command are replays but the matchings, which run
        # again and match nothing.
        stubs.replayed = True
        again = prove()
        assert again["commands_executed"] == [0, 0]
        assert again["other_commands_executed"] == 0
        assert again["matchings"] == {"executed": 48, "lines_matched": 0}
        assert again["statements_reconciled"] == 48
        assert prove_years.replay_problems(again) == []
        # A third run: the matchings are replays as well.
        stubs.matchings_replayed = True
        third = prove()
        assert third["matchings"] == {"executed": 0, "lines_matched": 0}
        assert third["statements_reconciled"] == 48
        assert prove_years.replay_problems(third) == []
        stubs.replayed = stubs.matchings_replayed = False

        # Stopped after March 2026: the second replay goes to that month's
        # last day, three months of 2026 follow, and step 6 is left out.
        entry = prove("2026-03")
        assert stubs.calls == _expected_order("2026-03")
        assert stubs.calls[-1] == ("verify_statements", "2026-03")
        assert entry["months"] == ALL_MONTHS[:15] and entry["years"] == [2025]
        assert entry["checks"] == {"ledger": 30, "statements": 30, "year_end": 2}

        # Each kind of step, failed once: the run stops there, and names
        # the step and what it was for.
        refused = "ended rejected_invalid (not_ready): not_ready"
        failures: list[tuple[str, str, Any, str]] = [
            (
                "replay",
                "2025-12-31",
                replaying_module.ReplayError("a command failed"),
                "a command failed",
            ),
            (
                "replay",
                "2026-12-31",
                KeyError("unit-001-0099"),
                "unit-001-0099 is not in id-map.json",
            ),
            ("adopt_world_budget", "2025", "not_ready", f"adopt_budget {refused}"),
            (
                "adopt_world_budget",
                "2026",
                replaying_module.ReplayError("no figures"),
                "no figures",
            ),
            (
                "reconcile_month",
                "2025-07",
                "the reserve matching did not go through",
                "the reserve matching did not go through",
            ),
            (
                "reconcile_month",
                "2026-02",
                replaying_module.ReplayError("no statement"),
                "no statement",
            ),
            ("close_month", "2025-12", "not_ready", f"close_period {refused}"),
            (
                "verify_ledger",
                "2026-01",
                True,
                "1 of 2 checks failed, the first: FAILED  the second: expected one thing, found another",
            ),
            (
                "verify_statements",
                "2025-01",
                True,
                "1 of 2 checks failed, the first: FAILED  the second: expected one thing, found another",
            ),
            ("open_year", "2026-01", "not_ready", f"open_next_year {refused}"),
            ("open_year", "2027-01", "not_ready", f"open_next_year {refused}"),
            ("close_year", "2025", "not_ready", f"close_fiscal_year {refused}"),
            ("close_year", "2026", replaying_module.ReplayError("gone"), "gone"),
            (
                "verify_year_end",
                "2025",
                True,
                "1 of 2 checks failed, the first: FAILED  the second: expected one thing, found another",
            ),
            (
                "verify_year_end",
                "2026",
                KeyError("vendor-009"),
                "vendor-009 is not in id-map.json",
            ),
        ]
        assert {step for step, _, _, _ in failures} == set(prove_years.STEPS)
        for step, what_for, how, detail in failures:
            stubs.fail = (step, what_for, how)
            with pytest.raises(prove_years.StepFailed) as failure:
                prove()
            assert (
                failure.value.step,
                failure.value.what_for,
                failure.value.detail,
            ) == (step, what_for, detail)
            # Nothing after the failed step was tried.
            order = _expected_order()
            assert stubs.calls == order[: order.index((step, what_for)) + 1], step
