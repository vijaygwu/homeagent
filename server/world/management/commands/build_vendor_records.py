"""manage.py build_vendor_records: write what is on file for every vendor
of a generated world, beside it."""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from world import vendor_records
from world.vendor_records import (
    VendorRecordsError,
    VendorRecordsSummary,
    write_vendor_records,
)


def summary_lines(summary: VendorRecordsSummary) -> list[str]:
    """The counts and the hash. No line of the file is among them."""
    counts = (
        f"{summary.path}: {summary.lines} lines for {summary.vendors} vendors: "
        f"{summary.tax_forms} tax forms, {summary.general_liability} general "
        f"liability certificates, {summary.workers_compensation} workers' "
        f"compensation certificates and {summary.licenses} licenses"
    )
    return [counts, f"sha256 {summary.sha256}"]


class Command(BaseCommand):
    help = (
        "Write vendor-records.jsonl into the folder of a generated world: "
        "a tax form, insurance certificates and licenses for its vendors, "
        "with five vendors that are not in good standing on 2026-12-15. "
        "Reads world.json there and does not change it. Removes "
        "vendor-records-report.json, which a new file makes stale. Prints "
        "the counts and the hash, and exits 1 when the folder holds seed 1 "
        "at full scale and the file is not the one pinned in the code."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        folder: Path = options["dir"]
        try:
            summary = write_vendor_records(folder)
        except VendorRecordsError as exc:
            raise CommandError(exc.reason) from exc
        # The report of an earlier load speaks of a file that is gone.
        (folder / vendor_records.REPORT_FILE).unlink(missing_ok=True)
        for line in summary_lines(summary):
            self.stdout.write(line)
        if not summary.is_pinned_world:
            self.stdout.write("no hash is pinned for this seed and scale")
            return
        if not summary.is_pinned:
            raise CommandError(
                f"{folder} does not hold the pinned file: its hash should be "
                f"{vendor_records.VENDOR_RECORDS_SHA256} for "
                f"{vendor_records.VENDOR_RECORDS_FILE}"
            )
        self.stdout.write("the file is the pinned one")
