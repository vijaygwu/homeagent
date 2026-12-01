"""manage.py load_inspections: record the world's inspections through the
action layer."""

from argparse import ArgumentParser
from pathlib import Path
from time import monotonic
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from world.inspections_load import InspectionsLoadError, load_inspections


class Command(BaseCommand):
    help = (
        "Record every line of inspections.jsonl in a folder with "
        "record_inspection_rule, start_inspection_round, "
        "add_inspection_photograph, record_inspection_finding, "
        "make_violation_notice or close_violation, as the system actor, "
        "for the company that load_world made from the world.json there "
        "and whose documents load_documents recorded. A photograph's "
        "picture is drawn when its command is carried out, and not for a "
        "replay. Exits 1, before any command, when a file is missing, "
        "when inspections.jsonl is not what the world's files give, or "
        "when a line names an association, a home or a document that has "
        "no id. Exits 1 at the first command that ends in anything but "
        "executed, with the rows before it recorded and no report written. "
        "Otherwise prints how many commands it issued, executed and "
        "replayed, and how long that took, and writes "
        "inspections-report.json. Running it again executes nothing."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        folder: Path = options["dir"]
        started = monotonic()
        try:
            report = load_inspections(folder)
        except InspectionsLoadError as exc:
            raise CommandError(exc.reason) from exc
        # The time is printed and not kept: the report holds what the spec
        # gives it and nothing else.
        self.stdout.write(
            f"{folder}: issued {report['commands_issued']} commands, executed "
            f"{report['commands_executed']}, replayed {report['commands_replayed']}, "
            f"in {monotonic() - started:.3f} seconds"
        )
