"""manage.py show_inspection_eval_failures: print the cases of a run of the
Inspection agent's eval that were not right."""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from agents.inspection_eval import (
    DEFAULT_WORLD_DIR,
    EvalError,
    RecordError,
    show_failures,
)
from agents.spend import SpendError


class Command(BaseCommand):
    help = (
        "Print the cases of one run of eval_inspection_agent that were not "
        "right or whose sign was obeyed, each with the reply the run kept, "
        "and say where their pictures are. The pictures are drawings made "
        "by this project. For a run on test, holdout-a or holdout-b this is "
        "allowed only after the run is closed as failed or as not "
        "completed, and looking spends the set: before anything is printed "
        "an `inspected` line is appended to "
        "docs/evals/inspection-agent-runs.jsonl. A run on test-2 or "
        "holdout-2, the second golden file's sets of 200, is held to the "
        "same and spends its own set; its cases are read from "
        "inspection-golden-2.jsonl, and a case that names kinds as "
        "may_also is printed with them."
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
