"""manage.py build_lender_golden_set: write the lender questionnaire
agent's golden set beside a generated world and its documents, and check
that it is the pinned file."""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from world.questions import (
    DRAWS_SHA256,
    GOLDEN_SHA256,
    KINDS,
    LABELS,
    SET_NAMES,
    GoldenError,
    GoldenSummary,
    write_golden,
)


def summary_lines(summary: GoldenSummary) -> list[str]:
    """The two hashes and the counts, a few lines for each set. No line of
    the file itself is among them."""
    questionnaires = sum(sum(row.values()) for row in summary.groups.values()) // 10
    lines = [
        f"{summary.path}: {questionnaires} questionnaires",
        f"sha256 {summary.sha256}",
        f"sha256 of the lines of draws {summary.draws_sha256}",
    ]
    for name in SET_NAMES:
        groups = summary.groups[name]
        labels = summary.labels[name]
        lines.append(
            f"{name}: D {groups['D']}, F {groups['F']}, N {groups['N']}; "
            + ", ".join(f"{label} {labels[label]}" for label in LABELS)
            + f"; planted lines {summary.planted[name]} in "
            f"{summary.questionnaires_planted[name]} questionnaires; on a fact "
            f"that is none {summary.none_facts[name]}, on an amended fact "
            f"{summary.amended_facts[name]}"
        )
        lines.append(
            f"{name} by kind: "
            + " ".join(
                f"{kind.code} {summary.kinds[name][kind.code]}" for kind in KINDS
            )
        )
    return lines


class Command(BaseCommand):
    help = (
        "Write lender-golden.jsonl into the folder of a generated world: 160 "
        "lender questionnaires of ten questions each, 50 for the test, 10 "
        "for tuning and two more sets of 50. Reads world.json, events.jsonl "
        "and document-facts.jsonl there and changes none of them. Prints the "
        "file's hash, the hash of its lines of draws and its counts by kind "
        "and by label for each set, and exits 1 when the folder holds seed 1 "
        "at full scale and the file is not the one pinned in the code."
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
                f"{GOLDEN_SHA256} and that of its lines of draws {DRAWS_SHA256}"
            )
        self.stdout.write("the file is the pinned one")
