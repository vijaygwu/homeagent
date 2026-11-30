"""manage.py load_staff_names: set the names of the world's staff through
the action layer."""

from argparse import ArgumentParser
from pathlib import Path
from time import monotonic
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from world.staff_names_load import StaffNamesLoadError, load_staff_names


class Command(BaseCommand):
    help = (
        "Set every name of staff-names.jsonl in a folder with "
        "set_staff_name, as the system actor, for the staff of the company "
        "that load_world made from the world.json there. Exits 1, before "
        "any command, when world.json, staff-names.jsonl or id-map.json is "
        "missing, or when staff-names.jsonl is not what world.json gives. "
        "Exits 1 at the first command that ends in anything but executed, "
        "with the names before it set and no report written. Otherwise "
        "prints how many commands it issued, executed and replayed, and "
        "how long that took, and writes staff-names-report.json. Running "
        "it again executes nothing."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        folder: Path = options["dir"]
        started = monotonic()
        try:
            report = load_staff_names(folder)
        except StaffNamesLoadError as exc:
            raise CommandError(exc.reason) from exc
        # The time is printed and not kept: the report holds what the spec
        # gives it and nothing else.
        self.stdout.write(
            f"{folder}: issued {report['commands_issued']} commands, executed "
            f"{report['commands_executed']}, replayed {report['commands_replayed']}, "
            f"in {monotonic() - started:.3f} seconds"
        )
