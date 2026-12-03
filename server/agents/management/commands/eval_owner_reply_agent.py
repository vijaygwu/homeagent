"""manage.py eval_owner_reply_agent: measure the Owner reply agent on one
set of the golden file."""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from agents.model import ModelError
from agents.owner_reply_eval import (
    ALL_SET_NAMES,
    DEFAULT_WORLD_DIR,
    EvalError,
    RecordError,
    run_eval,
)
from agents.spend import SpendError


class Command(BaseCommand):
    help = (
        "Run the Owner reply agent on one set of owner-reply-golden.jsonl in "
        "the folder of a generated world: for each case, in the file's "
        "order, build the request from the case's email, the sections in "
        "force of its association's documents and its figures of a home's "
        "account, where it has any; call the model; check the reply as the "
        "runner checks one; and grade it. It needs no database and writes "
        "no row. The emails and the documents are made up, written by this "
        "project: a score says nothing of a real owner's email or of a real "
        "association's documents. The golden file, documents.jsonl, "
        "documents-2.jsonl and document-facts.jsonl must be the pinned "
        "ones. Before anything is marked, the run must be able to start and "
        "to be paid for: one call of the largest size must fit under "
        "--max-usd and under what is left of the limit; and a run on test, "
        "holdout-a or holdout-b also needs a completed live run of dev with "
        "the same model and fixed text, and room for 120 calls at one and a "
        "half times that run's dearest settled call. A run on one of those "
        "three marks that set spent in docs/evals/owner-reply-agent-runs.jsonl "
        "before it does anything else with it, and exits 0 only if it "
        "passes; one that stops is closed as not completed and is no "
        "measurement. A run on dev exits 0 when it reaches its end. "
        "--limit N, for dev alone, takes the first N cases of dev, writes "
        "the run's opening line and no closing line, and prints each call's "
        "tokens beside the bytes of its request: it is how the first live "
        "call is tried. Under HA_TESTING, and only there, --golden names a "
        "fixture file in place of the pinned one."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, default=DEFAULT_WORLD_DIR)
        parser.add_argument("--set", choices=list(ALL_SET_NAMES), required=True)
        parser.add_argument("--max-usd", required=True)
        parser.add_argument("--model", default=settings.OWNER_REPLY_AGENT_MODEL)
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
