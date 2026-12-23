"""Work that starts by itself: what one step of a pass does
(docs/specs/s2-work-on-temporal.md, "The pass").

A pass takes the agents its worker runs, in the order of `AGENTS`, and its
step for an agent is one call of `call_agent`: for an agent that is not
resting, one call of that agent's own management command, which asks its
own rule for what waits and works on it. Every rule of a run stays in the
command and in its runner: what waits, what a run does with it, the locks,
the spend ledger, the records, and when a run stops. This module adds an
order, a rest after trouble and a limit for a day. It stores nothing: no
table, no row and no audit entry of its own, and what rests and what was
printed last are the worker process's own memory.

It imports nothing of Temporal. `agents/work_pass.py` holds the workflow
that calls the steps, `agents/work_temporal.py` what speaks to Temporal,
and `agents/management/commands/work.py` the command. A step returns one
code of `ENDINGS` and nothing else: a command's lines and an error's text
go to the worker's output alone.
"""

import datetime
import io
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from types import TracebackType
from typing import Any, Self
from uuid import UUID

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import close_old_connections

from agents.files import agent_files
from agents.model import STAND_IN_MODEL
from agents.spend import Ledger, SpendError, read_ledger, utc_now

# --- The table --------------------------------------------------------------------


@dataclass(frozen=True)
class AgentRow:
    """One agent a pass can call: its name, its own command, and what the
    command is handed."""

    name: str
    command: str
    # Whether the command calls a model. One that does is handed
    # `--model stand-in` with the stand-in and `--max-usd` with a real
    # model; one that does not is called the same way whatever the model
    # and the money.
    calls_model: bool
    # Whether the command is handed the worker's `--batch` as its `--limit`.
    takes_batch: bool
    # With the stand-in: the command is handed the world's folder as
    # `--dir`, and is not run without one.
    needs_folder: bool = False
    # With the stand-in: the command is not run at all.
    refuses_stand_in: bool = False
    # Of a command that calls a model: the setting that names its model,
    # and the tracked record of its runs, as `AgentFiles` names it.
    setting: str = ""
    record: str = ""


# The two agents whose real model is left out while a setting is on.
HOMEOWNER_ASSISTANT = "homeowner_assistant"
ARCHITECTURAL_REQUEST = "architectural_request"

# In the order a pass calls them. The homeowner assistant is the first,
# since a person is waiting, and the architectural request agent the second,
# since the days to decide a request run. Neither is handed a limit: its
# command holds how many questions or requests a pass calls for.
AGENTS: tuple[AgentRow, ...] = (
    AgentRow(
        HOMEOWNER_ASSISTANT,
        "answer_owner_questions",
        calls_model=True,
        takes_batch=False,
        refuses_stand_in=True,
        setting="HOMEOWNER_ASSISTANT_MODEL",
        record="homeowner_assistant_runs_record",
    ),
    AgentRow(
        ARCHITECTURAL_REQUEST,
        "read_architectural_requests",
        calls_model=True,
        takes_batch=False,
        refuses_stand_in=True,
        setting="ARCHITECTURAL_AGENT_MODEL",
        record="architectural_request_runs_record",
    ),
    AgentRow("close", "prepare_closes", calls_model=False, takes_batch=True),
    AgentRow(
        "invoice",
        "code_invoice_emails",
        calls_model=True,
        takes_batch=True,
        setting="INVOICE_AGENT_MODEL",
        record="runs_record",
    ),
    AgentRow(
        "lender",
        "draft_lender_questionnaires",
        calls_model=True,
        takes_batch=True,
        setting="LENDER_AGENT_MODEL",
        record="lender_runs_record",
    ),
    AgentRow(
        "report",
        "draft_board_reports",
        calls_model=True,
        takes_batch=True,
        setting="REPORT_AGENT_MODEL",
        record="report_runs_record",
    ),
    # No limit: the command's limit cuts its list before a photograph is
    # passed over, and can so hold a run in one place. What a call of it
    # may spend is its `--max-usd`.
    AgentRow(
        "inspection",
        "read_inspection_photographs",
        calls_model=True,
        takes_batch=False,
        needs_folder=True,
        setting="INSPECTION_AGENT_MODEL",
        record="inspection_runs_record",
    ),
    AgentRow(
        "owner_reply",
        "draft_owner_replies",
        calls_model=True,
        takes_batch=True,
        refuses_stand_in=True,
        setting="OWNER_REPLY_AGENT_MODEL",
        record="owner_reply_runs_record",
    ),
)
AGENT_NAMES: tuple[str, ...] = tuple(row.name for row in AGENTS)
_ROWS: dict[str, AgentRow] = {row.name: row for row in AGENTS}


def row_of(name: str) -> AgentRow:
    """The table's row of a name. Raises KeyError for a name it does not
    hold."""
    return _ROWS[name]


def why_not_with_the_stand_in(row: AgentRow, folder: Path | None) -> str | None:
    """Why an agent is left out with the stand-in, as the worker says it
    when it starts, or None where the agent is run."""
    if row.refuses_stand_in:
        return f"work: {row.name} is not run: its command refuses the stand-in"
    if row.needs_folder and folder is None:
        return (
            f"work: {row.name} is not run: the stand-in knows only a world's "
            "pictures, and no --dir was given"
        )
    return None


def why_not_with_a_real_model(row: AgentRow) -> str | None:
    """Why an agent is left out with a real model, as the worker says it
    when it starts, or None where the agent is run. The commands of
    the homeowner assistant and of the architectural request agent do not
    start while their stand-in answers inside the request."""
    if row.name == HOMEOWNER_ASSISTANT and settings.ASSISTANT_STAND_IN:
        return (
            f"work: {row.name} is not run: HA_ASSISTANT_STAND_IN is on, and the "
            "stand-in reads each question as it is asked"
        )
    if row.name == ARCHITECTURAL_REQUEST and settings.ARCHITECTURAL_STAND_IN:
        return (
            f"work: {row.name} is not run: HA_ARCHITECTURAL_STAND_IN is on, and "
            "the stand-in reads each request as it is sent"
        )
    return None


# --- The codes of a step ----------------------------------------------------------

RETURNED = "returned"
STOPPED = "stopped"
FAILED = "failed"
LEDGER_UNREADABLE = "ledger_unreadable"
CALL_FAILED = "call_failed"
NOTHING_CALLED = "nothing_called"
RESTING = "resting"
DAY_LIMIT = "day_limit"
NOT_RUN = "not_run"

# The five that are trouble, in the order in which the first that holds
# for one call gives the code and the line. The agent rests once.
TROUBLE: tuple[str, ...] = (
    STOPPED,
    FAILED,
    LEDGER_UNREADABLE,
    CALL_FAILED,
    NOTHING_CALLED,
)
# The nine codes a step can return.
ENDINGS: tuple[str, ...] = (RETURNED, *TROUBLE, RESTING, DAY_LIMIT, NOT_RUN)

# --- What the worker prints -------------------------------------------------------

# The most characters of a line the worker prints.
LINE_LENGTH = 300


def one_line(text: str) -> str:
    """A text as one line of at most `LINE_LENGTH` characters: every
    control character, a line feed among them, is written as a space, and
    so is every other character that is not printable, a line separator
    and a mark that turns the reading order among them; a longer line is
    cut."""
    printable = "".join(
        character if character.isprintable() else " " for character in text
    )
    return printable[:LINE_LENGTH]


def lines_of(output: str) -> list[str]:
    """A command's output as its lines: split at its line feeds, without
    the empty piece after the last."""
    lines = output.split("\n")
    if lines[-1] == "":
        lines.pop()
    return lines


def _print(line: str) -> None:
    print(line, flush=True)


# --- The day's figure -------------------------------------------------------------

MICRO_IN_A_CENT = 10_000


def dollars(micro: int) -> str:
    """Millionths of a dollar as dollars and cents, rounded down: `4.99`."""
    cents = micro // MICRO_IN_A_CENT
    return f"{cents // 100}.{cents % 100:02d}"


def day_figure(ledger: Ledger | None, day: datetime.date) -> int:
    """What the ledger counts for one day of UTC, in millionths of a
    dollar: every attempt whose reservation's time is on that day, whoever
    made it, by the ledger's own rule for what an attempt counts, a
    settled one at its cost and a failed or an open one at its whole
    reservation. Nothing where no ledger file is there."""
    if ledger is None:
        return 0
    return sum(
        attempt.counts_micro
        for attempt in ledger.attempts.values()
        if attempt.at.astimezone(datetime.UTC).date() == day
    )


class _Unreadable(Exception):
    """The spend ledger cannot be read."""


def _ledger() -> Ledger | None:
    """This checkout's spend ledger as it stands, or None where no file is
    there. Raises _Unreadable with the error's text."""
    path = agent_files().spend_ledger
    if not path.exists():
        return None
    try:
        return read_ledger(path)
    except SpendError as exc:
        raise _Unreadable(exc.reason) from None
    except OSError as exc:
        raise _Unreadable(str(exc)) from None


def _record_bytes(row: AgentRow) -> int:
    """How long an agent's tracked record is, in bytes; nothing where the
    file is not there."""
    path: Path = getattr(agent_files(), row.record)
    return path.stat().st_size if path.exists() else 0


# --- One worker's own state -------------------------------------------------------

FIRST_REST_SECONDS = 60
LONGEST_REST_SECONDS = 3_600


@dataclass
class Rest:
    """An agent's rest: how long the latest is, which the next doubles,
    and when it is over by the worker's monotonic clock."""

    seconds: int
    until: float


@dataclass
class Work:
    """What one worker process was started with, and what it remembers:
    its rests, the day of UTC at its last step, the lines each command
    printed last and the days it said a day's limit was reached. All of it
    is the process's own, in memory and nowhere else. One thread calls the
    steps of one `Work`.

    The two clocks, the function that closes the database's connections,
    the function that calls a command and the worker's output are handed
    in, for the tests."""

    company_id: UUID
    # The names of the agents this worker runs, in the table's order.
    agents: tuple[str, ...]
    batch: int = 1
    # `--model stand-in`: no model is called and nothing is reserved.
    stand_in: bool = False
    # The folder of the loaded world, handed on with the stand-in alone.
    folder: Path | None = None
    # `--max-usd-a-day`, in millionths of a dollar.
    day_limit_micro: int | None = None
    write: Callable[[str], None] = _print
    monotonic: Callable[[], float] = time.monotonic
    utc_now: Callable[[], datetime.datetime] = utc_now
    close_connections: Callable[[], None] = close_old_connections
    call: Callable[..., Any] = call_command
    rests: dict[str, Rest] = field(default_factory=dict)
    day: datetime.date | None = None
    lines_before: dict[str, list[str]] = field(default_factory=dict)
    said_day_limit: dict[str, datetime.date] = field(default_factory=dict)

    def __post_init__(self) -> None:
        """Refuse a worker that could not hold what must hold whatever
        else: a real model is called only under a limit for the day, and
        the stand-in only for an agent whose command takes it."""
        if list(self.agents) != [name for name in AGENT_NAMES if name in self.agents]:
            raise ValueError(
                "a worker's agents are names of the table, each once, in its order"
            )
        for row in (row_of(name) for name in self.agents):
            if not row.calls_model:
                continue
            if self.stand_in:
                if why_not_with_the_stand_in(row, self.folder) is not None:
                    raise ValueError(f"{row.name} is not run with the stand-in")
            elif self.day_limit_micro is None:
                raise ValueError(
                    f"{row.name} calls a real model, which a worker does only "
                    "under a limit for the day"
                )

    def say(self, text: str) -> None:
        """Print one line of the worker's own."""
        self.write(one_line(text))


def arguments_for(work: Work, row: AgentRow, max_usd: str | None) -> dict[str, Any]:
    """What an agent's command is called with: the company; the worker's
    batch as its limit, where the table hands one; with the stand-in, for
    a command that calls a model, `stand-in` as its model and, where the
    table says so, the world's folder; and with a real model the run's own
    limit, as text, and no model, so that the command uses its own
    setting, and no folder."""
    arguments: dict[str, Any] = {"company": work.company_id}
    if row.takes_batch:
        arguments["limit"] = work.batch
    if not row.calls_model:
        return arguments
    if work.stand_in:
        arguments["model"] = STAND_IN_MODEL
        if row.needs_folder:
            arguments["dir"] = work.folder
    else:
        arguments["max_usd"] = max_usd
    return arguments


def _rests(work: Work, name: str) -> None:
    """Start an agent's rest: 60 seconds after its first trouble, and
    twice the rest before after each further one, up to an hour."""
    before = work.rests.get(name)
    seconds = (
        FIRST_REST_SECONDS
        if before is None
        else min(before.seconds * 2, LONGEST_REST_SECONDS)
    )
    work.rests[name] = Rest(seconds=seconds, until=work.monotonic() + seconds)


# --- The step ---------------------------------------------------------------------


class _Ending:
    """A block in which a command is called. What the command raised goes
    no further and is kept, where it is an `Exception`: it is that
    command's ending, a database error among them, and decides nothing
    for the next step. A `KeyboardInterrupt` and a `SystemExit` pass."""

    def __init__(self) -> None:
        self.raised: Exception | None = None

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        raised: BaseException | None,
        trace: TracebackType | None,
    ) -> bool:
        if isinstance(raised, Exception):
            self.raised = raised
            return True
        return False


def call_agent(work: Work, name: str) -> str:
    """One step of a pass: call the command of one agent, unless the
    worker does not run that agent, the agent rests or the day's limit is
    reached, and return one code of `ENDINGS`.

    A name that is not among the agents this worker runs calls nothing,
    whatever handed it in. A command's ending decides nothing for the
    next step. A `KeyboardInterrupt` and a `SystemExit` are not caught
    here."""
    if name not in work.agents:
        work.say(f"work: {name}: not run by this worker")
        return NOT_RUN
    row = row_of(name)
    # Every rest, and its count, ends with the day of UTC.
    today = work.utc_now().astimezone(datetime.UTC).date()
    if work.day is not None and today != work.day:
        work.rests.clear()
    work.day = today
    # Whether the agent rests is asked before the day's figure.
    rest = work.rests.get(name)
    if rest is not None and work.monotonic() < rest.until:
        return RESTING

    live = row.calls_model and not work.stand_in
    max_usd: str | None = None
    record_before = 0
    if live:
        # Made sure of when the worker was built; asked again here, so
        # that no path calls a real model without the run's own limit.
        if work.day_limit_micro is None:
            raise RuntimeError("a real model is called only under a limit for the day")
        try:
            figure = day_figure(_ledger(), today)
        except _Unreadable as exc:
            work.say(f"work: {name}: rests: the spend ledger cannot be read: {exc}")
            _rests(work, name)
            return LEDGER_UNREADABLE
        left = work.day_limit_micro - figure
        if left < MICRO_IN_A_CENT:
            if work.said_day_limit.get(name) != today:
                work.said_day_limit[name] = today
                work.say(
                    f"work: {name}: not called: {dollars(figure)} of "
                    f"{dollars(work.day_limit_micro)} dollars reserved today"
                )
            return DAY_LIMIT
        max_usd = dollars(left)
        record_before = _record_bytes(row)

    called_at = work.utc_now()
    output = io.StringIO()
    # The connections Django would close between two requests, so that a
    # connection one command broke is not the next one's.
    work.close_connections()
    command = _Ending()
    with command:
        work.call(
            row.command,
            stdout=output,
            stderr=output,
            **arguments_for(work, row, max_usd),
        )
    # Every ending that holds for this one call.
    holds: list[tuple[str, str]] = []
    if isinstance(command.raised, CommandError):
        holds.append((STOPPED, f"stopped: {command.raised}"))
    elif command.raised is not None:
        raised = command.raised
        holds.append((FAILED, f"failed: {type(raised).__name__}: {raised}"))

    # The command's lines, only where they differ from those of its call
    # before: a worker with nothing to do prints each command's lines once.
    lines = lines_of(output.getvalue())
    if lines != work.lines_before.get(name):
        for line in lines:
            work.say(f"work: {name}: {line}")
    work.lines_before[name] = lines

    if live:
        # The ledger is read after a command that raised as well. After a
        # command, no ledger file means that no attempt was made.
        try:
            ledger = _ledger()
        except _Unreadable as exc:
            holds.append(
                (LEDGER_UNREADABLE, f"rests: the spend ledger cannot be read: {exc}")
            )
        else:
            since = (
                []
                if ledger is None
                else [
                    attempt
                    for attempt in ledger.attempts.values()
                    if attempt.at >= called_at
                ]
            )
            if any(attempt.failed or attempt.is_open for attempt in since):
                holds.append((CALL_FAILED, "rests: a call failed or did not end"))
            if not since and _record_bytes(row) > record_before:
                holds.append(
                    (NOTHING_CALLED, "rests: nothing it found could be called for")
                )

    if not holds:
        # A call that ends with no trouble ends the count.
        work.rests.pop(name, None)
        return RETURNED
    # One call is one trouble, whatever it shows: the first that holds
    # gives the code and the line, and the agent rests once.
    code, line = min(holds, key=lambda held: TROUBLE.index(held[0]))
    work.say(f"work: {name}: {line}")
    _rests(work, name)
    return code
