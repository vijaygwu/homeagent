"""A bill's due day (docs/specs/w1-when-it-is-due.md, W1-12 to W1-18 and the
server's half of W1-44): the command that records one, which changes
nothing else; the one rule of `ledger/due.py`, as two functions and as the
parts of a statement; the readers that ask it, the bills list, the bills'
summary and Work's queue; and no clock.

Every day here is a fixed day.
"""

import ast
import base64
import datetime
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

import ledger
from actions.models import Proposal
from actions.registry import ADMIN_MANAGER_ACCOUNTANT, get_command
from actions.tests.world import (
    ROLES,
    World,
    audit_entry_of,
    post_command,
    table_counts,
    table_rows,
)
from agents import api as agents_api
from conftest import ApiClient, executed, run_command
from ledger import api as ledger_api
from ledger import due
from ledger.api import MAX_SAFE_CENTS, BillSummaryRow
from ledger.status import BILL_STATUS_JOINS, BILL_WAITING_SQL
from ledger.tests.actors import system_actor
from ledger.tests.books import Books, new_books, run_sql
from ledger.tests.documents import new_vendor, raw_bill
from ledger.tests.payments import approve, new_bill, pay_bill
from tenancy.context import set_company
from work import api as work_api
from work import items as work_items
from work.tests.support import items_of, queue

Json = dict[str, Any]

RECORD = "record_vendor_bill_due_day"
TABLE = "vendor_bill_due_day"
TOO_LARGE = {"detail": "figure too large"}
CHANGING = ("INSERT", "UPDATE", "DELETE", "TRUNCATE")
SERVER = Path(ledger.__file__).resolve().parents[1]


def day(text: str) -> datetime.date:
    return datetime.date.fromisoformat(text)


def _list_url(association_id: UUID) -> str:
    return f"/api/associations/{association_id}/bills"


def _summary_url(association_id: UUID) -> str:
    return f"/api/associations/{association_id}/bills/summary"


def _get(client: ApiClient, url: str, **query: Any) -> Any:
    response = client.get(url, query)
    assert response.status_code == 200, response.content
    return response.json()


def _listed(client: ApiClient, association_id: UUID, **query: Any) -> list[Any]:
    """Every item the list gives under `query`, all its pages together."""
    items: list[Any] = []
    cursor: str | None = None
    for _ in range(400):
        asked = dict(query) if cursor is None else {**query, "cursor": cursor}
        body = _get(client, _list_url(association_id), **asked)
        items += body["items"]
        cursor = body["next_cursor"]
        if cursor is None:
            return items
    raise AssertionError("the list did not end")


def give(actor: Any, bill_id: UUID, due_date: str) -> UUID:
    """Record a due day for a bill, which must succeed."""
    result = executed(RECORD, {"bill_id": str(bill_id), "due_date": due_date}, actor)
    return UUID(result["due_day_id"])


def due_days_of(bill_id: UUID) -> list[tuple[Any, ...]]:
    """The rows of the table for one bill, in the order they were
    recorded."""
    return run_sql(
        f"SELECT association_id, due_date::text, recorded_by_type, recorded_by_id "
        f"FROM {TABLE} WHERE bill_id = %s ORDER BY id",
        [bill_id],
    )


@dataclass(frozen=True)
class Made:
    """One bill a test recorded, and what the rule should say of it."""

    id: UUID
    invoice_date: str
    amount_cents: int
    status: str
    # The due days given to it, in the order they were recorded.
    given: tuple[str, ...]
    # Its due day, written out by hand: the day given last, and with none
    # given the invoice day plus thirty days.
    due: str

    @property
    def stored(self) -> bool:
        return bool(self.given)


def _bills_with_due_days(world: World) -> tuple[Books, dict[str, Made]]:
    """Books built by commands, with bills in every state, and of each
    state bills in each of the ways a bill can stand to the table: with no
    row, with one row, with two rows where the later holds the earlier
    day, and with two where the later holds the later day. The amounts all
    differ, so that a figure that took one bill for another shows."""
    admin = world.admin
    manager, accountant = world.actors["manager"], world.actors["accountant"]
    books = new_books(admin, operating=5_000_000)
    vendor_id = new_vendor(admin)
    # name: (status, invoice day, the days given in order, its due day).
    plan: dict[str, tuple[str, str, tuple[str, ...], str]] = {
        "open, no row": ("open", "2025-03-01", (), "2025-03-31"),
        "open, one row": ("open", "2025-03-02", ("2025-03-10",), "2025-03-10"),
        "open, the later the earlier": (
            "open",
            "2025-03-03",
            ("2025-04-20", "2025-03-05"),
            "2025-03-05",
        ),
        "open, the later the later": (
            "open",
            "2025-03-04",
            ("2025-03-06", "2025-04-22"),
            "2025-04-22",
        ),
        "approved, no row": ("approved", "2025-03-05", (), "2025-04-04"),
        "approved, one row": ("approved", "2025-03-06", ("2025-03-20",), "2025-03-20"),
        "approved, the later the earlier": (
            "approved",
            "2025-03-07",
            ("2025-04-28", "2025-03-08"),
            "2025-03-08",
        ),
        "approved, the later the later": (
            "approved",
            "2025-03-08",
            ("2025-03-09", "2025-04-25"),
            "2025-04-25",
        ),
        "paid, no row": ("paid", "2025-03-09", (), "2025-04-08"),
        "paid, one row": ("paid", "2025-03-10", ("2025-03-12",), "2025-03-12"),
        "paid, the later the earlier": (
            "paid",
            "2025-03-11",
            ("2025-04-30", "2025-03-11"),
            "2025-03-11",
        ),
        "paid, the later the later": (
            "paid",
            "2025-03-12",
            ("2025-03-13", "2025-05-02"),
            "2025-05-02",
        ),
    }
    made: dict[str, Made] = {}
    for number, (name, (status, invoice_date, given, due_date)) in enumerate(
        plan.items(), start=1
    ):
        amount = number * 1_000 + number
        bill_id = new_bill(admin, books, vendor_id, amount, invoice_date)
        if status in ("approved", "paid"):
            approve(manager, bill_id, "2025-03-14")
        if status == "paid":
            pay_bill(accountant, bill_id, "2025-03-15", amount)
        for given_day in given:
            give(admin, bill_id, given_day)
        made[name] = Made(bill_id, invoice_date, amount, status, given, due_date)
    return books, made


# --- W1-12: the command ---------------------------------------------------------------


@pytest.mark.django_db
def test_the_command_records_a_due_day(world: World) -> None:
    """protects=W1-12: `record_vendor_bill_due_day` gives a bill a due
    day as a row of its own, for the roles that record an invoice, and
    refuses a day before the invoice day;
    fails_when=an admin, a manager, an accountant or the system actor is
    refused, a read-only user is let through, the row lacks the bill's
    association or the caller, a day before the invoice day is stored or
    ends anything but `due_before_invoice` and 409, the invoice day itself
    is refused, a second call for one bill is refused or replaces the
    first row, a bill that is approved, paid or in a closed month is
    refused, an agent's call at the default level stores a row, or its
    approval stores the row with anyone but the approver;
    no_claim=the registry's own table and the builder of a call with
    another company's id are ledger/tests/test_registry.py's; that the
    command's file imports nothing of `vendors` is
    vendors/tests/test_does_not_block.py's, which reads every file of the
    folder.
    """
    admin = world.admin
    books = new_books(admin, operating=1_000_000)
    association_id = books.association_id
    vendor_id = new_vendor(admin)
    bill_id = new_bill(admin, books, vendor_id, 4_200, "2025-03-10")

    # The registry: the roles that record an invoice, no money moved, and
    # an agent's call by the level set.
    command = get_command(RECORD)
    assert command.permission_roles == ADMIN_MANAGER_ACCOUNTANT
    assert command.permission_roles == frozenset({"admin", "manager", "accountant"})
    assert command.moves_money is False
    assert command.agent_may_execute is True
    assert tuple(command.Payload.model_fields) == ("bill_id", "due_date")
    assert tuple(command.Result.model_fields) == ("due_day_id",)

    # Who may call, and what is stored: the bill's association and the
    # caller. Each call is a row more.
    expected: list[tuple[Any, ...]] = []
    for number, role in enumerate(ROLES):
        due_date = f"2025-03-{20 + number}"
        outcome = run_command(
            RECORD,
            {"bill_id": str(bill_id), "due_date": due_date},
            world.actors[role],
        )
        if role == "read_only":
            assert (outcome.outcome, outcome.error_code) == (
                "denied_permission",
                "forbidden",
            )
            continue
        assert outcome.outcome == "executed" and outcome.result is not None, role
        assert set(outcome.result) == {"due_day_id"}
        assert audit_entry_of(outcome).association_id == association_id
        expected.append((association_id, due_date, "staff", world.actors[role].id))
        assert due_days_of(bill_id) == expected, role
    by_system = run_command(
        RECORD,
        {"bill_id": str(bill_id), "due_date": "2025-03-30"},
        system_actor(world.company.id),
    )
    assert by_system.outcome == "executed"
    expected.append((association_id, "2025-03-30", "system", None))
    assert due_days_of(bill_id) == expected
    assert len(expected) == 4
    assert (
        post_command(
            world.client("read_only"),
            RECORD,
            {"bill_id": str(bill_id), "due_date": "2025-03-30"},
        ).status_code
        == 403
    )

    # A day before the invoice day is refused, in process and over HTTP,
    # and stores nothing but the audit entry of each call.
    accountants_client = world.client("accountant")
    set_company(world.company.id)
    counts = table_counts()
    early = {"bill_id": str(bill_id), "due_date": "2025-03-09"}
    refused = run_command(RECORD, early, admin)
    assert (refused.outcome, refused.error_code) == (
        "rejected_invalid",
        "due_before_invoice",
    )
    response = post_command(accountants_client, RECORD, early)
    assert (response.status_code, response.json()["error_code"]) == (
        409,
        "due_before_invoice",
    )
    set_company(world.company.id)
    assert due_days_of(bill_id) == expected
    assert table_counts() == {**counts, "audit_entry": counts["audit_entry"] + 2}
    # A payload outside its rules, and a bill that is none.
    for payload, code in (
        ({"bill_id": str(bill_id), "due_date": "2025-02-30"}, "validation_error"),
        ({"bill_id": str(bill_id), "due_date": "soon"}, "validation_error"),
        ({"bill_id": str(bill_id)}, "validation_error"),
        (
            {"bill_id": str(bill_id), "due_date": "2025-03-30", "terms": 15},
            "validation_error",
        ),
        ({"bill_id": str(uuid4()), "due_date": "2025-03-30"}, "not_found"),
    ):
        outcome = run_command(RECORD, payload, admin)
        assert (outcome.outcome, outcome.error_code) == ("rejected_invalid", code)
    assert due_days_of(bill_id) == expected
    # The invoice day itself is taken, over HTTP as in process.
    on_the_day = post_command(
        world.client("manager"),
        RECORD,
        {"bill_id": str(bill_id), "due_date": "2025-03-10"},
    )
    assert on_the_day.status_code == 200, on_the_day.content
    assert on_the_day.json()["outcome"] == "executed"
    set_company(world.company.id)
    expected.append((association_id, "2025-03-10", "staff", world.actors["manager"].id))
    assert due_days_of(bill_id) == expected

    # A bill in any state takes one: open, approved, paid, and one whose
    # month is closed, since nothing is posted.
    approved = new_bill(admin, books, vendor_id, 1_200, "2025-03-02")
    paid = new_bill(admin, books, vendor_id, 1_300, "2025-03-03")
    in_january = new_bill(admin, books, vendor_id, 1_400, "2025-01-15")
    approve(world.actors["manager"], approved, "2025-03-05")
    approve(world.actors["manager"], paid, "2025-03-05")
    pay_bill(world.actors["accountant"], paid, "2025-03-06", 1_300)
    executed(
        "close_period",
        {"association_id": str(association_id), "period": "2025-01"},
        admin,
    )
    ((january,),) = run_sql(
        "SELECT status FROM ledger_period WHERE association_id = %s "
        "AND first_day = DATE '2025-01-01'",
        [association_id],
    )
    assert january == "closed"
    for label, one, due_date in (
        ("approved", approved, "2025-03-17"),
        ("paid", paid, "2025-03-18"),
        ("in a closed month", in_january, "2025-01-30"),
    ):
        give(world.actors["accountant"], one, due_date)
        assert due_days_of(one) == [
            (association_id, due_date, "staff", world.actors["accountant"].id)
        ], label

    # An agent's call at the default level is a proposal and stores no
    # row; approved by a staff member, the row is stored with that member.
    agents_bill = new_bill(admin, books, vendor_id, 1_500, "2025-03-04")
    proposed = run_command(
        RECORD, {"bill_id": str(agents_bill), "due_date": "2025-03-19"}, world.agent
    )
    assert proposed.outcome == "proposed" and proposed.result is not None
    assert due_days_of(agents_bill) == []
    proposal = Proposal.objects.get(pk=proposed.result["proposal_id"])
    assert (proposal.command_name, proposal.status, proposal.association_id) == (
        RECORD,
        "pending",
        association_id,
    )
    assert proposal.payload == {"bill_id": str(agents_bill), "due_date": "2025-03-19"}
    carried_out = executed(
        "approve_proposal",
        {"proposal_id": str(proposal.id)},
        world.actors["accountant"],
    )
    assert set(carried_out["result"]) == {"due_day_id"}
    assert due_days_of(agents_bill) == [
        (association_id, "2025-03-19", "staff", world.actors["accountant"].id)
    ]


# --- W1-13: nothing stored changes ---------------------------------------------------

# The tables that hold a bill, what it posted and what became of it.
AS_THEY_WERE = (
    "vendor_bill",
    "journal_entry",
    "journal_line",
    "vendor_bill_approval",
    "vendor_payment",
    "period_balance",
)


@pytest.mark.django_db
def test_recording_a_due_day_changes_nothing_else(world: World) -> None:
    """protects=W1-13 and ledger rule 4: a due day is a row of its own;
    no bill, no entry, no line, no approval, no payment and no stored
    balance is changed by it, and nothing is posted;
    fails_when=after a due day is recorded for a bill that is open,
    approved or paid, a row of one of the six tables reads otherwise than
    it read, or the tables' counts differ by anything but one row of the
    new table, one stored result and one audit entry;
    no_claim=company A as the fixture leaves it, whose second association
    has a closed month with its stored balances, and twelve bills more.
    """
    books, made = _bills_with_due_days(world)
    set_company(world.company.id)
    rows = table_rows()
    assert all(rows[table] for table in AS_THEY_WERE)
    assert len(rows["vendor_bill"]) == 13
    for name in ("open, no row", "approved, one row", "paid, the later the later"):
        before = table_counts()
        give(world.actors["accountant"], made[name].id, "2025-06-30")
        after = table_rows()
        for table in AS_THEY_WERE:
            assert after[table] == rows[table], (name, table)
        assert table_counts() == {
            **before,
            TABLE: before[TABLE] + 1,
            "command_result": before["command_result"] + 1,
            "audit_entry": before["audit_entry"] + 1,
        }, name
        # Every other table reads as it read, too.
        changed = {table for table in rows if after[table] != rows[table]}
        assert changed == {TABLE, "command_result", "audit_entry"}, name
        rows = after
    assert books.association_id != world.association_id


# --- W1-14: the rule ------------------------------------------------------------------


def test_the_rule() -> None:
    """protects=W1-14: a bill's due day is the day stored for it, and
    where none is stored its invoice day plus thirty days; and a bill is
    overdue when it waits and the day is after its due day;
    fails_when=the default is another number of days, a month's end or a
    leap day is counted wrongly, a stored day does not stand over the
    default, a sum past the last day a date holds is not that last day, a
    bill is overdue on its due day or before it, or a paid bill is ever
    overdue;
    no_claim=the days written out here; the statement's half of the rule
    is held to this one by `test_every_reader_asks_the_one_rule`.
    """
    assert due.DEFAULT_TERMS_DAYS == 30
    assert due.LAST_DAY == datetime.date(9999, 12, 31)
    # With no stored day: the invoice day plus thirty, written out.
    for invoice_date, wanted in (
        ("2025-01-20", "2025-02-19"),
        ("2025-03-01", "2025-03-31"),
        # Across a month's end.
        ("2025-01-31", "2025-03-02"),
        ("2025-04-15", "2025-05-15"),
        ("2025-12-15", "2026-01-14"),
        # Across a leap day, and onto one.
        ("2024-02-01", "2024-03-02"),
        ("2024-01-30", "2024-02-29"),
        ("2025-02-01", "2025-03-03"),
        # Up to the last day a date can hold, and no further.
        ("9999-12-01", "9999-12-31"),
        ("9999-12-02", "9999-12-31"),
        ("9999-12-15", "9999-12-31"),
        ("9999-12-31", "9999-12-31"),
    ):
        assert due.due_day(day(invoice_date), None) == day(wanted), invoice_date
    # With a stored day: that day, whatever the default would be.
    for stored in ("2025-01-20", "2025-02-04", "2025-02-19", "2025-06-30"):
        assert due.due_day(day("2025-01-20"), day(stored)) == day(stored)
    assert due.due_day(day("9999-12-15"), day("9999-12-20")) == day("9999-12-20")

    # Overdue: it waits, and the day is after its due day.
    due_on = day("2025-03-31")
    for status in ("open", "approved"):
        assert due.is_overdue(status, due_on, day("2025-04-01")) is True, status
        assert due.is_overdue(status, due_on, day("2026-12-15")) is True, status
        assert due.is_overdue(status, due_on, day("2025-03-31")) is False, status
        assert due.is_overdue(status, due_on, day("2025-03-30")) is False, status
        assert due.is_overdue(status, due_on, day("2025-01-01")) is False, status
    for on in ("2025-03-30", "2025-03-31", "2025-04-01", "2026-12-15"):
        assert due.is_overdue("paid", due_on, day(on)) is False, on


# --- W1-15: one rule, one place, and every reader held to it --------------------


def _by_the_statement(association_id: UUID) -> dict[UUID, tuple[Any, Any]]:
    """Each bill's due day and whether it is stored, by the rule's parts
    in a statement of the test's own."""
    rows = run_sql(
        f"SELECT b.id, {due.bill_due_sql()}, {due.bill_due_stored_sql()} "
        f"FROM vendor_bill b {due.BILL_DUE_JOIN} WHERE b.association_id = %s",
        [association_id],
    )
    return {bill_id: (due_date, stored) for bill_id, due_date, stored in rows}


def _overdue_by_the_statement(association_id: UUID, on: str) -> set[UUID]:
    """The bills the rule's condition selects for a day, in a statement of
    the test's own with the joins of a bill's state."""
    rows = run_sql(
        f"SELECT b.id FROM vendor_bill b {BILL_STATUS_JOINS} {due.BILL_DUE_JOIN} "
        f"WHERE b.association_id = %s{due.bill_overdue_sql()}",
        [association_id, on],
    )
    return {bill_id for (bill_id,) in rows}


def _recorded_last(association_id: UUID) -> dict[UUID, datetime.date]:
    """The day of the row recorded last for each bill that has one: the
    row with the greatest id."""
    last: dict[UUID, datetime.date] = {}
    for bill_id, due_date in run_sql(
        f"SELECT bill_id, due_date FROM {TABLE} WHERE association_id = %s ORDER BY id",
        [association_id],
    ):
        last[bill_id] = due_date
    return last


def _lines(client: ApiClient, association_id: UUID) -> dict[str, Any]:
    """The queue's two lines of bills for one association, by kind."""
    body = queue(client, association_id=str(association_id))
    lines = {}
    for kind in ("bill_to_approve", "bill_to_pay"):
        (lines[kind],) = items_of(body, kind)
    return lines


def _whole_words(source: str, word: str) -> int:
    return len(re.findall(rf"\b{re.escape(word)}\b", source))


def _imported_names(tree: ast.AST) -> list[tuple[str, str]]:
    """Every (module, name) a syntax tree imports, a module imported whole
    as (module, "")."""
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            found += [(node.module or "", alias.name) for alias in node.names]
        if isinstance(node, ast.Import):
            found += [(alias.name, "") for alias in node.names]
    return found


RULE_NAMES = ("bill_due_sql", "bill_due_stored_sql", "bill_overdue_sql")


@pytest.mark.django_db
def test_every_reader_asks_the_one_rule(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=W1-15, due-day rules 1 and 7 and work rule 2: a bill's due
    day has one rule in one place, the row recorded last stands, and the
    bills list, the summary and Work's queue all ask the rule there, on
    the module, when a request is answered; and no command of the ledger
    reads a due day;
    fails_when=for a bill in any state and with none, one or two rows the
    list's due day, the statement's and `due_day` of the row recorded last
    differ; the row with the latest day stands and not the row recorded
    last; the summary's overdue bills, those the condition selects and
    those `is_overdue` keeps differ for a day; a line of the queue holds
    another day than the earliest of its bills'; one of the three readers
    does not follow `bill_due_sql` replaced once on the module; a file of
    the server outside the four names the table or its model, a file
    outside the two names the setting, a file imports one of the three
    functions by name, or a command of the ledger imports the module;
    no_claim=twelve bills of one association; the function put in the
    rule's place answers one fixed day, and what the real one answers is
    held by the first half of this test and by `test_the_rule`.
    """
    books, made = _bills_with_due_days(world)
    association_id = books.association_id
    client = world.client("read_only")
    set_company(world.company.id)

    # Each bill's due day, three ways, and by hand.
    by_statement = _by_the_statement(association_id)
    recorded_last = _recorded_last(association_id)
    listed = {item["id"]: item for item in _listed(client, association_id)}
    assert len(listed) == len(made) == 12
    for name, bill in made.items():
        item = listed[str(bill.id)]
        assert item["status"] == bill.status, name
        by_function = due.due_day(day(bill.invoice_date), recorded_last.get(bill.id))
        assert (
            item["due_date"],
            by_statement[bill.id][0].isoformat(),
            by_function.isoformat(),
        ) == (bill.due,) * 3, name
        assert (item["due_stored"], by_statement[bill.id][1]) == (
            bill.stored,
            bill.stored,
        ), name
        # The row recorded last is the one the test recorded last.
        assert recorded_last.get(bill.id) == (
            day(bill.given[-1]) if bill.given else None
        ), name
    # Under a status the list gives the same days.
    for status in ("waiting", "open", "approved", "paid"):
        for item in _listed(client, association_id, status=status):
            assert item["due_date"] == listed[item["id"]]["due_date"], status

    # What is overdue on a day, three ways: the summary's figure, the
    # bills the condition selects, and those the function keeps. Tried on
    # every due day there is, the day before it and the day after.
    days = sorted(
        {
            (day(bill.due) + datetime.timedelta(days=offset)).isoformat()
            for bill in made.values()
            for offset in (-1, 0, 1)
        }
    )
    counted = set()
    for on in days:
        kept = {
            bill.id
            for bill in made.values()
            if due.is_overdue(bill.status, day(bill.due), day(on))
        }
        assert _overdue_by_the_statement(association_id, on) == kept, on
        summary = _get(client, _summary_url(association_id), on=on)
        assert summary["overdue"] == {
            "count": len(kept),
            "amount_cents": sum(
                bill.amount_cents for bill in made.values() if bill.id in kept
            ),
        }, on
        counted.add(len(kept))
    # From none to every bill that waits.
    assert counted == set(range(9))

    # The queue's line holds the earliest of its bills' days.
    lines = _lines(client, association_id)
    for kind, status in (("bill_to_approve", "open"), ("bill_to_pay", "approved")):
        of_line = [bill for bill in made.values() if bill.status == status]
        assert len(of_line) == 4
        assert lines[kind]["due"] == min(bill.due for bill in of_line), kind
        assert lines[kind]["due"] != max(bill.due for bill in of_line), kind
        assert lines[kind]["count"] == 4
        assert lines[kind]["total_cents"] == sum(bill.amount_cents for bill in of_line)
    assert (lines["bill_to_approve"]["due"], lines["bill_to_pay"]["due"]) == (
        "2025-03-05",
        "2025-03-08",
    )

    # One replacement reaches every reader: `bill_due_sql` replaced once,
    # on the module and nowhere else, by a function that answers one day.
    waiting_before = [
        item["id"] for item in _listed(client, association_id, status="waiting")
    ]
    monkeypatch.setattr(due, "bill_due_sql", lambda: "DATE '2030-06-15'")
    replaced = _listed(client, association_id)
    assert {item["due_date"] for item in replaced} == {"2030-06-15"}
    # The order under a status that waits follows it: every day is one, so
    # the bills stand by their ids.
    waiting = _listed(client, association_id, status="waiting")
    assert [item["id"] for item in waiting] == sorted(
        str(bill.id) for bill in made.values() if bill.status != "paid"
    )
    assert [item["id"] for item in waiting] != waiting_before
    assert {item["due_date"] for item in waiting} == {"2030-06-15"}
    # The summary's figure follows it: nothing is overdue on that day, and
    # every bill that waits the day after.
    waits = [bill for bill in made.values() if bill.status != "paid"]
    assert _get(client, _summary_url(association_id), on="2030-06-15")["overdue"] == {
        "count": 0,
        "amount_cents": 0,
    }
    assert _get(client, _summary_url(association_id), on="2030-06-16")["overdue"] == {
        "count": 8,
        "amount_cents": sum(bill.amount_cents for bill in waits),
    }
    # And the queue's lines.
    assert {line["due"] for line in _lines(client, association_id).values()} == {
        "2030-06-15"
    }
    monkeypatch.undo()
    assert [
        item["id"] for item in _listed(client, association_id, status="waiting")
    ] == waiting_before

    # The condition is made of what waits and of the due day, both read
    # when it is asked, and of no condition of its own.
    assert due.bill_overdue_sql() == f"{BILL_WAITING_SQL} AND {due.bill_due_sql()} < %s"

    # The sources: every file under server/ but the tests, which are the
    # folders named `tests` and conftest.py.
    sources = {
        path.relative_to(SERVER).as_posix(): path.read_text()
        for path in sorted(SERVER.rglob("*.py"))
        if "tests" not in path.relative_to(SERVER).parts and path.name != "conftest.py"
    }
    assert len(sources) > 150
    table_files = {
        "ledger/due.py",
        "ledger/models.py",
        "ledger/commands/record_vendor_bill_due_day.py",
        "ledger/migrations/0008_bill_due_day.py",
    }
    assert {
        name
        for name, source in sources.items()
        if _whole_words(source, TABLE) or _whole_words(source, "VendorBillDueDay")
    } == table_files
    # The command's name, which holds the table's, is no such word.
    assert _whole_words(f"{RECORD} = 1", TABLE) == 0
    assert _whole_words(f"FROM {TABLE} dd", TABLE) == 1
    assert {
        name
        for name, source in sources.items()
        if _whole_words(source, "DEFAULT_TERMS_DAYS")
    } == {"ledger/due.py", "agents/api.py"}
    readers = {"ledger/api.py", "work/items.py"}
    for name, source in sources.items():
        imported = _imported_names(ast.parse(source))
        # No file imports one of the three by name: each asks the module.
        assert [pair for pair in imported if pair[1] in RULE_NAMES] == [], name
        uses = [word for word in RULE_NAMES if _whole_words(source, word)]
        if name == "ledger/due.py":
            assert uses == list(RULE_NAMES)
        elif name in readers:
            assert uses, name
            for word in uses:
                # Every use is a call on the module.
                assert _whole_words(source, word) == source.count(f"due.{word}("), (
                    name,
                    word,
                )
            assert ("ledger", "due") in imported, name
        else:
            assert uses == [], name
        # A due day marks and never blocks: no command reads the rule.
        if "/commands/" in name:
            assert ("ledger", "due") not in imported, name
            assert not any(module == "ledger.due" for module, _ in imported), name
    # The list and the summary ask all three, and the queue the day.
    for word in RULE_NAMES:
        assert f"due.{word}(" in sources["ledger/api.py"], word
    assert "due.bill_due_sql(" in sources["work/items.py"]
    # The by-hand form's reading sends the setting on, read on the module.
    assert "due.DEFAULT_TERMS_DAYS" in sources["agents/api.py"]
    assert ("ledger", "due") in _imported_names(ast.parse(sources["agents/api.py"]))


# --- W1-16: the bills list --------------------------------------------------------------


def _cursor(*parts: Any) -> str:
    """A cursor as the list writes one: the unpadded base64url of the
    compact JSON array of its parts."""
    raw = json.dumps(list(parts), separators=(",", ":"))
    return base64.urlsafe_b64encode(raw.encode()).rstrip(b"=").decode()


def _statements(client: ApiClient, url: str, **query: Any) -> tuple[Any, list[str]]:
    """What a request answers, and every statement it sent."""
    with CaptureQueriesContext(connection) as captured:
        body = _get(client, url, **query)
    every = [entry["sql"] for entry in captured.captured_queries]
    written = [sql for sql in every if sql.lstrip().upper().startswith(CHANGING)]
    # The session is the only thing a read may touch.
    assert all("django_session" in sql for sql in written), written
    return body, every


def _naming_bills(every: list[str]) -> list[str]:
    return [sql for sql in every if "vendor_bill" in sql]


@pytest.mark.django_db
def test_what_is_due_first_stands_first(world: World) -> None:
    """protects=W1-16 and due-day rule 6: the bills that wait stand by due
    day, the earliest first, and every other list stands as it stood;
    fails_when=an item lacks `due_date` or `due_stored`; under `waiting`,
    `open` or `approved` a later due day stands before an earlier one, two
    bills of one day stand in another order than the smaller id first, or
    a bill given an early due day does not stand first; under `paid` or
    with no status the order is anything but the newest invoice first; a
    page of one bill under `waiting` gives a bill twice or misses one, or
    a cursor follows the last; a cursor of the one order is taken by the
    other; or a request sends more than one statement that names a bill,
    or with `on` more than one more;
    no_claim=nine bills of one association and one vendor; the days are
    written out here.
    """
    admin = world.admin
    manager, accountant = world.actors["manager"], world.actors["accountant"]
    books = new_books(admin, operating=1_000_000)
    association_id = books.association_id
    vendor_id = new_vendor(admin)

    def bill(invoice_date: str, cents: int) -> UUID:
        return new_bill(admin, books, vendor_id, cents, invoice_date)

    # The names say where each stands under `waiting`, from 1.
    third = bill("2025-03-01", 1_100)  # open, due 2025-03-31 by the default
    fourth = bill("2025-03-01", 1_200)  # approved, the same day: the larger id
    paid_old = bill("2025-03-02", 1_300)
    fifth = bill("2025-03-05", 1_400)  # approved, due 2025-04-04
    second = bill("2025-03-10", 1_500)  # open, given 2025-03-25
    paid_new = bill("2025-03-11", 1_600)
    sixth = bill("2025-03-12", 1_700)  # open, given 2025-06-30: the last
    first = bill("2025-03-20", 1_800)  # the newest invoice, given its own day
    paid_given = bill("2025-03-04", 1_900)  # paid, given 2025-03-05
    for one in (fourth, fifth, paid_old, paid_new, paid_given):
        approve(manager, one, "2025-03-21")
    for one, cents in ((paid_old, 1_300), (paid_new, 1_600), (paid_given, 1_900)):
        pay_bill(accountant, one, "2025-03-22", cents)
    give(admin, second, "2025-03-25")
    give(admin, sixth, "2025-06-30")
    give(admin, first, "2025-03-20")
    give(admin, paid_given, "2025-03-05")
    assert third < fourth
    client = world.client("read_only")

    def ids(**query: Any) -> list[str]:
        return [item["id"] for item in _listed(client, association_id, **query)]

    # Every item holds its due day and whether it is stored.
    everything = _listed(client, association_id)
    assert len(everything) == 9
    wanted = {
        first: ("2025-03-20", True),
        second: ("2025-03-25", True),
        third: ("2025-03-31", False),
        fourth: ("2025-03-31", False),
        fifth: ("2025-04-04", False),
        sixth: ("2025-06-30", True),
        paid_old: ("2025-04-01", False),
        paid_new: ("2025-04-10", False),
        paid_given: ("2025-03-05", True),
    }
    assert {
        UUID(item["id"]): (item["due_date"], item["due_stored"]) for item in everything
    } == wanted
    for item in everything:
        assert list(item)[3:6] == ["invoice_date", "due_date", "due_stored"]

    # Under a status that waits: by due day, the earliest first, and two
    # of one day by id, the smallest first. The bill given an early due
    # day by the command stands first though its invoice is the newest,
    # and the one given the latest day stands last though two invoices
    # are older than its own.
    waiting = [first, second, third, fourth, fifth, sixth]
    assert ids(status="waiting") == [str(one) for one in waiting]
    assert ids(status="open") == [str(one) for one in (first, second, third, sixth)]
    assert ids(status="approved") == [str(fourth), str(fifth)]
    # Under `paid` and with no status the order is the one it was: the
    # newest invoice first, and of one day the larger id first.
    assert ids(status="paid") == [str(paid_new), str(paid_given), str(paid_old)]
    assert ids() == [
        str(one)
        for one in (
            first,
            sixth,
            paid_new,
            second,
            fifth,
            paid_given,
            paid_old,
            fourth,
            third,
        )
    ]

    # Under `waiting` with one bill to a page every bill comes once, and
    # no cursor follows the last. The cursor is the array of the mark, the
    # day and the id.
    seen: list[str] = []
    cursor: str | None = None
    for place, one in enumerate(waiting):
        of_one: Json = {"status": "waiting", "limit": 1}
        if cursor is not None:
            of_one["cursor"] = cursor
        page = _get(client, _list_url(association_id), **of_one)
        assert [item["id"] for item in page["items"]] == [str(one)], place
        seen.append(page["items"][0]["id"])
        cursor = page["next_cursor"]
        if place < len(waiting) - 1:
            assert cursor == _cursor("due", wanted[one][0], str(one)), place
    assert cursor is None
    assert seen == [str(one) for one in waiting]
    for size in (2, 3, 4, 5, 6, 7):
        assert ids(status="waiting", limit=size) == [str(one) for one in waiting]
    assert ids(status="open", limit=1) == [
        str(one) for one in (first, second, third, sixth)
    ]
    assert ids(limit=2) == ids()
    assert ids(status="paid", limit=1) == [
        str(paid_new),
        str(paid_given),
        str(paid_old),
    ]

    # A cursor of the other order answers 422, both ways.
    by_due = _get(client, _list_url(association_id), status="waiting", limit=1)[
        "next_cursor"
    ]
    by_invoice = _get(client, _list_url(association_id), limit=1)["next_cursor"]
    assert by_due == _cursor("due", "2025-03-20", str(first))
    assert by_invoice == _cursor("2025-03-20", str(first))
    refusals: tuple[Json, ...] = (
        {"cursor": by_due},
        {"cursor": by_due, "status": "paid"},
        {"cursor": by_invoice, "status": "waiting"},
        {"cursor": by_invoice, "status": "open"},
        {"cursor": by_invoice, "status": "approved"},
        # Three parts that are not the order's own.
        {"cursor": _cursor("then", "2025-03-20", str(first)), "status": "waiting"},
        {"cursor": _cursor("due", "no day", str(first)), "status": "waiting"},
        {"cursor": _cursor("due", "2025-03-20", "no id"), "status": "waiting"},
        {"cursor": "not-a-cursor", "status": "waiting"},
    )
    for refusal in refusals:
        response = client.get(_list_url(association_id), refusal)
        assert response.status_code == 422, refusal
    # Each is taken by its own order.
    taken: tuple[Json, ...] = (
        {"cursor": by_due, "status": "open"},
        {"cursor": by_due, "status": "approved"},
        {"cursor": by_invoice},
        {"cursor": by_invoice, "status": "paid"},
    )
    for own in taken:
        assert client.get(_list_url(association_id), own).status_code == 200, own

    # One statement names a bill for a request, with a status that waits
    # and without; with `on`, one more reads the vendors' standing.
    url = _list_url(association_id)
    counts = {}
    requests: tuple[tuple[str, Json], ...] = (
        ("none", {}),
        ("waiting", {"status": "waiting"}),
        ("open", {"status": "open"}),
        ("paid", {"status": "paid"}),
        ("a page of two", {"status": "waiting", "limit": 2}),
        ("a later page", {"status": "waiting", "limit": 2, "cursor": by_due}),
    )
    for label, request in requests:
        _, sent = _statements(client, url, **request)
        (statement,) = _naming_bills(sent)
        # The one statement holds the rule's join, and reads the table of
        # the due days there and nowhere else.
        assert due.BILL_DUE_JOIN.strip() in statement, label
        assert statement.count(TABLE) == 1, label
        counts[label] = len(sent)
        _, with_day = _statements(client, url, on="2026-12-15", **request)
        assert len(_naming_bills(with_day)) == 1, label
        assert len(with_day) == len(sent) + 1, label
        assert sum(1 for sql in with_day if "vendor_tax_form" in sql) == 1, label
    assert len(set(counts.values())) == 1, counts


# --- W1-17: the summary -----------------------------------------------------------------


@pytest.mark.django_db
def test_the_summary_counts_what_is_overdue(
    world: World, api_client: ApiClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=W1-17 and Bills page rule 7: the summary's fourth figure
    is the bills that wait whose due day is before the day the request
    hands in, and with no day it is null and the summary is as it was;
    fails_when=without `on` the figure is anything but null or one of the
    three figures moves; with `on` a bill due on that day is counted, a
    paid bill past its day is counted, the default decides over a stored
    day, or the count or the sum is not that of the bills written out
    here; a day that is no day is answered; the summary sends more than
    one statement that names a bill, or more statements for three hundred
    bills more; a figure a browser would not read exactly is sent; a role
    is refused, or a request with no session is answered;
    no_claim=six bills of one association and then three hundred more,
    written by raw SQL as the command writes them; how long the statement
    takes is not measured here.
    """
    admin = world.admin
    manager, accountant = world.actors["manager"], world.actors["accountant"]
    books = new_books(admin, operating=1_000_000)
    association_id = books.association_id
    vendor_id = new_vendor(admin)
    # Six bills. The first four wait.
    new_bill(admin, books, vendor_id, 1_001, "2025-03-01")  # by the default, 03-31
    approved = new_bill(admin, books, vendor_id, 2_002, "2025-03-02")  # 04-01
    given_early = new_bill(admin, books, vendor_id, 3_003, "2025-03-20")  # 03-25
    given_late = new_bill(admin, books, vendor_id, 4_004, "2025-02-01")  # 05-15
    paid = new_bill(admin, books, vendor_id, 5_005, "2025-02-10")  # 03-12, paid
    paid_given = new_bill(admin, books, vendor_id, 6_006, "2025-02-11")  # 02-20
    for one in (approved, paid, paid_given):
        approve(manager, one, "2025-03-05")
    pay_bill(accountant, paid, "2025-03-06", 5_005)
    pay_bill(accountant, paid_given, "2025-03-06", 6_006)
    give(admin, given_early, "2025-03-25")
    give(admin, given_late, "2025-05-15")
    give(admin, paid_given, "2025-02-20")
    url = _summary_url(association_id)
    client = world.client("read_only")

    three = {
        "open": {"count": 3, "amount_cents": 1_001 + 3_003 + 4_004},
        "approved": {"count": 1, "amount_cents": 2_002},
        "waiting": {"count": 4, "amount_cents": 1_001 + 2_002 + 3_003 + 4_004},
    }
    # Without `on`: no figure of what is overdue, and the three of before.
    assert _get(client, url) == {**three, "overdue": None}

    def overdue(on: str) -> Json:
        body = _get(client, url, on=on)
        assert set(body) == {"open", "approved", "waiting", "overdue"}
        # The three figures are as they are, with a day and without.
        assert {name: body[name] for name in three} == three, on
        figure: Json = body["overdue"]
        return figure

    def figure(*cents: int) -> Json:
        return {"count": len(cents), "amount_cents": sum(cents)}

    # Before every due day nothing is overdue, though two paid bills are
    # past their days.
    assert overdue("2025-03-25") == figure()
    # The day after a stored day: that bill alone, whose default day,
    # 2025-04-19, is still to come. A stored day decides over the default.
    assert overdue("2025-03-26") == figure(3_003)
    # A bill due on the day is not counted, and is the day after.
    assert overdue("2025-03-31") == figure(3_003)
    assert overdue("2025-04-01") == figure(3_003, 1_001)
    assert overdue("2025-04-02") == figure(3_003, 1_001, 2_002)
    # The bill given a later day than its default, 2025-03-03, waits for
    # the stored one.
    assert overdue("2025-05-15") == figure(3_003, 1_001, 2_002)
    assert overdue("2025-05-16") == figure(3_003, 1_001, 2_002, 4_004)
    # Long after, the paid bills are still not counted.
    assert overdue("2026-12-15") == three["waiting"]

    # A day that is no day answers 422.
    for on in ("2025-02-31", "tomorrow", "2025-3-1", "20250301"):
        assert client.get(url, {"on": on}).status_code == 422, on

    # Each of the four roles reads it; no session answers 401.
    assert api_client.get(url, {"on": "2025-04-02"}).status_code == 401
    assert api_client.get(url).status_code == 401
    for role in ROLES:
        assert _get(world.client(role), url, on="2025-04-02")["overdue"] == figure(
            3_003, 1_001, 2_002
        ), role

    # One statement names a bill, with `on` and without, and it reads no
    # date of today.

    def sent(**query: Any) -> list[str]:
        _, every = _statements(client, url, **query)
        for sql in every:
            lowered = sql.lower()
            assert "audit_entry" not in sql, sql
            for clock in ("current_date", "now(", "clock_timestamp"):
                assert clock not in lowered, sql
        return every

    without, with_day = sent(), sent(on="2025-04-02")
    assert len(_naming_bills(without)) == len(_naming_bills(with_day)) == 1
    assert len(without) == len(with_day)
    # Without a day the statement is the one it was: it does not look at
    # the table of the due days.
    assert TABLE not in _naming_bills(without)[0]
    assert _naming_bills(with_day)[0].count(TABLE) == 1
    # Three hundred more bills, open, a third of them given a due day:
    # still one statement, and as many statements in all.
    more = [
        raw_bill(books, vendor_id, "2025-03-10", 100 + number)[0]
        for number in range(300)
    ]
    for number, one in enumerate(more):
        if number % 3 == 0:
            give(admin, one, "2025-03-11")
    set_company(world.company.id)
    counts = table_counts()
    many, many_with_day = sent(), sent(on="2025-04-02")
    assert len(_naming_bills(many)) == len(_naming_bills(many_with_day)) == 1
    assert len(many) == len(without) and len(many_with_day) == len(with_day)
    # On 2025-04-02 the hundred given 2025-03-11 are overdue, and the two
    # hundred due 2025-04-09 by the default are not.
    given = [100 + number for number in range(300) if number % 3 == 0]
    assert len(given) == 100
    assert overdue_of(client, url, "2025-04-02") == figure(3_003, 1_001, 2_002, *given)
    assert overdue_of(client, url, "2025-04-09") == figure(3_003, 1_001, 2_002, *given)
    assert overdue_of(client, url, "2025-04-10") == figure(
        3_003, 1_001, 2_002, *(100 + number for number in range(300))
    )
    set_company(world.company.id)
    assert table_counts() == counts

    # With the function that reads the row replaced, a sum above
    # MAX_SAFE_CENTS answers 500: in the overdue figure as in the others.
    answer = [BillSummaryRow(1, MAX_SAFE_CENTS, 0, 0, 1, MAX_SAFE_CENTS)]
    asked: list[tuple[Any, ...]] = []

    def replaced(*arguments: Any) -> BillSummaryRow:
        asked.append(arguments)
        return answer[0]

    monkeypatch.setattr(ledger_api, "bill_summary_row", replaced)
    assert _get(client, url, on="2025-04-02") == {
        "open": {"count": 1, "amount_cents": 9007199254740991},
        "approved": {"count": 0, "amount_cents": 0},
        "waiting": {"count": 1, "amount_cents": 9007199254740991},
        "overdue": {"count": 1, "amount_cents": 9007199254740991},
    }
    for too_large in (
        BillSummaryRow(1, MAX_SAFE_CENTS + 1, 0, 0, 1, MAX_SAFE_CENTS + 1),
        # The figure of what is overdue alone, which no real row can hold.
        BillSummaryRow(1, 5, 0, 0, 1, MAX_SAFE_CENTS + 1),
    ):
        answer[0] = too_large
        response = client.get(url, {"on": "2025-04-02"})
        assert response.status_code == 500, too_large
        assert response.json() == TOO_LARGE
    # With a day the function is handed it, and with none the association
    # alone.
    answer[0] = BillSummaryRow(0, 0, 0, 0)
    assert _get(client, url)["overdue"] is None
    assert asked[0] == (association_id, datetime.date(2025, 4, 2))
    assert asked[-1] == (association_id,)


def overdue_of(client: ApiClient, url: str, on: str) -> Json:
    figure: Json = _get(client, url, on=on)["overdue"]
    return figure


# --- W1-18: no clock --------------------------------------------------------------------

# The names of `agents/api.py` that the questionnaires' two readings and
# the reading for the by-hand form are made of.
AGENTS_API_NAMES = (
    # The reading for the by-hand form.
    "BillOptionsParams",
    "BillOptionAccountOut",
    "BillOptionFundOut",
    "BillOptionAssociationOut",
    "BillOptionVendorOut",
    "BillOptionsOut",
    "get_bill_options",
    # The questionnaires' list.
    "QuestionnaireListParams",
    "QuestionnaireUnitOut",
    "QuestionnaireItemOut",
    "QuestionnairePage",
    "questionnaire_status",
    "_of_status",
    "questionnaires_not_finished",
    "_CURSOR_TIME",
    "encode_due_cursor",
    "decode_due_cursor",
    "page_due_first",
    "list_lender_questionnaires",
    # One questionnaire.
    "QuestionnaireContactOut",
    "QuestionnaireDetailOut",
    "_month",
    "_Sources",
    "_draft_answers",
    "_sheet_answers",
    "get_lender_questionnaire",
)


# The bare names a clock can be called or imported by.
CLOCKS = ("now", "today", "localdate", "utcnow", "localtime")


def _clock_names(tree: ast.AST) -> list[str]:
    """Every name on a syntax tree that reads a date of today:
    `date.today`, `datetime.now`, `timezone.now` and their like as
    attributes, a clock called or imported by its bare name, and the
    modules a clock comes from. A local that is only named `now`, as the
    figure a data sheet gives now is in `_draft_answers`, reads no clock:
    a bare name counts where it is called or imported."""
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            name = ast.unparse(node)
            if name.endswith(tuple(f".{clock}" for clock in CLOCKS)):
                found.append(name)
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in CLOCKS
        ):
            found.append(f"{node.func.id}()")
        if isinstance(node, ast.ImportFrom):
            if node.module in ("time", "django.utils"):
                found.append(f"from {node.module}")
            found += [
                f"from {node.module} import {alias.name}"
                for alias in node.names
                if alias.name in (*CLOCKS, "timezone")
            ]
        if isinstance(node, ast.Import):
            found += [alias.name for alias in node.names if alias.name == "time"]
    return found


@pytest.mark.django_db
def test_no_reading_reads_a_date_of_today(world: World) -> None:
    """protects=W1-18, due-day rule 4 and Bills page rule 7: a due day,
    what is overdue and every order of this piece come from the stored
    days and the day a request hands in, and from no clock;
    fails_when=the rule's module, the ledger's readings, Work's two
    modules, or the parts of `agents/api.py` the questionnaires' two
    readings and the by-hand form's reading are made of name a date of
    today; or a statement the bills list, the summary, the questionnaires'
    list or the queue sends asks the database for one;
    no_claim=the names and the words listed here; the session's own
    statements are read too, and hold none of the words.
    """
    for module in (due, ledger_api, work_items, work_api):
        path = module.__file__
        assert path is not None
        assert _clock_names(ast.parse(Path(path).read_text())) == [], path
    # The parts of agents/api.py, by name.
    path = agents_api.__file__
    assert path is not None
    tree = ast.parse(Path(path).read_text())
    parts = [
        node
        for node in tree.body
        if (
            isinstance(node, ast.FunctionDef | ast.ClassDef)
            and node.name in AGENTS_API_NAMES
        )
        or (
            isinstance(node, ast.Assign)
            and any(ast.unparse(target) in AGENTS_API_NAMES for target in node.targets)
        )
    ]
    assert len(parts) == len(AGENTS_API_NAMES)
    for part in parts:
        assert _clock_names(part) == []
    # The check sees each form, and takes no local's name for a clock.
    for line in (
        "day = datetime.date.today()",
        "day = date.today()",
        "moment = datetime.datetime.now()",
        "moment = timezone.now()",
        "moment = now()",
        "day = localdate()",
        "from django.utils import timezone",
        "from django.utils.timezone import now",
        "from datetime import timezone",
        "import time",
    ):
        assert _clock_names(ast.parse(line)) != [], line
    for line in (
        "now = sheet.get(name)\nchanged = now is None or now.value != value",
        "day = proposal.created_at.astimezone(datetime.UTC).date()",
    ):
        assert _clock_names(ast.parse(line)) == [], line

    # No statement the four readings send asks the database for the time.
    books, made = _bills_with_due_days(world)
    association_id = books.association_id
    client = world.client("accountant")
    cursor = _get(client, _list_url(association_id), status="waiting", limit=2)[
        "next_cursor"
    ]
    questionnaires = "/api/lender-questionnaires"
    with CaptureQueriesContext(connection) as captured:
        for query in (
            {},
            {"status": "waiting"},
            {"status": "open", "on": "2026-12-15"},
            {"status": "paid"},
            {"status": "waiting", "limit": 2, "cursor": cursor},
        ):
            _get(client, _list_url(association_id), **query)
        _get(client, _summary_url(association_id))
        _get(client, _summary_url(association_id), on="2026-12-15")
        for query in ({}, {"status": "waiting"}, {"status": "new"}):
            _get(client, questionnaires, **query)
        _get(client, "/api/work/queue", scope="all")
        _get(client, "/api/work/queue", association_id=str(association_id))
        _get(client, "/api/bill-options", on="2026-12-15")
    statements = [entry["sql"] for entry in captured.captured_queries]
    assert sum(1 for sql in statements if TABLE in sql) >= 9
    assert any("lender_questionnaire" in sql for sql in statements)
    assert any("return_by" in sql for sql in statements)
    for sql in statements:
        lowered = sql.lower()
        for clock in ("current_date", "now(", "clock_timestamp", "current_timestamp"):
            assert clock not in lowered, sql
    assert len(made) == 12


# --- W1-44: a day that is assumed says so --------------------------------------------


@pytest.mark.django_db
def test_an_assumed_day_says_so(world: World) -> None:
    """protects=W1-44 and due-day rule 10: the bills' reading says of each
    due day whether it is stored or the default, also where the two are
    one day;
    fails_when=a bill with no row reads `due_stored` true, a bill given by
    the command the very day the default gives reads false or another day,
    `bill_due_stored_sql()` says otherwise than the list for a bill, a
    bill given another day reads another day or false, or two bills of one
    due day stand under `waiting` in another order than by their ids;
    no_claim=three bills of one invoice day; the words a page writes for
    the two are web/src/pages/Bills.test.tsx's.
    """
    admin = world.admin
    books = new_books(admin, operating=1_000_000)
    association_id = books.association_id
    vendor_id = new_vendor(admin)
    assumed = new_bill(admin, books, vendor_id, 1_100, "2025-03-01")
    given_the_default = new_bill(admin, books, vendor_id, 1_200, "2025-03-01")
    given_another = new_bill(admin, books, vendor_id, 1_300, "2025-03-01")
    # The very day the default gives: the invoice day plus thirty.
    assert due.due_day(day("2025-03-01"), None) == day("2025-03-31")
    give(admin, given_the_default, "2025-03-31")
    give(admin, given_another, "2025-03-16")
    client = world.client("read_only")

    waiting = _listed(client, association_id, status="waiting")
    assert [
        (UUID(item["id"]), item["due_date"], item["due_stored"]) for item in waiting
    ] == [
        (given_another, "2025-03-16", True),
        # One day, by their ids: the one with no row was recorded first.
        (assumed, "2025-03-31", False),
        (given_the_default, "2025-03-31", True),
    ]
    assert assumed < given_the_default
    # With no status each reads the same.
    by_id = {UUID(item["id"]): item for item in _listed(client, association_id)}
    assert {
        bill_id: (item["due_date"], item["due_stored"])
        for bill_id, item in by_id.items()
    } == {
        assumed: ("2025-03-31", False),
        given_the_default: ("2025-03-31", True),
        given_another: ("2025-03-16", True),
    }
    # The rule's own word, in a statement of the test's own.
    set_company(world.company.id)
    assert _by_the_statement(association_id) == {
        assumed: (day("2025-03-31"), False),
        given_the_default: (day("2025-03-31"), True),
        given_another: (day("2025-03-16"), True),
    }
    # The fixture's own bill, which was given 2025-02-04, reads stored.
    (fixture_bill,) = _listed(client, world.association_id)
    assert (fixture_bill["due_date"], fixture_bill["due_stored"]) == (
        "2025-02-04",
        True,
    )
