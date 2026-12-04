"""manage.py tune_inspection_agent: search for a candidate text for the
Inspection agent's fixed text, with DSPy's GEPA
(docs/specs/t2-a-tuning-harness.md)."""

from argparse import ArgumentParser
from importlib import import_module
from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from agents.inspection_eval import DEFAULT_WORLD_DIR, EvalError
from agents.model import ModelError
from agents.record import RecordError
from agents.spend import SpendError

# What a hosted copy is told, before an argument is looked at.
HOSTED = "tune: a hosted copy tunes nothing"
# What an image without DSPy is told, before the lock, the ledger and any
# line of the record.
NO_DSPY = "tune: DSPy is not installed here; the harness runs in the `tools` service"
# The two tools the harness's one module imports.
TOOLS = ("dspy", "gepa")
# The command's last word for a run that stopped, whose record says so
# where it could be written; and for a run that did not stop and whose
# close could not be written or printed whole, which may have put a
# candidate forward.
STOPPED = "the run stopped, and put nothing forward"
NOT_WHOLE = "the close of the run was not written whole"


class Command(BaseCommand):
    help = (
        "Search for a candidate text for the Inspection agent's fixed text, "
        "on made-up cases beside a generated world. --from names the version "
        "of the fixed text to start from, and that version's kinds say which "
        "three sets are read: a text is shown dev, scored on tune and held "
        "back from check, of inspection-tune.jsonl, or dev-2, tune-2 and "
        "check-2 of the second file. No option names a set. DSPy's optimizer "
        "GEPA proposes other texts from what the agent's own grader found "
        "wrong; each rollout sends the request the eval sends, with a text "
        "in the place of the instructions, through the project's own model "
        "class behind the spend guard, one call at a time. It calls the "
        "model and spends money: --max-usd is needed and is the most the "
        "run may reserve, and --budget is the number of rollouts, a whole "
        "number from the size of the set a text is scored on plus 6 to "
        "2,000. What comes out is a candidate text in a file under "
        "var/tune/, for a person to read: it changes no fixed text, no "
        "request and nothing the product runs. The run writes its opening "
        "and its closing line to docs/evals/tuning-runs.jsonl. A run that "
        "stops exits 1 and puts nothing forward. With --model stand-in, "
        "which reads no instructions, nothing is spent and no line is "
        "written. It runs in the tools service, the one image that holds "
        "DSPy, and a hosted copy refuses it. Under HA_TESTING, and only "
        "there, --fixture reads the files of a test as they are."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        # Every option is taken as text and held to its rule by the run,
        # so that a hosted copy is refused before one is looked at.
        parser.add_argument("--dir", default=str(DEFAULT_WORLD_DIR))
        parser.add_argument("--from", dest="start")
        parser.add_argument("--budget")
        parser.add_argument("--max-usd")
        parser.add_argument("--model", default=settings.INSPECTION_AGENT_MODEL)
        parser.add_argument("--reflection-model")
        parser.add_argument("--fixture", action="store_true")

    def handle(self, *args: Any, **options: Any) -> None:
        # Before an argument is looked at, as `manage.py work` refuses.
        if settings.SESSION_COOKIE_SECURE:
            raise CommandError(HOSTED)
        # DSPy first: before the lock, the ledger and any line of the
        # record. The module is imported here and by nothing the product
        # imports.
        try:
            import_module("tuning.gepa_run")
        except ImportError as exc:
            if str(exc.name).split(".")[0] in TOOLS:
                raise CommandError(NO_DSPY) from None
            raise
        from tuning.run import tune_inspection_agent

        try:
            ended = tune_inspection_agent(
                world_dir=Path(options["dir"]),
                version=options["start"],
                budget=options["budget"],
                max_usd=options["max_usd"],
                model_id=options["model"],
                reflection_model_id=options["reflection_model"],
                fixture=options["fixture"],
                write=self.stdout.write,
            )
        except (EvalError, RecordError, SpendError, ModelError) as exc:
            raise CommandError(exc.reason) from None
        # Status 1 is of a run that stopped, and of a run whose close was
        # not written whole: each is told what is so of it, and no more.
        if ended.stopped:
            raise CommandError(STOPPED, returncode=ended.status)
        if not ended.whole:
            raise CommandError(NOT_WHOLE, returncode=ended.status)
