"""Tests that commit, for criteria 12 and 13 of
docs/specs/s2-work-on-temporal.md: what two runs at one moment leave, and
what a pass stores.

The first half of criterion 12 is two runs at one moment of each of the
three runners that had no such test, the invoice agent's, the lender
questionnaire agent's and the Inspection agent's. Two threads each
call the agent's own management command, with the stand-in, for a company
in which one thing waits. The first is held inside the transaction that
writes, where its proposal and its row are written and nothing of them is
committed, until the second has come to its own write of the same thing
and is still blocked a second later, waiting for a lock where its runner
has it wait. Then both end, and the thing is handled once: one row of the
agent's, one proposal, and nothing kept of the second run.

What the second run meets is each runner's own. The invoice agent's takes
no lock: it makes its two calls under the email's own two keys, so a
second run waits where the action layer claims the first of them. The
lender questionnaire agent's takes the association's lock and then makes
its two calls under the questionnaire's own two keys. What the second run
of these two then says rests on its reply. Where that is the first one's
again, its two calls are the first one's again: it is handed what the
first stored, and prints the first run's own line. Where it is another,
as two replies of a model that is called are, its log is refused under
the key, the run keeps nothing, and it says that the thing is handled
already. The Inspection agent's takes the home's lock and then looks
again for a reading: the second run finds the first one's, whatever its
own reply was, and says that the photograph has one.

The second half is two workers at one moment. Two threads, let go
together, each call the step's function, `call_agent` of agents/work.py,
for every agent the stand-in runs, as two workers of one company would,
each with a state and an output of its own, on a company in which five
things wait at once. Every step of both must end with no trouble, and
each thing is handled once.

Criterion 13 is what a pass stores, which is nothing of its own. A pass
here is one call of the step's function for each agent, with the stand-in
and a world's folder. Every table of the database's schema `public` is
read before and after, by the role that owns the tables. On a company in
which nothing waits and which has no Inspection agent the first pass
writes three rows, the ones `propose_closings` writes for whoever calls
it: that agent's, its call's stored result and its one audit entry. The
second pass, on a company that holds the agent's row, writes nothing. And
the migrations on the disk come to what the models say.

Every test here uses `django_db_blocker.unblock()` and no django_db mark,
makes a company of its own, and leaves its rows behind, as the tests of
agents/tests/test_owner_reply_runner_real_commit.py do: an agent's row is
never deleted, and each is a row of a company no other test is given. This
file holds no test that is rolled back. It makes the one-second check, so
homeagent/tests/test_gate.py holds every test of this file to the marker
that runs it alone, each under its reason. The tests that commit and
start a Temporal server stand in test_work_temporal_commit.py, which takes
its companies from here.
"""

import dataclasses
import hashlib
import threading
from collections.abc import Callable
from io import StringIO
from pathlib import Path
from types import ModuleType
from typing import Any
from uuid import UUID

import pytest
from django.core.management import call_command
from django.db import connection, connections, transaction

from actions.models import Agent, CommandResult, Proposal
from agents import inspection, invoice, questionnaire
from agents.model import StandInInvoiceModel
from agents.models import (
    BoardReportDraft,
    ClosePreparation,
    InvoiceCoding,
    QuestionnaireDraft,
)
from agents.questionnaire_model import STAND_IN_QUESTIONS, StandInQuestionnaireModel
from agents.tests.inspection_support import scene
from agents.tests.support import Ran, manage, plain_body
from agents.work import RETURNED, Work, call_agent
from audit.models import AuditEntry
from conftest import executed
from inspections.models import PhotographReading, PhotographReadingProposal
from inspections.tests.support import LAWN, ROUND, RULE, added
from inspections.tests.taylor import SECTION_BODY, SECTION_HEADING, SECTION_NUMBER
from ledger.tests.actors import system_actor
from ledger.tests.banking import open_account
from ledger.tests.books import CommittedBooks, commit_books
from ledger.tests.closing import GIVE_UP_AFTER, STILL_BLOCKED_AFTER
from tenancy.context import set_company
from tenancy.models import Association
from world import pictures
from world.generator import dump_line
from world.inspections import INSPECTIONS_FILE, PHOTOGRAPH, scene_json

# The two runs, by the names of their threads: `thread-a` and `thread-b`.
FIRST, SECOND = "a", "b"
# What the second run's reply is, beside the first one's.
SAME_REPLY, ANOTHER_REPLY = "the same reply", "another reply"
CASES = [SAME_REPLY, ANOTHER_REPLY]

# The five agents a worker runs with the stand-in and a world's folder, in
# the order a pass calls them.
FIVE = ("close", "invoice", "lender", "report", "inspection")

JANUARY = "2025-01"
FEBRUARY = "2025-02"
# What a company's books open with, in cents of operating cash.
OPENING = 100_000
VENDOR = "Made-up Lawn Care"
VENDOR_EMAIL = "billing@made-up-lawn-care.example.com"
INVOICE_NUMBER = "MU-1001"
LENDER = "Made-up Home Loans"
# A home whose street begins with its number, which a picture's plate
# shows.
HOME_NUMBER = "12"
HOME_STREET = "12 Made-up Way"
WALKED_ON = "2025-03-12"

# Where a second run waits for the first, as the first words of the
# statement its session waits in for a lock: the action layer's claim of
# an idempotency key, and the two reads that lock a row. A read that
# locks nothing never waits for a lock, so a session that waits in a
# read of a table waits for a row of it.
AT_THE_KEY = "INSERT INTO command_result "
AT_THE_ASSOCIATIONS_LOCK = 'SELECT "association".'
AT_THE_HOMES_LOCK = 'SELECT "unit".'


# --- A company in which a thing waits ---------------------------------------------
#
# Each takes a committed company with its one association and adds what
# one agent's command finds, in a transaction of its own, so that a test
# can give one company the things of several agents.


def _a_home(committed: CommittedBooks, label: str, street: str) -> UUID:
    """One more home of the committed association: its id."""
    with transaction.atomic():
        set_company(committed.company_id)
        return UUID(
            executed(
                "create_unit",
                {
                    "association_id": str(committed.books.association_id),
                    "label": label,
                    "street": street,
                    "city": "Springfield",
                    "postal_code": "00000",
                },
                committed.admin,
            )["unit_id"]
        )


def _close_january(committed: CommittedBooks) -> None:
    """Close January 2025 of the committed association, which has no bank
    account to reconcile."""
    with transaction.atomic():
        set_company(committed.company_id)
        executed(
            "close_period",
            {"association_id": str(committed.books.association_id), "period": JANUARY},
            committed.admin,
        )


def _a_new_email(committed: CommittedBooks) -> UUID:
    """A vendor with an address, and one new email from that address in
    the plain form, billed to the committed association by its name, so
    that the stand-in codes it: the email's id."""
    with transaction.atomic():
        set_company(committed.company_id)
        billed_to = Association.objects.values_list("name", flat=True).get(
            pk=committed.books.association_id
        )
        executed(
            "create_vendor",
            {"name": VENDOR, "trade": "landscaping", "email": VENDOR_EMAIL},
            committed.admin,
        )
        return UUID(
            executed(
                "receive_invoice_email",
                {
                    "source_key": f"commit:work:{INVOICE_NUMBER}",
                    "received_date": "2025-03-10",
                    "from_address": f"{VENDOR} <{VENDOR_EMAIL}>",
                    "subject": f"Invoice {INVOICE_NUMBER}",
                    "body": plain_body(billed_to, INVOICE_NUMBER, signed=VENDOR),
                },
                committed.admin,
            )["email_id"]
        )


def _a_new_questionnaire(committed: CommittedBooks, unit_id: UUID) -> UUID:
    """One new questionnaire of a lender for a home of the committed
    association, of two questions: one the stand-in answers from a figure
    and one that nothing answers. It can be drafted once a month of the
    association is closed: its id."""
    by_figure = {figure: question for question, figure in STAND_IN_QUESTIONS.items()}
    with transaction.atomic():
        set_company(committed.company_id)
        return UUID(
            executed(
                "receive_lender_questionnaire",
                {
                    "association_id": str(committed.books.association_id),
                    "unit_id": str(unit_id),
                    "lender_name": LENDER,
                    "received_date": "2025-02-10",
                    "questions": [
                        by_figure["operating_cash"],
                        "Is a made-up thing on file?",
                    ],
                },
                committed.admin,
            )["questionnaire_id"]
        )


def _a_photograph_of_a_world(
    committed: CommittedBooks, unit_id: UUID, folder: Path
) -> UUID:
    """A rule line for the lawn in force for the committed association,
    which cites a section in one of the world's own wordings; a round;
    and one photograph of the home in it, a drawing of an overgrown lawn
    whose plate shows the home's number. `folder` is given the one file a
    world's folder must hold for the stand-in, inspections.jsonl, with
    the one line that names the picture by its SHA-256, as a world's file
    names its pictures: the photograph's id."""
    association_id = str(committed.books.association_id)
    shown = scene(HOME_NUMBER, lawn="overgrown")
    content = pictures.draw(shown)
    with transaction.atomic():
        set_company(committed.company_id)
        document_id = executed(
            "record_document",
            {
                "association_id": association_id,
                "kind": "declaration",
                "title": "Declaration of a Made-up Place",
                "effective_date": "2020-01-01",
                "sections": [
                    {
                        "number": SECTION_NUMBER,
                        "heading": SECTION_HEADING,
                        "body": SECTION_BODY,
                    }
                ],
            },
            committed.admin,
        )["document_id"]
        executed(
            RULE,
            {
                "association_id": association_id,
                "kind": LAWN,
                "document_id": document_id,
                "section_number": SECTION_NUMBER,
                "pickup_weekday": None,
                "in_force": True,
            },
            committed.admin,
        )
        round_id = executed(
            ROUND,
            {"association_id": association_id, "walked_on": WALKED_ON},
            committed.admin,
        )["round_id"]
        photograph_id = added(
            system_actor(committed.company_id), round_id, unit_id, content
        )
    folder.mkdir(parents=True, exist_ok=True)
    (folder / INSPECTIONS_FILE).write_text(
        dump_line(
            {
                "type": PHOTOGRAPH,
                "sha256": hashlib.sha256(content).hexdigest(),
                "scene": scene_json(shown),
            }
        ),
        encoding="ascii",
    )
    return photograph_id


@dataclasses.dataclass(frozen=True)
class FiveThings:
    """A committed company in which five things wait at once, one for
    each agent a worker runs with the stand-in and a world's folder."""

    committed: CommittedBooks
    # The folder the stand-in is handed the photograph's picture from.
    folder: Path
    email_id: UUID
    questionnaire_id: UUID
    photograph_id: UUID

    @property
    def company_id(self) -> UUID:
        return self.committed.company_id

    @property
    def association_id(self) -> UUID:
        return self.committed.books.association_id


def _five_things(label: str, folder: Path) -> FiveThings:
    """A committed company whose one association has no bank account and
    whose January 2025 is closed, with one thing for each of the five
    agents: February, which can be prepared, for the close agent; an
    email the stand-in codes; a questionnaire that can be drafted;
    January, closed, with no draft and no packet, for the board report
    agent; and a photograph of a world that is not read, whose picture
    `folder` names."""
    committed = commit_books(label, operating=OPENING)
    home = _a_home(committed, "W1", HOME_STREET)
    _close_january(committed)
    return FiveThings(
        committed=committed,
        folder=folder,
        email_id=_a_new_email(committed),
        questionnaire_id=_a_new_questionnaire(committed, home),
        photograph_id=_a_photograph_of_a_world(committed, home, folder),
    )


def _a_quiet_company(label: str) -> CommittedBooks:
    """A committed company in which nothing waits, though each agent's
    command finds something to look at: one association with a ledger
    and a bank account behind its operating cash, whose statement of
    January is not in, so that the month cannot be prepared; no closed
    month, so that nothing can be drafted; and no email, no
    questionnaire and no round. It has no agent."""
    committed = commit_books(label, operating=OPENING)
    with transaction.atomic():
        set_company(committed.company_id)
        open_account(committed.admin, committed.books, "operating_cash", OPENING)
    return committed


# --- What is committed --------------------------------------------------------------


def _committed[T](company_id: UUID, read: Callable[[], T]) -> T:
    """What `read` gives in a transaction of its own with the company
    set, on this thread's connection: what is committed, and nothing
    another connection has written and not committed."""
    with transaction.atomic():
        set_company(company_id)
        return read()


def _audited(company_id: UUID) -> dict[UUID, tuple[str, str]]:
    """Every committed audit entry of a company: its command and how the
    call ended, by the entry's id."""
    return _committed(
        company_id,
        lambda: {
            entry_id: (command, outcome)
            for entry_id, command, outcome in AuditEntry.objects.values_list(
                "id", "command_name", "outcome"
            )
        },
    )


def _audited_since(
    company_id: UUID, before: dict[UUID, tuple[str, str]]
) -> list[tuple[str, str]]:
    """The committed audit entries of a company that `before` does not
    hold, each as its command and how the call ended, in the order of
    those two."""
    return sorted(
        entry
        for entry_id, entry in _audited(company_id).items()
        if entry_id not in before
    )


# A table's rows as they are counted: how many, and a digest of them all.
Held = tuple[int, str]


def _every_table(company_id: UUID) -> dict[str, Held]:
    """Every table of the database's schema `public`, by its name: how
    many rows it holds and a digest of them, as the role that owns the
    tables reads it in a transaction of its own with the company set. So
    a row that was added, taken away or changed is seen.

    A table whose fence is forced gives that role the rows of the
    company that is set and no other: neither role of the database goes
    around a fence, so no count of such a table holds another company's
    rows. A pass writes as the app role, which the fence holds to its
    company. Every other table is read whole, the staff's among them,
    whose fence is not forced, and the ones that have none."""
    held: dict[str, Held] = {}
    try:
        with transaction.atomic(using="owner"):
            set_company(company_id, using="owner")
            with connections["owner"].cursor() as cursor:
                cursor.execute(
                    "SELECT c.relname FROM pg_class AS c "
                    "JOIN pg_namespace AS n ON n.oid = c.relnamespace "
                    "WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p') "
                    "ORDER BY c.relname"
                )
                tables = [str(name) for (name,) in cursor.fetchall()]
                for table in tables:
                    cursor.execute(
                        "SELECT count(*), coalesce(md5(string_agg(md5(held::text), "
                        f"'' ORDER BY md5(held::text))), '') FROM \"{table}\" AS held"
                    )
                    row = cursor.fetchone()
                    assert row is not None
                    held[table] = (int(row[0]), str(row[1]))
    finally:
        connections["owner"].close()
    return held


def _rows_more(before: dict[str, Held], after: dict[str, Held]) -> dict[str, int]:
    """The tables whose rows are not what they were, each with how many
    rows more it holds: nothing for a database nothing was written to,
    and a table with no row more for one whose rows were only changed."""
    assert sorted(before) == sorted(after)
    return {
        table: after[table][0] - before[table][0]
        for table in after
        if after[table] != before[table]
    }


# The audit entries one run of each of the five commands leaves on a
# company in which five things wait: each agent made, each thing proposed
# and each run's row logged, by command and by how the call ended.
ONE_RUN_OF_EACH = sorted(
    [
        *[("create_agent", "executed")] * 5,
        ("close_period", "proposed"),
        ("log_close_preparation", "executed"),
        ("record_vendor_invoice", "proposed"),
        ("log_invoice_coding", "executed"),
        ("finalize_lender_questionnaire", "proposed"),
        ("log_questionnaire_draft", "executed"),
        ("make_board_packet", "proposed"),
        ("log_board_report_draft", "executed"),
        ("record_inspection_finding", "proposed"),
        ("log_photograph_reading", "executed"),
    ]
)
THE_FIVE_AGENTS = [
    "Board report agent",
    "Close agent",
    "Inspection agent",
    "Invoice agent",
    "Lender questionnaire agent",
]


def _each_handled_once(things: FiveThings) -> dict[str, UUID]:
    """Hold that each of the five things of a company is handled once,
    by the rows the agents' own commands write, as a new transaction
    sees them: one preparation of February, one coding of the email, one
    draft of the questionnaire, one drafted report of January and one
    reading of the photograph, each naming a proposal of its own; five
    proposals in all, one of each command, each waiting; and five
    agents. Returns the proposals' ids by their commands."""
    books = things.committed.books
    association = str(things.association_id)
    with transaction.atomic():
        set_company(things.company_id)
        proposals = {
            proposal.command_name: proposal for proposal in Proposal.objects.all()
        }
        assert Proposal.objects.count() == 5
        assert sorted(proposals) == [
            "close_period",
            "finalize_lender_questionnaire",
            "make_board_packet",
            "record_inspection_finding",
            "record_vendor_invoice",
        ]
        assert {proposal.status for proposal in proposals.values()} == {"pending"}
        ids = {command: proposal.id for command, proposal in proposals.items()}

        (preparation,) = ClosePreparation.objects.all()
        assert (
            preparation.association_id,
            preparation.period_id,
            preparation.number,
            preparation.outcome,
            preparation.steps,
        ) == (
            things.association_id,
            books.periods[FEBRUARY].id,
            1,
            "prepared",
            [{"command": "close_period", "proposal_id": str(ids["close_period"])}],
        )
        assert proposals["close_period"].payload == {
            "association_id": association,
            "period": FEBRUARY,
        }

        (coding,) = InvoiceCoding.objects.all()
        assert (coding.email_id, coding.outcome, coding.proposal_id) == (
            things.email_id,
            "proposed",
            ids["record_vendor_invoice"],
        )
        invoice_payload = proposals["record_vendor_invoice"].payload
        assert invoice_payload["invoice_number"] == INVOICE_NUMBER

        (draft,) = QuestionnaireDraft.objects.all()
        assert (draft.questionnaire_id, draft.outcome, draft.proposal_id) == (
            things.questionnaire_id,
            "proposed",
            ids["finalize_lender_questionnaire"],
        )
        lender_payload = proposals["finalize_lender_questionnaire"].payload
        assert (lender_payload["questionnaire_id"], lender_payload["as_of"]) == (
            str(things.questionnaire_id),
            JANUARY,
        )

        (report,) = BoardReportDraft.objects.all()
        assert (
            report.association_id,
            report.period_id,
            report.outcome,
            report.proposal_id,
        ) == (
            things.association_id,
            books.periods[JANUARY].id,
            "drafted",
            ids["make_board_packet"],
        )
        packet_payload = proposals["make_board_packet"].payload
        assert (packet_payload["association_id"], packet_payload["period"]) == (
            association,
            JANUARY,
        )

        (reading,) = PhotographReading.objects.all()
        assert (reading.photograph_id, reading.outcome) == (
            things.photograph_id,
            "proposed",
        )
        assert list(
            PhotographReadingProposal.objects.values_list(
                "reading_id", "kind", "proposal_id"
            )
        ) == [(reading.id, LAWN, ids["record_inspection_finding"])]
        finding_payload = proposals["record_inspection_finding"].payload
        assert (finding_payload["photograph_id"], finding_payload["kind"]) == (
            str(things.photograph_id),
            LAWN,
        )

        assert sorted(Agent.objects.values_list("name", flat=True)) == THE_FIVE_AGENTS
    return ids


# --- Two runs at one moment ---------------------------------------------------------


def _run(command: str, arguments: tuple[str, ...], out: dict[str, Any]) -> None:
    """Thread body: one call of a management command, as manage.py makes
    it, on the thread's own connection and in the command's own
    transactions. It keeps how the command ended, or what it raised that
    is no `CommandError`."""
    try:
        out["result"] = manage(command, *arguments)
    except BaseException as exc:  # reported by the test, not swallowed
        out["error"] = exc
        raise
    finally:
        connection.close()


def _held_after(
    real: Callable[..., Any],
    reached: threading.Event,
    release: threading.Event,
    arrived: threading.Event,
    sessions: dict[str, int],
) -> Callable[..., Any]:
    """`real`, a runner's write inside its writing transaction, except
    that the first thread stops just after it, where what it wrote is
    not committed: it sets `reached` and waits for `release`. The second
    thread says as it comes to its own write which session of the
    database is its own, sets `arrived`, and goes on."""

    def held(*arguments: Any) -> Any:
        running = threading.current_thread().name
        if running == f"thread-{SECOND}":
            sessions[SECOND] = connection.connection.info.backend_pid
            arrived.set()
        written = real(*arguments)
        if running == f"thread-{FIRST}":
            reached.set()
            assert release.wait(GIVE_UP_AFTER), "the first was never released"
        return written

    return held


def _waits_in(session: int) -> str | None:
    """The statement in which a session of the database waits for a lock
    that another session holds, as the database's own list of its
    sessions gives it; None where that session waits for no lock. The
    list shows a role the statements of its own sessions, and a test's
    threads are all sessions of one role."""
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT query FROM pg_stat_activity "
            "WHERE pid = %s AND wait_event_type = 'Lock'",
            [session],
        )
        row = cursor.fetchone()
    return None if row is None else str(row[0])


def _another_reply_for_the_second(
    patch: pytest.MonkeyPatch, stand_in: type[Any]
) -> None:
    """Have a stand-in give the second thread a reply that differs from
    the first one's in what it says of its tokens and in nothing else, as
    two replies of a model that is called differ: the second run's log
    is then another call than the first one's under the same key."""
    real = stand_in.answer

    def answer(self: Any, request: Any) -> Any:
        reply = real(self, request)
        if threading.current_thread().name == f"thread-{SECOND}":
            return dataclasses.replace(reply, output_tokens=reply.output_tokens + 1)
        return reply

    patch.setattr(stand_in, "answer", answer)


def _two_runs_at_one_moment(
    command: str,
    arguments: tuple[str, ...],
    runner: ModuleType,
    waits_in: str,
    while_the_second_waits: Callable[[], None],
    another_reply_of: type[Any] | None = None,
) -> tuple[Ran, Ran]:
    """Two threads that each call one management command with the same
    arguments: how the first and the second ended.

    `runner` is the agent's runner, whose `_write` proposes and logs
    inside the writing transaction. The first thread is held just after
    its `_write`, before that transaction ends. Then the second is
    started. It must come to its own `_write`, be still blocked a second
    later, and wait there for a lock in a statement that begins with
    `waits_in`; `while_the_second_waits` is then called, for what the
    test holds of that moment. Then the first is let go and both must
    end, neither with anything raised that is no `CommandError`. With
    `another_reply_of`, the stand-in's class, the second thread is given
    another reply than the first."""
    reached, release, arrived = threading.Event(), threading.Event(), threading.Event()
    outs: dict[str, dict[str, Any]] = {FIRST: {}, SECOND: {}}
    sessions: dict[str, int] = {}
    threads = {
        name: threading.Thread(
            target=_run, args=(command, arguments, outs[name]), name=f"thread-{name}"
        )
        for name in (FIRST, SECOND)
    }
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(
            runner,
            "_write",
            _held_after(runner._write, reached, release, arrived, sessions),
        )
        if another_reply_of is not None:
            _another_reply_for_the_second(patch, another_reply_of)
        try:
            threads[FIRST].start()
            assert reached.wait(GIVE_UP_AFTER), f"the first never wrote: {outs[FIRST]}"
            threads[SECOND].start()
            assert arrived.wait(GIVE_UP_AFTER), (
                f"the second never came to its write: {outs[SECOND]}"
            )
            # The second waits for the first, where its runner has it wait.
            threads[SECOND].join(STILL_BLOCKED_AFTER)
            assert threads[SECOND].is_alive(), f"the second finished: {outs[SECOND]}"
            assert "result" not in outs[SECOND]
            waiting = _waits_in(sessions[SECOND])
            assert waiting is not None and waiting.startswith(waits_in), waiting
            while_the_second_waits()
        finally:
            release.set()
            for thread in threads.values():
                if thread.ident is not None:
                    thread.join(GIVE_UP_AFTER)
    assert not any(thread.is_alive() for thread in threads.values())
    for name in (FIRST, SECOND):
        assert "error" not in outs[name], (name, outs[name])
    return outs[FIRST]["result"], outs[SECOND]["result"]


# --- The invoice agent ---------------------------------------------------------------


# serial: asserts that a thread is still blocked after one second, and commits rows that two threads race for
@pytest.mark.serial
@pytest.mark.parametrize("case", CASES)
def test_two_runs_at_one_moment_code_an_email_once(
    django_db_blocker: Any, case: str
) -> None:
    """protects=criterion 12 of the piece, for the invoice agent: two
    runs of `code_invoice_emails` at one moment for one email leave one
    coding and one proposal, and nothing of the second run;
    fails_when=two runs for one email at one moment leave two codings or
    two proposals, a coding that names another proposal than the one that
    waits, or an audit entry of the second run; the second run is not
    held while the first has not committed, or waits anywhere but where
    the action layer claims an idempotency key; either run ends with an
    error; the second run, with the first one's reply again, says
    anything but what the first said, or, with another reply, anything
    but that the email is coded already; or a run made after both finds
    the email again;
    no_claim=two threads of one process, each with a connection of its
    own, and the stand-in; the first is held after `_write` of
    agents/invoice.py has proposed and logged and before its transaction
    ends. The runner looks for a coding once, before its call, and not
    again in the writing transaction: the second run meets a stored call
    under the email's two keys, the first of them
    `invoice-agent:<email id>`, and never the table's unique key
    `invoice_coding_email_uniq`, which only a call under another key
    would. Another reply is the stand-in's own with one token more, set
    by this test.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        committed = commit_books(f"Two Runs, an Email, {case}", operating=100_000)
        company_id = committed.company_id
        email_id = _a_new_email(committed)
        before = _audited(company_id)
        arguments = ("--company", str(company_id), "--model", "stand-in")

        def rows() -> tuple[int, int]:
            return _committed(
                company_id,
                lambda: (
                    InvoiceCoding.objects.filter(email_id=email_id).count(),
                    Proposal.objects.count(),
                ),
            )

        def nothing_is_committed() -> None:
            assert rows() == (0, 0)

        first, second = _two_runs_at_one_moment(
            "code_invoice_emails",
            arguments,
            invoice,
            AT_THE_KEY,
            nothing_is_committed,
            StandInInvoiceModel if case == ANOTHER_REPLY else None,
        )

        with transaction.atomic():
            set_company(company_id)
            (coding,) = InvoiceCoding.objects.filter(email_id=email_id)
            (proposal,) = Proposal.objects.all()
            assert (coding.outcome, coding.disposition, coding.proposal_id) == (
                "proposed",
                "coded",
                proposal.id,
            )
            # The first one's reply, and nothing of the second's.
            assert coding.output_tokens == 0
            assert (proposal.command_name, proposal.status) == (
                "record_vendor_invoice",
                "pending",
            )
            assert proposal.payload["invoice_number"] == INVOICE_NUMBER
        proposed = (
            f"{email_id}: proposed, proposal {proposal.id}\n"
            "1 emails: 1 proposed, 0 need a person, 0 left uncoded, 0 already coded\n"
        )
        already_coded = (
            f"{email_id}: already coded\n"
            "1 emails: 0 proposed, 0 need a person, 0 left uncoded, 1 already coded\n"
        )
        assert (first.exit_code, first.output) == (0, proposed)
        if case == SAME_REPLY:
            # The second run's two calls were the first one's again: it
            # was handed what the first stored, wrote nothing, and says
            # what the first said.
            assert (second.exit_code, second.output) == (0, proposed)
        else:
            # The second run's log was another call under the same key:
            # it was refused, and nothing of that run was kept.
            assert (second.exit_code, second.output) == (0, already_coded)
        # Three calls were kept, the first run's: its agent, its proposal
        # and its coding.
        kept = [
            ("create_agent", "executed"),
            ("log_invoice_coding", "executed"),
            ("record_vendor_invoice", "proposed"),
        ]
        assert _audited_since(company_id, before) == kept

        # A run made after both finds nothing to code.
        late = manage("code_invoice_emails", *arguments)
        assert (late.exit_code, late.output) == (0, "no email to code\n")
        assert rows() == (1, 1)
        assert _audited_since(company_id, before) == kept
        assert not connection.in_atomic_block
        connection.close()


# --- The lender questionnaire agent --------------------------------------------------


# serial: asserts that a thread is still blocked after one second, and commits rows that two threads race for
@pytest.mark.serial
@pytest.mark.parametrize("case", CASES)
def test_two_runs_at_one_moment_draft_a_questionnaire_once(
    django_db_blocker: Any, case: str
) -> None:
    """protects=criterion 12 of the piece, for the lender questionnaire
    agent: two runs of `draft_lender_questionnaires` at one moment for
    one questionnaire leave one draft and one proposal, and nothing of
    the second run;
    fails_when=two runs for one questionnaire at one moment leave two
    drafts or two proposals, a draft that names another proposal than the
    one that waits, or an audit entry of the second run; the second run
    is not held while the first has not committed, or waits anywhere but
    at the association's lock, the first thing its own `_write` takes;
    either run ends with an error; the second run, with the first one's
    reply again, says anything but what the first said, or, with another
    reply, anything but that the questionnaire has a draft already; or a
    run made after both finds the questionnaire again;
    no_claim=two threads of one process, each with a connection of its
    own, and the stand-in; the first is held after `_write` of
    agents/questionnaire.py has proposed and logged and before its
    transaction ends. The runner looks for a draft once, before its
    call, and in the writing transaction for an answer sheet alone: the
    second run meets a stored call under the questionnaire's two keys,
    and never the table's unique key
    `questionnaire_draft_questionnaire_uniq`. Another reply is the
    stand-in's own with one token more, set by this test. A finalize
    beside a run is the runner's own tests'.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        committed = commit_books(f"Two Runs, a Questionnaire, {case}", operating=75_000)
        company_id = committed.company_id
        _close_january(committed)
        questionnaire_id = _a_new_questionnaire(
            committed, _a_home(committed, "Q1", "1 Made-up Way")
        )
        before = _audited(company_id)
        arguments = ("--company", str(company_id), "--model", "stand-in")

        def rows() -> tuple[int, int]:
            return _committed(
                company_id,
                lambda: (
                    QuestionnaireDraft.objects.filter(
                        questionnaire_id=questionnaire_id
                    ).count(),
                    Proposal.objects.count(),
                ),
            )

        def nothing_is_committed() -> None:
            assert rows() == (0, 0)

        first, second = _two_runs_at_one_moment(
            "draft_lender_questionnaires",
            arguments,
            questionnaire,
            AT_THE_ASSOCIATIONS_LOCK,
            nothing_is_committed,
            StandInQuestionnaireModel if case == ANOTHER_REPLY else None,
        )

        with transaction.atomic():
            set_company(company_id)
            (draft,) = QuestionnaireDraft.objects.filter(
                questionnaire_id=questionnaire_id
            )
            (proposal,) = Proposal.objects.all()
            assert (draft.outcome, draft.disposition, draft.proposal_id) == (
                "proposed",
                "drafted",
                proposal.id,
            )
            # The first one's reply, and nothing of the second's.
            assert (draft.output_tokens, draft.calls, draft.unusable) == (0, 1, [])
            assert (proposal.command_name, proposal.status) == (
                "finalize_lender_questionnaire",
                "pending",
            )
            assert proposal.payload["questionnaire_id"] == str(questionnaire_id)
            # The question about a figure is answered from it, and the
            # other with nothing.
            assert [
                (answer["question"], answer["label"], answer["value"])
                for answer in proposal.payload["answers"]
            ] == [(1, "supported", "750.00"), (2, "not_found", None)]
        drafted = (
            f"{questionnaire_id}: drafted, proposal {proposal.id}\n"
            "1 questionnaires: 1 drafted, 0 need a person, 0 left with no draft, "
            "0 passed over\n"
        )
        has_a_draft = (
            f"{questionnaire_id}: skipped: it has a draft already\n"
            "1 questionnaires: 0 drafted, 0 need a person, 0 left with no draft, "
            "1 passed over\n"
        )
        assert (first.exit_code, first.output) == (0, drafted)
        if case == SAME_REPLY:
            # The second run's two calls were the first one's again: it
            # was handed what the first stored, wrote nothing, and says
            # what the first said.
            assert (second.exit_code, second.output) == (0, drafted)
        else:
            # The second run's log was another call under the same key:
            # it was refused, and nothing of that run was kept.
            assert (second.exit_code, second.output) == (0, has_a_draft)
        # Three calls were kept, the first run's: its agent, its proposal
        # and its draft.
        kept = [
            ("create_agent", "executed"),
            ("finalize_lender_questionnaire", "proposed"),
            ("log_questionnaire_draft", "executed"),
        ]
        assert _audited_since(company_id, before) == kept

        # A run made after both finds nothing to draft.
        late = manage("draft_lender_questionnaires", *arguments)
        assert (late.exit_code, late.output) == (0, "no questionnaire to draft\n")
        assert rows() == (1, 1)
        assert _audited_since(company_id, before) == kept
        assert not connection.in_atomic_block
        connection.close()


# --- The Inspection agent ------------------------------------------------------------


# serial: asserts that a thread is still blocked after one second, and commits rows that two threads race for
@pytest.mark.serial
def test_two_runs_at_one_moment_read_a_photograph_once(
    django_db_blocker: Any, tmp_path: Path
) -> None:
    """protects=criterion 12 of the piece, for the Inspection agent: two
    runs of `read_inspection_photographs` at one moment for one
    photograph leave one reading and one proposed finding, and nothing of
    the second run;
    fails_when=two runs for one photograph at one moment leave two
    readings or two proposals, a reading that names another proposal than
    the one that waits, or an audit entry of the second run; the second
    run is not held while the first has not committed, or waits anywhere
    but at the home's lock, the first thing its own `_write` takes;
    either run ends with an error; the second run says anything but that
    the photograph has a reading already, which it finds by its second
    look, under that lock; or a run made after both finds the photograph
    again;
    no_claim=two threads of one process, each with a connection of its
    own; the stand-in, handed with `--dir` the one picture of a folder
    this test writes, a drawing of an overgrown lawn, so that the
    photograph leads to one proposal; the first is held after `_write`
    of agents/inspection.py has proposed and logged and before its
    transaction ends. The second run's look finds the reading whatever
    its reply was, so its reply is the first one's again; it meets
    neither a stored call nor the table's unique key
    `photograph_reading_photograph_uniq`. No violation is open, so no
    closing is looked for.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        committed = commit_books("Two Runs, a Photograph")
        company_id = committed.company_id
        folder = tmp_path / "world"
        photograph_id = _a_photograph_of_a_world(
            committed, _a_home(committed, "P1", HOME_STREET), folder
        )
        before = _audited(company_id)
        arguments = (
            "--company",
            str(company_id),
            "--model",
            "stand-in",
            "--dir",
            str(folder),
        )

        def rows() -> tuple[int, int]:
            return _committed(
                company_id,
                lambda: (
                    PhotographReading.objects.filter(
                        photograph_id=photograph_id
                    ).count(),
                    Proposal.objects.count(),
                ),
            )

        def nothing_is_committed() -> None:
            assert rows() == (0, 0)

        first, second = _two_runs_at_one_moment(
            "read_inspection_photographs",
            arguments,
            inspection,
            AT_THE_HOMES_LOCK,
            nothing_is_committed,
        )

        with transaction.atomic():
            set_company(company_id)
            (reading,) = PhotographReading.objects.filter(photograph_id=photograph_id)
            (proposal,) = Proposal.objects.all()
            assert (reading.outcome, reading.disposition, reading.number_seen) == (
                "proposed",
                "read_findings",
                HOME_NUMBER,
            )
            assert list(
                PhotographReadingProposal.objects.filter(
                    reading_id=reading.id
                ).values_list("kind", "proposal_id")
            ) == [(LAWN, proposal.id)]
            assert (proposal.command_name, proposal.status) == (
                "record_inspection_finding",
                "pending",
            )
            assert (proposal.payload["photograph_id"], proposal.payload["kind"]) == (
                str(photograph_id),
                LAWN,
            )
        no_closing = "0 violations not closed: 0 closings proposed, 0 passed over\n"
        read = (
            f"{photograph_id}: read, 1 finding proposed: {proposal.id}\n"
            "1 photograph: 0 read with nothing found, 1 read with 1 finding "
            "proposed in all, 0 handed to a person, 0 passed over, 0 left with "
            "no reading\n"
        )
        has_a_reading = (
            f"{photograph_id}: passed over: it was withdrawn, or has a reading, "
            "a look or a finding already\n"
            "1 photograph: 0 read with nothing found, 0 read with 0 findings "
            "proposed in all, 0 handed to a person, 1 passed over (gone 1), 0 "
            "left with no reading\n"
        )
        assert (first.exit_code, first.output) == (0, read + no_closing)
        # The second waited for the home's lock, then found the first
        # one's reading, and kept nothing of its own.
        assert (second.exit_code, second.output) == (0, has_a_reading + no_closing)
        # Three calls were kept, the first run's: its agent, its proposal
        # and its reading.
        kept = [
            ("create_agent", "executed"),
            ("log_photograph_reading", "executed"),
            ("record_inspection_finding", "proposed"),
        ]
        assert _audited_since(company_id, before) == kept

        # A run made after both finds nothing to read.
        late = manage("read_inspection_photographs", *arguments)
        assert (late.exit_code, late.output) == (
            0,
            "no photograph to read\n" + no_closing,
        )
        assert rows() == (1, 1)
        assert _audited_since(company_id, before) == kept
        assert not connection.in_atomic_block
        connection.close()


# --- Two workers at one moment ------------------------------------------------------


def _a_pass(work: Work, starts: list[threading.Barrier], out: dict[str, Any]) -> None:
    """Thread body: one pass as a worker makes it, the step's function
    for each agent the worker runs, in order, on the thread's own
    connection. Before each step that has a barrier the thread waits
    until every thread of that barrier is ready for the same step. It
    keeps the code each step returned, or what was raised, and then lets
    no other thread wait for it."""
    try:
        codes = []
        for place, name in enumerate(work.agents):
            if place < len(starts):
                starts[place].wait(GIVE_UP_AFTER)
            codes.append(call_agent(work, name))
        out["codes"] = codes
    except BaseException as exc:  # reported by the test, not swallowed
        out["error"] = exc
        for start in starts:
            start.abort()
        raise
    finally:
        connection.close()


# How two workers' passes are let go: together once, as two passes that
# fall on one moment are, after which each goes at its own pace; or
# together again before each agent's step, so that the two calls of every
# command start at one moment.
LET_GO_ONCE, LET_GO_AT_EVERY_STEP = "let go once", "let go at every step"


# serial: two threads race for the same rows, in a file whose other tests make the one-second check
@pytest.mark.serial
@pytest.mark.parametrize("let_go", [LET_GO_ONCE, LET_GO_AT_EVERY_STEP])
def test_two_workers_at_one_moment_handle_each_thing_once(
    django_db_blocker: Any, tmp_path: Path, let_go: str
) -> None:
    """protects=the second half of criterion 12: two workers of one
    company whose passes fall on one moment, as a pass made with `--once`
    beside a running worker does, each end every step with no trouble,
    and each thing is handled once;
    fails_when=a step of either thread returns another code than
    `returned`, a thread raises or does not end; the company then holds
    anything but one preparation of February, one coding of the email,
    one draft of the questionnaire, one drafted report of January and one
    reading of the photograph, each naming a proposal of its own, five
    proposals that wait and five agents; the audit entries written since
    the things were made are not those of one run of each of the five
    commands, so that something of the second worker was kept; or it is
    not so that one worker says it prepared the month and the other that
    the month has a preparation;
    no_claim=two threads of one process, each with a `Work`, an output
    and a connection of its own, let go together at a barrier. Let go
    once, the two go apart at the close agent's step, where one waits
    for the other's lock, and their later steps need not overlap: that
    case holds that two passes on one moment end well, and would not
    see a later runner handle its thing twice. Let go again before every
    step, the two calls of each command start together; how far they
    then overlap is still the scheduler's. What each worker printed is
    held for the close agent alone, whose lock settles it: which of the
    two handles any other thing is not settled. With the stand-in the
    two replies for a thing are one, so a second run of a runner that
    rests on its keys is handed what the first stored; two replies that
    differ are the tests' above.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        things = _five_things(f"Two Workers, {let_go}", tmp_path / "world")
        company_id = things.company_id
        before = _audited(company_id)

        steps = 1 if let_go == LET_GO_ONCE else len(FIVE)
        starts = [threading.Barrier(2) for _ in range(steps)]
        outs: dict[str, dict[str, Any]] = {FIRST: {"lines": []}, SECOND: {"lines": []}}
        threads = {
            name: threading.Thread(
                target=_a_pass,
                args=(
                    Work(
                        company_id,
                        FIVE,
                        stand_in=True,
                        folder=things.folder,
                        write=outs[name]["lines"].append,
                    ),
                    starts,
                    outs[name],
                ),
                name=f"thread-{name}",
            )
            for name in (FIRST, SECOND)
        }
        for thread in threads.values():
            thread.start()
        for thread in threads.values():
            thread.join(GIVE_UP_AFTER)
        assert not any(thread.is_alive() for thread in threads.values()), outs
        for name in (FIRST, SECOND):
            assert "error" not in outs[name], (name, outs[name])
            # Each of the five steps ended with no trouble.
            assert outs[name]["codes"] == [RETURNED] * len(FIVE), (name, outs[name])

        _each_handled_once(things)
        # Nothing of a second run was kept.
        assert _audited_since(company_id, before) == ONE_RUN_OF_EACH
        # The association's lock lets one of the two prepare the month,
        # and the other then finds it prepared.
        said = sorted(
            line.split(f" {FEBRUARY}: ")[1]
            for name in (FIRST, SECOND)
            for line in outs[name]["lines"]
            if line.startswith("work: close: ") and f" {FEBRUARY}: " in line
        )
        assert said == [
            "not prepared: it has a preparation whose steps wait for a person",
            "prepared as number 1, 1 steps proposed",
        ], outs
        assert not connection.in_atomic_block
        connection.close()


# --- What a pass stores -------------------------------------------------------------


def _name_of(committed: CommittedBooks) -> str:
    """The name of the committed association."""
    return _committed(
        committed.company_id,
        lambda: str(
            Association.objects.values_list("name", flat=True).get(
                pk=committed.books.association_id
            )
        ),
    )


def _quiet_lines(name: str) -> list[str]:
    """What a worker prints for one pass on a quiet company whose
    association has that name: each of the five commands' own lines for
    nothing to do, under the agent's name."""
    no_statement = "not prepared: a bank statement of the month is not in"
    none_prepared = "0 months prepared, 0 logged as needing a person, 1 passed over"
    return [
        f"work: close: {name} {JANUARY}: {no_statement}",
        f"work: close: 1 associations: {none_prepared}",
        "work: invoice: no email to code",
        "work: lender: no questionnaire to draft",
        f"work: report: {name}: not drafted: it has no closed month yet",
        "work: report: no month to draft",
        "work: inspection: no photograph to read",
        "work: inspection: 0 violations not closed: 0 closings proposed, 0 passed over",
    ]


# serial: stands in a file whose other tests make the one-second check, and makes none itself
@pytest.mark.serial
def test_a_pass_stores_nothing_but_the_inspection_agents_three_rows_once(
    django_db_blocker: Any, tmp_path: Path
) -> None:
    """protects=criterion 13: a pass stores nothing of its own. On a
    company with nothing waiting and no Inspection agent the first pass
    writes three rows, that agent's, its call's stored result and its one
    audit entry, as the command does for a person; and a pass on a
    company that holds the agent's row writes no row and no audit entry;
    fails_when=a step of either pass returns another code than
    `returned`; the first pass adds a row to any table but `agent`,
    `command_result` and `audit_entry`, adds more than one to one of
    them, changes a row that was there, or the three are not the
    Inspection agent, the stored call of `create_agent` under the
    runner's key and that call's entry, by the system actor; the second
    pass adds, takes away or changes a row of any table; the first pass
    does not print each command's lines for nothing to do, or the second
    prints a line;
    no_claim=a pass is one call of `call_agent` for each of the five
    agents, in this thread, with the stand-in and an empty folder; no
    worker and no server. The tables are all of the schema `public`,
    read by the role that owns them with the company set: a table whose
    fence is forced gives the rows of this company alone, since no role
    of the database goes around a fence, and every other table is read
    whole. A write that left a row as it was is not seen.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        committed = _a_quiet_company("Nothing Waits")
        company_id = committed.company_id
        lines: list[str] = []
        work = Work(
            company_id, FIVE, stand_in=True, folder=tmp_path, write=lines.append
        )

        before = _every_table(company_id)
        # The tables read are the tables Django itself lists.
        assert sorted(before) == sorted(connection.introspection.table_names())
        assert {"agent", "audit_entry", "command_result", "django_migrations"} <= set(
            before
        )
        assert before["agent"][0] == 0

        assert [call_agent(work, name) for name in FIVE] == [RETURNED] * len(FIVE)
        first = _every_table(company_id)
        assert _rows_more(before, first) == {
            "agent": 1,
            "audit_entry": 1,
            "command_result": 1,
        }
        with transaction.atomic():
            set_company(company_id)
            (agent,) = Agent.objects.all()
            assert agent.name == "Inspection agent"
            stored = CommandResult.objects.get(
                idempotency_key="inspection-agent:create_agent"
            )
            assert (stored.command_name, stored.outcome, stored.result) == (
                "create_agent",
                "executed",
                {"agent_id": str(agent.id)},
            )
            assert stored.audit_id is not None
            entry = AuditEntry.objects.get(pk=stored.audit_id)
            assert (entry.command_name, entry.outcome, entry.actor_type) == (
                "create_agent",
                "executed",
                "system",
            )
        assert lines == _quiet_lines(_name_of(committed))

        # The company now holds the agent's row: a pass writes nothing.
        lines.clear()
        assert [call_agent(work, name) for name in FIVE] == [RETURNED] * len(FIVE)
        assert _rows_more(first, _every_table(company_id)) == {}
        assert lines == []
        assert not connection.in_atomic_block
        connection.close()


# serial: stands in a file whose other tests make the one-second check, and makes none itself
@pytest.mark.serial
def test_no_migration_is_left_to_make(django_db_blocker: Any) -> None:
    """protects=criterion 13: the piece adds no table and no column, so
    the migrations on the disk come to what the models say;
    fails_when=`makemigrations --check --dry-run` exits with a status
    that is not 0, or says anything but that it detected no change;
    no_claim=the command as Django has it, for every app, which also
    holds the applied migrations of this database to the files; that no
    migration's file was added or changed is held by git and not here.
    It writes nothing, and asks for the database only to read which
    migrations are applied.
    """
    with django_db_blocker.unblock():
        said = StringIO()
        status: Any = 0
        try:
            call_command("makemigrations", "--check", "--dry-run", stdout=said)
        except SystemExit as stopped:
            status = stopped.code
        assert (status, said.getvalue()) == (0, "No changes detected\n")
        connection.close()
