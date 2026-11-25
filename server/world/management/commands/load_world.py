"""manage.py load_world: create the generated company through the action layer."""

import os
from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from world.loader import DEFAULT_BATCH_SIZE, LoadError, load


class Command(BaseCommand):
    help = (
        "Create the company that world.json in a folder describes, or finish "
        "creating it after a crash. Staff get the password in "
        "HA_STAFF_PASSWORD. Writes id-map.json and adds one run to "
        "load-report.json there. Exits 2 when a first run finds its staff "
        "emails already in use, and 1 on any other failure."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)
        parser.add_argument("--batch-size", type=int, default=DEFAULT_BATCH_SIZE)

    def handle(self, *args: Any, **options: Any) -> None:
        # Never a prompt: the loader runs unattended, and must stop before it
        # writes anything.
        password = os.environ.get("HA_STAFF_PASSWORD")
        if not password:
            raise CommandError("HA_STAFF_PASSWORD is not set")
        folder: Path = options["dir"]
        try:
            entry = load(folder, password, options["batch_size"])
        except LoadError as exc:
            raise CommandError(exc.reason, returncode=exc.exit_code) from exc
        self.stdout.write(
            f"{folder}: run {entry['run']} issued {entry['commands_issued']} "
            f"commands, executed {entry['commands_executed']}, replayed "
            f"{entry['commands_replayed']}, in {entry['elapsed_seconds']} seconds"
        )
