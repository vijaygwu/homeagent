"""manage.py load_inspections: record the world's inspections through the
action layer."""

from argparse import ArgumentParser
from pathlib import Path
from time import monotonic
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from world.inspections_load import COMMANDS, InspectionsLoadError, load_inspections


def passed_over_lines(report: dict[str, Any]) -> list[str]:
    """One line for each line of the second file the load passed over:
    its place in the file, its type and its key, and either the code its
    call was refused with or the line it rests on, which was passed over
    with that code. Nothing was sent for a line that rests on another."""
    lines = []
    for entry in report["passed_over"]:
        told = f"passed over: line {entry['line']}, {entry['type']} {entry['key']}: "
        if entry["rests_on"] is None:
            command, _ = COMMANDS[entry["type"]]
            lines.append(f"{told}{command} was refused ({entry['refusal']})")
        else:
            lines.append(
                f"{told}not sent, since {entry['rests_on']} was passed over "
                f"({entry['refusal']})"
            )
    return lines


class Command(BaseCommand):
    help = (
        "Record every line of inspections.jsonl in a folder with "
        "record_inspection_rule, start_inspection_round, "
        "add_inspection_photograph, record_inspection_finding, "
        "make_violation_notice or close_violation, as the system actor, "
        "for the company that load_world made from the world.json there "
        "and whose documents load_documents recorded. A photograph's "
        "picture is drawn when its command is carried out, and not for a "
        "replay. Exits 1, before any command, when a file is missing, "
        "when inspections.jsonl is not what the world's files give, or "
        "when a line names an association, a home or a document that has "
        "no id. Exits 1 at the first command that ends in anything but "
        "executed, with the rows before it recorded and no report written. "
        "Otherwise prints how many commands it issued, executed and "
        "replayed, and how long that took, and writes "
        "inspections-report.json. Running it again executes nothing. "
        "--file inspections-2.jsonl records the world's second file of "
        "inspections in the same way, once it is held to what the world's "
        "files give, and writes inspections-2-report.json; it takes no "
        "other name. A rule line's document is then found in "
        "documents-report.json or in documents-2-report.json. With it, and "
        "only then, a round whose day a visitor's round holds is passed "
        "over with its photographs, where its call ends round_exists or "
        "duplicate, and so is a rule line whose document "
        "documents-2-report.json names as passed over: each such line is "
        "named in the report and printed, nothing that rests on one is "
        "sent, and the command exits 0."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)
        parser.add_argument("--file")

    def handle(self, *args: Any, **options: Any) -> None:
        folder: Path = options["dir"]
        file: str | None = options["file"]
        started = monotonic()
        try:
            report = load_inspections(folder, file=file)
        except InspectionsLoadError as exc:
            raise CommandError(exc.reason) from exc
        # The time is printed and not kept: the report holds what the spec
        # gives it and nothing else.
        if file is not None:
            # The second file: its counts hold the calls that were refused
            # and the lines passed over, and each such line is printed.
            self.stdout.write(
                f"{folder}: {file}: issued {report['commands_issued']} commands, "
                f"executed {report['commands_executed']}, replayed "
                f"{report['commands_replayed']}, refused "
                f"{report['commands_refused']}; passed over "
                f"{report['lines_passed_over']} lines, in "
                f"{monotonic() - started:.3f} seconds"
            )
            for line in passed_over_lines(report):
                self.stdout.write(line)
            return
        self.stdout.write(
            f"{folder}: issued {report['commands_issued']} commands, executed "
            f"{report['commands_executed']}, replayed {report['commands_replayed']}, "
            f"in {monotonic() - started:.3f} seconds"
        )
