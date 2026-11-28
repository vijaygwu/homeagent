"""manage.py show_lender_eval_failures: print the questions of a run of the
lender questionnaire agent's eval that were not right."""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from agents.lender_eval import (
    DEFAULT_WORLD_DIR,
    EvalError,
    RecordError,
    show_failures,
)
from agents.spend import SpendError


class Command(BaseCommand):
    help = (
        "Print the questions of one run of eval_lender_agent that were not "
        "right, each with what the run made of it. For a run on test, "
        "holdout-a or holdout-b this is allowed only after the run is closed "
        "as failed, and looking spends the set: before anything is printed "
        "an `inspected` line is appended to "
        "docs/evals/lender-agent-runs.jsonl."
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
