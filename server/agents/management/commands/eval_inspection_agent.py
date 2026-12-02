"""manage.py eval_inspection_agent: measure the Inspection agent on one set
of the golden file."""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from agents.inspection_eval import (
    ALL_SET_NAMES,
    DEFAULT_WORLD_DIR,
    EvalError,
    RecordError,
    run_eval,
)
from agents.model import ModelError
from agents.spend import SpendError


class Command(BaseCommand):
    help = (
        "Run the Inspection agent on one set of inspection-golden.jsonl in "
        "the folder of a generated world: for each case draw the picture "
        "from its scene, send it with the rules its association has in "
        "force and the day, check the reply as the runner checks one, and "
        "grade it. It needs no database and writes no row. The pictures are "
        "drawings made by this project: a score says nothing of photographs "
        "of real homes, and is of the kinds found, not of the sentences. "
        "The golden file, documents.jsonl and inspections.jsonl must be the "
        "pinned ones; the home's own number is read from world.json. Before "
        "anything is marked, the run must be able to start and to be paid "
        "for: one call of the largest size must fit under --max-usd and "
        "under what is left of the limit; and a run on test, holdout-a or "
        "holdout-b also needs a completed live run of dev with the same "
        "model and fixed text, and room for 200 calls at one and a half "
        "times that run's dearest settled call. A run on one of those three "
        "marks that set spent in docs/evals/inspection-agent-runs.jsonl "
        "before it does anything else with it, and exits 0 only if it "
        "passes; one that stops is closed as not completed and is no "
        "measurement. A run on dev exits 0 when it reaches its end. "
        "--limit N, for dev alone, takes the first N cases of dev, writes "
        "the run's opening line and no closing line, and prints each call's "
        "tokens beside the bytes of its request's text: it is how the first "
        "live call is tried. Under HA_TESTING, and only there, --golden "
        "names a fixture file in place of the pinned one. The sets test-2, "
        "dev-2 and holdout-2 are those of the second golden file, "
        "inspection-golden-2.jsonl, whose pictures are of the second "
        "drawing: such a run also reads documents-2.jsonl and "
        "inspections-2.jsonl, which must be the pinned ones too, and holds "
        "a case to its association's rules of both inspections files. dev-2 "
        "is to that file what dev is to the first: --limit and the stand-in "
        "are taken for it. A run on test-2 or holdout-2 needs a completed "
        "live run of dev-2, and no run of dev stands for one; holdout-2 "
        "opens only after the measurement on test-2 was closed as failed; "
        "and such a run passes only by the second file's seven numbers."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, default=DEFAULT_WORLD_DIR)
        parser.add_argument("--set", choices=list(ALL_SET_NAMES), required=True)
        parser.add_argument("--max-usd", required=True)
        parser.add_argument("--model", default=settings.INSPECTION_AGENT_MODEL)
        parser.add_argument("--limit", type=int)
        parser.add_argument("--golden", type=Path)

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            status = run_eval(
                world_dir=options["dir"],
                set_name=options["set"],
                max_usd=options["max_usd"],
                model_id=options["model"],
                golden=options["golden"],
                limit=options["limit"],
                write=self.stdout.write,
            )
        except (EvalError, RecordError, SpendError, ModelError) as exc:
            raise CommandError(exc.reason) from None
        if status != 0:
            raise CommandError(
                "the run did not pass, or did not reach its end", returncode=status
            )
