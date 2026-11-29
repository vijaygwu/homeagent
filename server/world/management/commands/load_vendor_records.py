"""manage.py load_vendor_records: record the world's vendor records through
the action layer."""

from argparse import ArgumentParser
from pathlib import Path
from time import monotonic
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from world.vendor_records_load import VendorRecordsLoadError, load_vendor_records


class Command(BaseCommand):
    help = (
        "Record every line of vendor-records.jsonl in a folder with "
        "record_vendor_tax_form, record_vendor_insurance or "
        "record_vendor_license, as the system actor, for the company that "
        "load_world made from the world.json there. Exits 1, before any "
        "command, when world.json, vendor-records.jsonl or id-map.json is "
        "missing, or when vendor-records.jsonl is not what world.json "
        "gives. Exits 1 at the first command that ends in anything but "
        "executed, with the rows before it recorded and no report written. "
        "Otherwise prints how many commands it issued, executed and "
        "replayed, and how long that took, and writes "
        "vendor-records-report.json. Running it again executes nothing."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        folder: Path = options["dir"]
        started = monotonic()
        try:
            report = load_vendor_records(folder)
        except VendorRecordsLoadError as exc:
            raise CommandError(exc.reason) from exc
        # The time is printed and not kept: the report holds what the spec
        # gives it and nothing else.
        self.stdout.write(
            f"{folder}: issued {report['commands_issued']} commands, executed "
            f"{report['commands_executed']}, replayed {report['commands_replayed']}, "
            f"in {monotonic() - started:.3f} seconds"
        )
