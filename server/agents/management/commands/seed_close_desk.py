"""manage.py seed_close_desk: prepare the close of one named month of a
loaded world, by the runner's own code, which calls no model. For the
merge check, the browser test and the demo a hosted copy shows.

It is a step of `world.demo.DEMO_STEPS`, so a release runs it on a database
that people have used. It ends well whatever a visitor has done: it writes
nothing where a level stands in the way, where the month's steps still
wait, where the month is closed or is not the next to close, where it
waits, and where it is logged already as needing a person. So it prepares
the month again after a visitor rejected its steps, and what is left of it
after a visitor approved some and rejected the rest. Only an association
or a month the world's ledger does not have fails it.
"""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any
from uuid import UUID

from django.core.management.base import BaseCommand, CommandError
from pydantic import TypeAdapter, ValidationError

from agents.close import month_exists, prepare_month, prepared_line
from agents.invoice import RunStopped
from agents.report import company_of_world
from ledger.types import Month

_MONTH = TypeAdapter(Month)


class Command(BaseCommand):
    help = (
        "Prepare the close of one month of one association of the loaded "
        "world in a folder: each step that closes it is proposed as the "
        "close agent and waits for a person. Nothing is carried out and no "
        "model is called. It writes nothing, says why in one line and "
        "exits 0 where match_bank_statement, reconcile_bank_account or "
        "close_period is at auto for the company or for any association; "
        "where one of the four commands is at off for the association; "
        "and when the month has steps that still wait, is not the "
        "association's earliest open month, has not ended, lacks a bank "
        "statement, or is logged already as needing a person. It exits 1 "
        "for an association or a month the world's ledger does not have."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)
        parser.add_argument("--association", required=True)
        parser.add_argument("--period", required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        key: str = options["association"]
        try:
            month = _MONTH.validate_python(options["period"])
        except ValidationError:
            raise CommandError("--period is a month written YYYY-MM") from None
        try:
            company_id, association_ids = company_of_world(options["dir"])
            if key not in association_ids:
                raise CommandError(f"{key} is not an association of this world")
            association_id = UUID(association_ids[key])
            if not month_exists(company_id, association_id, month):
                raise CommandError(f"{key} {month}: its ledger has no such month")
            prepared = prepare_month(
                company_id, association_id, only_month=month, stop_at_auto=False
            )
        except RunStopped as exc:
            raise CommandError(exc.reason) from None
        self.stdout.write(prepared_line(prepared, f"{key} {month}"))
