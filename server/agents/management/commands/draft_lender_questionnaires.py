"""manage.py draft_lender_questionnaires: draft answers to a company's
lender questionnaires that have neither a draft nor an answer sheet."""

from argparse import ArgumentParser
from typing import Any
from uuid import UUID

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from agents.files import agent_files
from agents.invoice import RunStopped
from agents.lender_record import write_lender_document
from agents.model import ModelError, is_live
from agents.prices import UnknownPrice, dollars_to_micro
from agents.questionnaire import (
    Drafted,
    draft_questionnaires,
    questionnaires_to_draft,
)
from agents.questionnaire_model import (
    CURRENT_LENDER_PROMPT,
    build_questionnaire_model,
)
from agents.record import RecordError, append_inbox
from agents.spend import SpendError, SpendGuard


def drafted_line(drafted: Drafted) -> str:
    """One questionnaire of a run, as the command prints it: what became
    of it, followed by how often its reply was asked for when that was
    more than once."""
    asked = f" (asked {drafted.calls} times)" if drafted.calls > 1 else ""
    return f"{_what_became(drafted)}{asked}"


def _what_became(drafted: Drafted) -> str:
    name = drafted.questionnaire_id
    if drafted.state == "skipped":
        return f"{name}: skipped: {drafted.why}"
    if drafted.state == "waiting":
        return f"{name}: not drafted: {drafted.why}"
    if drafted.state == "left":
        return f"{name}: left with no draft ({drafted.why})"
    if drafted.state == "finalized":
        return f"{name}: nothing kept: {drafted.why}"
    if drafted.outcome == "proposed":
        set_aside = (
            f", {len(drafted.unusable)} answers set aside" if drafted.unusable else ""
        )
        return f"{name}: drafted, proposal {drafted.proposal_id}{set_aside}"
    return f"{name}: needs a person ({drafted.disposition}): {drafted.reason}"


class Command(BaseCommand):
    help = (
        "Draft answers to one company's lender questionnaires that have "
        "neither a draft nor an answer sheet, whose association has a closed "
        "month and where agents are not switched off for "
        "finalize_lender_questionnaire, oldest first, one model call each "
        "and up to three when a reply is not whole, and print one line for "
        "each, which says when a reply was asked for more than once, and the "
        "totals. --limit counts only "
        "those. The model is the setting LENDER_AGENT_MODEL unless --model "
        "names another; `stand-in` calls nothing. With a real model the "
        "command takes the spend guard's lock, and before its first request "
        "appends an `inbox` line to docs/evals/lender-agent-runs.jsonl. "
        "--max-usd is the most this one run may reserve with a real model: "
        "the run stops at the reservation that would pass it, and without "
        "it the run has no limit of its own. The stand-in reserves nothing. "
        "Exits 1 when the run stops before its end."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--company", type=UUID, required=True)
        parser.add_argument("--limit", type=int)
        parser.add_argument("--model", default=settings.LENDER_AGENT_MODEL)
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
        questionnaire_ids = questionnaires_to_draft(company_id, limit)
        if not questionnaire_ids:
            self.stdout.write("no questionnaire to draft")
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
                model = build_questionnaire_model(model_id, guard)
                append_inbox(
                    files.lender_runs_record,
                    at=guard.clock().isoformat(),
                    model=model_id,
                    prompt_version=CURRENT_LENDER_PROMPT.version,
                )
                write_lender_document(
                    files.lender_runs_record, files.lender_runs_document
                )
            else:
                model = build_questionnaire_model(model_id, None)
            done = draft_questionnaires(
                company_id,
                questionnaire_ids,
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
        proposed = sum(1 for drafted in done if drafted.outcome == "proposed")
        handed = sum(1 for drafted in done if drafted.outcome == "needs_person")
        left = sum(1 for drafted in done if drafted.state == "left")
        other = len(done) - proposed - handed - left
        self.stdout.write(
            f"{len(done)} questionnaires: {proposed} drafted, {handed} need a "
            f"person, {left} left with no draft, {other} passed over"
        )
