"""manage.py replay_events: run one association's money events through the
ledger's commands."""

from argparse import ArgumentParser
from datetime import date
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from world.replay import DEFAULT_BATCH_SIZE, ReplayError, replay


def _day(text: str) -> date:
    """A day written YYYY-MM-DD."""
    return date.fromisoformat(text)


class Command(BaseCommand):
    help = (
        "Set up the ledger of one association of the world in a folder, open "
        "a bank account behind each of its two cash accounts, and record its "
        "assessments, owner payments and vendor invoices, the approvals and "
        "payments of its vendor bills and its transfers to the reserve "
        "account, dated on or before a day, in file order, or finish "
        "recording them after a crash. Adds one run to replay-report.json "
        "there. Exits 1 on any failure, with nothing of the batch that failed "
        "kept."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)
        parser.add_argument("--association", required=True)
        parser.add_argument("--through", type=_day, required=True)
        parser.add_argument("--batch-size", type=int, default=DEFAULT_BATCH_SIZE)

    def handle(self, *args: Any, **options: Any) -> None:
        folder: Path = options["dir"]
        try:
            entry = replay(
                folder,
                options["association"],
                options["through"],
                options["batch_size"],
            )
        except ReplayError as exc:
            raise CommandError(exc.reason) from exc
        self.stdout.write(
            f"{folder}: run {entry['run']} for {entry['association']} through "
            f"{entry['through']} issued {entry['commands_issued']} commands, "
            f"executed {entry['commands_executed']}, replayed "
            f"{entry['commands_replayed']}, skipped {entry['events_skipped']} "
            f"events, in {entry['elapsed_seconds']} seconds"
        )
