"""The worker with the agents' real commands, on a Temporal server of the
tests' own (docs/specs/s2-work-on-temporal.md, criteria 2 and 3, and the
command once from end to end): what a pass leaves, what the passes after
it leave and print, and a thing that arrives between two passes.

These tests commit. Each uses `django_db_blocker.unblock()` and no
django_db mark, makes a company of its own, and leaves its rows behind,
as the tests of agents/tests/test_work_real_commit.py do, from which the
companies and what is read of them are taken. This file holds no test
that is rolled back. No test here asserts that a thread is still blocked,
so none is marked to run alone: each runs in its worker's own copy of the
database, on a company no other test is given.

The step is the real one, `call_agent`, which calls each agent's own
command with the stand-in, in the worker's one thread. A pass is a
workflow the test starts on the worker's own task queue, as the schedule
would, and whose result it waits for. The worker's own schedule starts
none meanwhile: its interval here is a hundred years, where the command
takes an hour at most. A schedule's times stand at whole multiples of its
interval from the epoch, so with an hour the schedule is next due at the
top of the hour, and a test that ran across one would be handed a pass in
its middle; with a hundred years it is next due on the first day of 2070.

The server is started once for this file, from the CLI's binary that
`server/Dockerfile` copies into the image, on ports the SDK chooses. No
test reaches the development stack's `temporal` service or the network.
Each test is a plain function that runs one coroutine with `asyncio.run`.
Django refuses the database in the thread of a running event loop, so
what a test reads or writes between two passes it does in a thread of its
own. No test sleeps, but to wait on its own server for a state it names,
with a limit.
"""

import asyncio
import contextlib
import signal
from collections.abc import AsyncIterator, Callable, Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from django.db import connection, connections
from temporalio.client import Client

from actions.models import Proposal
from agents.management.commands import work as command
from agents.models import InvoiceCoding
from agents.tests.support import manage
from agents.tests.test_work_real_commit import (
    FEBRUARY,
    FIVE,
    JANUARY,
    ONE_RUN_OF_EACH,
    FiveThings,
    _a_new_email,
    _a_quiet_company,
    _audited,
    _audited_since,
    _committed,
    _each_handled_once,
    _every_table,
    _five_things,
    _name_of,
    _quiet_lines,
    _rows_more,
)
from agents.tests.work_support import LIMIT, a_server, until
from agents.work import RETURNED, Work
from agents.work_pass import ACTIVITY_TIMEOUT, PASS_TIMEOUT, WORKFLOW
from agents.work_temporal import Carrier
from world.generator import dump_line

# What a pass of the five agents returns where no step met trouble.
ALL_RETURNED = [[name, RETURNED] for name in FIVE]
# The worker's interval in these tests, in seconds: a hundred years of
# 365.25 days, which is the time from the epoch to the first day of 2070.
FAR_APART = 3_155_760_000
NO_CLOSING = (
    "work: inspection: 0 violations not closed: 0 closings proposed, 0 passed over"
)


@pytest.fixture(scope="module")
def server() -> Iterator[str]:
    """A Temporal server for this file's tests, started once from the
    image's own binary, with no download: its address."""
    yield from a_server()


async def _in_a_thread[T](read: Callable[[], T]) -> T:
    """What `read` gives in a thread of its own, where Django lets it
    reach the database. The thread's connections are closed after it,
    whatever came of it."""

    def run() -> T:
        try:
            return read()
        finally:
            connections.close_all()

    return await asyncio.to_thread(run)


@contextlib.asynccontextmanager
async def _a_worker(work: Work, address: str) -> AsyncIterator[tuple[Client, Carrier]]:
    """A worker for a company, as `manage.py work` builds one but for its
    interval: a client of the server and the worker's dealings with it,
    once the worker has ended what was left and made its schedule, which
    must be due no sooner than a day on. As the block ends the worker is
    told to stop, and must end well within the limit."""
    stop = asyncio.Event()
    carrier = Carrier(work, address, FAR_APART, stop)
    running = asyncio.ensure_future(carrier.run())
    try:
        client = await Client.connect(address)

        async def the_schedule_is_there() -> bool:
            if running.done():
                # The worker ended before it made one: what it raised.
                running.result()
                raise AssertionError("the worker ended before it was told to stop")
            return [
                found.id
                async for found in await client.list_schedules()
                if found.id == carrier.schedule_id
            ] != []

        await until(the_schedule_is_there, "the worker made its schedule")
        # The schedule starts no pass while the test runs.
        schedule = await client.get_schedule_handle(carrier.schedule_id).describe()
        due = schedule.info.next_action_times
        assert due and min(due) - datetime.now(UTC) > timedelta(days=1), due
        yield client, carrier
    finally:
        stop.set()
        await asyncio.wait_for(running, LIMIT)


async def _a_pass(client: Client, carrier: Carrier, number: int) -> Any:
    """One pass of the five agents, started on the worker's own task
    queue as the schedule starts one, under an id of the test's: its
    result, waited for within the limit."""
    handle = await client.start_workflow(
        WORKFLOW,
        args=[list(FIVE), ACTIVITY_TIMEOUT],
        id=f"{carrier.pass_id}-by-the-test-{number}",
        task_queue=carrier.task_queue,
        execution_timeout=timedelta(seconds=PASS_TIMEOUT),
    )
    return await asyncio.wait_for(handle.result(), LIMIT)


def _handled_lines(name: str, things: FiveThings, ids: dict[str, UUID]) -> list[str]:
    """What a worker prints for the pass that handles the five things of
    a company whose association has that name: each command's own lines,
    under its agent's name, with the proposals the pass made."""
    photograph = (
        "0 read with nothing found, 1 read with 1 finding proposed in all, 0 "
        "handed to a person, 0 passed over, 0 left with no reading"
    )
    none_left = "0 need a person, 0 left with no draft, 0 passed over"
    prepared = "1 months prepared, 0 logged as needing a person, 0 passed over"
    sheet = ids["finalize_lender_questionnaire"]
    packet = ids["make_board_packet"]
    finding = ids["record_inspection_finding"]
    return [
        f"work: close: {name} {FEBRUARY}: prepared as number 1, 1 steps proposed",
        f"work: close: 1 associations: {prepared}",
        *_coded_lines(things.email_id, ids["record_vendor_invoice"]),
        f"work: lender: {things.questionnaire_id}: drafted, proposal {sheet}",
        f"work: lender: 1 questionnaires: 1 drafted, {none_left}",
        f"work: report: {name} {JANUARY}: drafted, proposal {packet}",
        f"work: report: 1 months: 1 drafted, {none_left}",
        f"work: inspection: {things.photograph_id}: read, 1 finding proposed: {finding}",
        f"work: inspection: 1 photograph: {photograph}",
        NO_CLOSING,
    ]


def _coded_lines(email_id: UUID, proposal_id: UUID) -> list[str]:
    """What a worker prints for the pass that codes one email: the
    invoice agent's command's two lines."""
    totals = "1 proposed, 0 need a person, 0 left uncoded, 0 already coded"
    return [
        f"work: invoice: {email_id}: proposed, proposal {proposal_id}",
        f"work: invoice: 1 emails: {totals}",
    ]


def _nothing_left_lines(name: str) -> list[str]:
    """What a worker prints for a pass after the five things of a company
    were handled: each command's own lines for nothing to do."""
    waits = "not prepared: it has a preparation whose steps wait for a person"
    none_prepared = "0 months prepared, 0 logged as needing a person, 1 passed over"
    return [
        f"work: close: {name} {FEBRUARY}: {waits}",
        f"work: close: 1 associations: {none_prepared}",
        "work: invoice: no email to code",
        "work: lender: no questionnaire to draft",
        "work: report: no month to draft",
        "work: inspection: no photograph to read",
        NO_CLOSING,
    ]


def _the_coding(company_id: UUID, email_id: UUID) -> UUID:
    """Hold that a company's one email is coded once, with the one
    proposal of the company, which waits: the proposal's id."""

    def read() -> UUID:
        (coding,) = InvoiceCoding.objects.all()
        (proposal,) = Proposal.objects.all()
        assert (coding.email_id, coding.outcome, coding.proposal_id) == (
            email_id,
            "proposed",
            proposal.id,
        )
        assert (proposal.command_name, proposal.status) == (
            "record_vendor_invoice",
            "pending",
        )
        found: UUID = proposal.id
        return found

    return _committed(company_id, read)


# --- Three passes (criterion 2) ------------------------------------------------------


def test_one_pass_handles_each_thing_and_the_passes_after_it_store_nothing(
    django_db_blocker: Any, server: str, tmp_path: Path
) -> None:
    """protects=criterion 2: on a company where an email is new, a
    questionnaire can be drafted, a closed month has no draft, a month
    can be prepared and a photograph of a world is not read, one pass
    with the stand-in and the world's folder leaves each handled, by the
    rows the agents' own commands write; a second pass calls each
    command, executes no command of the action layer, writes no row and
    prints each command's lines for nothing to do; and a third prints
    nothing. The three are three workflows carried out by one worker;
    fails_when=a pass's result is not the five names, each with
    `returned`; after the first the company holds anything but one
    preparation, one coding, one draft, one drafted report and one
    reading, each with its one proposal waiting, the audit entries of
    one run of each command, or the worker printed anything but each
    command's lines of what it did; the second adds, takes away or
    changes a row of any table, an audit entry among them, or prints
    anything but each command's lines for nothing to do; the third does
    either; or the worker, told to stop, does not end well with
    `work: stopped after 3 passes`;
    no_claim=the passes are started by the test, one after another, on
    the worker's own queue; the stand-in. The tables are those of the
    schema `public`, read by the role that owns them with the company
    set, as in the test of what a pass stores; a write that left a row
    as it was is not seen.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        things = _five_things("Three Passes", tmp_path / "world")
        company_id = things.company_id
        name = _name_of(things.committed)
        before = _audited(company_id)
        lines: list[str] = []
        work = Work(
            company_id, FIVE, stand_in=True, folder=things.folder, write=lines.append
        )

        async def scene() -> None:
            async with _a_worker(work, server) as (client, carrier):
                # The first pass handles each of the five things.
                assert await _a_pass(client, carrier, 1) == ALL_RETURNED
                ids = await _in_a_thread(lambda: _each_handled_once(things))
                assert lines == _handled_lines(name, things, ids)
                audited = await _in_a_thread(lambda: _audited_since(company_id, before))
                assert audited == ONE_RUN_OF_EACH
                handled = await _in_a_thread(lambda: _every_table(company_id))

                # The second calls each command, which finds nothing to do.
                lines.clear()
                assert await _a_pass(client, carrier, 2) == ALL_RETURNED
                after = await _in_a_thread(lambda: _every_table(company_id))
                assert _rows_more(handled, after) == {}
                assert lines == _nothing_left_lines(name)

                # The third prints nothing: its lines are the second's.
                lines.clear()
                assert await _a_pass(client, carrier, 3) == ALL_RETURNED
                after = await _in_a_thread(lambda: _every_table(company_id))
                assert _rows_more(handled, after) == {}
                assert lines == []
            assert lines == ["work: stopped after 3 passes"]

        asyncio.run(scene())
        assert not connection.in_atomic_block
        connections.close_all()


# --- A thing that arrives (criterion 3) ----------------------------------------------


def test_an_email_that_arrives_between_two_passes_is_coded_by_the_second(
    django_db_blocker: Any, server: str, tmp_path: Path
) -> None:
    """protects=criterion 3: a thing that arrives between two passes of
    one worker is handled by the second, with nobody running a command;
    fails_when=a pass's result is not the five names, each with
    `returned`; the first pass, on a company in which nothing waits,
    prints anything but each command's lines for nothing to do, or
    leaves an audit entry beside the one of the Inspection agent's
    making; after the second the email that was taken in between has no
    coding, or more than one, or its proposal does not wait; the second
    leaves other audit entries than the invoice agent's making, its
    proposal and its coding; or the worker does not print the invoice
    agent's two lines for that pass and nothing else, since no other
    command's lines changed;
    no_claim=the email is taken in by the test, with its vendor, in a
    thread of its own, after the first pass's result has come and
    before the second is started; the stand-in, which codes an email in
    the plain form.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        committed = _a_quiet_company("Arrives Between")
        company_id = committed.company_id
        name = _name_of(committed)
        before = _audited(company_id)
        lines: list[str] = []
        work = Work(
            company_id, FIVE, stand_in=True, folder=tmp_path, write=lines.append
        )

        async def scene() -> None:
            async with _a_worker(work, server) as (client, carrier):
                assert await _a_pass(client, carrier, 1) == ALL_RETURNED
                assert lines == _quiet_lines(name)
                audited = await _in_a_thread(lambda: _audited_since(company_id, before))
                assert audited == [("create_agent", "executed")]

                # The email arrives: the first pass has ended, and the
                # second is not started.
                email_id = await _in_a_thread(lambda: _a_new_email(committed))
                arrived = await _in_a_thread(lambda: _audited(company_id))

                lines.clear()
                assert await _a_pass(client, carrier, 2) == ALL_RETURNED
                proposal_id = await _in_a_thread(
                    lambda: _the_coding(company_id, email_id)
                )
                assert lines == _coded_lines(email_id, proposal_id)
                audited = await _in_a_thread(
                    lambda: _audited_since(company_id, arrived)
                )
                assert audited == [
                    ("create_agent", "executed"),
                    ("log_invoice_coding", "executed"),
                    ("record_vendor_invoice", "proposed"),
                ]
                lines.clear()
            assert lines == ["work: stopped after 2 passes"]

        asyncio.run(scene())
        assert not connection.in_atomic_block
        connections.close_all()


# --- The command, from end to end ----------------------------------------------------


def _signals() -> tuple[Any, Any]:
    """What this process does at SIGINT and at SIGTERM."""
    return (signal.getsignal(signal.SIGINT), signal.getsignal(signal.SIGTERM))


def test_the_command_makes_one_pass_on_a_server_and_codes_an_email(
    django_db_blocker: Any,
    server: str,
    settings: Any,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=`manage.py work --dir D --model stand-in --once`, the
    command itself with nothing in its place but a limit: it finds its
    company by the folder, with the row read in a thread of its own and
    inside the company's fence, reaches the server at the setting, makes
    one pass with the agents' real commands, and exits well;
    fails_when=the command exits with an error, as it does with the line
    `work: no company <id> in this database` where its reading of the
    company's row does not set the company first; it prints anything but
    the line of the agent the stand-in does not run, the line it starts
    with, each command's lines under its agent's name and
    `work: stopped after 1 passes`, in that order; the email that was
    new is not coded once, with its proposal waiting; what the process
    does at SIGINT or at SIGTERM is not what it was before the command,
    which catches both while it runs; or the command has not ended after
    a minute;
    no_claim=the command is called in this thread, as `manage.py` calls
    it, and its worker is the real one; what it carries out is the
    command's own, with a limit of a minute around it; the folder holds
    an id-map.json that names the company and nothing else, since no
    photograph is to be read; the stand-in. No sign to stop is sent.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        committed = _a_quiet_company("One Pass By The Command")
        company_id = committed.company_id
        name = _name_of(committed)
        email_id = _a_new_email(committed)
        folder = tmp_path / "world"
        folder.mkdir()
        (folder / "id-map.json").write_text(
            dump_line({"company": str(company_id), "associations": {}, "units": {}}),
            encoding="ascii",
        )
        settings.TEMPORAL_ADDRESS = server
        # A limit around what the command carries out, and nothing else in
        # its place: a pass that never ends fails the test, and does not
        # hang the run.
        carry_out = command.carry_out

        async def within_the_limit(*arguments: Any, **handed_in: Any) -> None:
            await asyncio.wait_for(carry_out(*arguments, **handed_in), 2 * LIMIT)

        monkeypatch.setattr(command, "carry_out", within_the_limit)
        before = _signals()

        ran = manage("work", "--dir", str(folder), "--model", "stand-in", "--once")

        after = _signals()
        # What the worker said, before anything is read of what it did: a
        # start that was refused fails here, with its own line.
        agents = "close, invoice, lender, report, inspection"
        starts_with = [
            "work: homeowner_assistant is not run: its command refuses the stand-in",
            "work: architectural_request is not run: its command refuses the stand-in",
            "work: owner_reply is not run: its command refuses the stand-in",
            f"work: company {company_id}; agents {agents}; model stand-in; one pass",
        ]
        lines = ran.output.splitlines()
        assert (ran.exit_code, lines[:4]) == (0, starts_with), ran.output
        assert lines[-1] == "work: stopped after 1 passes", ran.output
        proposal_id = _the_coding(company_id, email_id)
        quiet = _quiet_lines(name)
        # The invoice agent's line of nothing to do gives way to its two
        # lines of the email.
        assert quiet[2] == "work: invoice: no email to code"
        said = [
            *starts_with,
            *quiet[:2],
            *_coded_lines(email_id, proposal_id),
            *quiet[3:],
            "work: stopped after 1 passes",
        ]
        assert (ran.exit_code, lines) == (0, said)
        assert ran.output.endswith("\n")
        # The process answers the two signs as it did before the command.
        assert after == before
        assert not connection.in_atomic_block
        connections.close_all()
