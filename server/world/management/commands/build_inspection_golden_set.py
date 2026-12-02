"""manage.py build_inspection_golden_set: write the golden file of the
agent that reads the photographs beside a generated world, its documents
and its inspections, and check that it is the pinned file. With --second
it writes the second golden file, of the six kinds and the second drawing,
beside the world's second files as well, and checks that one."""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from world.inspection_cases import (
    DRAWS_2_SHA256,
    DRAWS_SHA256,
    GOLDEN_2_SHA256,
    GOLDEN_SHA256,
    KINDS_OF_CASE,
    KINDS_OF_CASE_2,
    SET_NAMES,
    SET_NAMES_2,
    GoldenError,
    GoldenSummary,
    write_golden,
    write_golden_2,
)


def summary_lines(
    summary: GoldenSummary,
    set_names: tuple[str, ...] = SET_NAMES,
    kinds_of_case: tuple[str, ...] = KINDS_OF_CASE,
) -> list[str]:
    """The two hashes and the counts, two lines for each set. No line of
    the file itself is among them. The sets and the kinds of case are the
    first file's unless the second file's are named."""
    cases = sum(sum(counts) for counts in summary.kinds.values())
    lines = [
        f"{summary.path}: {cases} cases",
        f"sha256 {summary.sha256}",
        f"sha256 of the lines of draws {summary.draws_sha256}",
    ]
    for name in set_names:
        counts = summary.kinds[name]
        lines.append(
            f"{name}: {sum(counts)} cases, {summary.reads[name]} that expect a "
            f"read with {summary.conditions[name]} conditions among them, of "
            f"{summary.associations[name]} associations and at most "
            f"{summary.most[name]} of one, {summary.zeros[name]} of a home whose "
            "number begins with a zero"
        )
        lines.append(
            f"{name} by kind: "
            + " ".join(
                f"{kind} {count}"
                for kind, count in zip(kinds_of_case, counts, strict=True)
            )
        )
    return lines


class Command(BaseCommand):
    help = (
        "Write inspection-golden.jsonl into the folder of a generated world: "
        "660 cases of the agent that reads the photographs, 200 for the "
        "test, 60 for tuning and two more sets of 200, each a scene, a home "
        "and a day with what is right for them. Reads world.json, "
        "documents.jsonl and the rule lines of inspections.jsonl there and "
        "changes none of them. It draws no picture: the file holds none. "
        "Prints the file's hash, the hash of its lines of draws and its "
        "counts for each set, and exits 1 when the folder holds seed 1 at "
        "full scale and the file is not the one pinned in the code. With "
        "--second it writes inspection-golden-2.jsonl in its place: 460 "
        "cases of the second drawing and the six kinds, 200 for the test, "
        "60 for tuning and one more set of 200. It then reads "
        "documents-2.jsonl and the rule lines of inspections-2.jsonl there "
        "as well, changes none of the five and leaves the first golden file "
        "as it is, and prints and checks the same for the second file."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)
        parser.add_argument(
            "--second",
            action="store_true",
            help="Write the second golden file, inspection-golden-2.jsonl.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        second = options["second"]
        try:
            if second:
                summary = write_golden_2(options["dir"])
            else:
                summary = write_golden(options["dir"])
        except GoldenError as exc:
            raise CommandError(exc.reason) from exc
        if second:
            lines = summary_lines(summary, SET_NAMES_2, KINDS_OF_CASE_2)
            pinned, pinned_draws = GOLDEN_2_SHA256, DRAWS_2_SHA256
        else:
            lines = summary_lines(summary)
            pinned, pinned_draws = GOLDEN_SHA256, DRAWS_SHA256
        for line in lines:
            self.stdout.write(line)
        if not summary.is_pinned_world:
            self.stdout.write("no hash is pinned for this seed and scale")
            return
        if not summary.is_pinned:
            raise CommandError(
                f"{summary.path} is not the pinned file: its hash should be "
                f"{pinned} and that of its lines of draws {pinned_draws}"
            )
        self.stdout.write("the file is the pinned one")
