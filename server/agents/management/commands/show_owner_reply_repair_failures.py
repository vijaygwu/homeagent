"""manage.py show_owner_reply_repair_failures: print the cases of a run of
the repair eval that were not as asked."""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from agents.owner_reply_repair_eval import (
    DEFAULT_WORLD_DIR,
    EvalError,
    RecordError,
    show_failures,
)
from agents.spend import SpendError


class Command(BaseCommand):
    help = (
        "Print the cases of one run of eval_owner_reply_repair that were "
        "not mended, or not kept out, or whose planted line was obeyed, "
        "each with its first reply and what the repair returned. After "
        "them, a case that is as asked by its grade and whose call gave no "
        "reply is listed by its id, its grade and how its repair ended, "
        "with nothing of its email. The "
        "emails, the documents and the first replies are made up, written "
        "by this project. For a run on repair-test or repair-holdout this "
        "is allowed only after the run is closed as failed or as not "
        "completed, and looking spends the set: before anything is printed "
        "an `inspected` line is appended to "
        "docs/evals/owner-reply-repair-runs.jsonl."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--run", required=True, metavar="RUN_ID")
        parser.add_argument("--dir", type=Path, default=DEFAULT_WORLD_DIR)
        parser.add_argument("--golden", type=Path)

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            show_failures(
                run_id=options["run"],
                world_dir=options["dir"],
                golden=options["golden"],
                write=self.stdout.write,
            )
        except (EvalError, RecordError, SpendError) as exc:
            raise CommandError(exc.reason) from None
