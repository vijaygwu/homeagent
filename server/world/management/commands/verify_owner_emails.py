"""manage.py verify_owner_emails: check the owners' emails in the database
against the owner-emails.jsonl they were loaded from."""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from world.owner_mail_load import OwnerEmailsLoadError, verify_owner_emails


class Command(BaseCommand):
    help = (
        "Check that the database holds, for the company of the world in a "
        "folder, exactly the rows of owner-emails.jsonl: every email as "
        "the system took it in, every reply with its parts, for no home, "
        "with the letter the file's parts and the sections of "
        "documents.jsonl give and with the row that says it finished its "
        "email, and the setting aside, each by the staff member its line "
        "names, and no row more; and that owner-emails-report.json names "
        "them by their ids. A line the report names as passed over is "
        "taken as it is found: the database is to hold no row for it. It "
        "is a check for a copy no person has used: a row a person made, "
        "which no line names, fails it. It prints nothing of an email's "
        "text. --expect-replay also requires that the last "
        "load_owner_emails executed no command. Exits 1 naming the first "
        "of documents.jsonl, owner-emails.jsonl, id-map.json, "
        "documents-report.json and owner-emails-report.json that is "
        "missing, or listing what differs."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)
        parser.add_argument("--expect-replay", action="store_true")

    def handle(self, *args: Any, **options: Any) -> None:
        folder: Path = options["dir"]
        try:
            counts = verify_owner_emails(folder, options["expect_replay"])
        except OwnerEmailsLoadError as exc:
            raise CommandError(exc.reason) from exc
        self.stdout.write(
            f"{folder}: {counts['email']} emails, {counts['reply']} replies and "
            f"{counts['set_aside']} set aside are in the database as written, "
            f"and {counts['passed_over']} lines were passed over"
        )
