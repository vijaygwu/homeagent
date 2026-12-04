"""manage.py tune_check_inspection_agent: ask the starting text and the
candidate of one tuning run on the set that was held back
(docs/specs/t2-a-tuning-harness.md)."""

from argparse import ArgumentParser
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
# The command's last word for a check that stopped; and for a check that
# asked every case and whose close could not be written or printed whole.
STOPPED = "the check stopped"
NOT_WHOLE = "the close of the check was not written whole"


class Command(BaseCommand):
    help = (
        "Ask the starting text and the candidate of one tuning run of the "
        "Inspection agent, each once, for every case of the run's held-back "
        "set, check or check-2, which no run scores a text on, and print "
        "each text's counts by the grader's five classes. --run is the "
        "run's id. The model is the run's own, by its opening line, and no "
        "option names one, nor a set. It refuses a run that put no candidate "
        "forward, a candidate.txt that is not the one the run put forward, "
        "and a starting version or a tune file that has changed since. It "
        "calls the model and spends money, under an id of the check's own: "
        "--max-usd is needed and is the most the check may reserve. It "
        "writes its lines to docs/evals/tuning-runs.jsonl and changes "
        "nothing else. Each text is asked once for each case, so a "
        "difference of a few cases may be chance. A check that stops exits "
        "1, and a check can be made again. It imports nothing of DSPy, and a "
        "hosted copy refuses it. Under HA_TESTING, and only there, --fixture "
        "reads the files of a test as they are."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        # Every option is taken as text and held to its rule by the check,
        # so that a hosted copy is refused before one is looked at.
        parser.add_argument("--dir", default=str(DEFAULT_WORLD_DIR))
        parser.add_argument("--run")
        parser.add_argument("--max-usd")
        parser.add_argument("--fixture", action="store_true")

    def handle(self, *args: Any, **options: Any) -> None:
        # Before an argument is looked at, as `manage.py work` refuses.
        if settings.SESSION_COOKIE_SECURE:
            raise CommandError(HOSTED)
        from tuning.run import check_candidate

        try:
            ended = check_candidate(
                world_dir=Path(options["dir"]),
                run_id=options["run"],
                max_usd=options["max_usd"],
                fixture=options["fixture"],
                write=self.stdout.write,
            )
        except (EvalError, RecordError, SpendError, ModelError) as exc:
            raise CommandError(exc.reason) from None
        # Status 1 is of a check that stopped, and of one whose close was
        # not written whole: each is told what is so of it, and no more.
        if ended.stopped:
            raise CommandError(STOPPED, returncode=ended.status)
        if not ended.whole:
            raise CommandError(NOT_WHOLE, returncode=ended.status)
