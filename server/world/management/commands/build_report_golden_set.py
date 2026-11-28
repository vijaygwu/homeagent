"""manage.py build_report_golden_set: write the board report agent's golden
set beside a generated world, and check that it is the pinned file."""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from world.reports import (
    GOLDEN_SHA256,
    SET_NAMES,
    SHAPES,
    GoldenError,
    GoldenSummary,
    write_golden,
)


def summary_lines(summary: GoldenSummary) -> list[str]:
    """The file's hash and its counts, one line for each set. No line of
    the file itself is among them."""
    lines = [
        f"{summary.path}: {sum(summary.pairs.values())} pairs",
        f"sha256 {summary.sha256}",
    ]
    for name in SET_NAMES:
        shapes = summary.shapes[name]
        lines.append(
            f"{name}: {summary.pairs[name]} pairs; "
            + ", ".join(f"{shape} {shapes[shape]}" for shape in SHAPES)
            + f"; planted lines {summary.planted[name]}"
        )
    return lines


class Command(BaseCommand):
    help = (
        "Write report-golden.jsonl into the folder of a generated world: "
        "pairs of an association and a month from January to June 2025, 50 "
        "for the test, up to 14 for tuning and two more sets of 50, each "
        "with what a report of that month must speak of. Reads world.json "
        "and events.jsonl there, changes neither and reads no database. "
        "Prints the file's hash, the number of pairs in each set and, for "
        "each set, how many pairs have each of the seven shapes, and exits 1 "
        "when the folder holds seed 1 at full scale and the file is not the "
        "one pinned in the code."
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
        if not summary.is_pinned_world:
            self.stdout.write("no hash is pinned for this seed and scale")
            return
        if not summary.is_pinned:
            raise CommandError(
                f"{summary.path} is not the pinned file: its hash should be "
                f"{GOLDEN_SHA256}"
            )
        self.stdout.write("the file is the pinned one")
