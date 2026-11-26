"""manage.py adopt_world_budget: adopt the world's budget for one year for
one association of a loaded world."""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from world.replay import ReplayError, adopt_world_budget


class Command(BaseCommand):
    help = (
        "Run adopt_budget as the system actor for one association of the "
        "world in a folder and one year: the budget world.json's own "
        "figures give, the same amount in each of the twelve months from "
        "January, for sixteen revenue and expense accounts. It posts "
        "nothing to the books. Prints how the call ended, with (replayed) "
        "when it had been made before, and exits 1 unless it ended "
        "executed. --expect-replay also exits 1 when the call was not a "
        "replay; the budget is adopted all the same."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)
        parser.add_argument("--association", required=True)
        parser.add_argument("--year", type=int, required=True)
        parser.add_argument("--expect-replay", action="store_true")

    def handle(self, *args: Any, **options: Any) -> None:
        association, year = options["association"], options["year"]
        # The call is committed by the time it returns: the exit code is
        # decided afterwards, so a first run with --expect-replay adopts the
        # budget and then exits 1.
        try:
            outcome = adopt_world_budget(options["dir"], association, year)
        except ReplayError as exc:
            raise CommandError(exc.reason) from exc
        # One line, worded the way reconcile_month words its steps and built
        # here from the outcome: `ended executed`, the same with
        # ` (replayed)`, or for a refusal the outcome and then its code, as
        # in `ended rejected_invalid (already_adopted)`.
        code = f" ({outcome.error_code})" if outcome.error_code else ""
        replayed = " (replayed)" if outcome.replayed else ""
        self.stdout.write(
            f"{association} {year}: adopt_budget ended {outcome.outcome}{code}{replayed}"
        )
        if outcome.outcome != "executed":
            raise CommandError(
                f"adopt_world_budget: {association} {year}: the call did not end "
                "executed"
            )
        if options["expect_replay"] and not outcome.replayed:
            raise CommandError(
                f"adopt_world_budget: {association} {year}: the call was expected "
                "to be a replay and was carried out"
            )
