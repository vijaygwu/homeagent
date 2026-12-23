"""manage.py eval_architectural_request_agent: measure the architectural
request agent on one set of the golden file."""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from agents.architectural_request_eval import (
    ALL_SET_NAMES,
    DEFAULT_WORLD_DIR,
    SECOND_FILE_VERSIONS,
    EvalError,
    RecordError,
    prompt_for,
    run_eval,
)
from agents.model import ModelError
from agents.spend import SpendError


class Command(BaseCommand):
    help = (
        "Run the architectural request agent on one set of "
        "architectural-request-golden.jsonl in the folder of a generated "
        "world: for each case, in the file's order, build the request from "
        "the case's owner's request and the sections in force of its "
        "association's documents, with the case's own clauses in their "
        "places; call the model; check the reply as the runner checks one; "
        "and grade what stood. It needs no database and writes no row. The "
        "requests and the documents are made up, written by this project: a "
        "score says nothing of a real owner's request or of a real "
        "association's documents. The golden file, documents.jsonl, "
        "documents-2.jsonl and document-facts.jsonl must be the pinned ones, "
        "and while no hash is pinned for the golden file no run is made at "
        "all. Before anything is marked, the run must be able to start and to "
        "be paid for: one call of the largest size must fit under --max-usd "
        "and under what is left of the limit; and a run on test or holdout-a "
        "also needs a completed live run of dev with the same model, fixed "
        "text and golden file, and room for 120 calls at one and a half times "
        "that run's dearest settled call. test and holdout-a are each run "
        "once, and holdout-a opens only where the measurement on test was "
        "closed as failed and the fixed text was changed since, but for one "
        "exception, agreed on 2026-12-22 and spent. A run on one "
        "of the two marks that set spent in "
        "docs/evals/architectural-request-agent-runs.jsonl before it does "
        "anything else with it, and exits 0 only if it passes; one that stops "
        "is closed as not completed and is no measurement. A run on dev exits "
        "0 when it reaches its end. --limit N, for dev alone, takes the first "
        "N cases of dev, writes the run's opening line and no closing line, "
        "and prints each call's tokens beside the bytes of its request: it is "
        "how the first live call is tried. dev-2, test-2 and compare-2 are the "
        "sets of a second file, architectural-request-golden-2.jsonl, and are run "
        "with the version of the instructions --prompt names, which no set of the "
        "first file takes. dev-2 is to it what dev is to the first, and is never "
        "traced. test-2 is run once, with a later version than v2, and is refused "
        "until v2 has completed a live run of dev-2, and for good where v2 had 27 "
        "or more of the 30 cases right there or a call of dev-2 cost more than 7 "
        "cents. compare-2, 42 cases of test-2 again, is run once, with v2, after a "
        "run on test-2 that passed: it is held to no mark, and exits 0 when it "
        "reaches its end and says whether the later version is better. Under "
        "HA_TESTING, and only there, --golden names a fixture file in place of the "
        "pinned one."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, default=DEFAULT_WORLD_DIR)
        parser.add_argument("--set", choices=list(ALL_SET_NAMES), required=True)
        parser.add_argument("--max-usd", required=True)
        parser.add_argument("--model", default=settings.ARCHITECTURAL_AGENT_MODEL)
        parser.add_argument("--prompt", choices=list(SECOND_FILE_VERSIONS))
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
                prompt=prompt_for(options["set"], options["prompt"]),
            )
        except (EvalError, RecordError, SpendError, ModelError) as exc:
            raise CommandError(exc.reason) from None
        if status != 0:
            raise CommandError(
                "the run did not pass, or did not reach its end", returncode=status
            )
