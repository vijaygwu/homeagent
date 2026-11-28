"""manage.py eval_report_agent: measure the board report agent on one set
of the golden file, or close a run that stopped."""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from agents.model import ModelError
from agents.report_eval import (
    DEFAULT_WORLD_DIR,
    EvalError,
    RecordError,
    finalize,
    run_eval,
)
from agents.spend import SpendError
from world.reports import SET_NAMES


class Command(BaseCommand):
    help = (
        "Run the board report agent on one set of report-golden.jsonl in the "
        "folder of a loaded world whose books `make prepare-report-eval` has "
        "prepared: for each pair of an association and a closed month, build "
        "the plan from the books, have the model write its statements, check "
        "them and grade the pair. It writes nothing to the database. The "
        "file must be the pinned one. Before anything is marked, the run "
        "must be able to start and to be paid for: every pair's month must be "
        "closed with a budget and its plan must name what the file expects; "
        "one call of the largest size must fit under --max-usd and under "
        "what is left of the limit; and a run on test, holdout-a or "
        "holdout-b also needs a completed live run of dev with the same "
        "model and fixed text. A run on one of those three marks that set "
        "spent in docs/evals/report-agent-runs.jsonl before it does anything "
        "else with it, and exits 0 only if it passes; a run on dev always "
        "exits 0 when it reaches its end. --finalize <run id> closes a run "
        "that stopped: it calls nothing, grades the pairs the run did not "
        "reach as errors and prints the same report. Under HA_TESTING, and "
        "only there, --golden names a fixture file in place of the pinned "
        "one."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, default=DEFAULT_WORLD_DIR)
        parser.add_argument("--set", choices=list(SET_NAMES))
        parser.add_argument("--max-usd")
        parser.add_argument("--model", default=settings.REPORT_AGENT_MODEL)
        parser.add_argument("--golden", type=Path)
        parser.add_argument("--finalize", metavar="RUN_ID")

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            if options["finalize"] is not None:
                if options["set"] is not None or options["max_usd"] is not None:
                    raise CommandError("--finalize takes no --set and no --max-usd")
                status = finalize(
                    run_id=options["finalize"],
                    world_dir=options["dir"],
                    golden=options["golden"],
                    write=self.stdout.write,
                )
            else:
                if options["set"] is None or options["max_usd"] is None:
                    raise CommandError("a run needs --set and --max-usd")
                status = run_eval(
                    world_dir=options["dir"],
                    set_name=options["set"],
                    max_usd=options["max_usd"],
                    model_id=options["model"],
                    golden=options["golden"],
                    write=self.stdout.write,
                )
        except (EvalError, RecordError, SpendError, ModelError) as exc:
            raise CommandError(exc.reason) from None
        if status != 0:
            raise CommandError(
                "the run did not pass, or did not reach its end", returncode=status
            )
