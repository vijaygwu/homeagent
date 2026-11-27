"""manage.py close_year: close one fiscal year of one association of a
loaded world."""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from world.replay import ReplayError, close_year


class Command(BaseCommand):
    help = (
        "Run close_fiscal_year as the system actor for one association of "
        "the world in a folder and the fiscal year that starts in January "
        "of the year given: one entry, dated the first day of the next "
        "year, carries the year's revenue less its expenses into each "
        "fund's balance. Prints one line that says how the call ended, "
        "with (replayed) when it had been made before, and exits 1, with "
        "that line again as the error, unless it ended executed."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)
        parser.add_argument("--association", required=True)
        parser.add_argument("--year", type=int, required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        association, year = options["association"], options["year"]
        if not 2000 <= year <= 2099:
            raise CommandError(f"{year} is not a year from 2000 to 2099")
        try:
            outcome = close_year(options["dir"], association, year)
        except ReplayError as exc:
            raise CommandError(exc.reason) from exc
        # One line, in the three forms `adopt_world_budget` has: `ended
        # executed`, the same with ` (replayed)`, and for a refusal the
        # outcome and then its code, as in `ended rejected_invalid
        # (year_open)`.
        code = f" ({outcome.error_code})" if outcome.error_code else ""
        replayed = " (replayed)" if outcome.replayed else ""
        line = (
            f"{association} {year}: close_fiscal_year ended "
            f"{outcome.outcome}{code}{replayed}"
        )
        self.stdout.write(line)
        if outcome.outcome != "executed":
            # Exit 1, with the line again as the error.
            raise CommandError(line)
