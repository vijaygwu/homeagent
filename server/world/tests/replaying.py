"""Test support for the replay tests: running the four management commands
the way `manage.py` does, a folder that holds a loaded small world with its
events, and the event file read and rewritten.

Not a test module.
"""

import json
import shutil
from pathlib import Path

from world.generator import EVENTS_FILE, WORLD_FILE, dump_line
from world.tests.conftest import Written
from world.tests.loading import Json, Ran, load, run

# The month the tests replay and close, and its last day.
PERIOD = "2025-01"
MONTH_END = "2025-01-31"
# The event types the replay records, written out here and not imported
# from it.
MONEY_TYPES = (
    "assessment_due",
    "payment_received",
    "vendor_invoice_received",
    "vendor_bill_approved",
    "vendor_payment_issued",
    "reserve_transfer",
)
# The commands of a replay's set-up: the ledger, and a bank account behind
# each of its two cash accounts.
SET_UP_COMMANDS = 3
# The bank's two accounts as its events name them, in the order
# `reconcile_month` takes them.
BANK_ACCOUNTS = ("operating", "reserve")
REPLAY_REPORT_FILE = "replay-report.json"


def replay(
    folder: Path, association: str, *flags: str, through: str = MONTH_END
) -> Ran:
    return run(
        "replay_events",
        folder,
        "--association",
        association,
        "--through",
        through,
        *flags,
    )


def reconcile_month(folder: Path, association: str, period: str = PERIOD) -> Ran:
    return run(
        "reconcile_month", folder, "--association", association, "--period", period
    )


def close_month(folder: Path, association: str, period: str = PERIOD) -> Ran:
    return run("close_month", folder, "--association", association, "--period", period)


def verify_ledger(
    folder: Path, association: str, *flags: str, period: str = PERIOD
) -> Ran:
    return run(
        "verify_ledger",
        folder,
        "--association",
        association,
        "--period",
        period,
        *flags,
    )


def loaded_dir(folder: Path, small_world: Written) -> Path:
    """Copy seed 1's small world.json and events.jsonl into `folder`, load
    the world, and return the folder. HA_STAFF_PASSWORD must be set."""
    for name in (WORLD_FILE, EVENTS_FILE):
        shutil.copy(small_world.folder / name, folder / name)
    loaded = load(folder)
    assert loaded.exit_code == 0, loaded.output
    return folder


def copy_dir(folder: Path, target: Path) -> Path:
    """A copy of every file of `folder` in the new folder `target`. A folder
    inside `folder`, such as the `years/` that `prove_years` writes, is
    passed over."""
    target.mkdir()
    for path in folder.iterdir():
        if path.is_dir():
            continue
        shutil.copy(path, target / path.name)
    return target


def read_events(folder: Path) -> list[Json]:
    """Every event of the folder's events.jsonl, in file order."""
    lines = (folder / EVENTS_FILE).read_bytes().splitlines()
    return [json.loads(line) for line in lines]


def write_events(folder: Path, events: list[Json]) -> None:
    """Rewrite the folder's events.jsonl in the generator's own form."""
    with (folder / EVENTS_FILE).open("w", encoding="ascii", newline="\n") as file:
        for event in events:
            file.write(dump_line(event))


def money_events(
    events: list[Json], association: str, through: str = MONTH_END
) -> list[Json]:
    """The events of one association that the replay records, dated on or
    before `through`, in file order."""
    return [
        event
        for event in events
        if event["association"] == association
        and event["date"] <= through
        and event["type"] in MONEY_TYPES
    ]


def bank_lines(
    events: list[Json], association: str, account: str, period: str = PERIOD
) -> list[Json]:
    """The `bank_transaction` events of one account of an association dated
    in a month, in file order: the lines of that month's statement."""
    return [
        event
        for event in events
        if event["type"] == "bank_transaction"
        and event["association"] == association
        and event["account"] == account
        and event["date"][:7] == period
    ]


def reconcile_commands(
    events: list[Json], association: str, period: str = PERIOD
) -> int:
    """How many commands a first `reconcile_month` issues for a month: for
    each of the two accounts an import, a matching and a reconciliation,
    and one `record_bank_item` for each fee and each interest line."""
    return sum(
        3
        + sum(
            1
            for line in bank_lines(events, association, account, period)
            if line["kind"] in ("fee", "interest")
        )
        for account in BANK_ACCOUNTS
    )


def failed_checks(output: str) -> list[str]:
    """The names of the checks a verify_ledger run printed as FAILED."""
    return [
        line.removeprefix("FAILED").strip().split(":")[0]
        for line in output.splitlines()
        if line.startswith("FAILED")
    ]


def read_replay_report(folder: Path) -> list[Json]:
    report: list[Json] = json.loads((folder / REPLAY_REPORT_FILE).read_bytes())
    return report
