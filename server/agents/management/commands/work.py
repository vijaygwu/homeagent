"""manage.py work: the worker of the work that starts by itself
(docs/specs/s2-work-on-temporal.md, "The command").

A Temporal schedule starts a pass every few seconds, and this command
runs the one worker that carries a company's passes out, by calling each
agent's own command. Nothing is stored about work to do: what waits is
what each agent's rule says when its command asks it. Every agent still
proposes and no more.

A worker that runs on a schedule also follows its company's violations
that have a notice and are not closed (docs/specs/s3-a-violation-followed.md):
a Temporal workflow for each, which is handed the violation's id alone
and has the worker look at the violation once a day, by plain functions
of the product that ask its tables anew at every look. Where the
condition was recorded again after the notice's day to put it right, the
worker proposes the next notice as the Inspection agent, and a person
approves or rejects it. A worker with `--once` follows none.

Every value is taken as text and checked here, so that each refusal is a
`CommandError` with one line. A hosted copy runs no work by itself: under
HA_HTTPS=1 the command refuses before an argument is looked at, before
the database or Temporal is asked anything, and before anything of
`temporalio` is imported.
"""

import asyncio
import re
import signal
import threading
from argparse import ArgumentParser
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from importlib import import_module
from pathlib import Path
from typing import Any
from uuid import UUID

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError, InterfaceError, OperationalError, transaction
from django.db import connection as default_connection

from accounts.models import Company
from agents.lender_eval import EvalError, company_of
from agents.model import STAND_IN_MODEL, api_key_is_set
from agents.prices import dollars_to_micro
from agents.work import (
    AGENT_NAMES,
    MICRO_IN_A_CENT,
    Work,
    row_of,
    why_not_with_a_real_model,
    why_not_with_the_stand_in,
)
from tenancy.context import set_company
from world.loader import ID_MAP_FILE

HOSTED = "work: a hosted copy runs no work by itself"
NO_KEY = "work: ANTHROPIC_API_KEY is not set"
NO_AGENT_LEFT = "work: no agent is left to run"
DATABASE_AWAY = "work: the database gives no answer"

DEFAULT_INTERVAL = 15
LONGEST_INTERVAL = 3_600
DEFAULT_BATCH = 1
LARGEST_BATCH = 50
# The most seconds of `--look-every`: a day.
LONGEST_LOOK_EVERY = 86_400
# An amount of `--max-usd-a-day` as it is written: ASCII digits, at most
# seven of them, and then, where there are cents, a point and one or two
# ASCII digits. Nothing else is taken.
AN_AMOUNT = re.compile(r"[0-9]{1,7}(?:\.[0-9]{1,2})?")


def refused(argument: str, what: str) -> CommandError:
    """The refusal of an argument: one line that begins `work:`, names
    the argument and says what is wrong with it."""
    return CommandError(f"work: {argument}: {what}")


def whole_number(argument: str, text: str, largest: int) -> int:
    """A whole number from 1 to `largest`, written in digits, and in no
    more of them than `largest` has: a longer text is refused before it
    is read as a number, which Python refuses to do for a text of some
    thousands of digits."""
    if (
        len(text) <= len(str(largest))
        and text.isascii()
        and text.isdigit()
        and 1 <= int(text) <= largest
    ):
        return int(text)
    raise refused(
        argument, f"{text!r} is not a whole number from 1 to {largest:,}"
    ) from None


@dataclass(frozen=True)
class Asked:
    """What the command was asked for, once every argument is checked."""

    company_id: UUID
    # The folder of the loaded world, where `--dir` named the company.
    folder: Path | None
    # Seconds between the starts of two passes; None with `--once`.
    interval: int | None
    # The agents the worker runs, in the table's order.
    agents: tuple[str, ...]
    # One line for each agent that is left out.
    left_out: tuple[str, ...]
    batch: int
    stand_in: bool
    day_limit_micro: int | None
    # `--look-every`: the seconds between two looks at a violation the
    # worker follows, for a demonstration and for the gate; None where it
    # was not given, and a look is then made once a day.
    look_every: int | None = None

    def first_line(self) -> str:
        """The line the worker starts with."""
        model = "stand-in" if self.stand_in else "each agent's own"
        every = (
            "one pass" if self.interval is None else f"every {self.interval} seconds"
        )
        return (
            f"work: company {self.company_id}; agents {', '.join(self.agents)}; "
            f"model {model}; {every}"
        )


def company_and_folder(options: dict[str, Any]) -> tuple[UUID, Path | None]:
    """The company, by `--company` or by the `id-map.json` of the folder
    `--dir` names, which is read as the seeds read it: exactly one of the
    two."""
    company, folder = options["company"], options["dir"]
    if (company is None) == (folder is None):
        raise refused("--company", "say exactly one of --company and --dir")
    if folder is None:
        try:
            return UUID(company), None
        except ValueError:
            raise refused("--company", f"{company!r} is not a company's id") from None
    try:
        return company_of(Path(folder)).id, Path(folder)
    except EvalError as exc:
        # The line the seeds give for it.
        raise CommandError(exc.reason) from None
    except OSError as exc:
        # The file is there and cannot be read: it is a folder, or this
        # process may not open it.
        raise refused(
            "--dir",
            f"{Path(folder) / ID_MAP_FILE} cannot be read ({type(exc).__name__})",
        ) from None


def agents_named(text: str | None) -> tuple[str, ...]:
    """The agents `--agents` names, in the table's order; every agent of
    the table where it is not given."""
    if text is None:
        return AGENT_NAMES
    names = [name.strip() for name in text.split(",")]
    if not any(names):
        raise refused("--agents", "it names no agent")
    for name in names:
        if name not in AGENT_NAMES:
            raise refused(
                "--agents",
                f"{name!r} is not an agent of the table: {', '.join(AGENT_NAMES)}",
            )
        if names.count(name) > 1:
            raise refused("--agents", f"{name} is named twice")
    return tuple(name for name in AGENT_NAMES if name in names)


def day_limit(text: str) -> int:
    """`--max-usd-a-day` in millionths of a dollar: dollars above zero
    with at most two decimals. The text is checked here, before
    `dollars_to_micro` reads it, which takes whatever `Decimal` takes, an
    exponent, a sign, an underscore, white space and a digit of another
    script among it, and raises more than a `ValueError`."""
    micro = dollars_to_micro(text) if AN_AMOUNT.fullmatch(text) else 0
    if micro <= 0 or micro % MICRO_IN_A_CENT:
        raise refused(
            "--max-usd-a-day",
            f"{text!r} is not an amount in dollars above zero with at most two "
            "decimals",
        )
    return micro


def asked_for(options: dict[str, Any]) -> Asked:
    """Check every argument, and refuse with one line the first that is
    not as the command takes it. Nothing is asked of the database or of
    Temporal."""
    company_id, folder = company_and_folder(options)
    once: bool = options["once"]
    interval: int | None = None
    if once:
        if options["interval"] is not None:
            raise refused(
                "--interval", "it is not taken with --once, which makes one pass"
            )
    elif options["interval"] is None:
        interval = DEFAULT_INTERVAL
    else:
        interval = whole_number("--interval", options["interval"], LONGEST_INTERVAL)
    # Asked for by its name where it is there: a caller that hands the
    # options over as they were before the argument existed hands none.
    look_every: int | None = None
    if options.get("look_every") is not None:
        if once:
            raise refused(
                "--look-every",
                "it is not taken with --once, which follows no violation",
            )
        look_every = whole_number(
            "--look-every", options["look_every"], LONGEST_LOOK_EVERY
        )
    agents = agents_named(options["agents"])
    batch = (
        DEFAULT_BATCH
        if options["batch"] is None
        else whole_number("--batch", options["batch"], LARGEST_BATCH)
    )
    model = options["model"]
    if model is not None and model != STAND_IN_MODEL:
        raise refused(
            "--model",
            f"{model!r} is not taken: a model is named by its agent's own setting, "
            f"and only {STAND_IN_MODEL} is said here",
        )
    stand_in = model == STAND_IN_MODEL

    limit: int | None = None
    if options["max_usd_a_day"] is not None:
        limit = day_limit(options["max_usd_a_day"])
    if stand_in:
        if limit is not None:
            raise refused(
                "--max-usd-a-day",
                f"it is not taken with --model {STAND_IN_MODEL}, which calls no model",
            )
        reasons = {
            name: why_not_with_the_stand_in(row_of(name), folder) for name in agents
        }
    else:
        reasons = {name: why_not_with_a_real_model(row_of(name)) for name in agents}
    # An agent that is not run so is left out, and the worker says so once,
    # as it starts.
    left_out = [reason for reason in reasons.values() if reason is not None]
    agents = tuple(name for name in agents if reasons[name] is None)
    if not agents:
        raise CommandError(NO_AGENT_LEFT)
    if not stand_in:
        calling = [row_of(name) for name in agents if row_of(name).calls_model]
        if calling and limit is None:
            raise refused(
                "--max-usd-a-day",
                "it is needed with a real model: the most the worker's calls may "
                "reserve in a day of UTC",
            )
        for row in calling:
            if getattr(settings, row.setting) == STAND_IN_MODEL:
                raise CommandError(
                    f"work: {row.name}'s own model is the stand-in: say --model "
                    f"{STAND_IN_MODEL}"
                )
        if calling and not api_key_is_set():
            raise CommandError(NO_KEY)
    return Asked(
        company_id=company_id,
        folder=folder,
        interval=interval,
        agents=agents,
        left_out=tuple(left_out),
        batch=batch,
        stand_in=stand_in,
        day_limit_micro=limit,
        look_every=look_every,
    )


def company_is_there(company_id: UUID) -> bool:
    """Whether the company's own row is there, read inside the company's
    fence."""
    with transaction.atomic():
        set_company(company_id)
        return Company.objects.filter(pk=company_id).exists()


def read_the_company(company_id: UUID) -> bool:
    """The reading as the worker makes it, in a thread of its own: Django
    refuses a reading in the thread of a running event loop. That thread's
    connection is closed after the reading, whatever came of it, so that
    the reading leaves no session behind and the next asking opens one.
    The thread that runs the commands keeps the session of its last
    command, idle and in no transaction, until its next step closes it."""
    try:
        return company_is_there(company_id)
    finally:
        default_connection.close()


async def company_found(
    asked: Asked,
    say: Callable[[str], None],
    stop: asyncio.Event,
    wait: Callable[[float], Awaitable[Any]],
    is_there: Callable[[UUID], bool],
) -> bool:
    """Read the company's row, once, in a thread. While the database
    gives no answer, which is an error of the connection, it is asked
    again every `--interval` seconds, and the worker says so once; with
    `--once` no answer is a refusal. Any other database error, and a
    company that is not there, is a refusal. False where the worker was
    told to stop while it waited."""
    said = False
    while not stop.is_set():
        try:
            there = await asyncio.to_thread(is_there, asked.company_id)
        except (OperationalError, InterfaceError):
            if asked.interval is None:
                raise CommandError(f"{DATABASE_AWAY}: run make up") from None
            if not said:
                said = True
                say(DATABASE_AWAY)
            waiting = asyncio.ensure_future(wait(asked.interval))
            stopped = asyncio.ensure_future(stop.wait())
            await asyncio.wait({waiting, stopped}, return_when=asyncio.FIRST_COMPLETED)
            for pending in (waiting, stopped):
                pending.cancel()
            continue
        except DatabaseError as exc:
            raise CommandError(
                f"work: the database could not be read ({type(exc).__name__}): "
                "run make up"
            ) from None
        if not there:
            raise CommandError(f"work: no company {asked.company_id} in this database")
        return True
    return False


async def carry_out(
    asked: Asked,
    write: Callable[[str], None],
    stop: asyncio.Event,
    wait: Callable[[float], Awaitable[Any]] = asyncio.sleep,
    is_there: Callable[[UUID], bool] | None = None,
    **handed_in: Any,
) -> None:
    """What the command does once its arguments are checked: read the
    company's row, say what it starts with, and carry passes out until
    the sign to stop, or one pass. The sign to stop, the wait and what
    reads the company are handed in, and so is whatever a test hands the
    worker's dealings with Temporal."""
    work = Work(
        company_id=asked.company_id,
        agents=asked.agents,
        batch=asked.batch,
        stand_in=asked.stand_in,
        folder=asked.folder,
        day_limit_micro=asked.day_limit_micro,
        write=write,
    )
    reading = read_the_company if is_there is None else is_there
    if not await company_found(asked, work.say, stop, wait, reading):
        work.say("work: stopped after 0 passes")
        return
    for line in asked.left_out:
        work.say(line)
    work.say(asked.first_line())
    # Imported only here: a hosted copy, which was refused before, and the
    # app import nothing of `temporalio`.
    carrier = import_module("agents.work_temporal").Carrier
    # A worker that runs on a schedule follows its company's violations,
    # whatever agents it runs; one that makes one pass follows none
    # (docs/specs/s3-a-violation-followed.md, "The worker").
    follower = (
        None
        if asked.interval is None
        else import_module("agents.follow_temporal").Follower(
            work=work, look_every=asked.look_every
        )
    )
    await carrier(
        work=work,
        address=settings.TEMPORAL_ADDRESS,
        interval=asked.interval,
        stop=stop,
        wait=wait,
        follower=follower,
        **handed_in,
    ).run()


class Command(BaseCommand):
    help = (
        "Run the worker of the work that starts by itself for one company: "
        "a Temporal schedule starts a pass every --interval seconds, 15 "
        "unless given, and the worker carries each pass out by calling the "
        "own command of each agent it runs, in the order "
        "homeowner_assistant, architectural_request, close, invoice, lender, "
        "report, inspection, owner_reply, which asks its own rule for what waits and works on "
        "it. Nothing is carried out for an agent: every run proposes. --company names the company, or --dir "
        "the folder of a loaded world, whose id-map.json names it; exactly "
        "one. --once makes one pass and no schedule, and exits 1 where an "
        "agent met trouble. --agents names the agents to run, with commas; "
        "all unless given. --batch, 1 to 50 and 1 unless given, is the "
        "--limit of the commands that take one. --model stand-in runs "
        "every agent that calls a model with the stand-in, which calls "
        "nothing: the Inspection agent is then run only with --dir, whose "
        "pictures the stand-in knows, and the Owner reply agent, the "
        "homeowner assistant and the architectural request agent not at all. "
        "The homeowner assistant is left out with a real model too while "
        "HA_ASSISTANT_STAND_IN is on, and the architectural request agent "
        "while HA_ARCHITECTURAL_STAND_IN is, when the stand-in reads each "
        "question or request as it is sent. Without "
        "--model each command uses its own setting, calls its model and spends money: --max-usd-a-day is then needed, the most "
        "the calls made from this checkout may reserve in a day of UTC, "
        "by the spend ledger, and what is left of it is each command's own "
        "--max-usd. An agent whose command met trouble rests, a minute and "
        "then twice as long each time, up to an hour. A worker that runs "
        "on a schedule also follows its company's violations that have a "
        "notice and are not closed: it looks at each once a day, at 15:00 "
        "UTC, and where the condition was recorded again after the "
        "notice's day to put it right it proposes the next notice, as the "
        "Inspection agent, for a person to approve or reject. "
        "--look-every, 1 to 86,400 seconds, makes every wait between two "
        "looks that number and proposes at any hour, for a demonstration; "
        "it is not taken with --once. The worker reaches "
        "Temporal at the setting TEMPORAL_ADDRESS (`make work-server` "
        "starts the development stack's server). On SIGTERM and SIGINT it "
        "finishes the command in hand, ends its schedule and its pass and "
        "exits 0. A hosted copy runs no work by itself: under HA_HTTPS=1 "
        "the command refuses to start."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        # Every value is taken as text and checked by the command itself.
        parser.add_argument("--company")
        parser.add_argument("--dir")
        parser.add_argument("--once", action="store_true")
        parser.add_argument("--interval")
        parser.add_argument("--agents")
        parser.add_argument("--batch")
        parser.add_argument("--model")
        parser.add_argument("--max-usd-a-day")
        parser.add_argument("--look-every")

    def handle(self, *args: Any, **options: Any) -> None:
        # Before an argument is looked at, and before the database or
        # Temporal is asked anything. A hosted copy is told as
        # `wait_for_migrations` tells one.
        if settings.SESSION_COOKIE_SECURE:
            raise CommandError(HOSTED)
        asked = asked_for(options)
        lock = threading.Lock()

        def write(line: str) -> None:
            """One line of the worker's output, from whichever thread."""
            with lock:
                self.stdout.write(line)
                self.stdout.flush()

        asyncio.run(self._until_told_to_stop(asked, write))

    async def _until_told_to_stop(
        self, asked: Asked, write: Callable[[str], None]
    ) -> None:
        """Carry passes out, with SIGTERM and SIGINT as the sign to stop:
        the command catches both itself, in its event loop, since the
        SDK's worker installs no handler."""
        stop = asyncio.Event()
        loop = asyncio.get_running_loop()
        signals = (signal.SIGTERM, signal.SIGINT)
        for number in signals:
            loop.add_signal_handler(number, stop.set)
        try:
            await carry_out(asked, write, stop)
        finally:
            for number in signals:
                loop.remove_signal_handler(number)
