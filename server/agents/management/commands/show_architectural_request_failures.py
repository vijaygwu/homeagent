"""manage.py show_architectural_request_failures: print the cases of a run of
the architectural request agent's eval that were not right."""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from agents.architectural_request_eval import (
    DEFAULT_WORLD_DIR,
    EvalError,
    RecordError,
    show_failures,
)
from agents.spend import SpendError


class Command(BaseCommand):
    help = (
        "Print the cases of one run of eval_architectural_request_agent that "
        "were not right, each with the reply the run kept. The requests and "
        "the documents are made up, written by this project. For a run on "
        "test, holdout-a or test-2 this is allowed only after the run is closed as "
        "failed or as not completed, and looking spends the set: before "
        "anything is printed an `inspected` line is appended to "
        "docs/evals/architectural-request-agent-runs.jsonl. The cases of "
        "compare-2 are never shown."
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
