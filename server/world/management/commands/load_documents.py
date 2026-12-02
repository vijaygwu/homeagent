"""manage.py load_documents: record the world's documents through the action
layer."""

from argparse import ArgumentParser
from pathlib import Path
from time import monotonic
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from world.documents_load import DocumentsLoadError, load_documents


def passed_over_lines(report: dict[str, Any]) -> list[str]:
    """One line for each document of the second file the load passed
    over: its place in the file, its key and the code its call was
    refused with."""
    return [
        f"passed over: line {entry['line']}, {entry['type']} {entry['key']}: "
        f"record_document was refused ({entry['refusal']})"
        for entry in report["passed_over"]
    ]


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
        "documents-report.json. Running it again executes nothing. "
        "--file documents-2.jsonl records the world's second file of "
        "documents in the same way, once it is held to what the world's "
        "files give, and writes documents-2-report.json; it takes no "
        "other name. With it, and only then, a document whose title a "
        "visitor's document holds is passed over: a call that ends "
        "title_taken or duplicate is no failure, the line is named in the "
        "report and printed, and the command exits 0."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)
        parser.add_argument("--file")

    def handle(self, *args: Any, **options: Any) -> None:
        folder: Path = options["dir"]
        file: str | None = options["file"]
        started = monotonic()
        try:
            report = load_documents(folder, file=file)
        except DocumentsLoadError as exc:
            raise CommandError(exc.reason) from exc
        # The time is printed and not kept: the report holds what the spec
        # gives it and nothing else.
        if file is not None:
            # The second file: its counts hold the calls that were refused
            # and the lines passed over, and each such line is printed.
            self.stdout.write(
                f"{folder}: {file}: issued {report['commands_issued']} commands, "
                f"executed {report['commands_executed']}, replayed "
                f"{report['commands_replayed']}, refused "
                f"{report['commands_refused']}; passed over "
                f"{report['lines_passed_over']} lines, in "
                f"{monotonic() - started:.3f} seconds"
            )
            for line in passed_over_lines(report):
                self.stdout.write(line)
            return
        self.stdout.write(
            f"{folder}: issued {report['commands_issued']} commands, executed "
            f"{report['commands_executed']}, replayed {report['commands_replayed']}, "
            f"in {monotonic() - started:.3f} seconds"
        )
