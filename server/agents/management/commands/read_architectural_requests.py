"""manage.py read_architectural_requests: have the architectural request
agent read a company's owners' requests that nobody has read."""

from argparse import ArgumentParser
from typing import Any
from uuid import UUID

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from agents.architectural_request import (
    NEEDS_PERSON,
    PASSED_OVER,
    READ,
    RECORDED,
    THROWN_AWAY,
    ArchitecturalModelRequest,
    ReaderReply,
    RequestDone,
    RequestReader,
    read_requests,
    requests_to_read,
)
from agents.architectural_request_model import (
    CURRENT_ARCHITECTURAL_PROMPT,
    build_request_reader,
    largest_call_micro,
    money_problem,
)
from agents.architectural_request_record import append_readings, write_document
from agents.files import agent_files
from agents.invoice import RunStopped
from agents.model import ModelError, is_live
from agents.prices import UnknownPrice, dollars_to_micro
from agents.record import RecordError
from agents.spend import SpendError, SpendGuard

# The most requests one pass calls a model for, unless --limit says
# otherwise. The worker hands this command no limit.
CALLS_A_PASS = 5

# Why the stand-in is refused here, and why the command does not start.
NO_STAND_IN = (
    "the stand-in is not taken here: it reads as a request is sent, while "
    "HA_ARCHITECTURAL_STAND_IN is on"
)
STAND_IN_IS_ON = (
    "HA_ARCHITECTURAL_STAND_IN is on: each request is read by the stand-in as "
    "it is sent; set it to 0 for the agent's runner to read"
)


class ReaderWhenAsked:
    """The real reader, opened by the first request that needs a call.

    Until then the spend guard is not locked and nothing is written: a pass
    whose requests all need no call leaves no line in the record, since the
    worker takes a run that wrote its line and called nothing for trouble,
    and rests the agent. Opening takes the lock, then the ledger, then the
    model, then asks for the money, and only then writes the line that says
    money is about to be spent. What refuses raises CommandError, before
    anything is written of the request."""

    def __init__(self, model_id: str, max_micro: int) -> None:
        self.model_id = model_id
        self.max_micro = max_micro
        self._guard: SpendGuard | None = None
        self._reader: RequestReader | None = None

    def read(self, request: ArchitecturalModelRequest) -> ReaderReply:
        if self._reader is None:
            self._reader = self._open()
        return self._reader.read(request)

    def _open(self) -> RequestReader:
        files = agent_files()
        guard = SpendGuard(files.spend, run_max_micro=self.max_micro)
        self._guard = guard
        guard.lock()
        ledger = guard.ready()
        reader = build_request_reader(self.model_id, guard)
        problem = money_problem(
            guard=guard,
            ledger=ledger,
            max_micro=self.max_micro,
            needed_micro=largest_call_micro(self.model_id),
            what="one call of the largest size",
        )
        if problem is not None:
            raise CommandError(problem)
        append_readings(
            files.architectural_request_runs_record,
            at=guard.clock().isoformat(),
            model=self.model_id,
            prompt_version=CURRENT_ARCHITECTURAL_PROMPT.version,
        )
        write_document(
            files.architectural_request_runs_record,
            files.architectural_request_runs_document,
        )
        return reader

    def close(self) -> None:
        if self._guard is not None:
            self._guard.unlock()


def read_line(done: RequestDone) -> str:
    """One request of a run, as the command prints it. It holds ids, codes
    and a day, and nothing of a text."""
    name = done.request_id
    if done.state == PASSED_OVER:
        return f"{name}: passed over: it no longer waits, or was read already"
    if done.state == THROWN_AWAY:
        return (
            f"{name}: nothing kept, since what the reply was made from moved "
            f"({done.why})"
        )
    if done.state != RECORDED:
        return f"{name}: skipped: it was read or decided meanwhile ({done.why})"
    if done.outcome == NEEDS_PERSON:
        return f"{name}: needs a person ({done.disposition})"
    if done.proposal_id is not None:
        return f"{name}: read, {done.day} proposed, proposal {done.proposal_id}"
    if done.day is not None:
        return f"{name}: read, {done.day} worked out and a day recorded already"
    return f"{name}: read, no day worked out"


def _counted(count: int, noun: str) -> str:
    return f"{count} {noun}" if count == 1 else f"{count} {noun}s"


def totals(done: list[RequestDone]) -> str:
    """The totals of a run, with those that need a person by what became of
    them."""
    handed: dict[str, int] = {}
    for one in done:
        if one.outcome == NEEDS_PERSON:
            name = str(one.disposition)
            handed[name] = handed.get(name, 0) + 1
    by = ", ".join(f"{name} {count}" for name, count in handed.items())
    read = sum(one.outcome == READ for one in done)
    proposed = sum(one.proposal_id is not None for one in done)
    thrown = sum(one.state == THROWN_AWAY for one in done)
    others = len(done) - read - sum(handed.values()) - thrown
    return (
        f"{_counted(len(done), 'request')}: {read} read, {proposed} with a day "
        f"proposed, {sum(handed.values())} need a person{f' ({by})' if by else ''}, "
        f"{thrown} with nothing kept, {others} skipped"
    )


class Command(BaseCommand):
    help = (
        "Have the architectural request agent read one company's owners' "
        "requests that wait, were sent in the last thirty days and nobody has "
        "read, oldest first, one model call each, and print one line for each "
        "request and the totals. A request that needs a person with no call is "
        "recorded with none: agents are switched off for "
        "record_architectural_decide_by_day in its association, nothing can be "
        "sent, a text holds a tag that is never sent, or the request is too "
        "large. --limit is the most requests a model is called for, "
        f"{CALLS_A_PASS} unless given. The agent proposes a day: a person "
        "approves each. A request whose call brings no reply goes to a person, "
        "and the run stops there. The model is the setting "
        "ARCHITECTURAL_AGENT_MODEL unless --model names another. `stand-in` is "
        "refused, and the command does not start while "
        "HA_ARCHITECTURAL_STAND_IN is on, when the stand-in reads as a request "
        "is sent. The command needs --max-usd, the most this one run may "
        "reserve: a call that failed keeps its reservation as spent. Before "
        "its first request to a model it takes the spend guard's lock, refuses "
        "unless one call of the largest size fits under --max-usd and under "
        "what is left of nine tenths of the limit for everything, and appends "
        "a `readings` line to "
        "docs/evals/architectural-request-agent-runs.jsonl. A live run sends "
        "the text of an owner's request and the association's documents to the "
        "model's provider. Exits 1 when the run stops before its end, as it "
        "does at the run's limit: the requests it did not reach stay unread."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--company", type=UUID, required=True)
        parser.add_argument("--limit", type=int, default=CALLS_A_PASS)
        parser.add_argument("--model", default=settings.ARCHITECTURAL_AGENT_MODEL)
        parser.add_argument("--max-usd")

    def handle(self, *args: Any, **options: Any) -> None:
        company_id: UUID = options["company"]
        model_id: str = options["model"]
        limit: int = options["limit"]
        if limit < 1:
            raise CommandError("--limit must be at least 1")
        if not is_live(model_id):
            raise CommandError(NO_STAND_IN)
        if settings.ARCHITECTURAL_STAND_IN:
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
        done: list[RequestDone] = []

        def on_read(one: RequestDone) -> None:
            done.append(one)
            self.stdout.write(read_line(one))

        reader = ReaderWhenAsked(model_id, max_micro)
        try:
            request_ids = requests_to_read(company_id)
            if not request_ids:
                self.stdout.write("no request to read")
                return
            read_requests(
                company_id,
                request_ids,
                reader,
                limit=limit,
                on_read=on_read,
                prompt=CURRENT_ARCHITECTURAL_PROMPT.version,
            )
        except UnknownPrice as exc:
            raise CommandError(f"{exc.model} cannot be called: {exc.reason}") from None
        except (RunStopped, SpendError, ModelError, RecordError) as exc:
            raise CommandError(exc.reason) from None
        finally:
            reader.close()
        self.stdout.write(totals(done))
