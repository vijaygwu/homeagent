"""manage.py load_documents: record the world's documents through the action
layer."""

from argparse import ArgumentParser
from pathlib import Path
from time import monotonic
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from world.documents_load import DocumentsLoadError, load_documents


class Command(BaseCommand):
    help = (
        "Record every document of documents.jsonl in a folder with "
        "record_document, as the system actor, for the company that "
        "load_world made from the world.json there. Exits 1, before any "
        "command, when world.json, documents.jsonl or id-map.json is "
        "missing, or when documents.jsonl is not what world.json gives. "
        "Exits 1 at the first command that ends in anything but executed, "
        "with the documents before it recorded and no report written. "
        "Otherwise prints how many commands it issued, executed and "
        "replayed, and how long that took, and writes "
        "documents-report.json. Running it again executes nothing."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        folder: Path = options["dir"]
        started = monotonic()
        try:
            report = load_documents(folder)
        except DocumentsLoadError as exc:
            raise CommandError(exc.reason) from exc
        # The time is printed and not kept: the report holds what the spec
        # gives it and nothing else.
        self.stdout.write(
            f"{folder}: issued {report['commands_issued']} commands, executed "
            f"{report['commands_executed']}, replayed {report['commands_replayed']}, "
            f"in {monotonic() - started:.3f} seconds"
        )
