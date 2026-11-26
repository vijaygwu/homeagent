"""manage.py start_model_spend_ledger: start the spend ledger of a checkout
that has none, from what the provider's cost report shows. Only the founder
runs it; the build never does."""

from argparse import ArgumentParser
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from agents.files import agent_files
from agents.prices import dollars_to_micro, micro_to_dollars
from agents.spend import SpendError, SpendGuard


class Command(BaseCommand):
    help = (
        "Write var/model-spend.jsonl with one opening line for the amount "
        "already spent on the API key's workspace, as the provider's cost "
        "report shows it. For a checkout whose ledger is missing while "
        "docs/evals/invoice-agent-runs.jsonl says money has been spent, as "
        "in a fresh clone or after the ledger was lost. Refused when a "
        "ledger exists. Run by the founder only."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--already-spent-usd", required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            amount = dollars_to_micro(options["already_spent_usd"])
        except ValueError as exc:
            raise CommandError(f"--already-spent-usd: {exc}") from None
        files = agent_files()
        try:
            with SpendGuard(files.spend) as guard:
                guard.start_ledger(amount)
        except SpendError as exc:
            raise CommandError(exc.reason) from None
        self.stdout.write(
            f"{files.spend_ledger}: started with {micro_to_dollars(amount)} "
            "dollars already spent"
        )
