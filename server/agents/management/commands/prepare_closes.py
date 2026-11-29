"""manage.py prepare_closes: for each of a company's associations with a
ledger, work out the steps that close its earliest open month and propose
each one. It calls no model."""

from argparse import ArgumentParser
from typing import Any
from uuid import UUID

from django.core.management.base import BaseCommand, CommandError

from agents.close import LOGGED_NEEDS_PERSON, PREPARED, prepare_closes, prepared_line
from agents.invoice import RunStopped


class Command(BaseCommand):
    help = (
        "Prepare the close of the earliest open month of each association "
        "of one company that has a ledger, by name and then id: the "
        "statements matched by rule, each fee and each interest line "
        "recorded, each bank account reconciled and the month closed, each "
        "step proposed as the close agent for a person to approve. Nothing "
        "is carried out. An association where agents are switched off for "
        "one of the four commands waits; so does a month that has not "
        "ended or lacks a bank statement; a month whose steps still wait "
        "for a person is left as it is; and a month that needs a person "
        "is logged with the reason, once. --limit counts only the months "
        "that are prepared. The run stops before anything is written when "
        "the level of match_bank_statement, reconcile_bank_account or "
        "close_period is auto anywhere: this agent only proposes. It calls "
        "no model. Exits 1 when the run stops before its end."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--company", type=UUID, required=True)
        parser.add_argument("--limit", type=int)

    def handle(self, *args: Any, **options: Any) -> None:
        limit = options["limit"]
        if limit is not None and limit < 1:
            raise CommandError("--limit must be at least 1")
        try:
            done = prepare_closes(
                options["company"],
                limit,
                on_done=lambda prepared: self.stdout.write(prepared_line(prepared)),
            )
        except RunStopped as exc:
            raise CommandError(exc.reason) from None
        prepared = sum(1 for one in done if one.state == PREPARED)
        handed = sum(1 for one in done if one.state == LOGGED_NEEDS_PERSON)
        self.stdout.write(
            f"{len(done)} associations: {prepared} months prepared, {handed} "
            f"logged as needing a person, {len(done) - prepared - handed} "
            "passed over"
        )
