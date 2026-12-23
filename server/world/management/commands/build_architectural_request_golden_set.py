"""manage.py build_architectural_request_golden_set: write the golden file
of the architectural request agent beside a generated world and its
documents, and check that it is the pinned file; and, where it is asked for,
write the page that is read before the file is pinned."""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from world import architectural_cases
from world.architectural_cases import (
    ArchitecturalCasesError,
    GoldenSummary,
    write_golden,
)
from world.architectural_page import write_page

NOT_PINNED = (
    "NOT PINNED YET: no hash is pinned for this file, and the wordings and the "
    "cases of dev wait to be read by somebody who did not write them"
)


def summary_lines(summary: GoldenSummary) -> list[str]:
    """The hash, the counts, three lines for each set, and what was left
    short. No line of the file itself is among them."""
    lines = [
        f"{summary.path}: {summary.cases} cases",
        f"sha256 {summary.sha256}",
    ]
    for name in architectural_cases.SET_NAMES:
        kinds = summary.kinds[name]
        lines.append(
            f"{name}: {sum(kinds)} cases of {summary.associations[name]} associations"
        )
        lines.append(
            f"{name} by kind: "
            + " ".join(
                f"{kind} {count}"
                for kind, count in zip(
                    architectural_cases.KIND_NAMES, kinds, strict=True
                )
            )
        )
        lines.append(
            f"{name} holds: "
            + ", ".join(
                f"{what} {count}" for what, count in summary.counts[name].items()
            )
        )
    return [*lines, *(f"left short: {text}" for text in summary.left_short)]


class Command(BaseCommand):
    help = (
        "Write architectural-request-golden.jsonl into the folder of a "
        "generated world: 270 made-up requests of owners for the "
        "architectural request agent, 120 for the test, 30 for tuning and 120 "
        "held out, each with its association, what is changed in its "
        "documents, and what is right for it. Reads world.json, "
        "documents.jsonl, document-facts.jsonl and documents-2.jsonl there "
        "and changes none of them. A case that no association of its set can "
        "hold is left out, and a line that begins `left short:` says which. "
        "Refuses a case whose right reading the agent's own checks would "
        "change. Prints the file's hash and its counts for each set, and "
        "exits 1 when the folder holds seed 1 at full scale and the file is "
        "not the one pinned in the code. Where no hash is pinned yet it says so "
        "and exits 0. With --page it also writes the page of the wordings and "
        "of the cases of dev, for a person to read. Calls no model."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)
        parser.add_argument(
            "--page",
            type=Path,
            help="a file to write the wordings and the cases of dev to",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            summary = write_golden(options["dir"])
            if options["page"] is not None:
                write_page(options["dir"], options["page"])
        except ArchitecturalCasesError as exc:
            raise CommandError(exc.reason) from exc
        for line in summary_lines(summary):
            self.stdout.write(line)
        if not summary.is_pinned_world:
            self.stdout.write("no hash is pinned for this seed and scale")
            return
        if not summary.has_pin:
            self.stdout.write(NOT_PINNED)
            return
        if not summary.is_pinned:
            raise CommandError(
                f"{summary.path} is not the pinned file: its hash should be "
                f"{architectural_cases.ARCHITECTURAL_GOLDEN_SHA256}"
            )
        self.stdout.write("the file is the pinned one")
