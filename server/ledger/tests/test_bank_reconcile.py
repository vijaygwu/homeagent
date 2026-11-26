"""What reconcile_bank_account refuses when the matches or the bank account
were written around the commands, by raw SQL (L7-10): a match that is not
sound ends `bad_match` and names the line, and an opening balance that is
not the opening entry's ends `out_of_balance`. Each changes nothing.

And the rules of the bank check and of the link check that the eight kinds
of damage of L7-13 do not single out, each broken by rows the database
accepts and reported on its own.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from uuid import UUID

import pytest

from actions.tests.world import World, post_command, table_counts
from conftest import run_command
from ledger.bank import figures
from ledger.checks import bank_problems, document_link_problems
from ledger.models import BankAccount, BankStatement
from ledger.tests.banking import (
    bank_rows,
    cash_line,
    import_statement,
    insert_bank_account,
    insert_bank_line,
    insert_match,
    insert_reconciliation,
    insert_statement,
    line_ids,
    match_line,
    open_account,
    reconcile,
    reconciliations_of,
    transfer,
)
from ledger.tests.books import Books, journal, new_books
from ledger.tests.documents import bill, day, insert_payment, pay
from ledger.tests.payments import approve, new_bill, pay_bill
from tenancy.context import set_company


@dataclass(frozen=True)
class Unsound:
    """Books whose January statement has every line matched, one of them by
    a match that is not sound, written by raw SQL."""

    books: Books
    statement_id: UUID
    # The number of the first line whose matches are not sound.
    line_no: int
    # How many of the statement's lines have matches that are not sound.
    unsound_lines: int = 1


def _books(world: World) -> tuple[Books, UUID, UUID]:
    """Books with 10,000 of operating cash, a bank account behind it, a unit
    and 500 owed to the reserve fund. Returns the books, the bank account
    and the unit."""
    books = new_books(world.admin, operating=10_000)
    account = open_account(world.admin, books, "operating_cash", 10_000)
    unit_id = world.fresh_unit(books.association_id)
    bill(world.admin, unit_id, "2025-01", "2025-01-01", 2_000, 500)
    return books, account, unit_id


def _another_amount(world: World) -> Unsound:
    """A deposit of 100 joined to a debit of 90."""
    books, account, unit_id = _books(world)
    of_90 = cash_line(pay(world.admin, unit_id, "2025-01-10", 90)["entry_id"])
    statement = import_statement(
        world.admin, account, "2025-01", 10_000, [("2025-01-15", "deposit", 100, "D")]
    )
    insert_match(books, line_ids(statement)[0], of_90)
    return Unsound(books, statement, 1)


def _the_other_side(world: World) -> Unsound:
    """A deposit of 100 joined to a credit of 100."""
    books, account, _ = _books(world)
    bill_id = new_bill(world.admin, books, world.company.vendor_id, 100, "2025-01-05")
    approve(world.actors["manager"], bill_id, "2025-01-06")
    paid = pay_bill(world.admin, bill_id, "2025-01-10", 100, check_number=1001)
    statement = import_statement(
        world.admin, account, "2025-01", 10_000, [("2025-01-15", "deposit", 100, "D")]
    )
    insert_match(books, line_ids(statement)[0], cash_line(paid["entry_id"]))
    return Unsound(books, statement, 1)


def _another_cash_account(world: World) -> Unsound:
    """A deposit of 100 on the operating account joined to a debit of 100
    on reserve cash. The statement's first line is soundly matched, so the
    line named is the second."""
    books, account, unit_id = _books(world)
    of_70 = cash_line(pay(world.admin, unit_id, "2025-01-10", 70)["entry_id"])
    moved = transfer(world.admin, books, "2025-01-12", 100)
    statement = import_statement(
        world.admin,
        account,
        "2025-01",
        10_000,
        [("2025-01-11", "deposit", 70, "D1"), ("2025-01-15", "deposit", 100, "D2")],
    )
    sound, unsound = line_ids(statement)
    match_line(world.admin, sound, [of_70])
    insert_match(books, unsound, cash_line(moved, "reserve_cash"))
    return Unsound(books, statement, 2)


def _dated_after(world: World) -> Unsound:
    """A deposit of 100 posted the 15th joined to a debit of 100 dated the
    16th."""
    books, account, unit_id = _books(world)
    late = cash_line(pay(world.admin, unit_id, "2025-01-16", 100)["entry_id"])
    statement = import_statement(
        world.admin, account, "2025-01", 10_000, [("2025-01-15", "deposit", 100, "D")]
    )
    insert_match(books, line_ids(statement)[0], late)
    return Unsound(books, statement, 1)


def _two_deposits_crossed(world: World) -> Unsound:
    """Two deposits of 100 joined to debits of 90 and 110: every line is
    matched and the four figures agree."""
    books, account, unit_id = _books(world)
    of_90 = cash_line(pay(world.admin, unit_id, "2025-01-10", 90)["entry_id"])
    of_110 = cash_line(pay(world.admin, unit_id, "2025-01-10", 110)["entry_id"])
    statement = import_statement(
        world.admin,
        account,
        "2025-01",
        10_000,
        [("2025-01-15", "deposit", 100, "D1"), ("2025-01-15", "deposit", 100, "D2")],
    )
    first, second = line_ids(statement)
    insert_match(books, first, of_90)
    insert_match(books, second, of_110)
    # The totals hide it: the statement's closing balance is what rule 9
    # gives, with nothing in transit and nothing outstanding.
    found = figures(
        books.association_id, books.accounts["operating_cash"].id, day("2025-01-31")
    )
    assert (
        BankStatement.objects.get(pk=statement).closing_balance_cents,
        found.ledger_balance_cents,
        found.in_transit,
        found.outstanding,
    ) == (10_200, 10_200, (), ())
    return Unsound(books, statement, 1, unsound_lines=2)


UNSOUND: dict[str, Callable[[World], Unsound]] = {
    "another amount": _another_amount,
    "the other side": _the_other_side,
    "another cash account": _another_cash_account,
    "dated after the bank line": _dated_after,
    "two deposits of 100 joined to debits of 90 and 110": _two_deposits_crossed,
}


def _state(association_id: UUID) -> tuple[Any, ...]:
    counts = table_counts()
    del counts["audit_entry"]
    return journal(association_id), bank_rows(association_id), counts


@pytest.mark.django_db
@pytest.mark.parametrize("kind", UNSOUND)
def test_reconcile_refuses_a_match_that_is_not_sound(world: World, kind: str) -> None:
    """`reconcile_bank_account` ends `bad_match`, with the number of the
    first unsound line as detail, when a `bank_match` row inserted by raw
    SQL joins a bank line to a journal line of another amount, of the other
    side, of another cash account, or dated after it; and when two deposits
    of 100 are joined to debits of 90 and 110, which leaves every line
    matched and the four figures in agreement. It changes nothing, in
    process and over HTTP."""
    unsound = UNSOUND[kind](world)
    association_id = unsound.books.association_id
    payload = {"statement_id": str(unsound.statement_id)}
    before = _state(association_id)

    outcome = run_command("reconcile_bank_account", payload, world.admin)

    assert (outcome.outcome, outcome.error_code, outcome.detail) == (
        "rejected_invalid",
        "bad_match",
        str(unsound.line_no),
    ), kind
    response = post_command(
        world.client("accountant"), "reconcile_bank_account", payload
    )
    assert response.status_code == 409, response.content
    body = response.json()
    assert (body["error_code"], body["detail"]) == ("bad_match", str(unsound.line_no))
    set_company(world.company.id)
    assert _state(association_id) == before
    assert reconciliations_of(unsound.statement_id) == []
    # The bank check reports the same line first, every unsound line, and
    # nothing about a reconciliation: there is none.
    reported = bank_problems(association_id, day("2025-01-31"))
    assert len(reported) == unsound.unsound_lines, reported
    assert f"2025-01: line {unsound.line_no} is matched to " in reported[0]


@pytest.mark.django_db
def test_reconcile_refuses_an_opening_balance_that_is_not_the_opening_entrys(
    world: World,
) -> None:
    """`reconcile_bank_account` ends `out_of_balance`, with the difference
    as detail, when the bank account's opening balance, inserted by raw
    SQL, is not the opening entry's. It changes nothing."""
    books = new_books(world.admin, operating=100)
    association_id = books.association_id
    # 90 at the bank against 100 in the opening entry, and a statement with
    # no line that closes at 90.
    account = insert_bank_account(books, "operating_cash", 90)
    statement = insert_statement(books, account, "2025-01", 90, 90)
    payload = {"statement_id": str(statement)}
    before = _state(association_id)

    outcome = run_command("reconcile_bank_account", payload, world.admin)

    # The statement closes 10 below what rule 9 gives.
    assert (outcome.outcome, outcome.error_code, outcome.detail) == (
        "rejected_invalid",
        "out_of_balance",
        "-10",
    )
    response = post_command(world.client("admin"), "reconcile_bank_account", payload)
    assert response.status_code == 409, response.content
    assert response.json()["detail"] == "-10"
    set_company(world.company.id)
    assert _state(association_id) == before
    assert reconciliations_of(statement) == []

    # With the true opening balance the same statement shape reconciles.
    sound = new_books(world.admin, operating=100)
    opened = open_account(world.admin, sound, "operating_cash", 100)
    figures_of = reconcile(
        world.admin, import_statement(world.admin, opened, "2025-01", 100, [])
    )
    assert figures_of["statement_closing_cents"] == 100


# --- Rules of the two checks that the eight kinds of damage do not single out ---


def _january(account_id: UUID) -> str:
    """How the bank check names an account's January statement."""
    return f"bank account {BankAccount.objects.get(pk=account_id).name}, 2025-01"


@pytest.mark.django_db
def test_the_bank_check_reports_each_rule_of_a_statement_on_its_own(
    world: World,
) -> None:
    """`bank_problems` reports, each alone and by rows the database accepts:
    a statement that does not open with the balance before it; one that says
    it has more lines than it has; one with a line dated outside its month;
    and one that is reconciled while two of its lines have no match, though
    its four figures are true and agree. A statement is not looked at on a
    day before its month's last."""
    admin = world.admin
    end, the_day_before = day("2025-01-31"), day("2025-01-30")

    # It opens with 9,000, and the account opened with 10,000.
    books, account, _ = _books(world)
    insert_statement(books, account, "2025-01", 9_000, 9_000)
    not_carried = (
        f"{_january(account)}: the statement opens with 9000 cents and the "
        "balance before it is 10000"
    )
    assert bank_problems(books.association_id, end) == [not_carried]
    assert bank_problems(books.association_id, the_day_before) == []

    # It says two lines and has none.
    books, account, _ = _books(world)
    insert_statement(books, account, "2025-01", 10_000, 10_000, 2)
    assert bank_problems(books.association_id, end) == [
        f"{_january(account)}: the statement says it has 2 lines and has 0"
    ]
    assert bank_problems(books.association_id, the_day_before) == []

    # Its one line is dated the day after the month.
    books, account, _ = _books(world)
    statement = insert_statement(books, account, "2025-01", 10_000, 10_100, 1)
    insert_bank_line(books, statement, 1, "2025-02-01", "deposit", 100)
    assert bank_problems(books.association_id, end) == [
        f"{_january(account)}: a line of the statement is dated outside it"
    ]
    assert bank_problems(books.association_id, the_day_before) == []

    # It is reconciled, and two of its three lines have no match. The
    # deposit of 50 and the fee of 50 cancel, so the statement closes at
    # what the books hold and the four figures stored are the true ones.
    books, account, unit_id = _books(world)
    received = cash_line(pay(admin, unit_id, "2025-01-10", 100)["entry_id"])
    statement = import_statement(
        admin,
        account,
        "2025-01",
        10_000,
        [
            ("2025-01-11", "deposit", 100, "D1"),
            ("2025-01-12", "deposit", 50, "D2"),
            ("2025-01-31", "fee", 50, "FEE-2025-01"),
        ],
    )
    match_line(admin, line_ids(statement)[0], [received])
    assert bank_problems(books.association_id, end) == []
    insert_reconciliation(books, statement, (10_100, 10_100, 0, 0))
    assert bank_problems(books.association_id, end) == [
        f"{_january(account)}: it is reconciled and 2 of its lines have no match"
    ]
    assert bank_problems(books.association_id, the_day_before) == []


@pytest.mark.django_db
def test_the_link_check_reports_a_document_that_points_at_a_transfer(
    world: World,
) -> None:
    """`document_link_problems` reports an `interfund_transfer` entry that a
    document points at: here an owner payment, inserted by raw SQL, whose
    entry is the transfer's."""
    books, _, unit_id = _books(world)
    association_id = books.association_id
    moved = transfer(world.admin, books, "2025-01-12", 100)
    assert document_link_problems(association_id, day("2025-01-31")) == []

    insert_payment(books, unit_id, moved, "2025-01-12", 100)

    reported = document_link_problems(association_id, day("2025-01-31"))
    assert (
        f"interfund_transfer entry {moved} dated 2025-01-12: a document points at it"
        in reported
    ), reported
    # Nothing is reported for the day before the transfer.
    assert document_link_problems(association_id, day("2025-01-11")) == []
