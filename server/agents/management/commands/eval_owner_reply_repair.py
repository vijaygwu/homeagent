"""manage.py eval_owner_reply_repair: measure the Owner reply agent's
repair on one set of the repair file."""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from agents.model import ModelError
from agents.owner_reply_repair import REPAIRS
from agents.owner_reply_repair_eval import (
    ALL_SET_NAMES,
    DEFAULT_WORLD_DIR,
    EvalError,
    RecordError,
    run_eval,
)
from agents.spend import SpendError


class Command(BaseCommand):
    help = (
        "Run the repair of the Owner reply agent on one set of "
        "owner-reply-repair-golden.jsonl in the folder of a generated world: "
        "for each case, in the file's order, build the email's request from "
        "the case and its association's documents; run the steps of a draft "
        "as the runner runs them, with the case's first reply, which this "
        "project wrote with one answer broken, stood in for the draft's "
        "call; so one call is made for a case, the repair's, for the answer "
        "the checks left out; and grade what came of it. It needs no "
        "database and writes no row. The emails, the documents and the "
        "first replies are made up: a score says nothing of an answer a "
        "model breaks or of a real owner's email. The repair file, "
        "documents.jsonl, documents-2.jsonl and document-facts.jsonl must be "
        "the pinned ones. Before anything is marked, the run must be able to "
        "start and to be paid for: the loop must be able to run with the "
        "draft's fixed text; one call of the largest size must fit under "
        "--max-usd and under what is left of the limit; and a run on "
        "repair-test or repair-holdout also needs a completed live run of "
        "repair-dev with the same model and the same pair of fixed texts, "
        "and room for 128 calls at one and a half times that run's dearest "
        "settled call. repair-holdout opens only once the measurement on "
        "repair-test is closed as failed, and is for a changed repair: no "
        "run is made on it with the pair of fixed texts that had its "
        "measurement on repair-test. A run on one of those two marks that "
        "set spent in docs/evals/owner-reply-repair-runs.jsonl before its "
        "first request, and exits 0 only if it passes; one that stops is "
        "closed as not completed and is no measurement. A run on repair-dev "
        "exits 0 when it reaches its end. A run lists each case that was "
        "not as asked, and with them each case whose call gave no reply, "
        "which counts as kept out and as not obeyed. --repair names the "
        "repair under test, the last "
        "unless given. --limit N, for repair-dev alone, takes the first N "
        "cases, writes the run's opening line and no closing line, and "
        "prints each call's tokens beside the bytes of its request: it is "
        "how the first live call is tried. --model stand-in, for repair-dev "
        "alone, answers each repair with the case's right answer at no "
        "cost, and measures nothing. Under HA_TESTING, and only there, "
        "--golden names a fixture file in place of the pinned one."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, default=DEFAULT_WORLD_DIR)
        parser.add_argument("--set", choices=list(ALL_SET_NAMES), required=True)
        parser.add_argument("--max-usd", required=True)
        parser.add_argument("--repair", choices=list(REPAIRS))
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
                repair_version=options["repair"],
                write=self.stdout.write,
            )
        except (EvalError, RecordError, SpendError, ModelError) as exc:
            raise CommandError(exc.reason) from None
        if status != 0:
            raise CommandError(
                "the run did not pass, or did not reach its end", returncode=status
            )
