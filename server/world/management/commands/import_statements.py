"""manage.py import_statements: take in one month's two bank statements of
one association of a loaded world, and nothing after it."""

import re
from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from world.replay import ReplayError, import_statements

# A period as the command line gives it: YYYY-MM, a year from 2000 to 2099.
_MONTH = re.compile(r"20[0-9]{2}-(0[1-9]|1[0-2])")


class Command(BaseCommand):
    help = (
        "For the operating and then the reserve bank account of one "
        "association of the world in a folder, and one month written "
        "YYYY-MM: take in the month's statement from events.jsonl, as the "
        "system actor, with the payload and under the key reconcile_month "
        "gives the same command, and do nothing after it: no line is "
        "matched, no fee or interest recorded and no account reconciled. "
        "Prints how each command ended and exits 1 unless both ended "
        "executed, and where reconcile_month would stop: the file has no "
        "statement of the month, or the association no bank account. "
        "Running it again executes nothing, and reconcile_month run after "
        "it finds both statements taken in."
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
            steps = import_statements(options["dir"], association, period)
        except ReplayError as exc:
            raise CommandError(exc.reason) from exc
        for step in steps:
            self.stdout.write(step.text)
        failed = sum(1 for step in steps if not step.executed)
        if failed:
            raise CommandError(
                f"import_statements: {association} {period}: {failed} of "
                f"{len(steps)} commands did not end executed"
            )
        self.stdout.write(
            f"{association} {period}: all {len(steps)} commands ended executed"
        )
