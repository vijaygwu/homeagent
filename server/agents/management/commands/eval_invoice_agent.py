"""manage.py eval_invoice_agent: measure the invoice agent on one set of the
golden file, or close a run that stopped."""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from agents.evalrun import (
    DEFAULT_WORLD_DIR,
    EvalError,
    RecordError,
    finalize,
    run_eval,
)
from agents.model import PROMPTS, ModelError
from agents.spend import SpendError
from world.mail import SET_NAMES


class Command(BaseCommand):
    help = (
        "Run the invoice agent on one set of invoice-golden.jsonl in the "
        "folder of a loaded world, grade every case and print the score. "
        "The file must be the pinned one. A run on test, holdout-a or "
        "holdout-b marks that set spent in docs/evals/invoice-agent-runs.jsonl "
        "before it does anything else with it, and exits 0 only if it "
        "passes; a run on dev always exits 0 when it reaches its end. "
        "--max-usd limits what the one run may reserve. --prompt names the "
        "version of the instructions to run, and left out it is the one in "
        "use. After a measurement on test that passed, holdout-a and holdout-b "
        "open only for a run agents/invoice_permission.py names. "
        "--finalize <run id> "
        "closes a run that stopped: it calls nothing, grades the cases the "
        "run did not reach as errors and prints the same report. Under "
        "HA_TESTING, and only there, --golden names a fixture file in place "
        "of the pinned one."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, default=DEFAULT_WORLD_DIR)
        parser.add_argument("--set", choices=list(SET_NAMES))
        parser.add_argument("--max-usd")
        parser.add_argument("--model", default=settings.INVOICE_AGENT_MODEL)
        parser.add_argument("--prompt", choices=list(PROMPTS))
        parser.add_argument("--golden", type=Path)
        parser.add_argument("--finalize", metavar="RUN_ID")

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            if options["finalize"] is not None:
                if options["set"] is not None or options["max_usd"] is not None:
                    raise CommandError("--finalize takes no --set and no --max-usd")
                if options["prompt"] is not None:
                    raise CommandError("--finalize takes no --prompt")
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
                    prompt_version=options["prompt"],
                )
        except (EvalError, RecordError, SpendError, ModelError) as exc:
            raise CommandError(exc.reason) from None
        if status != 0:
            raise CommandError(
                "the run did not pass, or did not reach its end", returncode=status
            )
