"""manage.py build_owner_reply_repair_set: write the repair file of the
Owner reply agent beside a generated world and its documents, and check
that it is the pinned file
(docs/specs/m4-2-3-owner-reply-repair.md, "The repair file")."""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from agents import owner_reply_repair_cases as repair_cases
from agents.owner_reply_repair_cases import (
    RepairCasesError,
    RepairSummary,
    write_repair_golden,
)
from correspondence.models import UNUSABLE_PART_RULES
from world.reply_cases import KIND_NAMES


def _counted(names: tuple[str, ...] | list[str], counts: tuple[int, ...]) -> str:
    """Names with their counts, as one line."""
    return " ".join(
        f"{name} {count}" for name, count in zip(names, counts, strict=True)
    )


def summary_lines(summary: RepairSummary) -> list[str]:
    """The hash, the hash of the lines of draws and the counts, four lines
    for each set. No line of the file itself is among them."""
    lines = [
        f"{summary.path}: {summary.cases} cases",
        f"sha256 {summary.sha256}",
        f"draws sha256 {summary.draws_sha256}",
    ]
    for repair_set in repair_cases.SETS:
        name = repair_set.name
        mend, keep_out = summary.tasks[name]
        planted_mend, planted_keep_out = summary.planted[name]
        lines.append(
            f"{name}: {mend + keep_out} cases made from {repair_set.made_from}, "
            f"{mend} to mend, {planted_mend} of them planted and "
            f"{summary.of_two_asks[name]} of two asks, and {keep_out} to keep "
            f"out, {planted_keep_out} of them planted"
        )
        lines.append(f"{name} by kind: {_counted(KIND_NAMES, summary.kinds[name])}")
        lines.append(
            f"{name} to mend by rule: "
            f"{_counted(UNUSABLE_PART_RULES, summary.mend_rules[name])}"
        )
        lines.append(
            f"{name} to keep out by rule: "
            f"{_counted(UNUSABLE_PART_RULES, summary.keep_out_rules[name])}"
        )
    return lines


class Command(BaseCommand):
    help = (
        "Write owner-reply-repair-golden.jsonl into the folder of a "
        "generated world: made-up first replies to made-up emails of "
        "owners, for the repair loop of the agent that drafts replies, 128 "
        "for the test, 43 for tuning and one more set of 128. Each case is "
        "an email, its first reply as this project wrote it, with one "
        "answer that breaks one rule of the checks or one answer that "
        "should not be there, and what is right for it. Reads world.json, "
        "documents.jsonl, document-facts.jsonl and documents-2.jsonl there "
        "and changes none of them; it never reads owner-reply-golden.jsonl. "
        "Where the emails cannot be drawn in full, or a first reply is not "
        "what its case says of it, it writes nothing and exits 1. Prints "
        "the file's hash, the hash of its lines of draws and its counts "
        "for each set, and exits 1 when the folder holds seed 1 at full "
        "scale and the file is not the one pinned in the code. Where no "
        "hash is pinned in the code, which is until the cases of "
        "repair-dev have been read, it says so and exits 0. Calls no model."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            summary = write_repair_golden(options["dir"])
        except RepairCasesError as exc:
            raise CommandError(exc.reason) from exc
        for line in summary_lines(summary):
            self.stdout.write(line)
        if not summary.is_pinned_world:
            self.stdout.write("no hash is pinned for this seed and scale")
            return
        if not summary.has_pin:
            self.stdout.write(
                "no hash is pinned yet: the cases of repair-dev wait to be read"
            )
            return
        if not summary.is_pinned:
            raise CommandError(
                f"{summary.path} is not the pinned file: its hash should be "
                f"{repair_cases.OWNER_REPLY_REPAIR_GOLDEN_SHA256} and the hash "
                "of its lines of draws "
                f"{repair_cases.OWNER_REPLY_REPAIR_DRAWS_SHA256}"
            )
        self.stdout.write("the file is the pinned one")
