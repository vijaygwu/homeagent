"""manage.py verify_vendor_records: check the vendors' records in the
database against the vendor-records.jsonl they were loaded from."""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from world.vendor_records_load import VendorRecordsLoadError, verify_vendor_records


class Command(BaseCommand):
    help = (
        "Check that the database holds, for the vendors of the world in a "
        "folder, exactly the rows of vendor-records.jsonl: each tax form, "
        "certificate and license with its fields and its vendor, and no "
        "other row of the three tables for those vendors; and that "
        "vendor-records-report.json names them by their ids. "
        "--expect-replay also requires that the last load_vendor_records "
        "executed no command. Exits 1 naming the first of world.json, "
        "vendor-records.jsonl, id-map.json and vendor-records-report.json "
        "that is missing, or listing what differs."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)
        parser.add_argument("--expect-replay", action="store_true")

    def handle(self, *args: Any, **options: Any) -> None:
        folder: Path = options["dir"]
        try:
            counts = verify_vendor_records(folder, options["expect_replay"])
        except VendorRecordsLoadError as exc:
            raise CommandError(exc.reason) from exc
        self.stdout.write(
            f"{folder}: {counts['tax_form']} tax forms, {counts['insurance']} "
            f"certificates and {counts['license']} licenses are in the database "
            "as written"
        )
