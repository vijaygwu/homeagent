"""manage.py build_inspection_tune_sets: write the tuning sets of the agent
that reads the photographs beside a generated world, its documents and
its inspections, and check that the file is the pinned one
(docs/specs/t2-a-tuning-harness.md, "The sets `tune` and `check`"). With
--second it writes the second tune file, of the six kinds and the second
drawing, beside the world's second files as well, and checks that one."""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from world import inspection_tune
from world.inspection_cases import KINDS_OF_CASE, KINDS_OF_CASE_2, GoldenError
from world.inspection_tune import (
    TUNE_SET_NAMES,
    TUNE_SET_NAMES_2,
    write_tune,
    write_tune_2,
)
from world.management.commands.build_inspection_golden_set import summary_lines


class Command(BaseCommand):
    help = (
        "Write inspection-tune.jsonl into the folder of a generated world: "
        "120 cases of the agent that reads the photographs in two sets of "
        "60, tune and check, each a scene, a home and a day with what is "
        "right for them, drawn as the golden file's own tuning set, dev, is "
        "drawn, from a stream of their own. A search for a better fixed "
        "text scores what it writes on tune, and what it puts forward is "
        "compared on check. Reads world.json, documents.jsonl and the rule "
        "lines of inspections.jsonl there and changes none of them, nor the "
        "golden file. It draws no picture and calls no model. Prints the "
        "file's hash, the hash of its lines of draws and its counts for "
        "each set, and exits 1 when the folder holds seed 1 at full scale "
        "and the file is not the one pinned in the code. With --second it "
        "writes inspection-tune-2.jsonl in its place: the sets tune-2 and "
        "check-2, 60 cases each, of the second drawing and the six kinds, "
        "drawn as dev-2 is drawn. It then reads documents-2.jsonl and the "
        "rule lines of inspections-2.jsonl there as well, changes none of "
        "the five, and prints and checks the same for the second file."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)
        parser.add_argument(
            "--second",
            action="store_true",
            help="Write the second tune file, inspection-tune-2.jsonl.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        second = options["second"]
        try:
            if second:
                summary = write_tune_2(options["dir"])
            else:
                summary = write_tune(options["dir"])
        except GoldenError as exc:
            raise CommandError(exc.reason) from exc
        if second:
            lines = summary_lines(summary, TUNE_SET_NAMES_2, KINDS_OF_CASE_2)
            pinned = inspection_tune.TUNE_2_SHA256
            pinned_draws = inspection_tune.TUNE_2_DRAWS_SHA256
        else:
            lines = summary_lines(summary, TUNE_SET_NAMES, KINDS_OF_CASE)
            pinned = inspection_tune.TUNE_SHA256
            pinned_draws = inspection_tune.TUNE_DRAWS_SHA256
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
