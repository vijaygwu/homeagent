"""manage.py build_invoice_golden_set: write the invoice agent's golden set
beside a generated world, and check that it is the approved file."""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from world.mail import (
    GOLDEN_FIRST_600_SHA256,
    GOLDEN_SHA256,
    SET_NAMES,
    TWIST_NAMES,
    GoldenError,
    GoldenSummary,
    write_golden,
)


def summary_lines(summary: GoldenSummary) -> list[str]:
    """The two hashes and the table of counts, one set per line. No line of
    the file itself is among them."""
    cases = sum(sum(row.values()) for row in summary.counts.values())
    lines = [
        f"{summary.path}: {cases} cases",
        f"sha256 {summary.sha256}",
        f"sha256 of the first 600 lines {summary.first_600_sha256}",
    ]
    for name in SET_NAMES:
        row = summary.counts[name]
        cells = ", ".join(f"{twist} {row[twist]}" for twist in TWIST_NAMES)
        lines.append(
            f"{name}: {cells}; should be handed to a person {summary.handed_over[name]}"
        )
    return lines


class Command(BaseCommand):
    help = (
        "Write invoice-golden.jsonl into the folder of a generated world: "
        "1,600 invoices of that world as emails, 500 for the test, 100 for "
        "tuning and two more sets of 500. Reads world.json and events.jsonl "
        "there and changes neither. Prints the file's two hashes and its "
        "counts by twist, and exits 1 unless the file is the one pinned in "
        "the code, which is the file for seed 1 at full scale."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            summary = write_golden(options["dir"])
        except GoldenError as exc:
            raise CommandError(exc.reason) from exc
        for line in summary_lines(summary):
            self.stdout.write(line)
        if not summary.is_pinned:
            raise CommandError(
                f"{summary.path} is not the pinned file: its hashes should be "
                f"{GOLDEN_SHA256} and, for the first 600 lines, "
                f"{GOLDEN_FIRST_600_SHA256}"
            )
        self.stdout.write("the file is the pinned one")
