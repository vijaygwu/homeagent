"""manage.py answer_owner_questions: have the homeowner assistant answer a
company's owners' questions that are new."""

from argparse import ArgumentParser
from typing import Any
from uuid import UUID

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from agents.files import agent_files
from agents.homeowner_assistant import (
    NEEDS_PERSON,
    PASSED_OVER,
    PROPOSED,
    RECORDED,
    THROWN_AWAY,
    Answered,
    answer_questions,
    questions_to_answer,
    settle_questions,
)
from agents.homeowner_assistant_model import (
    CURRENT_HOMEOWNER_PROMPT,
    build_homeowner_model,
    largest_call_micro,
    money_problem,
)
from agents.homeowner_assistant_record import (
    append_replies,
    write_homeowner_assistant_document,
)
from agents.invoice import RunStopped
from agents.model import ModelError, is_live
from agents.prices import UnknownPrice, dollars_to_micro
from agents.record import RecordError
from agents.spend import SpendError, SpendGuard

# The most questions one pass calls a model for, unless --limit says
# otherwise. The worker hands this command no limit.
CALLS_A_PASS = 5

# Why the stand-in is refused here, and why the command does not start.
NO_STAND_IN = (
    "the stand-in is not taken here: it answers inside the request that stores "
    "a question, while HA_ASSISTANT_STAND_IN is on"
)
STAND_IN_IS_ON = (
    "HA_ASSISTANT_STAND_IN is on: each question is read by the stand-in as it "
    "is asked, and its owner is told that the staff have it; set it to 0 for "
    "the assistant's runner to answer"
)


def answered_line(answered: Answered) -> str:
    """One question of a run, as the command prints it. It holds ids and
    codes and nothing of a text."""
    name = answered.question_id
    if answered.state == PASSED_OVER:
        return f"{name}: passed over: it was read or finished already"
    if answered.state == THROWN_AWAY:
        return (
            f"{name}: nothing kept, since what the reply was made from moved "
            f"({answered.why})"
        )
    if answered.state != RECORDED:
        return f"{name}: skipped: it was read or finished meanwhile ({answered.why})"
    left = []
    if answered.left_out:
        left.append(f"{_counted(len(answered.left_out), 'pick')} left out")
    if answered.codes:
        left.append(f"left to a person: {', '.join(answered.codes)}")
    more = "".join(f"; {part}" for part in left)
    if answered.outcome == NEEDS_PERSON:
        return f"{name}: needs a person ({answered.disposition}){more}"
    if answered.outcome == PROPOSED:
        return f"{name}: proposed, proposal {answered.proposal_id}{more}"
    return f"{name}: answered, answer {answered.answer_id}{more}"


def _counted(count: int, noun: str) -> str:
    return f"{count} {noun}" if count == 1 else f"{count} {noun}s"


def totals(done: list[Answered]) -> str:
    """The totals of a run, with those that need a person by what became of
    them."""
    handed: dict[str, int] = {}
    for answered in done:
        if answered.outcome == NEEDS_PERSON:
            name = str(answered.disposition)
            handed[name] = handed.get(name, 0) + 1
    by = ", ".join(f"{name} {count}" for name, count in handed.items())
    given = sum(
        answered.state == RECORDED and answered.outcome != NEEDS_PERSON
        for answered in done
    )
    thrown = sum(answered.state == THROWN_AWAY for answered in done)
    others = len(done) - given - sum(handed.values()) - thrown
    return (
        f"{_counted(len(done), 'question')}: {given} with an answer, "
        f"{sum(handed.values())} need a person{f' ({by})' if by else ''}, "
        f"{thrown} with nothing kept, {others} skipped"
    )


class Command(BaseCommand):
    help = (
        "Have the homeowner assistant answer one company's owners' questions "
        "that are new, oldest first, one model call each, and print one line "
        "for each question and the totals. A question that needs a person "
        "with no call is recorded first, before anything is locked or "
        "written in a record: agents are switched off for "
        "post_assistant_answer in its association, its asker no longer owns "
        "the home, nothing can be sent, a text holds a tag that is never "
        "sent, or the request is too large. --limit is the most questions a "
        f"model is called for, {CALLS_A_PASS} unless given. The assistant "
        "proposes: a person approves each answer. A question whose call "
        "brings no reply goes to a person, and the run stops there. The "
        "model is the setting HOMEOWNER_ASSISTANT_MODEL unless --model names "
        "another. `stand-in` is refused, and the command does not start while "
        "HA_ASSISTANT_STAND_IN is on, when the stand-in answers inside the "
        "request. The command needs --max-usd, the most this one run may "
        "reserve: a call that failed keeps its reservation as spent. It takes "
        "the spend guard's lock, refuses to start unless one call of the "
        "largest size fits under --max-usd and under what is left of nine "
        "tenths of the limit for everything, and before its first request "
        "appends a `replies` line to "
        "docs/evals/homeowner-assistant-runs.jsonl. A live run sends a "
        "question's text and a home's six figures to the model's provider. "
        "Exits 1 when the run stops before its end, as it does at the run's "
        "limit: the questions it did not reach stay new."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--company", type=UUID, required=True)
        parser.add_argument("--limit", type=int, default=CALLS_A_PASS)
        parser.add_argument("--model", default=settings.HOMEOWNER_ASSISTANT_MODEL)
        parser.add_argument("--max-usd")

    def handle(self, *args: Any, **options: Any) -> None:
        company_id: UUID = options["company"]
        model_id: str = options["model"]
        limit: int = options["limit"]
        if limit < 1:
            raise CommandError("--limit must be at least 1")
        if not is_live(model_id):
            raise CommandError(NO_STAND_IN)
        if settings.ASSISTANT_STAND_IN:
            raise CommandError(STAND_IN_IS_ON)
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
        done: list[Answered] = []

        def on_answered(answered: Answered) -> None:
            done.append(answered)
            self.stdout.write(answered_line(answered))

        guard = None
        try:
            question_ids = questions_to_answer(company_id)
            if not question_ids:
                self.stdout.write("no question to answer")
                return
            # Those that need no call, before the lock and the record's
            # line: the worker takes a run that wrote its line and called
            # nothing for trouble, and rests the agent.
            to_call = settle_questions(
                company_id, question_ids, model_id, on_answered=on_answered
            )
            if to_call:
                files = agent_files()
                guard = SpendGuard(files.spend, run_max_micro=max_micro)
                # The lock, then the ledger, then the model, then the money;
                # and only then the line that says money is about to be
                # spent.
                guard.lock()
                ledger = guard.ready()
                model = build_homeowner_model(model_id, guard)
                problem = money_problem(
                    guard=guard,
                    ledger=ledger,
                    max_micro=max_micro,
                    needed_micro=largest_call_micro(model_id),
                    what="one call of the largest size",
                )
                if problem is not None:
                    raise CommandError(problem)
                append_replies(
                    files.homeowner_assistant_runs_record,
                    at=guard.clock().isoformat(),
                    model=model_id,
                    prompt_version=CURRENT_HOMEOWNER_PROMPT.version,
                )
                write_homeowner_assistant_document(
                    files.homeowner_assistant_runs_record,
                    files.homeowner_assistant_runs_document,
                )
                answer_questions(
                    company_id, to_call, model, limit=limit, on_answered=on_answered
                )
        except UnknownPrice as exc:
            raise CommandError(f"{exc.model} cannot be called: {exc.reason}") from None
        except (RunStopped, SpendError, ModelError, RecordError) as exc:
            raise CommandError(exc.reason) from None
        finally:
            if guard is not None:
                guard.unlock()
        self.stdout.write(totals(done))
