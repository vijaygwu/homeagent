"""manage.py prove_years: take associations of a loaded world through both
years of its events, month by month, and check every month and both year
ends against what the world's two files say; or sum up what several such
runs wrote and check it against the files and the database.

This is the program of `make check-years` (docs/specs/m1-9-year-end.md,
"The proof: `prove_years` and `make check-years`"). One process handles an
association from start to end: it reads world.json and id-map.json once
for a run and events.jsonl once for each association, and hands every step
what it has read.
"""

import argparse
import json
from collections.abc import Callable, Mapping, Sequence
from datetime import date
from pathlib import Path
from time import monotonic
from typing import Any
from uuid import UUID

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from actions.execute import CommandOutcome
from ledger.models import BankStatement, FiscalYearClose, Period
from tenancy.context import set_company
from world.generator import EVENTS_FILE
from world.loader import (
    ID_MAP_FILE,
    Json,
    LoadError,
    read_id_map,
    read_world,
    write_json,
)
from world.management.commands import verify_ledger as ledger_command
from world.management.commands import verify_statements as statements_command
from world.management.commands import verify_year_end as year_end_command
from world.management.commands.verify_world import Check
from world.oracle import expected
from world.oracle_statements import budget as oracle_budget
from world.oracle_statements import expected_statements
from world.replay import (
    ReplayError,
    Target,
    adopt_world_budget,
    association_events,
    close_month,
    close_year,
    month_span,
    open_year,
    reconcile_month,
    replay,
)

# The two years of the world's events, and the folder beside world.json
# that a run writes into.
YEARS = (2025, 2026)
YEARS_FOLDER = "years"
# The nine kinds of step, in the order an association first meets them.
STEPS = (
    "replay",
    "adopt_world_budget",
    "reconcile_month",
    "close_month",
    "verify_ledger",
    "verify_statements",
    "open_year",
    "close_year",
    "verify_year_end",
)
# What a whole run of one association comes to, which the summary requires
# of every association: the checks `verify_ledger` and `verify_statements`
# make for a month and `verify_year_end` for a year, and the two bank
# statements a month has. Written out here and not counted from the checks,
# so that a check that went missing shows.
LEDGER_CHECKS_A_MONTH = 52
STATEMENT_CHECKS_A_MONTH = 36
YEAR_END_CHECKS_A_YEAR = 6
STATEMENTS_A_MONTH = 2
# The commands of a replay's set-up, and the events a replay records with
# one command each. Written out here and not imported from the replay: the
# summary checks the replays against the event file itself.
SET_UP_COMMANDS = 3
MONEY_TYPES = frozenset(
    {
        "assessment_due",
        "payment_received",
        "vendor_invoice_received",
        "vendor_bill_approved",
        "vendor_payment_issued",
        "reserve_transfer",
    }
)


def months_of(year: int, through: str | None = None) -> list[str]:
    """The months of a year in order, written YYYY-MM, up to and including
    `through` when one is given."""
    months = [f"{year:04d}-{month:02d}" for month in range(1, 13)]
    return [month for month in months if through is None or month <= through]


ALL_MONTHS = [month for year in YEARS for month in months_of(year)]


class StepFailed(Exception):
    """A step of an association's run did not hold: the step, what it was
    for, and why."""

    def __init__(self, step: str, what_for: str, detail: str) -> None:
        super().__init__(f"{step} for {what_for} failed: {detail}")
        self.step = step
        self.what_for = what_for
        self.detail = detail


def in_shard(place: int, shard: int, shards: int) -> bool:
    """Whether the association at `place` in key order, counted from 1, is
    in shard `shard` of `shards`: its place and the shard's number leave
    the same remainder when divided by the number of shards."""
    return place % shards == shard % shards


def shard_keys(keys: Sequence[str], shard: int, shards: int) -> list[str]:
    """The keys of one shard, in key order."""
    return [
        key
        for place, key in enumerate(sorted(keys), start=1)
        if in_shard(place, shard, shards)
    ]


def target_of(world: Json, id_map: Json, folder: Path, association_key: str) -> Target:
    """The association as the replay's functions take it, from a world.json
    and an id-map.json already read. Raises ReplayError when either does
    not hold the association."""
    association = next(
        (
            entry
            for entry in world.get("associations", [])
            if entry.get("key") == association_key
        ),
        None,
    )
    if association is None:
        raise ReplayError(f"{association_key} is not an association of this world")
    association_id = id_map.get("associations", {}).get(association_key)
    if association_id is None:
        raise ReplayError(
            f"{association_key} is not in {folder / ID_MAP_FILE}; run load_world first"
        )
    return Target(
        world=world,
        company_id=UUID(id_map["company"]),
        association_key=association_key,
        association_id=association_id,
        association=association,
        id_map=id_map,
    )


def prove_association(
    folder: Path,
    target: Target,
    events: list[Json],
    through: str | None,
    report_file: str,
) -> Json:
    """Take one association through both years, or through the month
    `through` of 2026, and return what was done, as the entry the run's
    file holds for it. Raises StepFailed at the first step that fails.

    1. `replay` through 2025-12-31, then `adopt_world_budget` for 2025.
    2. For each month of 2025 in order: `reconcile_month`, `close_month`,
       the checks of `verify_ledger`, the checks of `verify_statements`.
    3. `open_year` with 2026-01, then `adopt_world_budget` for 2026 and
       `replay` through 2026-12-31, or through the last day of `through`.
    4. `close_year` for 2025 and the checks of `verify_year_end` for 2025:
       the year is closed with the next year's entries already in the
       books, as it is in life.
    5. For each month of 2026 in order, or up to `through`, the four steps
       of 2.
    6. Without `through`: `open_year` with 2027-01, `close_year` for 2026,
       and the checks of `verify_year_end` for 2026.

    A step fails when its command ends in anything but `executed`, when it
    raises ReplayError, or when any one of its checks does not hold.
    `events` is the association's events in file order, and `report_file`
    the file, inside the folder, the two replays write their runs into.
    """
    key = target.association_key
    world = target.world
    started = monotonic()
    step_seconds = dict.fromkeys(STEPS, 0.0)
    replays: list[int] = []
    months: list[str] = []
    years: list[int] = []
    checks = {"ledger": 0, "statements": 0, "year_end": 0}
    matchings = {"executed": 0, "lines_matched": 0}
    counts = {"statements_reconciled": 0, "other_commands_executed": 0}

    def timed[T](step: str, what_for: str, run: Callable[[], T]) -> T:
        """Run one step, add its time to its kind, and turn what stops it
        into a failure of that step."""
        began = monotonic()
        try:
            return run()
        except ReplayError as exc:
            raise StepFailed(step, what_for, exc.reason) from exc
        except KeyError as exc:
            # A unit, a vendor or a staff member of the events that the
            # loader never made.
            raise StepFailed(
                step, what_for, f"{exc.args[0]} is not in {ID_MAP_FILE}"
            ) from exc
        finally:
            step_seconds[step] += monotonic() - began

    def ended(step: str, what_for: str, command: str, outcome: CommandOutcome) -> None:
        """One command of a step: it ended `executed`, and counts among the
        commands this run executed unless it was a replay."""
        if outcome.outcome != "executed":
            code = f" ({outcome.error_code})" if outcome.error_code else ""
            detail = f": {outcome.detail}" if outcome.detail else ""
            raise StepFailed(
                step, what_for, f"{command} ended {outcome.outcome}{code}{detail}"
            )
        counts["other_commands_executed"] += not outcome.replayed

    def held(step: str, what_for: str, kind: str, found: list[Check]) -> None:
        """The checks of a step: every one holds."""
        failed = [check for check in found if not check.holds]
        if failed:
            raise StepFailed(
                step,
                what_for,
                f"{len(failed)} of {len(found)} checks failed, the first: "
                f"{failed[0].line()}",
            )
        checks[kind] += len(found)

    def in_company[T](run: Callable[[], T]) -> T:
        """Read the books as the association's company."""
        with transaction.atomic():
            set_company(target.company_id)
            return run()

    def replay_through(last_day: date) -> None:
        run = timed(
            "replay",
            last_day.isoformat(),
            lambda: replay(
                folder,
                key,
                last_day,
                report_file=report_file,
                target=target,
                events=events,
            ),
        )
        replays.append(run["commands_executed"])

    def adopt(year: int) -> None:
        outcome = timed(
            "adopt_world_budget",
            str(year),
            lambda: adopt_world_budget(folder, key, year, target=target),
        )
        ended("adopt_world_budget", str(year), "adopt_budget", outcome)

    def open_months(first_period: str) -> None:
        outcome = timed(
            "open_year",
            first_period,
            lambda: open_year(folder, key, first_period, target=target),
        )
        ended("open_year", first_period, "open_next_year", outcome)

    def month(period: str) -> None:
        """Reconcile, close and verify one month."""
        steps = timed(
            "reconcile_month",
            period,
            lambda: reconcile_month(folder, key, period, target=target, events=events),
        )
        for step in steps:
            if not step.executed:
                raise StepFailed("reconcile_month", period, step.text)
            if step.command == "match_bank_statement":
                if not step.replayed:
                    matchings["executed"] += 1
                    matchings["lines_matched"] += step.lines_matched
            else:
                counts["other_commands_executed"] += not step.replayed
            counts["statements_reconciled"] += step.command == "reconcile_bank_account"
        outcome = timed(
            "close_month",
            period,
            lambda: close_month(folder, key, period, target=target),
        )
        ended("close_month", period, "close_period", outcome)
        _, last_day = month_span(period)
        ledger = timed(
            "verify_ledger",
            period,
            lambda: in_company(
                lambda: ledger_command.ledger_checks(
                    target, period, expected(world, events, key, last_day)
                )
            ),
        )
        held("verify_ledger", period, "ledger", ledger)
        statements, _ = timed(
            "verify_statements",
            period,
            lambda: in_company(
                lambda: statements_command.statement_checks(
                    target,
                    period,
                    expected_statements(world, events, key, period),
                    oracle_budget(world, key, int(period[:4])),
                )
            ),
        )
        held("verify_statements", period, "statements", statements)
        months.append(period)

    def year_end(year: int) -> None:
        """Close one year and verify its year end."""
        outcome = timed(
            "close_year",
            str(year),
            lambda: close_year(folder, key, year, target=target),
        )
        ended("close_year", str(year), "close_fiscal_year", outcome)
        found = timed(
            "verify_year_end",
            str(year),
            lambda: in_company(
                lambda: year_end_command.year_end_checks(
                    target,
                    year,
                    year_end_command.year_end_expected(world, events, key, year),
                )
            ),
        )
        held("verify_year_end", str(year), "year_end", found)
        years.append(year)

    first_year, second_year = YEARS
    # 1 and 2.
    replay_through(date(first_year, 12, 31))
    adopt(first_year)
    for period in months_of(first_year):
        month(period)
    # 3.
    open_months(f"{second_year}-01")
    adopt(second_year)
    replay_through(
        date(second_year, 12, 31) if through is None else month_span(through)[1]
    )
    # 4.
    year_end(first_year)
    # 5.
    for period in months_of(second_year, through):
        month(period)
    # 6.
    if through is None:
        open_months(f"{second_year + 1}-01")
        year_end(second_year)

    return {
        "association": key,
        "commands_executed": replays,
        "months": months,
        "years": years,
        "statements_reconciled": counts["statements_reconciled"],
        "checks": checks,
        "matchings": matchings,
        "other_commands_executed": counts["other_commands_executed"],
        "seconds": round(monotonic() - started, 3),
        "step_seconds": {
            step: round(seconds, 3) for step, seconds in step_seconds.items()
        },
    }


def replay_problems(entry: Json) -> list[str]:
    """What `--expect-replay` holds against one association's entry: both
    replays executed nothing, no other command was executed, and no
    matching that was executed matched a line. A second run executes the
    two matchings of each month again, which match nothing; that is not a
    problem."""
    key = entry["association"]
    problems = []
    if any(entry["commands_executed"]):
        problems.append(
            f"{key}: the replays executed {entry['commands_executed']} commands, "
            "not none"
        )
    if entry["other_commands_executed"]:
        problems.append(
            f"{key}: {entry['other_commands_executed']} commands outside the "
            "replays were executed, not none"
        )
    if entry["matchings"]["lines_matched"]:
        problems.append(
            f"{key}: the matchings matched {entry['matchings']['lines_matched']} "
            "lines, not none"
        )
    return problems


# --- The summary -----------------------------------------------------------------


def shard_file(folder: Path, shard: int, shards: int) -> Path:
    return folder / YEARS_FOLDER / f"{shard}-of-{shards}.json"


def file_half(
    folder: Path, shards: int, keys: Sequence[str], commands: int
) -> tuple[dict[str, int], list[str]]:
    """The summary's file half: the totals of the `shards` shard files of
    `folder`, and everything that is wrong with them.

    The files exist and together hold every association of `keys` exactly
    once, each with the 24 months from 2025-01 to 2026-12 in order, the
    years 2025 and 2026, 48 statements reconciled, 24 x 52 ledger checks,
    24 x 36 statement checks and 2 x 6 year-end checks; and the commands
    their replays executed come to `commands`, which is three for each
    association and one for each money event of the world.
    """
    problems: list[str] = []
    entries: list[Json] = []
    for shard in range(1, shards + 1):
        path = shard_file(folder, shard, shards)
        if not path.exists():
            problems.append(f"{path} does not exist")
            continue
        try:
            held = json.loads(path.read_bytes())
        except ValueError as exc:
            problems.append(f"{path} does not parse: {exc}")
            continue
        if not isinstance(held, list) or not all(
            isinstance(entry, dict) for entry in held
        ):
            problems.append(f"{path} is not a JSON array of entries")
            continue
        entries += held

    seen = [entry.get("association") for entry in entries]
    for key in sorted(keys):
        if seen.count(key) != 1:
            problems.append(f"{key} is in the files {seen.count(key)} times, not once")
    for key in sorted({str(key) for key in seen} - set(keys)):
        problems.append(f"{key} is in the files and is no association of the world")

    wanted = {
        "months": ALL_MONTHS,
        "years": list(YEARS),
        "statements_reconciled": STATEMENTS_A_MONTH * len(ALL_MONTHS),
        "ledger checks": LEDGER_CHECKS_A_MONTH * len(ALL_MONTHS),
        "statement checks": STATEMENT_CHECKS_A_MONTH * len(ALL_MONTHS),
        "year-end checks": YEAR_END_CHECKS_A_YEAR * len(YEARS),
    }
    totals = {
        "associations": len(entries),
        "months": 0,
        "years": 0,
        "statements": 0,
        "ledger checks": 0,
        "statement checks": 0,
        "year-end checks": 0,
        "commands": 0,
    }
    for entry in entries:
        counted = entry.get("checks", {})
        found = {
            "months": entry.get("months"),
            "years": entry.get("years"),
            "statements_reconciled": entry.get("statements_reconciled"),
            "ledger checks": counted.get("ledger"),
            "statement checks": counted.get("statements"),
            "year-end checks": counted.get("year_end"),
        }
        for name, value in wanted.items():
            if found[name] != value:
                problems.append(
                    f"{entry.get('association')}: {name} is {found[name]}, not {value}"
                )
        totals["months"] += len(entry.get("months") or [])
        totals["years"] += len(entry.get("years") or [])
        totals["statements"] += entry.get("statements_reconciled") or 0
        totals["ledger checks"] += counted.get("ledger") or 0
        totals["statement checks"] += counted.get("statements") or 0
        totals["year-end checks"] += counted.get("year_end") or 0
        totals["commands"] += sum(entry.get("commands_executed") or [])
    if totals["commands"] != commands:
        problems.append(
            f"the replays executed {totals['commands']} commands, and the world's "
            f"events give {commands}"
        )
    return totals, problems


def database_problems(
    association_ids: Mapping[str, str],
    months: Sequence[str],
    years: int,
    statements: int,
) -> list[str]:
    """The summary's database half, for the company that is set: what is
    wrong with the books of the associations given, by key, read now and
    not from any file. Each has exactly the closed months `months`, in
    order; `years` closed fiscal years; and `statements` bank statements,
    each with a reconciliation."""
    problems = []
    for key, association_id in sorted(association_ids.items()):
        closed = [
            first_day.isoformat()[:7]
            for first_day in Period.objects.filter(
                association_id=association_id, status="closed"
            )
            .order_by("first_day")
            .values_list("first_day", flat=True)
        ]
        if closed != list(months):
            problems.append(
                f"{key}: {len(closed)} months are closed"
                + (f", from {closed[0]} to {closed[-1]}" if closed else "")
                + f", not the {len(months)} from {months[0]} to {months[-1]}"
            )
        closed_years = FiscalYearClose.objects.filter(
            association_id=association_id
        ).count()
        if closed_years != years:
            problems.append(
                f"{key}: {closed_years} fiscal years are closed, not {years}"
            )
        held = BankStatement.objects.filter(association_id=association_id)
        reconciled = held.filter(bankreconciliation__isnull=False).distinct().count()
        if (held.count(), reconciled) != (statements, statements):
            problems.append(
                f"{key}: {held.count()} bank statements, {reconciled} of them "
                f"reconciled, not {statements} and all reconciled"
            )
    return problems


def money_events(path: Path) -> int:
    """How many events of events.jsonl a replay records with a command,
    counted from the file itself."""
    count = 0
    with path.open(encoding="ascii") as file:
        for line in file:
            count += json.loads(line)["type"] in MONEY_TYPES
    return count


# --- The command -------------------------------------------------------------------


def _shard(text: str) -> tuple[int, int]:
    """`I/N`: shard I of N, with I from 1 to N."""
    one, _, of = text.partition("/")
    if not (one.isdecimal() and of.isdecimal()) or not 1 <= int(one) <= int(of):
        raise argparse.ArgumentTypeError(
            f"{text!r} is not a shard written I/N, with I from 1 to N"
        )
    return int(one), int(of)


def _shards(text: str) -> int:
    """A number of shards, from 1."""
    if not text.isdecimal() or int(text) < 1:
        raise argparse.ArgumentTypeError(f"{text!r} is not a number of shards")
    return int(text)


def _through(text: str) -> str:
    """A month of the second year, written YYYY-MM."""
    if text not in months_of(YEARS[1]):
        raise argparse.ArgumentTypeError(
            f"{text!r} is not a month of {YEARS[1]} written YYYY-MM"
        )
    return text


class Command(BaseCommand):
    help = (
        "For one association of the world in a folder, or for one shard of "
        "its associations: replay 2025, adopt its budget, and reconcile, "
        "close and verify each of its months; open 2026, adopt its budget "
        "and replay it; close 2025 and verify its year end; reconcile, "
        "close and verify each month of 2026; then open 2027, close 2026 "
        "and verify its year end. Prints one line for each association, "
        "writes what was done to years/<name>.json in the folder, and exits "
        "1 at the first step that fails, naming the association, the step "
        "and the month, year or day it was for. --through stops after a "
        "month of 2026. --expect-replay also exits 1 unless the run "
        "executed no command but matchings that matched nothing. "
        "--summary N instead adds up the files of N shards, checks them "
        "against world.json, events.jsonl and the database, prints the "
        "totals and exits 1 if anything is missing."
    )

    def add_arguments(self, parser: argparse.ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)
        what = parser.add_mutually_exclusive_group(required=True)
        what.add_argument("--association")
        what.add_argument("--shard", type=_shard, metavar="I/N")
        what.add_argument("--summary", type=_shards, metavar="N")
        parser.add_argument("--through", type=_through, metavar="YYYY-MM")
        parser.add_argument("--expect-replay", action="store_true")

    def handle(self, *args: Any, **options: Any) -> None:
        folder: Path = options["dir"]
        through: str | None = options["through"]
        if options["summary"] is not None:
            if through is not None or options["expect_replay"]:
                raise CommandError(
                    "--summary takes neither --through nor --expect-replay"
                )
            self._summary(folder, options["summary"])
            return

        # world.json and id-map.json, once for the run.
        try:
            world = read_world(folder)
            id_map = read_id_map(folder)
        except LoadError as exc:
            raise CommandError(exc.reason) from exc
        if id_map is None:
            raise CommandError(
                f"{folder / ID_MAP_FILE} does not exist; run load_world first"
            )
        events_path = folder / EVENTS_FILE
        if not events_path.exists():
            raise CommandError(f"{events_path} does not exist; run generate_world")
        every_key = [entry["key"] for entry in world.get("associations", [])]
        if options["association"] is not None:
            name = options["association"]
            if name not in every_key:
                raise CommandError(f"{name} is not an association of this world")
            keys = [name]
        else:
            shard, shards = options["shard"]
            name = f"{shard}-of-{shards}"
            keys = shard_keys(every_key, shard, shards)

        # The run's two files: both removed, and the first written again at
        # once, as an empty list, so that a run that fails before its first
        # association is done still leaves a file that says so.
        years = folder / YEARS_FOLDER
        years.mkdir(exist_ok=True)
        entries_path = years / f"{name}.json"
        report_file = f"{YEARS_FOLDER}/{name}-replay.json"
        for path in (entries_path, folder / report_file):
            path.unlink(missing_ok=True)
        entries: list[Json] = []
        write_json(entries_path, entries)

        for key in keys:
            try:
                target = target_of(world, id_map, folder, key)
            except ReplayError as exc:
                raise CommandError(exc.reason) from exc
            # events.jsonl, once for the association: every event of it, in
            # file order, of any date.
            try:
                events = list(association_events(events_path, key, date.max))
                entry = prove_association(folder, target, events, through, report_file)
            except ReplayError as exc:
                raise CommandError(exc.reason) from exc
            except StepFailed as failure:
                raise CommandError(
                    f"{key}: {failure.step} for {failure.what_for} failed: "
                    f"{failure.detail}"
                ) from failure
            # Written again after each association, so that a run that
            # fails keeps the entries before the failure.
            entries.append(entry)
            write_json(entries_path, entries)
            held = entry["checks"]
            self.stdout.write(
                f"{key}: {len(entry['months'])} months and {len(entry['years'])} "
                f"years closed and verified; {held['ledger']} ledger checks, "
                f"{held['statements']} statement checks and {held['year_end']} "
                f"year-end checks hold; the replays executed "
                f"{sum(entry['commands_executed'])} commands; in "
                f"{entry['seconds']} seconds"
            )

        if options["expect_replay"]:
            problems = [
                problem for entry in entries for problem in replay_problems(entry)
            ]
            if problems:
                for problem in problems:
                    self.stdout.write(problem)
                raise CommandError(
                    f"{name}: the run was expected to execute nothing but "
                    f"matchings that match nothing: {len(problems)} problems"
                )

    def _summary(self, folder: Path, shards: int) -> None:
        """Add up the files of `shards` shards and check them against the
        world's two files and the database."""
        try:
            world = read_world(folder)
            id_map = read_id_map(folder)
        except LoadError as exc:
            raise CommandError(exc.reason) from exc
        if id_map is None:
            raise CommandError(
                f"{folder / ID_MAP_FILE} does not exist; run load_world first"
            )
        events_path = folder / EVENTS_FILE
        if not events_path.exists():
            raise CommandError(f"{events_path} does not exist; run generate_world")
        keys = [entry["key"] for entry in world.get("associations", [])]
        try:
            commands = SET_UP_COMMANDS * len(keys) + money_events(events_path)
        except ValueError as exc:
            raise CommandError(f"{events_path} does not parse: {exc}") from exc

        totals, problems = file_half(folder, shards, keys, commands)
        loaded: dict[str, str] = id_map.get("associations", {})
        # Every association of the world must be one the database half
        # reads: an id-map.json that left one out would let it pass unread.
        problems += [
            f"{key} is not in {folder / ID_MAP_FILE}"
            for key in sorted(keys)
            if key not in loaded
        ]
        with transaction.atomic():
            set_company(UUID(id_map["company"]))
            problems += database_problems(
                loaded,
                ALL_MONTHS,
                len(YEARS),
                STATEMENTS_A_MONTH * len(ALL_MONTHS),
            )
        for problem in problems:
            self.stdout.write(problem)
        line = (
            f"{shards} shards: {totals['associations']} associations, "
            f"{totals['months']} months closed, {totals['years']} years closed, "
            f"{totals['statements']} statements reconciled, "
            f"{totals['ledger checks']} ledger checks, "
            f"{totals['statement checks']} statement checks, "
            f"{totals['year-end checks']} year-end checks, "
            f"{totals['commands']} commands executed by the replays"
        )
        self.stdout.write(line)
        if problems:
            raise CommandError(f"the summary does not hold: {len(problems)} problems")
        self.stdout.write("the summary holds")
