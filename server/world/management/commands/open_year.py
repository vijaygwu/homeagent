"""manage.py open_year: open the next twelve months of the ledger of one
association of a loaded world."""

import re
from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from world.replay import ReplayError, open_year

# A period as the command line gives it: YYYY-MM, a year from 2000 to 2099.
_MONTH = re.compile(r"20[0-9]{2}-(0[1-9]|1[0-2])")


class Command(BaseCommand):
    help = (
        "Run open_next_year as the system actor for one association of the "
        "world in a folder: the twelve months from the month given, written "
        "YYYY-MM, which must be the month after the ledger's last. Prints "
        "one line that says how the call ended, with (replayed) when it had "
        "been made before, and exits 1, with that line again as the error, "
        "unless it ended executed."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)
        parser.add_argument("--association", required=True)
        parser.add_argument("--first-period", required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        association, first_period = options["association"], options["first_period"]
        if not _MONTH.fullmatch(first_period):
            raise CommandError(f"{first_period!r} is not a month written YYYY-MM")
        try:
            outcome = open_year(options["dir"], association, first_period)
        except ReplayError as exc:
            raise CommandError(exc.reason) from exc
        # One line, in the three forms `adopt_world_budget` has: `ended
        # executed`, the same with ` (replayed)`, and for a refusal the
        # outcome and then its code, as in `ended rejected_invalid
        # (not_next)`.
        code = f" ({outcome.error_code})" if outcome.error_code else ""
        replayed = " (replayed)" if outcome.replayed else ""
        line = (
            f"{association} {first_period}: open_next_year ended "
            f"{outcome.outcome}{code}{replayed}"
        )
        self.stdout.write(line)
        if outcome.outcome != "executed":
            # Exit 1, with the line again as the error.
            raise CommandError(line)
