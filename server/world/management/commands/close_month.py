"""manage.py close_month: close one month of one association of a loaded
world."""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from world.replay import ReplayError, close_month


class Command(BaseCommand):
    help = (
        "Run close_period as the system actor for one association of the "
        "world in a folder and one month, written YYYY-MM. Prints the "
        "result and exits 1 unless the call ends executed. A month this "
        "command has already closed is replayed and exits 0."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)
        parser.add_argument("--association", required=True)
        parser.add_argument("--period", required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        association, period = options["association"], options["period"]
        try:
            outcome = close_month(options["dir"], association, period)
        except ReplayError as exc:
            raise CommandError(exc.reason) from exc
        if outcome.outcome != "executed" or outcome.result is None:
            code = f" ({outcome.error_code})" if outcome.error_code else ""
            detail = f": {outcome.detail}" if outcome.detail else ""
            raise CommandError(
                f"close_period: {association} {period} ended "
                f"{outcome.outcome}{code}{detail}"
            )
        result = outcome.result
        self.stdout.write(
            f"{association} {period}: {'replayed' if outcome.replayed else 'closed'}, "
            f"period {result['period_id']}, {result['accounts']} balances, "
            f"closing debits {result['closing_debit_cents']} cents, "
            f"closing credits {result['closing_credit_cents']} cents"
        )
