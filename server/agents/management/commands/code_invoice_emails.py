"""manage.py code_invoice_emails: code a company's emails that have no
coding yet, that no person has finished and from which no person has
recorded a bill by hand."""

from argparse import ArgumentParser
from collections.abc import Callable
from typing import Any
from uuid import UUID

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from actions.draw import drawn
from agents import handling
from agents.files import agent_files
from agents.invoice import Coded, RunStopped, code_emails, uncoded_email_ids
from agents.model import CURRENT_PROMPT, ModelError, build_model, is_live
from agents.prices import UnknownPrice, dollars_to_micro
from agents.record import RecordError, append_inbox, write_document
from agents.spend import SpendError, SpendGuard


def coded_line(coded: Coded) -> str:
    """One email of a run, as the command prints it."""
    if coded.state == "skipped":
        return f"{coded.email_id}: already coded"
    if coded.state == "left":
        return f"{coded.email_id}: left uncoded ({coded.failure})"
    if coded.outcome == "proposed":
        return f"{coded.email_id}: proposed, proposal {coded.proposal_id}"
    return f"{coded.email_id}: needs a person ({coded.disposition}): {coded.reason}"


class Command(BaseCommand):
    help = (
        "Code one company's emails that have no coding, that no person has "
        "finished and from which no person has recorded a bill by hand, "
        "oldest first, one "
        "model call each, and print one line per email and the totals. The "
        "model is the setting INVOICE_AGENT_MODEL unless --model names "
        "another; `stand-in` calls nothing. With a real model the command "
        "takes the spend guard's lock, and before its first request appends "
        "an `inbox` line to docs/evals/invoice-agent-runs.jsonl. --max-usd "
        "is the most this one run may reserve with a real model: the run "
        "stops at the reservation that would pass it, and without it the "
        "run has no limit of its own. The stand-in reserves nothing. Exits "
        "1 when the run stops before its end."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--company", type=UUID, required=True)
        parser.add_argument("--limit", type=int)
        parser.add_argument("--model", default=settings.INVOICE_AGENT_MODEL)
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
        email_ids = uncoded_email_ids(company_id, limit)
        if not email_ids:
            self.stdout.write("no email to code")
            return
        guard = None
        # Which proposals are picked for a blind check. The stand-in's are not:
        # it is no agent to be judged.
        draw: Callable[[UUID], bool] | None = None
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
                model = build_model(model_id, guard)

                def draw(email_id: UUID) -> bool:
                    return drawn(company_id, handling.agent_key(email_id))

                append_inbox(
                    files.runs_record,
                    at=guard.clock().isoformat(),
                    model=model_id,
                    prompt_version=CURRENT_PROMPT.version,
                )
                write_document(files.runs_record, files.runs_document)
            else:
                model = build_model(model_id, None)
            done = code_emails(
                company_id,
                email_ids,
                model,
                on_coded=lambda coded: self.stdout.write(coded_line(coded)),
                draw=draw,
            )
        except UnknownPrice as exc:
            raise CommandError(f"{exc.model} cannot be called: {exc.reason}") from None
        except (RunStopped, SpendError, ModelError, RecordError) as exc:
            raise CommandError(exc.reason) from None
        finally:
            if guard is not None:
                guard.unlock()
        proposed = sum(1 for coded in done if coded.outcome == "proposed")
        handed = sum(1 for coded in done if coded.outcome == "needs_person")
        left = sum(1 for coded in done if coded.state == "left")
        skipped = sum(1 for coded in done if coded.state == "skipped")
        self.stdout.write(
            f"{len(done)} emails: {proposed} proposed, {handed} need a person, "
            f"{left} left uncoded, {skipped} already coded"
        )
