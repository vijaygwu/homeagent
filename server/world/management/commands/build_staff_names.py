"""manage.py build_staff_names: write the names of the staff of a generated
world, beside it."""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from world import staff_names
from world.staff_names import StaffNamesError, StaffNamesSummary, write_staff_names


def summary_lines(summary: StaffNamesSummary) -> list[str]:
    """The counts and the hash. No line of the file is among them."""
    counts = f"{summary.path}: {summary.names} names for {summary.staff} staff members"
    return [counts, f"sha256 {summary.sha256}"]


class Command(BaseCommand):
    help = (
        "Write staff-names.jsonl into the folder of a generated world: a "
        "made-up name for each staff member of the world but one, who is "
        "left with none. Reads world.json there and does not change it. "
        "Removes staff-names-report.json, which a new file makes stale. "
        "Prints the counts and the hash, and exits 1 when the folder holds "
        "the full scale and the file is not the one pinned in the code."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        folder: Path = options["dir"]
        try:
            summary = write_staff_names(folder)
        except StaffNamesError as exc:
            raise CommandError(exc.reason) from exc
        # The report of an earlier load speaks of a file that is gone.
        (folder / staff_names.REPORT_FILE).unlink(missing_ok=True)
        for line in summary_lines(summary):
            self.stdout.write(line)
        if not summary.is_pinned_world:
            self.stdout.write("no hash is pinned for this scale")
            return
        if not summary.is_pinned:
            raise CommandError(
                f"{folder} does not hold the pinned file: its hash should be "
                f"{staff_names.STAFF_NAMES_SHA256} for "
                f"{staff_names.STAFF_NAMES_FILE}"
            )
        self.stdout.write("the file is the pinned one")
