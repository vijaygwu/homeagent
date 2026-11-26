"""manage.py clear_model_spend_halt: let the model be called again after a
reply was billed more than was reserved for it. Only the founder runs it;
the build never does."""

from argparse import ArgumentParser
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from agents.files import agent_files
from agents.spend import SpendError, SpendGuard


class Command(BaseCommand):
    help = (
        "Append a `cleared` line to var/model-spend.jsonl for one attempt "
        "whose reply was billed more input tokens than the bytes reserved "
        "for it. While such an attempt is not cleared, no command calls the "
        "model. Run by the founder only, with the reason it is safe to go on."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--attempt", required=True)
        parser.add_argument("--reason", required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        reason: str = options["reason"].strip()
        if not reason:
            raise CommandError("--reason must say why it is safe to go on")
        files = agent_files()
        try:
            with SpendGuard(files.spend) as guard:
                guard.clear_halt(options["attempt"], reason)
        except SpendError as exc:
            raise CommandError(exc.reason) from None
        self.stdout.write(f"attempt {options['attempt']} is cleared")
