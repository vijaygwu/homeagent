"""manage.py verify_staff_names: check the names of the world's staff in
the database against the staff-names.jsonl they were loaded from."""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from world.staff_names_load import StaffNamesLoadError, verify_staff_names


class Command(BaseCommand):
    help = (
        "Check that each staff member of the world in a folder has, in the "
        "database, exactly the name staff-names.jsonl gives its key, and "
        "none where the file gives none; and that staff-names-report.json "
        "names the staff members of the file's lines by their ids. "
        "--expect-replay also requires that the last load_staff_names "
        "executed no command. Exits 1 naming the first of world.json, "
        "staff-names.jsonl, id-map.json and staff-names-report.json that "
        "is missing, or listing what differs."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)
        parser.add_argument("--expect-replay", action="store_true")

    def handle(self, *args: Any, **options: Any) -> None:
        folder: Path = options["dir"]
        try:
            counts = verify_staff_names(folder, options["expect_replay"])
        except StaffNamesLoadError as exc:
            raise CommandError(exc.reason) from exc
        self.stdout.write(
            f"{folder}: {counts['named']} staff members have their names in the "
            f"database as written, and {counts['unnamed']} have none"
        )
