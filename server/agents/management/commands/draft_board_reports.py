"""manage.py draft_board_reports: draft the manager's report of the latest
closed month of each of a company's associations that has neither a packet
nor a draft, and propose that month's board packet with it."""

from argparse import ArgumentParser
from typing import Any
from uuid import UUID

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from agents.files import agent_files
from agents.invoice import RunStopped
from agents.model import ModelError, is_live
from agents.prices import UnknownPrice, dollars_to_micro
from agents.record import RecordError, append_inbox
from agents.report import draft_reports, drafted_line, months_to_draft
from agents.report_model import CURRENT_REPORT_PROMPT, build_report_model
from agents.report_record import write_report_document
from agents.spend import SpendError, SpendGuard


class Command(BaseCommand):
    help = (
        "Draft the manager's report for one company: for each association "
        "with a ledger, by name and then id, its latest closed month, when "
        "that month has no packet and no draft, one model call each, and "
        "propose that month's board packet with the report as its note. An "
        "association with no closed month, or where agents are switched off "
        "for make_board_packet, waits and is said to. --limit counts only "
        "the months that are drafted. The run stops before any call when "
        "the level of make_board_packet is auto anywhere: this agent only "
        "proposes. The model is the setting REPORT_AGENT_MODEL unless "
        "--model names another; `stand-in` calls nothing. With a real model "
        "the command takes the spend guard's lock, and before its first "
        "request appends an `inbox` line to "
        "docs/evals/report-agent-runs.jsonl. --max-usd is the most this one "
        "run may reserve with a real model: the run stops at the "
        "reservation that would pass it, and without it the run has no "
        "limit of its own. The stand-in reserves nothing. Exits 1 when the "
        "run stops before its end."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--company", type=UUID, required=True)
        parser.add_argument("--limit", type=int)
        parser.add_argument("--model", default=settings.REPORT_AGENT_MODEL)
        parser.add_argument("--max-usd")

    def handle(self, *args: Any, **options: Any) -> None:
        company_id: UUID = options["company"]
        model_id: str = options["model"]
        limit = options["limit"]
        if limit is not None and limit < 1:
            raise CommandError("--limit must be at least 1")
        # The run's own limit, before anything is looked for: an amount
        # that is none is refused whichever model was asked for.
        max_micro: int | None = None
        if options["max_usd"] is not None:
            try:
                max_micro = dollars_to_micro(options["max_usd"])
            except ValueError as exc:
                raise CommandError(f"--max-usd: {exc}") from None
            except ArithmeticError:
                # An amount that is read as a number and is too large to
                # reckon with: refused in the same words.
                raise CommandError(
                    f"--max-usd: {options['max_usd']!r} is not an amount in dollars"
                ) from None
        try:
            ready, waiting = months_to_draft(company_id, limit)
        except RunStopped as exc:
            raise CommandError(exc.reason) from None
        for candidate in waiting:
            month = "" if candidate.month is None else f" {candidate.month}"
            self.stdout.write(
                f"{candidate.association_name}{month}: not drafted: {candidate.why}"
            )
        if not ready:
            self.stdout.write("no month to draft")
            return
        guard = None
        try:
            if is_live(model_id):
                files = agent_files()
                # With no --max-usd the run has no limit of its own, as
                # before there was one.
                guard = SpendGuard(files.spend, run_max_micro=max_micro)
                # The lock, then the ledger, then the model; and only then
                # the line that says money is about to be spent.
                guard.lock()
                guard.ready()
                model = build_report_model(model_id, guard)
                append_inbox(
                    files.report_runs_record,
                    at=guard.clock().isoformat(),
                    model=model_id,
                    prompt_version=CURRENT_REPORT_PROMPT.version,
                )
                write_report_document(
                    files.report_runs_record, files.report_runs_document
                )
            else:
                model = build_report_model(model_id, None)
            done = draft_reports(
                company_id,
                [
                    (candidate.association_id, str(candidate.month))
                    for candidate in ready
                ],
                model,
                on_drafted=lambda drafted: self.stdout.write(drafted_line(drafted)),
            )
        except UnknownPrice as exc:
            raise CommandError(f"{exc.model} cannot be called: {exc.reason}") from None
        except (RunStopped, SpendError, ModelError, RecordError) as exc:
            raise CommandError(exc.reason) from None
        finally:
            if guard is not None:
                guard.unlock()
        proposed = sum(1 for drafted in done if drafted.outcome == "drafted")
        handed = sum(1 for drafted in done if drafted.outcome == "needs_person")
        left = sum(1 for drafted in done if drafted.state == "left")
        other = len(done) - proposed - handed - left
        self.stdout.write(
            f"{len(done)} months: {proposed} drafted, {handed} need a person, "
            f"{left} left with no draft, {other} passed over"
        )
