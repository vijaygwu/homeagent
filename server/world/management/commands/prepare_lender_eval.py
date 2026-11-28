"""manage.py prepare_lender_eval: bring the books of associations of a
loaded world to the end of June 2025, the month the lender questionnaire
agent's golden set is for.

This is the program of `make prepare-lender-eval`
(docs/specs/m4-6-lender-questionnaire.md, "Preparing the books for the
eval"). `make check` closes two months of one association and
`prove_years` cannot stop in 2025, so the eval has a preparation of its
own. One process handles an association from start to end and calls the
functions that `replay`, `adopt_world_budget`, `reconcile_month` and
`close_month` are, as `prove_years` does, each with its own key, so that
it agrees with a replay before or after.

It proves nothing about the months: it checks only that each command ends
`executed` or is found a replay. `make check-years` is what proves them.
"""

import argparse
from datetime import date
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from world.generator import EVENTS_FILE
from world.loader import ID_MAP_FILE, Json, LoadError, read_id_map, read_world
from world.management.commands.prove_years import _shard, shard_keys, target_of
from world.replay import (
    ReplayError,
    Target,
    adopt_world_budget,
    association_events,
    close_month,
    month_span,
    reconcile_month,
    replay,
)

# The year the golden set's month is in, the months that are closed, and
# the folder beside world.json that each association's replay report goes
# into, so that two shards never write one file.
YEAR = 2025
MONTHS = [f"{YEAR}-{month:02d}" for month in range(1, 7)]
REPORT_FOLDER = "lender-eval"


class StepFailed(Exception):
    """A step of an association's preparation did not end as it must: the
    step, what it was for, and why."""

    def __init__(self, step: str, what_for: str, detail: str) -> None:
        super().__init__(f"{step} for {what_for} failed: {detail}")
        self.step = step
        self.what_for = what_for
        self.detail = detail


def report_file(association_key: str) -> str:
    """The file, inside the folder, an association's replay writes its runs
    into."""
    return f"{REPORT_FOLDER}/{association_key}-replay.json"


def prepare_association(folder: Path, target: Target, events: list[Json]) -> Json:
    """Bring one association's books to the end of June 2025 and return
    what this run executed. Raises StepFailed at the first step that does
    not end `executed` or as a replay.

    1. `replay` through 2025-06-30, then `adopt_world_budget` for 2025.
    2. For each month from January to June, in order: `reconcile_month`,
       then `close_month`.

    `events` is the association's events in file order.
    """
    key = target.association_key
    executed = {"matchings": 0, "lines_matched": 0, "other_commands": 0}
    last_day = month_span(MONTHS[-1])[1]

    def failing(step: str, what_for: str, exc: Exception) -> StepFailed:
        if isinstance(exc, ReplayError):
            return StepFailed(step, what_for, exc.reason)
        # A unit, a vendor or a staff member of the events that the loader
        # never made.
        return StepFailed(step, what_for, f"{exc.args[0]} is not in {ID_MAP_FILE}")

    # 1. The events through the month's last day, and the year's budget.
    try:
        run = replay(
            folder,
            key,
            last_day,
            report_file=report_file(key),
            target=target,
            events=events,
        )
    except (ReplayError, KeyError) as exc:
        raise failing("replay", last_day.isoformat(), exc) from exc
    try:
        adopted = adopt_world_budget(folder, key, YEAR, target=target)
    except (ReplayError, KeyError) as exc:
        raise failing("adopt_world_budget", str(YEAR), exc) from exc
    if adopted.outcome != "executed":
        code = f" ({adopted.error_code})" if adopted.error_code else ""
        raise StepFailed(
            "adopt_world_budget",
            str(YEAR),
            f"adopt_budget ended {adopted.outcome}{code}",
        )
    executed["other_commands"] += not adopted.replayed

    # 2. Each month: its two bank accounts reconciled, and the month closed.
    for period in MONTHS:
        try:
            steps = reconcile_month(folder, key, period, target=target, events=events)
        except (ReplayError, KeyError) as exc:
            raise failing("reconcile_month", period, exc) from exc
        for step in steps:
            if not step.executed:
                raise StepFailed("reconcile_month", period, step.text)
            if step.command == "match_bank_statement":
                if not step.replayed:
                    executed["matchings"] += 1
                    executed["lines_matched"] += step.lines_matched
            else:
                executed["other_commands"] += not step.replayed
        try:
            closed = close_month(folder, key, period, target=target)
        except (ReplayError, KeyError) as exc:
            raise failing("close_month", period, exc) from exc
        if closed.outcome != "executed":
            code = f" ({closed.error_code})" if closed.error_code else ""
            detail = f": {closed.detail}" if closed.detail else ""
            raise StepFailed(
                "close_month",
                period,
                f"close_period ended {closed.outcome}{code}{detail}",
            )
        executed["other_commands"] += not closed.replayed

    return {
        "association": key,
        "replay_commands_executed": run["commands_executed"],
        "matchings_executed": executed["matchings"],
        "lines_matched": executed["lines_matched"],
        "other_commands_executed": executed["other_commands"],
    }


class Command(BaseCommand):
    help = (
        "For one association of the world in a folder, or for one shard of "
        "its associations as prove_years shards them: replay its events "
        "through 2025-06-30, adopt the world's budget for 2025, and for each "
        "month from January to June reconcile its two bank accounts and "
        "close the month. Prints one line for each association with what "
        "this run executed, writes each association's replay report to "
        "lender-eval/<association>-replay.json in the folder, and exits 1 at "
        "the first command that does not end executed, naming the "
        "association and the step. Run again, it executes only the two "
        "matchings of each month, which match no line; a third run executes "
        "nothing. A shard with no association exits 0."
    )

    def add_arguments(self, parser: argparse.ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)
        what = parser.add_mutually_exclusive_group(required=True)
        what.add_argument("--association")
        what.add_argument("--shard", type=_shard, metavar="I/N")

    def handle(self, *args: Any, **options: Any) -> None:
        folder: Path = options["dir"]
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
            name = f"shard {shard} of {shards}"
            keys = shard_keys(every_key, shard, shards)
            if not keys:
                self.stdout.write(f"{name} holds no association: nothing to prepare")
                return

        (folder / REPORT_FOLDER).mkdir(exist_ok=True)
        totals = {"replay": 0, "matchings": 0, "lines": 0, "other": 0}
        for key in keys:
            try:
                target = target_of(world, id_map, folder, key)
                # events.jsonl, once for the association: its events in
                # file order, through the last day that is replayed.
                events = list(association_events(events_path, key, date(YEAR, 6, 30)))
                entry = prepare_association(folder, target, events)
            except ReplayError as exc:
                raise CommandError(f"{key}: {exc.reason}") from exc
            except StepFailed as failure:
                raise CommandError(
                    f"{key}: {failure.step} for {failure.what_for} failed: "
                    f"{failure.detail}"
                ) from failure
            totals["replay"] += entry["replay_commands_executed"]
            totals["matchings"] += entry["matchings_executed"]
            totals["lines"] += entry["lines_matched"]
            totals["other"] += entry["other_commands_executed"]
            self.stdout.write(
                f"{key}: January to June {YEAR} are closed; this run's replay "
                f"executed {entry['replay_commands_executed']} commands, "
                f"{entry['matchings_executed']} matchings were executed, which "
                f"matched {entry['lines_matched']} lines, and "
                f"{entry['other_commands_executed']} other commands were executed"
            )
        self.stdout.write(
            f"{name}: {len(keys)} associations prepared through {YEAR}-06; "
            f"{totals['replay']} commands executed by the replays, "
            f"{totals['matchings']} matchings executed, {totals['lines']} lines "
            f"matched, {totals['other']} other commands executed"
        )
