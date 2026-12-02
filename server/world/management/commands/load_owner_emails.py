"""manage.py load_owner_emails: record the world's owners' emails through
the action layer."""

from argparse import ArgumentParser
from pathlib import Path
from time import monotonic
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from world.owner_mail_load import OwnerEmailsLoadError, load_owner_emails


def passed_over_lines(report: dict[str, Any]) -> list[str]:
    """One line for each line of the file the load passed over: its place
    in the file, its type, the key of its email and why. Nothing of an
    email's text is among them."""
    return [
        f"passed over: line {entry['line']}, {entry['type']}, {entry['email']}: "
        f"{entry['reason']}"
        for entry in report["passed_over"]
    ]


class Command(BaseCommand):
    help = (
        "Record every line of owner-emails.jsonl in a folder, for the "
        "company that load_world made from the world.json there and whose "
        "documents load_documents recorded: an email with "
        "receive_owner_email, as the system actor, and a reply with "
        "finalize_owner_reply and the setting aside with "
        "set_owner_email_aside, each as the staff member its line names. "
        "For a reply and the setting aside it looks at the email first: "
        "where the line's own row finished it, nothing is sent and the "
        "line is held; where a visitor's reply or setting aside finished "
        "it, or a section the reply cites is replaced, nothing is sent "
        "and the line is passed over. A call that ends duplicate, "
        "already_finished or key_reuse_mismatch is no failure: its line "
        "and every later line that names its email are passed over. Nor "
        "is a reply's call that ends replaced_source, where an amendment "
        "was recorded after the look: its line is passed over and its "
        "email stays not finished. Exits "
        "1, before any command, when a file is missing, when "
        "owner-emails.jsonl is not what the world's files give, when a "
        "line names an association, a staff member or a document that has "
        "no id, or when the database does not hold a section a reply "
        "cites. Exits 1 at the first command that ends in anything else "
        "but executed, with the rows before it recorded and no report "
        "written. Otherwise prints how many commands it issued, executed "
        "and replayed, how many calls were refused, how many lines were "
        "held and passed over, and how long that took, then one line for "
        "each line passed over, and writes owner-emails-report.json. "
        "Running it again executes nothing."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        folder: Path = options["dir"]
        started = monotonic()
        try:
            report = load_owner_emails(folder)
        except OwnerEmailsLoadError as exc:
            raise CommandError(exc.reason) from exc
        # The time is printed and not kept: the report holds what the load
        # did and nothing else.
        self.stdout.write(
            f"{folder}: {report['lines']} lines: issued "
            f"{report['commands_issued']} commands, executed "
            f"{report['commands_executed']}, replayed "
            f"{report['commands_replayed']}, refused "
            f"{report['commands_refused']}; held {report['lines_held']} lines "
            f"and passed over {len(report['passed_over'])}, in "
            f"{monotonic() - started:.3f} seconds"
        )
        for line in passed_over_lines(report):
            self.stdout.write(line)
