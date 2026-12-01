"""manage.py build_inspections: write the inspections of a generated world,
beside it."""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from world import inspections
from world.inspections import (
    InspectionsError,
    InspectionsSummary,
    write_inspections,
)


def summary_lines(summary: InspectionsSummary) -> list[str]:
    """The counts and the hash. No line of the file is among them."""
    rules, rounds, photographs, findings, notices, closings = summary.counts
    lawn, trash, vehicles = summary.rules_by_kind
    counts = (
        f"{summary.path}: {summary.lines} lines: {rules} rule lines, {vehicles} "
        f"for vehicles, {trash} for trash containers and {lawn} for the lawn, "
        f"{rounds} rounds, {photographs} photographs, {findings} findings, "
        f"{notices} notices and {closings} closings"
    )
    return [counts, f"sha256 {summary.sha256}"]


class Command(BaseCommand):
    help = (
        "Write inspections.jsonl into the folder of a generated world: a "
        "rule line of each kind for every association, two rounds of drawn "
        "photographs of the first hundred homes of assoc-001, and the "
        "findings, notices and closings of the made-up company. Reads "
        "world.json, documents.jsonl and document-facts.jsonl there and "
        "changes none. Writes nothing, and exits 1, where assoc-001 has "
        "fewer than a hundred homes or lacks a rule line of one of the "
        "three kinds. Removes inspections-report.json, which a new file "
        "makes stale. Prints the counts and the hash, and exits 1 when the "
        "folder holds seed 1 at full scale and the file is not the one "
        "pinned in the code."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        folder: Path = options["dir"]
        try:
            summary = write_inspections(folder)
        except InspectionsError as exc:
            raise CommandError(exc.reason) from exc
        # The report of an earlier load speaks of a file that is gone.
        (folder / inspections.REPORT_FILE).unlink(missing_ok=True)
        for line in summary_lines(summary):
            self.stdout.write(line)
        if not summary.is_pinned_world:
            self.stdout.write("no hash is pinned for this seed and scale")
            return
        if not summary.is_pinned:
            raise CommandError(
                f"{folder} does not hold the pinned file: its hash should be "
                f"{inspections.INSPECTIONS_SHA256} for "
                f"{inspections.INSPECTIONS_FILE}"
            )
        self.stdout.write("the file is the pinned one")
