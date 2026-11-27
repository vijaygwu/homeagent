"""manage.py build_documents: write the governing documents of every
association of a generated world, and their answer key, beside it."""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from world import documents
from world.documents import DocumentsError, DocumentsSummary, write_documents


def summary_lines(summary: DocumentsSummary) -> list[str]:
    """The counts and the two hashes. No line of either file is among them."""
    counts = (
        f"{summary.documents_path}: {summary.documents} documents of "
        f"{summary.associations} associations, {summary.amendments} of them "
        "amendments"
    )
    return [
        counts,
        f"sha256 {summary.documents_sha256}",
        f"{summary.facts_path}: {summary.associations} lines",
        f"sha256 {summary.facts_sha256}",
    ]


class Command(BaseCommand):
    help = (
        "Write documents.jsonl and document-facts.jsonl into the folder of a "
        "generated world: five documents for every association and an "
        "amendment for some, and the answer key that says where each fact "
        "is written. Reads world.json there and does not change it. Removes "
        "documents-report.json, which a new pair of files makes stale. "
        "Prints the two hashes, and exits 1 when the folder holds seed 1 at "
        "full scale and either file is not the one pinned in the code."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        folder: Path = options["dir"]
        try:
            summary = write_documents(folder)
        except DocumentsError as exc:
            raise CommandError(exc.reason) from exc
        # The report of an earlier load speaks of files that are gone.
        (folder / documents.REPORT_FILE).unlink(missing_ok=True)
        for line in summary_lines(summary):
            self.stdout.write(line)
        if not summary.is_pinned_world:
            self.stdout.write("no hash is pinned for this seed and scale")
            return
        if not summary.is_pinned:
            raise CommandError(
                f"{folder} does not hold the pinned files: their hashes should be "
                f"{documents.DOCUMENTS_SHA256} for {documents.DOCUMENTS_FILE} and "
                f"{documents.FACTS_SHA256} for {documents.FACTS_FILE}"
            )
        self.stdout.write("both files are the pinned ones")
