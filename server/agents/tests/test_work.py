"""The step of a pass (docs/specs/s2-work-on-temporal.md, "The pass"):
what `call_agent` of `agents/work.py` calls and with what, what each
ending of a command means to the worker, the rest after trouble, the
day's figure and what the worker prints.

Every test that asks for a database is rolled back. The two clocks, the
worker's output and the function that closes the database's connections
are handed in, and where a criterion is about what the worker calls and
when, a recorder stands in the place of `call_command`. Where a criterion
is about a command's own ending, the real command is called, with the
stand-in or with a real model behind a transport that answers from canned
replies. No test calls a model, and nothing here imports Temporal or
starts a server: the workflow and the worker are held by the files beside
this one.
"""

import dataclasses
import datetime
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import httpx2
import pytest
from django.conf import settings
from django.core.management import get_commands, load_command_class
from django.core.management.base import CommandError
from django.db import OperationalError

from actions.tests.world import World
from agents import inspection as inspection_runner
from agents import invoice as invoice_runner
from agents import model as model_module
from agents import spend as spend_module
from agents.files import AgentFiles
from agents.models import InvoiceCoding
from agents.spend import append_line
from agents.tests.support import (
    CannedTransport,
    Inbox,
    api_error,
    jsonl,
    message,
)
from agents.work import (
    AGENT_NAMES,
    AGENTS,
    CALL_FAILED,
    DAY_LIMIT,
    ENDINGS,
    FAILED,
    LEDGER_UNREADABLE,
    NOT_RUN,
    NOTHING_CALLED,
    RESTING,
    RETURNED,
    STOPPED,
    TROUBLE,
    Work,
    call_agent,
    day_figure,
    dollars,
    lines_of,
    one_line,
)
from conftest import executed
from inspections.tests.reading import home
from inspections.tests.support import added, png, start_round, system

Json = dict[str, Any]
MODEL = "claude-opus-5-5"
# A moment of UTC the tests start at: the worker's clock and, where a test
# says so, the spend guard's.
START = datetime.datetime(2026, 12, 3, 10, 0, tzinfo=datetime.UTC)
FIVE_DOLLARS = 5_000_000


class Clocks:
    """The worker's two clocks, moved by hand: a monotonic one, in
    seconds, and one of UTC."""

    def __init__(self) -> None:
        self.seconds = 5_000.0
        self.now = START

    def monotonic(self) -> float:
        return self.seconds

    def utc(self) -> datetime.datetime:
        return self.now

    def advance(self, seconds: float) -> None:
        """Both clocks move on by so many seconds."""
        self.seconds += seconds
        self.now += datetime.timedelta(seconds=seconds)

    def next_day(self) -> None:
        """The day of UTC becomes the next, and the monotonic clock
        stands."""
        self.now += datetime.timedelta(days=1)


class Recorded:
    """Stands in for `call_command`: keeps each call, the command and
    what it was handed, and does what the test scripted for that command,
    which gives the text the command prints, or raises."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, Json]] = []
        self.does: dict[str, Callable[[], str]] = {}

    def __call__(self, command: str, **options: Any) -> None:
        out = options.pop("stdout")
        # A command's two outputs are one buffer.
        assert options.pop("stderr") is out
        self.calls.append((command, options))
        does = self.does.get(command)
        if does is not None:
            out.write(does())

    def commands(self) -> list[str]:
        return [command for command, _ in self.calls]


@dataclasses.dataclass
class Running:
    """One worker's state as a test built it, with what it printed and
    how often it closed the database's connections."""

    work: Work
    lines: list[str]
    clocks: Clocks
    closed: list[None]

    def step(self, name: str) -> str:
        return call_agent(self.work, name)

    def said(self) -> list[str]:
        """The lines printed since this was last asked."""
        lines = list(self.lines)
        self.lines.clear()
        return lines


def worker(
    company_id: UUID,
    agents: tuple[str, ...] = AGENT_NAMES,
    *,
    call: Callable[..., Any] | None = None,
    clocks: Clocks | None = None,
    **started_with: Any,
) -> Running:
    """A worker's state for a company: its output kept, its clocks the
    test's, and its closing of connections counted and not carried out,
    since a rolled-back test's connection is the test's own."""
    lines: list[str] = []
    closed: list[None] = []
    clocks = clocks or Clocks()
    options: Json = {
        "write": lines.append,
        "monotonic": clocks.monotonic,
        "utc_now": clocks.utc,
        "close_connections": lambda: closed.append(None),
        **started_with,
    }
    if call is not None:
        options["call"] = call
    return Running(Work(company_id, agents, **options), lines, clocks, closed)


def with_the_stand_in(
    company_id: UUID, agents: tuple[str, ...] | None = None, **started_with: Any
) -> Running:
    """A worker with the stand-in and no folder: the four agents that
    are run so, unless the test names others."""
    return worker(
        company_id,
        agents or ("close", "invoice", "lender", "report"),
        stand_in=True,
        **started_with,
    )


def set_level(world: World, command: str, level: str) -> None:
    """Set a command's level for agents, for the whole company, as the
    admin."""
    executed(
        "set_autonomy_level", {"command_name": command, "level": level}, world.admin
    )


def reserved(
    files: AgentFiles, at: datetime.datetime, micro: int, attempt: str | None = None
) -> str:
    """A `reserved` line of the ledger, written as the guard writes one;
    the attempt's id."""
    attempt = attempt or uuid4().hex
    append_line(
        files.spend_ledger,
        {
            "type": "reserved",
            "attempt": attempt,
            "amount_microusd": micro,
            "at": at.isoformat(),
            "model": MODEL,
            "bytes": 1_000,
            "max_tokens": 4_000,
            "for": {"email": "made up"},
        },
    )
    return attempt


def settled(files: AgentFiles, attempt: str, at: datetime.datetime, cost: int) -> None:
    """A `settled` line for an attempt, at a cost."""
    append_line(
        files.spend_ledger,
        {
            "type": "settled",
            "attempt": attempt,
            "cost_microusd": cost,
            "input_tokens": 10,
            "output_tokens": 10,
            "cache_read_tokens": 0,
            "cache_write_tokens": 0,
            "reserved_bytes": 1_000,
            "at": at.isoformat(),
        },
    )


def failed(files: AgentFiles, attempt: str, at: datetime.datetime) -> None:
    """A `failed` line for an attempt."""
    append_line(
        files.spend_ledger,
        {"type": "failed", "attempt": attempt, "status": 529, "at": at.isoformat()},
    )


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch, marker_key: str) -> CannedTransport:
    """A transport in the place of the API, handed to the real models,
    with no wait between the attempts of one call."""
    transport = CannedTransport()
    monkeypatch.setattr(model_module, "testing_transport", transport)
    monkeypatch.setattr(invoice_runner, "wait_between_attempts", lambda seconds: None)
    monkeypatch.setattr(
        inspection_runner, "wait_between_attempts", lambda seconds: None
    )
    return transport


# --- The table ----------------------------------------------------------------------


def test_the_table_holds_the_six_agents_in_the_order_a_pass_calls_them(
    files: AgentFiles,
) -> None:
    """protects=a pass calls the six agents' own commands in the spec's
    order, each row saying what its command is handed, and a step returns
    one of nine codes, five of them trouble (criterion 1; worker rule 2);
    fails_when=a row is added, taken out, exchanged with another or names
    another command, the Inspection agent's row hands a limit, a row's
    setting is not the one its command's `--model` defaults to, a command
    that calls a model takes no `--max-usd`, the Inspection agent's takes
    no `--dir`, a row's record is not one of the tracked records the
    spend guard asks, or a code is added, taken out or moved;
    no_claim=that each command appends to the record its row names is
    shown for the Inspection agent's alone, by the test of a photograph
    that is passed over.
    """
    assert [dataclasses.astuple(row) for row in AGENTS] == [
        ("close", "prepare_closes", False, True, False, False, "", ""),
        (
            "invoice",
            "code_invoice_emails",
            True,
            True,
            False,
            False,
            "INVOICE_AGENT_MODEL",
            "runs_record",
        ),
        (
            "lender",
            "draft_lender_questionnaires",
            True,
            True,
            False,
            False,
            "LENDER_AGENT_MODEL",
            "lender_runs_record",
        ),
        (
            "report",
            "draft_board_reports",
            True,
            True,
            False,
            False,
            "REPORT_AGENT_MODEL",
            "report_runs_record",
        ),
        (
            "inspection",
            "read_inspection_photographs",
            True,
            False,
            True,
            False,
            "INSPECTION_AGENT_MODEL",
            "inspection_runs_record",
        ),
        (
            "owner_reply",
            "draft_owner_replies",
            True,
            True,
            False,
            True,
            "OWNER_REPLY_AGENT_MODEL",
            "owner_reply_runs_record",
        ),
    ]
    assert AGENT_NAMES == (
        "close",
        "invoice",
        "lender",
        "report",
        "inspection",
        "owner_reply",
    )
    assert ENDINGS == (
        "returned",
        "stopped",
        "failed",
        "ledger_unreadable",
        "call_failed",
        "nothing_called",
        "resting",
        "day_limit",
        "not_run",
    )
    assert TROUBLE == (
        "stopped",
        "failed",
        "ledger_unreadable",
        "call_failed",
        "nothing_called",
    )
    records = set()
    for row in AGENTS:
        assert get_commands()[row.command] == "agents"
        parser = load_command_class("agents", row.command).create_parser(
            "manage.py", row.command
        )
        taken = {action.dest: action for action in parser._actions}
        assert "company" in taken and "limit" in taken, row.name
        assert ("model" in taken) is row.calls_model, row.name
        assert ("max_usd" in taken) is row.calls_model, row.name
        assert ("dir" in taken) is row.needs_folder, row.name
        if row.calls_model:
            assert taken["model"].default == getattr(settings, row.setting), row.name
            records.add(getattr(files, row.record))
    assert records == set(files.spend.runs_records)


# --- What a step calls (criterion 1) ------------------------------------------------


def test_a_step_hands_its_command_what_the_table_and_the_model_say(
    files: AgentFiles, tmp_path: Path
) -> None:
    """protects=a step calls its agent's command with the company, the
    worker's batch as its limit where the table hands one, and with the
    stand-in `stand-in` as its model and, for the Inspection agent, the
    world's folder; with a real model no model, no folder, and what is
    left of the day as `--max-usd`, in dollars and cents, rounded down
    (criteria 1 and 5);
    fails_when=a command is handed another name or value, the Inspection
    agent's is handed a limit, a real model is handed the folder or a
    model's name, the close agent's is handed a model or money, the
    company is no `UUID`, the limit no `int`, the folder no `Path` or the
    amount no text, or the amount is rounded up;
    no_claim=the commands are a recorder's; that the real commands take
    these arguments is held by the table's test and by the tests that
    call them.
    """
    company = uuid4()
    folder = tmp_path / "world"
    recorded = Recorded()
    stand_in = worker(
        company,
        ("close", "invoice", "lender", "report", "inspection"),
        call=recorded,
        stand_in=True,
        folder=folder,
        batch=3,
    )
    codes = [stand_in.step(name) for name in AGENT_NAMES]
    assert codes == [RETURNED] * 5 + [NOT_RUN]
    with_model = {"company": company, "limit": 3, "model": "stand-in"}
    assert recorded.calls == [
        ("prepare_closes", {"company": company, "limit": 3}),
        ("code_invoice_emails", with_model),
        ("draft_lender_questionnaires", with_model),
        ("draft_board_reports", with_model),
        (
            "read_inspection_photographs",
            {"company": company, "model": "stand-in", "dir": folder},
        ),
    ]
    for _, handed in recorded.calls:
        assert type(handed["company"]) is UUID
        assert "limit" not in handed or type(handed["limit"]) is int
        assert "dir" not in handed or isinstance(handed["dir"], Path)

    # A real model: 1.234567 dollars were reserved earlier today, of five.
    reserved(files, START - datetime.timedelta(minutes=1), 1_234_567)
    recorded = Recorded()
    real = worker(
        company,
        call=recorded,
        folder=folder,
        batch=3,
        day_limit_micro=FIVE_DOLLARS,
    )
    assert [real.step(name) for name in AGENT_NAMES] == [RETURNED] * 6
    with_money = {"company": company, "limit": 3, "max_usd": "3.76"}
    assert recorded.calls == [
        ("prepare_closes", {"company": company, "limit": 3}),
        ("code_invoice_emails", with_money),
        ("draft_lender_questionnaires", with_money),
        ("draft_board_reports", with_money),
        ("read_inspection_photographs", {"company": company, "max_usd": "3.76"}),
        ("draft_owner_replies", with_money),
    ]
    assert all(
        type(handed["max_usd"]) is str
        for _, handed in recorded.calls
        if "max_usd" in handed
    )
    assert stand_in.said() == ["work: owner_reply: not run by this worker"]
    assert real.said() == []


def test_a_name_the_worker_does_not_run_calls_nothing() -> None:
    """protects=nothing that is handed to a step makes a worker call a
    command it was not started to call (criterion 18; worker rule 7);
    fails_when=a step for an agent of the table the worker was not
    started with, for a name the table does not hold or for an empty name
    calls a command, returns another code than `not_run`, rests anybody or
    prints anything but its one line;
    no_claim=the name is handed to the function here; that an activity
    hands on what a pass names is held by the tests with a server.
    """
    recorded = Recorded()
    running = worker(uuid4(), ("close", "invoice"), call=recorded, stand_in=True)
    for name in ("lender", "owner_reply", "prepare_closes", "", "close\n"):
        assert running.step(name) == NOT_RUN
    assert running.said() == [
        "work: lender: not run by this worker",
        "work: owner_reply: not run by this worker",
        "work: prepare_closes: not run by this worker",
        "work: : not run by this worker",
        "work: close : not run by this worker",
    ]
    assert recorded.calls == [] and running.work.rests == {}
    assert running.closed == []
    assert running.step("close") == RETURNED
    assert recorded.commands() == ["prepare_closes"]


@pytest.mark.parametrize(
    ("agents", "started_with"),
    [
        # A name the table does not hold, a name twice, another order.
        (("close", "mailbox"), {"stand_in": True}),
        (("close", "close"), {"stand_in": True}),
        (("invoice", "close"), {"stand_in": True}),
        # The stand-in knows only a world's pictures, and is refused by
        # the Owner reply agent's command.
        (("inspection",), {"stand_in": True}),
        (("owner_reply",), {"stand_in": True, "folder": Path("/a/world")}),
        # A real model is called only under a limit for the day.
        (("invoice",), {}),
        (("close", "owner_reply"), {}),
    ],
)
def test_a_worker_that_could_not_hold_its_rules_is_not_built(
    agents: tuple[str, ...], started_with: Json
) -> None:
    """protects=no worker's state exists in which a real model would be
    called without a limit for the day, or the stand-in handed to a
    command that does not take it (the fourth item for the builder;
    criteria 5 and 11);
    fails_when=a `Work` is built with a name the table does not hold, a
    name twice or the names out of the table's order, with the stand-in
    and the Inspection agent but no folder, with the stand-in and the
    Owner reply agent, or with a real model, an agent that calls one and
    no limit for the day;
    no_claim=the command's own refusals, each with its line, are held by
    the command's tests.
    """
    with pytest.raises(ValueError):
        Work(uuid4(), agents, **started_with)


def test_the_close_agent_needs_neither_a_model_nor_money() -> None:
    """protects=the close agent's command, which calls no model, is called
    whatever the model and the money;
    fails_when=a worker that runs `close` alone is refused for want of a
    limit for the day, or the command is handed a model or an amount;
    no_claim=the command is a recorder's.
    """
    recorded = Recorded()
    company = uuid4()
    running = worker(company, ("close",), call=recorded, batch=2)
    assert running.step("close") == RETURNED
    assert recorded.calls == [("prepare_closes", {"company": company, "limit": 2})]


# --- The rest, and what is printed (criterion 4) ------------------------------------


@pytest.mark.django_db
def test_a_command_that_stops_rests_its_agent_longer_each_time(world: World) -> None:
    """protects=an agent whose command stopped is left alone for a minute,
    then two, up to an hour, while the others are still called, and one
    call that ends well ends the count (criterion 4);
    fails_when=`prepare_closes` at a level of `auto` is not printed in one
    line that begins `work: close: stopped:`, its step's code is not
    `stopped`, the agent is called again before 60 seconds of the worker's
    clock have passed, then 120, each rest twice the one before up to
    3,600, a step meanwhile has another code than `resting` or prints a
    line, the invoice agent is not called in the same pass, or the rest
    after a call that ended well is longer than 60 seconds;
    no_claim=the real commands with the stand-in on the tests' company,
    which holds nothing to prepare and no email; the clocks are the
    test's.
    """
    set_level(world, "close_period", "auto")
    running = with_the_stand_in(world.company.id, ("close", "invoice"))
    assert running.step("close") == STOPPED
    (line,) = running.said()
    assert line.startswith("work: close: stopped: the level of close_period is auto")
    assert "the close agent only proposes, so nothing is prepared" in line
    # The other agent is called in the same pass.
    assert running.step("invoice") == RETURNED
    assert running.said() == ["work: invoice: no email to code"]

    for rest in (60, 120, 240, 480, 960, 1_920, 3_600, 3_600):
        running.clocks.advance(rest - 1)
        assert running.step("close") == RESTING
        assert running.step("invoice") == RETURNED
        assert running.said() == []
        running.clocks.advance(1)
        assert running.step("close") == STOPPED
        (again,) = running.said()
        assert again == line
    assert running.clocks.now.date() == START.date()

    # A call that ends well ends the count: the next trouble rests a
    # minute again.
    set_level(world, "close_period", "suggest")
    running.clocks.advance(3_600)
    assert running.step("close") == RETURNED
    assert "close" not in running.work.rests
    totals = running.said()[-1]
    assert totals.startswith("work: close: ") and "months prepared" in totals
    set_level(world, "close_period", "auto")
    assert running.step("close") == STOPPED
    running.clocks.advance(59)
    assert running.step("close") == RESTING
    running.clocks.advance(1)
    assert running.step("close") == STOPPED


def test_a_change_of_the_day_of_utc_ends_every_rest() -> None:
    """protects=an agent that rests is called again once the day of UTC
    has changed, with its count ended (criterion 4);
    fails_when=two agents that rest are not both called at the first
    steps after the day changed, though no second of the worker's
    monotonic clock passed, a rest of the day before still counts toward
    the next one's length, or a step on the same day ends a rest;
    no_claim=the commands are a recorder's, and the day is the handed-in
    clock's.
    """
    recorded = Recorded()

    def stops() -> str:
        raise CommandError("the run stopped")

    recorded.does = {"prepare_closes": stops, "code_invoice_emails": stops}
    running = with_the_stand_in(uuid4(), ("close", "invoice", "lender"), call=recorded)
    # Twice each, so that the rest that runs is the second, of 120 seconds.
    for _ in range(2):
        assert [running.step(name) for name in ("close", "invoice")] == [STOPPED] * 2
        running.clocks.advance(60)
    running.clocks.advance(-60)
    assert {name: rest.seconds for name, rest in running.work.rests.items()} == {
        "close": 120,
        "invoice": 120,
    }
    assert [running.step(name) for name in ("close", "invoice")] == [RESTING] * 2
    # A step of another agent on the same day ends no rest.
    assert running.step("lender") == RETURNED
    assert [running.step(name) for name in ("close", "invoice")] == [RESTING] * 2
    before = len(recorded.calls)

    running.clocks.next_day()
    assert running.step("close") == STOPPED
    assert running.step("invoice") == STOPPED
    assert recorded.commands()[before:] == ["prepare_closes", "code_invoice_emails"]
    # The count began again: a minute, and not four.
    assert {name: rest.seconds for name, rest in running.work.rests.items()} == {
        "close": 60,
        "invoice": 60,
    }


def test_an_exception_of_another_class_is_printed_by_its_class_and_rests() -> None:
    """protects=a command that fails with anything that is an `Exception`
    is that command's ending and no more: one line with the class and the
    text, the code `failed`, and a rest as after any trouble (criterion
    4);
    fails_when=the exception leaves the step, the line does not name the
    class, holds a line feed of the error's text, or the agent is called
    again before a minute has passed and then two;
    no_claim=the command is a recorder's.
    """
    recorded = Recorded()

    def fails() -> str:
        raise RuntimeError("the first line\nand a second")

    recorded.does = {"code_invoice_emails": fails}
    running = with_the_stand_in(uuid4(), ("close", "invoice"), call=recorded)
    assert running.step("invoice") == FAILED
    assert running.said() == [
        "work: invoice: failed: RuntimeError: the first line and a second"
    ]
    assert running.step("close") == RETURNED
    for rest in (60, 120):
        running.clocks.advance(rest - 1)
        assert running.step("invoice") == RESTING
        running.clocks.advance(1)
        assert running.step("invoice") == FAILED
    assert recorded.commands().count("code_invoice_emails") == 3


def test_a_keyboard_interrupt_and_a_system_exit_are_not_caught() -> None:
    """protects=a step takes a command's `Exception` for that command's
    ending and nothing more than that: what ends a process passes through
    it, to what called the step;
    fails_when=a `KeyboardInterrupt` or a `SystemExit` raised inside a
    command is turned into a code;
    no_claim=what the activity makes of them is held by the tests with a
    server.
    """
    for error in (KeyboardInterrupt(), SystemExit(3)):
        recorded = Recorded()

        def ends(error: BaseException = error) -> str:
            raise error

        recorded.does = {"prepare_closes": ends}
        running = with_the_stand_in(uuid4(), ("close",), call=recorded)
        with pytest.raises(type(error)):
            running.step("close")


def test_every_line_is_one_line_of_at_most_300_characters() -> None:
    """protects=nothing a command prints or raises can break the worker's
    output into lines of its own or run on without end (criterion 4);
    fails_when=a line of a command that is longer than 300 characters is
    not cut so that the printed line has 300, a control character, a
    line separator or a mark that turns the reading order is printed as
    itself and not as a space, a command's output is not split at its line
    feeds, or the text of an error is printed on more than one line or
    uncut;
    no_claim=the 300 are of the whole printed line, with `work:` and the
    agent's name.
    """
    recorded = Recorded()
    # A line separator and a mark that turns the reading order, written by
    # their numbers: neither stands in this file as itself.
    separator, turn = chr(0x2028), chr(0x202E)
    odd = f"a\tb\x1b[31mc\rd\x00e{separator}f{turn}g\x7fh"
    recorded.does = {
        "prepare_closes": lambda: f"{'x' * 400}\n{odd}\n\nlast",
    }
    running = with_the_stand_in(uuid4(), ("close", "invoice"), call=recorded)
    assert running.step("close") == RETURNED
    said = running.said()
    assert said == [
        "work: close: " + "x" * 287,
        "work: close: a b [31mc d e f g h",
        "work: close: ",
        "work: close: last",
    ]
    assert len(said[0]) == 300

    def stops() -> str:
        raise CommandError("stopped\x07 at\n" + "y" * 400)

    recorded.does = {"code_invoice_emails": stops}
    assert running.step("invoice") == STOPPED
    (line,) = running.said()
    assert line == ("work: invoice: stopped: stopped  at " + "y" * 400)[:300]
    assert len(line) == 300 and all(character.isprintable() for character in line)
    assert one_line("") == "" and one_line("plain") == "plain"
    assert lines_of("") == [] and lines_of("one") == ["one"]
    assert lines_of("one\ntwo\n") == ["one", "two"]


def test_a_commands_lines_are_printed_only_where_they_differ_from_its_call_before() -> (
    None
):
    """protects=a worker with nothing to do prints each command's lines
    once and then nothing (criterion 2's third pass);
    fails_when=a command's lines are printed again though its call before
    printed the same, are not printed when they have changed or have come
    back, or one agent's lines are held to another's;
    no_claim=the commands are a recorder's; a worker's own lines, for a
    command that stopped among them, are printed at every call.
    """
    recorded = Recorded()
    prints = {"prepare_closes": "nothing to prepare\n", "code_invoice_emails": "same\n"}
    recorded.does = {
        "prepare_closes": lambda: prints["prepare_closes"],
        "code_invoice_emails": lambda: prints["code_invoice_emails"],
    }
    running = with_the_stand_in(uuid4(), ("close", "invoice"), call=recorded)

    def a_pass() -> list[str]:
        assert [running.step(name) for name in ("close", "invoice")] == [RETURNED] * 2
        return running.said()

    assert a_pass() == ["work: close: nothing to prepare", "work: invoice: same"]
    assert a_pass() == []
    assert a_pass() == []
    prints["prepare_closes"] = "one month prepared\ntotals\n"
    assert a_pass() == ["work: close: one month prepared", "work: close: totals"]
    prints["prepare_closes"] = "nothing to prepare\n"
    prints["code_invoice_emails"] = "nothing to prepare\n"
    assert a_pass() == [
        "work: close: nothing to prepare",
        "work: invoice: nothing to prepare",
    ]
    assert a_pass() == []
    assert len(recorded.calls) == 12


# --- The database (criterion 14) ----------------------------------------------------


def test_a_database_error_inside_a_command_is_that_commands_ending() -> None:
    """protects=a database that fails one command stops no other, and a
    connection one command broke is not the next one's (criterion 14);
    fails_when=an `OperationalError` raised inside a command leaves the
    step, has another code than `failed`, keeps the next agent from being
    called, or the worker does not close the old connections once before
    each command it calls, and not for a step that calls none;
    no_claim=the error is raised by a recorder and the closing is counted,
    not carried out: that a second call after `close_old_connections`
    reads and writes was shown on the laptop at the first hand-back.
    """
    recorded = Recorded()

    def away() -> str:
        raise OperationalError("the connection is closed")

    recorded.does = {"code_invoice_emails": away}
    running = with_the_stand_in(uuid4(), call=recorded)
    codes = [running.step(name) for name in ("close", "invoice", "lender", "report")]
    assert codes == [RETURNED, FAILED, RETURNED, RETURNED]
    assert running.said() == [
        "work: invoice: failed: OperationalError: the connection is closed"
    ]
    assert len(running.closed) == len(recorded.calls) == 4
    # A step that calls nothing closes nothing.
    assert running.step("invoice") == RESTING
    assert running.step("inspection") == NOT_RUN
    assert len(running.closed) == 4


# --- Money (criterion 5) ------------------------------------------------------------


def test_the_days_figure_counts_what_the_ledger_counts_for_today(
    files: AgentFiles,
) -> None:
    """protects=the day's figure is the ledger's own count of the day of
    UTC: a settled attempt at its cost, a failed and an open one at their
    whole reservation, and nothing reserved on a day before (criterion 5);
    fails_when=a settled attempt counts at its reservation, a failed or an
    open one at nothing, an attempt reserved yesterday counts, an attempt
    is put on a day by the zone its time was written in and not by UTC,
    an opening line counts, or no ledger file is not nothing;
    no_claim=the lines are written by the test in the guard's own shape,
    and read by `read_ledger`.
    """
    assert day_figure(None, START.date()) == 0
    midnight = START.replace(hour=0, minute=0)
    yesterday = midnight - datetime.timedelta(seconds=1)
    append_line(
        files.spend_ledger,
        {
            "type": "opening",
            "already_spent_microusd": 9_000_000,
            "at": START.isoformat(),
        },
    )
    # Settled today: counts at its cost.
    settled(files, reserved(files, START, 500_000), START, 123_456)
    # Failed today, and open today: each at its whole reservation.
    failed(files, reserved(files, midnight, 200_000), midnight)
    reserved(files, START, 30_000)
    # Yesterday's, settled, failed and open: none counts.
    settled(files, reserved(files, yesterday, 700_000), START, 600_000)
    failed(files, reserved(files, yesterday, 800_000), yesterday)
    reserved(files, yesterday, 900_000)
    # Written in a zone of its own: today there, yesterday by UTC; and
    # yesterday there, today by UTC.
    west = datetime.timezone(datetime.timedelta(hours=-8))
    east = datetime.timezone(datetime.timedelta(hours=9))
    reserved(files, yesterday.astimezone(east), 1_000_000)
    reserved(files, midnight.astimezone(west), 4_000)
    ledger = spend_module.read_ledger(files.spend_ledger)
    assert day_figure(ledger, START.date()) == 123_456 + 200_000 + 30_000 + 4_000
    assert day_figure(ledger, yesterday.date()) == (
        600_000 + 800_000 + 900_000 + 1_000_000
    )
    assert day_figure(ledger, START.date() + datetime.timedelta(days=1)) == 0
    assert [dollars(micro) for micro in (0, 9_999, 10_000, 4_999_999, 5_000_000)] == [
        "0.00",
        "0.00",
        "0.01",
        "4.99",
        "5.00",
    ]


def test_with_less_than_a_cent_left_no_model_is_called_and_nobody_rests(
    files: AgentFiles,
) -> None:
    """protects=once the day's limit is reached the worker calls no
    command that calls a model, says so once for a day and an agent, rests
    nobody for it, still prepares closes, and calls the agents again when
    the day has changed (criterion 5);
    fails_when=with less than a cent left of the day a command that calls
    a model is called, the step's code is not `day_limit`, the line is
    printed twice on one day or not again on the next, an amount of it is
    not in dollars with two decimals, the agent rests, `prepare_closes` is
    not called, or with a cent left the command is not called with `0.01`;
    no_claim=the commands are a recorder's and the ledger's lines the
    test's.
    """
    recorded = Recorded()
    a_minute = datetime.timedelta(minutes=1)
    reserved(files, START - a_minute, 4_990_001)
    running = worker(
        uuid4(),
        ("close", "invoice", "owner_reply"),
        call=recorded,
        day_limit_micro=FIVE_DOLLARS,
    )
    for _ in range(3):
        codes = [running.step(name) for name in ("close", "invoice", "owner_reply")]
        assert codes == [RETURNED, DAY_LIMIT, DAY_LIMIT]
    assert running.said() == [
        "work: invoice: not called: 4.99 of 5.00 dollars reserved today",
        "work: owner_reply: not called: 4.99 of 5.00 dollars reserved today",
    ]
    assert recorded.commands() == ["prepare_closes"] * 3
    assert running.work.rests == {}

    # The next day nothing is reserved yet: both are called at once, with
    # the whole limit.
    running.clocks.next_day()
    assert running.step("invoice") == RETURNED
    assert recorded.calls[-1] == (
        "code_invoice_emails",
        {"company": running.work.company_id, "limit": 1, "max_usd": "5.00"},
    )
    # Reserved up to a cent under the limit: called with that cent. One
    # millionth more, and it is not called, and says so again for the new
    # day.
    reserved(files, running.clocks.now - a_minute, 4_990_000)
    assert running.step("invoice") == RETURNED
    assert recorded.calls[-1][1]["max_usd"] == "0.01"
    reserved(files, running.clocks.now - a_minute, 1)
    assert running.step("invoice") == DAY_LIMIT
    assert running.step("invoice") == DAY_LIMIT
    assert running.said() == [
        "work: invoice: not called: 4.99 of 5.00 dollars reserved today"
    ]
    assert running.work.rests == {}


@pytest.mark.django_db
def test_the_guard_refuses_what_would_pass_what_was_left_of_the_day(
    inbox: Inbox,
    files: AgentFiles,
    api: CannedTransport,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=no call of the worker's is reserved past what was left of
    the day when its command was called: the command's own guard refuses
    the reservation, the command stops, and its agent rests (criterion 5;
    the fourth item for the builder);
    fails_when=`code_invoice_emails`, called by a step with a real model,
    reserves an attempt that takes the day's total past the limit, the
    step's code is not `stopped` with the guard's line, the agent does not
    rest, or the email the refused call was for is coded;
    no_claim=the model is a transport that answers from canned replies,
    whose usage is made dear so that one settled call leaves no room for
    a second; the day's limit is worked out from the first call's own
    reservation, since a request's size is the runner's.
    """
    clocks = Clocks()
    monkeypatch.setattr(spend_module, "utc_now", clocks.utc)
    answer = inbox.coded().model_dump()

    def dear(request: httpx2.Request) -> httpx2.Response:
        body = json.loads(request.read())
        return message(
            answer,
            usage={
                "input_tokens": 100,
                "output_tokens": body["max_tokens"],
                "cache_read_input_tokens": 0,
                "cache_creation_input_tokens": 0,
            },
        )

    api.replies = [dear]
    emails = [inbox.take_in() for _ in range(3)]
    running = worker(
        inbox.company_id, ("invoice",), clocks=clocks, day_limit_micro=FIVE_DOLLARS
    )
    # The first email, to learn what one call reserves and costs.
    assert running.step("invoice") == RETURNED
    first = jsonl(files.spend_ledger)
    assert [line["type"] for line in first] == ["reserved", "settled"]
    one_call, cost = first[0]["amount_microusd"], first[1]["cost_microusd"]
    # Room for one call more and a quarter, and each call costs more than
    # that quarter: the third email's reservation cannot fit.
    assert cost > one_call // 4
    running.work.day_limit_micro = cost + one_call + one_call // 4
    running.work.batch = 2
    running.said()

    assert running.step("invoice") == STOPPED
    said = running.said()
    assert said[0].startswith(f"work: invoice: {emails[1]}: ")
    assert said[-1].startswith("work: invoice: stopped: an attempt that can cost ")
    assert "would take this run, at " in said[-1] and "past its limit of " in said[-1]
    assert len(said) == 2
    ledger = jsonl(files.spend_ledger)
    assert [line["type"] for line in ledger] == ["reserved", "settled"] * 2
    assert len(api.requests) == 2
    total = day_figure(spend_module.read_ledger(files.spend_ledger), START.date())
    assert total == sum(line["cost_microusd"] for line in ledger[1::2])
    assert total <= running.work.day_limit_micro
    assert InvoiceCoding.objects.filter(email_id__in=emails).count() == 2
    assert not InvoiceCoding.objects.filter(email_id=emails[2]).exists()
    # The agent rests: it is not called a minute short of a minute on.
    running.clocks.advance(59)
    assert running.step("invoice") == RESTING
    assert len(api.requests) == 2


@pytest.mark.django_db
def test_a_call_that_failed_rests_the_agent_though_its_command_returned(
    inbox: Inbox,
    files: AgentFiles,
    api: CannedTransport,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=an agent whose calls met trouble at the provider rests,
    though its command returned with the thing left for a later run
    (criterion 5);
    fails_when=`code_invoice_emails` returns after three failed attempts
    for one email and the step's code is not `call_failed`, the worker
    does not say that a call failed or did not end, or the agent is called
    again before a minute has passed;
    no_claim=the provider is a transport that answers 529 each time.
    """
    clocks = Clocks()
    monkeypatch.setattr(spend_module, "utc_now", clocks.utc)
    api.replies = [api_error(529, "overloaded_error")]
    email = inbox.take_in()
    running = worker(
        inbox.company_id, ("invoice",), clocks=clocks, day_limit_micro=FIVE_DOLLARS
    )
    assert running.step("invoice") == CALL_FAILED
    said = running.said()
    assert said[0].startswith(f"work: invoice: {email}: left uncoded")
    assert said[-1] == "work: invoice: rests: a call failed or did not end"
    assert [line["type"] for line in jsonl(files.spend_ledger)] == [
        "reserved",
        "failed",
    ] * 3
    assert not InvoiceCoding.objects.filter(email_id=email).exists()
    running.clocks.advance(59)
    assert running.step("invoice") == RESTING
    assert len(api.requests) == 3


def test_an_attempt_left_open_rests_the_agent(files: AgentFiles) -> None:
    """protects=an attempt with a reservation and no end, reserved while
    an agent's command ran, rests that agent (criterion 5);
    fails_when=a command that returns after it left an attempt open has
    another code than `call_failed`, or an attempt that was open before
    the command was called, or one that was settled during it, rests the
    agent;
    no_claim=the open attempt is a line the test's command writes to the
    ledger in the real command's place, since no runner returns after a
    call with no answer.
    """
    recorded = Recorded()
    running = worker(uuid4(), ("invoice",), call=recorded, day_limit_micro=FIVE_DOLLARS)
    # Open before the command was called: it counts toward the day, and
    # is no trouble of this call.
    reserved(files, START - datetime.timedelta(minutes=20), 100_000)

    def settles() -> str:
        settled(files, reserved(files, running.clocks.now, 50_000), START, 40_000)
        return "one coded\n"

    recorded.does = {"code_invoice_emails": settles}
    assert running.step("invoice") == RETURNED
    assert recorded.calls[-1][1]["max_usd"] == "4.90"
    assert running.said() == ["work: invoice: one coded"]
    assert running.work.rests == {}

    def leaves_open() -> str:
        reserved(files, running.clocks.now, 50_000)
        return "one more coded\n"

    recorded.does = {"code_invoice_emails": leaves_open}
    running.clocks.advance(5)
    assert running.step("invoice") == CALL_FAILED
    assert recorded.calls[-1][1]["max_usd"] == "4.86"
    assert running.said() == [
        "work: invoice: one more coded",
        "work: invoice: rests: a call failed or did not end",
    ]
    assert running.work.rests["invoice"].seconds == 60


@pytest.mark.django_db
def test_a_command_that_made_ready_and_called_nothing_rests_its_agent(
    world: World, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a thing that is passed over at every pass does not add a
    line to a tracked record at every pass: its agent rests (criterion 5);
    fails_when=`read_inspection_photographs`, called by a step with a real
    model for a photograph that is passed over, since no rule is in force,
    adds its line to the Inspection agent's record, reserves nothing, and
    the step's code is not `nothing_called`, the worker does not say so,
    or the agent is called again before a minute has passed;
    no_claim=the model is a transport that is sent nothing; the record
    and the ledger are the test's own files.
    """
    walked = start_round(world, "2025-03-12")
    photograph = added(
        system(world), walked, home(world, "0001", "616 Ashlee Grove"), png()
    )
    running = worker(
        world.company.id, ("inspection",), day_limit_micro=FIVE_DOLLARS, batch=7
    )
    assert running.step("inspection") == NOTHING_CALLED
    said = running.said()
    assert said[0].startswith(f"work: inspection: {photograph}: passed over: ")
    assert said[-1] == "work: inspection: rests: nothing it found could be called for"
    assert [line["kind"] for line in jsonl(files.inspection_runs_record)] == ["rounds"]
    assert jsonl(files.spend_ledger) == [] and api.requests == []
    running.clocks.advance(59)
    assert running.step("inspection") == RESTING
    assert len(jsonl(files.inspection_runs_record)) == 1
    running.clocks.advance(1)
    assert running.step("inspection") == NOTHING_CALLED
    assert len(jsonl(files.inspection_runs_record)) == 2
    assert running.work.rests["inspection"].seconds == 120


def test_a_ledger_that_cannot_be_read_rests_the_agent(files: AgentFiles) -> None:
    """protects=the worker calls no model while it cannot read what was
    spent, and says why (criterion 5);
    fails_when=with a ledger that does not parse a command that calls a
    model is called, the step's code is not `ledger_unreadable`, the line
    does not hold the error's text, the agent does not rest, `close` is
    not called all the same, or a ledger that a command left unreadable
    gives another code;
    no_claim=the commands are a recorder's; the ledger is damaged by the
    test, before a command and by the command it puts in the real one's
    place.
    """
    recorded = Recorded()
    files.spend_ledger.parent.mkdir(parents=True)
    files.spend_ledger.write_bytes(b"not json\n")
    running = worker(
        uuid4(), ("close", "invoice", "lender"), call=recorded, day_limit_micro=1
    )
    assert running.step("invoice") == LEDGER_UNREADABLE
    assert running.said() == [
        one_line(
            "work: invoice: rests: the spend ledger cannot be read: "
            f"{files.spend_ledger} does not parse at line 1 (Expecting value: "
            "line 1 column 1 (char 0)); repair the file by hand before any "
            "further call"
        )
    ]
    assert running.step("close") == RETURNED
    assert recorded.commands() == ["prepare_closes"]
    assert running.work.rests["invoice"].seconds == 60

    # Unreadable after a command: the same code, though the command
    # returned.
    files.spend_ledger.unlink()

    def damages() -> str:
        files.spend_ledger.write_bytes(b'{"type": "reserved"')
        return "drafted\n"

    recorded.does = {"draft_lender_questionnaires": damages}
    running.work.day_limit_micro = FIVE_DOLLARS
    assert running.step("lender") == LEDGER_UNREADABLE
    said = running.said()
    assert said[0] == "work: lender: drafted"
    assert said[1].startswith(
        "work: lender: rests: the spend ledger cannot be read: "
        f"{files.spend_ledger} does not parse at line 1"
    )
    assert len(said) == 2 and running.work.rests["lender"].seconds == 60


@pytest.mark.django_db
def test_where_two_endings_hold_the_first_gives_the_code_and_the_agent_rests_once(
    inbox: Inbox, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=one call of a command is one trouble, whatever it shows:
    the code and the line are those of the first ending that holds, and
    the agent rests once (criterion 5);
    fails_when=the invoice agent's command, with a real model and
    `record_vendor_invoice` at `auto`, adds its line to its record and
    then stops, and the step's code is `nothing_called` and not `stopped`,
    a line that begins `rests:` is printed beside the one that begins
    `stopped:`, or the rest is of two minutes and not of one;
    no_claim=the model is a transport that is sent nothing.
    """
    set_level(inbox.world, "record_vendor_invoice", "auto")
    inbox.take_in()
    running = worker(inbox.company_id, ("invoice",), day_limit_micro=FIVE_DOLLARS)
    assert running.step("invoice") == STOPPED
    (line,) = running.said()
    assert line.startswith("work: invoice: stopped: ")
    assert "record_vendor_invoice" in line and "auto" in line
    # Both endings held: the record gained its line and nothing was
    # reserved.
    assert [entry["kind"] for entry in jsonl(files.runs_record)] == ["inbox"]
    assert jsonl(files.spend_ledger) == [] and api.requests == []
    assert running.work.rests["invoice"].seconds == 60
