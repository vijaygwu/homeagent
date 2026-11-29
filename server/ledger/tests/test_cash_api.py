"""What the cash accounts hold on a day
(docs/specs/u2-bills-and-trial-balance.md, U2-4 and the cash's part of
U2-8): the balance in the books and the most a payment dated that day may
take, held to `can_spare` and to the command that pays.
"""

import datetime
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any
from uuid import UUID

import pytest
from django.db import connection, transaction
from django.test.utils import CaptureQueriesContext

from actions.tests.world import World, table_counts
from conftest import ApiClient, executed, run_command
from ledger import api as ledger_api
from ledger.api import MAX_SAFE_CENTS
from ledger.cash import balance_and_spare, can_spare
from ledger.tests.banking import open_payload
from ledger.tests.books import Books, insert_entry, insert_line, new_books
from ledger.tests.closing import close
from ledger.tests.documents import new_vendor
from ledger.tests.payments import approve, new_bill, pay_bill, pay_payload
from ledger.tests.reporting import general_entry
from tenancy.context import set_company

TOO_LARGE = {"detail": "figure too large"}
CHANGING = ("INSERT", "UPDATE", "DELETE", "TRUNCATE")
OPERATING = {"code": "operating", "name": "Operating fund"}
RESERVE = {"code": "reserve", "name": "Reserve fund"}
OPERATING_CASH = {"code": "1000", "name": "Operating cash"}
RESERVE_CASH = {"code": "1500", "name": "Reserve cash"}


def _url(association_id: UUID) -> str:
    return f"/api/associations/{association_id}/cash"


def _cash(client: ApiClient, association_id: UUID, on: str) -> dict[str, Any]:
    response = client.get(_url(association_id), {"on": on})
    assert response.status_code == 200, response.content
    body: dict[str, Any] = response.json()
    assert set(body) == {"on", "accounts"}
    assert body["on"] == on
    return body


def _figures(body: dict[str, Any]) -> list[tuple[int, int]]:
    """(balance, spare) of each account of an answer, in its order."""
    return [
        (account["balance_cents"], account["spare_cents"])
        for account in body["accounts"]
    ]


@contextmanager
def _undone() -> Iterator[None]:
    """What is done inside is rolled back, so that a payment tried on one
    day does not move the figures of the next."""
    with transaction.atomic():
        yield
        transaction.set_rollback(True)


def _moving_books(world: World) -> tuple[Books, UUID]:
    """Books whose operating cash moves through March 2025, and the vendor
    its bills are from. The ledger opens with 100,000 cents of operating
    cash and 50,000 of reserve cash on 2025-01-01. Then, in operating cash:

    | Day        | What                                   | Balance |
    | 2025-03-05 | 20,000 comes in                        | 120,000 |
    | 2025-03-10 | 5,000 goes out                         | 115,000 |
    | 2025-03-15 | 20,000 goes out                        |  95,000 |
    | 2025-03-20 | a bill of 70,000 is paid, by the command |  25,000 |
    | 2025-03-25 | 30,000 comes in                        |  55,000 |
    | 2025-03-28 | 10,000 goes out                        |  45,000 |

    So the least balance from 2025-03-10 on is 25,000, on the 20th: neither
    the next day's nor the last day's.
    """
    admin = world.admin
    books = new_books(admin, operating=100_000, reserve=50_000)
    vendor_id = new_vendor(admin)
    cash, income, expense = (
        "operating_cash",
        "operating_assessment_revenue",
        "expense_plumbing",
    )
    general_entry(admin, books, "2025-03-05", cash, income, 20_000)
    general_entry(admin, books, "2025-03-10", expense, cash, 5_000)
    general_entry(admin, books, "2025-03-15", expense, cash, 20_000)
    paid = new_bill(admin, books, vendor_id, 70_000, "2025-03-01")
    approve(world.actors["manager"], paid, "2025-03-02")
    pay_bill(world.actors["accountant"], paid, "2025-03-20", 70_000)
    general_entry(admin, books, "2025-03-25", cash, income, 30_000)
    general_entry(admin, books, "2025-03-28", expense, cash, 10_000)
    return books, vendor_id


# What the operating cash of `_moving_books` holds on a day and can spare
# from it, written out by hand from the table above.
MOVING = {
    # Before the ledger's first day, a day it has no month for.
    "2024-12-31": (0, 0),
    "2025-01-01": (100_000, 25_000),
    "2025-03-04": (100_000, 25_000),
    "2025-03-05": (120_000, 25_000),
    # Before the later payment, on its day and after it.
    "2025-03-10": (115_000, 25_000),
    "2025-03-20": (25_000, 25_000),
    "2025-03-22": (25_000, 25_000),
    "2025-03-26": (55_000, 45_000),
    "2025-03-28": (45_000, 45_000),
    # After every line, and a day the ledger has no month for.
    "2025-12-31": (45_000, 45_000),
    "2031-07-04": (45_000, 45_000),
}


# --- U2-4: the two figures ---------------------------------------------------------


@pytest.mark.django_db
def test_cash_is_the_balance_on_a_day_and_the_least_from_that_day_on(
    world: World,
) -> None:
    """protects=U2-4: a person who is about to pay is shown what the fund's
    cash account holds in the books on the day of payment, and the most a
    payment dated that day may take, which looks forward as the ledger's
    own rule does;
    fails_when=`balance_cents` is not the sum of the account's lines dated
    on or before the day, `spare_cents` is not the least balance from the
    day on, for a day before a later payment, on it or after it, the funds
    do not come operating first, an account or a bank account is another's,
    or a ledger with no bank account does not answer null;
    no_claim=one association whose operating cash moves on six days of one
    month, and one with no bank account; the figures are the books', not a
    bank's.
    """
    books, _ = _moving_books(world)
    association_id = books.association_id
    admin = world.admin
    bank_ids = {
        role: executed(
            "open_bank_account", open_payload(books, role, cents, name=name), admin
        )["bank_account_id"]
        for role, cents, name in (
            ("operating_cash", 100_000, "Operating account"),
            ("reserve_cash", 50_000, "Reserve account"),
        )
    }
    client = world.client("read_only")

    for on, (balance, spare) in MOVING.items():
        body = _cash(client, association_id, on)
        operating, reserve = body["accounts"]
        assert operating == {
            "fund": OPERATING,
            "account": OPERATING_CASH,
            "bank_account": {
                "id": bank_ids["operating_cash"],
                "name": "Operating account",
            },
            "balance_cents": balance,
            "spare_cents": spare,
        }, on
        # The reserve cash does not move: it holds what it opened with.
        held = 0 if on < "2025-01-01" else 50_000
        assert reserve == {
            "fund": RESERVE,
            "account": RESERVE_CASH,
            "bank_account": {
                "id": bank_ids["reserve_cash"],
                "name": "Reserve account",
            },
            "balance_cents": held,
            "spare_cents": held,
        }, on

    # A ledger whose bank accounts are not opened: null, and its own cash.
    set_company(world.company.id)
    plain = new_books(admin, operating=700, reserve=0)
    body = _cash(client, plain.association_id, "2025-06-30")
    assert body["accounts"] == [
        {
            "fund": OPERATING,
            "account": OPERATING_CASH,
            "bank_account": None,
            "balance_cents": 700,
            "spare_cents": 700,
        },
        {
            "fund": RESERVE,
            "account": RESERVE_CASH,
            "bank_account": None,
            "balance_cents": 0,
            "spare_cents": 0,
        },
    ]
    # A balance below zero is signed: an entry written around the commands
    # takes more than the account holds.
    set_company(world.company.id)
    entry_id = insert_entry(plain, "2025-07-01", 2)
    insert_line(plain, entry_id, 1, "expense_plumbing", 1_000)
    insert_line(plain, entry_id, 2, "operating_cash", -1_000)
    assert _figures(_cash(client, plain.association_id, "2025-06-30"))[0] == (
        700,
        -300,
    )
    assert _figures(_cash(client, plain.association_id, "2025-07-01"))[0] == (
        -300,
        -300,
    )


@pytest.mark.django_db
def test_cash_can_spare_and_the_payment_agree_on_the_last_cent(
    world: World,
) -> None:
    """protects=U2-4: the figure a person is shown before paying is the
    one the ledger holds a payment to, to the cent, so that the page does
    not promise what the command refuses;
    fails_when=for a day before a later payment, on it or after it,
    `can_spare` allows one cent more than `spare_cents` or refuses
    `spare_cents` itself, a bill of exactly `spare_cents` paid on that day
    is refused, or one of a cent more is paid;
    no_claim=five days of one account; `can_spare` and `balance_and_spare`
    are two functions held together by this test, not by one calling the
    other; the commands run one after the other, with no other caller.
    """
    books, vendor_id = _moving_books(world)
    association_id = books.association_id
    account = books.accounts["operating_cash"]
    client = world.client("read_only")
    manager, accountant = world.actors["manager"], world.actors["accountant"]
    days = ("2025-03-10", "2025-03-20", "2025-03-22", "2025-03-26", "2025-03-28")

    for on in days:
        set_company(world.company.id)
        day = datetime.date.fromisoformat(on)
        balance, spare = _figures(_cash(client, association_id, on))[0]
        assert (balance, spare) == MOVING[on]
        set_company(world.company.id)
        # The reading's function and the endpoint are one answer.
        assert balance_and_spare(account, day) == (balance, spare)
        # What the ledger's rule allows: that figure, and not a cent more.
        assert can_spare(account, day, spare) is True, on
        assert can_spare(account, day, spare + 1) is False, on
        assert can_spare(account, day, 1) is True, on

        # And what the command does with a bill of each amount.
        for cents, ends in ((spare + 1, "rejected_invalid"), (spare, "executed")):
            with _undone():
                bill_id = new_bill(world.admin, books, vendor_id, cents, "2025-03-01")
                approve(manager, bill_id, "2025-03-02")
                outcome = run_command(
                    "pay_vendor_bill", pay_payload(bill_id, on, cents), accountant
                )
                assert outcome.outcome == ends, (on, cents)
                assert outcome.error_code == (
                    None if ends == "executed" else "insufficient_cash"
                ), (on, cents)
                if ends == "executed":
                    # The account then holds nothing it can spare.
                    assert balance_and_spare(account, day)[1] == 0

    # A day before the account holds anything: nothing can be spared.
    before = datetime.date(2024, 12, 31)
    set_company(world.company.id)
    assert balance_and_spare(account, before) == (0, 0)
    assert can_spare(account, before, 0) is True
    assert can_spare(account, before, 1) is False


@pytest.mark.django_db
def test_cash_on_the_last_day_of_a_closed_month_is_the_trial_balances(
    world: World,
) -> None:
    """protects=U2-4: the balance shown for a day is the books' balance as
    every other reading of them has it: on the last day of a closed month
    it is the closing balance of that month's trial balance;
    fails_when=`balance_cents` of either cash account differs from the
    closing debit the trial balance of the closed month gives that account;
    no_claim=one association, January and February 2025 closed, each with
    a movement of its own, and March's movements after them; the trial
    balance is the endpoint's own.
    """
    books, _ = _moving_books(world)
    association_id = books.association_id
    admin = world.admin
    # January: 3,000 comes into operating cash. February: 1,000 goes out of
    # it, and 200 of interest comes into reserve cash.
    general_entry(
        admin,
        books,
        "2025-01-15",
        "operating_cash",
        "operating_assessment_revenue",
        3_000,
    )
    general_entry(
        admin, books, "2025-02-10", "expense_plumbing", "operating_cash", 1_000
    )
    general_entry(
        admin, books, "2025-02-12", "reserve_cash", "reserve_interest_income", 200
    )
    close(admin, association_id, "2025-01")
    close(admin, association_id, "2025-02")
    client = world.client("accountant")
    expected = {
        "2025-01": {"1000": 103_000, "1500": 50_000},
        "2025-02": {"1000": 102_000, "1500": 50_200},
    }

    for period, last_day in (("2025-01", "2025-01-31"), ("2025-02", "2025-02-28")):
        response = client.get(
            f"/api/associations/{association_id}/trial-balance", {"period": period}
        )
        assert response.status_code == 200
        body = response.json()
        assert body["period"]["status"] == "closed"
        closing = {
            account["code"]: account["closing_debit_cents"]
            - account["closing_credit_cents"]
            for fund in body["funds"]
            for account in fund["accounts"]
        }
        cash = _cash(client, association_id, last_day)
        assert {
            account["account"]["code"]: account["balance_cents"]
            for account in cash["accounts"]
        } == {"1000": closing["1000"], "1500": closing["1500"]}
        # And both are the figures written out above.
        assert {code: closing[code] for code in ("1000", "1500")} == expected[period]


@pytest.mark.django_db
def test_cash_answers_500_for_a_figure_too_large(
    world: World, books: Books, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=U2-4: the cash refuses to answer with a figure a browser
    would not read exactly, whichever its sign: 500 `{"detail": "figure too
    large"}`;
    fails_when=a figure whose size is 9,007,199,254,740,992 cents is sent,
    as a balance or as what can be spared, above zero or below it, or the
    largest figure a browser reads exactly is refused;
    no_claim=no command can record such a balance, so the function that
    reads an account's two figures is replaced.
    """
    client = world.client("admin")
    answer = [(MAX_SAFE_CENTS, -MAX_SAFE_CENTS)]
    monkeypatch.setattr(ledger_api, "balance_and_spare", lambda account, on: answer[0])

    # The largest figure a browser reads exactly is sent as it is.
    body = _cash(client, books.association_id, "2025-03-10")
    assert _figures(body) == [(9007199254740991, -9007199254740991)] * 2
    for too_large in (
        (MAX_SAFE_CENTS + 1, 0),
        (0, MAX_SAFE_CENTS + 1),
        (-MAX_SAFE_CENTS - 1, 0),
        (0, -MAX_SAFE_CENTS - 1),
    ):
        answer[0] = too_large
        response = client.get(_url(books.association_id), {"on": "2025-03-10"})
        assert response.status_code == 500, too_large
        assert response.json() == TOO_LARGE


# --- U2-8: nothing is written, and the statements are counted ------------------------


@pytest.mark.django_db
def test_cash_changes_nothing_and_reads_each_account_once(world: World) -> None:
    """protects=U2-8: reading what the cash accounts hold writes nothing,
    takes no lock, reads no audit entry and no date of today, and reads the
    journal once for each cash account however long it is;
    fails_when=a read inserts, updates or deletes anything but the session,
    a table's row count moves, a statement locks a row, names `audit_entry`
    or `CURRENT_DATE`, the journal is read more or less than twice, the
    number of statements grows with the journal, or the address accepts a
    POST;
    no_claim=a journal of ten lines and then of a thousand, written by raw
    SQL in balanced pairs; how long a statement takes is not measured here.
    """
    books = new_books(world.admin, operating=100_000, reserve=50_000)
    association_id = books.association_id
    client = world.client("read_only")
    set_company(world.company.id)

    # The day of March each pair written so far is dated on.
    written_on: list[int] = []

    def pairs(count: int) -> None:
        """`count` entries of two lines each, one of them taking 10 cents
        out of operating cash, on the first 28 days of March in turn."""
        for number in range(count):
            day = number % 28 + 1
            entry_id = insert_entry(books, f"2025-03-{day:02d}", 2)
            insert_line(books, entry_id, 1, "expense_plumbing", 10)
            insert_line(books, entry_id, 2, "operating_cash", -10)
            written_on.append(day)

    def statements(on: str) -> list[str]:
        with CaptureQueriesContext(connection) as captured:
            _cash(client, association_id, on)
        every = [entry["sql"] for entry in captured.captured_queries]
        written = [sql for sql in every if sql.lstrip().upper().startswith(CHANGING)]
        # The session is the only thing a read may touch.
        assert all("django_session" in sql for sql in written), written
        for sql in every:
            assert "audit_entry" not in sql, sql
            assert "current_date" not in sql.lower(), sql
            assert "FOR UPDATE" not in sql.upper(), sql
            assert "FOR NO KEY UPDATE" not in sql.upper(), sql
        return every

    # The opening entry has four lines; three pairs more make ten.
    pairs(3)
    counts = table_counts()
    few = statements("2025-03-15")
    assert len([sql for sql in few if "journal_line" in sql]) == 2
    set_company(world.company.id)
    assert table_counts() == counts

    # A thousand lines: the same two statements, and as many in all.
    pairs(495)
    counts = table_counts()
    assert counts["journal_line"] >= 1_000
    many = statements("2025-03-15")
    assert len([sql for sql in many if "journal_line" in sql]) == 2
    assert len(many) == len(few)
    # 498 pairs take 10 cents each: those dated by the 15th are out of the
    # balance, and all of them out of what can be spared.
    by_the_15th = len([day for day in written_on if day <= 15])
    assert len(written_on) == 498 and 0 < by_the_15th < 498
    assert _figures(_cash(client, association_id, "2025-03-15"))[0] == (
        100_000 - by_the_15th * 10,
        100_000 - 498 * 10,
    )

    set_company(world.company.id)
    assert table_counts() == counts
    assert client.post(_url(association_id), {}).status_code == 405
