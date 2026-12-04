"""manage.py draft_owner_replies: have the Owner reply agent draft a reply
to a company's owners' emails that are new."""

import os
from argparse import ArgumentParser
from typing import Any
from uuid import UUID

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

# The switch is read on its module when the command runs.
from agents import owner_reply_repair
from agents.files import agent_files
from agents.invoice import RunStopped
from agents.model import ModelError, is_live
from agents.owner_reply import (
    GONE,
    LEFT,
    LEVEL_OFF,
    NEEDS_PERSON,
    NO_ASSOCIATION,
    NOTHING_TO_SEND,
    PASSED_OVER,
    PROPOSED,
    SEVERAL_ASSOCIATIONS,
    SKIPPED,
    TAG_IN_DOCUMENT,
    THROWN_AWAY,
    Drafted,
    draft_replies,
    emails_to_draft,
)
from agents.owner_reply_model import (
    CURRENT_OWNER_REPLY_PROMPT,
    build_owner_reply_model,
    largest_call_micro,
    money_problem,
)
from agents.owner_reply_record import append_replies, write_owner_reply_document
from agents.owner_reply_repair import runs_with, why_the_loop_cannot_run
from agents.prices import UnknownPrice, dollars_to_micro
from agents.record import RecordError
from agents.spend import SpendError, SpendGuard

# Why an email is passed over, in words, by the runner's own names.
PASSED_OVER_WORDS = {
    GONE: "it is finished or has a draft already",
    NO_ASSOCIATION: (
        "its sender's address is on no record of someone who owns a home today"
    ),
    SEVERAL_ASSOCIATIONS: "its sender's homes are of more than one association",
    LEVEL_OFF: "agents are switched off for finalize_owner_reply in its association",
    NOTHING_TO_SEND: (
        "its association has no section in force and no figure can be sent"
    ),
    TAG_IN_DOCUMENT: "a document of its association holds a line that is never sent",
}
# Why the stand-in is refused here.
NO_STAND_IN = (
    "the stand-in is not taken here: it knows no email of a company, so every "
    "email sent to it would come back with no part, and a draft is for good; "
    "the stand-in drafts through seed_owner_reply_drafts alone"
)


def drafted_line(drafted: Drafted) -> str:
    """One email of a run, as the command prints it: what became of it.
    It holds the email's id and nothing of its text."""
    name = drafted.email_id
    if drafted.state == PASSED_OVER:
        why = PASSED_OVER_WORDS.get(str(drafted.why), str(drafted.why))
        return f"{name}: passed over: {why}"
    if drafted.state == LEFT:
        return f"{name}: left with no draft ({drafted.why})"
    if drafted.state == THROWN_AWAY:
        why = PASSED_OVER_WORDS.get(str(drafted.why), str(drafted.why))
        return f"{name}: nothing kept, since what the reply was made from moved: {why}"
    if drafted.state == SKIPPED:
        return f"{name}: skipped: it was drafted or finished meanwhile ({drafted.why})"
    if drafted.outcome == PROPOSED:
        left_out = (
            f", {_counted(len(drafted.unusable), 'part')} left out"
            if drafted.unusable
            else ""
        )
        left_open = (
            f", {_counted(len(drafted.left_open), 'point')} left open"
            if drafted.left_open
            else ""
        )
        return (
            f"{name}: drafted, proposal {drafted.proposal_id}{left_out}{left_open}"
            f"{_asked_again(drafted)}"
        )
    return (
        f"{name}: needs a person ({drafted.disposition}): {drafted.reason}"
        f"{_asked_again(drafted)}"
    )


def _asked_again(drafted: Drafted) -> str:
    """The two counts of a draft for which an answer was asked again: how
    many were asked, and how many then passed the checks. Nothing for a
    draft with none."""
    if not drafted.repair_calls:
        return ""
    return (
        f"; asked again for {_counted(drafted.repair_calls, 'answer')}, "
        f"{drafted.repaired} then passed the checks"
    )


def _counted(count: int, noun: str) -> str:
    return f"{count} {noun}" if count == 1 else f"{count} {noun}s"


def _by(names: list[str]) -> str:
    """Names with how often each stands, in the order they were first met:
    ` (no_association 2, level_off 1)`, or nothing for none."""
    counts: dict[str, int] = {}
    for name in names:
        counts[name] = counts.get(name, 0) + 1
    if not counts:
        return ""
    return " (" + ", ".join(f"{name} {count}" for name, count in counts.items()) + ")"


def totals(done: list[Drafted]) -> str:
    """The totals of a run: by how each email ended, those that need a
    person by disposition and those passed over by reason."""
    proposed = sum(1 for drafted in done if drafted.outcome == PROPOSED)
    handed = [drafted for drafted in done if drafted.outcome == NEEDS_PERSON]
    passed = [drafted for drafted in done if drafted.state == PASSED_OVER]
    left = sum(1 for drafted in done if drafted.state == LEFT)
    thrown = sum(1 for drafted in done if drafted.state == THROWN_AWAY)
    skipped = sum(1 for drafted in done if drafted.state == SKIPPED)
    return (
        f"{_counted(len(done), 'email')}: {proposed} drafted, {len(handed)} "
        f"need a person{_by([str(drafted.disposition) for drafted in handed])}, "
        f"{len(passed)} passed over{_by([str(drafted.why) for drafted in passed])}, "
        f"{left} left with no draft, {thrown} with nothing kept, {skipped} skipped"
    )


class Command(BaseCommand):
    help = (
        "Have the Owner reply agent draft a reply to one company's owners' "
        "emails that are new, oldest first, one model call each, and print "
        "one line for each email and the totals, which say how many emails "
        "were passed over for each reason. An email takes one call and, with "
        "the repair loop on, up to three more: one for each answer the "
        "checks left out, for at most three answers of a reply. The loop is "
        "off unless CURRENT_REPAIR of agents/owner_reply_repair.py names a "
        "repair. An email is drafted only where "
        "its sender's homes are all of one association and agents are not "
        "switched off for finalize_owner_reply there: every other email is "
        "passed over, no model is called for it, nothing is written and it "
        "stays new. --limit counts the emails that were sent or recorded; "
        "one that is passed over uses none of it. The agent proposes and no "
        "more: a person finalizes each reply, as drafted or with changes. "
        "The model is the setting OWNER_REPLY_AGENT_MODEL unless --model "
        "names another. `stand-in` is refused: the stand-in knows only the "
        "world's own emails, which `seed_owner_reply_drafts` hands it. The "
        "command needs --max-usd, the most this one run may reserve: a call "
        "that failed keeps its reservation as spent. It takes the spend "
        "guard's lock, refuses to start unless one call of the largest "
        "size fits under --max-usd and under what is left of nine tenths of "
        "the limit for everything, and before its first request appends a "
        "`replies` line to docs/evals/owner-reply-agent-runs.jsonl. A live "
        "run sends an email's text and a home's six figures to the model's "
        "provider. Exits 1 when the run stops before its end, as it does at "
        "the run's limit: the emails it reached stay drafted and the rest "
        "stay new."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--company", type=UUID, required=True)
        parser.add_argument("--limit", type=int)
        parser.add_argument("--model", default=settings.OWNER_REPLY_AGENT_MODEL)
        parser.add_argument("--max-usd")

    def handle(self, *args: Any, **options: Any) -> None:
        company_id: UUID = options["company"]
        model_id: str = options["model"]
        limit = options["limit"]
        if limit is not None and limit < 1:
            raise CommandError("--limit must be at least 1")
        if not is_live(model_id):
            raise CommandError(NO_STAND_IN)
        # The run's own limit, before anything is looked for.
        if options["max_usd"] is None:
            raise CommandError(
                f"--max-usd is needed with the model {model_id}: it is the most "
                "this one run may reserve, and no call is made without it"
            )
        try:
            max_micro = dollars_to_micro(options["max_usd"])
        except ValueError as exc:
            raise CommandError(f"--max-usd: {exc}") from None
        guard = None
        try:
            email_ids = emails_to_draft(company_id)
            if not email_ids:
                self.stdout.write("no email to draft")
                return
            files = agent_files()
            guard = SpendGuard(files.spend, run_max_micro=max_micro)
            # The lock, then the ledger, then the model, then the money;
            # and only then the line that says money is about to be
            # spent.
            guard.lock()
            ledger = guard.ready()
            model = build_owner_reply_model(model_id, guard)
            problem = money_problem(
                guard=guard,
                ledger=ledger,
                max_micro=max_micro,
                needed_micro=largest_call_micro(model_id),
                what="one call of the largest size",
            )
            if problem is not None:
                raise CommandError(problem)
            # The repair the run is made with, by the switch as it stands
            # now, and whether the loop can run: asked here, before the
            # line that says money is about to be spent, so that a run
            # that is refused writes no line and no page. `draft_replies`
            # asks again, for whoever else calls it.
            repair = runs_with(owner_reply_repair.CURRENT_REPAIR, model)
            if repair is not None:
                refused = why_the_loop_cannot_run(
                    repair, CURRENT_OWNER_REPLY_PROMPT, model, os.environ
                )
                if refused is not None:
                    raise CommandError(refused)
            append_replies(
                files.owner_reply_runs_record,
                at=guard.clock().isoformat(),
                model=model_id,
                prompt_version=CURRENT_OWNER_REPLY_PROMPT.version,
                repair_version=None if repair is None else repair.version,
            )
            write_owner_reply_document(
                files.owner_reply_runs_record, files.owner_reply_runs_document
            )
            done = draft_replies(
                company_id,
                email_ids,
                model,
                limit=limit,
                on_drafted=lambda drafted: self.stdout.write(drafted_line(drafted)),
                repair=repair,
            )
        except UnknownPrice as exc:
            raise CommandError(f"{exc.model} cannot be called: {exc.reason}") from None
        except (RunStopped, SpendError, ModelError, RecordError) as exc:
            raise CommandError(exc.reason) from None
        finally:
            if guard is not None:
                guard.unlock()
        self.stdout.write(totals(done))
