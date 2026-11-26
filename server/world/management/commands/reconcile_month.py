"""manage.py reconcile_month: reconcile one month of the two bank accounts
of one association of a loaded world."""

import re
from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from world.replay import ReplayError, reconcile_month

# A period as the command line gives it: YYYY-MM, a year from 2000 to 2099.
_MONTH = re.compile(r"20[0-9]{2}-(0[1-9]|1[0-2])")


class Command(BaseCommand):
    help = (
        "For the operating and then the reserve bank account of one "
        "association of the world in a folder, and one month written "
        "YYYY-MM: take in the month's statement from events.jsonl, match "
        "it, record each fee and each interest line that has no match, and "
        "reconcile the account, as the system actor. Prints how each "
        "command ended, with the four figures of each reconciliation, and "
        "exits 1 unless every one ended executed. Running it again replays "
        "what has not changed, and matches and reconciles again after the "
        "books have."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)
        parser.add_argument("--association", required=True)
        parser.add_argument("--period", required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        association, period = options["association"], options["period"]
        if not _MONTH.fullmatch(period):
            raise CommandError(f"{period!r} is not a month written YYYY-MM")
        try:
            steps = reconcile_month(options["dir"], association, period)
        except ReplayError as exc:
            raise CommandError(exc.reason) from exc
        for step in steps:
            self.stdout.write(step.text)
        failed = sum(1 for step in steps if not step.executed)
        if failed:
            raise CommandError(
                f"reconcile_month: {association} {period}: {failed} of "
                f"{len(steps)} commands did not end executed"
            )
        self.stdout.write(
            f"{association} {period}: all {len(steps)} commands ended executed"
        )
