"""manage.py build_upkeep: write the second files of a generated world,
beside it: the standards of upkeep and one more round of photographs."""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from world import upkeep
from world.upkeep import UpkeepError, UpkeepSummary, write_upkeep


def summary_lines(summary: UpkeepSummary) -> list[str]:
    """The counts, the two hashes and the round's day. No line of either
    file is among them."""
    rules, rounds, photographs = summary.counts
    weeds, mildew, mailbox = summary.rules_by_kind
    documents = (
        f"{summary.documents_path}: {summary.documents} documents, "
        f"{summary.with_walls} of three sections and "
        f"{summary.documents - summary.with_walls} of two"
    )
    counts = (
        f"{summary.inspections_path}: {summary.lines} lines: {rules} rule lines, "
        f"{weeds} for weeds, {mildew} for mildew and {mailbox} for the mailbox, "
        f"{rounds} round, walked on {summary.walked_on}, and {photographs} "
        "photographs"
    )
    return [
        documents,
        f"sha256 {summary.documents_sha256}",
        counts,
        f"sha256 {summary.inspections_sha256}",
    ]


class Command(BaseCommand):
    help = (
        "Write documents-2.jsonl and inspections-2.jsonl into the folder of "
        "a generated world: the standards of upkeep of every association "
        "whose owners keep their lots, a rule line for weeds, for mildew "
        "and for the mailbox for each section they hold, and one more round "
        "of drawn photographs of assoc-001, of its homes after the first "
        "hundred. Reads world.json, documents.jsonl, document-facts.jsonl "
        "and inspections.jsonl there and changes none. Writes nothing, and "
        "exits 1, where assoc-001 has no home after its first hundred or "
        "its owners do not keep their lots. Removes documents-2-report.json "
        "and inspections-2-report.json, which a new pair of files makes "
        "stale. Prints the counts, the two hashes and the round's day, and "
        "exits 1 when the folder holds seed 1 at full scale and either file "
        "is not the one pinned in the code."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        folder: Path = options["dir"]
        try:
            # It removes the two reports of an earlier load, which speak
            # of files that are gone, once both files are written.
            summary = write_upkeep(folder)
        except UpkeepError as exc:
            raise CommandError(exc.reason) from exc
        for line in summary_lines(summary):
            self.stdout.write(line)
        if not summary.is_pinned_world:
            self.stdout.write("no hash is pinned for this seed and scale")
            return
        if not summary.is_pinned:
            raise CommandError(
                f"{folder} does not hold the pinned files: their hashes should be "
                f"{upkeep.DOCUMENTS_2_SHA256} for {upkeep.DOCUMENTS_2_FILE} and "
                f"{upkeep.INSPECTIONS_2_SHA256} for {upkeep.INSPECTIONS_2_FILE}"
            )
        self.stdout.write("both files are the pinned ones")
