"""manage.py verify_inspections: check the inspections in the database
against the inspections.jsonl they were loaded from."""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from world.inspections_load import InspectionsLoadError, verify_inspections


class Command(BaseCommand):
    help = (
        "Check that the database holds, for the company of the world in a "
        "folder, exactly the rows of inspections.jsonl: every rule line, "
        "round, photograph with its size and its SHA-256, finding, "
        "violation, notice with its sightings and with the SHA-256 of its "
        "stored letter, and closing, no withdrawal and no row more; and "
        "that inspections-report.json names them by their ids. It draws no "
        "picture and reads no picture's bytes. --expect-replay also "
        "requires that the last load_inspections executed no command. "
        "Exits 1 naming the first file that is missing, or listing what "
        "differs. --also inspections-2.jsonl holds the database to the "
        "lines of both files together, each with its own report, and with "
        "--expect-replay requires of both reports that nothing was "
        "executed; it takes no other name. Without it a row of the second "
        "file is one that inspections.jsonl does not hold. It is a check "
        "for a copy no visitor has used: a line a load passed over is "
        "reported as missing."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)
        parser.add_argument("--expect-replay", action="store_true")
        parser.add_argument("--also")

    def handle(self, *args: Any, **options: Any) -> None:
        folder: Path = options["dir"]
        try:
            counts = verify_inspections(
                folder, options["expect_replay"], also=options["also"]
            )
        except InspectionsLoadError as exc:
            raise CommandError(exc.reason) from exc
        self.stdout.write(
            f"{folder}: {counts['rule']} rule lines, {counts['round']} rounds, "
            f"{counts['photograph']} photographs, {counts['finding']} findings, "
            f"{counts['violation']} violations, {counts['notice']} notices and "
            f"{counts['closing']} closings are in the database as written"
        )
