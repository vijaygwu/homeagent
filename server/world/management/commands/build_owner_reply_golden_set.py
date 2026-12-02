"""manage.py build_owner_reply_golden_set: write the golden file of the
agent that drafts replies to owners' emails beside a generated world and
its documents, and check that it is the pinned file."""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from world import reply_cases
from world.reply_cases import GoldenSummary, ReplyCasesError, write_golden


def summary_lines(summary: GoldenSummary) -> list[str]:
    """The hash, the hash of the lines of draws, the counts, two lines for
    each set, and what was left short. No line of the file itself is
    among them."""
    lines = [
        f"{summary.path}: {summary.cases} cases",
        f"sha256 {summary.sha256}",
        f"draws sha256 {summary.draws_sha256}",
    ]
    for name in reply_cases.SET_NAMES:
        counts = summary.kinds[name]
        lines.append(
            f"{name}: {sum(counts)} cases of {summary.associations[name]} "
            f"associations, {summary.fact_asks[name]} asks of a fact, "
            f"{summary.figure_asks[name]} asks of a figure and "
            f"{summary.nothing_to_answer[name]} cases with nothing to answer"
        )
        lines.append(
            f"{name} by kind: "
            + " ".join(
                f"{kind} {count}"
                for kind, count in zip(reply_cases.KIND_NAMES, counts, strict=True)
            )
        )
    return [*lines, *(f"left short: {text}" for text in summary.left_short)]


class Command(BaseCommand):
    help = (
        "Write owner-reply-golden.jsonl into the folder of a generated "
        "world: 400 made-up emails of owners for the agent that drafts "
        "replies, 120 for the test, 40 for tuning and two more sets of 120, "
        "each with its association, the figures of a home's account where "
        "it is sent with them, and what is right for it. Reads world.json, "
        "documents.jsonl, document-facts.jsonl and documents-2.jsonl there "
        "and changes none of them. A case that no association of its set "
        "can hold is left out, and a line that begins `left short:` says "
        "which. Prints the file's hash, the hash of its lines of draws and "
        "its counts for each set, and exits 1 when the folder holds seed 1 "
        "at full scale and the file is not the one pinned in the code. "
        "Where no hash is pinned in the code, which is while a wording that "
        "was written again waits to be read, it says so and exits 0."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            summary = write_golden(options["dir"])
        except ReplyCasesError as exc:
            raise CommandError(exc.reason) from exc
        for line in summary_lines(summary):
            self.stdout.write(line)
        if not summary.is_pinned_world:
            self.stdout.write("no hash is pinned for this seed and scale")
            return
        if not summary.has_pin:
            self.stdout.write(
                "no hash is pinned yet: the wordings and the cases of dev wait "
                "to be read"
            )
            return
        if not summary.is_pinned:
            raise CommandError(
                f"{summary.path} is not the pinned file: its hash should be "
                f"{reply_cases.OWNER_REPLY_GOLDEN_SHA256} and the hash of "
                f"its lines of draws {reply_cases.OWNER_REPLY_DRAWS_SHA256}"
            )
        self.stdout.write("the file is the pinned one")
