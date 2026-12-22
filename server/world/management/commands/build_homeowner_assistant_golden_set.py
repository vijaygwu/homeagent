"""manage.py build_homeowner_assistant_golden_set: write the golden file of
the homeowner assistant beside a generated world and its documents, and
check that it is the pinned file; and, where it is asked for, write the
page the founder reads before the file is pinned."""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from world import question_cases
from world.question_cases import GoldenSummary, QuestionCasesError, write_golden
from world.question_page import write_page

NOT_PINNED = (
    "NOT PINNED YET: no hash is pinned for this file, and the wordings and "
    "the cases of dev wait for the founder's reading"
)


def summary_lines(summary: GoldenSummary) -> list[str]:
    """The hash, the counts, two lines for each set, and what was left
    short. No line of the file itself is among them."""
    lines = [
        f"{summary.path}: {summary.cases} cases",
        f"sha256 {summary.sha256}",
    ]
    for name in question_cases.SET_NAMES:
        counts = summary.kinds[name]
        lines.append(
            f"{name}: {sum(counts)} cases of {summary.associations[name]} "
            f"associations, {summary.fact_asks[name]} asks of a fact, "
            f"{summary.figure_asks[name]} asks of a figure and "
            f"{summary.no_pick[name]} cases where no pick is right"
        )
        lines.append(
            f"{name} by kind: "
            + " ".join(
                f"{kind} {count}"
                for kind, count in zip(question_cases.KIND_NAMES, counts, strict=True)
            )
        )
    return [*lines, *(f"left short: {text}" for text in summary.left_short)]


class Command(BaseCommand):
    help = (
        "Write homeowner-assistant-golden.jsonl into the folder of a "
        "generated world: 440 made-up questions of owners for the homeowner "
        "assistant, 200 for the test, 40 for tuning and 200 held out, each "
        "with its association, the figures of a home's account where it is "
        "sent with them, and what is right for it. Reads world.json, "
        "documents.jsonl, document-facts.jsonl and documents-2.jsonl there "
        "and changes none of them. A case that no association of its set can "
        "hold is left out, and a line that begins `left short:` says which. "
        "Prints the file's hash and its counts for each set, and exits 1 "
        "when the folder holds seed 1 at full scale and the file is not the "
        "one pinned in the code. Where no hash is pinned yet it says so and "
        "exits 0. With --page it also writes the page of the wordings and of "
        "the cases of dev, for a person to read. Calls no model."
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
        except QuestionCasesError as exc:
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
                f"{question_cases.HOMEOWNER_ASSISTANT_GOLDEN_SHA256}"
            )
        self.stdout.write("the file is the pinned one")
