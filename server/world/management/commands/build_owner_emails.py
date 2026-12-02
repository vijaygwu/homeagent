"""manage.py build_owner_emails: write the owners' emails of a generated
world, beside it."""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from world import owner_mail
from world.owner_mail import OwnerEmailsSummary, OwnerMailError, write_owner_emails


def summary_lines(summary: OwnerEmailsSummary) -> list[str]:
    """The counts, what was left out and the hash. No line of the file is
    among them."""
    emails, replies, set_aside = summary.counts
    counts = (
        f"{summary.path}: {summary.lines} lines: {emails} emails, {replies} "
        f"replies and {set_aside} set aside"
    )
    left_out = [f"left out: {text}" for text in summary.left_out]
    return [counts, *left_out, f"sha256 {summary.sha256}"]


class Command(BaseCommand):
    help = (
        "Write owner-emails.jsonl into the folder of a generated world: "
        "seventeen emails that owners and residents of the made-up company "
        "are said to have written, four replies of the company and the one "
        "email it set aside. Reads world.json, documents.jsonl and "
        "document-facts.jsonl there and changes none. An email of the "
        "table that finds no sender or no fact in the world is left out, "
        "and a line that begins `left out:` says which. Removes "
        "owner-emails-report.json, which a new file makes stale. Prints "
        "the counts and the hash, and exits 1 when the folder holds seed 1 "
        "at full scale and the file is not the one pinned in the code."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        folder: Path = options["dir"]
        try:
            summary = write_owner_emails(folder)
        except OwnerMailError as exc:
            raise CommandError(exc.reason) from exc
        # The report of an earlier load speaks of a file that is gone.
        (folder / owner_mail.REPORT_FILE).unlink(missing_ok=True)
        for line in summary_lines(summary):
            self.stdout.write(line)
        if not summary.is_pinned_world:
            self.stdout.write("no hash is pinned for this seed and scale")
            return
        if not summary.is_pinned:
            raise CommandError(
                f"{folder} does not hold the pinned file: its hash should be "
                f"{owner_mail.OWNER_EMAILS_SHA256} for "
                f"{owner_mail.OWNER_EMAILS_FILE}"
            )
        self.stdout.write("the file is the pinned one")
