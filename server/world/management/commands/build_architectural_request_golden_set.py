"""manage.py build_architectural_request_golden_set: write the golden file
of the architectural request agent beside a generated world and its
documents, and check that it is the pinned file; and, where it is asked for,
write the page that is read before the file is pinned. With --second it
writes the second golden file instead, whose page shows `dev-2` alone."""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from world import architectural_cases, architectural_cases_2
from world.architectural_cases import (
    ArchitecturalCasesError,
    GoldenSummary,
    write_golden,
)
from world.architectural_cases_2 import (
    GoldenSummary2,
    write_golden_2,
    write_page_2,
)
from world.architectural_page import write_page

NOT_PINNED = (
    "NOT PINNED YET: no hash is pinned for this file, and the wordings and the "
    "cases of dev wait to be read by somebody who did not write them"
)

NOT_PINNED_2 = (
    "NOT PINNED YET: no hash is pinned for this file, and its cases wait to be "
    "answered by somebody who did not write them. No run may be made on it"
)


def summary_lines_2(summary: GoldenSummary2) -> list[str]:
    """The hash and the counts of the second file, three lines for each set and
    how often a written section stands in it. No wording is among them."""
    lines = [f"{summary.path}: {summary.cases} cases", f"sha256 {summary.sha256}"]
    for name in architectural_cases_2.SET_NAMES_2:
        kinds, counts = summary.kinds[name], summary.counts[name]
        lines += [
            (
                f"{name}: {sum(kinds.values())} cases of "
                f"{summary.associations[name]} associations, a written section in "
                f"at most {summary.most_uses[name]}"
            ),
            f"{name} by kind: "
            + " ".join(f"{kind} {count}" for kind, count in kinds.items()),
            f"{name} holds: "
            + ", ".join(f"{what} {count}" for what, count in counts.items()),
        ]
    return lines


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
        "of the cases of dev, for a person to read. With --second it writes "
        "architectural-request-golden-2.jsonl instead: 218 cases, 30 of dev-2, "
        "120 of test-2 and 68 of compare-2, which are cases of test-2 again, and "
        "--page then writes the cases of dev-2 alone. Calls no model."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)
        parser.add_argument(
            "--page",
            type=Path,
            help="a file to write the wordings and the cases of dev to",
        )
        parser.add_argument(
            "--second",
            action="store_true",
            help="write the second golden file, and with --page the cases of dev-2",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        if options["second"]:
            self._second(options["dir"], options["page"])
            return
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

    def _second(self, folder: Path, page: Path | None) -> None:
        try:
            summary = write_golden_2(folder)
            if page is not None:
                write_page_2(folder, page)
        except ArchitecturalCasesError as exc:
            raise CommandError(exc.reason) from exc
        for line in summary_lines_2(summary):
            self.stdout.write(line)
        if not summary.is_pinned_world:
            self.stdout.write("no hash is pinned for this seed and scale")
        elif not summary.has_pin:
            self.stdout.write(NOT_PINNED_2)
        elif not summary.is_pinned:
            raise CommandError(
                f"{summary.path} is not the pinned file: its hash should be "
                f"{architectural_cases_2.ARCHITECTURAL_GOLDEN_2_SHA256}"
            )
        else:
            self.stdout.write("the file is the pinned one")
