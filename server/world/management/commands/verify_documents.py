"""manage.py verify_documents: check the documents in the database against
the documents.jsonl they were loaded from."""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from world.documents_load import DocumentsLoadError, verify_documents


class Command(BaseCommand):
    help = (
        "Check that the database holds, for every association of the world "
        "in a folder, exactly the documents of documents.jsonl: each one's "
        "kind, title, date and amended document, and its sections in order, "
        "and no other document; and that documents-report.json names them "
        "by their ids. --expect-replay also requires that the last "
        "load_documents executed no command. Exits 1 naming the first of "
        "world.json, documents.jsonl, id-map.json and documents-report.json "
        "that is missing, or listing what differs. --also documents-2.jsonl "
        "holds the database to the documents of both files together, each "
        "with its own report, and with --expect-replay requires of both "
        "reports that nothing was executed; it takes no other name. "
        "Without it a document of the second file is one that "
        "documents.jsonl does not hold. It is a check for a copy no "
        "visitor has used: a document a load passed over is reported as "
        "missing."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)
        parser.add_argument("--expect-replay", action="store_true")
        parser.add_argument("--also")

    def handle(self, *args: Any, **options: Any) -> None:
        folder: Path = options["dir"]
        try:
            documents, sections = verify_documents(
                folder, options["expect_replay"], also=options["also"]
            )
        except DocumentsLoadError as exc:
            raise CommandError(exc.reason) from exc
        self.stdout.write(
            f"{folder}: {documents} documents and {sections} sections are in "
            "the database as written"
        )
